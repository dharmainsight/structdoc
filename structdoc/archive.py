"""Opt-in, byte-exact snapshots of selected evidence, outside document search."""

import os
import re
import tempfile

from .core import DocumentError, MAX_FILE_BYTES, digest


def _directory(root):
    folder = root / ".structdoc-raw"
    if folder.is_symlink() or folder.resolve() != folder:
        raise DocumentError("Unsafe memory archive path")
    return folder


def load_snapshot(root, key):
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
        raise DocumentError("Invalid snapshot digest")
    path = _directory(root) / key
    if path.is_symlink() or not path.is_file():
        raise DocumentError("Snapshot missing or unsafe")
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES or digest(raw) != key:
        raise DocumentError("Snapshot integrity check failed")
    return raw.decode("utf-8")


def save_snapshots(root, snapshots):
    if not snapshots:
        return
    folder = _directory(root)
    folder.mkdir(mode=0o700, exist_ok=True)
    if not folder.is_dir() or (os.name == "posix" and folder.stat().st_mode & 0o077):
        raise DocumentError("Use a private .structdoc-raw directory (mode 0700)")
    # Also protect archives created in workspaces outside this repository.
    for key, raw in [(".gitignore", b"*\n"), *snapshots.items()]:
        target = folder / key
        if not target.exists():
            # Link only a complete file. A competing writer can never be overwritten.
            fd, name = tempfile.mkstemp(dir=folder)
            try:
                with os.fdopen(fd, "wb") as temp:
                    temp.write(raw)
                    temp.flush()
                    os.fsync(temp.fileno())
                try:
                    os.link(name, target)
                except FileExistsError:
                    pass
            finally:
                os.unlink(name)
        if key == ".gitignore":
            if (target.is_symlink() or not target.is_file() or target.stat().st_size != len(raw)
                    or target.read_bytes() != raw):
                raise DocumentError("Invalid memory archive ignore file")
        else:
            load_snapshot(root, key)
