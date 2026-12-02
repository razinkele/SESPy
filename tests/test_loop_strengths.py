"""loop_strengths and isa_to_weighted_matrix (numeric connection weights)."""

from __future__ import annotations

import pytest

from sespy import network
from sespy.data_structure import Connection, Element, IsaData
from sespy.dynamics import isa_to_numeric_matrix, isa_to_weighted_matrix
from sespy.network import MAX_LOOP_LENGTH, feedback_loops, loop_strengths

EDGES = [
    ("a", "b", "+", 0.5),
    ("b", "a", "-", 0.4),
    ("b", "c", "+", 0.2),
    ("c", "a", "+", 0.3),
    ("a", "c", "-", 0.1),
    ("c", "b", "+", 0.6),
    ("c", "c", "-", 0.05),
]


def _isa(edges=EDGES, scale: float = 1.0, weighted: bool = True) -> IsaData:
    els = [Element(id=i, label=i, type="Drivers") for i in "abc"]
    conns = [
        Connection(
            source=s, target=t, polarity=p, weight=w * scale if weighted else None
        )
        for s, t, p, w in edges
    ]
    return IsaData(elements=els, connections=conns)


def _row(res, members):
    (row,) = [r for r in res["rows"] if r["members"] == members]
    return row


def test_two_and_three_loops_by_hand():
    res = loop_strengths(_isa())
    ab = _row(res, ["a", "b"])
    assert ab["gain_forward"] == pytest.approx(-0.2)
    assert ab["gain_reverse"] is None
    assert ab["cycle_reverse"] is None
    assert ab["net"] == ab["gain_forward"]
    assert _row(res, ["a", "c"])["gain_forward"] == pytest.approx(-0.03)
    assert _row(res, ["b", "c"])["gain_forward"] == pytest.approx(0.12)
    abc = _row(res, ["a", "b", "c"])
    assert abc["length"] == 3
    assert abc["cycle_forward"] == ["a", "b", "c"]
    assert abc["cycle_reverse"] == ["a", "c", "b"]
    assert abc["gain_forward"] == pytest.approx(0.03)
    assert abc["gain_reverse"] == pytest.approx(0.024)
    assert abc["net"] == pytest.approx(0.054)
    assert len(res["rows"]) == 4


def test_sorted_by_larger_gain():
    rows = loop_strengths(_isa())["rows"]
    keys = [max(abs(r["gain_forward"]), abs(r["gain_reverse"] or 0.0)) for r in rows]
    assert keys == sorted(keys, reverse=True)
    assert [r["members"] for r in rows[:2]] == [["a", "b"], ["b", "c"]]


def test_self_loops_listed_separately():
    res = loop_strengths(_isa())
    assert res["self_loops"] == [{"node": "c", "gain": pytest.approx(-0.05)}]
    assert all(r["length"] >= 2 for r in res["rows"])


def test_partial_weights_refused():
    isa = _isa()
    isa.connections[2].weight = None  # b->c
    with pytest.raises(ValueError, match="b->c"):
        loop_strengths(isa)
    with pytest.raises(ValueError, match="b->c"):
        isa_to_weighted_matrix(isa)


def test_no_connections_refused():
    with pytest.raises(ValueError, match="unweighted connections"):
        isa_to_weighted_matrix(_isa(edges=[]))


@pytest.mark.parametrize(
    "bad", [-0.1, float("nan"), float("inf"), True, "0.5"], ids=repr
)
def test_invalid_weight_refused(bad):
    isa = _isa()
    isa.connections[2].weight = bad  # b->c
    with pytest.raises(ValueError, match="b->c"):
        isa_to_weighted_matrix(isa)
    with pytest.raises(ValueError, match="b->c"):
        loop_strengths(isa)


def test_weighted_matrix_convention():
    isa = _isa()
    isa.connections.append(Connection(source="a", target="b", weight=0.25))
    W, ids = isa_to_weighted_matrix(isa)
    assert ids == ["a", "b", "c"]
    assert W[0, 1] == pytest.approx(0.75)  # parallel edges summed
    assert W[1, 0] == pytest.approx(-0.4)
    assert W[2, 2] == pytest.approx(-0.05)
    assert isa.connections[0].weight == 0.5  # input untouched


def test_diagnostics_trace_bound():
    res = loop_strengths(_isa())
    d = res["diagnostics"]
    two = sum(abs(r["gain_forward"]) for r in res["rows"] if r["length"] == 2)
    three = sum(
        abs(r["gain_forward"]) + abs(r["gain_reverse"] or 0.0)
        for r in res["rows"]
        if r["length"] == 3
    )
    assert d["trace_bound"][2] == pytest.approx(two)
    assert d["trace_bound"][3] == pytest.approx(three)
    assert sorted(d["trace_bound"]) == [2, 3, 4, 5, 6]
    assert d["spectral_radius_abs"] < 1
    assert d["longer_loops_bounded"] is True
    big = loop_strengths(_isa(scale=5.0))["diagnostics"]
    assert big["spectral_radius_abs"] >= 1
    assert big["longer_loops_bounded"] is False


def test_max_length_ceiling():
    isa = _isa()
    with pytest.raises(ValueError):
        loop_strengths(isa, max_length=MAX_LOOP_LENGTH + 1)
    with pytest.raises(ValueError):
        loop_strengths(isa, max_length=1)
    assert loop_strengths(isa, max_length=2)["rows"]  # 2-cycles only
    assert all(r["length"] == 2 for r in loop_strengths(isa, max_length=2)["rows"])


def test_four_cycles_distinct_orderings_not_merged():
    names = "abcd"
    els = [Element(id=i, label=i, type="Drivers") for i in names]
    # a->b->c->d->a and a->c->b->d->a share a member set, are not reverses.
    cyc = [("a", "b", "c", "d"), ("a", "c", "b", "d")]
    conns = []
    for cy in cyc:
        for s, t in zip(cy, cy[1:] + cy[:1]):
            conns.append(Connection(source=s, target=t, weight=0.5))
    res = loop_strengths(IsaData(elements=els, connections=conns), max_length=4)
    fours = [r for r in res["rows"] if r["length"] == 4]
    assert len(fours) == 2


def test_existing_loop_functions_untouched():
    weighted, bare = _isa(), _isa(weighted=False)
    assert sorted(map(sorted, feedback_loops(weighted))) == sorted(
        map(sorted, feedback_loops(bare))
    )
    assert (isa_to_numeric_matrix(weighted)[0] == isa_to_numeric_matrix(bare)[0]).all()
    assert network.feedback_loops is feedback_loops


@pytest.mark.parametrize(
    "ring", [("a", "b", "c"), ("a", "c", "b")], ids=["smaller", "larger"]
)
def test_one_way_loop_has_no_reverse(ring):
    els = [Element(id=i, label=i, type="Drivers") for i in "abc"]
    ws = [0.5, 0.2, 0.3]
    conns = [
        Connection(source=s, target=t, weight=w)
        for s, t, w in zip(ring, ring[1:] + ring[:1], ws)
    ]
    (row,) = loop_strengths(IsaData(elements=els, connections=conns))["rows"]
    assert row["cycle_forward"] == list(ring[:1] + ring[1:])
    assert row["gain_forward"] == pytest.approx(0.03)
    assert row["gain_reverse"] is None
    assert row["cycle_reverse"] is None
    assert row["net"] == row["gain_forward"]
