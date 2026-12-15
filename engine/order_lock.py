"""Fail-closed, cross-process exclusion for one local order.

A lock left by an interrupted process must be removed by the operator after
confirming no operation is running. It is never broken automatically.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import os

_held = ContextVar('order_locks_held', default=frozenset())


def holds_order_lock(base: Path) -> bool:
    return os.path.normcase(os.path.abspath(base)) in _held.get()


@contextmanager
def order_lock(base: Path):
    base = Path(os.path.abspath(base))
    key = os.path.normcase(str(base))
    if key in _held.get():
        yield
        return
    lock_root = base.parent / '.order-locks'
    for path in (base.parent, base, lock_root):
        if path.is_symlink():
            raise ValueError('Unsafe order or lock path')
        if path.exists():
            info = path.lstat()
            if path.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('Unsafe order or lock path')
    lock_root.mkdir(parents=True, exist_ok=True)
    lock = lock_root / base.name
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise BlockingIOError('Another order operation is in progress') from exc
    token = _held.set(_held.get() | {key})
    try:
        yield
    finally:
        _held.reset(token)
        lock.rmdir()
