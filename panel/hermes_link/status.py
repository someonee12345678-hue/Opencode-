"""`hermes-status`: what needs attention now, then the shared jobs, one line each."""

import sys

from panel.hermes_link import common


def main(argv=None):
    status = common.jobs_dir() / "STATUS.md"
    print(status.read_text(encoding="utf-8") if status.exists()
          else "No health check has run yet. It runs every 30 minutes.\n")
    store = common.open_store()
    records = [r for r in store.list() if r["status"] != "done"][-20:]
    if not records:
        print("No open jobs.")
        return 0
    print("Open jobs:")
    for record in records:
        s = common.summary(record)
        print("- %s [%s] step %s on %s" % (s["title"], s["status"], s["step"] or "-",
                                           s["step_lane"] or "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
