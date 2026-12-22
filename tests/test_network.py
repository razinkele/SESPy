"""Smoke tests for the ported analytics layer.

These mirror the testthat patterns in tests/testthat/test-network-analysis.R
at the level needed to prove the port works end-to-end on the sample data.
A real port would replicate all 92 testthat files; this is the proof.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from sespy import network
from sespy.data_structure import (
    Connection,
    Element,
    IsaData,
    filter_elements,
    load_sample,
    to_visnetwork,
)

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_ses.json"


def test_feedback_loops_enumeration_is_bounded():
    """Tripwire for issue #18: on a dense digraph, unbounded
    nx.simple_cycles enumeration ran >5 minutes here (cycles longer than
    max_length are generated before being filtered); with
    length_bound the same call returns capped results in milliseconds.
    A regression to unbounded enumeration hangs this test."""
    import random
    rng = random.Random(7)
    els = [Element(id=f"N{i}", label=f"n{i}", type="Drivers") for i in range(40)]
    conns = [Connection(source=f"N{i}", target=f"N{j}")
             for i in range(40) for j in range(40)
             if i != j and rng.random() < 0.25]
    loops = network.feedback_loops(IsaData(elements=els, connections=conns))
    assert len(loops) == 50  # max_loops cap reached
    assert all(2 <= len(lp) <= 6 for lp in loops)  # max_length honored


@pytest.fixture(scope="module")
def isa():
    return load_sample(SAMPLE)


def test_sample_loads(isa):
    assert isa.element_count() == 17
    assert isa.connection_count() == 20


def test_basic_metrics(isa):
    m = network.basic_metrics(isa)
    assert m["nodes"] == 17
    assert m["edges"] == 20
    assert 0 < m["density"] < 1


def test_feedback_loops_detected(isa):
    cycles = network.feedback_loops(isa)
    # The sample SES has at least the demand→activity→pressure→state→service→
    # benefit→demand reinforcing loop and the response→pressure damping loop.
    assert len(cycles) >= 1
    for cycle in cycles:
        assert len(cycle) <= 6


def test_filter_drops_dangling_connections(isa):
    only_drivers = filter_elements(isa, ["Drivers"])
    assert all(e.type == "Drivers" for e in only_drivers.elements)
    assert only_drivers.connection_count() == 0  # no edges connect Driver→Driver in sample


def test_to_visnetwork_shape(isa):
    payload = to_visnetwork(isa)
    assert set(payload) == {"nodes", "edges"}
    assert {"id", "label", "group", "color", "shape", "level"} <= set(payload["nodes"][0])
    assert {"from", "to", "color", "arrows"} <= set(payload["edges"][0])


def test_dapsiwrm_levels_ordered_correctly(isa):
    """Hierarchical level assignments encode the DAPSIWRM causal flow.

    With vis.js direction="DU", smaller levels are at the bottom. So the
    framework reads top→bottom as Drivers > Activities > Pressures >
    Responses > MPF > ES > G&B. Responses get their own row directly
    below Pressures (deviates from R's same-row-with-x-offset, which
    vis.js silently ignores in hierarchical mode).
    """
    payload = to_visnetwork(isa)
    by_type: dict[str, set[int]] = {}
    for node in payload["nodes"]:
        by_type.setdefault(node["group"], set()).add(node["level"])

    expected_order = [
        "Goods & Benefits",
        "Ecosystem Services",
        "Marine Processes & Functioning",
        "Responses",
        "Pressures",
        "Activities",
        "Drivers",
    ]
    levels_in_order = [next(iter(by_type[t])) for t in expected_order if t in by_type]
    assert levels_in_order == sorted(levels_in_order), (
        f"DAPSIWRM levels are out of order: {levels_in_order}"
    )

    # Responses must be on their own row — distinct from every other type
    if "Responses" in by_type:
        responses_level = next(iter(by_type["Responses"]))
        other_levels = {
            lvl for t, lvls in by_type.items() if t != "Responses" for lvl in lvls
        }
        assert responses_level not in other_levels, (
            "Responses should have a dedicated row, not share with another DAPSIWRM type"
        )


def test_loop_polarity_rule(isa):
    """Even-negatives ⇒ Reinforcing, odd-negatives ⇒ Balancing.

    Mirrors functions/network_analysis.R::classify_loop_type (line 842).
    """
    cycles = network.feedback_loops(isa)
    annotated = network.classify_loops(cycles, isa)

    # Sample SES has at least one of each by design (demand→activity→pressure
    # →state→service→benefit→demand has no negatives → Reinforcing; the
    # response-mediated one threads through "-" pressure→state edges).
    types = {row["type"] for row in annotated}
    assert types <= {"Reinforcing", "Balancing"}
    assert all(row["length"] == len(row["nodes"]) for row in annotated)
    assert all(row["id"].startswith("L") for row in annotated)


def test_eigenvector_fallback_is_quiet_and_still_scores(isa, caplog):
    """The numpy eigenvector solver raises AmbiguousSolution on any digraph
    that is not STRONGLY connected, which a causal SES diagram essentially
    never is (the sample has 5 strong components). That routine fallback must
    not log at WARNING — it fired on every model and drowned out the one
    eigenvector message that does matter, the all-zeros path — and the
    iterative solver's scores must still be real, not zeros.
    """
    import logging

    with caplog.at_level(logging.WARNING, logger="sespy.network"):
        m = network.centrality_metrics(isa)

    eigen_warnings = [r for r in caplog.records if "eigenvector" in r.getMessage()]
    assert eigen_warnings == [], (
        "the numpy->iterative fallback is expected on normal input and must be "
        f"DEBUG, not WARNING; got: {[r.getMessage() for r in eigen_warnings]}"
    )

    ev = m["eigenvector"]
    assert len(ev) == isa.element_count()
    assert any(v > 0 for v in ev.values()), "fallback must produce real scores"
    assert len({round(v, 9) for v in ev.values()}) > 1, "scores must discriminate"


def test_centrality_metrics_seven_keys(isa):
    """All seven centrality measures should be present and cover every node."""
    m = network.centrality_metrics(isa)
    assert set(m) == set(network.CENTRALITY_METRICS)
    n_nodes = isa.element_count()
    for metric, scores in m.items():
        assert len(scores) == n_nodes, (
            f"{metric} returned {len(scores)} scores, expected {n_nodes}"
        )


def test_centrality_finite_no_inf_no_nan(isa):
    """The R guard at network_analysis.R:57-61 sanitises closeness inf/nan;
    our `_safe_floats` should do the same."""
    import math
    m = network.centrality_metrics(isa)
    for metric, scores in m.items():
        for nid, v in scores.items():
            assert math.isfinite(v), f"{metric}[{nid}] = {v!r} is not finite"


def test_centrality_degree_matches_directed_in_plus_out(isa):
    """Sanity: total degree == in-degree + out-degree for directed graphs."""
    m = network.centrality_metrics(isa)
    for nid in m["degree"]:
        assert m["degree"][nid] == m["indegree"][nid] + m["outdegree"][nid], nid


def test_top_n_by_metric_orders_descending(isa):
    rows = network.top_n_by_metric(isa, "degree", n=5)
    assert len(rows) == 5
    values = [r["value"] for r in rows]
    assert values == sorted(values, reverse=True)
    # rank should be 1..N
    assert [r["rank"] for r in rows] == [1, 2, 3, 4, 5]
    # each row carries label and type for display
    for r in rows:
        assert r["label"]
        assert r["type"]


def test_leverage_scores_returns_per_node_floats(isa):
    """Composite score = z(betweenness) + z(eigenvector) + z(pagerank).
    Mirrors functions/network_analysis.R:1390. Result is a finite per-node
    score, mean ≈ 0 (sum of three z-scores summed across all nodes is 0)."""
    import math

    s = network.leverage_scores(isa)
    assert len(s) == isa.element_count()
    for v in s.values():
        assert math.isfinite(v)
    # Sum of z-scores across nodes is 0 by construction; sum of three of
    # those is also 0 (within float-precision tolerance).
    assert abs(sum(s.values())) < 1e-6


def test_leverage_top_node_has_highest_score(isa):
    """The element with the most cross-cutting role (highest betweenness +
    eigenvector + pagerank) should top the leverage rank."""
    s = network.leverage_scores(isa)
    top_id = max(s, key=s.get)
    # Sanity check: the top node should be one that actually has
    # connections (a degree > 0). Isolated nodes can't have leverage.
    g = network.to_digraph(isa)
    assert g.degree(top_id) > 0


def test_simplify_by_strength_drops_weak(isa):
    """Keeping ≥medium drops every weak edge (and any node it isolated)."""
    weak_count = sum(1 for c in isa.connections if c.strength == "weak")
    if weak_count == 0:
        # Sample doesn't have any weak edges by default; build a synthetic
        # case so the assertion remains meaningful.
        from sespy.data_structure import Connection
        isa = type(isa)(
            elements=isa.elements,
            connections=isa.connections + [
                Connection(source=isa.elements[0].id,
                           target=isa.elements[1].id,
                           polarity="+", strength="weak"),
            ],
        )
        weak_count = 1

    result = network.simplify_by_strength(
        isa, min_strength="medium", drop_isolated=False,
    )
    assert all(c.strength != "weak" for c in result.connections)
    assert len(result.connections) == len(isa.connections) - weak_count


def test_simplify_top_n_keeps_strongest(isa):
    """Top-N reduction keeps the highest strength × confidence edges."""
    n = 5
    result = network.simplify_top_n_edges(isa, keep_top_n=n, drop_isolated=False)
    assert result.connection_count() == min(n, isa.connection_count())
    # Every kept edge should weigh ≥ every dropped edge
    kept_weights = {network._edge_weight(c) for c in result.connections}
    kept_set = {(c.source, c.target) for c in result.connections}
    dropped = [c for c in isa.connections
               if (c.source, c.target) not in kept_set]
    if dropped:
        max_dropped = max(network._edge_weight(c) for c in dropped)
        assert min(kept_weights) >= max_dropped


def test_simplify_drop_isolated_removes_orphan_nodes(isa):
    """When `drop_isolated=True`, nodes with zero surviving edges go away
    too — the result is the connected core."""
    result = network.simplify_by_strength(
        isa, min_strength="strong", drop_isolated=True,
    )
    referenced = {c.source for c in result.connections} | \
                 {c.target for c in result.connections}
    assert {el.id for el in result.elements} == referenced


def test_remove_nodes_drops_node_and_incident_edges(isa):
    sample_id = isa.elements[0].id
    reduced = network.remove_nodes(isa, [sample_id])
    assert all(el.id != sample_id for el in reduced.elements)
    assert all(c.source != sample_id and c.target != sample_id
               for c in reduced.connections)
    # Element count drops by exactly 1; connections drop by however
    # many were incident
    assert reduced.element_count() == isa.element_count() - 1


def test_intervention_impact_excludes_removed(isa):
    target = isa.elements[0].id
    impact = network.intervention_impact(isa, [target], metric="degree")
    assert target not in impact
    # Every surviving node has all three keys
    for nid, info in impact.items():
        assert {"before", "after", "delta"} <= set(info)
        # `delta` must equal `after - before`
        assert abs((info["after"] - info["before"]) - info["delta"]) < 1e-9


def test_intervention_impact_neighbours_change_more(isa):
    """Removing a high-degree node should affect its direct neighbours
    more than distant nodes (their `after` degree drops)."""
    # Pick the node with the most connections
    g = network.to_digraph(isa)
    top = max(g.nodes(), key=lambda n: g.degree(n))
    direct_neighbours = set(g.successors(top)) | set(g.predecessors(top))

    impact = network.intervention_impact(isa, [top], metric="degree")
    for n in direct_neighbours:
        if n in impact:
            # Neighbours of the removed node should have a non-zero delta
            # (they lost at least one edge)
            assert impact[n]["delta"] != 0


def test_centrality_4_node_loop_golden():
    """Hand-checked tiny graph: 4-node directed cycle. Degree-1 in/out for
    every node; betweenness = 0 (no node lies on any path other than the
    cycle itself); pagerank uniform at 0.25."""
    from sespy.data_structure import Connection, Element, IsaData

    nodes = [Element(id=c, label=c, type="Drivers") for c in "ABCD"]
    edges = [
        Connection(source="A", target="B", polarity="+"),
        Connection(source="B", target="C", polarity="+"),
        Connection(source="C", target="D", polarity="+"),
        Connection(source="D", target="A", polarity="+"),
    ]
    m = network.centrality_metrics(IsaData(elements=nodes, connections=edges))
    for n in "ABCD":
        assert m["indegree"][n] == 1
        assert m["outdegree"][n] == 1
        assert m["degree"][n] == 2
        assert abs(m["pagerank"][n] - 0.25) < 1e-6, m["pagerank"][n]


# ---------------------------------------------------------------------------
# Vester influence × dependence — Task 1
# ---------------------------------------------------------------------------

def _quadrant_fixture():
    # Four nodes hitting all four quadrants; confidence=1 so weight == strength rank.
    els = [
        Element(id="D", label="Driver", type="Driver"),
        Element(id="H", label="Hub", type="Pressure"),
        Element(id="S", label="Sink", type="State"),
        Element(id="I", label="Inert", type="Welfare"),
    ]
    conns = [
        Connection(source="D", target="H", strength="strong", confidence=1),  # w=3
        Connection(source="D", target="S", strength="strong", confidence=1),  # w=3
        Connection(source="H", target="S", strength="strong", confidence=1),  # w=3
        Connection(source="H", target="I", strength="weak",   confidence=1),  # w=1
        Connection(source="S", target="H", strength="weak",   confidence=1),  # w=1
    ]
    return IsaData(elements=els, connections=conns)


def test_influence_dependence_sums_and_quadrants():
    res = network.influence_dependence(_quadrant_fixture())
    # influence (out): D=6, H=4, S=1, I=0 ; dependence (in): D=0, H=4, S=6, I=1
    assert res["D"]["influence"] == 6.0 and res["D"]["dependence"] == 0.0
    assert res["H"]["influence"] == 4.0 and res["H"]["dependence"] == 4.0
    assert res["S"]["influence"] == 1.0 and res["S"]["dependence"] == 6.0
    assert res["I"]["influence"] == 0.0 and res["I"]["dependence"] == 1.0
    # means are 2.75 / 2.75
    assert res["D"]["quadrant"] == "active"
    assert res["H"]["quadrant"] == "critical"
    assert res["S"]["quadrant"] == "reactive"
    assert res["I"]["quadrant"] == "buffering"


def test_influence_dependence_empty_graph():
    assert network.influence_dependence(IsaData()) == {}


def test_influence_dependence_all_isolated_is_undetermined():
    els = [Element(id="A", label="A", type="Driver"),
           Element(id="B", label="B", type="State")]
    res = network.influence_dependence(IsaData(elements=els, connections=[]))
    assert {r["quadrant"] for r in res.values()} == {"undetermined"}
    assert res["A"]["influence"] == 0.0 and res["A"]["dependence"] == 0.0


def test_influence_dependence_uniform_ring_is_undetermined():
    els = [Element(id=n, label=n, type="Driver") for n in ("A", "B", "C")]
    conns = [Connection(source="A", target="B", strength="medium", confidence=3),
             Connection(source="B", target="C", strength="medium", confidence=3),
             Connection(source="C", target="A", strength="medium", confidence=3)]
    res = network.influence_dependence(IsaData(elements=els, connections=conns))
    assert {r["quadrant"] for r in res.values()} == {"undetermined"}


def test_influence_dependence_skips_self_loops():
    els = [Element(id="A", label="A", type="Driver"),
           Element(id="B", label="B", type="State")]
    conns = [Connection(source="A", target="A", strength="strong", confidence=1),  # ignored
             Connection(source="A", target="B", strength="medium", confidence=1)]  # w=2
    res = network.influence_dependence(IsaData(elements=els, connections=conns))
    assert res["A"]["influence"] == 2.0      # self-loop not added
    assert res["A"]["dependence"] == 0.0     # self-loop not added to dependence either


def test_influence_dependence_dedups_parallel_edges():
    els = [Element(id="A", label="A", type="Driver"),
           Element(id="B", label="B", type="State")]
    conns = [Connection(source="A", target="B", strength="medium", confidence=1),  # w=2
             Connection(source="A", target="B", strength="strong", confidence=1)]  # w=3 (last wins)
    res = network.influence_dependence(IsaData(elements=els, connections=conns))
    assert res["A"]["influence"] == 3.0      # counted once, last-wins weight, not 5.0


def test_influence_dependence_is_sign_agnostic():
    els = [Element(id="A", label="A", type="Driver"),
           Element(id="B", label="B", type="State")]
    conns = [Connection(source="A", target="B", polarity="-", strength="strong", confidence=1)]
    res = network.influence_dependence(IsaData(elements=els, connections=conns))
    assert res["A"]["influence"] == 3.0      # negative polarity still positive magnitude


def test_influence_dependence_tie_boundary_and_nonuniform_cycle():
    # Non-uniform cycle: influence {A:1, B:2, C:3} mean 2 ; dependence {A:3, B:1, C:2} mean 2.
    # Both axes VARY (var=0.667) so the AND-both-axes degeneracy guard must NOT fire —
    # this pins AND-not-OR semantics. B sits EXACTLY at mean influence (2.0), so the
    # `>= mean` tie rule must place it on the HIGH influence side: a `>` implementation
    # would misclassify B as buffering and fail this test.
    els = [Element(id=n, label=n, type="Driver") for n in ("A", "B", "C")]
    conns = [Connection(source="A", target="B", strength="weak",   confidence=1),  # w=1
             Connection(source="B", target="C", strength="medium", confidence=1),  # w=2
             Connection(source="C", target="A", strength="strong", confidence=1)]  # w=3
    res = network.influence_dependence(IsaData(elements=els, connections=conns))
    assert res["B"]["influence"] == 2.0          # exactly mean_inf
    assert res["B"]["quadrant"] == "active"      # tie -> high side (fails under '>')
    assert res["A"]["quadrant"] == "reactive"
    assert res["C"]["quadrant"] == "critical"
    # Differentiated graph -> distinct quadrants, NOT all 'undetermined'.
    assert len({r["quadrant"] for r in res.values()}) == 3


def test_normalize_delay_table():
    from sespy.constants import normalize_delay
    cases = {
        "immediate": "immediate", "short": "short", "long": "long",
        "SHORT": "short", "Long": "long", "  short  ": "short",
        "": "immediate", "no": "immediate", "none": "immediate",
        "false": "immediate", "0": "immediate", "0.0": "immediate", "-": "immediate",
        "3": "short", "5y": "short", "lag": "short", "delayed": "short",
    }
    for raw, exp in cases.items():
        assert normalize_delay(raw) == exp, (raw, normalize_delay(raw))
    assert normalize_delay(None) == "immediate"


# ---------------------------------------------------------------------------
# Task 2: loop_has_delay + classify_loops behavior/delayed
# ---------------------------------------------------------------------------

def _delay_fixture(ab_polarity, ab_delay, ba_polarity="+", ba_delay="immediate"):
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id="A", label="A", type="Drivers"),
           Element(id="B", label="B", type="State")]
    conns = [Connection(source="A", target="B", polarity=ab_polarity, delay=ab_delay),
             Connection(source="B", target="A", polarity=ba_polarity, delay=ba_delay)]
    return IsaData(elements=els, connections=conns)


def test_classify_loops_oscillating_when_balancing_and_delayed():
    isa = _delay_fixture(ab_polarity="-", ab_delay="short")  # 1 negative -> Balancing
    rows = network.classify_loops(network.feedback_loops(isa), isa)
    assert rows, "expected >=1 loop"
    r = rows[0]
    assert r["type"] == "Balancing"
    assert r["delayed"] is True
    assert r["behavior"] == "oscillating"


def test_classify_loops_delayed_reinforcing_stays_reinforcing():
    isa = _delay_fixture(ab_polarity="+", ab_delay="short")  # 0 negatives -> Reinforcing
    r = network.classify_loops(network.feedback_loops(isa), isa)[0]
    assert r["type"] == "Reinforcing"
    assert r["delayed"] is True
    assert r["behavior"] == "reinforcing"


def test_classify_loops_immediate_balancing_not_oscillating():
    isa = _delay_fixture(ab_polarity="-", ab_delay="immediate")
    r = network.classify_loops(network.feedback_loops(isa), isa)[0]
    assert r["type"] == "Balancing"
    assert r["delayed"] is False
    assert r["behavior"] == "balancing"


def test_classify_loops_behavior_buckets_sum_to_total(isa):
    rows = network.classify_loops(network.feedback_loops(isa), isa)
    counts = {b: sum(1 for r in rows if r["behavior"] == b)
              for b in ("reinforcing", "balancing", "oscillating")}
    assert sum(counts.values()) == len(rows)


def test_loop_has_delay_parallel_edges_last_wins():
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id="A", label="A", type="Drivers"),
           Element(id="B", label="B", type="State")]
    # Two A->B edges; last one wins the (source,target) lookup.
    isa_delayed = IsaData(elements=els, connections=[
        Connection(source="A", target="B", delay="immediate"),
        Connection(source="A", target="B", delay="short"),     # last -> delayed
        Connection(source="B", target="A", delay="immediate"),
    ])
    assert network.loop_has_delay(["A", "B"], isa_delayed) is True
    isa_immediate = IsaData(elements=els, connections=[
        Connection(source="A", target="B", delay="short"),
        Connection(source="A", target="B", delay="immediate"),  # last -> immediate
        Connection(source="B", target="A", delay="immediate"),
    ])
    assert network.loop_has_delay(["A", "B"], isa_immediate) is False


# ---------------------------------------------------------------------------
# Task 3: done-criterion — sample seed must yield ≥1 oscillating loop
# ---------------------------------------------------------------------------

def test_sample_has_oscillating_loop(isa):
    rows = network.classify_loops(network.feedback_loops(isa), isa)
    osc = [r for r in rows if r["behavior"] == "oscillating"]
    assert len(osc) >= 1, "sample seed missing — expected >=1 oscillating loop"


# ---------------------------------------------------------------------------
# Task 1 (B2): delay_edge_kwargs shared helper + sample guard
# ---------------------------------------------------------------------------

def test_delay_edge_kwargs():
    from sespy.data_structure import Connection
    from sespy.network import delay_edge_kwargs
    short = delay_edge_kwargs(Connection(source="A", target="B", polarity="+", delay="short"))
    assert short["dashes"] is True
    assert short["title"] == "+ · short"
    imm = delay_edge_kwargs(Connection(source="A", target="B", polarity="+", delay="immediate"))
    assert imm["dashes"] is False
    assert imm["title"] == "+ · immediate"
    neg = delay_edge_kwargs(Connection(source="A", target="B", polarity="-", delay="long"))
    assert neg["dashes"] is True
    assert neg["title"] == "- · long"


def test_sample_has_a_delayed_connection(isa):
    from sespy.constants import normalize_delay
    delayed = sum(1 for c in isa.connections if normalize_delay(c.delay) != "immediate")
    assert delayed >= 1, "sample lost its seeded delayed edge"


# ---------------------------------------------------------------------------
# Task 1 (quadrant): axis_threshold, influence_dependence(split=), influence_skew
# ---------------------------------------------------------------------------

def test_axis_threshold():
    assert network.axis_threshold([1, 2, 3, 4], "mean") == 2.5
    assert network.axis_threshold([1, 2, 3, 4], "median") == 2.5
    assert network.axis_threshold([1, 2, 3, 100], "mean") == 26.5
    assert network.axis_threshold([1, 2, 3, 100], "median") == 2.5  # robust to outlier


def test_influence_dependence_default_is_mean(isa):
    assert network.influence_dependence(isa) == network.influence_dependence(isa, split="mean")


def test_influence_dependence_median_reclassifies_sample(isa):
    mean_q = network.influence_dependence(isa, split="mean")
    med_q = network.influence_dependence(isa, split="median")
    # Empirically verified on data/sample_ses.json (mean_inf 12.18, median_inf 12.0).
    # D001 influence == 12.0 == median_inf — the >= tie-rule boundary node; if the
    # sample changes so this no longer holds, re-derive a new pinned node (do NOT
    # delete this assertion).
    assert mean_q["D001"]["quadrant"] == "buffering"
    assert med_q["D001"]["quadrant"] == "active"
    assert any(mean_q[k]["quadrant"] != med_q[k]["quadrant"] for k in mean_q)


def _skew_fixture():
    """isa where node 'A' has 4 strong out-edges (influence 12) and each of
    B,C,D,E has 1 weak out-edge (influence 1) → nz=[12,1,1,1,1], max 12 > 3·1."""
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id=i, label=i, type="Drivers") for i in ("A", "B", "C", "D", "E")]
    conns = [Connection(source="A", target=t, strength="strong", confidence=1)
             for t in ("B", "C", "D", "E")]
    conns += [Connection(source=s, target="A", strength="weak", confidence=1)
              for s in ("B", "C", "D", "E")]
    return IsaData(elements=els, connections=conns)


def test_influence_skew_true_on_hub():
    assert network.influence_skew(_skew_fixture()) is True


def test_influence_skew_false_balanced():
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id=i, label=i, type="Drivers") for i in ("A", "B", "C")]
    conns = [Connection(source="A", target="B", strength="medium", confidence=1),
             Connection(source="B", target="C", strength="medium", confidence=1),
             Connection(source="C", target="A", strength="medium", confidence=1)]
    assert network.influence_skew(IsaData(elements=els, connections=conns)) is False


def test_influence_skew_false_boundary():
    # nz = [6, 2, 2, 2]: max 6 == 3*median 2 -> strict '>' is False.
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id=i, label=i, type="Drivers") for i in ("H", "B", "C", "D", "S")]
    conns = [
        Connection(source="H", target="S", strength="strong", confidence=2),  # H influence 6
        Connection(source="B", target="S", strength="medium", confidence=1),  # B influence 2
        Connection(source="C", target="S", strength="medium", confidence=1),  # C influence 2
        Connection(source="D", target="S", strength="medium", confidence=1),  # D influence 2
    ]
    assert network.influence_skew(IsaData(elements=els, connections=conns)) is False


def test_influence_skew_false_empty():
    from sespy.data_structure import IsaData
    assert network.influence_skew(IsaData()) is False


def test_influence_skew_false_on_default_sample(isa):
    # The shipped sample is NOT skew-flagged: max influence 23 ≯ 3·median 12.
    # This pins the e2e's premise that the skew caption does NOT show on the
    # default view (so the e2e correctly does not assert the caption).
    assert network.influence_skew(isa) is False


# ---------------------------------------------------------------------------
# Task 1 (D2D MC): perturbation primitives
# ---------------------------------------------------------------------------

def _isa(conns):
    """Build an IsaData whose elements are exactly the ids referenced by conns."""
    ids = sorted({c.source for c in conns} | {c.target for c in conns})
    els = [Element(id=i, label=i, type="pressure") for i in ids]
    return IsaData(elements=els, connections=conns)


def test_perturb_prob_endpoints():
    assert network._perturb_prob(5, 0.5) == 0.0
    assert network._perturb_prob(1, 0.5) == 0.5
    assert network._perturb_prob(3, 0.5) == 0.25
    # confidence clamps to [1, 5]
    assert network._perturb_prob(9, 0.5) == 0.0
    assert network._perturb_prob(0, 0.5) == 0.5


def test_perturbed_connections_certain_graph_never_changes():
    conns = [Connection("A", "B", polarity="+", confidence=5),
             Connection("B", "A", polarity="-", confidence=5)]
    isa = _isa(conns)
    rng = np.random.default_rng(0)
    for _ in range(200):
        out = network._perturbed_connections(isa, 0.5, rng)
        assert {(c.source, c.target, c.polarity) for c in out} == {
            ("A", "B", "+"), ("B", "A", "-")}


def test_perturbed_connections_low_confidence_drops_and_flips():
    conns = [Connection("A", "B", polarity="+", confidence=1),
             Connection("B", "A", polarity="+", confidence=1)]
    isa = _isa(conns)
    rng = np.random.default_rng(0)
    saw_drop = saw_flip = False
    for _ in range(500):
        out = network._perturbed_connections(isa, 0.5, rng)
        if len(out) < 2:
            saw_drop = True
        if any(c.polarity == "-" for c in out):
            saw_flip = True
    assert saw_drop and saw_flip


# ---------------------------------------------------------------------------
# Task 2 (D2D MC): uncertainty_scores aggregation
# ---------------------------------------------------------------------------

def test_uncertainty_regression_anchor_certain_graph():
    # All confidence-5 -> p=0 -> every draw equals the point estimate.
    conns = [Connection("A", "B", polarity="+", confidence=5),
             Connection("B", "C", polarity="-", confidence=5),
             Connection("C", "A", polarity="+", confidence=5)]
    isa = _isa(conns)
    point = network.leverage_scores(isa)
    res = network.uncertainty_scores(isa, n_samples=50, seed=1)
    for nid, lev in res["leverage"].items():
        assert lev["std"] == 0.0
        assert lev["mean"] == point[nid]
        assert lev["ci_low"] == lev["ci_high"] == point[nid]
    assert len(res["loops"]) == 1
    loop = res["loops"][0]
    assert loop["existence_prob"] == 1.0
    # A->B(+), B->C(-), C->A(+): one negative edge -> Balancing.
    assert loop["balancing_prob"] == 1.0
    assert loop["reinforcing_prob"] == 0.0
    assert loop["contested"] is False


def test_uncertainty_empty_graph():
    res = network.uncertainty_scores(IsaData(), n_samples=10, seed=0)
    assert res == {"n_samples": 10, "leverage": {}, "loops": [],
                   "leverage_has_eigenvector": True,
                   "leverage_draws_without_eigenvector": 0}


def test_uncertainty_no_cycles():
    conns = [Connection("A", "B", polarity="+", confidence=3)]
    res = network.uncertainty_scores(_isa(conns), n_samples=20, seed=0)
    assert res["loops"] == []
    assert set(res["leverage"]) == {"A", "B"}


def test_uncertainty_deterministic_seed():
    conns = [Connection("A", "B", polarity="+", confidence=1),
             Connection("B", "A", polarity="+", confidence=1)]
    isa = _isa(conns)
    a = network.uncertainty_scores(isa, n_samples=100, seed=7)
    b = network.uncertainty_scores(isa, n_samples=100, seed=7)
    c = network.uncertainty_scores(isa, n_samples=100, seed=8)
    assert a == b
    assert a != c


def test_uncertainty_default_seed_repeats_and_none_is_random():
    # Not a uniform ring: its scores differ, so the solver's rounding shows.
    pairs = [("A", "B"), ("B", "C"), ("C", "A"), ("A", "C")]
    isa = _isa([Connection(a, b, polarity="+", confidence=1) for a, b in pairs])

    def run(**kw):
        res = network.uncertainty_scores(isa, n_samples=100, **kw)
        values = [v for lev in res["leverage"].values() for v in lev.values()]
        return values, [lp["existence_prob"] for lp in res["loops"]]

    first = run()
    for again in (run(), run(seed=0)):
        assert again[0] == pytest.approx(first[0], abs=1e-9)
        assert again[1] == first[1]
    drawn = [run(seed=None)[1] for _ in range(6)]
    assert any(d != drawn[0] for d in drawn[1:])


def test_uncertainty_counts_draws_without_the_eigenvector_term(monkeypatch):
    # Which graphs the solver fails on depends on the networkx version: simulate it.
    isa = _isa([Connection("A", "B", confidence=5), Connection("B", "A", confidence=5)])
    real = network._centrality_with_status
    draws = []

    def fake(x):
        if x is isa:
            return real(x)[0], True
        draws.append(x)
        return real(x)[0], len(draws) > 3

    monkeypatch.setattr(network, "_centrality_with_status", fake)
    res = network.uncertainty_scores(isa, n_samples=10)
    assert len(draws) == 10
    assert res["leverage_has_eigenvector"] is True
    assert res["leverage_draws_without_eigenvector"] == 3


def test_uncertainty_scores_draws_like_a_model_without_the_eigenvector_term(monkeypatch):
    # The model lacks the term but every draw has it: no draw may use it.
    isa = _isa([Connection("A", "B", confidence=5), Connection("B", "C", confidence=5)])
    real = network._centrality_with_status
    calls = []

    def fake(x):
        m, _ = real(x)
        calls.append(x)
        if x is isa:
            return {**m, "eigenvector": {n: 0.0 for n in m["eigenvector"]}}, False
        return {**m, "eigenvector": {"A": 0.0, "B": 0.0, "C": 1.0}}, True

    monkeypatch.setattr(network, "_centrality_with_status", fake)
    res = network.uncertainty_scores(isa, n_samples=5)
    point = network.leverage_scores(isa)
    assert len(calls) > 5 and res["leverage_has_eigenvector"] is False
    for nid, lev in res["leverage"].items():
        assert lev["mean"] == pytest.approx(point[nid])


def test_loop_ids_name_the_same_loop_in_every_function():
    import numpy as np

    pairs = [("A", "B"), ("B", "A"), ("C", "D"), ("D", "E"), ("E", "C"), ("B", "B")]
    isa = _isa([Connection(a, b, polarity="+", confidence=5) for a, b in pairs])
    ids = [e.id for e in isa.elements]
    want = {"L001": ["A", "B"], "L002": ["C", "D", "E"]}
    for cycles in ([["B"], ["D", "E", "C"], ["B", "A"]],
                   [["A", "B"], ["B"], ["E", "C", "D"]]):
        dom = network.loop_dominance(isa, np.ones((3, len(ids))), ids, cycles=cycles)
        assert {r["loop_id"]: r["nodes"] for r in dom["rows"]} == want
        for rows in (network.classify_loops(cycles, isa),
                     network.uncertainty_scores(isa, cycles=cycles, n_samples=2)["loops"]):
            # The self-loop is kept, after the loops loop_dominance numbers.
            assert {r["id"]: r["nodes"] for r in rows} == {**want, "L003": ["B"]}


def test_uncertainty_low_confidence_widens_and_lowers_existence():
    conns = [Connection("A", "B", polarity="+", confidence=1),
             Connection("B", "C", polarity="+", confidence=1),
             Connection("C", "A", polarity="+", confidence=1)]
    res = network.uncertainty_scores(_isa(conns), n_samples=500, seed=0)
    assert any(lev["std"] > 0 for lev in res["leverage"].values())
    assert res["loops"][0]["existence_prob"] < 1.0


def test_uncertainty_contested_loop():
    # A->B certain (+); B->A uncertain (+, conf 1). When the uncertain edge
    # survives it flips ~50% -> loop polarity ~50/50 -> contested.
    conns = [Connection("A", "B", polarity="+", confidence=5),
             Connection("B", "A", polarity="+", confidence=1)]
    res = network.uncertainty_scores(_isa(conns), n_samples=3000, seed=1)
    assert len(res["loops"]) == 1
    lp = res["loops"][0]
    assert lp["contested"] is True
    assert 0.2 <= lp["reinforcing_prob"] <= 0.8


def test_uncertainty_respects_supplied_cycles():
    conns = [Connection("A", "B", polarity="+", confidence=5),
             Connection("B", "A", polarity="+", confidence=5)]
    isa = _isa(conns)
    res = network.uncertainty_scores(isa, cycles=[["A", "B"]], n_samples=10, seed=0)
    assert [lp["nodes"] for lp in res["loops"]] == [["A", "B"]]
    assert res["loops"][0]["id"] == "L001"


# ---------------------------------------------------------------------------
# recompute_consensus
# ---------------------------------------------------------------------------

def test_recompute_consensus_empty_is_noop():
    from sespy.data_structure import Connection
    c = Connection(source="A", target="B", polarity="-", strength="strong", confidence=5, delay="long")
    out = network.recompute_consensus(c)
    assert (out.polarity, out.strength, out.confidence, out.delay) == ("-", "strong", 5, "long")
    assert out is not c  # returns a copy


def test_recompute_consensus_confidence_weighted_strength():
    from sespy.data_structure import Connection, Rating
    c = Connection(source="A", target="B", ratings=[
        Rating(rater_id="s1", strength="weak", confidence=5, polarity="+"),
        Rating(rater_id="s2", strength="strong", confidence=1, polarity="+"),
    ])
    out = network.recompute_consensus(c)
    # weighted rank = (1*5 + 3*1)/6 = 1.33 -> rank 1 -> "weak"; conf = round((5+1)/2)=3
    assert out.strength == "weak"
    assert out.confidence == 3
    assert out.polarity == "+"


def test_recompute_consensus_majority_and_tie_polarity():
    from sespy.data_structure import Connection, Rating
    maj = network.recompute_consensus(Connection(source="A", target="B", ratings=[
        Rating(rater_id="a", polarity="+"), Rating(rater_id="b", polarity="+"),
        Rating(rater_id="c", polarity="-"),
    ]))
    assert maj.polarity == "+"
    tie = network.recompute_consensus(Connection(source="A", target="B", ratings=[
        Rating(rater_id="a", polarity="+"), Rating(rater_id="b", polarity="-"),
    ]))
    assert tie.polarity == "+"  # tie in count and confidence: keeps the stored "+"


def test_recompute_consensus_delay_mode():
    from sespy.data_structure import Connection, Rating
    out = network.recompute_consensus(Connection(source="A", target="B", ratings=[
        Rating(rater_id="a", delay="short"), Rating(rater_id="b", delay="short"),
        Rating(rater_id="c", delay="immediate"),
    ]))
    assert out.delay == "short"


# ---------------------------------------------------------------------------
# Task 1 (D2D C2): upsert_rating + remove_rating (rating mutation helpers)
# ---------------------------------------------------------------------------

def test_upsert_rating_adds_and_recomputes():
    from sespy.data_structure import Connection, Rating
    c = Connection(source="A", target="B")  # ratings=[]
    out = network.upsert_rating(c, Rating(rater_id="s1", strength="strong", confidence=5, polarity="+", delay="short"))
    assert len(out.ratings) == 1
    assert out.strength == "strong" and out.confidence == 5 and out.delay == "short"
    assert c.ratings == []  # input unmutated (pure)


def test_upsert_rating_replaces_same_rater():
    from sespy.data_structure import Connection, Rating
    c = network.upsert_rating(Connection(source="A", target="B"),
                              Rating(rater_id="s1", strength="weak", confidence=2, polarity="+"))
    out = network.upsert_rating(c, Rating(rater_id="s1", strength="strong", confidence=5, polarity="+"))
    assert len(out.ratings) == 1            # replaced, not duplicated
    assert out.ratings[0].strength == "strong"
    assert out.strength == "strong" and out.confidence == 5


def test_remove_rating_drops_and_recomputes():
    from sespy.data_structure import Connection, Rating
    c = Connection(source="A", target="B", ratings=[
        Rating(rater_id="s1", strength="weak", confidence=1, polarity="-"),
        Rating(rater_id="s2", strength="strong", confidence=5, polarity="+"),
    ])
    c = network.recompute_consensus(c)
    out = network.remove_rating(c, "s1")
    assert [r.rater_id for r in out.ratings] == ["s2"]
    assert out.strength == "strong" and out.polarity == "+"
    assert len(c.ratings) == 2  # input unmutated


def test_remove_last_rating_freezes_consensus():
    from sespy.data_structure import Connection, Rating
    c = network.upsert_rating(Connection(source="A", target="B"),
                              Rating(rater_id="s1", strength="strong", confidence=5, polarity="-", delay="long"))
    out = network.remove_rating(c, "s1")
    assert out.ratings == []
    # no-op recompute on empty ratings: scalars stay at last consensus
    assert (out.strength, out.confidence, out.polarity, out.delay) == ("strong", 5, "-", "long")


# connection_disagreement

def test_disagreement_polarity_split_is_contested():
    from sespy.data_structure import Connection, Rating
    d = network.connection_disagreement(Connection(source="A", target="B", ratings=[
        Rating(rater_id="a", strength="weak", confidence=2, polarity="+"),
        Rating(rater_id="b", strength="strong", confidence=5, polarity="-"),
    ]))
    assert d["polarity_contested"] is True
    assert d["strength_spread"] == 2.0   # rank 3 - rank 1
    assert d["confidence_spread"] == 3.0  # 5 - 2


def test_disagreement_unanimous_not_contested():
    from sespy.data_structure import Connection, Rating
    d = network.connection_disagreement(Connection(source="A", target="B", ratings=[
        Rating(rater_id="a", polarity="+"), Rating(rater_id="b", polarity="+"),
    ]))
    assert d["polarity_contested"] is False


def test_disagreement_under_two_ratings_is_zero():
    from sespy.data_structure import Connection, Rating
    one = network.connection_disagreement(Connection(source="A", target="B",
        ratings=[Rating(rater_id="a", polarity="-")]))
    assert one == {"polarity_contested": False, "strength_spread": 0.0, "confidence_spread": 0.0}
    none = network.connection_disagreement(Connection(source="A", target="B"))
    assert none == {"polarity_contested": False, "strength_spread": 0.0, "confidence_spread": 0.0}


# ---------------------------------------------------------------------------
# Task 1 (C3): disagreement_cell + displayed_pairs
# ---------------------------------------------------------------------------


def test_disagreement_cell_contested():
    d = {"polarity_contested": True, "strength_spread": 2.0, "confidence_spread": 3.0}
    assert network.disagreement_cell(d, contested_label="Contested") == "⚠ Contested"


def test_disagreement_cell_spread():
    d = {"polarity_contested": False, "strength_spread": 2.0, "confidence_spread": 3.0}
    assert network.disagreement_cell(d, contested_label="Contested") == "~ 2/3"


def test_disagreement_cell_spread_confidence_only():
    d = {"polarity_contested": False, "strength_spread": 0.0, "confidence_spread": 4.0}
    assert network.disagreement_cell(d, contested_label="X") == "~ 0/4"


def test_disagreement_cell_none():
    d = {"polarity_contested": False, "strength_spread": 0.0, "confidence_spread": 0.0}
    assert network.disagreement_cell(d, contested_label="Contested") == "—"


def test_disagreement_cell_from_real_connection_disagreement():
    from sespy.data_structure import Connection, Rating
    # +/- split → contested
    c = Connection(source="A", target="B", ratings=[
        Rating(rater_id="s1", polarity="+"), Rating(rater_id="s2", polarity="-")])
    assert network.disagreement_cell(network.connection_disagreement(c),
                                     contested_label="Contested") == "⚠ Contested"
    # same sign, weak vs strong → spread (strength rank 1 vs 3 → 2; confidence 3/3 → 0)
    c2 = Connection(source="A", target="B", ratings=[
        Rating(rater_id="s1", polarity="+", strength="weak", confidence=3),
        Rating(rater_id="s2", polarity="+", strength="strong", confidence=3)])
    assert network.disagreement_cell(network.connection_disagreement(c2),
                                     contested_label="X") == "~ 2/0"
    # single rating → none
    c3 = Connection(source="A", target="B", ratings=[Rating(rater_id="s1")])
    assert network.disagreement_cell(network.connection_disagreement(c3),
                                     contested_label="X") == "—"


def test_displayed_pairs_full_and_filtered_preserve_true_index():
    from sespy.data_structure import Connection, Rating
    # connections[0] is NOT contested; connections[1] IS (+/- split).
    c0 = Connection(source="A", target="B")  # no ratings → not contested
    c1 = Connection(source="B", target="C", ratings=[
        Rating(rater_id="s1", polarity="+"), Rating(rater_id="s2", polarity="-")])
    conns = [c0, c1]
    # Filter off: full list, indices intact.
    assert network.displayed_pairs(conns, contested_only=False) == [(0, c0), (1, c1)]
    # Filter on: only the contested row, and it KEEPS true index 1 (NOT 0).
    pairs = network.displayed_pairs(conns, contested_only=True)
    assert pairs == [(1, c1)]
    assert pairs[0][0] == 1  # the index-contract guarantee: displayed-row-0 → true idx 1


# ---------------------------------------------------------------------------
# Task 1 (leverage-typology): leverage_realm
# ---------------------------------------------------------------------------


def test_leverage_realm_all_dapsiwrm_types():
    expected = {
        "Drivers": "intent",
        "Activities": "design",
        "Responses": "design",
        "Marine Processes & Functioning": "feedbacks",
        "Pressures": "parameters",
        "Ecosystem Services": "parameters",
        "Goods & Benefits": "parameters",
    }
    for etype, token in expected.items():
        assert network.leverage_realm(etype) == token


def test_leverage_realm_unknown_returns_empty():
    assert network.leverage_realm("Measures") == ""
    assert network.leverage_realm("") == ""
    assert network.leverage_realm("Bogus") == ""


# ---------------------------------------------------------------------------
# Task 1 (social-ecological fit)
# ---------------------------------------------------------------------------


def test_subsystem_classifies_all_types():
    assert network.subsystem("Drivers") == "social"
    assert network.subsystem("Activities") == "social"
    assert network.subsystem("Responses") == "social"
    assert network.subsystem("Goods & Benefits") == "social"
    assert network.subsystem("Pressures") == "ecological"
    assert network.subsystem("Marine Processes & Functioning") == "ecological"
    assert network.subsystem("Ecosystem Services") == "ecological"
    assert network.subsystem("Measures") == ""
    assert network.subsystem("Bogus") == ""


def test_fit_fully_crossed():
    isa = IsaData(
        elements=[Element(id="D", label="d", type="Drivers"),
                  Element(id="P", label="p", type="Pressures")],
        connections=[Connection(source="D", target="P")],
    )
    r = network.social_ecological_fit(isa)
    assert r["cross_edges"] == 1 and r["total_edges"] == 1 and r["fit"] == 1.0
    assert r["n_social"] == 1 and r["n_ecological"] == 1 and r["n_other"] == 0


def test_fit_siloed_both_subsystems():
    isa = IsaData(
        elements=[Element(id="D", label="d", type="Drivers"),
                  Element(id="A", label="a", type="Activities"),
                  Element(id="P", label="p", type="Pressures"),
                  Element(id="ES", label="e", type="Ecosystem Services")],
        connections=[Connection(source="D", target="A"),
                     Connection(source="P", target="ES")],
    )
    r = network.social_ecological_fit(isa)
    assert r == {"n_social": 2, "n_ecological": 2, "n_other": 0,
                 "within_social_edges": 1, "within_ecological_edges": 1,
                 "cross_edges": 0, "total_edges": 2, "fit": 0.0}


def test_fit_empty_graph():
    r = network.social_ecological_fit(IsaData())
    assert r["total_edges"] == 0 and r["fit"] == 0.0


def test_fit_excludes_measures_self_loop_and_dangling():
    isa = IsaData(
        elements=[Element(id="D", label="d", type="Drivers"),
                  Element(id="M", label="m", type="Measures")],
        connections=[Connection(source="D", target="M"),   # touches unclassified → excluded
                     Connection(source="D", target="D"),   # self-loop → skipped
                     Connection(source="D", target="X")],  # dangling → skipped
    )
    r = network.social_ecological_fit(isa)
    assert r["n_other"] == 1
    assert r["total_edges"] == 0 and r["fit"] == 0.0


def test_fit_sample_golden():
    root = Path(__file__).resolve().parents[1]
    r = network.social_ecological_fit(load_sample(root / "data" / "sample_ses.json"))
    assert r["cross_edges"] == 8
    assert r["within_social_edges"] == 6
    assert r["within_ecological_edges"] == 6
    assert r["total_edges"] == 20
    assert r["n_other"] == 0
    assert round(r["fit"], 2) == 0.40


# ---------------------------------------------------------------------------
# Task 1 (loops): disagreement_aware_loop_flagging
# ---------------------------------------------------------------------------

def test_loop_polarity_contested():
    from sespy.data_structure import Connection, Element, IsaData, Rating

    els = [Element(id="A", label="A", type="Drivers"),
           Element(id="B", label="B", type="Pressures")]

    def rating(pol):
        return Rating(rater_id=f"r{pol}", strength="medium", confidence=3,
                      polarity=pol, delay="immediate")

    # A→B carries two sign-disagreeing ratings → the loop A→B→A is contested.
    contested = IsaData(elements=els, connections=[
        Connection(source="A", target="B", polarity="+", ratings=[rating("+"), rating("-")]),
        Connection(source="B", target="A", polarity="+", ratings=[]),
    ])
    assert network.loop_polarity_contested(["A", "B"], contested) is True

    # Unanimous ratings → not contested.
    unanimous = IsaData(elements=els, connections=[
        Connection(source="A", target="B", polarity="+", ratings=[rating("+"), rating("+")]),
        Connection(source="B", target="A", polarity="+", ratings=[]),
    ])
    assert network.loop_polarity_contested(["A", "B"], unanimous) is False

    # <2 ratings → not contested.
    one = IsaData(elements=els, connections=[
        Connection(source="A", target="B", polarity="+", ratings=[rating("+")]),
        Connection(source="B", target="A", polarity="+", ratings=[]),
    ])
    assert network.loop_polarity_contested(["A", "B"], one) is False

    # A contested edge that is NOT on the loop path → not contested.
    els3 = els + [Element(id="C", label="C", type="Pressures")]
    offpath = IsaData(elements=els3, connections=[
        Connection(source="A", target="B", polarity="+", ratings=[]),
        Connection(source="B", target="A", polarity="+", ratings=[]),
        Connection(source="A", target="C", polarity="+", ratings=[rating("+"), rating("-")]),
    ])
    assert network.loop_polarity_contested(["A", "B"], offpath) is False


# ---------------------------------------------------------------------------
# governance_gap (issue #13, amended per the 2026-08-12 design review)
# ---------------------------------------------------------------------------


def _gg(elements, connections=()):
    return network.governance_gap(
        IsaData(elements=list(elements), connections=list(connections)))


def test_governance_gap_sample_golden():
    root = Path(__file__).resolve().parents[1]
    r = network.governance_gap(load_sample(root / "data" / "sample_ses.json"))
    assert r["gaps_by_type"]["Pressures"] == {"n": 3, "uncovered": ["P003"]}
    assert round(r["pressure_gap_fraction"], 3) == 0.333
    assert r["governance_orphans"] == []
    assert r["n_ecological"] == 8 and r["n_governance"] == 2
    assert r["n_unclassified"] == 0
    assert r["n_edges_considered"] == 20


def test_governance_gap_coverage_is_directed():
    els = [Element(id="R1", label="r", type="Responses"),
           Element(id="P1", label="p", type="Pressures")]
    # An ecological -> governance edge alone does NOT cover the pressure...
    r = _gg(els, [Connection(source="P1", target="R1")])
    assert r["gaps_by_type"]["Pressures"]["uncovered"] == ["P1"]
    assert r["pressure_gap_fraction"] == 1.0
    # ...adding the antiparallel governance -> ecological edge does, and the
    # pair stays two distinct directed edges (no undirected collapse).
    r = _gg(els, [Connection(source="P1", target="R1"),
                  Connection(source="R1", target="P1")])
    assert r["gaps_by_type"]["Pressures"]["uncovered"] == []
    assert r["pressure_gap_fraction"] == 0.0
    assert r["n_edges_considered"] == 2


def test_governance_gap_intent_chain_is_not_orphan():
    # R -> Drivers -> Activities -> Pressures reaches ecology only through
    # the "intent" realm; the Response must NOT be an orphan (consistency
    # with leverage_realm), while P1 stays uncovered (no DIRECT edge).
    els = [Element(id="R1", label="r", type="Responses"),
           Element(id="D1", label="d", type="Drivers"),
           Element(id="A1", label="a", type="Activities"),
           Element(id="P1", label="p", type="Pressures")]
    conns = [Connection(source="R1", target="D1"),
             Connection(source="D1", target="A1"),
             Connection(source="A1", target="P1")]
    r = _gg(els, conns)
    assert r["governance_orphans"] == []
    assert r["gaps_by_type"]["Pressures"]["uncovered"] == ["P1"]


def test_governance_gap_dead_end_response_is_orphan():
    els = [Element(id="R1", label="r", type="Responses"),
           Element(id="D1", label="d", type="Drivers"),
           Element(id="P1", label="p", type="Pressures")]
    r = _gg(els, [Connection(source="R1", target="D1")])
    assert r["governance_orphans"] == ["R1"]


def test_governance_gap_no_governance_shape():
    els = [Element(id="P1", label="p", type="Pressures")]
    r = _gg(els, [Connection(source="P1", target="P1")])  # self-loop only
    assert r["n_governance"] == 0
    assert r["n_edges_considered"] == 0
    assert r["pressure_gap_fraction"] == 1.0  # UI guards on n_governance
    assert r["governance_orphans"] == []


def test_governance_gap_no_ecological_still_reports_orphans():
    els = [Element(id="R1", label="r", type="Responses"),
           Element(id="D1", label="d", type="Drivers")]
    r = _gg(els, [Connection(source="R1", target="D1")])
    assert r["n_ecological"] == 0
    assert r["ecological_gap_fraction"] == 0.0  # never NaN
    assert r["pressure_gap_fraction"] == 0.0
    assert r["governance_orphans"] == ["R1"]


def test_governance_gap_empty_graph():
    r = network.governance_gap(IsaData())
    assert r == {
        "gaps_by_type": {},
        "pressure_gap_fraction": 0.0,
        "ecological_gap_fraction": 0.0,
        "governance_orphans": [],
        "n_ecological": 0,
        "n_governance": 0,
        "n_unclassified": 0,
        "n_edges_considered": 0,
    }


def test_governance_gap_edges_considered_definition():
    # n_edges_considered = unique directed (source, target) pairs after
    # dropping self-loops and dangling refs. Edges touching an UNTYPED node
    # still count (they are structure) — deliberately unlike
    # social_ecological_fit's total_edges, which classifies them away.
    els = [Element(id="R1", label="r", type="Responses"),
           Element(id="U1", label="u", type=""),
           Element(id="P1", label="p", type="Pressures")]
    conns = [Connection(source="R1", target="U1"),   # touches untyped: counts
             Connection(source="R1", target="U1"),   # duplicate: deduplicated
             Connection(source="U1", target="U1"),   # self-loop: skipped
             Connection(source="R1", target="X9"),   # dangling: skipped
             Connection(source="R1", target="P1")]   # counts
    r = _gg(els, conns)
    assert r["n_edges_considered"] == 2
    assert r["n_unclassified"] == 1


def test_governance_gap_measures_is_governance_forward_compat():
    # "Measures" is unreachable through every production ingress today
    # (persistent_storage.py:25 rejects it; no UI offers it). Synthetic-
    # IsaData precedent: test_fit_excludes_measures_self_loop_and_dangling.
    # Forward-compat: when the vocabulary widens, Measures must count as
    # governance, never as unclassified.
    els = [Element(id="M1", label="m", type="Measures"),
           Element(id="P1", label="p", type="Pressures")]
    r = _gg(els, [Connection(source="M1", target="P1")])
    assert r["n_governance"] == 1
    assert r["n_unclassified"] == 0
    assert r["gaps_by_type"]["Pressures"]["uncovered"] == []


# ---------------------------------------------------------------------------
# governance_actor_influence (issue #14)
# ---------------------------------------------------------------------------


def test_actor_influence_sample_golden():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    rows = network.governance_actor_influence(isa)
    # R002 dominates; R001 is peripheral (zero betweenness/eigenvector) —
    # the power-asymmetry pattern the source paper diagnoses.
    assert [r["id"] for r in rows] == ["R002", "R001"]
    assert rows[0]["label"] == "Mooring buoy program"
    assert set(rows[0]) == {"id", "label", "type", "betweenness",
                            "eigenvector", "pagerank", "influence"}
    lv = network.leverage_scores(isa)
    for r in rows:
        assert r["influence"] == lv[r["id"]]  # equal by construction
        assert r["type"] == "Responses"
    assert round(rows[0]["betweenness"], 4) == 0.0833
    assert round(rows[0]["eigenvector"], 4) == 0.3393
    assert round(rows[0]["pagerank"], 4) == 0.0592
    assert round(rows[1]["influence"], 4) == -4.0938


def test_actor_influence_no_governance_returns_empty():
    isa = IsaData(
        elements=[Element(id="P1", label="p", type="Pressures"),
                  Element(id="D1", label="d", type="Drivers")],
        connections=[Connection(source="D1", target="P1")],
    )
    assert network.governance_actor_influence(isa) == []


def test_actor_influence_empty_graph():
    assert network.governance_actor_influence(IsaData()) == []


def test_actor_influence_measures_forward_compat():
    # Synthetic-IsaData precedent for the unreachable "Measures" type
    # (see test_governance_gap_measures_is_governance_forward_compat).
    isa = IsaData(
        elements=[Element(id="M1", label="m", type="Measures"),
                  Element(id="P1", label="p", type="Pressures")],
        connections=[Connection(source="M1", target="P1")],
    )
    rows = network.governance_actor_influence(isa)
    assert [r["id"] for r in rows] == ["M1"]
    assert rows[0]["type"] == "Measures"


def test_actor_influence_tie_order_deterministic():
    # Two structurally identical Responses: equal influence, so the sort
    # must fall back to isa.elements order (R2 listed first wins).
    els = [Element(id="R2", label="b", type="Responses"),
           Element(id="R1", label="a", type="Responses"),
           Element(id="P1", label="p", type="Pressures")]
    conns = [Connection(source="R2", target="P1"),
             Connection(source="R1", target="P1")]
    rows = network.governance_actor_influence(
        IsaData(elements=els, connections=conns))
    assert [r["id"] for r in rows] == ["R2", "R1"]


def test_actor_influence_disconnected_graph_is_finite():
    import math
    els = [Element(id="R1", label="r", type="Responses"),
           Element(id="P1", label="p", type="Pressures"),
           Element(id="D1", label="d", type="Drivers")]
    rows = network.governance_actor_influence(
        IsaData(elements=els,
                connections=[Connection(source="D1", target="P1")]))
    assert len(rows) == 1
    assert all(math.isfinite(v) for v in rows[0].values()
               if isinstance(v, float))


# ---------------------------------------------------------------------------
# governance_concentration (issue #26)
# ---------------------------------------------------------------------------

_GC_KEYS = {"n_actors", "shannon_entropy", "normalised_entropy", "gini",
            "dominant_actor", "dominant_share"}


def _gc_isa(n_responses, *, symmetric=True):
    """n Responses onto one Pressure. symmetric → equal influence; else
    R1 is additionally brokered (D1 → R1 → P2) so it dominates."""
    els = [Element(id=f"R{i}", label=f"r{i}", type="Responses")
           for i in range(1, n_responses + 1)]
    els.append(Element(id="P1", label="p", type="Pressures"))
    conns = [Connection(source=f"R{i}", target="P1")
             for i in range(1, n_responses + 1)]
    if not symmetric:
        # R1 becomes a broker (D1 → R1 → P1/P2): non-zero betweenness,
        # unlike the other Responses which stay pure sources.
        els.append(Element(id="D1", label="d", type="Drivers"))
        els.append(Element(id="P2", label="p2", type="Pressures"))
        conns += [Connection(source="D1", target="R1"),
                  Connection(source="R1", target="P2")]
    return IsaData(elements=els, connections=conns)


def test_governance_concentration_uniform_is_fully_distributed():
    gc = network.governance_concentration(_gc_isa(4))
    assert set(gc) == _GC_KEYS
    assert gc["n_actors"] == 4
    assert gc["normalised_entropy"] == pytest.approx(1.0)
    assert gc["shannon_entropy"] == pytest.approx(np.log(4))
    assert gc["gini"] == pytest.approx(0.0)
    assert gc["dominant_share"] == pytest.approx(0.25)
    assert gc["dominant_actor"] == "R1"  # tie → isa.elements order


def test_governance_concentration_dominant_actor_is_concentrated():
    gc = network.governance_concentration(_gc_isa(3, symmetric=False))
    assert gc["dominant_actor"] == "R1"
    assert gc["dominant_share"] > 0.5
    assert 0.0 <= gc["normalised_entropy"] < 0.5
    assert 0.0 < gc["gini"] <= 1.0


def test_governance_concentration_sample_golden():
    root = Path(__file__).resolve().parents[1]
    gc = network.governance_concentration(
        load_sample(root / "data" / "sample_ses.json"))
    # R002 leads R001 by ≈ 4.3 z-units → softmax share ≈ 1 / (1 + e^-4.3).
    assert gc["n_actors"] == 2
    assert gc["dominant_actor"] == "R002"
    assert round(gc["dominant_share"], 4) == 0.9865
    assert round(gc["normalised_entropy"], 4) == 0.1033
    assert round(gc["gini"], 4) == 0.4865


def test_governance_concentration_bounds_are_unit_interval():
    import math
    for isa in (_gc_isa(2), _gc_isa(5, symmetric=False)):
        gc = network.governance_concentration(isa)
        for k in ("normalised_entropy", "gini", "dominant_share"):
            assert 0.0 <= gc[k] <= 1.0 and math.isfinite(gc[k])
        assert math.isfinite(gc["shannon_entropy"])


def test_governance_concentration_single_actor_is_degenerate():
    gc = network.governance_concentration(_gc_isa(1))
    assert gc["n_actors"] == 1
    assert all(gc[k] is None for k in _GC_KEYS - {"n_actors"})


def test_governance_concentration_no_actors_is_degenerate():
    gc = network.governance_concentration(IsaData())
    assert gc["n_actors"] == 0
    assert all(gc[k] is None for k in _GC_KEYS - {"n_actors"})


def test_governance_concentration_leaves_actor_influence_untouched():
    isa = _gc_isa(3, symmetric=False)
    before = network.governance_actor_influence(isa)
    network.governance_concentration(isa)
    assert network.governance_actor_influence(isa) == before


# ---------------------------------------------------------------------------
# cascade_vulnerability (issue #15)
# ---------------------------------------------------------------------------


def _bridge_isa():
    """Two 2-cycles joined by a directed bridge: H1<->H2 -> BR -> H3<->H4."""
    els = [Element(id="H1", label="h1", type="Drivers"),
           Element(id="H2", label="h2", type="Activities"),
           Element(id="BR", label="bridge", type="Pressures"),
           Element(id="H3", label="h3", type="Marine Processes & Functioning"),
           Element(id="H4", label="h4", type="Ecosystem Services")]
    conns = [Connection(source="H1", target="H2"),
             Connection(source="H2", target="H1"),
             Connection(source="H2", target="BR"),
             Connection(source="BR", target="H3"),
             Connection(source="H3", target="H4"),
             Connection(source="H4", target="H3")]
    return IsaData(elements=els, connections=conns)


def test_cascade_sample_golden():
    root = Path(__file__).resolve().parents[1]
    r = network.cascade_vulnerability(load_sample(root / "data" / "sample_ses.json"))
    assert r["baseline"] == {"lccf": 1.0, "loop_count": 5}
    assert r["n_ranked"] == 17 and r["max_steps"] == 20
    assert len(r["steps"]) == 17
    assert r["cascade_threshold_node"] == "MPF1"
    first = r["steps"][0]
    assert first["removed_id"] == "MPF1"
    assert first["removed_label"] == "Posidonia meadows"
    assert round(first["lccf"], 4) == 0.5294
    assert first["loop_count"] == 1
    assert round(first["delta_lccf"], 4) == 0.4706
    # Steps 2-6 remove nodes outside the surviving LCC: no further drop.
    assert all(s["delta_lccf"] == 0.0 for s in r["steps"][1:6])


def test_cascade_bridge_collapse():
    r = network.cascade_vulnerability(_bridge_isa())
    assert r["baseline"] == {"lccf": 1.0, "loop_count": 2}
    assert [s["removed_id"] for s in r["steps"]] == ["H3", "BR", "H4", "H2", "H1"]
    assert r["cascade_threshold_node"] == "H3"
    assert round(r["steps"][0]["delta_lccf"], 4) == 0.4   # 1.0 -> 0.6
    assert round(r["steps"][1]["lccf"], 4) == 0.4          # BR removal
    assert r["steps"][-1]["lccf"] == 0.0                   # everything gone
    assert r["steps"][-1]["loop_count"] == 0


def test_cascade_step_cap_is_honest():
    r = network.cascade_vulnerability(_bridge_isa(), max_steps=2)
    assert len(r["steps"]) == 2
    assert r["n_ranked"] == 5 and r["max_steps"] == 2
    assert r["cascade_threshold_node"] == "H3"


def test_cascade_under_three_elements_trivial():
    for isa in (IsaData(),
                IsaData(elements=[Element(id="A", label="a", type="Drivers"),
                                  Element(id="B", label="b", type="Pressures")],
                        connections=[Connection(source="A", target="B")])):
        r = network.cascade_vulnerability(isa)
        assert r == {"baseline": {"lccf": 0.0, "loop_count": 0}, "steps": [],
                     "cascade_threshold_node": None, "early_warning_node": None,
                     "n_ranked": 0, "max_steps": 20}


def test_cascade_is_deterministic():
    a = network.cascade_vulnerability(_bridge_isa())
    b = network.cascade_vulnerability(_bridge_isa())
    assert a == b


def test_cascade_removal_follows_leverage_ranking():
    isa = _bridge_isa()
    lev = network.leverage_scores(isa)
    order = {el.id: i for i, el in enumerate(isa.elements)}
    expected = [el.id for el in sorted(isa.elements,
                                       key=lambda el: (-lev[el.id], order[el.id]))]
    r = network.cascade_vulnerability(isa)
    assert [s["removed_id"] for s in r["steps"]] == expected


# ---------------------------------------------------------------------------
# cascade KL-divergence early warning (issue #25)
# ---------------------------------------------------------------------------

def _isolated_isa(n):
    return IsaData(elements=[Element(id=f"N{i}", label=f"n{i}", type="Pressures")
                             for i in range(n)])


def test_kl_departure_rule_fires_on_first_spike_over_twice_running_median():
    assert network._kl_departure([0.1, 0.1, 0.1, 0.5]) == 3
    assert network._kl_departure([0.1, 0.1, 0.25, 0.1]) == 2


def test_kl_departure_rule_needs_two_earlier_steps():
    assert network._kl_departure([0.1, 5.0]) is None
    assert network._kl_departure([]) is None


def test_kl_departure_rule_silent_on_flat_series():
    assert network._kl_departure([0.0, 0.0, 0.0]) is None
    assert network._kl_departure([0.2, 0.2, 0.2, 0.2]) is None


def test_kl_departure_rule_spike_from_silence_counts():
    assert network._kl_departure([0.0, 0.0, 0.2]) == 2


def test_cascade_kl_is_finite_and_nonnegative():
    import math
    root = Path(__file__).resolve().parents[1]
    for isa in (load_sample(root / "data" / "sample_ses.json"), _bridge_isa()):
        r = network.cascade_vulnerability(isa)
        for step in r["steps"]:
            assert math.isfinite(step["kl_divergence"])
            assert step["kl_divergence"] >= 0.0


def test_cascade_kl_zero_when_degree_distribution_unchanged():
    # Four isolated nodes: every survivor set is all-degree-0, so each
    # step's distribution equals the previous one → KL exactly 0.
    r = network.cascade_vulnerability(_isolated_isa(4))
    assert [s["kl_divergence"] for s in r["steps"]] == [0.0, 0.0, 0.0, 0.0]
    assert r["early_warning_node"] is None


def test_cascade_early_warning_is_consistent_with_the_rule():
    import statistics
    root = Path(__file__).resolve().parents[1]
    for isa in (load_sample(root / "data" / "sample_ses.json"), _bridge_isa()):
        r = network.cascade_vulnerability(isa)
        kls = [s["kl_divergence"] for s in r["steps"]]
        idx = network._kl_departure(kls)
        if idx is None:
            assert r["early_warning_node"] is None
        else:
            assert r["early_warning_node"] == r["steps"][idx]["removed_id"]
            assert idx >= 2
            assert kls[idx] > 2 * statistics.median(kls[:idx])


def test_cascade_kl_sample_golden():
    # The sample's threshold is step 1 (MPF1), where no departure can fire
    # by construction (two earlier steps needed); the KL series departs at
    # step 7 (D002: 0.131 > 2 × median of the first six). Honest, not a
    # precursor here — the UI says so by printing both step numbers.
    root = Path(__file__).resolve().parents[1]
    r = network.cascade_vulnerability(load_sample(root / "data" / "sample_ses.json"))
    assert r["early_warning_node"] == "D002"
    assert r["steps"][6]["removed_id"] == "D002"
    assert round(r["steps"][0]["kl_divergence"], 4) == 0.0982
    assert round(r["steps"][6]["kl_divergence"], 4) == 0.1311
    assert r["steps"][-1]["kl_divergence"] == 0.0   # empty survivor set


def test_cascade_existing_fields_unchanged_by_kl():
    # Purely additive: the pre-#25 keys keep their values.
    r = network.cascade_vulnerability(_bridge_isa())
    assert [s["removed_id"] for s in r["steps"]] == ["H3", "BR", "H4", "H2", "H1"]
    assert r["cascade_threshold_node"] == "H3"
    assert set(r["steps"][0]) == {"step", "removed_id", "removed_label", "lccf",
                                  "loop_count", "delta_lccf", "kl_divergence"}


# ---------------------------------------------------------------------------
# causal_paths (issue #16)
# ---------------------------------------------------------------------------

_EMPTY_PATHS = {"paths": [], "counts": {"+": 0, "-": 0, "0": 0}, "truncated": False,
                "strongest_positive": None, "strongest_negative": None,
                "contradictory": False,
                "redundancy": {"edge_disjoint": 0, "node_disjoint": 0}}


def test_causal_paths_sample_single_positive():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    r = network.causal_paths(isa, "D001", "P001")
    assert [{k: p[k] for k in ("path", "length", "polarity")}
            for p in r["paths"]] == [{"path": ["D001", "A001", "P001"],
                                      "length": 2, "polarity": "+"}]
    assert r["counts"] == {"+": 1, "-": 0, "0": 0}
    assert r["truncated"] is False


def test_causal_paths_sample_two_negative_sorted():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    r = network.causal_paths(isa, "ES02", "D001")
    assert [p["path"] for p in r["paths"]] == [
        ["ES02", "GB02", "D002", "A003", "P003", "MPF1", "ES01", "GB01", "D001"],
        ["ES02", "GB02", "D002", "A003", "P003", "MPF1", "ES03", "GB01", "D001"],
    ]
    assert all(p["polarity"] == "-" and p["length"] == 8 for p in r["paths"])
    assert r["counts"] == {"+": 0, "-": 2, "0": 0}


def test_causal_paths_sample_no_route():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    assert network.causal_paths(isa, "D001", "ES02") == _EMPTY_PATHS


def test_causal_paths_truncation_is_honest():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    r = network.causal_paths(isa, "ES02", "D001", max_paths=1)
    assert len(r["paths"]) == 1
    assert r["truncated"] is True


def test_causal_paths_diamond_polarity():
    # A->B->D (one negative hop) and A->C->D (all positive): the compound
    # sign differs per route, and counts reflect both.
    els = [Element(id=i, label=i.lower(), type="Drivers") for i in "ABCD"]
    conns = [Connection(source="A", target="B", polarity="-"),
             Connection(source="B", target="D", polarity="+"),
             Connection(source="A", target="C", polarity="+"),
             Connection(source="C", target="D", polarity="+")]
    r = network.causal_paths(IsaData(elements=els, connections=conns), "A", "D")
    by_route = {tuple(p["path"]): p["polarity"] for p in r["paths"]}
    assert by_route == {("A", "B", "D"): "-", ("A", "C", "D"): "+"}
    assert r["counts"] == {"+": 1, "-": 1, "0": 0}


def test_causal_paths_even_negatives_are_positive():
    els = [Element(id=i, label=i.lower(), type="Drivers") for i in "ABC"]
    conns = [Connection(source="A", target="B", polarity="-"),
             Connection(source="B", target="C", polarity="-")]
    r = network.causal_paths(IsaData(elements=els, connections=conns), "A", "C")
    assert r["paths"][0]["polarity"] == "+"  # two negatives multiply out


def test_causal_paths_unsigned_hop_is_ambiguous():
    # Forward-looking: no current ingress emits a polarity outside {+,-},
    # but the sign arithmetic must not silently misread one.
    els = [Element(id=i, label=i.lower(), type="Drivers") for i in "ABC"]
    conns = [Connection(source="A", target="B", polarity=""),
             Connection(source="B", target="C", polarity="-")]
    r = network.causal_paths(IsaData(elements=els, connections=conns), "A", "C")
    assert r["paths"][0]["polarity"] == "0"
    assert r["counts"] == {"+": 0, "-": 0, "0": 1}


def test_causal_paths_degenerate_inputs():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    assert network.causal_paths(isa, "NOPE", "D001") == _EMPTY_PATHS
    assert network.causal_paths(isa, "D001", "NOPE") == _EMPTY_PATHS
    assert network.causal_paths(isa, "D001", "D001") == _EMPTY_PATHS
    assert network.causal_paths(IsaData(), "A", "B") == _EMPTY_PATHS


def test_causal_paths_cycles_yield_simple_paths_only():
    # A->B->A cycle plus B->C: only the simple path A->B->C may appear.
    els = [Element(id=i, label=i.lower(), type="Drivers") for i in "ABC"]
    conns = [Connection(source="A", target="B"),
             Connection(source="B", target="A"),
             Connection(source="B", target="C")]
    r = network.causal_paths(IsaData(elements=els, connections=conns), "A", "C")
    assert [p["path"] for p in r["paths"]] == [["A", "B", "C"]]


def test_causal_paths_deterministic():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    assert network.causal_paths(isa, "ES02", "D001") == \
        network.causal_paths(isa, "ES02", "D001")


def test_causal_paths_unreachable_on_dense_graph_is_fast():
    # No-route pair on a dense digraph: without reachability pruning,
    # all_simple_paths explores ~degree^max_length dead-end prefixes.
    # With pruning this returns the empty shape in milliseconds; a
    # regression makes this test hang rather than fail.
    import random
    rng = random.Random(11)
    els = [Element(id=f"N{i}", label=f"n{i}", type="Drivers") for i in range(60)]
    els.append(Element(id="ISOLATED", label="iso", type="Pressures"))
    conns = [Connection(source=f"N{i}", target=f"N{j}")
             for i in range(60) for j in range(60)
             if i != j and rng.random() < 0.3]
    r = network.causal_paths(IsaData(elements=els, connections=conns),
                             "N0", "ISOLATED")
    assert r == _EMPTY_PATHS


# ---------------------------------------------------------------------------
# causal_paths diagnostics (path diagnostics, library 1.20.0)
# ---------------------------------------------------------------------------

def _worked():
    from _paths_fixtures import worked_example_isa
    return worked_example_isa()


def _chain_isa(edges):
    """IsaData from (source, target, polarity, strength, confidence, delay)."""
    ids = sorted({e[0] for e in edges} | {e[1] for e in edges})
    return IsaData(
        elements=[Element(id=i, label=i, type="Drivers") for i in ids],
        connections=[Connection(source=s, target=t, polarity=p, strength=w,
                                confidence=c, delay=d)
                     for s, t, p, w, c, d in edges])


def test_path_score_lambda_constant():
    assert network.PATH_SCORE_LAMBDA == 0.2


def test_causal_paths_worked_example_ranking():
    r = network.causal_paths(_worked(), "I", "F")
    assert [p["path"] for p in r["paths"]] == [
        ["I", "C", "D", "S", "N", "F"], ["I", "X", "S", "N", "F"]]
    first, second = r["paths"]
    assert first["polarity"] == "+"
    assert first["score"] == pytest.approx(0.8**4 * 0.55 * math.exp(-0.8))
    assert second["polarity"] == "-"
    assert second["score"] == pytest.approx(0.55 * 0.30 * 0.80 * 0.55 * math.exp(-0.6))
    # the spec's snapped values (decision 7)
    assert round(first["score"], 3) == 0.101
    assert round(second["score"], 3) == 0.040


def test_causal_paths_worked_example_bottleneck_and_delay():
    first = network.causal_paths(_worked(), "I", "F")["paths"][0]
    assert first["bottleneck_edge"] == {"source": "N", "target": "F",
                                        "strength": "medium", "confidence": 3}
    assert first["delay_profile"] == {"immediate": 2, "short": 2, "long": 1}
    assert first["min_confidence"] == 3


def test_causal_paths_worked_example_strongest_and_contradictory():
    r = network.causal_paths(_worked(), "I", "F")
    assert r["strongest_positive"] is r["paths"][0]
    assert r["strongest_negative"] is r["paths"][1]
    assert r["contradictory"] is True


def test_causal_paths_worked_example_redundancy():
    r = network.causal_paths(_worked(), "I", "R")
    assert [p["path"] for p in r["paths"]] == [
        ["I", "C", "D", "S", "R"],
        ["I", "C", "D", "S", "W", "R"],
        ["I", "X", "S", "R"],
        ["I", "X", "S", "W", "R"],
    ]
    # greedy, strongest first: I,C,D,S,R and I,X,S,W,R share no link;
    # every route passes S, so only one is node-disjoint
    assert r["redundancy"] == {"edge_disjoint": 2, "node_disjoint": 1}


def test_causal_paths_score_ties_are_exact():
    # Same strength multiset in a different order. A product taken in path
    # order gives 0.3*0.8*0.8 == 0.192 but 0.8*0.8*0.3 == 0.19200000000000003;
    # the per-level product must tie bit-for-bit and fall back to path order.
    # b's connections come first so enumeration alone would list b first.
    isa = _chain_isa([
        ("s", "b1", "+", "strong", 3, "immediate"),
        ("b1", "b2", "+", "strong", 3, "immediate"),
        ("b2", "t", "+", "weak", 3, "immediate"),
        ("s", "a1", "+", "weak", 3, "immediate"),
        ("a1", "a2", "+", "strong", 3, "immediate"),
        ("a2", "t", "+", "strong", 3, "immediate"),
    ])
    r = network.causal_paths(isa, "s", "t")
    a, b = r["paths"]
    assert a["score"] == b["score"]
    assert a["path"] == ["s", "a1", "a2", "t"]
    assert b["path"] == ["s", "b1", "b2", "t"]


def test_causal_paths_bottleneck_tie_breaks_on_confidence_then_position():
    # three weak links: the lowest confidence wins, and among equal
    # confidences the earliest on the path wins
    isa = _chain_isa([
        ("s", "a", "+", "weak", 4, "immediate"),
        ("a", "b", "+", "strong", 1, "immediate"),
        ("b", "c", "+", "weak", 2, "immediate"),
        ("c", "t", "+", "weak", 2, "immediate"),
    ])
    row = network.causal_paths(isa, "s", "t")["paths"][0]
    assert row["bottleneck_edge"] == {"source": "b", "target": "c",
                                      "strength": "weak", "confidence": 2}
    assert row["min_confidence"] == 1
    isa = _chain_isa([
        ("s", "a", "+", "medium", 3, "immediate"),
        ("a", "t", "+", "medium", 3, "immediate"),
    ])
    row = network.causal_paths(isa, "s", "t")["paths"][0]
    assert (row["bottleneck_edge"]["source"], row["bottleneck_edge"]["target"]) == ("s", "a")


def test_causal_paths_duplicate_connection_uses_polarity_winner_fields():
    isa = _chain_isa([
        ("s", "t", "+", "strong", 5, "long"),
        ("s", "t", "-", "weak", 1, "short"),
    ])
    r = network.causal_paths(isa, "s", "t")
    (row,) = r["paths"]
    assert row["polarity"] == "-"
    assert row["score"] == 0.30
    assert row["bottleneck_edge"] == {"source": "s", "target": "t",
                                      "strength": "weak", "confidence": 1}
    assert row["delay_profile"] == {"immediate": 0, "short": 1, "long": 0}
    assert row["min_confidence"] == 1


def test_causal_paths_odd_edge_data_is_finite():
    from sespy.constants import normalize_delay
    assert normalize_delay("2 years") == "short"
    isa = _chain_isa([("s", "t", "+", "?", 9, "2 years")])
    (row,) = network.causal_paths(isa, "s", "t")["paths"]
    assert math.isfinite(row["score"])
    assert row["score"] == 0.55  # unknown strength scores as medium
    # the reported strength is the level the score used; confidence is stored
    assert row["bottleneck_edge"] == {"source": "s", "target": "t",
                                      "strength": "medium", "confidence": 9}
    assert row["min_confidence"] == 5  # coerced: clamped to 1-5 (final review)
    assert row["delay_profile"] == {"immediate": 0, "short": 1, "long": 0}


def test_causal_paths_truncated_keeps_strongest_but_flags_it():
    root = Path(__file__).resolve().parents[1]
    isa = load_sample(root / "data" / "sample_ses.json")
    r = network.causal_paths(isa, "ES02", "D001", max_paths=1)
    assert r["truncated"] is True
    (row,) = r["paths"]
    assert r["strongest_negative"] is row
    assert r["strongest_positive"] is None
    assert r["contradictory"] is False


def test_causal_paths_adjacent_pair_redundancy():
    isa = _chain_isa([
        ("s", "t", "+", "medium", 3, "immediate"),
        ("s", "m", "+", "medium", 3, "immediate"),
        ("m", "t", "+", "medium", 3, "immediate"),
    ])
    r = network.causal_paths(isa, "s", "t")
    assert [p["path"] for p in r["paths"]] == [["s", "t"], ["s", "m", "t"]]
    assert r["redundancy"] == {"edge_disjoint": 2, "node_disjoint": 2}


def test_causal_paths_ambiguous_path_is_never_strongest():
    isa = _chain_isa([("s", "t", "", "strong", 3, "immediate")])
    r = network.causal_paths(isa, "s", "t")
    assert r["counts"] == {"+": 0, "-": 0, "0": 1}
    assert r["strongest_positive"] is None and r["strongest_negative"] is None
    assert r["contradictory"] is False


def test_causal_paths_score_monotone_in_weight_and_length():
    # spec acceptance: stronger links score higher, longer chains lower
    def score(edges):
        return network.causal_paths(_chain_isa(edges), "s", "t")["paths"][0]["score"]
    one = {w: score([("s", "t", "+", w, 3, "immediate")])
           for w in ("weak", "medium", "strong")}
    assert one["weak"] < one["medium"] < one["strong"] == 0.80
    two = score([("s", "m", "+", "strong", 3, "immediate"),
                 ("m", "t", "+", "strong", 3, "immediate")])
    assert two < one["strong"]
    assert two == pytest.approx(0.8 * 0.8 * math.exp(-0.2))


def test_causal_paths_max_length_bounds_paths():
    # spec P2: the only route has 3 edges; max_length=2 finds nothing even
    # though the target is reachable, and returns the full empty shape
    isa = _chain_isa([
        ("s", "a", "+", "medium", 3, "immediate"),
        ("a", "b", "+", "medium", 3, "immediate"),
        ("b", "t", "+", "medium", 3, "immediate"),
    ])
    assert network.causal_paths(isa, "s", "t", max_length=2) == _EMPTY_PATHS
    r = network.causal_paths(isa, "s", "t", max_length=3)
    assert [p["path"] for p in r["paths"]] == [["s", "a", "b", "t"]]


def test_canonical_cycles_rotation_is_stable():
    from sespy.network import _canonical_cycles
    # Same cycle, three rotations - all must canonicalise identically.
    a = _canonical_cycles([["B", "C", "A"]])
    b = _canonical_cycles([["C", "A", "B"]])
    c = _canonical_cycles([["A", "B", "C"]])
    assert a == b == c == [["A", "B", "C"]]


def test_canonical_cycles_order_is_stable():
    from sespy.network import _canonical_cycles
    one = _canonical_cycles([["B", "C"], ["A", "D"]])
    two = _canonical_cycles([["A", "D"], ["B", "C"]])
    assert one == two == [["A", "D"], ["B", "C"]]


def test_canonical_cycles_drops_self_loops():
    from sespy.network import _canonical_cycles
    # A self-loop is not a feedback loop for dominance: feedback_loops
    # returns them, and left in the denominator a self-growing node was
    # measured governing 86% of a test system.
    assert _canonical_cycles([["X"], ["A", "B"]]) == [["A", "B"]]
    assert _canonical_cycles([["X"]]) == []


def test_canonical_cycles_preserves_direction():
    from sespy.network import _canonical_cycles
    # Rotation must not reverse the cycle - A->B->C is not A->C->B.
    assert _canonical_cycles([["B", "C", "A"]]) == [["A", "B", "C"]]
    assert _canonical_cycles([["C", "B", "A"]]) == [["A", "C", "B"]]


def _two_loop_isa():
    """Two disjoint 2-cycles with different strengths, so shares are unequal."""
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id=n, label=n, type="Drivers") for n in ("A", "B", "C", "D")]
    cons = [
        Connection(source="A", target="B", polarity="+", strength="strong"),
        Connection(source="B", target="A", polarity="+", strength="strong"),
        Connection(source="C", target="D", polarity="+", strength="weak"),
        Connection(source="D", target="C", polarity="+", strength="weak"),
    ]
    return IsaData(elements=els, connections=cons)


def test_loop_dominance_shares_sum_to_one():
    import numpy as np

    from sespy.network import loop_dominance
    isa = _two_loop_isa()
    node_ids = [e.id for e in isa.elements]
    traj = np.ones((5, 4))
    res = loop_dominance(isa, traj, node_ids)
    assert res["active"] is True
    for t in range(res["n_steps"]):
        assert abs(sum(r["shares"][t] for r in res["rows"]) - 1.0) < 1e-9


def test_loop_dominance_rows_keyed_by_nodes_not_position():
    import numpy as np

    from sespy.network import loop_dominance
    isa = _two_loop_isa()
    node_ids = [e.id for e in isa.elements]
    res = loop_dominance(isa, np.ones((3, 4)), node_ids)
    by_nodes = {tuple(r["nodes"]): r for r in res["rows"]}
    assert ("A", "B") in by_nodes and ("C", "D") in by_nodes
    # The stronger loop carries the larger share.
    assert by_nodes[("A", "B")]["shares"][0] > by_nodes[("C", "D")]["shares"][0]


def test_loop_dominance_length_comparability():
    """A longer loop is not penalised for its length beyond its structural
    gain. Activity is a MEAN over the loop's nodes - an intensive quantity -
    so a 3-cycle and a 2-cycle are comparable; only their gains differ."""
    import numpy as np

    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import loop_dominance
    els = [Element(id=n, label=n, type="Drivers") for n in ("A", "B", "C", "D", "E")]
    cons = [
        Connection(source="A", target="B", polarity="+", strength="Medium"),
        Connection(source="B", target="A", polarity="+", strength="Medium"),
        Connection(source="C", target="D", polarity="+", strength="Medium"),
        Connection(source="D", target="E", polarity="+", strength="Medium"),
        Connection(source="E", target="C", polarity="+", strength="Medium"),
    ]
    isa = IsaData(elements=els, connections=cons)
    node_ids = [e.id for e in isa.elements]
    res = loop_dominance(isa, np.ones((2, 5)), node_ids)
    by_len = {len(r["nodes"]): r["shares"][0] for r in res["rows"]}
    # gains differ (2^2 vs 2^3) so shares differ, but neither is zero and the
    # 3-cycle is not penalised for its length beyond its structural gain.
    assert by_len[2] > 0 and by_len[3] > 0


def test_loop_dominance_zero_trajectory_is_inactive():
    import numpy as np

    from sespy.network import loop_dominance
    isa = _two_loop_isa()
    node_ids = [e.id for e in isa.elements]
    res = loop_dominance(isa, np.zeros((10, 4)), node_ids)
    assert res["active"] is False
    assert res["note"] == "zero_trajectory"
    assert res["rows"] == []


def test_loop_dominance_no_cycles_is_inactive():
    import numpy as np

    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import loop_dominance
    isa = IsaData(
        elements=[Element(id=n, label=n, type="Drivers") for n in ("A", "B")],
        connections=[Connection(source="A", target="B", polarity="+", strength="medium")],
    )
    res = loop_dominance(isa, np.ones((3, 2)), ["A", "B"])
    assert res["active"] is False and res["note"] == "no_cycles"


def test_loop_dominance_truncates_on_overflow_keeping_the_prefix():
    """A late non-finite step must truncate, NOT void the whole run."""
    import numpy as np

    from sespy.network import loop_dominance
    isa = _two_loop_isa()
    node_ids = [e.id for e in isa.elements]
    traj = np.ones((10, 4))
    traj[7:] = np.inf
    res = loop_dominance(isa, traj, node_ids)
    assert res["active"] is True
    assert res["truncated_at"] == 7
    assert res["n_steps"] == 7
    assert res["note"] == "truncated_overflow"


def test_loop_dominance_truncates_on_underflow():
    import numpy as np

    from sespy.network import loop_dominance
    isa = _two_loop_isa()
    node_ids = [e.id for e in isa.elements]
    traj = np.ones((10, 4))
    traj[6:] = 0.0
    res = loop_dominance(isa, traj, node_ids)
    assert res["active"] is True
    assert res["truncated_at"] == 6
    assert res["note"] == "truncated_underflow"


def test_loop_dominance_self_loop_excluded_from_denominator():
    import numpy as np

    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import loop_dominance
    els = [Element(id=n, label=n, type="Drivers") for n in ("A", "B", "S")]
    cons = [
        Connection(source="A", target="B", polarity="+", strength="medium"),
        Connection(source="B", target="A", polarity="+", strength="medium"),
        Connection(source="S", target="S", polarity="+", strength="strong"),
    ]
    isa = IsaData(elements=els, connections=cons)
    res = loop_dominance(isa, np.ones((3, 3)), ["A", "B", "S"])
    assert all(len(r["nodes"]) >= 2 for r in res["rows"])
    assert all(("S",) != tuple(r["nodes"]) for r in res["rows"])


def test_loop_dominance_rejects_mismatched_node_ids():
    import numpy as np
    import pytest

    from sespy.network import loop_dominance
    isa = _two_loop_isa()
    with pytest.raises(ValueError):
        loop_dominance(isa, np.ones((3, 4)), ["A", "B"])  # wrong length


def _result_from_shares(share_lists, polarities=("Balancing", "Reinforcing")):
    """Build a minimal DominanceResult from explicit share series."""
    n = len(share_lists[0])
    rows = []
    for i, s in enumerate(share_lists, start=1):
        rows.append({
            "loop_id": f"L{i:03d}", "nodes": [f"N{i}a", f"N{i}b"],
            "polarity": polarities[(i - 1) % len(polarities)],
            "structural_gain": 1.0, "shares": list(s),
            "peak_share": max(s), "peak_step": s.index(max(s)),
        })
    return {"rows": rows, "n_steps": n, "truncated_at": None,
            "contested_steps": [], "active": True, "note": "ok"}


def test_dominance_shifts_clear_lead_held_produces_one_shift():
    from sespy.network import dominance_shifts
    # L1 leads for 5 steps, then L2 takes a decisive lead and holds it.
    res = _result_from_shares([
        [0.9, 0.9, 0.9, 0.9, 0.9, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
        [0.1, 0.1, 0.1, 0.1, 0.1, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9],
    ])
    shifts = dominance_shifts(res, margin=0.05, dwell=5)
    assert len(shifts) == 1
    assert shifts[0]["step"] == 5
    assert shifts[0]["to_loop"] == "L002"
    assert tuple(shifts[0]["to_nodes"]) == ("N2a", "N2b")


def test_dominance_shifts_lead_not_held_long_enough_produces_none():
    from sespy.network import dominance_shifts
    # L2 leads for only 3 steps, below dwell=5.
    res = _result_from_shares([
        [0.9, 0.9, 0.9, 0.1, 0.1, 0.1, 0.9, 0.9, 0.9, 0.9, 0.9],
        [0.1, 0.1, 0.1, 0.9, 0.9, 0.9, 0.1, 0.1, 0.1, 0.1, 0.1],
    ])
    assert dominance_shifts(res, margin=0.05, dwell=5) == []


def test_dominance_shifts_near_tie_below_margin_produces_none():
    from sespy.network import dominance_shifts
    # L2 edges ahead by 2%, under a 5% margin - not a shift.
    res = _result_from_shares([
        [0.51, 0.51, 0.51, 0.49, 0.49, 0.49, 0.49, 0.49, 0.49, 0.49],
        [0.49, 0.49, 0.49, 0.51, 0.51, 0.51, 0.51, 0.51, 0.51, 0.51],
    ])
    assert dominance_shifts(res, margin=0.05, dwell=5) == []


def test_dominance_shifts_polarity_changed_only_on_real_b_to_r():
    from sespy.network import dominance_shifts
    both_balancing = _result_from_shares(
        [[0.9] * 5 + [0.1] * 6, [0.1] * 5 + [0.9] * 6],
        polarities=("Balancing", "Balancing"),
    )
    s = dominance_shifts(both_balancing, margin=0.05, dwell=5)
    assert len(s) == 1 and s[0]["polarity_changed"] is False

    b_to_r = _result_from_shares(
        [[0.9] * 5 + [0.1] * 6, [0.1] * 5 + [0.9] * 6],
        polarities=("Balancing", "Reinforcing"),
    )
    s2 = dominance_shifts(b_to_r, margin=0.05, dwell=5)
    assert len(s2) == 1 and s2[0]["polarity_changed"] is True


def test_dominance_shifts_inactive_result_gives_no_shifts():
    from sespy.network import dominance_shifts
    inactive = {"rows": [], "n_steps": 0, "truncated_at": None,
                "contested_steps": [], "active": False, "note": "no_cycles"}
    assert dominance_shifts(inactive) == []


def test_dominance_shifts_step_is_the_crossing_not_the_margin_clear():
    """The crossing and the margin-clear are different steps on smooth data.

    L2 takes the lead at t=2 while nearly tied, and only pulls clearly ahead
    later. The reported step must be 2 - the step a user sees the crossing -
    not the step the margin finally cleared.
    """
    from sespy.network import dominance_shifts
    res = _result_from_shares([
        [0.60, 0.55, 0.49, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20, 0.15],
        [0.40, 0.45, 0.51, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85],
    ])
    shifts = dominance_shifts(res, margin=0.05, dwell=5)
    assert len(shifts) == 1
    assert shifts[0]["step"] == 2, "step must be the crossing, not the margin-clear"
    assert shifts[0]["to_loop"] == "L002"
    assert shifts[0]["held_steps"] == 8


def test_loop_dominance_detects_a_balancing_to_reinforcing_shift():
    """#22's acceptance criterion.

    Two disconnected components: a BALANCING 2-cycle (one negative edge) that
    is initially large but decays, and a REINFORCING 2-cycle (no negative
    edges) that starts small and grows. Timescale separation guarantees the
    crossing; a single-SCC graph gives no such guarantee.
    """
    import numpy as np

    from sespy import dynamics
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import dominance_shifts, loop_dominance

    els = [Element(id=n, label=n, type="Drivers") for n in ("B1", "B2", "R1", "R2")]
    cons = [
        # Balancing: exactly one negative edge, weak weights -> decays.
        # NOTE lowercase: _STRENGTH_RANK is {"weak":1,"medium":2,"strong":3}
        # and .get(s, 2) defaults, so "Weak"/"Strong" would BOTH silently
        # become rank 2 - equal gains, no timescale separation, no crossing.
        Connection(source="B1", target="B2", polarity="+", strength="weak"),
        Connection(source="B2", target="B1", polarity="-", strength="weak"),
        # Reinforcing: no negative edges, strong weights -> grows.
        Connection(source="R1", target="R2", polarity="+", strength="strong"),
        Connection(source="R2", target="R1", polarity="+", strength="strong"),
    ]
    isa = IsaData(elements=els, connections=cons)
    A, node_ids = dynamics.isa_to_dynamics_matrix(isa)

    # Seed the balancing pair large and the reinforcing pair small, so the
    # balancing loop leads first and is overtaken as the growing mode wins.
    x0 = np.array([100.0 if n.startswith("B") else 1.0 for n in node_ids])
    traj = dynamics.simulate_dynamics(A, n_iter=40, initial_state=x0)

    res = loop_dominance(isa, traj, node_ids)
    assert res["active"] is True

    by_pol = {r["polarity"]: r for r in res["rows"]}
    assert set(by_pol) == {"Balancing", "Reinforcing"}
    assert by_pol["Balancing"]["shares"][0] > by_pol["Reinforcing"]["shares"][0]
    assert by_pol["Reinforcing"]["shares"][-1] > by_pol["Balancing"]["shares"][-1]

    shifts = dominance_shifts(res, margin=0.05, dwell=5)
    assert len(shifts) == 1
    assert shifts[0]["from_polarity"] == "Balancing"
    assert shifts[0]["to_polarity"] == "Reinforcing"
    assert shifts[0]["polarity_changed"] is True


def test_loop_dominance_shares_are_not_constant():
    """Regression guard for the whole design.

    If gain is ever 'simplified' back to the bare product of edge weights, it
    becomes time-invariant and every share is constant. This fails loudly
    instead of silently emitting a constant column.
    """
    import numpy as np

    from sespy import dynamics
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import loop_dominance

    els = [Element(id=n, label=n, type="Drivers") for n in ("B1", "B2", "R1", "R2")]
    cons = [
        Connection(source="B1", target="B2", polarity="+", strength="weak"),
        Connection(source="B2", target="B1", polarity="-", strength="weak"),
        Connection(source="R1", target="R2", polarity="+", strength="strong"),
        Connection(source="R2", target="R1", polarity="+", strength="strong"),
    ]
    isa = IsaData(elements=els, connections=cons)
    A, node_ids = dynamics.isa_to_dynamics_matrix(isa)
    x0 = np.array([100.0 if n.startswith("B") else 1.0 for n in node_ids])
    traj = dynamics.simulate_dynamics(A, n_iter=40, initial_state=x0)
    res = loop_dominance(isa, traj, node_ids)
    spread = max(abs(r["shares"][0] - r["shares"][-1]) for r in res["rows"])
    assert spread > 0.1, f"shares barely moved ({spread:.4f}) - gain may be constant"


def _three_cycle_isa():
    """A 3-cycle with one negative edge -> Balancing, and asymmetric enough
    that the numeric matrix and its transpose give DIFFERENT products.
    A 2-cycle cannot catch a transpose error; this can."""
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id=n, label=n, type="Drivers") for n in ("A", "B", "C")]
    cons = [
        Connection(source="A", target="B", polarity="+", strength="strong"),
        Connection(source="B", target="C", polarity="+", strength="medium"),
        Connection(source="C", target="A", polarity="-", strength="weak"),
    ]
    return IsaData(elements=els, connections=cons)


def _shipped_isas():
    """Every fixture shipped in data/. The spec asks the polarity property to
    hold on all of them, not only on synthetic in-file graphs."""
    import json
    from pathlib import Path

    from sespy.data_structure import IsaData, load_sample
    from sespy.qsem_import import qsem_to_isa

    root = Path(__file__).resolve().parents[1] / "data"
    out = [("sample_ses.json", load_sample(root / "sample_ses.json"))]
    for qs in sorted(root.glob("*.qsem")):
        els, cons = qsem_to_isa(json.loads(qs.read_text(encoding="utf-8")))
        out.append((qs.name, IsaData(elements=els, connections=cons)))
    return out


def _has_parallel_edges(isa) -> bool:
    seen = set()
    for c in isa.connections:
        if (c.source, c.target) in seen:
            return True
        seen.add((c.source, c.target))
    return False


def test_loop_gain_sign_matches_loop_polarity():
    """The sign IS the polarity — on every shipped fixture plus the synthetics.

    Skips a fixture with parallel edges: the numeric matrix SUMS connections
    sharing a (source, target) pair while loop_polarity reads a last-wins
    dict, so the two legitimately disagree there. No shipped fixture has them
    today; the guard keeps the test honest if one ever gains some. A zero gain
    carries no polarity and is skipped too.
    """
    from sespy.dynamics import isa_to_numeric_matrix
    from sespy.network import feedback_loops, loop_gain, loop_polarity

    cases = [("_two_loop_isa", _two_loop_isa()),
             ("_three_cycle_isa", _three_cycle_isa())] + _shipped_isas()
    checked = 0
    for name, isa in cases:
        if _has_parallel_edges(isa):
            continue
        M, mat_ids = isa_to_numeric_matrix(isa)
        pos = {n: i for i, n in enumerate(mat_ids)}
        for c in feedback_loops(isa):
            g = loop_gain(c, M, pos)
            if g == 0.0:
                continue
            expected = "Reinforcing" if g > 0 else "Balancing"
            assert loop_polarity(c, isa) == expected, (name, c, g)
            checked += 1
    assert checked > 0, "the property was never actually exercised"


def test_loop_gain_is_orientation_sensitive_on_a_three_cycle():
    """Guards the transpose hazard: loop_gain must use isa_to_numeric_matrix.
    On a 2-cycle both orientations give the same product, so only a 3-cycle
    can detect the error."""
    from sespy.dynamics import isa_to_numeric_matrix
    from sespy.network import feedback_loops, loop_gain

    isa = _three_cycle_isa()
    M, mat_ids = isa_to_numeric_matrix(isa)
    pos = {n: i for i, n in enumerate(mat_ids)}
    c = feedback_loops(isa)[0]
    forward = loop_gain(c, M, pos)
    transposed = loop_gain(c, M.T, pos)
    assert forward != transposed, (
        "fixture is transpose-invariant and cannot guard the orientation")
    assert forward < 0, "one negative edge -> Balancing -> negative product"


def _reinforcing_and_balancing_isa():
    """X is in a Reinforcing 2-cycle; Y is in a Balancing 2-cycle; Z is in
    neither."""
    from sespy.data_structure import Connection, Element, IsaData
    els = [Element(id=n, label=n, type="Drivers")
           for n in ("X1", "X2", "Y1", "Y2", "Z")]
    cons = [
        Connection(source="X1", target="X2", polarity="+", strength="strong"),
        Connection(source="X2", target="X1", polarity="+", strength="strong"),
        Connection(source="Y1", target="Y2", polarity="+", strength="strong"),
        Connection(source="Y2", target="Y1", polarity="-", strength="strong"),
    ]
    return IsaData(elements=els, connections=cons)


def test_alc_signs_follow_loop_polarity():
    from sespy.network import adjusted_loop_centrality

    alc = adjusted_loop_centrality(_reinforcing_and_balancing_isa())
    assert alc["X1"] > 0 and alc["X2"] > 0, "reinforcing -> positive"
    assert alc["Y1"] < 0 and alc["Y2"] < 0, "balancing -> negative"
    assert alc["Z"] == 0.0, "in no loop -> exactly zero"


def test_alc_covers_every_element_and_handles_no_loops():
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import adjusted_loop_centrality

    els = [Element(id=n, label=n, type="Drivers") for n in ("A", "B")]
    isa = IsaData(elements=els, connections=[
        Connection(source="A", target="B", polarity="+", strength="strong")])
    alc = adjusted_loop_centrality(isa)
    assert set(alc) == {"A", "B"}
    assert all(v == 0.0 for v in alc.values())
    assert adjusted_loop_centrality(IsaData(elements=[], connections=[])) == {}


def test_alc_sums_over_every_loop_a_node_is_in():
    """A node in two reinforcing loops scores more than in one."""
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import adjusted_loop_centrality

    els = [Element(id=n, label=n, type="Drivers") for n in ("H", "P", "Q")]
    isa = IsaData(elements=els, connections=[
        Connection(source="H", target="P", polarity="+", strength="strong"),
        Connection(source="P", target="H", polarity="+", strength="strong"),
        Connection(source="H", target="Q", polarity="+", strength="strong"),
        Connection(source="Q", target="H", polarity="+", strength="strong"),
    ])
    alc = adjusted_loop_centrality(isa)
    assert alc["H"] > alc["P"] > 0
    assert alc["P"] == alc["Q"]


def test_alc_is_zero_when_parallel_edges_cancel():
    """The spec's fourth degenerate case. Two connections share (A,B) with
    opposite polarity and equal strength, so the summed matrix entry — and
    the loop's gain — is exactly 0.0 and contributes nothing."""
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.dynamics import isa_to_numeric_matrix
    from sespy.network import adjusted_loop_centrality, feedback_loops, loop_gain

    els = [Element(id=n, label=n, type="Drivers") for n in ("A", "B")]
    isa = IsaData(elements=els, connections=[
        Connection(source="A", target="B", polarity="+", strength="strong"),
        Connection(source="A", target="B", polarity="-", strength="strong"),
        Connection(source="B", target="A", polarity="+", strength="strong"),
    ])
    M, mat_ids = isa_to_numeric_matrix(isa)
    pos = {n: i for i, n in enumerate(mat_ids)}
    for c in feedback_loops(isa):
        assert loop_gain(c, M, pos) == 0.0
    assert adjusted_loop_centrality(isa) == {"A": 0.0, "B": 0.0}


def test_alc_truncation_flag_tracks_the_enumeration_cap():
    """Above the cap the detected subset varies between processes, so the ALC
    sign is not reproducible. The flag is what suppresses the column."""
    from sespy.data_structure import IsaData
    from sespy.network import LOOP_ENUMERATION_CAP, alc_is_truncated

    isa = IsaData(elements=[], connections=[])
    assert alc_is_truncated(isa, cycles=[]) is False
    under = [["A", "B"]] * (LOOP_ENUMERATION_CAP - 1)
    assert alc_is_truncated(isa, cycles=under) is False
    at_cap = [["A", "B"]] * LOOP_ENUMERATION_CAP
    assert alc_is_truncated(isa, cycles=at_cap) is True


def test_loop_enumeration_cap_matches_feedback_loops_default():
    """Two literals would drift, and the failure mode is a wrongly-signed
    column shown to the user."""
    import inspect

    from sespy.network import LOOP_ENUMERATION_CAP, feedback_loops

    default = inspect.signature(feedback_loops).parameters["max_loops"].default
    assert default == LOOP_ENUMERATION_CAP


def test_leverage_realms_promotes_an_activity_inside_a_loop():
    """The one structural rule: an Activity in a detected loop acts at the
    feedback level, not the design level."""
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.network import leverage_realm, leverage_realms

    els = [Element(id="ACT", label="ACT", type="Activities"),
           Element(id="PR", label="PR", type="Pressures")]
    looped = IsaData(elements=els, connections=[
        Connection(source="ACT", target="PR", polarity="+", strength="strong"),
        Connection(source="PR", target="ACT", polarity="+", strength="strong"),
    ])
    assert leverage_realms(looped)["ACT"] == "feedbacks"

    # Same Activity, loop broken -> falls back to the type-based mapping.
    unlooped = IsaData(elements=els, connections=[
        Connection(source="ACT", target="PR", polarity="+", strength="strong"),
    ])
    assert leverage_realms(unlooped)["ACT"] == "design"
    assert leverage_realm("Activities") == "design", "the pure fn is untouched"


def test_leverage_realms_agrees_with_leverage_realm_for_every_other_type():
    from pathlib import Path

    from sespy.data_structure import load_sample
    from sespy.network import leverage_realm, leverage_realms

    isa = load_sample(Path(__file__).resolve().parents[1] / "data" / "sample_ses.json")
    realms = leverage_realms(isa)
    by_id = {el.id: el for el in isa.elements}
    assert set(realms) == set(by_id)
    for nid, realm in realms.items():
        if by_id[nid].type != "Activities":
            assert realm == leverage_realm(by_id[nid].type), nid


def test_leverage_realms_handles_no_loops_and_unknown_types():
    from sespy.data_structure import Element, IsaData
    from sespy.network import leverage_realms

    isa = IsaData(elements=[Element(id="M", label="M", type="Measures")],
                  connections=[])
    assert leverage_realms(isa) == {"M": ""}
    assert leverage_realms(IsaData(elements=[], connections=[])) == {}


def test_every_library_max_loops_default_is_the_shared_cap():
    """LOOP_ENUMERATION_CAP exists so that a literal 50 cannot drift out of
    step. The original guard covered feedback_loops only, while
    cascade_vulnerability and uncertainty_scores each still carried their own
    hardcoded 50 — exactly the drift the constant was extracted to prevent.

    The equality sweep alone cannot catch a reintroduced literal TODAY:
    defaults bind at def time, so a hardcoded 50 and the constant compare
    equal while the constant happens to be 50. The source check below is
    the half that actually bites now.
    """
    import inspect

    from sespy import network

    for fn in (network.feedback_loops,
               network.cascade_vulnerability,
               network.uncertainty_scores):
        default = inspect.signature(fn).parameters["max_loops"].default
        assert default == network.LOOP_ENUMERATION_CAP, (
            f"{fn.__name__} carries its own max_loops default")


def test_no_function_hardcodes_the_loop_cap():
    """The literal is invisible at runtime — see the sweep above — so the only
    way to catch it before the constant moves is to read the source.
    """
    import inspect

    from sespy import network

    src = inspect.getsource(network)
    assert "max_loops: int = 50" not in src, (
        "a function hardcodes the loop cap; use LOOP_ENUMERATION_CAP")


# ---- hypermodules (#24) ----


def _hm_isa(specs):
    """Build an IsaData from (id, type) node specs plus (source, target) edges."""
    from sespy.data_structure import Connection, Element, IsaData
    nodes, edges = specs
    els = [Element(id=n, label=n, type=t) for n, t in nodes]
    cons = [Connection(source=s, target=t, polarity="+", strength="strong")
            for s, t in edges]
    return IsaData(elements=els, connections=cons)


def _planted_two_clusters():
    """Two separate dense clusters, each with 2 ecological hinge nodes plus
    social and governance nodes, one weak inter-cluster link."""
    nodes = [("E1", "Pressures"), ("E2", "Pressures"),
             ("S1", "Activities"), ("S2", "Activities"), ("G1", "Responses"),
             ("E3", "Pressures"), ("E4", "Pressures"),
             ("S3", "Activities"), ("S4", "Activities"), ("G2", "Responses")]
    edges = [
        # cluster 1: E1,E2 wired to both socials and the governance node
        ("S1", "E1"), ("S1", "E2"), ("S2", "E1"), ("S2", "E2"),
        ("G1", "E1"), ("G1", "E2"), ("G1", "S1"), ("G1", "S2"),
        # cluster 2, same shape
        ("S3", "E3"), ("S3", "E4"), ("S4", "E3"), ("S4", "E4"),
        ("G2", "E3"), ("G2", "E4"), ("G2", "S3"), ("G2", "S4"),
        # one weak bridge
        ("S2", "E3"),
    ]
    return _hm_isa((nodes, edges))


def test_hypermodules_planted_two_clusters():
    """The headline behaviour: two dense three-tier clusters -> exactly two
    hypermodules with the planted membership. Fails against the vacuous
    pairwise congruence rule (which returns zero always) — the guard against
    reintroducing that reading."""
    from sespy.network import hypermodules

    r = hypermodules(_planted_two_clusters())
    assert r["n_hypermodules"] == 2
    assert r["note"] == ""
    by_hm = {}
    for row in r["rows"]:
        if row["hypermodule_id"] is not None:
            by_hm.setdefault(row["hypermodule_id"], set()).add(row["node"])
    members = sorted(sorted(m) for m in by_hm.values())
    assert members == [["E1", "E2", "G1", "S1", "S2"],
                       ["E3", "E4", "G2", "S3", "S4"]]
    tiers_per_hm = [
        {row["tier"] for row in r["rows"] if row["hypermodule_id"] == h}
        for h in by_hm
    ]
    assert all(t == {"ecological", "social", "governance"} for t in tiers_per_hm)


def test_hypermodules_fire_on_a_chain_model():
    """The size-aware hinge threshold exists for exactly this shape: one
    activity -> one pressure chains make every eco-social module a size-2
    pair, and a flat >=2-shared-hinge rule can never fire (measured: zero on
    the shipped sample). One shared hinge suffices when a module only HAS
    one hinge node."""
    from sespy.network import hypermodules

    isa = _hm_isa((
        [("A1", "Activities"), ("A2", "Activities"),
         ("P1", "Pressures"), ("P2", "Pressures"), ("R1", "Responses")],
        [("A1", "P1"), ("A2", "P2"), ("R1", "P1"), ("R1", "P2")],
    ))
    r = hypermodules(isa)
    assert r["n_hypermodules"] >= 1, "chain models must not be structurally excluded"
    assert r["note"] == ""


def test_hypermodules_membership_is_a_partition():
    """A node's projection modules can straddle two module-graph components
    (the review constructed this); hypermodules sharing any node must merge
    to a fixed point, so every node has exactly one id."""
    from sespy.network import hypermodules

    # X is an ecological node pulled toward two otherwise-separate groups.
    nodes = [("X", "Pressures"), ("E2", "Pressures"), ("E3", "Pressures"),
             ("E4", "Pressures"), ("S1", "Activities"), ("S2", "Activities"),
             ("S5", "Activities"), ("S6", "Activities"),
             ("G1", "Responses"), ("G2", "Responses"), ("G9", "Responses")]
    edges = [
        ("S1", "X"), ("S1", "E2"), ("S2", "X"), ("S2", "E2"),
        ("G9", "S1"), ("G9", "S2"),
        ("S5", "E3"), ("S5", "E4"), ("S6", "E3"), ("S6", "E4"),
        ("G1", "X"), ("G1", "E3"), ("G1", "E4"),
        ("G2", "X"), ("G2", "E3"), ("G2", "E4"),
    ]
    r = hypermodules(_hm_isa((nodes, edges)))
    ids = {}
    for row in r["rows"]:
        assert row["node"] not in ids, "one row per node"
        ids[row["node"]] = row["hypermodule_id"]
    assigned = [n for n, h in ids.items() if h is not None]
    assert len(assigned) == len({(n, ids[n]) for n in assigned}), "scalar ids"
    # X bridges the two candidate hypermodules -> they merge into one.
    x_id = ids["X"]
    assert x_id is not None
    assert ids["S1"] == x_id and ids["G1"] == x_id, (
        "hypermodules sharing X must have merged")


def test_hypermodules_single_module_component_is_not_a_hypermodule():
    """One bipartite module spans two tiers by itself; only components with
    >= 2 modules count."""
    from sespy.network import hypermodules

    isa = _hm_isa((
        [("A1", "Activities"), ("A2", "Activities"),
         ("P1", "Pressures"), ("P2", "Pressures")],
        [("A1", "P1"), ("A1", "P2"), ("A2", "P1"), ("A2", "P2")],
    ))
    r = hypermodules(isa)
    assert r["n_hypermodules"] == 0
    assert r["note"] == "single_projection"


def test_hypermodules_deterministic_and_order_independent():
    from sespy.network import hypermodules

    nodes, edges = ([("E1", "Pressures"), ("E2", "Pressures"),
                     ("S1", "Activities"), ("S2", "Activities"),
                     ("G1", "Responses")],
                    [("S1", "E1"), ("S1", "E2"), ("S2", "E1"), ("S2", "E2"),
                     ("G1", "E1"), ("G1", "E2")])
    a = hypermodules(_hm_isa((nodes, edges)))
    b = hypermodules(_hm_isa((nodes, edges)))
    assert a == b, "two calls must agree exactly"
    c = hypermodules(_hm_isa((list(reversed(nodes)), list(reversed(edges)))))
    assert a["n_hypermodules"] == c["n_hypermodules"]
    assert sorted((r["node"], r["hypermodule_id"]) for r in a["rows"]) == \
           sorted((r["node"], r["hypermodule_id"]) for r in c["rows"]), (
        "construction order must not leak into the result")


def test_hypermodules_note_no_coupling_and_empty_isa():
    from sespy.data_structure import IsaData
    from sespy.network import hypermodules

    r = hypermodules(IsaData(elements=[], connections=[]))
    assert r == {"rows": [], "hypermodularity": 0.0, "n_hypermodules": 0,
                 "n_untyped": 0, "note": "no_coupling"}

    # nodes in all tiers but only within-tier edges -> no projection wired
    isa = _hm_isa((
        [("A1", "Activities"), ("A2", "Activities"),
         ("P1", "Pressures"), ("R1", "Responses")],
        [("A1", "A2")],
    ))
    r2 = hypermodules(isa)
    assert r2["note"] == "no_coupling"
    assert r2["n_hypermodules"] == 0
    assert len(r2["rows"]) == 4


def test_hypermodules_note_single_projection_both_routes():
    """The note keys on wired PROJECTIONS, not tier presence: a missing tier
    and a present-but-unwired tier land in the same state."""
    from sespy.network import hypermodules

    # route 1: governance tier entirely absent
    r = hypermodules(_hm_isa((
        [("A1", "Activities"), ("P1", "Pressures")],
        [("A1", "P1")],
    )))
    assert r["note"] == "single_projection"
    # route 2: governance nodes exist but are unwired
    r2 = hypermodules(_hm_isa((
        [("A1", "Activities"), ("P1", "Pressures"), ("R1", "Responses")],
        [("A1", "P1")],
    )))
    assert r2["note"] == "single_projection"
    assert any(row["tier"] == "governance" for row in r2["rows"])


def test_hypermodules_note_no_congruence():
    """Two projections wired, but their modules share no hinge nodes at all
    -> no link, zero hypermodules, and the note that explains it."""
    from sespy.network import hypermodules

    isa = _hm_isa((
        [("A1", "Activities"), ("P1", "Pressures"),
         ("P2", "Pressures"), ("R1", "Responses")],
        [("A1", "P1"), ("R1", "P2")],
    ))
    r = hypermodules(isa)
    assert r["n_hypermodules"] == 0
    assert r["note"] == "no_congruence"


def test_hypermodules_untyped_and_score_denominator():
    """Unknown types are excluded from the score's denominator and counted;
    an all-unknown ISA gives 0.0, not 0/0."""
    from sespy.data_structure import Element, IsaData
    from sespy.network import hypermodules

    els = [Element(id="U1", label="U1", type="Weird"),
           Element(id="U2", label="U2", type="Weirder")]
    r = hypermodules(IsaData(elements=els, connections=[]))
    assert r["n_untyped"] == 2
    assert r["rows"] == []
    assert r["hypermodularity"] == 0.0


def test_hypermodules_sample_project_golden():
    """Pinned under the size-aware hinge rule; the flat >=2 rule measures
    0/17 on this same data (the mean_leverage failure shape). If the tier
    map or the hinge rule legitimately changes, re-derive by running
    hypermodules() on the sample and updating BOTH numbers and the members —
    an unexplained move is a regression."""
    from pathlib import Path

    from sespy.data_structure import load_sample
    from sespy.network import hypermodules

    isa = load_sample(
        Path(__file__).resolve().parents[1] / "data" / "sample_ses.json")
    r = hypermodules(isa)
    assert r["n_hypermodules"] == 2
    assert abs(r["hypermodularity"] - 9 / 17) < 1e-9
    members = sorted(sorted(row["node"] for row in r["rows"]
                            if row["hypermodule_id"] == h)
                     for h in range(r["n_hypermodules"]))
    assert members == [["A001", "ES01", "ES03", "GB01", "P001", "R002"],
                       ["A002", "P002", "R001"]]


def test_displayed_pairs_bayesian_switch_uses_posterior_criterion():
    from sespy.data_structure import Rating
    # 1 '+' vs 1 '-' is contested under BOTH criteria; 3 '+' vs 1 '-' at
    # confidence 5 is not unanimous (legacy: contested) but its Beta(4,2)
    # interval still straddles 0.5 (bayesian: contested); 12 '+' vs 1 '-'
    # is legacy-contested but NOT bayesian-contested.
    c1 = Connection("A", "B", ratings=[Rating("r1", polarity="+"), Rating("r2", polarity="-")])
    c2 = Connection("B", "C", ratings=[Rating(f"r{i}", polarity="+", confidence=5) for i in range(12)]
                    + [Rating("x", polarity="-", confidence=5)])
    # Two unanimous confident raters: Beta(3,1) straddles 0.5 but there is no
    # dissent -> contested under NEITHER criterion.
    c3 = Connection("C", "D", ratings=[Rating("r1", polarity="+", confidence=5),
                                       Rating("r2", polarity="+", confidence=5)])
    conns = [c1, c2, c3]
    legacy = network.displayed_pairs(conns, contested_only=True)
    bayes = network.displayed_pairs(conns, contested_only=True, bayesian=True)
    assert [i for i, _ in legacy] == [0, 1]
    assert [i for i, _ in bayes] == [0]
    assert len(network.displayed_pairs(conns, contested_only=False, bayesian=True)) == 3


def test_governance_gap_headline_unchanged_by_an_r_to_mpf_link():
    """P1a: R->MPF is canonical now, but pressure_gap_fraction keeps its
    Pressures-only denominator (characterisation; green before and after)."""
    from sespy.network import governance_gap
    els = [
        Element("R1", "r", "Responses"),
        Element("P1", "p", "Pressures"),
        Element("P2", "p2", "Pressures"),
        Element("M1", "m", "Marine Processes & Functioning"),
    ]
    base = IsaData(els, [Connection("R1", "P1", polarity="-")])
    plus = IsaData(els, [*base.connections, Connection("R1", "M1", polarity="+")])
    a, b = governance_gap(base), governance_gap(plus)
    assert a["pressure_gap_fraction"] == b["pressure_gap_fraction"] == 0.5
    assert b["gaps_by_type"]["Marine Processes & Functioning"]["uncovered"] == []
    # ecological_gap_fraction already pools MPF, so it does move.
    assert a["ecological_gap_fraction"] != b["ecological_gap_fraction"]


@pytest.mark.parametrize("conf,coerced", [(None, 3), ("4", 4), ("high", 3), (9, 5), (0, 1)])
def test_causal_paths_coerces_odd_confidence(conf, coerced):
    """JSON loading passes confidence through unchanged (null, "4"):
    causal_paths must not raise. min_confidence and the bottleneck
    tie-break use the coerced value; bottleneck_edge keeps the raw one."""
    isa = IsaData(
        elements=[Element(id=n, label=n, type="Pressures") for n in "sat"],
        connections=[Connection(source="s", target="a", polarity="+",
                                strength="weak", confidence=conf),
                     Connection(source="a", target="t", polarity="+",
                                strength="strong", confidence=5)],
    )
    res = network.causal_paths(isa, "s", "t")
    (row,) = res["paths"]
    assert math.isfinite(row["score"])
    assert row["min_confidence"] == min(coerced, 5)
    assert row["bottleneck_edge"]["confidence"] == conf


def test_causal_paths_bottleneck_tie_break_with_null_confidence():
    isa = IsaData(
        elements=[Element(id=n, label=n, type="Pressures") for n in "sat"],
        connections=[Connection(source="s", target="a", polarity="+",
                                strength="weak", confidence=None),
                     Connection(source="a", target="t", polarity="+",
                                strength="weak", confidence=2)],
    )
    row = network.causal_paths(isa, "s", "t")["paths"][0]
    # None counts as 3, so the confidence-2 hop is the bottleneck.
    assert (row["bottleneck_edge"]["source"], row["bottleneck_edge"]["confidence"]) == ("a", 2)


def test_perturb_prob_tolerates_odd_confidence():
    assert network._perturb_prob(None, 0.5) == network._perturb_prob(3, 0.5)
    assert network._perturb_prob("4", 0.5) == network._perturb_prob(4, 0.5)
    assert network._perturb_prob("x", 0.5) == 0.25
    for c in range(-1, 8):  # valid ints unchanged
        assert network._perturb_prob(c, 0.5) == 0.5 * (5 - max(1, min(5, c))) / 4.0


@pytest.mark.parametrize("stored", [None, "high", float("inf"), float("nan")])
def test_non_numeric_confidence_counts_as_three(stored):
    """JSON loading passes confidence through unchanged, so every reader has
    to cope with None or text (network._coerce_confidence)."""
    from sespy.data_structure import Connection, Element, IsaData, Rating

    def isa(conf):
        return IsaData(
            elements=[Element("D1", "d", "Drivers"), Element("A1", "a", "Activities")],
            connections=[Connection("D1", "A1", confidence=conf)])

    def rated(conf):
        return Connection("D1", "A1", ratings=[
            Rating(rater_id="r1", polarity="+", strength="strong", confidence=conf),
            Rating(rater_id="r2", polarity="+", strength="weak", confidence=5)])

    assert network.influence_dependence(isa(stored)) == network.influence_dependence(isa(3))
    got, want = network.recompute_consensus(rated(stored)), network.recompute_consensus(rated(3))
    assert (got.confidence, got.strength) == (want.confidence, want.strength)
    assert network.connection_disagreement(rated(stored)) == network.connection_disagreement(rated(3))
    assert network.strength_posterior(rated(stored)) == network.strength_posterior(rated(3))


@pytest.mark.parametrize("steps", [0, -1])
def test_cascade_vulnerability_without_steps(steps):
    from sespy.data_structure import Connection, Element, IsaData

    isa = IsaData(elements=[Element(i, i, "Pressures") for i in "ABC"],
                  connections=[Connection("A", "B"), Connection("B", "C")])
    out = network.cascade_vulnerability(isa, max_steps=steps)
    assert out["steps"] == []
    assert out["cascade_threshold_node"] is None and out["early_warning_node"] is None


def test_feedback_loops_max_loops_zero_is_empty():
    from sespy.data_structure import Connection, Element, IsaData

    isa = IsaData(elements=[Element(i, i, "Pressures") for i in "AB"],
                  connections=[Connection("A", "B"), Connection("B", "A")])
    assert network.feedback_loops(isa, max_loops=0) == []
    assert len(network.feedback_loops(isa, max_loops=1)) == 1
