"""Offline checks for motion direction, rehearsal and observations. No model downloads."""
from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

BASIC = (
    "action_direction", "bend_path", "gesture_timing", "motion_evidence", "pair_motion",
    "perception_evidence", "pose_compare", "pose_sheet", "stage_bundle", "stage_camera", "stage_cli",
    "stage_witness", "stage_acting", "take_study", "visual_import", "staging_research",
)
MEDIA = ("blocking_map", "impact_sound", "motion_trails", "reference_board", "stage_view", "stage_detect")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media", action="store_true", help="Include optional image, audio and browser tests")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
    names = BASIC + (MEDIA if args.media else ())
    suite = unittest.defaultTestLoader.loadTestsFromNames(["test_" + name for name in names])
    return 0 if unittest.TextTestRunner().run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
