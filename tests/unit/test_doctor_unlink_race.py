"""Doctor write-probe must tolerate unlink failures (AV / file locker race)."""

from pathlib import Path

from cogvault.doctor.checks import check_brain_home_writable


def test_unlink_failure_does_not_fail_check(tmp_path, monkeypatch):
    """If write succeeds but unlink raises (AV scanner / locked file),
    the check should still report ok -- the directory IS writable.

    Pre-fix #11: unlink failure surfaced as 'fail' even with a healthy home.
    """
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))

    orig_unlink = Path.unlink

    def boom(self, *a, **k):
        if self.name == ".write-probe":
            raise OSError(13, "simulated locked file")
        return orig_unlink(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", boom)

    result = check_brain_home_writable()
    assert result.status == "ok", (result.status, result.detail)


def test_writable_home_normal_path(tmp_path, monkeypatch):
    """Sanity: when nothing is wonky, the check reports ok and cleans up."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    result = check_brain_home_writable()
    assert result.status == "ok"
    # Probe file should have been cleaned up.
    assert not (tmp_path / ".write-probe").exists()
