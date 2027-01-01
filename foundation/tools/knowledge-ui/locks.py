"""Advisory locks on POSIX and Windows."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import tempfile

if os.name == "nt":
    from filelock import FileLock, Timeout
else:
    import fcntl


def _user_id() -> str:
    # Windows temporary directories are already per user.
    return str(os.getuid()) if hasattr(os, "getuid") else "user"


@contextmanager
def directory_lock(directory: Path):
    """Block until this process holds the exclusive lock for a directory."""
    if os.name == "nt":
        key = hashlib.sha256(os.path.normcase(directory.resolve()).encode()).hexdigest()[:24]
        with FileLock(Path(tempfile.gettempdir()) / f"knowledge-directory-{key}.lock"):
            yield
        return
    # Lock the directory inode: no extra lock file, stable across os.replace, and
    # shared by processes whose TMPDIR differs (for example a sandboxed agent).
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


@contextmanager
def try_named_lock(name: str):
    """Hold a per-user named lock, or raise BlockingIOError if it is taken."""
    path = Path(tempfile.gettempdir()) / f"{name}-{_user_id()}.lock"
    if os.name == "nt":
        lock = FileLock(path)
        try:
            lock.acquire(timeout=0)
        except Timeout as exc:
            raise BlockingIOError(str(exc)) from exc
        try:
            yield
        finally:
            lock.release()
        return
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)
