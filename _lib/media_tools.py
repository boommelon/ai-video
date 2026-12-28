"""Shared local FFmpeg discovery. No changes to PATH or environment on import."""
import os
import shutil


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
