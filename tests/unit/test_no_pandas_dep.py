"""Guard: cogvault must not import pandas anywhere -- it's not in [ingest] extras."""

import ast
import pathlib

import pytest

SRC = pathlib.Path(__file__).parent.parent.parent / "src" / "cogvault"


def _python_files():
    return [p for p in SRC.rglob("*.py")]


@pytest.mark.parametrize("path", _python_files(), ids=lambda p: str(p.name))
def test_no_pandas_import(path):
    """Static check: no ``import pandas`` or ``from pandas`` in source.

    pandas isn't listed in pyproject.toml's [ingest] extras (~50MB dep)
    and we shouldn't pull it in transitively just for ``.to_pandas()``
    on a LanceDB result set -- use ``.to_arrow().to_pylist()`` instead.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                assert not n.name.startswith("pandas"), f"{path} imports pandas"
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert not mod.startswith("pandas"), f"{path} imports from pandas"


def test_lance_search_returns_list_of_dicts(tmp_path):
    """Sanity: search() still returns list[dict] after pandas removal."""
    import numpy as np

    from cogvault.storage.lance_repo import LanceRepo

    r = LanceRepo(tmp_path / "lance")
    r.init(dim=4)
    r.upsert(
        [
            {"chunk_id": 1, "vector": np.array([1.0, 0, 0, 0], dtype="float32"), "source_id": 10},
        ]
    )
    hits = r.search(np.array([1.0, 0, 0, 0], dtype="float32"), k=1)
    assert isinstance(hits, list)
    assert hits and isinstance(hits[0], dict)
    assert hits[0]["chunk_id"] == 1
