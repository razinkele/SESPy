"""Schema v11: optional numeric Connection.weight."""
from __future__ import annotations

from sespy.data_structure import (
    PROJECT_SCHEMA_VERSION,
    SCHEMA_MIN_READER,
    Connection,
    Element,
    IsaData,
    Project,
    _isa_from_dict,
    load_sample,
)
from sespy.persistent_storage import validate_project_payload


def _isa(**conn_kw):
    return IsaData(
        elements=[Element("a", "A", "Drivers"), Element("b", "B", "Pressures")],
        connections=[Connection("a", "b", **conn_kw)],
    )


def _payload_with_connection_weight(weight, schema=PROJECT_SCHEMA_VERSION):
    conn = {"source": "a", "target": "b", "polarity": "+", "strength": "medium",
            "confidence": 3, "delay": "immediate", "ratings": [], "weight": weight}
    return {
        "metadata": {"name": "P", "schema_version": schema},
        "isa_data": {
            "elements": [
                {"id": "a", "label": "A", "type": "Drivers"},
                {"id": "b", "label": "B", "type": "Pressures"},
            ],
            "connections": [conn],
        },
    }


def test_schema_11_and_floor():
    assert PROJECT_SCHEMA_VERSION == 11
    assert SCHEMA_MIN_READER[11] == "1.23.0"
    assert SCHEMA_MIN_READER[10] == "1.22.0"


def test_weight_round_trip():
    back = Project.from_dict(Project.from_isa(_isa(weight=0.37)).to_dict()).isa_data
    assert back.connections[0].weight == 0.37


def test_unset_weight_not_serialised():
    d = Project.from_isa(_isa()).to_dict()
    assert "weight" not in d["isa_data"]["connections"][0]


def test_zero_weight_is_kept():
    # 0.0 is a value, not absence
    d = Project.from_isa(_isa(weight=0.0)).to_dict()
    assert d["isa_data"]["connections"][0]["weight"] == 0.0
    assert Project.from_dict(d).isa_data.connections[0].weight == 0.0


def test_v9_connections_round_trip_unchanged():
    # a v9 payload without weights: from_dict -> to_dict gives the same connection dicts
    raw = _payload_with_connection_weight(None, schema=9)
    del raw["isa_data"]["connections"][0]["weight"]
    before = raw["isa_data"]["connections"]
    after = Project.from_dict(raw).to_dict()["isa_data"]["connections"]
    assert after == before
    assert Project.from_dict(raw).isa_data.connections[0].weight is None


def test_weight_in_pre_v11_file_ignored():
    # a schema-9 or schema-10 payload whose connection carries a foreign "weight" loads with
    # weight None, and validation does not reject it
    for schema in (9, 10):
        for foreign in (-3, "strong", 0.5):
            raw = _payload_with_connection_weight(foreign, schema=schema)
            res = validate_project_payload(raw)
            assert res.valid, res.errors
            assert Project.from_dict(raw).isa_data.connections[0].weight is None


def test_missing_schema_stamp_ignores_weight():
    raw = _payload_with_connection_weight(0.5)
    del raw["metadata"]["schema_version"]
    assert Project.from_dict(raw).isa_data.connections[0].weight is None


def test_valid_weights_pass_validation():
    for good in (None, 0, 0.0, 2, 0.37):
        res = validate_project_payload(_payload_with_connection_weight(good))
        assert res.valid, (good, res.errors)


def test_invalid_weight_fails_validation():
    for bad in (-1, float("nan"), float("inf"), "x", True):
        res = validate_project_payload(_payload_with_connection_weight(bad))
        assert not res.valid and "connection[0] has invalid weight" in res.errors[0]


def test_huge_int_weight_is_a_validation_error_not_a_crash():
    for bad in (10**400, -(10**400)):
        res = validate_project_payload(_payload_with_connection_weight(bad))
        assert not res.valid and "connection[0] has invalid weight" in res.errors[0]


def test_loader_treats_overflowing_int_weight_as_none():
    for bad in (10**400, -(10**400)):
        raw = _payload_with_connection_weight(bad)["isa_data"]
        assert _isa_from_dict(raw, schema=11).connections[0].weight is None


def _sample_json(tmp_path, weight, schema=None):
    import json
    conn = {"source": "a", "target": "b", "polarity": "+", "weight": weight}
    raw = {"elements": [{"id": "a", "label": "A", "type": "Drivers"},
                        {"id": "b", "label": "B", "type": "Pressures"}],
           "connections": [conn]}
    if schema is not None:
        raw["metadata"] = {"schema_version": schema}
    p = tmp_path / "sample.json"
    p.write_text(json.dumps(raw), encoding="utf-8")
    return p


def test_load_sample_ignores_weight_in_unstamped_file(tmp_path):
    assert load_sample(_sample_json(tmp_path, 0.5)).connections[0].weight is None
    assert load_sample(_sample_json(tmp_path, 0.5, 9)).connections[0].weight is None
    assert load_sample(_sample_json(tmp_path, 0.5, 10)).connections[0].weight is None


def test_load_sample_keeps_weight_in_schema_11_file(tmp_path):
    assert load_sample(_sample_json(tmp_path, 0.5, 11)).connections[0].weight == 0.5


def _stamp(isa):
    meta = Project.from_isa(isa).to_dict()["metadata"]
    return meta["schema_version"], meta["min_sespy_version"]


def _food_web_isa(**conn_kw):
    return IsaData(
        elements=[Element("a", "A", "Marine Processes & Functioning", food_web=True),
                  Element("b", "B", "Marine Processes & Functioning", food_web=True)],
        connections=[Connection("a", "b", feeding="target_eats_source", **conn_kw)],
    )


def test_weighted_model_writes_schema_11():
    assert _stamp(_isa(weight=0.5)) == (11, "1.23.0")
    assert _stamp(_food_web_isa(weight=0.5)) == (11, "1.23.0")


def test_food_web_marks_only_write_schema_10():
    assert _stamp(_food_web_isa()) == (10, "1.22.0")


def test_neither_writes_schema_9():
    assert _stamp(_isa()) == (9, "1.16.0")


def test_clearing_weights_drops_the_stamp():
    p = Project.from_dict(Project.from_isa(_isa(weight=0.5)).to_dict())
    assert p.to_dict()["metadata"]["schema_version"] == 11
    p.isa_data.connections[0].weight = None
    meta = p.to_dict()["metadata"]
    assert (meta["schema_version"], meta["min_sespy_version"]) == (9, "1.16.0")
    fw = Project.from_dict(Project.from_isa(_food_web_isa(weight=0.5)).to_dict())
    fw.isa_data.connections[0].weight = None
    meta = fw.to_dict()["metadata"]
    assert (meta["schema_version"], meta["min_sespy_version"]) == (10, "1.22.0")


def test_v10_file_with_weight_key_ignores_it():
    raw = _payload_with_connection_weight(0.5, schema=10)
    p = Project.from_dict(raw)
    assert p.isa_data.connections[0].weight is None
    assert "weight" not in p.to_dict()["isa_data"]["connections"][0]
