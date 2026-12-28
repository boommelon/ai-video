"""Run portable offline checks on a fresh clone. No credentials or project media."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    node = shutil.which("node")
    if not node or sys.version_info < (3, 11):
        raise SystemExit("Install Python 3.11+ and Node.js 22+ for these checks.")
    if sys.flags.optimize or os.getenv("PYTHONOPTIMIZE"):
        raise SystemExit("Run without -O or PYTHONOPTIMIZE to keep test assertions active.")
    py = sys.executable
    checks = [
        [py, "_lib/repo_hygiene.py", "--strict"],
        [py, "-m", "unittest", "discover", "-s", "_lib", "-p", "test_trend_radar.py"],
        [py, "b-vibe/story-workflow/test_story_gate.py"],
        [py, "tools/check_staging.py"],
        [py, "b-vibe/story-workflow/idea-to-vibe/test_workflow.py"],
        [node, "b-vibe/b008-learn/verify_clock.js"],
    ]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    for command in checks:
        print("+", *command, flush=True)
        result = subprocess.run(command, cwd=ROOT, env=env)
        if result.returncode:
            return result.returncode
    print(f"Passed all {len(checks)} offline checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
