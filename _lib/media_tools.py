"""Local media discovery and staged file delivery. No changes to PATH or environment on import."""

import os
import shutil
from pathlib import Path

if __package__:
    from .file_delivery import publish_files, stage_outputs
else:
    from file_delivery import publish_files, stage_outputs


def find_ffmpeg() -> str:
    """Use the same binary for measurement, rendering and export on a fresh clone."""
    override = os.getenv("FFMPEG")
    if override:
        return override
    binary = shutil.which(os.path.expanduser("~/bin/ffmpeg")) or shutil.which("ffmpeg")
    if binary:
        return binary
    try:
        from imageio_ffmpeg import get_ffmpeg_exe

        return get_ffmpeg_exe()
    except (ImportError, OSError, RuntimeError):
        # Metadata-only operations can still run without an installed encoder.
        return "ffmpeg"


def find_chrome() -> Path:
    override = os.getenv("CHROME_PATH")
    names = (
        [override] if override else ["chromium", "google-chrome", "chromium-browser", "chrome", "msedge"]
    )
    for name in names:
        found = shutil.which(name)
        if found:
            return Path(found).resolve()
    if not override:
        cache = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH", Path.home() / ".cache/ms-playwright"))
        for path in sorted(cache.glob("chromium-*/chrome-*/chrome"), reverse=True):
            if path.is_file() and os.access(path, os.X_OK):
                return path
    raise FileNotFoundError("Set CHROME_PATH to the Chrome or Chromium executable.")


def playwright_options(chromium) -> dict:
    """Use explicit or installed browsers only. Preserve the system Chrome fallback."""
    if os.getenv("CHROME_PATH"):
        return {"executable_path": str(find_chrome())}
    if Path(chromium.executable_path).is_file():
        return {"executable_path": chromium.executable_path}
    try:
        return {"executable_path": str(find_chrome())}
    except FileNotFoundError:
        # Playwright can also have just a headless shell installed.
        return {"channel": "chrome"} if os.name == "nt" else {}
