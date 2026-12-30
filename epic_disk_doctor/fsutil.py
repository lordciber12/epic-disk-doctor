# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Small filesystem helpers: iterative size walker, atomic writes, moves.

Nothing here follows symlinks, and nothing here deletes user data. The only
removal call is the cleanup of our own temporary file after a failed atomic
write (marked TEMP-CLEANUP, whitelisted by the tests).
"""
import os
import shutil
import stat
import tempfile
from datetime import datetime, timezone

_REPARSE = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT (Windows junctions/symlinks)


def utc_stamp(now=None):
    now = now or datetime.now(timezone.utc)
    return now.strftime("%Y%m%dT%H%M%SZ")


def is_link_like(st):
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & _REPARSE)


def list_dir(path):
    """Directory entries, or [] when unreadable. Never raises."""
    try:
        with os.scandir(path) as it:
            return list(it)
    except OSError:
        return []


def is_real_dir(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISDIR(st.st_mode) and not is_link_like(st)


def dir_size(path):
    """Total bytes of regular files below path. Iterative, symlink-safe,
    tolerant of permission errors. Uses stat only (never opens files)."""
    total = 0
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            it = os.scandir(current)
        except OSError:
            continue
        with it:
            while True:
                try:
                    entry = next(it)
                except StopIteration:
                    break
                except OSError:
                    break
                try:
                    st = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if is_link_like(st):
                    continue
                if stat.S_ISDIR(st.st_mode):
                    stack.append(entry.path)
                elif stat.S_ISREG(st.st_mode):
                    total += st.st_size
    return total


def path_size(path):
    try:
        st = os.lstat(path)
    except OSError:
        return 0
    if is_link_like(st):
        return 0
    if stat.S_ISDIR(st.st_mode):
        return dir_size(path)
    return st.st_size


def atomic_write_bytes(path, data):
    """Write data to a temp file next to path, fsync, then os.replace."""
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".edd-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            shutil.copymode(path, tmp)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)  # TEMP-CLEANUP
        except OSError:
            pass
        raise


def atomic_write_bytes_new(path, data):
    """Create a NEW file (never replaces an existing one)."""
    if os.path.lexists(path):
        raise FileExistsError(path)
    atomic_write_bytes(path, data)


def move_path(src, dst):
    """Move src to dst, never overwriting. Same-volume rename when possible;
    otherwise shutil.move (copy, then the stdlib removes the source)."""
    if os.path.lexists(dst):
        raise FileExistsError(dst)
    parent = os.path.dirname(dst)
    if parent:
        os.makedirs(parent, exist_ok=True)
    try:
        os.rename(src, dst)
    except OSError:
        shutil.move(src, dst)
