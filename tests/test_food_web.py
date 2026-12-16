"""Food-web structure, trophic levels and feeding-link suggestions."""
from __future__ import annotations

import dataclasses
import math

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
    assert fw.food_web_summary(isa) == {"rows": [], "notes": [], "has_web": False,
                                       "show_biomass": False}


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


def test_topological_importance_matches_jordan_2003_example():
    """Hypothetical web of Jordan, Liu & van Veen (2003), Community Ecology
    4:79-88, doi:10.1556/comec.4.2003.1.12.

    Graph on p. 80: parasitoids A-D on hosts E and F (links A-E, B-E, C-E,
    B-F, C-F, D-F). Direct-effect and 2-step matrices on p. 81 (row = effect
    of that species on the column species). The paper prints no TI^3 for this
    example, so the test checks the 1-step and 2-step row sums, which are the
    terms of TI^n: TI^1 is the direct row sum and 2*TI^2 - TI^1 the 2-step row
    sum. The 2-step sums of B (4/3) and A (2/3) are printed in the p. 81 text;
    the others are sums of the printed matrix cells. Values are exact
    fractions, so the tolerance is tight.
    """
    isa = _web([("E", "A"), ("E", "B"), ("E", "C"),
                ("F", "B"), ("F", "C"), ("F", "D")])
    ti1 = fw.topological_importance(isa, 1)
    ti2 = fw.topological_importance(isa, 2)
    # p. 81 direct matrix, row sums: A 1/3; B, C 1/3 + 1/3; D 1/3;
    # E 1 + 1/2 + 1/2; F 1/2 + 1/2 + 1.
    direct = {"A": 1 / 3, "B": 2 / 3, "C": 2 / 3, "D": 1 / 3, "E": 2, "F": 2}
    # p. 81 2-step matrix, row sums: A 1/3 + 1/6 + 1/6; B, C 4 * 1/3;
    # D 1/6 + 1/6 + 1/3; E, F 2/3 + 1/3.
    two_step = {"A": 2 / 3, "B": 4 / 3, "C": 4 / 3, "D": 2 / 3, "E": 1, "F": 1}
    assert ti1 == pytest.approx(direct, abs=1e-12)
    assert {m: 2 * ti2[m] - ti1[m] for m in ti1} == pytest.approx(two_step, abs=1e-12)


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
    assert fw.food_web_summary(isa) == {"rows": [], "notes": [], "has_web": False,
                                       "show_biomass": False}


def test_summary_rows_and_unreached_note():
    s = fw.food_web_summary(_web(EDGES, members=["P", "Z", "F", "S", "X"]))
    assert [r["id"] for r in s["rows"]] == ["P", "Z", "F", "S", "X"]
    x = s["rows"][-1]
    assert x["role"] == "unplaced" and x["trophic_level"] is None and x["K"] == 0
    assert s["notes"] == []
    s2 = fw.food_web_summary(_web([("A", "B"), ("B", "A")]))
    assert ("food_web.note_unreached", {"n": 2}) in s2["notes"]
    assert set(s["rows"][0]) == {"id", "label", "trophic_level", "role", "K", "K_bu", "K_td",
                                 "K_dir", "K_indir", "TI3", "impact", "negative_share",
                                 "biomass", "biomass_share", "keystoneness", "non_living"}


def _bio(isa, **b):
    """A new IsaData with biomass set by element id; the input is untouched."""
    return dataclasses.replace(isa, elements=[
        dataclasses.replace(e, biomass=b[e.id]) if e.id in b else e for e in isa.elements])


def _nl(isa, *ids):
    """A new IsaData with `non_living` set on `ids`; the input is untouched."""
    return dataclasses.replace(isa, elements=[
        dataclasses.replace(e, non_living=True) if e.id in ids else e for e in isa.elements])


def test_helpers_leave_input_untouched():
    isa = _web(EDGES)
    assert _bio(isa, P=1.0) is not isa and _nl(isa, "P") is not isa
    assert all(e.biomass is None and not e.non_living for e in isa.elements)


def test_keystoneness_exact_from_stub_impact():
    out = fw.keystoneness({"A": 2.0, "B": 1.0, "C": 0.0}, {"A": 1.0, "B": 3.0, "C": 4.0}, set())
    assert out["A"] == pytest.approx((0.125, math.log10(2.0 * 0.875)))
    assert out["B"] == pytest.approx((0.375, math.log10(1.0 * 0.625)))
    assert out["C"][0] == pytest.approx(0.5) and out["C"][1] is None   # Impact 0


def test_keystoneness_missing_and_non_living_excluded():
    out = fw.keystoneness({"A": 2.0, "B": 1.0, "D": 3.0, "N": 1.0},
                          {"A": 1.0, "B": 1.0, "D": None, "N": 5.0}, {"N"})
    assert out["A"][0] == pytest.approx(0.5)          # N not in the denominator
    assert out["D"] == (None, None) and out["N"] == (None, None)


def test_keystoneness_needs_two_measured_living():
    out = fw.keystoneness({"A": 2.0, "B": 1.0}, {"A": 1.0, "B": None}, set())
    assert out == {"A": (None, None), "B": (None, None)}


def test_zero_total_biomass_counts_as_too_few():
    out = fw.keystoneness({"A": 2.0, "B": 1.0}, {"A": 0.0, "B": 0.0}, set())
    assert out == {"A": (None, None), "B": (None, None)}
    s = fw.food_web_summary(_bio(_web(EDGES), P=0.0, Z=0.0))
    assert s["show_biomass"] and ("food_web.note_biomass_too_few", {}) in s["notes"]


def test_overflowing_total_counts_as_too_few():
    out = fw.keystoneness({"A": 2.0, "B": 1.0}, {"A": 1e308, "B": 1e308}, set())
    assert out == {"A": (None, None), "B": (None, None)}
    s = fw.food_web_summary(_bio(_web(EDGES), P=1e308, Z=1e308))
    assert s["show_biomass"] and ("food_web.note_biomass_too_few", {}) in s["notes"]
    assert all(r["keystoneness"] is None and r["biomass_share"] is None for r in s["rows"])


def test_share_one_gives_no_ks():
    out = fw.keystoneness({"A": 2.0, "B": 1.0}, {"A": 5.0, "B": 0.0}, set())
    assert out["A"] == (1.0, None)


def test_non_living_not_a_target_but_still_a_source():
    isa = _web(EDGES)
    base = fw.impact(isa)
    marked = fw.impact(_nl(isa, "P"))
    assert marked["Z"][0] < base["Z"][0]                 # P no longer counted as reached
    assert marked["P"][0] == pytest.approx(base["P"][0]) # P's own row unchanged
    assert fw.trophic_levels(_nl(isa, "P"))["P"] == 1.0
    assert fw.keystone_index(_nl(isa, "P"))[0] == fw.keystone_index(isa)[0]


def test_summary_without_biomass_is_unchanged():
    s = fw.food_web_summary(_web(EDGES))
    assert s["show_biomass"] is False
    assert [n[0] for n in s["notes"]] == []      # no biomass notes
    assert all(r["keystoneness"] is None and r["biomass"] is None for r in s["rows"])


def test_summary_notes_name_unmeasured_members():
    s = fw.food_web_summary(_bio(_web(EDGES), P=10.0, Z=5.0, F=1.0))
    keys = [k for k, _ in s["notes"]]
    assert keys[-2:] == ["food_web.note_ks_definition", "food_web.note_biomass_missing"]
    assert s["notes"][-1][1] == {"names": "S"}


def test_summary_ks_ranking_on_real_impact():
    # Unweighted impacts on EDGES: S is the member with the highest Impact.
    s = fw.food_web_summary(_bio(_web(EDGES), S=100.0, P=5.0, Z=2.0, F=1.0))
    ks = {r["id"]: r["keystoneness"] for r in s["rows"]}
    assert all(v is not None for v in ks.values())
    imp = {r["id"]: r["impact"] for r in s["rows"]}
    assert max(imp, key=imp.get) == "S"
    # S holds ~93 % of the biomass: biomass demotes it below the member with the next-highest Impact.
    assert ks["S"] < max(v for k, v in ks.items() if k != "S")
    assert imp == pytest.approx({r["id"]: r["impact"] for r in fw.food_web_summary(_web(EDGES))["rows"]})
