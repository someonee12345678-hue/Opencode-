"""Model qualification (job 19, issue #715): every lane runs the same exam once.

A fixed set of fictional, non-legal tasks (panel/hermes_link/exam.py) is run
once per lane. The measures are accuracy, cost, speed, format reliability and
false claims of success. A lane earns job kinds by its results: when a lane
passes the coding exam, its register entry's "unknown" for code is replaced by
the measured result. Lanes with no working account or key here are skipped
and listed — never guessed at.

Runners are callables answer_for(task) -> answer text, with an optional
usage(task) -> tokens. On the phone, a runner wraps that lane's own route
(Hermes for the Oathbreaker lanes, the local model for the phone lane, and so
on). Nothing in this module holds a key.
"""

import json
import time

from panel.hermes_link import common, exam


def qualify(runners, *, register_path=None, report_path=None, timeout=30):
    """Run the exam for each lane in `runners` {name: answer_for}. Returns the report."""
    from panel.register import load_register
    lanes = {lane["name"]: lane for lane in load_register(register_path)}
    report = {"at": time.strftime("%Y-%m-%d %H:%M"), "lanes": {}, "skipped": []}
    for name in sorted(lanes):
        if name not in runners:
            report["skipped"].append(name)
    changed = False
    for name, answer_for in runners.items():
        result = exam.run_exam(answer_for, timeout=timeout)
        result["earns"] = ["code"] if result["passed"] == result["total"] else []
        report["lanes"][name] = result
        lane = lanes.get(name)
        if lane is not None and result["earns"]:
            if lane["capabilities"].get("code") == "unknown":
                lane["capabilities"]["code"] = "ok"
                lane["evidence"] = (str(lane.get("evidence", "")) +
                                    " Qualification exam %s: %d/%d tasks passed." % (
                                        report["at"], result["passed"], result["total"])).strip()
                changed = True
    if changed and register_path is not None:
        from pathlib import Path
        data = json.loads(Path(register_path).read_text(encoding="utf-8"))
        by_name = {lane["name"]: lane for lane in data["lanes"]}
        for name, lane in lanes.items():
            if name in by_name:
                by_name[name]["capabilities"] = lane["capabilities"]
                by_name[name]["evidence"] = lane.get("evidence", by_name[name].get("evidence", ""))
        common.write_private(register_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if report_path is not None:
        common.write_private(report_path, json.dumps(report, indent=1, sort_keys=True))
    return report


def main(argv=None):
    report = qualify({}, report_path=common.jobs_dir() / "qualification.json")
    print("No lane could be run from here: no working account or key for any lane "
          "on this machine. Skipped: %s" % ", ".join(report["skipped"]))
    print("The exam itself is panel/hermes_link/exam.py; run it where a lane's "
          "own sign-in already works (the phone) and the results land in the register.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
