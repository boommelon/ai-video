"""Stage related files on their target volumes. No publication outside local disk."""
from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp


def _check_target(path, replace):
    if path.is_symlink() or (path.exists() and not (replace and path.is_file())):
        raise ValueError(f"output already exists or unsafe: {path}")


def publish_files(staged: dict[Path, Path], *, replace=False):
    """Rollback a failed batch, keeping locked originals outside disposable workspaces.

    Each individual replace is atomic. This is not isolation from other writers
    or crash recovery. Callers must serialize concurrent replacements.
    """
    targets = {p.resolve() for p in staged}
    if len(targets) != len(staged) or any(p.resolve() in targets for p in staged.values()):
        raise ValueError("overlapping outputs or sources")
    for dest, src in staged.items():
        _check_target(dest, replace)
        if src.is_symlink() or not src.is_file() or not src.stat().st_size:
            raise ValueError(f"incomplete export: {dest}")
    saved, folders, installed = {}, {}, {}
    keep = set()
    try:
        for dest in staged:
            if replace and dest.exists():
                if dest.parent not in folders:
                    folders[dest.parent] = Path(mkdtemp(prefix=".recovery-", dir=dest.parent))
                backup = folders[dest.parent] / dest.name
                os.link(dest, backup)
                saved[dest] = backup
        for dest, src in staged.items():
            stamp = src.stat()
            if dest in saved:
                if dest.is_symlink() or not dest.samefile(saved[dest]):
                    raise FileExistsError(f"output changed: {dest}")
                src.replace(dest)
            else:
                os.link(src, dest)
            installed[dest] = stamp
    except BaseException as cause:
        problems = []
        for dest in reversed(installed):
            backup = saved.get(dest)
            try:
                if dest.is_symlink() or (dest.exists() and not os.path.samestat(
                        dest.stat(), installed[dest])):
                    raise FileExistsError(f"output changed: {dest}")
                if backup:
                    backup.replace(dest)
                else:
                    dest.unlink(missing_ok=True)
            except OSError as error:
                if backup:
                    keep.add(backup)
                problems.append(f"{dest}: {error}" + (f" (original: {backup})" if backup else ""))
        if problems:
            raise OSError(f"commit failed ({cause}), incomplete rollback: " + " | ".join(problems)) from cause
        raise
    finally:
        for backup in saved.values():
            if backup not in keep:
                backup.unlink(missing_ok=True)
        for folder in folders.values():
            if not any(p.parent == folder for p in keep):
                folder.rmdir()


@contextmanager
def stage_outputs(targets, *, replace=False):
    """Callers can add staged sidecars before publication."""
    with ExitStack() as stack:
        work, staged = {}, {}
        for dest in targets:
            _check_target(dest, replace)
            if dest in staged:
                raise ValueError(f"duplicate output: {dest}")
            if dest.parent not in work:
                dest.parent.mkdir(parents=True, exist_ok=True)
                temp = stack.enter_context(TemporaryDirectory(dir=dest.parent))
                work[dest.parent] = Path(temp)
            staged[dest] = work[dest.parent] / dest.name
        yield staged
        publish_files(staged, replace=replace)
