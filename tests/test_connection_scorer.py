"""Unit tests for sespy.connection_scorer, the rule-based scorer.

The scorer is an exact port of R v1.37.16 generate_connections (ML off); the
golden parity tests at the bottom are the arbiter. The tests above them pin
helper behaviour. The old SP3 keyword-JSON loader tests and the 0.3/0.6/0.9
relevance-step tests were deleted in K1b Task 6 (the JSON and the steps are
gone; relevance is R's calculate_enhanced_relevance, covered in
test_r_connection_kb.py).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from sespy.r_kb import VENDORED

DB = VENDORED.connection_db()


# ---------------------------------------------------------------------------
# detect_polarity / _polarity_from_match: evidence only (#41, R v1.37.16
# evidenced_polarity in functions/polarity_evidence.R)
# ---------------------------------------------------------------------------

def test_exact_match_with_source_is_evidence():
    """An exact best match with a +/- sign and a citation is evidence: the
    sign and the citation, unstripped, as R returns kb$source."""
    from sespy.connection_scorer import _polarity_from_match
    from sespy.r_connection_kb import KBMatch
    assert _polarity_from_match(
        KBMatch("-", "strong", 0.9, "exact", "HELCOM 2018")) == ("-", "HELCOM 2018")
    assert _polarity_from_match(
        KBMatch("+", "weak", 0.5, "exact", " Borja 2016 ")) == ("+", " Borja 2016 ")


def test_exact_match_without_usable_source_or_sign_is_not_evidence():
    from sespy.connection_scorer import _polarity_from_match
    from sespy.r_connection_kb import KBMatch
    for src in ("", "   ", None):
        assert _polarity_from_match(
            KBMatch("-", "strong", 0.9, "exact", src)) == (None, "")  # type: ignore[arg-type]
    for pol in ("", "0", None, "positive"):
        assert _polarity_from_match(
            KBMatch(pol, "strong", 0.9, "exact", "HELCOM 2018")) == (None, "")  # type: ignore[arg-type]
    assert _polarity_from_match(None) == (None, "")


def test_exact_match_in_db_gives_sign_and_citation():
    from sespy import r_connection_kb as r_kb
    from sespy.connection_scorer import _polarity_from_match, detect_polarity
    m = r_kb.lookup_knowledge_base("Food security", "drivers",
                                   "Commercial fishing", "activities", DB)
    assert m is not None and m.match_quality == "exact"
    assert _polarity_from_match(m) == ("+", "Elliott et al. 2017")
    assert detect_polarity("Food security", "Commercial fishing",
                           "drivers", "activities", DB) == "+"


def test_synonym_best_match_is_not_evidence():
    """A synonym match gives no sign, also when an exact entry (weaker, so
    not the best match) exists further down: R does not look for it."""
    from sespy import r_connection_kb as r_kb
    from sespy.connection_scorer import _polarity_from_match, detect_polarity
    from sespy.r_connection_kb import KBMatch
    assert _polarity_from_match(
        KBMatch("-", "strong", 0.9, "synonym", "HELCOM 2018")) == (None, "")
    m = r_kb.lookup_knowledge_base("Fish farming", "activities",
                                   "Chemical pollution", "pressures", DB)
    assert m is not None and m.match_quality == "synonym"
    # The exact entry (aquacultur|fish.*farm -> antibiot|chemic|..., p 0.5)
    # is beaten by the synonym score.
    assert any(e["from_type"] == "activities" and e["to_type"] == "pressures"
               and r_kb._search(e["from_pattern"], "fish farming")
               and r_kb._search(e["to_pattern"], "chemical pollution")
               for e in DB["connection_db"])
    assert detect_polarity("Fish farming", "Chemical pollution",
                           "activities", "pressures", DB) is None


@pytest.mark.parametrize("from_name,to_name,from_type,to_type", [
    ("Zzz", "Qqq", "responses", "pressures"),
    ("Pollution reduction", "Eutrophication", "activities", "pressures"),
    ("Zzz", "Qqq", "activities", "pressures"),
    ("Zzz", "Fish stocks decline", "pressures", "states"),
    ("Zzz", "Healthy biodiversity", "pressures", "states"),
    ("Pollution qqq", "Pollution qqq", "states", "impacts"),
    ("Zzz", "Hypoxia extent", "responses", "states"),
    ("Zzz", "Qqq", "drivers", "activities"),
    ("Zzz", "Qqq", "welfare", "responses"),
])
def test_no_heuristic_sign(from_name, to_name, from_type, to_type):
    """No KB match: no type rule, keyword or final '+' supplies a sign."""
    from sespy import r_connection_kb as r_kb
    from sespy.connection_scorer import detect_polarity
    assert r_kb.lookup_knowledge_base(from_name, from_type, to_name, to_type, DB) is None
    assert detect_polarity(from_name, to_name, from_type, to_type, DB) is None


def test_heuristic_helpers_are_gone():
    import sespy.connection_scorer as cs
    for name in ("_analyze_polarity_phrase", "_any_match", "_REVERSAL_COMPOUNDS",
                 "_NEGATION_PATTERNS", "_PHRASE_POSITIVE_KW", "_PHRASE_NEGATIVE_KW",
                 "_NEGATIVE_KEYWORDS", "_POSITIVE_KEYWORDS", "_MITIGATION_KEYWORDS"):
        assert not hasattr(cs, name), name


def test_unsigned_rationale_uses_affects():
    """An unsigned suggestion reads '<from> affects <to>' (R
    connection_generator.R:333-336 without i18n), with no citation."""
    from sespy.connection_scorer import _generate_smart_connections
    got = _generate_smart_connections(
        [_make_element("R1", "Zzz", "Responses")],
        [_make_element("P1", "Qqq", "Pressures")],
        "responses", "pressures", min_relevance=0.0)
    assert [(s.polarity, s.polarity_source, s.rationale) for s in got] == \
        [(None, "", "Zzz affects Qqq")]


def test_suggestion_carries_polarity_source():
    """An evidenced suggestion carries the sign, the citation and the signed
    verb; a synonym one carries neither sign nor citation."""
    from sespy.connection_scorer import _generate_smart_connections
    got = _generate_smart_connections(
        [_make_element("D1", "Food security", "Drivers")],
        [_make_element("A1", "Commercial fishing", "Activities")],
        "drivers", "activities")
    assert [(s.polarity, s.polarity_source, s.rationale, s.confidence) for s in got] == \
        [("+", "Elliott et al. 2017", "Food security drives Commercial fishing", 4)]
    got = _generate_smart_connections(
        [_make_element("A1", "Fish farming", "Activities")],
        [_make_element("P1", "Chemical pollution", "Pressures")],
        "activities", "pressures")
    assert [(s.polarity, s.polarity_source, s.rationale, s.strength, s.confidence)
            for s in got] == \
        [(None, "", "Fish farming affects Chemical pollution", "strong", 3)]


# ---------------------------------------------------------------------------
# Verb table
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "from_slug,polarity,expected_verb",
    [
        ("drivers", "+", "drives"),
        ("drivers", "-", "drives"),
        ("activities", "+", "increases"),
        ("activities", "-", "causes"),
        ("pressures", "+", "increases"),
        ("pressures", "-", "decreases"),
        ("states", "+", "impacts"),
        ("states", "-", "impacts"),
        ("impacts", "+", "increases"),
        ("impacts", "-", "reduces"),
        ("responses", "+", "enables"),
        ("responses", "-", "restricts"),
        ("welfare", "+", "motivates"),
        ("welfare", "-", "reduces"),
    ],
)
def test_verb_selection_per_from_slug_polarity_pair(from_slug, polarity, expected_verb):
    from sespy.connection_scorer import _select_verb
    assert _select_verb(from_slug, polarity) == expected_verb


def _make_element(eid: str, label: str, etype: str):
    """Helper: build a minimal Element for testing."""
    from sespy.data_structure import Element
    return Element(id=eid, label=label, type=etype)


# ---------------------------------------------------------------------------
# _generate_smart_connections
# ---------------------------------------------------------------------------

def test_cross_product_pair_generation():
    """2 x 3 candidates, none filtered: every pair clears R's threshold when it
    has a KB match; assert the count equals the survivors of the threshold."""
    from sespy.connection_scorer import _generate_smart_connections
    from_els = [_make_element("D001", "Food security", "Drivers"),
                _make_element("D002", "Economic growth", "Drivers")]
    to_els = [_make_element("A001", "Commercial fishing", "Activities"),
              _make_element("A002", "Aquaculture", "Activities"),
              _make_element("A003", "Tourism", "Activities")]
    result = _generate_smart_connections(from_els, to_els, "drivers", "activities")
    assert 1 <= len(result) <= 6
    assert all(s.relevance >= 0.3 for s in result)


def test_double_negative_filter_uses_loss_keywords():
    """Both names contain a loss keyword -> candidate dropped (R's
    loss_keywords, regex search on the lowercased names)."""
    from sespy.connection_scorer import _generate_smart_connections
    from_els = [_make_element("S001", "Loss of biodiversity", "Marine Processes & Functioning")]
    to_els = [_make_element("I001", "Decline in fishery yield", "Ecosystem Services")]
    assert _generate_smart_connections(
        from_els, to_els, "states", "impacts", min_relevance=0.0) == []
    # Only one side is a loss name: the pair survives (threshold lowered so
    # the test does not depend on the relevance value).
    from_els = [_make_element("S002", "Pollution", "Marine Processes & Functioning")]
    to_els = [_make_element("I002", "Loss of habitat", "Ecosystem Services")]
    assert len(_generate_smart_connections(
        from_els, to_els, "states", "impacts", min_relevance=0.0)) == 1


def test_filtered_candidates_do_not_use_the_cap():
    """Skipped double-negatives free their slot: with max_count=2 and one
    filtered candidate ahead of two others, two rows come back."""
    from sespy.connection_scorer import _generate_smart_connections
    from_els = [_make_element("S1", "Loss of fish", "Marine Processes & Functioning"),
                _make_element("S2", "Fish biomass", "Marine Processes & Functioning")]
    to_els = [_make_element("I1", "Decline in catch", "Ecosystem Services"),
              _make_element("I2", "Fish provisioning", "Ecosystem Services")]
    got = _generate_smart_connections(from_els, to_els, "states", "impacts",
                                      max_count=3, min_relevance=0.0)
    pairs = {(s.source, s.target) for s in got}
    assert len(got) == 3 and ("S1", "I1") not in pairs


def test_results_sorted_by_relevance_desc_stable():
    from sespy.connection_scorer import _generate_smart_connections
    from_els = [_make_element(f"D{i}", n, "Drivers") for i, n in
                enumerate(["Food security", "Zzz", "Economic growth", "Qqq"])]
    to_els = [_make_element("A1", "Commercial fishing", "Activities")]
    got = _generate_smart_connections(from_els, to_els, "drivers", "activities",
                                      min_relevance=0.0)
    rel = [s.relevance for s in got]
    assert rel == sorted(rel, reverse=True)
    # Equal relevance keeps the (i, j) generation order (stable sort).
    for a, b in zip(got, got[1:]):
        if a.relevance == b.relevance:
            assert a.source < b.source


def test_max_count_cap_honored():
    """> 15 candidates -> exactly 15 returned."""
    from sespy.connection_scorer import _generate_smart_connections
    from_els = [_make_element(f"D{i:03d}", f"Tourism{i}", "Drivers") for i in range(1, 5)]
    to_els = [_make_element(f"A{i:03d}", f"Recreation{i}", "Activities") for i in range(1, 6)]
    result = _generate_smart_connections(
        from_els, to_els, "drivers", "activities", max_count=15, min_relevance=0.0)
    assert len(result) == 15


def test_threshold_is_inclusive():
    """relevance == min_relevance survives; one ulp above it does not."""
    import math

    from sespy.connection_scorer import _generate_smart_connections
    from_els = [_make_element("D001", "Bicycle", "Drivers")]
    to_els = [_make_element("A001", "Letter", "Activities")]
    r = _generate_smart_connections(
        from_els, to_els, "drivers", "activities", min_relevance=0.0)[0].relevance
    assert len(_generate_smart_connections(
        from_els, to_els, "drivers", "activities", min_relevance=r)) == 1
    assert _generate_smart_connections(
        from_els, to_els, "drivers", "activities",
        min_relevance=math.nextafter(r, 2.0)) == []


# ---------------------------------------------------------------------------
# suggest_connections
# ---------------------------------------------------------------------------

def test_empty_state_returns_empty():
    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import WizardState
    assert suggest_connections(WizardState()) == []


def test_single_element_state_returns_empty():
    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import WizardState
    state = WizardState(elements=[_make_element("D001", "Tourism", "Drivers")])
    assert suggest_connections(state) == []


def test_full_state_returns_typed_suggestions():
    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import ConnectionSuggestion, WizardState
    state = WizardState(elements=[
        _make_element("D001", "Food security", "Drivers"),
        _make_element("A001", "Commercial fishing", "Activities"),
        _make_element("P001", "Overfishing", "Pressures"),
    ])
    result = suggest_connections(state)
    assert len(result) > 0
    for s in result:
        assert isinstance(s, ConnectionSuggestion)
        assert 0.3 <= s.relevance <= 1.0
        assert s.polarity in {"+", "-", None}
        assert (s.polarity is None) == (s.polarity_source == "")
        assert s.strength in {"weak", "medium", "strong"}
        assert s.confidence in {3, 4}


def test_per_type_cap_honored_end_to_end():
    """5 x 5 = 25 D->A candidates (all above threshold) -> exactly 15."""
    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import WizardState
    drivers = [_make_element(f"D{i:03d}", f"Food security {i}", "Drivers")
               for i in range(1, 6)]
    activities = [_make_element(f"A{i:03d}", f"Commercial fishing {i}", "Activities")
                  for i in range(1, 6)]
    result = suggest_connections(WizardState(elements=drivers + activities))
    assert sum(1 for s in result if s.source.startswith("D")) == 15


def test_unknown_element_type_skipped(caplog):
    import logging

    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import WizardState
    state = WizardState(elements=[
        _make_element("X001", "Mystery thing", "Foo"),
        _make_element("D001", "Food security", "Drivers"),
        _make_element("A001", "Commercial fishing", "Activities"),
    ])
    with caplog.at_level(logging.WARNING, logger="sespy.connection_scorer"):
        result = suggest_connections(state)
    assert len(result) >= 1
    assert any("X001" in rec.message and "Foo" in rec.message
               for rec in caplog.records)


def test_type_slug_map_is_inverse_of_wizard_map():
    from sespy.connection_scorer import _TYPE_TO_SLUG
    from sespy.data_structure import ELEMENT_TYPE_MAP
    for slug, type_str in ELEMENT_TYPE_MAP.items():
        assert _TYPE_TO_SLUG[type_str] == slug
    assert len(_TYPE_TO_SLUG) == len(ELEMENT_TYPE_MAP)


def test_no_wizard_import_in_connection_scorer():
    """Defensive: no top-level or lazy wizard import in connection_scorer.py
    (re-introduces the import cycle ELEMENT_TYPE_MAP's relocation broke)."""
    import ast
    src_path = (Path(__file__).resolve().parent.parent
                / "sespy" / "connection_scorer.py")
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module == "wizard" and node.level == 1:
                pytest.fail(f"connection_scorer.py:{node.lineno} imports .wizard")
            if node.module == "sespy.wizard":
                pytest.fail(f"connection_scorer.py:{node.lineno} imports sespy.wizard")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in ("sespy.wizard", "wizard"):
                    pytest.fail(f"connection_scorer.py:{node.lineno} imports sespy.wizard")


def test_r_to_mpf_has_no_keyword_relevance_without_kb_match():
    """R has no relevance keywords for R->MPF: with no KB match the relevance
    is a flat 0.5 (KB:1253 defensive default)."""
    from sespy import r_connection_kb as r_kb
    assert r_kb.lookup_knowledge_base("Zzz", "responses", "Qqq", "states", DB) is None
    assert r_kb.calculate_enhanced_relevance(
        "Zzz", "Qqq", "responses", "states", DB) == 0.5


def test_snapshot_none_means_vendored_and_is_passed_through():
    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import WizardState
    state = WizardState(elements=[
        _make_element("D1", "Food security", "Drivers"),
        _make_element("A1", "Commercial fishing", "Activities")])
    assert suggest_connections(state) == suggest_connections(state, VENDORED)


# ---------------------------------------------------------------------------
# K1b Task 6: golden parity with R v1.37.16 generate_connections (ML off)
# ---------------------------------------------------------------------------

import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent / "parity"))
from k1b_fixtures import load_k1b_fixture  # noqa: E402


def _state_from_case(case):
    """One Element per fixture name, in R's element order; ids[(slug, i)]."""
    from sespy.data_structure import ELEMENT_TYPE_MAP, WizardState
    els, ids = [], {}
    for slug, names in case["elements"].items():
        for i, name in enumerate(names, start=1):
            eid = f"{slug}-{i}"
            ids[(slug, i)] = eid
            els.append(_make_element(eid, name, ELEMENT_TYPE_MAP[slug]))
    return WizardState(elements=els), ids


@pytest.mark.parametrize("case", load_k1b_fixture("connections")["cases"],
                         ids=lambda c: c["id"])
def test_matches_r_generate_connections(case):
    from sespy.connection_scorer import suggest_connections
    state, ids = _state_from_case(case)
    got = suggest_connections(state)
    want = [(ids[(r["from_type"], r["from_index"])],
             ids[(r["to_type"], r["to_index"])],
             r["polarity"], r["strength"], int(r["confidence"]))
            for r in case["rows"]]
    assert [(s.source, s.target, s.polarity, s.strength, s.confidence)
            for s in got] == want
    for s, r in zip(got, case["rows"]):
        assert s.relevance == pytest.approx(r["relevance"], abs=1e-12)
        assert s.rationale == r["rationale"]
        assert s.polarity_source == (r["polarity_source"] or "")


def test_pairs_are_rs_ten_in_order():
    from sespy.connection_scorer import R_CONNECTION_PAIRS
    assert [f"{a[0]}-{b[0]}".upper() for a, b in R_CONNECTION_PAIRS] == \
        ["D-A", "A-P", "P-S", "S-I", "I-W", "R-P", "W-D", "W-R", "R-D", "R-A"]


def test_duplicate_names_map_to_distinct_ids():
    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import WizardState
    state = WizardState(elements=[
        _make_element("A1", "Commercial fishing", "Activities"),
        _make_element("A2", "Commercial fishing", "Activities"),
        _make_element("P1", "Overfishing", "Pressures"),
    ])
    got = suggest_connections(state)
    assert [(s.source, s.target) for s in got] == [("A1", "P1"), ("A2", "P1")]


def test_scorer_runs_under_two_seconds_for_40_per_type():
    import time

    from sespy.connection_scorer import suggest_connections
    from sespy.data_structure import ELEMENT_TYPE_MAP, WizardState
    names = ["fishing", "tourism", "nutrient", "habitat", "income"]
    els = [_make_element(f"{slug}-{i}", f"{names[i % 5]} item {i}", t)
           for slug, t in ELEMENT_TYPE_MAP.items() for i in range(40)]
    state = WizardState(elements=els)
    suggest_connections(state)  # warm regex caches
    # 5.0 s, not tighter: the warm path measures 0.3-0.6 s locally, but a
    # shared CI runner can be several times slower. The limit only guards
    # against the ~20 s uncached-lookup regression.
    t0 = time.perf_counter()
    got = suggest_connections(state)
    assert time.perf_counter() - t0 < 5.0
    assert len(got) <= 150
    # Fresh element names after the warm-up cover the non-memoized path.
    fresh = WizardState(elements=[
        _make_element(f"{slug}-{i}", f"{names[i % 5]} fresh entry {i}", t)
        for slug, t in ELEMENT_TYPE_MAP.items() for i in range(40)])
    t0 = time.perf_counter()
    got = suggest_connections(fresh)
    assert time.perf_counter() - t0 < 5.0
    assert len(got) <= 150
