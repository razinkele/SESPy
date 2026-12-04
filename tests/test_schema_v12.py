"""Schema v12: optional Element.biomass and Element.non_living."""
from __future__ import annotations

import pytest

from sespy.data_structure import (
    PROJECT_SCHEMA_VERSION,
    SCHEMA_MIN_READER,
    Connection,
    Element,
    IsaData,
    Project,
    _isa_from_dict,
    has_biomass,
)
from sespy.persistent_storage import validate_project_payload


def _isa(**el_kw):
    """Two-element model; the kwargs go on the first element."""
    return IsaData(
        elements=[Element("a", "A", "Marine Processes & Functioning", **el_kw),
                  Element("b", "B", "Pressures")],
        connections=[Connection("a", "b")],
    )


def _food_web_isa():
    return IsaData(
        elements=[Element("a", "A", "Marine Processes & Functioning", food_web=True),
                  Element("b", "B", "Marine Processes & Functioning", food_web=True)],
        connections=[Connection("a", "b", feeding="target_eats_source")],
    )


def _weighted_isa():
    return IsaData(
        elements=[Element("a", "A", "Drivers"), Element("b", "B", "Pressures")],
        connections=[Connection("a", "b", weight=0.5)],
    )


def _isa_raw(**elements_extra):
    """Raw isa_data dict; the extra keys go on the first element."""
    return {
        "elements": [
            {"id": "a", "label": "A", "type": "Marine Processes & Functioning",
             **elements_extra},
            {"id": "b", "label": "B", "type": "Pressures"},
        ],
        "connections": [
            {"source": "a", "target": "b", "polarity": "+", "strength": "medium",
             "confidence": 3, "delay": "immediate", "ratings": []},
        ],
    }


def _payload(elements_extra=None, schema=PROJECT_SCHEMA_VERSION):
    return {
        "metadata": {"name": "P", "schema_version": schema},
        "isa_data": _isa_raw(**(elements_extra or {})),
    }


def _stamp(isa):
    meta = Project.from_isa(isa).to_dict()["metadata"]
    return meta["schema_version"], meta["min_sespy_version"]


def test_schema_12_and_floor():
    assert PROJECT_SCHEMA_VERSION == 12
    assert SCHEMA_MIN_READER[12] == "1.24.0"


def test_biomass_round_trip_and_zero_kept():
    for b in (12.5, 0.0):
        back = Project.from_dict(Project.from_isa(_isa(biomass=b)).to_dict()).isa_data
        assert back.elements[0].biomass == b


def test_non_living_round_trip():
    back = Project.from_dict(Project.from_isa(_isa(non_living=True)).to_dict()).isa_data
    assert back.elements[0].non_living is True


def test_unset_fields_not_serialised():
    d = Project.from_isa(_isa()).to_dict()["isa_data"]["elements"][0]
    assert "biomass" not in d and "non_living" not in d


def test_each_field_alone_writes_schema_12():
    assert _stamp(_isa(biomass=1.0)) == (12, "1.24.0")
    assert _stamp(_isa(non_living=True)) == (12, "1.24.0")


def test_lower_schemas_unchanged():
    assert _stamp(_isa()) == (9, "1.16.0")
    assert _stamp(_food_web_isa()) == (10, "1.22.0")
    assert _stamp(_weighted_isa()) == (11, "1.23.0")


def test_fields_in_pre_v12_file_ignored():
    raw = _payload(elements_extra={"biomass": 3.0, "non_living": True}, schema=11)
    el = Project.from_dict(raw).isa_data.elements[0]
    assert el.biomass is None and el.non_living is False


@pytest.mark.parametrize("bad", [True, "abc", -1.0, float("nan"), float("inf"), 10**400])
def test_bad_biomass_logged_and_none(bad, caplog):
    el = _isa_from_dict(_isa_raw(biomass=bad), schema=12).elements[0]
    assert el.biomass is None
    assert "biomass" in caplog.text


def test_absent_or_null_fields_are_silent(caplog):
    # The Excel path sends biomass: None and non_living: False for every element.
    el = _isa_from_dict(_isa_raw(biomass=None, non_living=None), schema=12).elements[0]
    assert el.biomass is None and el.non_living is False
    assert caplog.text == ""


def test_bad_non_living_logged_and_false(caplog):
    el = _isa_from_dict(_isa_raw(non_living="yes"), schema=12).elements[0]
    assert el.non_living is False and "non_living" in caplog.text


def test_bad_biomass_does_not_fail_validation():
    assert validate_project_payload(_payload(elements_extra={"biomass": "abc"}, schema=12)).valid


def test_clearing_drops_the_stamp():
    p = Project.from_dict(Project.from_isa(_isa(biomass=2.0)).to_dict())
    p.isa_data.elements[0].biomass = None
    assert p.to_dict()["metadata"]["schema_version"] == 9


def test_has_biomass():
    assert not has_biomass(_isa()) and has_biomass(_isa(non_living=True))


def test_fields_in_pre_v12_file_are_silent_even_when_bad(caplog):
    for schema in (0, 9, 11):
        el = _isa_from_dict(_isa_raw(biomass="abc", non_living="yes"), schema=schema).elements[0]
        assert el.biomass is None and el.non_living is False
    assert caplog.text == ""


def test_excel_shape_non_living_false_is_silent(caplog):
    el = _isa_from_dict(_isa_raw(biomass=None, non_living=False), schema=12).elements[0]
    assert el.biomass is None and el.non_living is False
    assert caplog.text == ""


def test_int_biomass_stored_as_float():
    el = _isa_from_dict(_isa_raw(biomass=3), schema=12).elements[0]
    assert el.biomass == 3.0 and isinstance(el.biomass, float)
