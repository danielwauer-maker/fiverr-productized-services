"""Fail-closed, cross-process exclusion for one local order.

A lock left by an interrupted process must be removed by the operator after
confirming no operation is running. It is never broken automatically.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

_held = ContextVar('order_locks_held', default=frozenset())


@contextmanager
def order_lock(base: Path):
    base = base.absolute()
    key = str(base)
    if key in _held.get():
        yield
        return
    lock_root = base.parent / '.order-locks'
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
