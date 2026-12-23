"""K1b Task 4: KB lookup, synonym match and enhanced relevance vs R v1.37.16."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent / "parity"))

from k1b_fixtures import load_k1b_fixture  # noqa: E402

from sespy import r_connection_kb as kb  # noqa: E402
from sespy.r_connection_kb import calculate_enhanced_relevance, lookup_knowledge_base  # noqa: E402
from sespy.r_kb import VENDORED  # noqa: E402

DB = VENDORED.connection_db()
ROWS = load_k1b_fixture("lookup")["rows"]
IDS = [f"{i}-{r['from_name']}>{r['to_name']}" for i, r in enumerate(ROWS)]


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_lookup_matches_r(row):
    got = lookup_knowledge_base(row["from_name"], row["from_type"],
                                row["to_name"], row["to_type"], DB)
    want = row["match"]
    assert (got is None) == (want is None)
    if want:
        assert (got.polarity, got.strength, got.match_quality) == \
               (want["polarity"], want["strength"], want["match_quality"])
        assert got.probability == pytest.approx(want["probability"], abs=1e-12)
        assert got.source == want["source"]


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_relevance_matches_r(row):
    assert calculate_enhanced_relevance(row["from_name"], row["to_name"],
        row["from_type"], row["to_type"], DB) == pytest.approx(row["relevance"], abs=1e-12)


def test_fixture_covers_all_match_kinds():
    kinds = {(r["match"] or {}).get("match_quality") for r in ROWS}
    assert kinds == {None, "exact", "synonym"}


def test_synonym_hit_beats_weak_exact_hit():
    m = lookup_knowledge_base("Fish farming", "activities", "Chemical pollution", "pressures", DB)
    assert m is not None and (m.match_quality, m.strength, m.polarity) == ("synonym", "strong", "+")
    assert calculate_enhanced_relevance("Fish farming", "Chemical pollution",
        "activities", "pressures", DB) == pytest.approx(0.7533, abs=5e-5)


def test_kbmatch_has_source():
    """KBMatch carries the entry's citation (appended last), for exact and
    synonym matches alike; a DB entry without one gives ""."""
    from sespy.r_connection_kb import KBMatch
    assert [f.name for f in KBMatch.__dataclass_fields__.values()][-1] == "source"
    m = lookup_knowledge_base("Food security", "drivers", "Commercial fishing",
                              "activities", DB)
    assert m is not None and (m.match_quality, m.source) == ("exact", "Elliott et al. 2017")
    m = lookup_knowledge_base("Fish farming", "activities", "Chemical pollution",
                              "pressures", DB)
    assert m is not None and m.match_quality == "synonym" and m.source.strip()
    bare = {**DB, "connection_db": [
        {k: v for k, v in e.items() if k != "source"} for e in DB["connection_db"]]}
    m = lookup_knowledge_base("Food security", "drivers", "Commercial fishing",
                              "activities", bare)
    assert m is not None and m.source == ""


def test_idf_weights():
    assert kb._keyword_idf_weight("trawl") == 2.0
    assert kb._keyword_idf_weight("anti-foul") == 2.0
    assert kb._keyword_idf_weight("ecosystem") == 0.6
    assert kb._keyword_idf_weight("fish") == 1.0


def test_per_name_caches_stay_bounded_and_results_unchanged(monkeypatch):
    """razinkele/SESPy#40: the per-name memo dicts grew with every distinct
    name for the life of the process. They are capped (cleared when full);
    a tiny cap forces constant eviction, and every R parity row must still
    match, since the caches only ever save work."""
    monkeypatch.setattr(kb, "_CACHE_MAX", 8)
    for name in ("_SIDE_HITS", "_SYN_CACHE", "_SYN_GROUPS"):
        monkeypatch.setattr(kb, name, {})
    filled = dict.fromkeys(("_SIDE_HITS", "_SYN_CACHE", "_SYN_GROUPS"), False)
    for i in range(300):
        # Lowercase types, as the scorer passes them (_BASE_KEYWORDS keys),
        # so a no-KB-match pair reaches the synonym-group cache.
        for a, b, ft, tt in ((f"fishing vessel {i}", f"fish stock decline {i}",
                              "activities", "pressures"),
                             (f"harbour works {i}", f"underwater noise {i}",
                              "activities", "pressures"),
                             (f"coastal tourism {i}", f"seagrass {i}",
                              "activities", "states")):
            calculate_enhanced_relevance(a, b, ft, tt, DB)
            for name in filled:
                n = len(getattr(kb, name))
                assert n <= 8, name
                filled[name] = filled[name] or n > 0
    assert all(filled.values()), f"a cache was never exercised: {filled}"
    for row in ROWS:
        got = lookup_knowledge_base(row["from_name"], row["from_type"],
                                    row["to_name"], row["to_type"], DB)
        want = row["match"]
        assert (got is None) == (want is None), row
        if want:
            assert (got.polarity, got.strength, got.match_quality) ==                    (want["polarity"], want["strength"], want["match_quality"]), row
        assert calculate_enhanced_relevance(
            row["from_name"], row["to_name"], row["from_type"], row["to_type"], DB,
        ) == pytest.approx(row["relevance"], abs=1e-12), row
