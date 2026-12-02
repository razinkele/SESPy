"""Food-web structure, trophic levels and feeding-link suggestions."""
from __future__ import annotations

import pytest

from sespy import food_web as fw
from sespy.data_structure import Connection, Element, IsaData

MPF = fw.MPF
EDGES = [("P", "Z"), ("Z", "F"), ("P", "F"), ("F", "S")]


def _web(edges, members=None, strengths=None):
    """MPF elements and marked connections; edges are (prey, predator)."""
    ids = list(dict.fromkeys(i for e in edges for i in e))
    members = ids if members is None else list(members)
    for m in members:
        if m not in ids:
            ids.append(m)
    elements = [Element(id=i, label=i, type=MPF, food_web=i in members) for i in ids]
    strengths = strengths or {}
    conns = [Connection(source=p, target=q, strength=strengths.get((p, q), "medium"),
                        feeding="target_eats_source") for p, q in edges]
    return IsaData(elements=elements, connections=conns)


def test_levels_equal_weights():
    tl = fw.trophic_levels(_web(EDGES))
    exp = {"P": 1.0, "Z": 2.0, "F": 2.5, "S": 3.5}
    assert tl == pytest.approx(exp, abs=1e-12)


def test_levels_weighted_by_strength():
    tl = fw.trophic_levels(_web(EDGES, strengths={("Z", "F"): "strong"}))
    assert tl["F"] == pytest.approx(2.6, abs=1e-12)
    assert tl["S"] == pytest.approx(3.6, abs=1e-12)


def test_both_link_directions_count_once():
    isa = _web([("P", "Z")])
    isa.connections = [
        Connection(source="P", target="Z", polarity="+", feeding="target_eats_source"),
        Connection(source="Z", target="P", polarity="-", feeding="source_eats_target"),
    ]
    assert fw.feeding_pairs(isa) == {("P", "Z"): 2}


def test_member_without_links_is_unplaced():
    isa = _web(EDGES, members=["P", "Z", "F", "S", "X"])
    assert fw.trophic_levels(isa)["X"] is None
    assert fw.roles(isa)["X"] == "unplaced"
    assert fw.members(isa) == ["P", "Z", "F", "S", "X"]


def test_predator_without_prey_is_flagged_basal():
    isa = _web(EDGES + [("C", "S")])
    assert fw.roles(isa)["C"] == "basal"
    assert fw.trophic_levels(isa)["C"] == 1.0


def test_marks_to_non_members_are_ignored():
    isa = _web([("P", "Z"), ("Z", "N")], members=["P", "Z"])
    assert fw.feeding_pairs(isa) == {("P", "Z"): 2}
    isa = _web([("P", "Z"), ("Z", "N")])
    next(e for e in isa.elements if e.id == "N").type = "Drivers"
    assert fw.feeding_pairs(isa) == {("P", "Z"): 2}
    assert "N" not in fw.trophic_levels(isa)


def test_unreached_loop_has_no_level():
    isa = _web([("A", "B"), ("B", "A")])
    assert fw.trophic_levels(isa) == {"A": None, "B": None}
    assert fw.roles(isa) == {"A": "consumer", "B": "consumer"}


def test_suggestions_from_opposite_two_way_pairs():
    def mk(i, member=True):
        return Element(id=i, label=i, type=MPF, food_web=member)

    isa = IsaData(
        elements=[mk("P"), mk("Z"), mk("O1"), mk("O2"), mk("S1"), mk("S2"),
                  mk("M1", False), mk("M2", False)],
        connections=[
            Connection(source="Z", target="P", polarity="-"),
            Connection(source="P", target="Z", polarity="+"),
            # one-way pair
            Connection(source="O1", target="O2", polarity="+"),
            # same-sign pair
            Connection(source="S1", target="S2", polarity="+"),
            Connection(source="S2", target="S1", polarity="+"),
            # already-marked pair
            Connection(source="P", target="O1", polarity="+", feeding="target_eats_source"),
            Connection(source="O1", target="P", polarity="-"),
            # non-member MPF pair is included
            Connection(source="M1", target="M2", polarity="+"),
            Connection(source="M2", target="M1", polarity="-"),
        ])
    assert fw.suggest_feeding_links(isa) == [
        {"prey": "P", "predator": "Z", "source": "P", "target": "Z"},
        {"prey": "M1", "predator": "M2", "source": "M1", "target": "M2"},
    ]
