"""Run portable offline checks on a fresh clone. No credentials or project media."""

import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extended", action="store_true", help="also run Python media regressions")
    parser.add_argument(
        "--full",
        action="store_true",
        help="extended tests plus Remotion and both synthetic 1080p action edits",
    )
    args = parser.parse_args()
    node = shutil.which("node")
    if not node or sys.version_info < (3, 11):
        raise SystemExit("Install Python 3.11+ and Node.js 22+ for these checks.")
    if sys.flags.optimize or os.getenv("PYTHONOPTIMIZE"):
        raise SystemExit("Run without -O or PYTHONOPTIMIZE to keep test assertions active.")
    major = int(subprocess.check_output([node, "-p", "process.versions.node.split('.')[0]"]))
    if major < 22:
        raise SystemExit(f"Install Node.js 22+ (found {major}).")
    py = sys.executable
    checks = [
        [py, "_lib/repo_hygiene.py", "--strict"],
        # Discovery imports optional packages (including NumPy) even with -p.
        [py, "_lib/test_trend_radar.py"],
        [py, "_lib/test_studio_cache.py"],
        [py, "_lib/test_research_gate.py"],
        [py, "_lib/test_output_recovery.py"],
        [py, "_lib/test_edit_map.py"],
        [py, "_lib/test_recut.py"],
        [py, "_lib/test_captions.py"],
        [py, "_lib/test_generation_plan.py"],
        [py, "_lib/test_cadence.py"],
        [py, "_lib/test_capture.py"],
        [py, "_lib/test_shot_roll.py"],
        [py, "_lib/test_shot_events.py"],
        [py, "_lib/test_stage_guides.py"],
        [py, "_lib/test_framing.py"],
        [py, "_lib/test_speech_batch.py"],
        [py, "_lib/test_production.py"],
        [py, "_lib/test_action_board.py"],
        [py, "_lib/test_action_cut.py"],
        [py, "_lib/test_action_select.py", "Selection"],
        [py, "experiments/wukong-02/src/test_frame_cache.py"],
        [py, "b-vibe/story-workflow/test_story_gate.py"],
        [py, "tools/check_staging.py"],
        [py, "b-vibe/story-workflow/idea-to-vibe/test_workflow.py"],
        [node, "_lib/test_contact_track.js"],
        [node, "b-vibe/b008-learn/verify_clock.js"],
        [py, "experiments/wukong-02/src/test_motion.py"],
        [py, "experiments/wukong-03/src/test_cut.py"],
    ]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    if args.extended or args.full:
        checks.extend(
            [
                [py, "-m", "unittest", "discover", "-s", "_lib"],
                [py, "_lib/test_v4_phase1.py"],
                [py, "_lib/test_v52_upgrade.py"],
                [py, "_lib/test_v6_hygiene.py"],
                [py, "_lib/test_style_library_v2.py"],
                [py, "_lib/test_explanation_choices.py"],
                [py, "experiments/wukong-03/src/test_render_cut.py"],
                [py, "experiments/wukong-02/src/test_foley.py"],
            ]
        )
        env["TEST_FULL_CUT"] = "1" if args.full else "0"
    if args.full:
        # Reuse a local browser. A missing browser must not trigger a download.
        sys.path.insert(0, str(ROOT / "_lib"))
        from studio import find_chrome

        try:
            env["CHROME_PATH"] = str(find_chrome())
        except FileNotFoundError as exc:
            parser.error(str(exc))
        checks.append([py, "b-vibe/story-workflow/idea-to-vibe/test_workflow.py", "--full"])
    for command in checks:
        print("+", *command, flush=True)
        result = subprocess.run(command, cwd=ROOT, env=env)
        if result.returncode:
            return result.returncode
    print(f"Passed all {len(checks)} offline checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
