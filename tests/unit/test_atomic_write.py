"""Tests for atomic file-write helper used by config + registry."""

import os
import threading

import pytest

from cogvault.storage.atomic import write_atomic


def test_write_atomic_creates_file(tmp_path):
    target = tmp_path / "a.bin"
    write_atomic(target, b"hello")
    assert target.read_bytes() == b"hello"


def test_write_atomic_creates_parent_dirs(tmp_path):
    target = tmp_path / "nested" / "deeper" / "out.json"
    write_atomic(target, b'{"k":1}')
    assert target.read_bytes() == b'{"k":1}'


def test_write_atomic_overwrites_existing(tmp_path):
    target = tmp_path / "a.bin"
    target.write_bytes(b"old")
    write_atomic(target, b"new")
    assert target.read_bytes() == b"new"


def test_write_atomic_leaves_no_tmp_on_success(tmp_path):
    target = tmp_path / "a.bin"
    write_atomic(target, b"ok")
    leftovers = [p for p in tmp_path.iterdir() if p.suffix == ".tmp"]
    assert not leftovers, leftovers


def test_write_atomic_cleans_tmp_on_failure(tmp_path, monkeypatch):
    """If os.replace fails, the temp file must not linger."""
    target = tmp_path / "a.bin"

    def boom(*a, **k):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        write_atomic(target, b"data")
    leftovers = [p for p in tmp_path.iterdir() if p.suffix == ".tmp"]
    assert not leftovers, leftovers


def test_write_atomic_concurrent_writes_no_corruption(tmp_path):
    """Two threads racing to write the same file produce either A or B,
    never a corrupted/partial mix. On Windows ``os.replace`` may raise
    PermissionError under contention; either outcome is acceptable as long
    as the on-disk file is one of the intact blobs (never a torn write)."""
    target = tmp_path / "race.bin"
    blob_a = b"A" * 4096
    blob_b = b"B" * 4096
    start = threading.Event()
    errors: list[BaseException] = []

    def w(blob):
        start.wait()
        for _ in range(20):
            try:
                write_atomic(target, blob)
            except OSError as e:
                # Windows: a concurrent replace may briefly fail with
                # PermissionError. The invariant we care about is no torn
                # write -- that still holds.
                errors.append(e)

    threads = [
        threading.Thread(target=w, args=(blob_a,)),
        threading.Thread(target=w, args=(blob_b,)),
    ]
    for t in threads:
        t.start()
    start.set()
    for t in threads:
        t.join()

    final = target.read_bytes()
    assert final in (blob_a, blob_b), "atomic write produced a partial file"
