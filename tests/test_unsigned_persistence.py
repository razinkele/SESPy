"""Evidenced polarity (#41), persistence: a connection without a `+`/`-` sign
is never written, and a loaded one is left out and reported.

Write side: `Project.to_dict` skips any connection whose polarity is not
`+`/`-` and logs an ERROR naming it. Load side: `_isa_from_dict` applies the
same rule, logs a WARNING and hands the rows to `Project.unsigned_on_load`
(one load only). An absent polarity key still loads as `+` (D3).
"""
from __future__ import annotations

import importlib.util
import json
import logging
from pathlib import Path

import pytest

from sespy import autosave
from sespy.data_structure import (
    Connection,
    Element,
    IsaData,
    Project,
    UnsignedRow,
    _file_schema,
    _isa_from_dict,
    load_sample,
)
from sespy.persistent_storage import (
    load_project,
    project_to_bytes,
    save_project_atomic,
    validate_project_payload,
)

LOGGER = "sespy.data_structure"
REPO_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIR = REPO_ROOT / "tests" / "fixtures" / "golden_1_24_0"
TOKEN = "0f8c2a4e-1b7d-4c3e-9a55-6d2e8f1a0b3c"


def _goldens_script():
    spec = importlib.util.spec_from_file_location(
        "capture_polarity_goldens", REPO_ROOT / "scripts" / "capture_polarity_goldens.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GOLDENS = _goldens_script()


def _elements() -> list[Element]:
    return [Element(id="A", label="Alpha", type="Drivers"),
            Element(id="B", label="Beta", type="Activities"),
            Element(id="C", label="Gamma", type="Pressures")]


def _project(*, unsigned_extra: dict | None = None) -> Project:
    """A-B signed; B-C unsigned (with optional extra fields)."""
    conns = [Connection("A", "B", "+"),
             Connection("B", "C", None, **(unsigned_extra or {}))]
    return Project.from_isa(IsaData(elements=_elements(), connections=conns))


def _signed_only() -> Project:
    return Project.from_isa(IsaData(elements=_elements(),
                                    connections=[Connection("A", "B", "+")]))


def _raw(connections: list[dict]) -> dict:
    return {
        "metadata": {"name": "t", "schema_version": 12},
        "isa_data": {
            "elements": [{"id": e.id, "label": e.label, "type": e.type}
                         for e in _elements()],
            "connections": connections,
        },
    }


def _errors_naming(caplog, src: str, tgt: str) -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.ERROR and src in r.getMessage()
            and tgt in r.getMessage()]


# ---- write side ------------------------------------------------------------

def test_to_dict_skips_unsigned_and_logs(caplog):
    caplog.set_level(logging.ERROR, logger=LOGGER)
    out = _project().to_dict()
    pairs = [(c["source"], c["target"]) for c in out["isa_data"]["connections"]]
    assert pairs == [("A", "B")]
    assert _errors_naming(caplog, "B", "C")


def test_save_paths_never_write_null(tmp_path, caplog):
    caplog.set_level(logging.ERROR, logger=LOGGER)
    path = tmp_path / "p.json"
    save_project_atomic(_project(), path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    from_bytes = json.loads(project_to_bytes(_project()).decode("utf-8"))
    for doc in (saved, from_bytes):
        conns = doc["isa_data"]["connections"]
        assert [(c["source"], c["target"]) for c in conns] == [("A", "B")]
        assert all(c["polarity"] in ("+", "-") for c in conns)
    assert len(_errors_naming(caplog, "B", "C")) == 2


def test_skip_keeps_schema_stamp():
    # The unsigned row carries a weight and a feeding mark: kept, either would
    # raise the stamp. Left out, the stamp is that of the signed-only project.
    out = _project(unsigned_extra={"weight": 0.5,
                                   "feeding": "target_eats_source"}).to_dict()
    ref = _signed_only().to_dict()
    for key in ("schema_version", "min_sespy_version"):
        assert out["metadata"][key] == ref["metadata"][key]


def test_saved_connection_has_no_polarity_source_key(tmp_path):
    path = tmp_path / "p.json"
    save_project_atomic(_signed_only(), path)
    for c in json.loads(path.read_text(encoding="utf-8"))["isa_data"]["connections"]:
        assert "polarity_source" not in c


# ---- load side -------------------------------------------------------------

NULL_ROWS = [{"source": "A", "target": "B", "polarity": "+"},
             {"source": "B", "target": "C", "polarity": None}]


def _assert_left_out(project: Project, caplog) -> None:
    assert [(c.source, c.target) for c in project.isa_data.connections] == [("A", "B")]
    assert [(c.source, c.target, c.polarity) for c in project.unsigned_on_load] == [
        ("B", "C", None)]
    assert any(r.levelno == logging.WARNING and "B" in r.getMessage()
               and "C" in r.getMessage() for r in caplog.records)


def test_null_polarity_left_out_on_load(tmp_path, caplog, monkeypatch):
    caplog.set_level(logging.WARNING, logger=LOGGER)
    raw = _raw(NULL_ROWS)
    _assert_left_out(Project.from_dict(raw), caplog)

    caplog.clear()
    path = tmp_path / "p.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    _assert_left_out(load_project(path), caplog)

    caplog.clear()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    apath = autosave.autosave_path(TOKEN)
    apath.parent.mkdir(parents=True, exist_ok=True)
    apath.write_text(json.dumps(raw), encoding="utf-8")
    recovered = autosave.read_autosave(token=TOKEN)
    assert recovered is not None
    _assert_left_out(recovered, caplog)


def test_bad_polarity_string_left_out_like_null(caplog):
    caplog.set_level(logging.WARNING, logger=LOGGER)
    raw = _raw([NULL_ROWS[0], {"source": "B", "target": "C", "polarity": "positive"}])
    _assert_left_out(Project.from_dict(raw), caplog)


def test_missing_key_loads_plus_and_logs_count(caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    raw = _raw([{"source": "A", "target": "B"}, {"source": "B", "target": "C"},
                {"source": "A", "target": "C", "polarity": "-"}])
    p = Project.from_dict(raw)
    assert [c.polarity for c in p.isa_data.connections] == ["+", "+", "-"]
    assert p.unsigned_on_load == []
    lines = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO
             and "no polarity key" in r.getMessage()]
    assert lines == ["2 connections had no polarity key and were loaded as +"]


def test_load_sample_drops_null_and_logs(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger=LOGGER)
    path = tmp_path / "sample.json"
    path.write_text(json.dumps(_raw(NULL_ROWS)["isa_data"]), encoding="utf-8")
    isa = load_sample(path)
    assert [(c.source, c.target) for c in isa.connections] == [("A", "B")]
    assert any(r.levelno == logging.WARNING and "B" in r.getMessage()
               and "C" in r.getMessage() for r in caplog.records)


def test_unsigned_on_load_is_per_load():
    p = Project.from_dict(_raw(NULL_ROWS))
    assert len(p.unsigned_on_load) == 1
    assert p.replace().unsigned_on_load == []
    assert p.replace(stakeholders=[]).unsigned_on_load == []
    assert p.with_modified_now().unsigned_on_load == []
    assert Project.from_isa(p.isa_data).unsigned_on_load == []
    assert p.unsigned_on_load and len(p.unsigned_on_load) == 1   # original untouched


def test_unsigned_on_load_not_compared_or_serialised():
    p = Project.from_dict(_raw(NULL_ROWS))
    q = p.replace()
    assert p == q
    assert "unsigned_on_load" not in json.dumps(p.to_dict())


def test_validate_payload_still_rejects_bad_non_null():
    res = validate_project_payload(
        _raw([{"source": "A", "target": "B", "polarity": "x"}]))
    assert not res.valid
    assert any("polarity" in e for e in res.errors)
    assert res.unsigned == []


def test_validate_payload_fills_unsigned_with_positions():
    raw = _raw([
        {"source": "A", "target": "B", "polarity": "+"},
        {"source": "B", "target": "C", "polarity": None},
        {"source": "A", "target": "C"},                       # absent key: "+"
        {"source": "C", "target": "A", "polarity": None},
        {"source": "C", "target": "B", "polarity": "-"},
    ])
    res = validate_project_payload(raw)
    assert res.valid
    assert [(u.position, u.connection.source, u.connection.target)
            for u in res.unsigned] == [(1, "B", "C"), (3, "C", "A")]
    assert all(isinstance(u, UnsignedRow) and u.connection.polarity is None
               for u in res.unsigned)
    assert [(c.source, c.target, c.polarity) for c in res.project.isa_data.connections] == [
        ("A", "B", "+"), ("A", "C", "+"), ("C", "B", "-")]


def test_validate_payload_empty_isa_data_with_flat_null_row_does_not_raise():
    # The validator falls back to the flat shape when isa_data is empty ({}),
    # but from_dict reads the empty isa_data. Positions must come from the
    # list from_dict read, so this returns a result instead of raising.
    raw = {
        "metadata": {"name": "p"},
        "isa_data": {},
        "elements": [{"id": "A", "label": "A", "type": "Drivers"},
                     {"id": "B", "label": "B", "type": "Activities"}],
        "connections": [{"source": "A", "target": "B", "polarity": None}],
    }
    res = validate_project_payload(raw)
    assert res.unsigned == []


def test_unsigned_row_is_frozen():
    row = UnsignedRow(0, Connection("A", "B", None))
    with pytest.raises(AttributeError):
        row.position = 1


# ---- old projects ----------------------------------------------------------

CORPUS = GOLDENS.corpus()


def test_golden_corpus_complete():
    assert len(CORPUS) == 12
    assert sorted(GOLDENS.golden_name(p) for p in CORPUS) == sorted(
        p.name for p in GOLDEN_DIR.glob("*.json"))


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: GOLDENS.golden_name(p))
def test_old_projects_round_trip_unchanged(path):
    stored = (GOLDEN_DIR / GOLDENS.golden_name(path)).read_text(encoding="utf-8")
    assert GOLDENS.golden_text(path) == stored
    raw = json.loads(path.read_text(encoding="utf-8"))
    if path == GOLDENS.SAMPLE:
        left_out: list[Connection] = []
        _isa_from_dict(raw, schema=_file_schema(raw), left_out=left_out)
        assert left_out == []
    else:
        assert Project.from_dict(raw).unsigned_on_load == []
