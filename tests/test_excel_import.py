"""Unit tests for the Excel import parser."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from sespy.excel_import import _try_float, fcm_weight_to_fields, parse_excel


def _write_workbook(
    tmp_path: Path,
    *,
    elements: list[dict],
    connections: list[dict],
    elements_sheet: str = "Elements",
    connections_sheet: str = "Connections",
    name: str = "test.xlsx",
) -> Path:
    out = tmp_path / name
    with pd.ExcelWriter(out, engine="openpyxl") as xl:
        pd.DataFrame(elements).to_excel(xl, sheet_name=elements_sheet, index=False)
        pd.DataFrame(connections).to_excel(xl, sheet_name=connections_sheet, index=False)
    return out


VALID_ELEMENTS = [
    {"id": "D001", "label": "Tourism demand", "type": "Drivers"},
    {"id": "A001", "label": "Recreational boating", "type": "Activities"},
    {"id": "P001", "label": "Anchor damage", "type": "Pressures"},
]
VALID_CONNECTIONS = [
    {"source": "D001", "target": "A001", "polarity": "+", "strength": "strong"},
    {"source": "A001", "target": "P001", "polarity": "+", "strength": "medium"},
]


def test_parse_excel_happy_path(tmp_path):
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=VALID_CONNECTIONS)
    result = parse_excel(f)
    assert result.valid, result.errors
    proj = result.project
    assert proj is not None
    assert proj.isa_data.element_count() == 3
    assert proj.isa_data.connection_count() == 2
    assert proj.metadata.name == "test"


def test_parse_excel_case_insensitive_sheet_names(tmp_path):
    """`elements`/`connections` (lowercase), `Nodes`/`Edges`, etc. all work."""
    for el_name, conn_name in [
        ("elements", "connections"),
        ("Nodes", "Edges"),
        ("NODES", "LINKS"),
    ]:
        f = _write_workbook(
            tmp_path,
            elements=VALID_ELEMENTS,
            connections=VALID_CONNECTIONS,
            elements_sheet=el_name,
            connections_sheet=conn_name,
            name=f"{el_name}_{conn_name}.xlsx",
        )
        result = parse_excel(f)
        assert result.valid, f"failed for {el_name}/{conn_name}: {result.errors}"


def test_parse_excel_alternative_column_names(tmp_path):
    """`from`/`to` instead of `source`/`target`, `Name` instead of `label`."""
    f = _write_workbook(
        tmp_path,
        elements=[
            {"ID": "X", "Name": "X-element", "Type": "Drivers"},
            {"ID": "Y", "Name": "Y-element", "Type": "Activities"},
        ],
        connections=[
            {"from": "X", "to": "Y", "Polarity": "-", "Weight": "weak"},
        ],
    )
    result = parse_excel(f)
    assert result.valid, result.errors
    proj = result.project
    assert proj is not None
    elements = proj.isa_data.elements
    assert {e.id for e in elements} == {"X", "Y"}
    assert elements[0].label == "X-element"
    conn = proj.isa_data.connections[0]
    assert conn.source == "X" and conn.target == "Y"
    assert conn.polarity == "-"


def test_parse_excel_missing_sheet_returns_validation_error(tmp_path):
    out = tmp_path / "lonely.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as xl:
        pd.DataFrame(VALID_ELEMENTS).to_excel(xl, sheet_name="Elements", index=False)
    result = parse_excel(out)
    assert not result.valid
    assert any("connections" in e.lower() for e in result.errors)


def test_parse_excel_dangling_reference_caught(tmp_path):
    f = _write_workbook(
        tmp_path,
        elements=VALID_ELEMENTS,
        connections=[
            {"source": "D001", "target": "GHOST", "polarity": "+"},  # GHOST doesn't exist
        ],
    )
    result = parse_excel(f)
    assert not result.valid
    assert any("GHOST" in e for e in result.errors)


def test_parse_excel_missing_id_per_row(tmp_path):
    f = _write_workbook(
        tmp_path,
        elements=[
            {"id": "A", "label": "Alpha", "type": "Drivers"},
            {"id": "", "label": "no-id", "type": "Activities"},  # blank id
        ],
        connections=[],
    )
    result = parse_excel(f)
    assert not result.valid
    assert any("missing id" in e for e in result.errors)


def test_parse_excel_file_not_found(tmp_path):
    result = parse_excel(tmp_path / "nope.xlsx")
    assert not result.valid
    assert "not found" in result.errors[0].lower()


def test_fcm_weight_to_fields_magnitude_bins():
    assert fcm_weight_to_fields(0.2) == ("+", "weak")
    assert fcm_weight_to_fields(0.5) == ("+", "medium")
    assert fcm_weight_to_fields(0.7) == ("+", "strong")
    assert fcm_weight_to_fields(0.0) == (None, "weak")     # 0 has no sign (#41)


def test_fcm_weight_to_fields_sign():
    assert fcm_weight_to_fields(-0.2) == ("-", "weak")
    assert fcm_weight_to_fields(-0.5) == ("-", "medium")
    assert fcm_weight_to_fields(-0.7) == ("-", "strong")


def test_fcm_weight_to_fields_clamps_out_of_range():
    assert fcm_weight_to_fields(1.5) == ("+", "strong")
    assert fcm_weight_to_fields(-1.5) == ("-", "strong")


def test_fcm_weight_to_fields_boundaries():
    assert fcm_weight_to_fields(1/3) == ("+", "weak")     # inclusive upper
    assert fcm_weight_to_fields(0.34) == ("+", "medium")
    assert fcm_weight_to_fields(2/3) == ("+", "medium")   # inclusive upper
    assert fcm_weight_to_fields(0.7) == ("+", "strong")


def test_try_float_detects_numbers_only():
    assert _try_float(0.5) == 0.5
    assert _try_float(-0.7) == -0.7
    assert _try_float("0.5") == 0.5
    assert _try_float("") is None
    assert _try_float("strong") is None
    assert _try_float(None) is None
    assert _try_float(float("nan")) is None
    assert _try_float(float("inf")) is None


def test_parse_excel_fcm_numeric_weights(tmp_path):
    # All source/target ids must exist in Elements or validation fails on a
    # dangling ref BEFORE the FCM mapping is reached.
    f = _write_workbook(
        tmp_path,
        elements=VALID_ELEMENTS,  # D001, A001, P001
        connections=[
            {"source": "D001", "target": "A001", "weight": -0.7},   # FCM: -/strong
            {"source": "A001", "target": "P001", "weight": 0.2},    # FCM: +/weak
            {"source": "D001", "target": "P001",
             "polarity": "+", "strength": "medium"},                # categorical: unchanged
            {"source": "P001", "target": "A001",
             "weight": 0.5, "polarity": "-"},                       # explicit sign wins → - (#41)
        ],
    )
    result = parse_excel(f)
    assert result.valid, result.errors
    conns = {(c.source, c.target): c for c in result.project.isa_data.connections}

    fcm_neg = conns[("D001", "A001")]
    assert fcm_neg.polarity == "-" and fcm_neg.strength == "strong"

    fcm_pos = conns[("A001", "P001")]
    assert fcm_pos.polarity == "+" and fcm_pos.strength == "weak"

    cat = conns[("D001", "P001")]
    assert cat.polarity == "+" and cat.strength == "medium"

    wins = conns[("P001", "A001")]
    assert wins.polarity == "-" and wins.strength == "medium"  # polarity "-" beats +0.5; strength from it
    assert len(result.warnings) == 1 and "Connections row 5" in result.warnings[0]

    # downstream sanity: an FCM strong lands as a real strength rank, not a degraded default.
    from sespy import network
    assert network._STRENGTH_RANK[fcm_neg.strength] == 3


def test_parse_excel_categorical_weight_back_compat(tmp_path):
    # A text "weight" cell stays categorical (regression guard for KUMU sheets).
    f = _write_workbook(
        tmp_path,
        elements=VALID_ELEMENTS,
        connections=[{"source": "D001", "target": "A001",
                      "Polarity": "-", "Weight": "weak"}],
    )
    result = parse_excel(f)
    assert result.valid, result.errors
    c = result.project.isa_data.connections[0]
    assert c.polarity == "-" and c.strength == "weak"


# ---------------------------------------------------------------------------
# P1a (spec §8): connection description, Kumu Label polarity, type aliases
# ---------------------------------------------------------------------------

TWO = [{"id": "D001", "label": "Tourism demand", "type": "Drivers"},
       {"id": "A001", "label": "Boating", "type": "Activities"}]


def _one_conn(tmp_path, conn: dict, elements=TWO):
    res = parse_excel(_write_workbook(tmp_path, elements=elements, connections=[conn]))
    assert res.valid, res.errors
    return res.project.isa_data.connections[0]


@pytest.mark.parametrize("col", ["description", "Description", "rationale", "Rationale"])
def test_connection_description_columns(tmp_path, col):
    c = _one_conn(tmp_path, {"source": "D001", "target": "A001", "polarity": "+",
                             col: "demand drives boating"})
    assert c.description == "demand drives boating"


def test_connection_description_empty_or_numeric_cell(tmp_path):
    f = _write_workbook(tmp_path, elements=TWO, connections=[
        {"source": "D001", "target": "A001", "polarity": "+", "description": None},
        {"source": "A001", "target": "D001", "polarity": "+", "description": 42}])
    res = parse_excel(f)
    assert res.valid, res.errors
    # pandas reads a column holding NaN and 42 as float: str() gives "42.0".
    assert [c.description for c in res.project.isa_data.connections] == ["", "42.0"]


BASE = {"source": "D001", "target": "A001", "strength": "medium"}


@pytest.mark.parametrize("conn,want", [
    ({**BASE, "polarity": None, "Label": "-"}, "-"),        # blank polarity cell
    ({**BASE, "polarity": "   ", "Label": "-"}, "-"),       # whitespace-only polarity cell
    ({**BASE, "Label": " -"}, "-"),                          # Label is stripped (as R, #41)
    ({**BASE, "Label": "\u2212"}, "-"),                      # U+2212 (SESPy divergence)
    ({**BASE, "label": "--"}, "-"),                          # lowercase column, starts with -
    ({**BASE, "Label": "+"}, "+"),
    ({**BASE, "polarity": "+", "Label": "-"}, "+"),         # polarity beats Label
    ({**BASE, "polarity": " -"}, "-"),                       # polarity cell is stripped
    ({**BASE, "polarity": "  ", "Sign": "-", "Label": "+"}, "-"),  # next alias column first
    ({"source": "D001", "target": "A001", "strength": -0.8, "Label": "+"}, "+"),  # sign wins
    ({"source": "D001", "target": "A001", "strength": -0.8}, "-"),  # else weight's sign
])
def test_polarity_precedence_with_kumu_label(tmp_path, conn, want):
    assert _one_conn(tmp_path, conn).polarity == want


@pytest.mark.parametrize("conn", [
    {**BASE, "Label": "increases"},                         # Label without a leading sign
    {**BASE},                                               # nothing at all
])
def test_no_sign_evidence_gives_unsigned_row(tmp_path, conn):
    res = parse_excel(_write_workbook(tmp_path, elements=TWO, connections=[conn]))
    assert res.valid, res.errors
    assert res.project.isa_data.connections == []
    assert res.unsigned[0].connection.polarity is None


@pytest.mark.parametrize("cell,want", [
    ("Driver", "Drivers"), ("driver", "Drivers"), ("  Activity ", "Activities"),
    ("Pressure", "Pressures"),
    ("Marine Process and Function", "Marine Processes & Functioning"),
    ("Marine Process and Functioning", "Marine Processes & Functioning"),
    ("State", "Marine Processes & Functioning"),
    ("state change", "Marine Processes & Functioning"),
    ("Ecosystem Service", "Ecosystem Services"), ("IMPACT", "Ecosystem Services"),
    ("Good and Benefit", "Goods & Benefits"), ("Goods and Benefits", "Goods & Benefits"),
    ("Welfare", "Goods & Benefits"), ("Response", "Responses"),
    ("drivers", "Drivers"), ("goods & benefits", "Goods & Benefits"),
])
def test_element_type_aliases(tmp_path, cell, want):
    els = [{"id": "X1", "label": "x", "type": cell},
           {"id": "D001", "label": "d", "type": "Drivers"}]
    res = parse_excel(_write_workbook(tmp_path, elements=els, connections=[
        {"source": "X1", "target": "D001"}]))
    assert res.valid, res.errors
    x = res.project.isa_data.elements[0]
    assert x.type == want and x.r_extra == {}


def test_measure_becomes_response_with_r_kind(tmp_path):
    els = [{"id": "M1", "label": "Gear ban", "type": "Measure"},
           {"id": "R1", "label": "Quota", "type": "response"}]
    res = parse_excel(_write_workbook(tmp_path, elements=els, connections=[
        {"source": "M1", "target": "R1"}]))
    assert res.valid, res.errors
    m, r = res.project.isa_data.elements
    assert (m.type, m.r_extra) == ("Responses", {"r_kind": "measure"})
    assert (r.type, r.r_extra) == ("Responses", {})


def test_unknown_type_still_rejected(tmp_path):
    els = [{"id": "X1", "label": "x", "type": "Banana"},
           {"id": "D001", "label": "d", "type": "Drivers"}]
    res = parse_excel(_write_workbook(tmp_path, elements=els, connections=[
        {"source": "X1", "target": "D001"}]))
    assert not res.valid
    assert any("Banana" in e for e in res.errors)


def _elements_with(tmp_path, extra_cols: dict) -> list:
    els = [{"ID": "S1", "Name": "Coral", "Type": "Marine Processes & Functioning", **extra_cols},
           {"ID": "D1", "Name": "Demand", "Type": "Drivers"}]
    res = parse_excel(_write_workbook(tmp_path, elements=els, connections=[
        {"source": "D1", "target": "S1"}]))
    assert res.valid, res.errors
    return res.project.isa_data.elements


def test_excel_indicator_column_fills_the_field_not_description(tmp_path):
    # P1b spec §5(c): from 1.15.0 "Indicator" no longer feeds the description.
    s1, d1 = _elements_with(tmp_path, {"Indicator": "Coral cover", "Indicator_Unit": "%"})
    assert s1.description == ""
    assert (s1.indicator, s1.indicator_unit) == ("Coral cover", "%")
    assert d1.indicator == "" and d1.description == ""


@pytest.mark.parametrize("cols", [
    {"Indicator": "i", "Indicator_Unit": "u", "Data_Source": "s", "Registry_Id": "r",
     "Registry_Version": "v", "Policy_Target": "eu_nrr"},
    {"indicator": "i", "indicator_unit": "u", "data_source": "s", "registry_id": "r",
     "registry_version": "v", "policy_target": "eu_nrr"},
    # spec §5(c): any case
    {"Indicator": "i", "indicator_unit": "u", "DATA_SOURCE": "s", "Registry_id": "r",
     "REGISTRY_VERSION": "v", "Policy_target": "eu_nrr"},
])
def test_excel_reads_all_six_indicator_columns(tmp_path, cols):
    from sespy.excel_import import ELEMENT_INDICATOR_COLS
    assert ELEMENT_INDICATOR_COLS == {
        "indicator": "Indicator", "indicator_unit": "Indicator_Unit", "data_source": "Data_Source",
        "registry_id": "Registry_Id", "registry_version": "Registry_Version",
        "policy_target": "Policy_Target"}
    s1 = _elements_with(tmp_path, cols)[0]
    assert (s1.indicator, s1.indicator_unit, s1.data_source, s1.registry_id,
            s1.registry_version, s1.policy_target) == ("i", "u", "s", "r", "v", "eu_nrr")


def test_excel_numeric_registry_version(tmp_path):
    # A numeric column with a blank reads back as float (2.0, NaN): indicator_text gives "2", "".
    s1, d1 = _elements_with(tmp_path, {"Registry_Version": 2})
    assert (s1.registry_version, d1.registry_version) == ("2", "")


@pytest.mark.parametrize("col", ["description", "Description"])
def test_excel_description_still_read(tmp_path, col):
    s1 = _elements_with(tmp_path, {col: "Live coral", "Indicator": "Coral cover"})[0]
    assert (s1.description, s1.indicator) == ("Live coral", "Coral cover")


def test_off_rule_link_imports_with_a_logged_warning(tmp_path, caplog):
    import logging
    els = [{"id": "D001", "label": "d", "type": "Drivers"},
           {"id": "G1", "label": "g", "type": "Goods & Benefits"}]
    with caplog.at_level(logging.WARNING, logger="sespy.link_rules"):
        res = parse_excel(_write_workbook(tmp_path, elements=els, connections=[
            {"source": "D001", "target": "G1", "polarity": "+"}]))
    assert res.valid
    assert any("D001->G1" in r.getMessage() for r in caplog.records
               if r.name == "sespy.link_rules")


# ---------------------------------------------------------------------------
# Optional numeric magnitude column -> Connection.weight
# ---------------------------------------------------------------------------

def test_magnitude_column_sets_weight(tmp_path):
    c = _one_conn(tmp_path, {"source": "D001", "target": "A001", "polarity": "+",
                             "magnitude": 0.25})
    assert c.weight == 0.25
    assert c.strength == "medium"


def test_no_magnitude_column_leaves_weight_none(tmp_path):
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=VALID_CONNECTIONS)
    res = parse_excel(f)
    assert res.valid, res.errors
    assert all(c.weight is None for c in res.project.isa_data.connections)


def test_legacy_weight_and_magnitude_together(tmp_path):
    c = _one_conn(tmp_path, {"source": "D001", "target": "A001",
                             "weight": -0.8, "magnitude": 0.4})
    assert (c.polarity, c.strength, c.weight) == ("-", "strong", 0.4)


def test_bool_magnitude_reported(tmp_path):
    # An all-boolean column stays boolean on read (pandas coerces a column that
    # mixes numbers and booleans to float, which this cannot tell apart).
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=[
        {"source": "D001", "target": "A001", "magnitude": True},
    ])
    res = parse_excel(f)
    assert not res.valid
    assert any(e.startswith("Connections row 2: invalid magnitude")
               for e in res.errors), res.errors


def test_mixed_bool_and_number_magnitude_column(tmp_path):
    # pandas would coerce TRUE to 1.0 in a column mixing it with 0.5.
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=[
        {"source": "D001", "target": "A001", "magnitude": True},
        {"source": "A001", "target": "P001", "magnitude": 1.0},
        {"source": "D001", "target": "P001", "magnitude": 0.5},
    ])
    res = parse_excel(f)
    assert not res.valid
    assert [e for e in res.errors if "invalid magnitude" in e] == [
        e for e in res.errors if e.startswith("Connections row 2: invalid magnitude")
    ] and len(res.errors) == 1, res.errors


@pytest.mark.parametrize("bad", [-2, "abc"])
def test_bad_magnitude_reported(tmp_path, bad):
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=[
        {"source": "D001", "target": "A001", "magnitude": 0.5},
        {"source": "A001", "target": "P001", "magnitude": bad},
    ])
    res = parse_excel(f)
    assert not res.valid
    assert any(e.startswith("Connections row 3: invalid magnitude")
               for e in res.errors), res.errors
    assert len(res.errors) == 1          # the good row raised nothing


def test_replace_keeps_weight():
    from dataclasses import replace

    from sespy import network
    from sespy.data_structure import Connection
    c = Connection(source="a", target="b", polarity="+", strength="medium",
                   confidence=3, delay="immediate", weight=0.3)
    assert network.recompute_consensus(c).weight == 0.3
    assert replace(c, polarity="-").weight == 0.3


# ---------------------------------------------------------------------------
# Column headers match in any case (the fallback lists name the spellings;
# "SOURCE" or "MAGNITUDE" must not be dropped silently)
# ---------------------------------------------------------------------------

def test_connection_headers_any_case(tmp_path):
    c = _one_conn(tmp_path, {
        "SOURCE": "D001", "TARGET": "A001", "POLARITY": "-", "STRENGTH": "strong",
        "CONFIDENCE": 5, "DELAY": "delayed", "DESCRIPTION": "why", "MAGNITUDE": 0.7})
    assert (c.source, c.target, c.polarity, c.strength) == ("D001", "A001", "-", "strong")
    assert (c.confidence, c.delay, c.description, c.weight) == (5, "short", "why", 0.7)  # "delayed" normalises to "short"


@pytest.mark.parametrize("header", ["NUMERIC WEIGHT", "Numeric_Weight", "mAgNiTuDe"])
def test_magnitude_header_any_case(tmp_path, header):
    c = _one_conn(tmp_path, {"source": "D001", "target": "A001", "polarity": "+",
                             header: 0.3})
    assert c.weight == 0.3


def test_kumu_label_header_any_case(tmp_path):
    assert _one_conn(tmp_path, {**BASE, "LABEL": "-"}).polarity == "-"


def test_element_headers_any_case(tmp_path):
    res = parse_excel(_write_workbook(tmp_path, elements=[
        {"ID": "D1", "LABEL": "Demand", "TYPE": "Drivers", "DESCRIPTION": "d", "CONFIDENCE": 4},
        {"ID": "A1", "LABEL": "Boating", "TYPE": "Activities"},
    ], connections=[{"source": "D1", "target": "A1"}]))
    assert res.valid, res.errors
    d1 = res.project.isa_data.elements[0]
    assert (d1.id, d1.label, d1.type, d1.description, d1.confidence) == \
        ("D1", "Demand", "Drivers", "d", 4)


def test_uppercase_magnitude_column_keeps_cell_types(tmp_path):
    # As test_mixed_bool_and_number_magnitude_column: TRUE must not become 1.0.
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=[
        {"source": "D001", "target": "A001", "MAGNITUDE": True},
        {"source": "A001", "target": "P001", "MAGNITUDE": 1.0},
        {"source": "D001", "target": "P001", "MAGNITUDE": 0.5},
    ])
    res = parse_excel(f)
    assert not res.valid
    assert len(res.errors) == 1 and res.errors[0].startswith(
        "Connections row 2: invalid magnitude"), res.errors


def test_exact_spelling_beats_other_case(tmp_path):
    c = _one_conn(tmp_path, {"source": "D001", "SOURCE": "A001", "target": "A001",
                             "TARGET": "D001", "polarity": "+"})
    assert (c.source, c.target) == ("D001", "A001")


@pytest.mark.parametrize("header", ["magnitude", "MAGNITUDE"])
def test_true_after_one_in_magnitude_column_reported(tmp_path, header):
    # pandas 3 reads TRUE as 1 when a 1 comes first in the column.
    f = _write_workbook(tmp_path, elements=VALID_ELEMENTS, connections=[
        {"source": "D001", "target": "A001", header: 1.0},
        {"source": "A001", "target": "P001", header: True},
    ])
    res = parse_excel(f)
    assert not res.valid
    assert len(res.errors) == 1 and res.errors[0].startswith(
        "Connections row 3: invalid magnitude"), res.errors


def test_magnitude_cells_line_up_past_a_blank_row(tmp_path):
    import openpyxl
    out = tmp_path / "blank.xlsx"
    wb = openpyxl.Workbook()
    el = wb.active
    el.title = "Elements"
    for r in [["id", "label", "type"], ["D001", "d", "Drivers"],
              ["A001", "a", "Activities"], ["P001", "p", "Pressures"]]:
        el.append(r)
    cn = wb.create_sheet("Connections")
    for r in [["source", "target", "Magnitude"], ["D001", "A001", 1.0],
              ["A001", "P001", 0.25], [None, None, None], ["D001", "P001", True]]:
        cn.append(r)
    wb.save(out)
    res = parse_excel(out)
    assert any(e.startswith("Connections row 5: invalid magnitude True") for e in res.errors), \
        res.errors
    assert not any("row 2: invalid" in e or "row 3: invalid" in e for e in res.errors), res.errors


@pytest.mark.parametrize("cell", ["N/A", "NA", "null", "#N/A", "nan", "None"])
def test_na_text_in_magnitude_means_no_weight(tmp_path, cell):
    # As pandas' default NA strings did in 1.23.0, before cells were read raw.
    c = _one_conn(tmp_path, {"source": "D001", "target": "A001", "polarity": "+",
                             "magnitude": cell})
    assert c.weight is None


def test_error_cell_in_magnitude_means_no_weight(tmp_path):
    import openpyxl
    out = tmp_path / "err.xlsx"
    wb = openpyxl.Workbook()
    el = wb.active
    el.title = "Elements"
    for r in [["id", "label", "type"], ["D001", "d", "Drivers"], ["A001", "a", "Activities"]]:
        el.append(r)
    cn = wb.create_sheet("Connections")
    cn.append(["source", "target", "magnitude", "polarity"])
    cn.append(["D001", "A001", "#DIV/0!", "+"])
    assert cn["C2"].data_type == "e"
    wb.save(out)
    res = parse_excel(out)
    assert res.valid, res.errors
    assert res.project.isa_data.connections[0].weight is None


def test_exact_header_beats_other_case_of_an_earlier_candidate(tmp_path):
    # 1.23.0 took `from`; a `Source` column holding a citation must not win.
    c = _one_conn(tmp_path, {"from": "D001", "Source": "Smith 2020", "to": "A001",
                             "polarity": "+"})
    assert (c.source, c.target) == ("D001", "A001")


# ---------------------------------------------------------------------------
# Optional biomass column on the Elements sheet (warnings, never errors)
# ---------------------------------------------------------------------------

def _biomass_workbook(tmp_path, header, cells, types=None):
    """Elements sheet with one row per cell in `cells`, written with openpyxl
    so a bool, a blank and an error cell keep their stored type."""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Elements"
    ws.append(["id", "label", "type", header])
    for n, cell in enumerate(cells, start=1):
        t = types[n - 1] if types else "Drivers"
        ws.append([f"E{n}", f"El {n}", t, cell])
    cs = wb.create_sheet("Connections")
    cs.append(["source", "target"])
    cs.append(["E1", "E2"])
    out = tmp_path / "bio.xlsx"
    wb.save(out)
    return out


def _biomass_of(res):
    return [e.biomass for e in res.project.isa_data.elements]


def test_biomass_column_read_any_case(tmp_path):
    res = parse_excel(_biomass_workbook(tmp_path, "Biomass", [12.5, 0]))
    assert res.valid, res.errors
    assert _biomass_of(res) == [12.5, 0.0]
    assert res.warnings == []


def test_biomass_blank_error_and_na_strings_are_silent(tmp_path):
    res = parse_excel(_biomass_workbook(
        tmp_path, "biomass", [None, "#DIV/0!", "NA", "null"]))
    assert res.valid, res.errors
    assert _biomass_of(res) == [None] * 4
    assert res.warnings == []


def test_biomass_bad_cells_warn_once_and_import_succeeds(tmp_path):
    res = parse_excel(_biomass_workbook(tmp_path, "biomass", ["abc", -2, True]))
    assert res.valid, res.errors
    assert _biomass_of(res) == [None] * 3
    assert res.warnings == [
        "Elements: biomass ignored in row 2 ('abc'), row 3 (-2), row 4 (True) "
        "(expected a number >= 0); those elements have no biomass."]


def test_biomass_on_non_member_is_kept(tmp_path):
    types = ["Drivers", "Pressures", "Responses"]
    res = parse_excel(_biomass_workbook(tmp_path, "biomass", [1.0, 2.0, 3.0], types))
    assert res.valid, res.errors
    assert _biomass_of(res) == [1.0, 2.0, 3.0]


def test_no_biomass_column_unchanged(tmp_path):
    res = parse_excel(_write_workbook(
        tmp_path, elements=VALID_ELEMENTS, connections=VALID_CONNECTIONS))
    assert res.valid, res.errors
    assert res.warnings == []
    assert res.project.to_dict()["metadata"]["schema_version"] == 9


def test_biomass_exact_spelling_beats_other_case(tmp_path):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Elements"
    ws.append(["id", "label", "type", "Biomass", "biomass"])
    ws.append(["E1", "El 1", "Drivers", 1.0, 2.0])
    ws.append(["E2", "El 2", "Drivers", 3.0, 4.0])
    cs = wb.create_sheet("Connections")
    cs.append(["source", "target"])
    cs.append(["E1", "E2"])
    out = tmp_path / "two.xlsx"
    wb.save(out)
    res = parse_excel(out)
    assert res.valid, res.errors
    assert _biomass_of(res) == [2.0, 4.0]


def test_biomass_text_number_ok_comma_and_inf_warn(tmp_path):
    res = parse_excel(_biomass_workbook(
        tmp_path, "biomass", ["1,5", "inf", "7"]))
    assert res.valid, res.errors
    assert _biomass_of(res) == [None, None, 7.0]
    assert len(res.warnings) == 1
    assert "row 2 ('1,5')" in res.warnings[0] and "row 3 ('inf')" in res.warnings[0]


def test_try_float_oversized_int_is_not_numeric():
    """openpyxl reads a decimal-free integer cell as a Python int; one past
    the float range must not crash the import (OverflowError) but read as
    non-numeric, so a biomass cell takes the warning path."""
    assert _try_float(10**400) is None
    assert _try_float(-(10**400)) is None


# ---------------------------------------------------------------------------
# #41 L4: explicit sign first; rows without evidence come back unsigned
# ---------------------------------------------------------------------------

def _parse(tmp_path, conns, elements=TWO):
    res = parse_excel(_write_workbook(tmp_path, elements=elements, connections=conns))
    assert res.valid, res.errors
    return res


def _unsigned_one(tmp_path, conn: dict):
    """Parse one row that must come back unsigned; return (result, connection)."""
    res = _parse(tmp_path, [conn])
    assert res.project.isa_data.connections == []
    assert [u.position for u in res.unsigned] == [0]
    c = res.unsigned[0].connection
    assert c.polarity is None
    return res, c


def test_explicit_sign_beats_numeric_strength_and_warns(tmp_path):
    res = _parse(tmp_path, [{"source": "D001", "target": "A001",
                             "Strength": 2, "Polarity": "-"}])
    c = res.project.isa_data.connections[0]
    assert (c.polarity, c.strength) == ("-", "strong")   # strength from the number
    assert res.unsigned == []
    assert res.warnings == [
        "Connections row 2: sign '-' kept; the numeric Strength 2 has the other sign."]


def test_signed_label_beats_numeric_strength_and_warns(tmp_path):
    res = _parse(tmp_path, [{"source": "D001", "target": "A001",
                             "strength": -0.8, "Label": "+"}])
    c = res.project.isa_data.connections[0]
    assert (c.polarity, c.strength) == ("+", "strong")
    assert res.warnings == [
        "Connections row 2: sign '+' kept; the numeric Strength -0.8 has the other sign."]


def test_explicit_sign_agreeing_with_strength_no_warning(tmp_path):
    res = _parse(tmp_path, [{"source": "D001", "target": "A001",
                             "Strength": -0.5, "Polarity": "-"}])
    c = res.project.isa_data.connections[0]
    assert (c.polarity, c.strength) == ("-", "medium")
    assert res.warnings == []


def test_word_polarity_makes_row_unsigned_with_warning(tmp_path):
    res, c = _unsigned_one(tmp_path, {"source": "D001", "target": "A001",
                                      "polarity": "positive", "strength": "strong"})
    assert c.strength == "strong"
    assert res.warnings == [
        "Connections row 2: polarity 'positive' is not '+' or '-'; "
        "the connection has no sign."]


def test_word_polarity_cell_is_not_overridden_by_label_or_strength(tmp_path):
    """A non-blank polarity cell that is not a sign makes the row unsigned:
    neither a signed Label nor a numeric Strength fills it in."""
    res = _parse(tmp_path, [
        {"source": "D001", "target": "A001", "polarity": "positive", "Label": "-"},
        {"source": "A001", "target": "D001", "polarity": "negative", "strength": -0.5},
    ])
    assert res.project.isa_data.connections == []
    assert [u.position for u in res.unsigned] == [0, 1]
    assert [u.connection.polarity for u in res.unsigned] == [None, None]
    assert res.unsigned[1].connection.strength == "medium"
    assert len(res.warnings) == 2
    assert "Connections row 2" in res.warnings[0]
    assert "Connections row 3" in res.warnings[1]


def test_plain_label_is_unsigned(tmp_path):
    res, _c = _unsigned_one(tmp_path, {"source": "D001", "target": "A001",
                                       "Label": "medium:3"})
    assert res.warnings == []


def test_strength_zero_gives_weak_and_no_sign(tmp_path):
    res, c = _unsigned_one(tmp_path, {"source": "D001", "target": "A001",
                                      "Strength": 0})
    assert c.strength == "weak"
    assert res.warnings == []


def test_strength_zero_with_polarity_cell(tmp_path):
    res = _parse(tmp_path, [{"source": "D001", "target": "A001",
                             "Strength": 0, "Polarity": "-"}])
    c = res.project.isa_data.connections[0]
    assert (c.polarity, c.strength) == ("-", "weak")
    assert res.warnings == []           # 0 has no sign, so no conflict


def test_minus_sign_u2212_cell(tmp_path):
    c = _one_conn(tmp_path, {**BASE, "polarity": " \u2212 "})
    assert c.polarity == "-"


def test_label_leading_spaces_plus(tmp_path):
    assert _one_conn(tmp_path, {**BASE, "Label": "  +strong:4"}).polarity == "+"


def test_magnitude_kept_on_unsigned_row(tmp_path):
    _res, c = _unsigned_one(tmp_path, {"source": "D001", "target": "A001",
                                       "strength": "weak", "magnitude": 0.4,
                                       "confidence": 5, "delay": "long",
                                       "description": "why"})
    assert (c.strength, c.weight, c.confidence, c.description) == ("weak", 0.4, 5, "why")


def test_unsigned_rows_carry_positions(tmp_path):
    res = _parse(tmp_path, [
        {"source": "D001", "target": "A001", "polarity": "+"},
        {"source": "A001", "target": "D001"},
        {"source": "D001", "target": "A001", "Label": "-x"},
        {"source": "A001", "target": "D001", "Label": "increases"},
    ])
    assert [c.polarity for c in res.project.isa_data.connections] == ["+", "-"]
    assert [u.position for u in res.unsigned] == [1, 3]
    assert [(u.connection.source, u.connection.target) for u in res.unsigned] == [
        ("A001", "D001"), ("A001", "D001")]


def test_all_unsigned_file_is_valid(tmp_path):
    res = _parse(tmp_path, [
        {"source": "D001", "target": "A001"},
        {"source": "A001", "target": "D001", "Strength": 0},
    ])
    assert res.project.isa_data.element_count() == 2
    assert res.project.isa_data.connections == []
    assert [u.position for u in res.unsigned] == [0, 1]


def _confidence_workbook(tmp_path, element_conf, connection_conf):
    path = tmp_path / "conf.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame([
            {"id": "a", "label": "A", "type": "Drivers", "confidence": element_conf},
            {"id": "b", "label": "B", "type": "Activities", "confidence": 4},
        ]).to_excel(w, sheet_name="Elements", index=False)
        pd.DataFrame([
            {"source": "a", "target": "b", "polarity": "+", "confidence": connection_conf},
        ]).to_excel(w, sheet_name="Connections", index=False)
    return parse_excel(path)


@pytest.mark.parametrize("bad", ["high", float("inf")])
def test_unreadable_confidence_is_a_row_error(tmp_path, bad):
    result = _confidence_workbook(tmp_path, bad, bad)
    assert not result.valid
    assert [e.split(":")[0] for e in result.errors] == ["Elements row 2", "Connections row 2"]
    assert all("invalid confidence" in e and str(bad) in e for e in result.errors)


@pytest.mark.parametrize("cell, want", [(None, 3), ("", 3), (" ", 3), (3.7, 3), ("3.7", 3), ("4", 4), (5, 5)])
def test_readable_or_blank_confidence_imports(tmp_path, cell, want):
    result = _confidence_workbook(tmp_path, cell, cell)
    assert result.valid, result.errors
    isa = result.project.isa_data
    assert (isa.elements[0].confidence, isa.connections[0].confidence) == (want, want)
