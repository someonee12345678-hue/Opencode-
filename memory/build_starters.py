#!/usr/bin/env python3
"""Build each account's starter and each lane's prompt slice from the memory pack.

Deterministic: same pack in, same bytes out (no timestamps in output).

Usage (from anywhere):
    python3 memory/build_starters.py                 # print everything, verify limits
    python3 memory/build_starters.py --lanes-md OUT  # also regenerate LANES.md

Exit 1 (fail loudly) if any starter or slice is over its character limit,
or if a DeepSeek slice contains a legal-flagged word.
"""

import argparse
import json
import re
import sys
from pathlib import Path

PACK_DIR = Path(__file__).resolve().parent
REPO_DIR = PACK_DIR.parent
HOME = Path.home()

# Places that hold rule sources, in case they sit next to the repo on this phone.
BRIDGE_REPO_CANDIDATES = [
    HOME / "repos" / "deepseek-phone-bridge",
    HOME / "phone-bridge-v049",
]

VERSION_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def pack_version() -> str:
    text = read_text(PACK_DIR / "VERSION").strip()
    if not VERSION_RE.fullmatch(text):
        raise SystemExit(f"FATAL: memory/VERSION does not hold a YYYY-MM-DD date: {text!r}")
    return text


def never_break_rules() -> list[str]:
    """The 'Never-break five' section of RULES.md, as a numbered list."""
    rules = read_text(PACK_DIR / "RULES.md")
    match = re.search(
        r"## Never-break five.*?\n(.*?)(?=\n## )", rules, re.DOTALL
    )
    if not match:
        raise SystemExit("FATAL: RULES.md has no 'Never-break five' section")
    items = [line.strip() for line in match.group(1).splitlines() if re.match(r"\d+\. ", line.strip())]
    if len(items) != 5:
        raise SystemExit(f"FATAL: expected 5 never-break rules, found {len(items)}")
    return items


def legal_matcher():
    """Prefer the bridge repo's phone/legal_matcher.py; fall back to its job_protocol.LEGAL_TERMS."""
    for bridge in BRIDGE_REPO_CANDIDATES:
        matcher = bridge / "phone" / "legal_matcher.py"
        if matcher.is_file():
            sys.path.insert(0, str(matcher.parent))
            module = __import__("legal_matcher")
            return module, f"phone/legal_matcher.py ({bridge.name})"
        proto = bridge / "job_protocol.py"
        if proto.is_file():
            sys.path.insert(0, str(bridge))
            module = __import__("job_protocol")
            return module, f"job_protocol.LEGAL_TERMS ({bridge.name})"
    return None, None


def legal_check(text: str) -> list[str]:
    module, _source = legal_matcher()
    if module is None:
        raise SystemExit("FATAL: no legal matcher found in the bridge repo; refusing to build DeepSeek slices")
    pattern = getattr(module, "LEGAL_TERMS", None)
    if pattern is None and hasattr(module, "match"):
        return module.match(text) or []
    if pattern is None:
        raise SystemExit("FATAL: legal matcher exposes neither LEGAL_TERMS nor match()")
    hit = pattern.search(text)
    return [hit.group(0)] if hit else []


def project_line(account: str, account_cfg: dict) -> str:
    projects = account_cfg.get("projects") or []
    if not projects:
        return "Project files: none yet; read RULES.md only."
    names = ", ".join(f"projects/{name}.md" for name in projects)
    return f"Project files you work on: {names}."


STARTER_TEMPLATE = """I'm Micah. I build my own bot system and a research tool from my phone; I'm not a programmer.
How I want answers: short, plain words, the answer first, a direct link for every step I do, only problems and blockers, no repeating finished work.
Before any work for me, read my notes at https://github.com/someonee12345678-hue/Opencode-/tree/main/memory (RULES.md, then the project file you're working on). They are newer than anything you remember; if they disagree with your memory, they win.
Never: secrets or my email in public places; a failure with no backup; asking me to re-explain what's in my notes.
Notes version I last gave you: {version}.
{extra}
Never-break rules: {rules}"""


def build_starter(account: str, account_cfg: dict, version: str, rules_text: str) -> str:
    parts = []
    notes = account_cfg.get("notes")
    if notes:
        parts.append(notes)
    if account == "hermes":
        parts.append(
            "Your SOUL.md and USER.md are generated from this pack every night; "
            "hand edits go into the pack, and the pack wins."
        )
    extra = "\n".join(parts)
    starter = STARTER_TEMPLATE.format(
        version=version,
        extra=("\n" + extra + "\n") if extra else "",
        rules=rules_text,
    )
    starter += "\n" + project_line(account, account_cfg)
    return starter


def rules_text_filtered(items: list[str], drop_flagged: bool) -> str:
    text_items = [re.sub(r"^\d+\.\s*", "", item) for item in items]
    if drop_flagged:
        kept = [item for item in text_items if not legal_check(item)]
        dropped = len(text_items) - len(kept)
        if dropped:
            kept.append(
                f"({dropped} rule{'s' if dropped != 1 else ''} omitted here because its own wording "
                "names the restricted subject; Micah never sends you text of that kind, real or made-up.)"
            )
        text_items = kept
    return "; ".join(text_items)


def lane_slice(lane: dict, version: str, rules_text: str, overrides: dict, limit: int) -> str:
    name = lane.get("name", "unknown")
    lines = [
        f"You are working a job on the {name} lane of Micah's bot system (notes version {version}).",
        "Never-break rules:",
        rules_text,
        f"My notes live at https://github.com/someonee12345678-hue/Opencode-/tree/main/memory (RULES.md, then the project file for the job). The notes win over anything you remember.",
    ]
    if name in overrides:
        lines.append(overrides[name])
    if lane.get("backup") and lane["backup"] != "unknown":
        lines.append(f"Backup lane: {lane['backup']}. A stall reaches Micah at once; report blockers only.")
    text = "\n".join(lines)
    if len(text) > limit:
        raise SystemExit(
            f"FATAL: lane slice for {name} is {len(text)} chars, over the limit of {limit}"
        )
    return text


def build_lanes_md(register: dict, version: str, overrides: dict) -> str:
    lanes = register.get("lanes", [])
    on_rows, off_names = [], []
    for lane in lanes:
        name = lane.get("name", "?")
        on = bool(lane.get("on"))
        row = (
            "| {name} | {on} | {auto} | {backup} | {uses} | {note} |".format(
                name=name,
                on="on" if on else "off",
                auto="yes" if lane.get("automatic") else "no",
                backup=lane.get("backup", "unknown"),
                uses=", ".join(lane.get("uses", [])) or "-",
                note=overrides.get(name, lane.get("workaround", "-")
                                   if lane.get("workaround") not in (None, "unknown") else "-"),
            )
        )
        (on_rows if on else off_names).append(row if on else name)
    header = [
        "# Lanes",
        "",
        f"Generated from `panel/register.json` (pack version {version}) by "
        "`memory/build_starters.py --lanes-md`. Do not hand-edit; regenerate instead.",
        "",
        "## On",
        "",
        "| Lane | On | Runs by itself | Backup | Uses | Notes |",
        "|---|---|---|---|---|---|",
    ]
    return "\n".join(header + on_rows + ["", "## Off", "", ", ".join(off_names)]) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--register", type=Path,
                        default=REPO_DIR / "panel" / "register.json")
    parser.add_argument("--lanes-md", type=Path, default=PACK_DIR / "LANES.md",
                        help="write LANES.md here (default: memory/LANES.md)")
    parser.add_argument("--check-only", action="store_true",
                        help="verify limits and legal filter without writing LANES.md")
    args = parser.parse_args()

    limits = json.loads(read_text(PACK_DIR / "limits.json"))
    version = pack_version()
    rules_items = never_break_rules()
    rules_text = "; ".join(re.sub(r"^\d+\.\s*", "", item) for item in rules_items)

    fail = False
    print(f"Pack version {version}; legal matcher source: {legal_matcher()[1]}\n")

    print("== Account starters ==")
    for account in sorted(limits.get("starter_char_limits", {})):
        cfg = limits["accounts"].get(account)
        if cfg is None:
            print(f"  {account}: no config in limits.json -> FAIL")
            fail = True
            continue
        starter = build_starter(account, cfg, version, rules_text)
        limit = limits["starter_char_limits"][account]
        status = "ok" if len(starter) <= limit else "OVER LIMIT"
        print(f"  {account}: {len(starter)}/{limit} chars {status}")
        print("  ---")
        for line in starter.splitlines():
            print("  " + line)
        print("  ---")
        if len(starter) > limit:
            fail = True

    register = {}
    if args.register.is_file():
        register = json.loads(read_text(args.register))
    else:
        print(f"note: register not found at {args.register}; lane slices skipped")

    print("\n== Lane prompt slices ==")
    on_lanes = [lane for lane in register.get("lanes", []) if lane.get("on")]
    if register and not any(lane.get("name") == "deepseek" for lane in on_lanes):
        # DeepSeek may be held or off in the register, but its slice must still
        # exist and still pass the legal filter.
        on_lanes.append({"name": "deepseek", "backup": "chatgpt"})
    matcher_module, matcher_source = legal_matcher()
    for lane in on_lanes:
        name = lane.get("name", "unknown")
        limit = limits["lane_slice_char_limits"].get(
            name, limits["lane_slice_char_limits"]["default"]
        )
        slice_text = lane_slice(
            lane, version,
            rules_text_filtered(rules_items, drop_flagged=(name == "deepseek")),
            limits.get("lane_note_overrides", {}), limit,
        )
        flagged = None
        if name == "deepseek":
            flagged = legal_check(slice_text)
            if flagged:
                print(f"  {name}: REFUSED, legal-flagged word {flagged!r} in slice")
                fail = True
                continue
        print(f"  {name}: {len(slice_text)}/{limit} chars ok"
              f" (legal filter: {(matcher_source or 'none').split(' ')[0] if name == 'deepseek' else 'n/a'})")
        if args.check_only:
            continue
        out_dir = args.lanes_md.parent / "slices"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{name}.txt").write_text(slice_text, encoding="utf-8")

    if not args.check_only and register:
        lanes_md = build_lanes_md(register, version, limits.get("lane_note_overrides", {}))
        args.lanes_md.write_text(lanes_md, encoding="utf-8")
        print(f"\nwrote {args.lanes_md}")

    if fail:
        print("\nFAIL: at least one starter or slice broke its limit or the legal filter")
        return 1
    print("\nall starters and slices within limits")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
