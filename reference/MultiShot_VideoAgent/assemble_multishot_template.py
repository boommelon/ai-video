"""Plan inspection only. This entry point never renders or submits jobs."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from action_board import frame_ranges
from shotlist_gate import validate_shotlist


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shotlist", type=Path)
    parser.add_argument("--dry-run", action="store_true", required=True)
    args = parser.parse_args()
    try:
        plan = json.loads(args.shotlist.read_text(encoding="utf-8-sig"))
        report = validate_shotlist(plan)
        if not report["ok"]:
            parser.error("\n".join(report["errors"]))
        count = sum(stop - start for start, stop in frame_ranges(plan))
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))
    report.update(kind="plan", measured=False, timeline_guard_ok=report["timeline_guard"]["ok"],
                  frame_count=count)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
