"""Food web — schema v10, written only when a food-web field is used."""
from __future__ import annotations

import logging

from sespy import data_structure
from sespy.data_structure import (
    PROJECT_SCHEMA_VERSION,
    SCHEMA_MIN_READER,
    Connection,
    Element,
    IsaData,
    Project,
    has_food_web_marks,
)


def _project(*, marked: bool) -> Project:
    isa = IsaData(
        elements=[
            Element("MPF1", "Prey", "Marine Processes & Functioning", food_web=marked),
            Element("MPF2", "Predator", "Marine Processes & Functioning", food_web=marked),
        ],
        connections=[Connection("MPF1", "MPF2",
                                feeding="target_eats_source" if marked else "")],
    )
    return Project.from_isa(isa)


def _raw(isa_data, schema=9):
    return {"metadata": {"name": "P", "schema_version": schema}, "isa_data": isa_data}


def test_schema_10_and_floor():
    assert PROJECT_SCHEMA_VERSION == 10
    assert SCHEMA_MIN_READER[10] == "1.22.0"
    assert SCHEMA_MIN_READER[9] == "1.16.0"


def test_round_trip_keeps_marks():
    p = _project(marked=True)
    back = Project.from_dict(p.to_dict())
    assert back.isa_data == p.isa_data
    assert back.to_dict() == p.to_dict()
    assert back.isa_data.elements[0].food_web is True
    assert back.isa_data.connections[0].feeding == "target_eats_source"


def test_marked_project_writes_schema_10():
    d = _project(marked=True).to_dict()
    assert d["metadata"]["schema_version"] == 10
    assert d["metadata"]["min_sespy_version"] == "1.22.0"


def test_unmarked_project_writes_schema_9():
    d = _project(marked=False).to_dict()
    assert d["metadata"]["schema_version"] == 9
    assert d["metadata"]["min_sespy_version"] == "1.16.0"
    for e in d["isa_data"]["elements"]:
        assert "food_web" not in e
    for c in d["isa_data"]["connections"]:
        assert "feeding" not in c


def test_has_food_web_marks():
    assert has_food_web_marks(_project(marked=True).isa_data)
    assert not has_food_web_marks(_project(marked=False).isa_data)
    only_conn = IsaData(
        elements=[Element("A", "a", "Drivers")],
        connections=[Connection("A", "A", feeding="source_eats_target")])
    assert has_food_web_marks(only_conn)
    only_el = IsaData(elements=[Element("A", "a", "Drivers", food_web=True)])
    assert has_food_web_marks(only_el)


def test_old_file_loads_without_marks():
    p = Project.from_dict(_raw({
        "elements": [{"id": "A", "label": "a", "type": "Drivers"}],
        "connections": [{"source": "A", "target": "A"}]}))
    assert p.isa_data.elements[0].food_web is False
    assert p.isa_data.connections[0].feeding == ""


def test_unknown_feeding_value_is_dropped(caplog):
    raw = _raw({
        "elements": [{"id": "A", "label": "a", "type": "Drivers"}],
        "connections": [{"source": "A", "target": "A", "feeding": "eats"}]}, schema=10)
    with caplog.at_level(logging.WARNING, logger=data_structure.__name__):
        p = Project.from_dict(raw)
    assert p.isa_data.connections[0].feeding == ""
    assert any("feeding" in r.getMessage() for r in caplog.records)


def test_non_bool_food_web_loads_false(caplog):
    raw = _raw({"elements": [{"id": "A", "label": "a", "type": "Drivers",
                              "food_web": "yes"}], "connections": []}, schema=10)
    with caplog.at_level(logging.WARNING, logger=data_structure.__name__):
        p = Project.from_dict(raw)
    assert p.isa_data.elements[0].food_web is False
    assert any("food_web" in r.getMessage() for r in caplog.records)


def test_newer_build_stamp_resets_to_output_floor():
    # A newer-build file keeps the reset-to-floor rule; the floor follows the output schema.
    p = _project(marked=False).replace(newer_build={"schema": 99, "schema_max": 10})
    assert p.to_dict()["metadata"]["min_sespy_version"] == "1.16.0"
    p = _project(marked=True).replace(newer_build={"schema": 99, "schema_max": 10})
    assert p.to_dict()["metadata"]["min_sespy_version"] == "1.22.0"


def test_clearing_all_marks_returns_to_schema_9_and_floor():
    saved = _project(marked=True).to_dict()
    assert saved["metadata"]["schema_version"] == 10
    back = Project.from_dict(saved)
    for e in back.isa_data.elements:
        e.food_web = False
    for c in back.isa_data.connections:
        c.feeding = ""
    out = back.to_dict()
    assert out["metadata"]["schema_version"] == 9
    assert out["metadata"]["min_sespy_version"] == "1.16.0"


def test_schema_10_payload_is_newer_build_for_a_1_21_reader(monkeypatch):
    raw = _project(marked=True).to_dict()
    monkeypatch.setattr(data_structure, "_running_version", lambda: "1.21.1")
    assert data_structure.newer_build_info(raw) == {
        "min_version": SCHEMA_MIN_READER[10], "running": "1.21.1"}
