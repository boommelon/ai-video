"""Regression for discovery on the no-media Python installation."""
from pathlib import Path
import subprocess
import sys
import unittest


class ImportTest(unittest.TestCase):
    def test_metadata_is_available_without_rendering_packages(self):
        check = ("import visual_atoms as v, sys\n"
                 "assert 'get_skin' in v.__all__\n"
                 "assert 'numpy' not in sys.modules and 'PIL' not in sys.modules\n")
        subprocess.run([sys.executable, "-S", "-c", check], cwd=Path(__file__).parent, check=True)
        # unittest iterates dir(package) and resolves each name while scanning.
        subprocess.run([sys.executable, "-S", "-m", "unittest", "discover",
                        "-s", "_lib", "-p", "test_trend_radar.py"],
                       cwd=Path(__file__).parents[1], capture_output=True, check=True)

    def test_named_and_star_exports(self):
        try:
            import numpy, PIL  # noqa: F401
        except ImportError:
            self.skipTest("optional media dependencies not installed")
        import visual_atoms
        from visual_atoms import get_skin, skins_py
        self.assertIs(get_skin, skins_py.get_skin)
        names = {}
        exec("from visual_atoms import *", names)
        self.assertTrue(all(callable(names[name]) for name in visual_atoms.__all__))
