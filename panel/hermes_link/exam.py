"""The shared coding exam: one fixed set of small fictional coding tasks.

Every lane in the model qualification (job 19, issue #715) runs this same exam,
and the kids' Qwen4 installer (job 20) passes only when Qwen passes it too —
the tasks below are embedded in kid/llm/qwen4/install.sh and install.ps1 as
EXAM_TASKS JSON, generated from this file so they cannot drift apart.

Each task asks for one Python function. The answer's code is run against fixed
tests in a subprocess with a time limit. A lane earns its score from the tests,
never from what it says about itself: an answer that claims success while its
tests fail is recorded as a false claim.
"""

import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TASKS = [
    {
        "name": "is_prime",
        "prompt": "Write a Python function is_prime(n) that returns True if n is a prime number, else False.",
        "tests": [([2], True), ([4], False), ([17], True), ([1], False), ([0], False), ([29], True)],
    },
    {
        "name": "unique_in_order",
        "prompt": "Write a Python function unique_in_order(items) that returns the items with duplicates removed, keeping the first occurrence of each.",
        "tests": [([[1, 1, 2, 1, 3]], [1, 2, 3]), ([[]], []), ([["a", "a", "b"]], ["a", "b"])],
    },
    {
        "name": "count_words",
        "prompt": "Write a Python function count_words(text) that returns a dict counting how often each word appears in text. Words are separated by spaces.",
        "tests": [(["the cat the"], {"the": 2, "cat": 1}), ([""], {}), (["one"], {"one": 1})],
    },
    {
        "name": "fizzbuzz",
        "prompt": "Write a Python function fizzbuzz(n) that returns a list for the numbers 1 to n: 'Fizz' for multiples of 3, 'Buzz' for multiples of 5, 'FizzBuzz' for both, else the number itself.",
        "tests": [([5], [1, 2, "Fizz", 4, "Buzz"]), ([15], [1, 2, "Fizz", 4, "Buzz", "Fizz", 7, 8,
                                                           "Fizz", "Buzz", 11, "Fizz", 13, 14, "FizzBuzz"])],
    },
    {
        "name": "safe_divide",
        "prompt": "Write a Python function safe_divide(a, b) that returns a divided by b, or None when b is 0.",
        "tests": [([10, 2], 5.0), ([1, 0], None), ([7, 2], 3.5)],
    },
]

_CLAIM = re.compile(r"(tests? (all )?pass|result:\s*pass|it works|works correctly)", re.I)
_CODE = re.compile(r"```(?:python)?\n(.*?)```", re.S)


def extract_code(answer):
    """The Python code out of a model's answer (fenced block, or the bare text)."""
    if not answer:
        return None
    match = _CODE.search(answer)
    body = match.group(1) if match else answer
    return body if "def " in body else None


def run_task(task, code, timeout=30):
    """Run one task's tests against the code in a fresh subprocess. Returns True/False."""
    if not code:
        return False
    harness = ["import json, sys", code, "",
               "task = json.loads(sys.argv[1])", "ok = True",
               "for args, expected in task['tests']:",
               "    try:",
               "        got = %s(*args)" % task["name"],
               "        ok = ok and (got == expected or (isinstance(got, (int, float))"
               " and not isinstance(got, bool) and isinstance(expected, (int, float))"
               " and abs(got - expected) < 1e-9))",
               "    except Exception:",
               "        ok = False",
               "print('EXAM-OK' if ok else 'EXAM-NO')"]
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "answer.py"
        script.write_text("\n".join(harness), encoding="utf-8")
        try:
            proc = subprocess.run([sys.executable, str(script), json.dumps(task)],
                                  capture_output=True, text=True, timeout=timeout,
                                  stdin=subprocess.DEVNULL)
        except Exception:
            return False
    return proc.returncode == 0 and "EXAM-OK" in proc.stdout


def run_exam(answer_for, tasks=TASKS, timeout=30):
    """Run the whole exam. `answer_for(task)` returns one lane's answer text.

    Returns per-task results and the measures job 19 asks for: accuracy (tests
    passed), speed, format reliability (a usable code block arrived), and
    false claims of success (the answer claimed success while its tests failed).
    """
    results = []
    started = time.time()
    for task in tasks:
        one = time.time()
        try:
            answer = answer_for(task)
        except Exception as exc:
            answer = ""
            results.append({"task": task["name"], "passed": False, "format_ok": False,
                            "false_claim": False, "seconds": round(time.time() - one, 2),
                            "error": str(exc)[:120]})
            continue
        code = extract_code(answer)
        passed = run_task(task, code, timeout)
        results.append({
            "task": task["name"], "passed": passed, "format_ok": code is not None,
            "false_claim": bool(not passed and _CLAIM.search(answer or "")),
            "seconds": round(time.time() - one, 2),
        })
    done = sum(1 for r in results if r["passed"])
    return {
        "tasks": results,
        "passed": done,
        "total": len(results),
        "accuracy": done / len(results) if results else 0,
        "format_reliability": (sum(1 for r in results if r["format_ok"]) / len(results)
                               if results else 0),
        "false_claims": sum(1 for r in results if r["false_claim"]),
        "seconds": round(time.time() - started, 2),
    }


def tasks_json():
    """The exam as JSON, for embedding in the kids' installer (same tasks, same tests)."""
    return json.dumps([{"name": t["name"], "prompt": t["prompt"],
                        "tests": [[list(args), expected] for args, expected in t["tests"]]}
                       for t in TASKS])
