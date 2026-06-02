"""Smoke test: importing cogvault.__main__ does not crash on Windows consoles."""

import subprocess
import sys


def test_doctor_subprocess_no_unicode_crash(tmp_path):
    """Running `cogvault doctor` via subprocess completes without
    a UnicodeEncodeError on stdout. This covers the cp1252 Windows
    console regression in v0.1.0 where Rich glyphs in doctor output
    hard-crashed the process.
    """
    env = {
        "COGVAULT_HOME": str(tmp_path),
        "PATH": __import__("os").environ.get("PATH", ""),
        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
    }
    # Use python -m to ensure we exercise the __main__.py encoding hook.
    proc = subprocess.run(
        [sys.executable, "-m", "cogvault", "doctor"],
        capture_output=True,
        env=env,
        timeout=60,
    )
    combined = proc.stdout + proc.stderr
    assert b"UnicodeEncodeError" not in combined, combined.decode(errors="replace")


def test_main_module_reconfigures_stdout_encoding():
    """The __main__ module wires sys.stdout.reconfigure (when available)."""
    # Re-import in subprocess and check effective encoding.
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, cogvault.__main__; print(getattr(sys.stdout, 'encoding', '') or '')",
        ],
        capture_output=True,
        timeout=20,
    )
    out = proc.stdout.decode(errors="replace").strip().lower()
    # If reconfigure is available, encoding must be utf-8; otherwise we
    # accept whatever the platform default is (no regression).
    if hasattr(sys.stdout, "reconfigure"):
        assert "utf" in out, out
