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


def test_levels_with_reached_loop():
    isa = _web([("P", "A"), ("A", "B"), ("B", "A")])
    tl = fw.trophic_levels(isa)
    assert tl["P"] == 1.0
    assert tl["A"] == pytest.approx(4.0, abs=1e-9)
    assert tl["B"] == pytest.approx(5.0, abs=1e-9)


def test_self_pair_counts_in_diet_normalisation():
    # F eats P (medium) and F eats F (medium): TL_F = 1 + 0.5*1 + 0.5*TL_F = 3.0
    isa = _web([("P", "F"), ("F", "F")])
    tl = fw.trophic_levels(isa)
    assert tl["P"] == 1.0
    assert tl["F"] == pytest.approx(3.0, abs=1e-12)


def test_self_pair_only_prey_is_not_prey():
    # S's only prey is itself: no prey for roles and placement; it has a
    # predator, so it is basal at level 1.
    isa = _web([("S", "S"), ("S", "T")])
    assert fw.trophic_levels(isa)["S"] == 1.0
    assert fw.trophic_levels(isa)["T"] == pytest.approx(2.0, abs=1e-12)
    assert fw.roles(isa)["S"] == "basal"
    lone = _web([("S", "S")])
    assert fw.trophic_levels(lone)["S"] is None
    assert fw.roles(lone)["S"] == "unplaced"


def test_self_pair_only_web_has_no_section():
    isa = _web([("F", "F")])
    assert fw.food_web_summary(isa) == {"rows": [], "notes": [], "has_web": False}


def _shuffled(isa, conns):
    return IsaData(elements=isa.elements, connections=list(conns))


CYCLE_EDGES = [("N1", "N3"), ("N1", "N2"), ("N3", "N2"), ("N0", "N2"), ("N2", "N1")]


def test_keystone_independent_of_connection_order():
    isa = _web(CYCLE_EDGES)
    fwd = fw.keystone_index(isa)
    rev = fw.keystone_index(_shuffled(isa, reversed(isa.connections)))
    assert fwd[1] == rev[1] > 0
    assert fwd == rev


def test_impact_independent_of_connection_order():
    isa = _web(EDGES)
    a = fw.impact(isa)
    assert a == fw.impact(_shuffled(isa, reversed(isa.connections)))
    conns = list(isa.connections)
    conns = conns[2:] + conns[:2]
    assert a == fw.impact(_shuffled(isa, conns))


def test_mutual_predation_nets_signed_weights():
    both = _web([("B", "A"), ("A", "B")], strengths={("B", "A"): "weak", ("A", "B"): "strong"})
    one = _web([("B", "A")], strengths={("B", "A"): "weak"})
    assert fw.impact(both) != fw.impact(one)
    # net on B->A is 1-3 = -2 (a "-" edge), on A->B +2: the mirror of "one"
    # with the roles reversed, never the collapsed last-wins edge.
    flipped = _web([("A", "B"), ("B", "A")], strengths={("A", "B"): "weak", ("B", "A"): "strong"})
    i_both, i_flip = fw.impact(both), fw.impact(flipped)
    assert i_both["A"] == pytest.approx(i_flip["B"], abs=1e-12)
    assert i_both["B"] == pytest.approx(i_flip["A"], abs=1e-12)


def test_mutual_predation_equal_weights_drops_edge():
    both = _web([("B", "A"), ("A", "B")])
    assert fw.impact(both) == {"A": (0.0, 0.0), "B": (0.0, 0.0)}


def test_topological_importance_rejects_n_below_one():
    with pytest.raises(ValueError):
        fw.topological_importance(_web(EDGES), 0)


def test_contradictory_suggestions_are_skipped():
    def link(a, b, pol):
        return Connection(source=a, target=b, polarity=pol)
    ids = ["A", "B", "C", "D"]
    els = [Element(id=i, label=i, type=MPF) for i in ids]
    conns = [link("A", "B", "+"), link("B", "A", "-"),      # ordinary pair
             link("C", "D", "+"), link("D", "C", "-"),      # ambiguous: both ways
             link("C", "D", "-"), link("D", "C", "+")]
    out = fw.suggest_feeding_links(IsaData(elements=els, connections=conns))
    assert [(o["prey"], o["predator"]) for o in out] == [("A", "B")]


def test_keystone_index_matches_hand_values():
    k, removed = fw.keystone_index(_web(EDGES))
    assert removed == 0
    exp = {
        "K_bu": {"P": 3, "Z": 1, "F": 1, "S": 0},
        "K_td": {"P": 0, "Z": 0.5, "F": 2, "S": 3},
        "K": {"P": 3, "Z": 1.5, "F": 3, "S": 3},
        "K_dir": {"P": 1.5, "Z": 1.0, "F": 2.5, "S": 1.0},
    }
    for key, vals in exp.items():
        assert {m: k[m][key] for m in vals} == pytest.approx(vals, abs=1e-12)
    for m in exp["K"]:
        assert k[m]["K_indir"] == pytest.approx(exp["K"][m] - exp["K_dir"][m], abs=1e-12)


def test_topological_importance_matches_hand_values():
    ti = fw.topological_importance(_web(EDGES))
    exp = {"P": 0.949074, "Z": 0.949074, "F": 1.638889, "S": 0.462963}
    assert ti == pytest.approx(exp, abs=1e-6)


def test_impact_uses_derived_graph():
    a = _web(EDGES)
    b = _web(EDGES)
    b.connections = [
        Connection(source=q, target=p, polarity="-", feeding="source_eats_target")
        for p, q in EDGES
    ]
    assert fw.feeding_pairs(a) == fw.feeding_pairs(b)
    assert fw.impact(a) == fw.impact(b)
    assert all(v[0] > 0 for v in fw.impact(a).values())


def test_cycle_is_handled_with_note():
    isa = _web(EDGES + [("S", "F")])
    k, removed = fw.keystone_index(isa)
    assert removed == 1
    assert all(v == v and abs(v) < 1e9 for m in k.values() for v in m.values())
    summary = fw.food_web_summary(isa)
    assert ("food_web.note_cycles", {"n": 1}) in summary["notes"]
    assert summary["has_web"] is True


def test_summary_without_web():
    isa = IsaData(
        elements=[Element(id="A", label="A", type=MPF, food_web=True)], connections=[])
    assert fw.food_web_summary(isa) == {"rows": [], "notes": [], "has_web": False}


def test_summary_rows_and_unreached_note():
    s = fw.food_web_summary(_web(EDGES, members=["P", "Z", "F", "S", "X"]))
    assert [r["id"] for r in s["rows"]] == ["P", "Z", "F", "S", "X"]
    x = s["rows"][-1]
    assert x["role"] == "unplaced" and x["trophic_level"] is None and x["K"] == 0
    assert s["notes"] == []
    s2 = fw.food_web_summary(_web([("A", "B"), ("B", "A")]))
    assert ("food_web.note_unreached", {"n": 2}) in s2["notes"]
    assert set(s["rows"][0]) == {"id", "label", "trophic_level", "role", "K", "K_bu", "K_td",
                                 "K_dir", "K_indir", "TI3", "impact", "negative_share"}
