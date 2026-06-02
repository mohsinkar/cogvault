"""Guard: every persisted .json artifact uses orjson.OPT_INDENT_2.

Pre-fix (#13 follow-up), some failure-path writes shipped compact JSON
while success-path writes were indented -- making diffing job results
painful and inconsistent. This test scans the source for orjson.dumps
calls that write to *.json files and asserts OPT_INDENT_2 is present.
"""

import re
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent.parent / "src" / "cogvault"

# Files known to write *.json artifacts persistently (not stdout output).
JSON_WRITER_FILES = [
    SRC / "cli" / "ingest.py",
    SRC / "graph" / "builder.py",
    SRC / "jobs" / "cogvaultctl.py",
    SRC / "jobs" / "model.py",
    SRC / "storage" / "registry.py",
]


@pytest.mark.parametrize("path", JSON_WRITER_FILES, ids=lambda p: p.name)
def test_json_artifact_writers_use_indent2(path):
    """Every orjson.dumps that feeds a write_bytes / write_atomic to disk
    must specify option=orjson.OPT_INDENT_2 so on-disk JSON is diff-able."""
    src = path.read_text(encoding="utf-8")
    # Find all blocks of write_atomic(...) or write_bytes(orjson.dumps(...))
    # and assert OPT_INDENT_2 appears inside the dumps call. Heuristic but
    # tight enough to catch the failure-mode that motivated this guard.
    # Find every orjson.dumps(...) call by walking balanced parens.
    calls = []
    for m in re.finditer(r"orjson\.dumps\s*\(", src):
        i = m.end()
        depth = 1
        while i < len(src) and depth:
            ch = src[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            i += 1
        calls.append((m.start(), src[m.start() : i]))

    # Find every persistent write call (write_bytes / write_atomic / write_text)
    # whose first argument span contains an orjson.dumps. Heuristic: take 800
    # chars after the call site and require an orjson.dumps near it.
    write_re = re.compile(r"(write_bytes|write_atomic|write_text)\s*\(")
    found = 0
    for m in write_re.finditer(src):
        window = src[m.end() : m.end() + 800]
        if "orjson.dumps" not in window:
            continue
        # Locate the orjson.dumps inside this write and verify OPT_INDENT_2
        # is in its argument list.
        for start, call in calls:
            if m.end() <= start <= m.end() + 800:
                assert "OPT_INDENT_2" in call, (
                    f"{path.name}: write near offset {m.start()} uses "
                    f"orjson.dumps without OPT_INDENT_2: {call[:200]}"
                )
                found += 1
                break
    assert found > 0, f"{path.name}: no JSON-write call sites found"
