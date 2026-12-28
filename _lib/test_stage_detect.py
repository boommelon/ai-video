"""Offline tests: real PNG decoding, synthetic ONNX outputs and video timestamps."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

if __package__:
    from . import stage_detect as detect
else:
    import stage_detect as detect

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None


class InputTests(unittest.TestCase):
    def test_local_model_required(self):
        with self.assertRaisesRegex(ValueError, "local"):
            detect.detect(Path("."), None)

    def test_numbering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("F10-beauty.png", "F9-beauty.png"):
                (root / name).touch()
            self.assertEqual(detect._sequence(root)[0].name, "F9-beauty.png")
            for name in ("F12-beauty.png", "F09-beauty.png", "F11-mask.png", "bad.png"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    (root / name).touch()
                    detect._sequence(root)
                (root / name).unlink()


def outputs(*scores):
    boxes = np.zeros((1, len(scores), 5), np.float32)
    points = np.zeros((1, len(scores), 17, 3), np.float32)
    for i, score in enumerate(scores):
        boxes[0, i] = [i * 100, 0, i * 100 + 90, 200, score]
        points[0, i, :, 0] = np.arange(17) + 100 * i
        points[0, i, :, 1:] = [20, .8]
    return boxes, points


@unittest.skipIf(cv2 is None, "requires numpy and opencv-python")
class DetectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.model = self.root / "model.onnx"
        self.model.write_bytes(b"stub")
        self.frame = np.full((160, 320, 3), [10, 33, 77], np.uint8)
        self.png = self.root / "回片 001.png"
        self.png.write_bytes(cv2.imencode(".png", self.frame)[1].tobytes())
        self.engine = Mock()
        self.engine.run.return_value = outputs(.9)
        self.enterContext(patch.dict(sys.modules, onnxruntime=Mock(__version__="stub")))
        self.enterContext(patch.object(detect, "_session", return_value=(self.engine, "input")))

    def read(self, **kwargs):
        return detect.detect(self.root, self.model, fps=24, **kwargs)

    def test_coordinates_threshold_and_nms(self):
        boxes, points = outputs(.45, .9, .6)
        boxes[0, 2, :4] = boxes[0, 1, :4]
        points[0, 1, 5, 2] = .2
        self.engine.run.return_value = boxes, points
        result = self.read()
        tensor = self.engine.run.call_args.args[1]["input"]
        self.assertEqual(tensor.shape, (1, 3, 640, 640))
        self.assertEqual(tensor.dtype, np.float32)
        self.assertEqual(tensor[0, :, 0, 0].tolist(), [10, 33, 77])
        self.assertEqual(tensor[0, :, 320, 0].tolist(), [114] * 3)
        self.assertEqual((result["width"], result["height"], result["fps"]), (320, 160, 24))
        person, = result["poses"][0]["people"]
        self.assertEqual(person["person_id"], [0])
        xyc = person["pose_keypoints_2d"]
        self.assertEqual(len(xyc), 54)
        order = [0, 5.5, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3]
        self.assertEqual(xyc[::3], [50 + i / 2 for i in order])
        self.assertEqual(xyc[1::3], [10] * 18)
        self.assertAlmostEqual(xyc[5], .2)
        json.dumps(result, allow_nan=False)

    def test_empty_frames_and_outside_shoulder(self):
        boxes, points = outputs(.6, .95)
        points[0, 1, 6, 1] = 320
        for i in (2, 3):
            (self.root / f"回片 {i}.png").write_bytes(self.png.read_bytes())
        self.engine.run.side_effect = [outputs(), outputs(.3), (boxes, points)]
        result = self.read()
        self.assertEqual(result["detection"]["empty_frames"], [0, 1])
        self.assertEqual(result["detection"]["people_per_frame"], [0, 0, 2])
        self.assertEqual(result["poses"][1]["people"], [])
        people = result["poses"][2]["people"]
        self.assertEqual(people[0]["pose_keypoints_2d"][3:9], [0] * 6)

    def test_third_candidate_does_not_force_an_assignment(self):
        self.engine.run.return_value = outputs(.8, .9, .7)
        result = self.read()
        self.assertEqual(result["detection"]["crowded_frames"], [0])
        self.assertEqual(result["detection"]["people_per_frame"], [3])
        self.assertEqual(result["poses"][0]["people"], [])
        self.assertEqual(len(result["poses"][0]["unassigned"]), 3)

    def test_reject_uncertain_inputs(self):
        for result in (outputs(float("nan")), (np.zeros(5), np.zeros(3))):
            self.engine.run.return_value = result
            with self.assertRaisesRegex(ValueError, "frame 0"):
                self.read()
        with self.assertRaisesRegex(ValueError, "fps"):
            detect.detect(self.root, self.model)
        with self.assertRaisesRegex(ValueError, "threshold"):
            self.read(threshold=float("nan"))
        self.png.write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "PNG"):
            self.read()

    def test_provenance(self):
        first = self.read()["detection"]
        self.model.write_bytes(b"other")
        second = self.read()["detection"]
        self.assertNotEqual(first["model_sha256"], second["model_sha256"])
        self.assertEqual(first["source_sha256"], second["source_sha256"])
        self.png.write_bytes(cv2.imencode(".png", self.frame[:, :100])[1].tobytes())
        self.assertNotEqual(first["source_sha256"], self.read()["detection"]["source_sha256"])

    def test_video_clock_and_release(self):
        video = self.root / "clip.mp4"
        video.write_bytes(b"\0\0\0\x18ftypisom")
        for stamps, count, fps, error in [
            ([80, 120], 2, None, None), ([80, 140], 2, None, "VFR"),
            ([0, 0], 2, None, "timestamp"), ([0, 40], 3, None, "decoded"),
            ([0, 40], 2, 24, "fps"),
        ]:
            with self.subTest(stamps=stamps, count=count, fps=fps), patch.object(cv2, "VideoCapture") as open_video:
                cap = open_video.return_value
                cap.get.side_effect = [25., count, *stamps]
                cap.read.side_effect = [(True, self.frame)] * 2 + [(False, None)]
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        detect.detect(video, self.model, fps=fps)
                else:
                    result = detect.detect(video, self.model)
                    self.assertEqual(result["fps"], 25)
                    self.assertEqual(len(result["poses"]), 2)
                    digest = hashlib.sha256(video.read_bytes()).hexdigest()
                    self.assertEqual(result["detection"]["source_sha256"], digest)
                cap.release.assert_called_once()
        video.write_bytes(b"#EXTM3U\n")
        with patch.object(cv2, "VideoCapture") as open_video, self.assertRaises(ValueError):
            detect.detect(video, self.model)
        open_video.assert_not_called()


if __name__ == "__main__":
    unittest.main()
