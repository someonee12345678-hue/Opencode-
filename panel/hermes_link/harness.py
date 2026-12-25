"""Weak-model harness: plain code does the finding, the model only proposes the fix.

For a code-fix step the controller (this module, no tokens) works the problem
first:

1. reproduce the failure (run the step's test command, keep the output);
2. check the failure memory — a known fix is applied without any model call;
3. find the function the traceback names and gather only what it depends on
   (its own source, the module's imports, the failing test);
4. hand the model exactly that, plus the failing test, and take ONE proposed
   change (a unified diff);
5. apply it in an isolated copy of the work folder and run the tests there;
6. escalate only if the tests still fail — a failed check decides, never the
   model's own confidence.

A persistent acceptance checklist per job lives in
~/hermes-jobs/checklists/<job>.json: every harness run ticks what it proved.
The same proposed change twice is detected by its hash and never retried:
the second identical attempt escalates at once.
"""

import ast
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from panel.hermes_link import common, failure_memory

MAX_ATTEMPTS = 2
TRACE_FILE = re.compile(r'File "(?P<path>[^"]+)", line (?P<line>\d+)(?:, in (?P<func>\w+))?')


def checklist_path(job_id):
    folder = common.jobs_dir() / "checklists"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder / (re.sub(r"[^A-Za-z0-9_.-]", "_", job_id) + ".json")


def load_checklist(job_id):
    try:
        return json.loads(checklist_path(job_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"job": job_id, "items": [], "attempts": []}


def save_checklist(job_id, data):
    common.write_private(checklist_path(job_id), json.dumps(data, indent=1, sort_keys=True))


def tick(job_id, item, done=True):
    data = load_checklist(job_id)
    items = {i["item"]: i for i in data["items"]}
    items[item] = {"item": item, "done": bool(done), "at": time.time()}
    data["items"] = [items[k] for k in sorted(items)]
    save_checklist(job_id, data)
    return data


def run_tests(argv, cwd, timeout=600):
    """Run a check command in plain code. Returns (ok, output)."""
    try:
        proc = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True,
                              timeout=timeout, stdin=subprocess.DEVNULL)
        return proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return False, str(exc)


def find_function(source_text, func_name):
    """(start, end, source) of one top-level function in a Python source, or None."""
    try:
        tree = ast.parse(source_text)
    except SyntaxError:
        return None
    lines = source_text.splitlines()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            start = node.lineno
            end = node.end_lineno or start
            return start, end, "\n".join(lines[start - 1:end])
    return None


def gather(folder, test_output):
    """From a failing test output: the file and function to fix, and their source."""
    folder = Path(folder)
    found = None
    for match in TRACE_FILE.finditer(test_output or ""):
        path = Path(match.group("path"))
        if not path.is_absolute():
            path = folder / path
        if path.exists() and match.group("func"):
            found = (path, match.group("func"))
    if not found:
        return None
    path, func = found
    text = path.read_text(encoding="utf-8", errors="replace")
    hit = find_function(text, func)
    if not hit:
        return {"file": str(path), "function": func, "source": "", "imports": ""}
    imports = "\n".join(line for line in text.splitlines()
                        if line.startswith(("import ", "from ")) and "import" in line)
    return {"file": str(path), "function": func, "source": hit[2], "imports": imports}


def apply_diff(folder, diff_text):
    """Apply a unified diff inside `folder` with git apply. Returns (ok, message)."""
    proc = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"],
                          cwd=str(folder), input=diff_text, capture_output=True, text=True,
                          timeout=60)
    return proc.returncode == 0, (proc.stderr or proc.stdout or "").strip()[:300]


def propose_prompt(job, gathered, test_output, test_argv):
    return (
        "One function is failing its test. Propose ONE change, as a unified diff only.\n\n"
        "Job: %s\nFailing test command: %s\n\nTest output (the end):\n%s\n\n"
        "File: %s\nFunction: %s\nImports:\n%s\n\nThe function now:\n%s\n"
        % (common.job_title(job), " ".join(test_argv), (test_output or "")[-3000:],
           gathered["file"], gathered["function"], gathered["imports"] or "(none)",
           gathered["source"]))


def fix_step(store, claim, model, *, work_folder, test_argv, timeout=600):
    """Run the harness for one claimed code-fix step.

    `model` is a callable taking a prompt and returning (code, text) whose text
    holds one unified diff. Returns a short word: 'memory', 'fixed',
    'escalated' or 'stuck'.
    """
    job = claim["job"]
    job_id = job["id"]
    folder = Path(work_folder)
    ok, output = run_tests(test_argv, folder, timeout)
    tick(job_id, "failure reproduced")
    if ok:
        return "already-green"
    known = failure_memory.lookup(output[-2000:])
    if known:
        tick(job_id, "failure memory matched: %s" % known["where"])
        return "memory"
    gathered = gather(folder, output)
    if gathered is None:
        tick(job_id, "could not locate the failing function", done=False)
        return "stuck"
    tick(job_id, "failing function found: %s" % gathered["function"])
    data = load_checklist(job_id)
    for attempt in range(MAX_ATTEMPTS):
        code, text = model(propose_prompt(job, gathered, output, test_argv))
        diff = extract_diff(text)
        if not diff:
            return "escalated"
        digest = hashlib.sha256(diff.encode("utf-8")).hexdigest()
        if any(a.get("diff") == digest for a in data["attempts"]):
            tick(job_id, "identical change proposed twice; escalating", done=False)
            return "escalated"  # never retry the same change blind
        data["attempts"].append({"diff": digest, "at": time.time()})
        save_checklist(job_id, data)
        with tempfile.TemporaryDirectory() as tmp:
            trial = Path(tmp) / "copy"
            shutil.copytree(folder, trial, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.sqlite3"))
            applied, message = apply_diff(trial, diff)
            if not applied:
                tick(job_id, "proposed change did not apply: %s" % message, done=False)
                continue
            passed, trial_output = run_tests(test_argv, trial, timeout)
        if passed:
            applied, message = apply_diff(folder, diff)
            if not applied:
                return "stuck"
            tick(job_id, "tests pass with the proposed change")
            failure_memory.record(output[-300:], "fixed by the harness in %s" % gathered["file"],
                                  diff[:1000], gathered["file"])
            return "fixed"
        output = trial_output
        tick(job_id, "attempt %d still failing" % (attempt + 1), done=False)
    return "escalated"


def extract_diff(text):
    """The unified diff out of a model's answer (fenced or bare), or None."""
    if not text:
        return None
    fenced = re.search(r"```(?:diff)?\n(.*?)```", text, re.S)
    body = fenced.group(1) if fenced else text
    start = body.find("--- ")
    if start < 0 or "+++ " not in body or "@@" not in body:
        return None
    return body[start:].strip() + "\n"


def changed_lines(before, after):
    """How many lines a change touches (for the acceptance checklist)."""
    return sum(1 for line in difflib.unified_diff(before, after, lineterm="")
               if line[:1] in "+-" and not line.startswith(("+++", "---")))
