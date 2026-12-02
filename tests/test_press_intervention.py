"""press_intervention: linear long-run total effects of a sustained press."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from sespy.data_structure import Connection, Element, IsaData
from sespy.dynamics import press_intervention


def _isa(edges, ids="ab", weighted=True) -> IsaData:
    els = [Element(id=i, label=i, type="Drivers") for i in ids]
    conns = [Connection(source=s, target=t, polarity=p, weight=w if weighted else None) for s, t, p, w in edges]
    return IsaData(elements=els, connections=conns)


def _row(res, rid):
    (row,) = [r for r in res["rows"] if r["id"] == rid]
    return row


def test_total_effects_by_hand():
    isa = _isa([("a", "b", "+", 0.5), ("b", "a", "-", 0.4)])
    res = press_intervention(isa, "a")
    assert [r["id"] for r in res["rows"]] == ["a", "b"]
    ra, rb = _row(res, "a"), _row(res, "b")
    assert rb["total"] == pytest.approx(0.5 / 1.2, abs=1e-12)
    assert ra["total"] == pytest.approx(1 / 1.2 - 1, abs=1e-12)
    assert rb["direct"] == pytest.approx(0.5, abs=1e-12)
    assert ra["direct"] == pytest.approx(0.0, abs=1e-12)
    for r in (ra, rb):
        assert r["indirect"] == pytest.approx(r["total"] - r["direct"], abs=1e-12)
        assert r["scaled_effect"] == pytest.approx(0.1 * r["total"], abs=1e-12)
    assert ra["is_source"] is True and rb["is_source"] is False
    assert rb["sign"] == "+" and ra["sign"] == "-"
    d = res["diagnostics"]
    assert d["rank_deficient"] is False
    assert d["spectral_radius"] == pytest.approx(np.sqrt(0.2), abs=1e-12)
    assert d["rcond"] == pytest.approx(np.sqrt(np.finfo(float).eps))
    assert d["condition_number"] >= 1.0


def test_combined_source_is_linear_sum():
    isa = _isa([("a", "b", "+", 0.5), ("b", "a", "-", 0.4)])
    both = press_intervention(isa, {"a": 0.1, "b": -0.05})
    pa = press_intervention(isa, {"a": 0.1})
    pb = press_intervention(isa, {"b": -0.05})
    for rid in "ab":
        assert _row(both, rid)["is_source"] is True
        for key in ("direct", "total", "indirect", "scaled_effect"):
            assert _row(both, rid)[key] == pytest.approx(_row(pa, rid)[key] + _row(pb, rid)[key], abs=1e-12)


def test_unknown_source_raises():
    isa = _isa([("a", "b", "+", 0.5)])
    with pytest.raises(ValueError, match="zzz"):
        press_intervention(isa, "zzz")
    with pytest.raises(ValueError, match="zzz"):
        press_intervention(isa, {"a": 0.1, "zzz": 0.1})


def test_empty_source_refused():
    isa = _isa([("a", "b", "+", 0.5)])
    with pytest.raises(ValueError, match="no source elements"):
        press_intervention(isa, {})


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_non_finite_change_refused(bad):
    isa = _isa([("a", "b", "+", 0.5)])
    with pytest.raises(ValueError, match="'a'"):
        press_intervention(isa, {"a": bad})
    with pytest.raises(ValueError, match="'a'"):
        press_intervention(isa, "a", change=bad)


def test_partial_weights_refused():
    isa = _isa([("a", "b", "+", 0.5), ("b", "a", "-", None)])
    with pytest.raises(ValueError, match="unweighted connections"):
        press_intervention(isa, "a")


def test_singular_system_flagged():
    isa = _isa([("a", "b", "+", 1.0), ("b", "a", "+", 1.0)])
    res = press_intervention(isa, "a")
    assert res["diagnostics"]["rank_deficient"] is True
    assert all(np.isfinite(r["total"]) for r in res["rows"])


def test_matches_reference_impacts():
    """A sustained unit press equals PyPath's mixed trophic impacts.

    The fixture holds the direct matrix of Rpath's REco model, with one
    connection per non-zero entry, and the matrix PyPath computes from it
    (``reference[i][j]``: impact of i on j). PyPath sets each detritus
    group's own entry to 0; ``press_intervention`` does not, so those
    entries are skipped.
    """
    path = Path(__file__).parent / "fixtures" / "press_reference_reco.json"
    fx = json.loads(path.read_text())
    ids = [e["id"] for e in fx["elements"]]
    isa = IsaData(
        elements=[Element(id=i, label=i, type=e["type"]) for i, e in zip(ids, fx["elements"])],
        connections=[Connection(**c) for c in fx["connections"]],
    )
    ref = np.asarray(fx["reference"])
    atol = 1e-13 * fx["condition_number"] * np.abs(ref).max()
    detritus = set(fx["detritus_ids"])
    for si, s in enumerate(ids):
        res = press_intervention(isa, s, change=1.0)
        got = np.array([r["total"] for r in res["rows"]])
        assert [r["id"] for r in res["rows"]] == ids
        for ti, t in enumerate(ids):
            if s == t and s in detritus:
                continue
            assert abs(got[ti] - ref[si, ti]) <= atol, (s, t)


def test_sign_follows_scaled_effect():
    isa = _isa([("a", "b", "+", 0.5), ("b", "a", "-", 0.4)])
    pos = press_intervention(isa, "a", change=0.1)
    neg = press_intervention(isa, "a", change=-0.1)
    flip = {"+": "-", "-": "+", "0": "0"}
    for rp, rn in zip(pos["rows"], neg["rows"]):
        assert rn["sign"] == flip[rp["sign"]]
    assert any(r["sign"] != "0" for r in pos["rows"])
