"""Local media discovery and staged file delivery. No changes to PATH or environment on import."""

import os
import shutil
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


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


def _check_output(path: Path, replace: bool) -> None:
    if path.is_symlink() or (path.exists() and not (replace and path.is_file())):
        raise ValueError(f"output already exists or unsafe: {path}")


def publish_files(staged: dict[Path, Path], *, replace: bool = False) -> None:
    """Publish only finished files. Undo prior moves if a later one fails."""
    previous = {}
    for dest, src in staged.items():
        _check_output(dest, replace)
        if src.is_symlink() or not src.is_file() or not src.stat().st_size:
            raise ValueError(f"incomplete export: {dest}")
        if replace and dest.exists():
            backup = src.parent / ".previous" / dest.name
            backup.parent.mkdir(exist_ok=True)
            os.link(dest, backup)
            previous[dest] = backup
    published = []
    try:
        for dest, src in staged.items():
            if dest in previous:
                src.replace(dest)
            else:
                # Exclusive creation even if another job just claimed this name.
                os.link(src, dest)
            published.append(dest)
    except OSError:
        for dest in reversed(published):
            if dest in previous:
                previous[dest].replace(dest)
            elif dest.exists() and dest.samefile(staged[dest]):
                dest.unlink()
        raise


@contextmanager
def stage_outputs(targets, *, replace=False):
    """Stage on each target filesystem, then publish together after validation.

    Additional sidecars discovered during rendering may be added to the mapping
    before leaving the context. Each source must be inside a temporary directory.
    """
    with ExitStack() as stack:
        folders = {}
        staged = {}
        for dest in targets:
            _check_output(dest, replace)
            if dest in staged:
                raise ValueError(f"duplicate output: {dest}")
            if dest.parent not in folders:
                dest.parent.mkdir(parents=True, exist_ok=True)
                folder = stack.enter_context(TemporaryDirectory(dir=dest.parent))
                folders[dest.parent] = Path(folder)
            staged[dest] = folders[dest.parent] / dest.name
        yield staged
        publish_files(staged, replace=replace)
