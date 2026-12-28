"""Two public CLIs, temporary calibration frames. No production content or owner actions."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from camera_engine import frames_at_rate
from media_tools import find_ffmpeg
from vibe_preview import digest, encoded, inspect_run


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "b-vibe/story-workflow/idea-to-vibe/workflow.py"
STUDIO = ROOT / "_lib/studio.py"


def cli(*args):
    proc = subprocess.run([sys.executable, *args], capture_output=True, encoding="utf-8", timeout=45)
    if proc.returncode:
        raise AssertionError(proc.stderr)
    return json.loads(proc.stdout)


class OfflineEdit(unittest.TestCase):
    def test_native_trim_events_and_single_pickup(self):
        root = Path(self.enterContext(TemporaryDirectory(prefix="剪辑 test "))).resolve()
        run, project = root / "run", root / "episode"
        for folder in ("src", "shots", "renders"):
            (run / folder).mkdir(parents=True)
        # Interleave dark and bright levels so even a one-frame offset exceeds the codec tolerance.
        def gray(frame):
            return 8 + frame // 2 + 120 * (frame % 2)

        names = ("opening", "pressure", "release")
        story = json.loads((WORKFLOW.parent.parent / "cases/paper-bird-plan.json").read_bytes())
        story.update(revision=1, events={"after":5 + 4/30})
        for name, beat in zip(names, story["beats"], strict=True):
            beat["shot_id"] = name
            (run / f"src/{name}.tsx").write_text(f"// {name}")
        card = dict(id=story["id"], title="calibration", theme=story["theme"])
        (run / "brief.json").write_bytes(encoded(dict(mode="curiosity")))
        (run / "storyboard.json").write_bytes(encoded(story))
        (run / "selected.json").write_bytes(encoded(dict(card=card, by="owner")))
        state = inspect_run(run)
        files = {}

        def markers(path, start, n):
            data = b"".join(bytes([gray(f)]) * (36 * 64) for f in range(start, start+n))
            subprocess.run([find_ffmpeg(), "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt",
                            "gray", "-s", "36x64", "-framerate", "30", "-i", "pipe:0", "-threads", "1",
                            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "10", str(path)],
                           check=True, input=data)

        for (name, shot), start in zip(state.shots.items(), (0,60,150), strict=True):
            file = f"shots/{name}.mp4"
            markers(run / file, start, shot.frames)
            files[name] = dict(file=file, source=shot.source, contract=shot.contract,
                               frames=shot.frames, sha256=digest(run / file))
        markers(run / "renders/draft.mp4", 0, 240)
        preview = dict(**state.manifest(files), file="renders/draft.mp4", sha256=digest(run / "renders/draft.mp4"))
        (run / "preview.json").write_bytes(encoded(preview))
        review = dict(**inspect_run(run).review_key(), decision="pass", reviewer="owner", note="synthetic test")
        (run / "review.json").write_bytes(encoded(review))
        cli(STUDIO, project, "promote", run)
        edit = root / "short.json"
        edit.write_bytes(encoded(dict(opening={"out":58}, pressure={"in":5,"out":87,"events":{"hit":8}})))
        result = cli(WORKFLOW, run, "handoff", project, "--edit", edit)
        self.assertEqual(result["events"], {"hit":61/30, "after":144/30})
        work = Path(result["workspace"])
        args = STUDIO, work, "production"
        self.assertEqual(cli(*args, "plan")["attempts"], 3)
        out = cli(*args, "picture", "--size", "36", "64", "--out", "preview.mp4")
        self.assertEqual(out["frames"], 230)
        with frames_at_rate(work / "preview.mp4", (36,64), 30, native_start=0) as frame:
            expected = [*range(58), *range(65,147), *range(150,240)]
            for source in expected:
                self.assertAlmostEqual(frame().getpixel((18,32))[0], gray(source), delta=3)
            self.assertIsNone(frame())
        edit.write_bytes(encoded(dict(pressure=dict(remake="keep the contact visible"))))
        recut = cli(WORKFLOW, run, "handoff", project, "--name", "pickup", "--edit", edit)
        self.assertEqual(recut["shots"], {"opening":"reuse", "pressure":"ready", "release":"reuse"})
        self.assertEqual(cli(*args, "plan")["attempts"], 3)


if __name__ == "__main__":
    unittest.main()
