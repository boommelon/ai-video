"""Fault injection for file commits. Files and moves are real, encoders are not involved."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from media_tools import stage_outputs


class Recovery(unittest.TestCase):
    def test_double_failure_keeps_last_good_copy_and_continues(self):
        folder = Path(self.enterContext(TemporaryDirectory(prefix="双版 测试 ")))
        paths = [folder/n for n in ("master","preview","audit")]
        for path in paths:
            path.write_bytes(b"old")
        move = Path.replace
        def locked(src,dst):
            if dst == paths[2] or dst == paths[1] and src.read_bytes() == b"old":
                raise PermissionError("lock "+dst.name)
            return move(src,dst)
        with self.assertRaises(OSError) as caught, patch.object(Path,"replace",locked):
            with stage_outputs(paths,replace=True) as files:
                for tmp in files.values():
                    tmp.write_bytes(b"new")
        self.assertEqual([p.read_bytes() for p in paths],[b"old",b"new",b"old"])
        saved, = [p for p in folder.rglob("preview") if p != paths[1]]
        self.assertEqual(saved.read_bytes(),b"old")
        self.assertIn(str(saved), str(caught.exception))
        self.assertIn("lock audit", str(caught.exception))

    @unittest.skipUnless(os.name == "nt", "Windows file sharing semantics")
    def test_open_preview_rolls_back_master_on_windows(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        paths = [folder/name for name in ("master.mp4","preview.mp4","report.json")]
        for path in paths:
            path.write_bytes(b"old")
        with paths[1].open("rb"), self.assertRaises(PermissionError):
            with stage_outputs(paths, replace=True) as files:
                for tmp in files.values():
                    tmp.write_bytes(b"new")
        self.assertEqual([p.read_bytes() for p in paths], [b"old"]*3)

    def test_existing_and_first_write_each_position(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        paths = [folder/n for n in ("master","level","preview","small-level","listen","control")]
        for existing in (False,True):
            if existing:
                for path in paths:
                    path.write_bytes(b"old")
            for locked in paths:
                op = Path.replace if existing else os.link
                def fail(src, dst):
                    if dst == locked:
                        raise PermissionError("locked")
                    return op(src,dst)
                with patch.object(Path if existing else os, "replace" if existing else "link", fail):
                    with self.assertRaisesRegex(PermissionError,"locked"), stage_outputs(paths,replace=existing) as files:
                        for tmp in files.values():
                            tmp.write_bytes(b"new")
                self.assertEqual(list(folder.iterdir()) if not existing else [p.read_bytes() for p in paths],
                                 [b"old"]*6 if existing else [])


if __name__ == "__main__":
    unittest.main()
