"""Network analysis — minimal port of functions/network_analysis.R.

The R version uses igraph throughout. networkx is used here for the POC to
avoid a package install; swap to python-igraph in production for bit-for-bit
parity with R (both bind the same C `libigraph`).
"""

from __future__ import annotations

import logging
import math
import statistics
from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, TypedDict

import networkx as nx

if TYPE_CHECKING:  # numpy is imported lazily at run time (loop_dominance)
    import numpy as np

from .data_structure import Connection, IsaData

logger = logging.getLogger(__name__)


def to_digraph(isa: IsaData) -> nx.DiGraph:
    g = nx.DiGraph()
    for el in isa.elements:
        g.add_node(el.id, label=el.label, type=el.type)
    for c in isa.connections:
        g.add_edge(c.source, c.target, polarity=c.polarity, strength=c.strength)
    return g


def basic_metrics(isa: IsaData) -> dict[str, int | float]:
    g = to_digraph(isa)
    n = g.number_of_nodes()
    m = g.number_of_edges()
    density = nx.density(g) if n > 1 else 0.0
    return {
        "nodes": n,
        "edges": m,
        "density": round(density, 4),
        "weakly_connected_components": nx.number_weakly_connected_components(g),
    }


#: Ceiling on enumerated cycles. Above it the detected subset is not
#: reproducible across processes (see _canonical_cycles' note on hash
#: seeding), which is why adjusted_loop_centrality reports truncation.
LOOP_ENUMERATION_CAP = 50


def feedback_loops(
    isa: IsaData, *, max_length: int = 6, max_loops: int = LOOP_ENUMERATION_CAP
) -> list[list[str]]:
    """Return up to `max_loops` simple cycles, capped at `max_length` nodes.

    Mirrors the adaptive-limit logic in functions/network_analysis.R, which
    limits length+count for large graphs to keep loop enumeration tractable.

    `length_bound` (networkx >= 3.1) makes the ENUMERATION itself respect
    max_length: the previous filter-after-generate skipped long cycles but
    still generated them, which is exponential on dense graphs (issue #18 —
    a 40-node p=0.25 digraph ran >5 min unbounded vs ~10 ms bounded).
    Verified identical loop sets AND order on every shipped fixture. Caveat:
    the bounded path uses a different enumeration algorithm (Gupta-Suzumura
    vs Johnson) with no documented ordering guarantee, so on a graph with
    MORE than max_loops eligible cycles the truncated subset could in
    principle differ from the pre-3.1 behavior (none observed in fuzzing).
    """
    cycles: list[list[str]] = []
    if max_loops <= 0:
        return cycles
    g = to_digraph(isa)
    for cycle in nx.simple_cycles(g, length_bound=max_length):
        cycles.append(cycle)
        if len(cycles) >= max_loops:
            break
    return cycles


#: Longest loop `loop_strengths` will enumerate (see its docstring).
MAX_LOOP_LENGTH = 4


class LoopStrengthRow(TypedDict):
    members: list[str]
    length: int
    gain_forward: float
    gain_reverse: float | None
    net: float
    cycle_forward: list[str]
    cycle_reverse: list[str] | None


class LoopStrengthResult(TypedDict):
    rows: list[LoopStrengthRow]
    self_loops: list[dict]
    diagnostics: dict


def _canonical_rotation(cycle: list[str]) -> tuple[str, ...]:
    start = min(range(len(cycle)), key=lambda i: cycle[i])
    return tuple(cycle[start:] + cycle[:start])


def loop_strengths(isa: IsaData, *, max_length: int = 3) -> LoopStrengthResult:
    """Rank feedback loops by their numeric gain (product of signed weights).

    Needs every connection weighted (see `isa_to_weighted_matrix`, which
    raises ``ValueError`` otherwise). Loops of 2..`max_length` nodes are
    enumerated exhaustively, with no count cap. A loop and its reverse over
    the same members are merged into one row: ``gain_forward`` follows
    ``cycle_forward`` (the lexicographically smaller of the orientations that
    exist), ``gain_reverse`` the opposite direction. ``gain_reverse`` and
    ``cycle_reverse`` are ``None`` for a 2-loop (its own reverse) and for a
    one-way loop whose reverse edges are not all present; ``net`` is the sum
    of the gains that exist.
    Rows are sorted by the larger of ``abs(gain_forward)`` and
    ``abs(gain_reverse)``, descending, then by members, because the two
    directions often have opposite signs and would hide strong loops in
    ``net``. Self-connections are listed in ``self_loops`` and are not loops
    of the list. A loop whose gain is zero (a zero weight) is not listed.

    ``diagnostics``: ``spectral_radius_abs`` of the matrix of absolute
    weights (self-connections excluded); ``trace_bound[k]`` for k in
    2..max_length+3, the sum of the absolute gains of all directed closed
    walks of length k divided by k (equal to the summed absolute gains of the
    k-loops for k = 2 and 3, an upper bound beyond); and
    ``longer_loops_bounded``, True when the spectral radius is below 1. When
    it is False, loops longer than `max_length` may carry as much gain as the
    listed ones, so the list is complete only up to `max_length`.
    """
    import numpy as np

    from .dynamics import isa_to_weighted_matrix

    if not 2 <= max_length <= MAX_LOOP_LENGTH:
        raise ValueError(f"max_length must be between 2 and {MAX_LOOP_LENGTH}")
    W, ids = isa_to_weighted_matrix(isa)
    off = W.copy()
    np.fill_diagonal(off, 0.0)
    pos = {nid: i for i, nid in enumerate(ids)}
    g = nx.DiGraph()
    g.add_nodes_from(ids)
    rows_i, cols_j = np.nonzero(off)
    g.add_edges_from((ids[i], ids[j]) for i, j in zip(rows_i, cols_j))

    def gain(cycle: tuple[str, ...]) -> float:
        out = 1.0
        for k, a in enumerate(cycle):
            out *= float(W[pos[a], pos[cycle[(k + 1) % len(cycle)]]])
        return out

    # Group the existing directed cycles by their member ring; an orientation
    # is listed only if simple_cycles returned it, so a one-way loop has no
    # reverse. Of two existing orientations the lexicographically smaller is
    # the forward one.
    present: dict[tuple[str, ...], set[tuple[str, ...]]] = {}
    for cyc in nx.simple_cycles(g, length_bound=max_length):
        if len(cyc) < 2:
            continue
        fwd = _canonical_rotation(cyc)
        rev = _canonical_rotation(cyc[::-1])
        present.setdefault(min(fwd, rev), set()).add(fwd)

    rows: list[LoopStrengthRow] = []
    for key in sorted(present):
        fwd = min(present[key])
        gf = gain(fwd)
        rev = _canonical_rotation(list(fwd)[::-1])
        if len(fwd) == 2 or rev not in present[key]:
            rows.append(
                {
                    "members": sorted(fwd),
                    "length": len(fwd),
                    "gain_forward": gf,
                    "gain_reverse": None,
                    "net": gf,
                    "cycle_forward": list(fwd),
                    "cycle_reverse": None,
                }
            )
            continue
        gr = gain(rev)
        rows.append(
            {
                "members": sorted(fwd),
                "length": len(fwd),
                "gain_forward": gf,
                "gain_reverse": gr,
                "net": gf + gr,
                "cycle_forward": list(fwd),
                "cycle_reverse": list(rev),
            }
        )
    rows.sort(
        key=lambda r: (
            -max(abs(r["gain_forward"]), abs(r["gain_reverse"] or 0.0)),
            r["members"],
            r["cycle_forward"],
        )
    )

    self_loops = [
        {"node": nid, "gain": float(W[i, i])}
        for i, nid in enumerate(ids)
        if W[i, i] != 0.0
    ]
    absoff = np.abs(off)
    radius = float(np.max(np.abs(np.linalg.eigvals(absoff)))) if len(ids) else 0.0
    trace_bound = {
        k: float(np.trace(np.linalg.matrix_power(absoff, k)) / k)
        for k in range(2, max_length + 4)
    }
    return {
        "rows": rows,
        "self_loops": self_loops,
        "diagnostics": {
            "spectral_radius_abs": radius,
            "trace_bound": trace_bound,
            "longer_loops_bounded": radius < 1.0,
        },
    }


def _canonical_cycles(cycles: list[list[str]]) -> list[list[str]]:
    """Canonicalise a cycle set so loop ids are stable across processes.

    `feedback_loops` returns cycles whose ORDER and whose ROTATION both vary
    between runs (`nx.simple_cycles` iterates sets, so hash seeding changes
    both). Positional ids would therefore name a different loop on every app
    start, and tests asserting on position would flake. Rotating each cycle to
    its lexicographically-least start and sorting the set fixes both.

    Self-loops (length 1) are dropped: `feedback_loops` returns them and
    `isa_to_numeric_matrix` sums them onto the diagonal, but a self-loop is not
    a feedback loop for dominance — left in the denominator, a self-growing
    node was measured governing 86% of a test system.

    Runs on the set `feedback_loops` ALREADY returned. Do not sort before the
    `max_loops` cap: that would require enumerating every eligible cycle and
    defeat the `length_bound` tractability fix (#18 — >5 min unbounded vs
    ~10 ms bounded).
    """
    out: list[list[str]] = []
    for cycle in cycles:
        if len(cycle) < 2:
            continue
        start = min(range(len(cycle)), key=lambda i: cycle[i])
        out.append(cycle[start:] + cycle[:start])
    out.sort()
    return out


def _numbered_cycles(cycles: list[list[str]]) -> list[list[str]]:
    """The cycles in the order their "L001", "L002", ... ids are given.

    The one numbering for `classify_loops`, `uncertainty_scores` and
    `loop_dominance`: `_canonical_cycles` first, so an id names the same loop
    in all three. Self-loops, which `loop_dominance` leaves out, come after
    them and so never shift the other ids. Ids agree only between calls given
    the same set of cycles: other limits in `feedback_loops` find other loops.
    """
    return _canonical_cycles(cycles) + sorted(list(c) for c in cycles if len(c) == 1)


def _edge_polarity_lookup(isa: IsaData) -> dict[tuple[str, str], str]:
    return {(c.source, c.target): c.polarity for c in isa.connections}


def _edge_delay_lookup(isa: IsaData) -> dict[tuple[str, str], str]:
    from .constants import normalize_delay
    return {(c.source, c.target): normalize_delay(c.delay) for c in isa.connections}


def loop_has_delay(cycle: list[str], isa: IsaData) -> bool:
    """True if any edge traversed by `cycle` is delayed
    (normalize_delay(delay) != 'immediate'). Walks (cycle[i], cycle[(i+1)%n])
    like loop_polarity; last-wins on parallel (source,target) edges (the UI
    blocks duplicate edges; only Excel / hand-edited JSON can create them)."""
    lookup = _edge_delay_lookup(isa)
    n = len(cycle)
    return any(
        lookup.get((cycle[i], cycle[(i + 1) % n]), "immediate") != "immediate"
        for i in range(n)
    )


def loop_polarity(cycle: list[str], isa: IsaData) -> str:
    """Classify a cycle as 'Reinforcing' or 'Balancing'.

    Faithful port of classify_loop_type() in functions/network_analysis.R:842 —
    even number of negative edges → Reinforcing, odd → Balancing.
    """
    lookup = _edge_polarity_lookup(isa)
    n = len(cycle)
    n_negative = sum(
        1
        for i in range(n)
        if lookup.get((cycle[i], cycle[(i + 1) % n])) == "-"
    )
    return "Reinforcing" if n_negative % 2 == 0 else "Balancing"


def loop_polarity_contested(cycle: list[str], isa: IsaData) -> bool:
    """True if any directed edge of the cycle is rater-polarity-contested.

    Mirrors loop_polarity's edge iteration (consecutive pairs, wrap-around), so
    the flagged edges are exactly those that determine the loop classification.
    Pure; False for loops whose edges have <2 ratings."""
    conn_by_pair = {(c.source, c.target): c for c in isa.connections}
    n = len(cycle)
    for i in range(n):
        c = conn_by_pair.get((cycle[i], cycle[(i + 1) % n]))
        if c is not None and connection_disagreement(c)["polarity_contested"]:
            return True
    return False


class DominanceRow(TypedDict):
    """One loop's dominance series. Key on `nodes`, never on list position."""
    loop_id: str
    nodes: list[str]
    polarity: str
    structural_gain: float
    shares: list[float]
    peak_share: float
    peak_step: int


class DominanceResult(TypedDict):
    """Per-loop dominance shares over a trajectory.

    `note` is a MACHINE TOKEN, never prose — the UI maps it to a translated
    key. One of: "ok", "zero_trajectory", "no_cycles", "zero_gain",
    "truncated_overflow", "truncated_underflow".
    """
    rows: list[DominanceRow]
    n_steps: int
    truncated_at: int | None
    contested_steps: list[int]
    active: bool
    note: str


def loop_gain(cycle: list[str], M, pos: dict[str, int]) -> float:
    """Signed product of the edge weights around `cycle`.

    The SIGN is the polarity: an even number of negative edges gives a
    positive product, which is the rule loop_polarity() applies. That
    correspondence holds only where no two connections share a
    (source, target) pair — the matrix SUMS parallel edges while
    loop_polarity() reads a last-wins dict — and a zero product (cancelling
    parallel edges) carries no polarity at all.

    Takes the PREPARED matrix and its id->index mapping rather than an
    IsaData, so one matrix is shared across every cycle at a call site.

    `M` must come from isa_to_numeric_matrix, NOT isa_to_dynamics_matrix:
    v1.4.0 established that the latter is its transpose, and passing it here
    would silently change every gain.
    """
    g = 1.0
    for i in range(len(cycle)):
        g *= float(M[pos[cycle[i]], pos[cycle[(i + 1) % len(cycle)]]])
    return g


def adjusted_loop_centrality(
    isa: IsaData, *, cycles: list[list[str]] | None = None
) -> dict[str, float]:
    """Per-node sum of the SIGNED gains of every detected loop it is in.

    Positive: the node sits in amplifying structure. Negative: damping.
    0.0: in no detected loop, OR its loop gains cancel.

    Only meaningful when the loop set is complete — see alc_is_truncated().
    """
    from .dynamics import isa_to_numeric_matrix  # local: dynamics imports network

    alc: dict[str, float] = {el.id: 0.0 for el in isa.elements}
    cyc = _canonical_cycles(
        cycles if cycles is not None else feedback_loops(isa))
    if not cyc or not alc:
        return alc

    M, mat_ids = isa_to_numeric_matrix(isa)
    pos = {n: i for i, n in enumerate(mat_ids)}
    for c in cyc:
        if any(n not in pos for n in c):
            continue        # a caller-injected cycle naming unknown nodes
        g = loop_gain(c, M, pos)
        for n in set(c):    # set(): never count a node twice for one loop
            if n in alc:
                alc[n] += g
    return alc


def alc_is_truncated(
    isa: IsaData, *, cycles: list[list[str]] | None = None
) -> bool:
    """True when loop enumeration hit LOOP_ENUMERATION_CAP, so an ALC sum over
    the detected subset is not reproducible across processes and must not be
    shown as a signed number."""
    cyc = cycles if cycles is not None else feedback_loops(isa)
    return len(cyc) >= LOOP_ENUMERATION_CAP


def loop_dominance(
    isa: IsaData,
    trajectory: "np.ndarray",
    node_ids: list[str],
    *,
    cycles: list[list[str]] | None = None,
    margin: float = 0.05,
) -> DominanceResult:
    """Per-loop dominance share over a simulated trajectory.

    share_L(t) = |structural gain| * mean(|x_t[n]| for n in L), normalised
    across loops so shares sum to 1 at each step. Structure is constant; what
    changes over time is which loops carry activity.

    The trajectory is passed IN, never simulated here: the function stays pure
    and testable without `dynamics`, and the caller guarantees the ranking
    describes the run actually on screen.

    `cycles` is for test injection and for a caller's own snapshot. It is NOT a
    hand-off from the Loop Detection panel, whose `detected` set is a
    module-local reactive that other modules cannot read.

    Interpretation limits are real and documented in the spec: shares are
    scale-free, so they carry information during the TRANSIENT only, and
    late-run dominance is a structural (dominant-eigenvector) fact.
    """
    import numpy as np

    from .dynamics import isa_to_numeric_matrix  # local: dynamics imports network

    empty: DominanceResult = {
        "rows": [], "n_steps": 0, "truncated_at": None,
        "contested_steps": [], "active": False, "note": "no_cycles",
    }

    cyc = _canonical_cycles(
        cycles if cycles is not None else feedback_loops(isa))
    if not cyc:
        return empty

    M, mat_ids = isa_to_numeric_matrix(isa)
    if len(node_ids) != trajectory.shape[1] or set(node_ids) != set(mat_ids):
        raise ValueError(
            "node_ids must match the trajectory's columns and the ISA's "
            f"elements; got {len(node_ids)} ids for "
            f"{trajectory.shape[1]} columns")

    mpos = {n: i for i, n in enumerate(mat_ids)}
    # abs(): loop_dominance ranks by magnitude. The sign is the polarity and
    # is what adjusted_loop_centrality uses instead.
    structural: list[float] = [abs(loop_gain(c, M, mpos)) for c in cyc]
    if not any(structural):
        return {**empty, "note": "zero_gain"}

    tpos = {n: i for i, n in enumerate(node_ids)}
    series: list[list[float]] = [[] for _ in cyc]
    truncated_at: int | None = None
    note = "ok"
    for t in range(trajectory.shape[0]):
        x = np.abs(trajectory[t])
        raw = [structural[i] * float(np.mean([x[tpos[n]] for n in c]))
               for i, c in enumerate(cyc)]
        total = float(np.sum(raw))
        if not np.isfinite(total):
            truncated_at, note = t, "truncated_overflow"
            break
        if total <= 0.0:
            truncated_at = t
            note = "zero_trajectory" if t == 0 else "truncated_underflow"
            break
        for i in range(len(cyc)):
            series[i].append(raw[i] / total)

    n_steps = len(series[0])
    if n_steps < 2:
        # No usable prefix: active=False is reserved for exactly this.
        return {**empty, "note": note, "truncated_at": truncated_at}

    rows: list[DominanceRow] = []
    for idx, c in enumerate(cyc, start=1):
        s = series[idx - 1]
        peak = max(range(len(s)), key=lambda k: s[k])
        rows.append({
            "loop_id": f"L{idx:03d}",
            "nodes": c,
            "polarity": loop_polarity(c, isa),
            "structural_gain": structural[idx - 1],
            "shares": s,
            "peak_share": s[peak],
            "peak_step": peak,
        })

    contested: list[int] = []
    for t in range(n_steps):
        ordered = sorted((r["shares"][t] for r in rows), reverse=True)
        if len(ordered) >= 2 and ordered[0] <= ordered[1] * (1.0 + margin):
            contested.append(t)

    return {
        "rows": rows, "n_steps": n_steps, "truncated_at": truncated_at,
        "contested_steps": contested, "active": True, "note": note,
    }


class Shift(TypedDict):
    """One confirmed change of governing loop.

    `step` is where the new leader FIRST took the lead, not where its dwell
    completed. `polarity_changed` is separate on purpose: a change of
    governing loop within one polarity is a weaker event than a B<->R regime
    change, and conflating them would report a "B->R shift" that never
    happened.
    """
    step: int
    from_loop: str
    to_loop: str
    from_nodes: list[str]
    to_nodes: list[str]
    from_polarity: str
    to_polarity: str
    margin_pct: float
    held_steps: int
    polarity_changed: bool


def dominance_shifts(
    result: DominanceResult, *, margin: float = 0.05, dwell: int = 5
) -> list[Shift]:
    """Confirmed changes of governing loop.

    A shift is recorded only when a maximal run of the raw (per-step argmax)
    leader is at least `dwell` steps long AND, measured at the END of that
    dwell window, the candidate's share exceeds the incumbent's by a RELATIVE
    `margin`. `step` is the FIRST step of the run — the crossing — not the
    step the dwell window closed or the margin cleared; on smooth data those
    can differ from the crossing, and conflating them would misreport when a
    user actually saw the new loop take the lead. `held_steps` is the full
    run length. Near-ties never register; they are in
    `result["contested_steps"]`.

    NOTE: the step is a property of the run, not a model prediction — shift
    timing depends on the initial condition (see the spec's risks section).
    """
    rows = result.get("rows") or []
    n = result.get("n_steps") or 0
    if not result.get("active") or len(rows) < 2 or n < 2:
        return []

    leaders = [max(range(len(rows)), key=lambda i: rows[i]["shares"][t])
               for t in range(n)]

    # Maximal runs of a constant raw leader: (leader_id, run_start, run_length).
    runs: list[tuple[int, int, int]] = []
    t0 = 0
    for t in range(1, n + 1):
        if t == n or leaders[t] != leaders[t0]:
            runs.append((leaders[t0], t0, t - t0))
            t0 = t

    shifts: list[Shift] = []
    incumbent = leaders[0]
    for cand, t0, length in runs:
        if cand == incumbent:
            continue
        if length < dwell:
            continue
        check_idx = t0 + dwell - 1
        new_share = rows[cand]["shares"][check_idx]
        old_share = rows[incumbent]["shares"][check_idx]
        if old_share > 0 and new_share <= old_share * (1.0 + margin):
            continue
        a, b = rows[incumbent], rows[cand]
        shifts.append({
            "step": t0,
            "from_loop": a["loop_id"], "to_loop": b["loop_id"],
            "from_nodes": a["nodes"], "to_nodes": b["nodes"],
            "from_polarity": a["polarity"], "to_polarity": b["polarity"],
            "margin_pct": ((new_share / old_share) - 1.0) * 100.0
                          if old_share > 0 else float("inf"),
            "held_steps": length,
            "polarity_changed": a["polarity"] != b["polarity"],
        })
        incumbent = cand
    return shifts


# ---------------------------------------------------------------------------
# Centrality metrics — port of functions/network_analysis.R::calculate_metrics
# (seven per-node centrality measures used in modules/analysis_metrics.R).
# Each returns a {node_id: float} dict for one metric.
# ---------------------------------------------------------------------------

CENTRALITY_METRICS: tuple[str, ...] = (
    "degree", "indegree", "outdegree",
    "betweenness", "closeness", "eigenvector", "pagerank",
)


def _safe_floats(d: dict[str, float]) -> dict[str, float]:
    """Replace inf/nan with 0.0 — closeness on disconnected graphs returns
    inf for unreachable nodes, eigenvector can return nan on degenerate
    structures. Mirrors the R guards at network_analysis.R:57-61, 73-76."""
    import math

    return {
        k: (0.0 if v is None or math.isnan(v) or math.isinf(v) else float(v))
        for k, v in d.items()
    }


def centrality_metrics(isa: IsaData) -> dict[str, dict[str, float]]:
    """Compute all seven centrality metrics for every node in `isa`.

    Returns a dict keyed by metric name; each value is a `{node_id: float}`
    map. Empty graphs and isolated-node cases return zeros, never raise.
    """
    return _centrality_with_status(isa)[0]


def _centrality_with_status(isa: IsaData) -> tuple[dict[str, dict[str, float]], bool]:
    """`centrality_metrics`, and whether the eigenvector metric was computed
    (False: both solvers failed and its zeros are a stand-in)."""
    g = to_digraph(isa)
    if g.number_of_nodes() == 0:
        return {m: {} for m in CENTRALITY_METRICS}, True
    eigenvector_ok = True

    degrees: dict[str, dict[str, float]] = {
        "degree":    {n: float(g.degree(n))    for n in g.nodes()},
        "indegree":  {n: float(g.in_degree(n)) for n in g.nodes()},
        "outdegree": {n: float(g.out_degree(n)) for n in g.nodes()},
    }

    try:
        betweenness = nx.betweenness_centrality(g, normalized=True)
    except Exception as e:
        logger.warning("network.centrality metric=betweenness status=fallback reason=%s", type(e).__name__)
        betweenness = {n: 0.0 for n in g.nodes()}

    try:
        closeness = nx.closeness_centrality(g)
    except Exception as e:
        logger.warning("network.centrality metric=closeness status=fallback reason=%s", type(e).__name__)
        closeness = {n: 0.0 for n in g.nodes()}

    try:
        eigenvector = nx.eigenvector_centrality_numpy(g, max_iter=200)
    except Exception as e:
        # DEBUG, not WARNING: networkx raises AmbiguousSolution from the numpy
        # solver for any digraph that is not STRONGLY connected, and a causal
        # SES diagram essentially never is — a 3-node ring qualifies, a
        # two-edge chain does not. So this fired on virtually every model
        # (5x per report render on the sample project), and a warning that is
        # always on is a warning nobody reads. The iterative solver below
        # handles these graphs and its result is what ships; the genuine
        # quality loss is the all-zeros path, which stays at WARNING.
        logger.debug("network.centrality metric=eigenvector_numpy status=fallback reason=%s", type(e).__name__)
        try:
            eigenvector = nx.eigenvector_centrality(g, max_iter=500)
        except Exception as e2:
            logger.warning("network.centrality metric=eigenvector status=fallback_zero reason=%s", type(e2).__name__)
            eigenvector = {n: 0.0 for n in g.nodes()}
            eigenvector_ok = False

    try:
        pagerank = nx.pagerank(g, alpha=0.85)
    except Exception as e:
        logger.warning("network.centrality metric=pagerank status=fallback reason=%s", type(e).__name__)
        pagerank = {n: 0.0 for n in g.nodes()}

    return {
        **degrees,
        "betweenness": _safe_floats(betweenness),
        "closeness":   _safe_floats(closeness),
        "eigenvector": _safe_floats(eigenvector),
        "pagerank":    _safe_floats(pagerank),
    }, eigenvector_ok


def _zscore(values: dict[str, float]) -> dict[str, float]:
    """Standardise to mean 0, std 1. Returns zeros if std is 0 or negligibly
    small relative to the mean (guards against floating-point noise in
    near-uniform centrality vectors amplifying to spuriously large z-scores)."""
    if not values:
        return {}
    vs = list(values.values())
    mean = sum(vs) / len(vs)
    var = sum((v - mean) ** 2 for v in vs) / len(vs)
    std = var ** 0.5
    scale = abs(mean) if mean != 0 else 1.0
    if std == 0 or std / scale < 1e-10:
        return {k: 0.0 for k in values}
    return {k: (v - mean) / std for k, v in values.items()}


def leverage_scores(isa: IsaData) -> dict[str, float]:
    """Composite leverage score per node — z-score(betweenness) +
    z-score(eigenvector) + z-score(pagerank). Higher = more leverage.

    Mirrors functions/network_analysis.R:1390-1392.

    governance_actor_influence() re-derives this same composite per governance
    actor — if this formula changes, change it there too (a golden test pins
    their equality on the sample data).
    """
    return _leverage_from_metrics(centrality_metrics(isa))


def _leverage_from_metrics(m: dict[str, dict[str, float]], *,
                           eigenvector: bool = True) -> dict[str, float]:
    """The leverage composite; `eigenvector=False` leaves that term out."""
    bz = _zscore(m["betweenness"])
    ez = _zscore(m["eigenvector"]) if eigenvector else {}
    pz = _zscore(m["pagerank"])
    return {nid: bz.get(nid, 0.0) + ez.get(nid, 0.0) + pz.get(nid, 0.0)
            for nid in m["betweenness"]}


def governance_actor_influence(isa: IsaData) -> list[dict]:
    """Per-governance-actor influence within the WHOLE network — the
    power-asymmetry diagnostic of Maritime Studies 2026
    (doi:10.1007/s40152-026-00501-z): dominant vs. peripheral governance
    actors in co-management.

    One row per element whose type is in _GOVERNANCE ("Measures" is
    forward-looking — unreachable through today's ingresses). Rows carry the
    RAW betweenness/eigenvector/pagerank centralities (readable values) plus
    `influence`, the whole-network z-score composite — equal by construction
    to leverage_scores() for the same node: one definition, two views.
    Centralities are computed on the full graph so cross-boundary influence
    counts; z-scores are standardised over ALL nodes so an actor's score
    reads "influence relative to the whole system" and is stable under
    changes to the governance subset. Sorted by influence descending, ties
    in isa.elements order (list.sort is stable). Degenerate inputs return
    []; values are finite (inherited _safe_floats/_zscore guards). Pure.
    """
    governance = [el for el in isa.elements if el.type in _GOVERNANCE]
    if not governance:
        return []
    m = centrality_metrics(isa)
    bz = _zscore(m["betweenness"])
    ez = _zscore(m["eigenvector"])
    pz = _zscore(m["pagerank"])
    rows = [
        {
            "id": el.id,
            "label": el.label,
            "type": el.type,
            "betweenness": m["betweenness"].get(el.id, 0.0),
            "eigenvector": m["eigenvector"].get(el.id, 0.0),
            "pagerank": m["pagerank"].get(el.id, 0.0),
            "influence": (bz.get(el.id, 0.0) + ez.get(el.id, 0.0)
                          + pz.get(el.id, 0.0)),
        }
        for el in governance
    ]
    rows.sort(key=lambda r: -r["influence"])
    return rows


def governance_concentration(isa: IsaData) -> dict:
    """Is governance power concentrated or distributed? The polycentric
    governance diagnostic of Heredia et al. 2026
    (doi:10.21203/rs.3.rs-10195628/v1): several actors of comparable
    influence, no single dominant one, is their structural pillar of
    long-term SES resilience. Issue #26.

    Summarises governance_actor_influence() (unchanged, called as-is):
    the `influence` z-score composites are turned into shares by softmax
    — positive, shift-invariant, uniform when influences are equal (the
    issue's min-shift formula would pin the weakest actor's share to 0,
    reading every two-actor model as fully concentrated). Returns
    n_actors, shannon_entropy (nats), normalised_entropy (÷ ln n, in
    [0, 1]), gini (in [0, 1 - 1/n]), dominant_actor (first row of the
    ranking — ties keep isa.elements order) and dominant_share. Fewer
    than two actors: n_actors with every other value None. Pure; finite.
    """
    rows = governance_actor_influence(isa)
    n = len(rows)
    if n < 2:
        return {"n_actors": n, "shannon_entropy": None,
                "normalised_entropy": None, "gini": None,
                "dominant_actor": None, "dominant_share": None}
    peak = max(r["influence"] for r in rows)
    weights = [math.exp(r["influence"] - peak) for r in rows]
    total = sum(weights)
    shares = [w / total for w in weights]
    entropy = -sum(p * math.log(p) for p in shares if p > 0.0)
    # Gini over shares (sum == 1): mean absolute difference / 2.
    gini = sum(abs(a - b) for a in shares for b in shares) / (2 * n)
    return {
        "n_actors": n,
        "shannon_entropy": entropy,
        "normalised_entropy": min(1.0, entropy / math.log(n)),
        "gini": gini,
        "dominant_actor": rows[0]["id"],
        "dominant_share": shares[0],
    }


def _degree_kl(prev: list[int], cur: list[int]) -> float:
    """Smoothed KL(cur || prev) between two total-degree multisets — the
    early-warning statistic of Kraehling 2026 (doi:10.21203/rs.3.rs-9204974/v3).
    Union support 0..max degree seen in either, add-one smoothing on both so
    a degree value vanishing from one side stays finite. Identical multisets
    give exactly 0.0; an empty side (all nodes removed) gives 0.0 by
    convention. Never negative (both sides are proper distributions)."""
    if not prev or not cur:
        return 0.0
    support = range(max(max(prev), max(cur)) + 1)
    cp, cc = Counter(prev), Counter(cur)
    if cp == cc:
        return 0.0
    k = len(support)
    tp, tc = len(prev) + k, len(cur) + k
    kl = 0.0
    for d in support:
        p = (cp.get(d, 0) + 1) / tp
        q = (cc.get(d, 0) + 1) / tc
        kl += q * math.log(q / p)
    return max(kl, 0.0)


def _kl_departure(kls: list[float]) -> int | None:
    """Index of the first step whose KL exceeds TWICE the median of every
    earlier step's KL, requiring at least two earlier steps; None if the
    series never departs. A spike out of a flat-zero history counts (median
    0 → any positive KL departs); a flat series never does."""
    for i in range(2, len(kls)):
        if kls[i] > 2 * statistics.median(kls[:i]):
            return i
    return None


def cascade_vulnerability(
    isa: IsaData, *, max_steps: int = 20, max_length: int = 6,
    max_loops: int = LOOP_ENUMERATION_CAP,
) -> dict:
    """Sequential-removal cascade diagnostic — ERL 2026
    (doi:10.1088/1748-9326/ae83cb): remove nodes in descending
    leverage_scores() order and track, after each removal, the largest
    weakly-connected-component fraction (lccf; denominator = ORIGINAL
    node count) and the surviving feedback-loop count. The cascade
    threshold node is the removal causing the largest single-step lccf
    drop (earliest step wins ties) — a nonlinearity that per-node
    centrality cannot reveal.

    Loop counts reuse feedback_loops() unmodified (same max_length /
    max_loops caps), which takes IsaData — hence each step builds a
    reduced IsaData (surviving elements, connections whose both
    endpoints survive) instead of mutating a graph. The step cap is
    never silent: n_ranked and max_steps are returned and steps holds
    exactly min(n_ranked, max_steps) rows. Fewer than 3 elements
    returns the trivial shape with cascade_threshold_node None (never
    raises). Pure; deterministic (leverage ties break in isa.elements
    order); no NaN.

    Issue #25 (Kraehling 2026) adds, purely additively, a per-step
    `kl_divergence` — smoothed KL between the surviving graph's total-degree
    distribution and the previous step's (see _degree_kl) — and a top-level
    `early_warning_node`: the removal at which that series first departs
    (see _kl_departure), a structural precursor that can fire BEFORE the
    lccf drop the threshold node marks. None when it never departs.
    """
    if len(isa.elements) < 3:
        return {"baseline": {"lccf": 0.0, "loop_count": 0}, "steps": [],
                "cascade_threshold_node": None, "early_warning_node": None,
                "n_ranked": 0, "max_steps": max_steps}

    n_original = len(isa.elements)

    def _lccf(model: IsaData) -> float:
        if not model.elements:
            return 0.0
        g = to_digraph(model)
        return max(len(c) for c in nx.weakly_connected_components(g)) / n_original

    lev = leverage_scores(isa)
    order = {el.id: i for i, el in enumerate(isa.elements)}
    ranked = sorted(isa.elements, key=lambda el: (-lev[el.id], order[el.id]))

    baseline = {
        "lccf": _lccf(isa),
        "loop_count": len(feedback_loops(
            isa, max_length=max_length, max_loops=max_loops)),
    }

    def _degrees(model: IsaData) -> list[int]:
        g = to_digraph(model)
        return [g.degree(n) for n in g.nodes]

    steps: list[dict] = []
    survivors = list(isa.elements)
    prev = baseline["lccf"]
    prev_degrees = _degrees(isa)
    for step, victim in enumerate(ranked[:max(0, max_steps)], start=1):
        survivors = [el for el in survivors if el.id != victim.id]
        ids = {el.id for el in survivors}
        reduced = IsaData(
            elements=survivors,
            connections=[c for c in isa.connections
                         if c.source in ids and c.target in ids],
        )
        cur = _lccf(reduced)
        cur_degrees = _degrees(reduced)
        steps.append({
            "step": step,
            "removed_id": victim.id,
            "removed_label": victim.label,
            "lccf": cur,
            "loop_count": len(feedback_loops(
                reduced, max_length=max_length, max_loops=max_loops)),
            "delta_lccf": prev - cur,
            "kl_divergence": _degree_kl(prev_degrees, cur_degrees),
        })
        prev, prev_degrees = cur, cur_degrees

    threshold = (max(steps, key=lambda r: r["delta_lccf"])["removed_id"]
                 if steps else None)
    departure = _kl_departure([r["kl_divergence"] for r in steps])
    return {"baseline": baseline, "steps": steps,
            "cascade_threshold_node": threshold,
            "early_warning_node": (None if departure is None
                                   else steps[departure]["removed_id"]),
            "n_ranked": n_original, "max_steps": max_steps}


# Length penalty of the causal_paths score: score = Π w_e · exp(−λ·(L−1)).
# Fixed by design (not user-settable), so scores compare across models.
PATH_SCORE_LAMBDA = 0.2


def _coerce_confidence(value) -> int:
    """A stored confidence as an int in [1, 5] for comparisons and
    probabilities. JSON loading passes confidence through unchanged, so it
    may be None or text: int() it, fall back to 3 when that fails, clamp."""
    try:
        c = int(value)
    except (TypeError, ValueError, OverflowError):  # Overflow: JSON 1e999 is inf
        c = 3
    return max(1, min(5, c))


def _greedy_disjoint(rows: list[dict], parts) -> int:
    """How many rows, taken in order, share no part with a row taken
    before them. parts(row) -> set of the row's parts (edges or interior
    nodes). A lower bound on the true maximum; deterministic."""
    used: set = set()
    taken = 0
    for r in rows:
        own = parts(r)
        if own & used:
            continue
        used |= own
        taken += 1
    return taken


def causal_paths(
    isa: IsaData, source: str, target: str,
    *, max_length: int = 8, max_paths: int = 100,
) -> dict:
    """Directed causal-chain enumeration with compound-polarity sign
    arithmetic — the static explainability layer of Applied Soft Computing
    2026 (doi:10.1016/j.asoc.2026.115925): "how does A influence B?".

    Enumerates simple directed paths source→target (nx.all_simple_paths;
    cutoff counts EDGES, so max_length bounds path length and prevents
    combinatorial explosion on dense CLDs). Each row carries the node-id
    path, its edge count, and the compound polarity: "-" for an odd number
    of "-" hops, "+" otherwise, and "0" when any hop's polarity is neither
    "+" nor "-" (forward-looking — every current ingress emits only +/-).
    Parallel (source, target) edges deduplicate last-wins, matching
    _axis_sums; self-loops and dangling refs are skipped. Collection stops
    at max_paths with an honest truncated flag (never a silent cap).
    Unknown endpoints, source == target, or no route within max_length
    return the empty shape; never raises. Pure.

    Diagnostics per row, all read from the connection that wins polarity
    for each hop (the last one on that (source, target) pair):
      - "score": Π w_e · exp(−PATH_SCORE_LAMBDA · (length − 1)), with w_e
        from bayes.STRENGTH_LINK (unknown strength counts as medium). The
        product is taken per level (weak**n · medium**n · strong**n, in that
        order) so paths with the same strengths in a different order tie
        bit-for-bit.
      - "bottleneck_edge": {"source", "target", "strength", "confidence"}
        of the weakest hop; ties go to the lowest confidence, then to the
        earliest hop. "strength" is the level the score used (so an unknown
        strength reads "medium"); "confidence" is the stored value, while
        the tie-break compares it coerced (int, clamped to 1-5, 3 when it
        is missing or not a number).
      - "delay_profile": {"immediate", "short", "long"} hop counts, each
        delay read through constants.normalize_delay.
      - "min_confidence": the lowest confidence on the path, coerced the
        same way (so it is always an int in 1-5).
    Rows sort (-score, length, path) — deterministic.

    Result level:
      - "strongest_positive" / "strongest_negative": the top-scoring row
        (the same dict as in "paths") with polarity "+" / "-", or None;
        ambiguous "0" rows are never chosen;
      - "contradictory": both "+" and "-" paths exist;
      - "redundancy": {"edge_disjoint", "node_disjoint"} — disjoint routes
        among the paths listed, taken greedily strongest first (no shared
        hop, or no shared interior node; a direct edge has no interior
        node). A lower bound, bounded by max_length.
    When "truncated" is True, every ranking (row order, strongest routes,
    redundancy) covers only the paths found: a stronger path may exist
    beyond them.
    """
    from .bayes import STRENGTH_LINK  # bayes imports network: no top-level import
    from .constants import normalize_delay

    empty = {"paths": [], "counts": {"+": 0, "-": 0, "0": 0},
             "truncated": False,
             "strongest_positive": None, "strongest_negative": None,
             "contradictory": False,
             "redundancy": {"edge_disjoint": 0, "node_disjoint": 0}}
    ids = {el.id for el in isa.elements}
    if source not in ids or target not in ids or source == target:
        return empty

    conn: dict[tuple[str, str], Connection] = {}
    for c in isa.connections:
        if c.source == c.target or c.source not in ids or c.target not in ids:
            continue
        conn[(c.source, c.target)] = c
    pol = {k: c.polarity for k, c in conn.items()}
    g = nx.DiGraph()
    g.add_nodes_from(ids)
    g.add_edges_from(pol)

    # Prune to nodes that can lie on a source->target path: every simple
    # path uses only descendants(source) ∩ ancestors(target). Two BFS,
    # O(V+E) — makes the no-route case instant and collapses dead-end
    # exploration on dense models (the #18 hang class). Results identical.
    relevant = (nx.descendants(g, source) & nx.ancestors(g, target)) | {source, target}
    if target not in nx.descendants(g, source) | {source}:
        return empty
    g = g.subgraph(relevant)

    rows: list[dict] = []
    truncated = False
    for p in nx.all_simple_paths(g, source, target, cutoff=max_length):
        if len(rows) >= max_paths:
            truncated = True
            break
        negatives = 0
        ambiguous = False
        for a, b in zip(p, p[1:]):
            sign = pol[(a, b)]
            if sign == "-":
                negatives += 1
            elif sign != "+":
                ambiguous = True
        level_n = {"weak": 0, "medium": 0, "strong": 0}
        delays = {"immediate": 0, "short": 0, "long": 0}
        hops = []
        for pos, (a, b) in enumerate(zip(p, p[1:])):
            c = conn[(a, b)]
            level = c.strength if c.strength in level_n else "medium"
            level_n[level] += 1
            delays[normalize_delay(c.delay)] += 1
            hops.append((STRENGTH_LINK[level], _coerce_confidence(c.confidence),
                         pos, a, b, level, c.confidence))
        length = len(p) - 1
        score = (STRENGTH_LINK["weak"] ** level_n["weak"]
                 * STRENGTH_LINK["medium"] ** level_n["medium"]
                 * STRENGTH_LINK["strong"] ** level_n["strong"]) \
            * math.exp(-PATH_SCORE_LAMBDA * (length - 1))
        _, _, _, a, b, level, conf = min(hops, key=lambda h: (h[0], h[1], h[2]))
        rows.append({
            "path": list(p),
            "length": length,
            "polarity": "0" if ambiguous else ("-" if negatives % 2 else "+"),
            "score": score,
            "bottleneck_edge": {"source": a, "target": b,
                                "strength": level, "confidence": conf},
            "delay_profile": delays,
            "min_confidence": min(h[1] for h in hops),
        })
    # No rows (nothing within max_length) falls through to the empty shape.
    rows.sort(key=lambda r: (-r["score"], r["length"], r["path"]))

    counts = {"+": 0, "-": 0, "0": 0}
    for r in rows:
        counts[r["polarity"]] += 1
    return {
        "paths": rows, "counts": counts, "truncated": truncated,
        "strongest_positive": next((r for r in rows if r["polarity"] == "+"), None),
        "strongest_negative": next((r for r in rows if r["polarity"] == "-"), None),
        "contradictory": counts["+"] > 0 and counts["-"] > 0,
        "redundancy": {
            "edge_disjoint": _greedy_disjoint(
                rows, lambda r: set(zip(r["path"], r["path"][1:]))),
            "node_disjoint": _greedy_disjoint(
                rows, lambda r: set(r["path"][1:-1])),
        },
    }


def _path_polarity(path: list[str], pol: dict[tuple[str, str], str]) -> str:
    """Compound polarity of a path under an edge->polarity map, with the
    causal_paths rule: "0" if any hop is neither "+" nor "-"."""
    negatives = 0
    for a, b in zip(path, path[1:]):
        sign = pol[(a, b)]
        if sign == "-":
            negatives += 1
        elif sign != "+":
            return "0"
    return "-" if negatives % 2 else "+"


def path_sensitivity(
    isa: IsaData, source: str, target: str,
    *, n_draws: int = 500, seed: int = 0, base: float = 0.5,
    flip_mode: str = "confidence", max_length: int = 8, max_paths: int = 100,
    draw_strength: bool = False,
) -> dict:
    """Monte-Carlo robustness of the causal paths source→target.

    Each of n_draws draws perturbs the model with _perturbed_connections
    (drop with base·(5−confidence)/4, flip by confidence or, with
    flip_mode="posterior", by the rater posterior; unrated edges fall back
    to confidence) and re-runs causal_paths with the same limits. With
    draw_strength=True a rated edge kept in the draw takes the strength of
    one uniformly drawn rating; unrated edges keep their stored strength.

    Per baseline row (the unperturbed causal_paths rows, in their order):
      - "survival_probability": share of draws in which every hop still has
        a connection;
      - "polarity_probability": share of draws in which it survives with its
        baseline polarity (hop polarity from the last connection on each
        pair, as in causal_paths);
      - "rank_probability": share of draws in which it survives with its
        baseline polarity AND is the top-scoring row of that polarity (a
        draw that flips its sign does not count). When k rows of that sign
        tie exactly on its top score, each tied path gets 1/k credit.
    "fragile_edges": over the hops of the listed baseline paths only. A hop
    "changed" in a draw if it was dropped (no connection left on the pair)
    or flipped (the winning connection's polarity differs from the baseline
    winner). "The top changed" if the overall top row differs from the
    baseline top in path or polarity, or the draw has no rows.
      - "share": draws with the hop changed and the top changed / n_draws;
      - "lift": P(top changed | hop changed) − P(top changed | hop intact).
    Hops that never or always change (lift undefined) are left out. Then:
      - draw_strength=False and a baseline that is not truncated: scores
        never change and no new path appears, so only a hop of the baseline
        top path can change the top; only those hops with lift > 0 are kept
        (any other hop's lift is noise);
      - otherwise: hops with lift > 2·SE are kept, SE = sqrt(p1(1−p1)/k +
        p0(1−p0)/(n−k)), p1 / p0 = P(top changed | hop changed / intact),
        k = draws the hop changed, n = n_draws.
    The rest sort by (-lift, -share, source, target), at most 5.

    n_draws is clamped to [1, 10000] and base to [0, 1]; both are echoed
    clamped. flip_mode must be "confidence" or "posterior" (ValueError).
    The same seed gives identical output; "truncated" is the baseline's.
    Pure.
    """
    import numpy as np

    if flip_mode not in ("confidence", "posterior"):
        raise ValueError(f"flip_mode must be 'confidence' or 'posterior', got {flip_mode!r}")
    n_draws = max(1, min(10000, int(n_draws)))
    base = max(0.0, min(1.0, float(base)))
    seed = int(seed)

    out = {"n_draws": n_draws, "seed": seed, "base": base,
           "flip_mode": flip_mode, "paths": [], "fragile_edges": [],
           "truncated": False}
    baseline = causal_paths(isa, source, target,
                            max_length=max_length, max_paths=max_paths)
    rows = baseline["paths"]
    if not rows:
        return out

    base_pol: dict[tuple[str, str], str] = {}
    for c in isa.connections:
        base_pol[(c.source, c.target)] = c.polarity
    hops = [list(zip(r["path"], r["path"][1:])) for r in rows]
    listed_edges = sorted({e for h in hops for e in h})
    top_key = (tuple(rows[0]["path"]), rows[0]["polarity"])

    n = len(rows)
    survived = [0] * n
    same_sign = [0] * n
    ranked = [0.0] * n
    changed_n = dict.fromkeys(listed_edges, 0)     # draws the edge changed
    changed_top = dict.fromkeys(listed_edges, 0)   # ... and the top changed
    intact_top = dict.fromkeys(listed_edges, 0)    # intact, and the top changed

    rng = np.random.default_rng(seed)
    for _ in range(n_draws):
        pert = _perturbed_connections(isa, base, rng, flip_mode)
        if draw_strength:
            pert = [replace(c, strength=rng.choice(c.ratings).strength)
                    if c.ratings else c for c in pert]
        pol: dict[tuple[str, str], str] = {}
        for c in pert:
            pol[(c.source, c.target)] = c.polarity
        drawn = causal_paths(IsaData(elements=isa.elements, connections=pert),
                             source, target,
                             max_length=max_length, max_paths=max_paths)["paths"]
        # Rows tied exactly on the top score of their sign share the win
        # (scores are bit-exact by construction, so == is safe).
        top_score: dict[str, float] = {}
        tied: dict[str, set] = {}
        for r in drawn:
            p = r["polarity"]
            if p not in top_score:
                top_score[p] = r["score"]
            if r["score"] == top_score[p]:
                tied.setdefault(p, set()).add(tuple(r["path"]))

        for i, r in enumerate(rows):
            if not all(e in pol for e in hops[i]):
                continue
            survived[i] += 1
            if _path_polarity(r["path"], pol) != r["polarity"]:
                continue
            same_sign[i] += 1
            winners = tied.get(r["polarity"], ())
            if tuple(r["path"]) in winners:
                ranked[i] += 1.0 / len(winners)

        top_changed = (not drawn
                       or (tuple(drawn[0]["path"]), drawn[0]["polarity"]) != top_key)
        for e in listed_edges:
            if e not in pol or pol[e] != base_pol[e]:
                changed_n[e] += 1
                changed_top[e] += top_changed
            else:
                intact_top[e] += top_changed

    out["paths"] = [{
        "path": list(r["path"]),
        "polarity": r["polarity"],
        "score": r["score"],
        "rank_probability": ranked[i] / n_draws,
        "polarity_probability": same_sign[i] / n_draws,
        "survival_probability": survived[i] / n_draws,
    } for i, r in enumerate(rows)]
    # Without strength draws, and with every path enumerated, only a hop of
    # the baseline top path can change the top; elsewhere lift is noise.
    top_only = not draw_strength and not baseline["truncated"]
    top_hops = set(hops[0])
    fragile = []
    for e in listed_edges:
        if top_only and e not in top_hops:
            continue
        k = changed_n[e]
        if k == 0 or k == n_draws:
            continue  # lift undefined: the edge never (or always) changed
        p1 = changed_top[e] / k
        p0 = intact_top[e] / (n_draws - k)
        lift = p1 - p0
        floor = 0.0 if top_only else 2.0 * math.sqrt(
            p1 * (1 - p1) / k + p0 * (1 - p0) / (n_draws - k))
        if lift > floor:
            fragile.append({"source": e[0], "target": e[1],
                            "share": changed_top[e] / n_draws, "lift": lift})
    fragile.sort(key=lambda d: (-d["lift"], -d["share"], d["source"], d["target"]))
    out["fragile_edges"] = fragile[:5]
    out["truncated"] = bool(baseline["truncated"])
    return out


_DAPSIWRM_REALM: dict[str, str] = {
    "Pressures": "parameters",
    "Ecosystem Services": "parameters",
    "Goods & Benefits": "parameters",
    "Marine Processes & Functioning": "feedbacks",
    "Activities": "design",
    "Responses": "design",
    "Drivers": "intent",
}


def leverage_realm(element_type: str) -> str:
    """Meadows-realm token for a DAPSIWRM element type — one of
    'parameters' | 'feedbacks' | 'design' | 'intent', or '' for an unknown type
    (incl. 'Measures', an accepted gap). Pure; translation-free."""
    return _DAPSIWRM_REALM.get(element_type, "")


def leverage_realms(
    isa: IsaData, *, cycles: list[list[str]] | None = None
) -> dict[str, str]:
    """Meadows realm per element id, with ONE structural refinement over the
    type-only leverage_realm(): an Activity that participates in a detected
    feedback loop reports 'feedbacks' instead of 'design'.

    Everything else — every other type, and an Activity in no loop — is
    exactly leverage_realm(el.type).

    "Detected" is bounded by feedback_loops(): an Activity in a loop longer
    than max_length, or beyond LOOP_ENUMERATION_CAP, is not promoted. The
    realm is therefore a statement about the detected structure, not about
    the graph in the abstract.
    """
    cyc = _canonical_cycles(
        cycles if cycles is not None else feedback_loops(isa))
    in_loop = {n for c in cyc for n in c}
    return {
        el.id: ("feedbacks"
                if el.type == "Activities" and el.id in in_loop
                else leverage_realm(el.type))
        for el in isa.elements
    }


#: Three-tier partition for hypermodule detection (#24). Governance matches
#: governance_gap()'s layer exactly; the split of the remaining types is
#: _SUBSYSTEM's. _SUBSYSTEM itself is NOT changed — it answers a different,
#: two-tier question and other shipped metrics depend on it. Note Measures
#: is genuinely mapped here, unlike leverage_realm where it is an accepted
#: gap, because governance_gap already treats it as governance.
_TIER: dict[str, str] = {
    "Pressures": "ecological",
    "Marine Processes & Functioning": "ecological",
    "Ecosystem Services": "ecological",
    "Drivers": "social",
    "Activities": "social",
    "Goods & Benefits": "social",
    "Responses": "governance",
    "Measures": "governance",
}


_SUBSYSTEM: dict[str, str] = {
    "Drivers": "social",
    "Activities": "social",
    "Responses": "social",
    "Goods & Benefits": "social",
    "Pressures": "ecological",
    "Marine Processes & Functioning": "ecological",
    "Ecosystem Services": "ecological",
}


def subsystem(element_type: str) -> str:
    """'social' | 'ecological' | '' (unknown type, e.g. 'Measures'). Pure."""
    return _SUBSYSTEM.get(element_type, "")


def social_ecological_fit(isa) -> dict:
    """Graph-level social↔ecological coupling. fit = cross / total edges.

    Each element classified via subsystem(); over connections (self-loops and
    dangling refs skipped, edges touching an unclassified node excluded), count
    edges within-social, within-ecological, and crossing the boundary. Pure.
    Duplicate (source,target) edges are forbidden by the data-entry layer, so
    each valid connection is counted once. n_other distinguishes a pure-
    unclassified graph (total 0, but has connections) from a genuinely empty one.
    """
    sub_by_id: dict[str, str] = {}
    n_social = n_ecological = n_other = 0
    for el in isa.elements:
        s = subsystem(el.type)
        sub_by_id[el.id] = s
        if s == "social":
            n_social += 1
        elif s == "ecological":
            n_ecological += 1
        else:
            n_other += 1

    within_social = within_ecological = cross = 0
    for c in isa.connections:
        if c.source == c.target or c.source not in sub_by_id or c.target not in sub_by_id:
            continue
        a, b = sub_by_id[c.source], sub_by_id[c.target]
        if a == "" or b == "":
            continue
        if a != b:
            cross += 1
        elif a == "social":
            within_social += 1
        else:
            within_ecological += 1

    total = within_social + within_ecological + cross
    return {
        "n_social": n_social,
        "n_ecological": n_ecological,
        "n_other": n_other,
        "within_social_edges": within_social,
        "within_ecological_edges": within_ecological,
        "cross_edges": cross,
        "total_edges": total,
        "fit": (cross / total) if total else 0.0,
    }


_GOVERNANCE: frozenset[str] = frozenset({"Responses", "Measures"})


def governance_gap(isa: IsaData) -> dict:
    """SENA governance-gap diagnostic — directed coverage of the ecological
    subsystem by governance elements.

    Coverage is DIRECTED: an ecological node counts as covered when at least
    one governance node has an out-edge to it. The headline
    ``pressure_gap_fraction`` uses Pressures alone as denominator. Since P1a
    (v1.13.0) Responses -> Marine Processes & Functioning is also a canonical
    pair (Rule 11, ``_CONN_TYPES``), but the headline stays Pressures-only for
    continuity, so a published diagnostic does not change silently. MPF and
    Ecosystem Services coverage is reported per type in ``gaps_by_type``, and
    ``ecological_gap_fraction`` pools every ecological layer (so an R -> MPF
    link does move it). A
    governance *orphan* is a governance node with no directed PATH to any
    ecological node, so a Response acting through Drivers/Activities (the
    highest-leverage "intent" realm per ``leverage_realm``) is not an orphan.

    Degenerate denominators return 0.0, never NaN; callers discriminate via
    the ``n_*`` counts (same contract as ``social_ecological_fit`` and
    ``total_edges``). ``n_edges_considered`` counts unique directed
    (source, target) pairs after dropping self-loops and dangling refs —
    edges touching untyped nodes included. "Measures" in the governance set
    is forward-looking: ``persistent_storage`` rejects it and no UI offers
    it today. Duplicate element ids (possible only via the validation-free
    ``load_sample``) can overcount — parity with ``social_ecological_fit``.

    Concept: Fraga et al. 2026, Marine Policy 191:107169
    (doi:10.1016/j.marpol.2026.107169) diagnose MPA governance gaps
    interpretively from modularity, participation roles and out-degree
    centrality on a one-mode network held in both undirected and directed
    forms; this function operationalises that concept as an explicit
    directed coverage test over the DAPSI(W)R(M) cascade. Pure.
    """
    ids = {el.id for el in isa.elements}
    out: dict[str, set[str]] = {el.id: set() for el in isa.elements}
    pairs: set[tuple[str, str]] = set()
    for c in isa.connections:
        if c.source == c.target or c.source not in ids or c.target not in ids:
            continue
        pairs.add((c.source, c.target))
        out[c.source].add(c.target)

    governance = [el for el in isa.elements if el.type in _GOVERNANCE]
    ecological = [el for el in isa.elements if subsystem(el.type) == "ecological"]
    n_unclassified = sum(
        1 for el in isa.elements
        if subsystem(el.type) == "" and el.type not in _GOVERNANCE
    )

    covered: set[str] = set()
    for g in governance:
        covered |= out[g.id]

    gaps_by_type: dict[str, dict] = {}
    for el in ecological:
        entry = gaps_by_type.setdefault(el.type, {"n": 0, "uncovered": []})
        entry["n"] += 1
        if el.id not in covered:
            entry["uncovered"].append(el.id)

    eco_ids = {el.id for el in ecological}
    orphans: list[str] = []
    for g in governance:
        seen: set[str] = set()
        stack = [g.id]
        found = False
        while stack and not found:
            for nxt in out[stack.pop()]:
                if nxt in eco_ids:
                    found = True
                    break
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        if not found:
            orphans.append(g.id)

    press = gaps_by_type.get("Pressures", {"n": 0, "uncovered": []})
    n_eco = len(ecological)
    n_uncovered = sum(len(v["uncovered"]) for v in gaps_by_type.values())
    return {
        "gaps_by_type": gaps_by_type,
        "pressure_gap_fraction":
            (len(press["uncovered"]) / press["n"]) if press["n"] else 0.0,
        "ecological_gap_fraction": (n_uncovered / n_eco) if n_eco else 0.0,
        "governance_orphans": orphans,
        "n_ecological": n_eco,
        "n_governance": len(governance),
        "n_unclassified": n_unclassified,
        "n_edges_considered": len(pairs),
    }


def hypermodules(isa: IsaData) -> dict:
    """Cohesive multi-tier SES subsystems via module congruence (#24).

    Three undirected bipartite projections (eco-social, eco-governance,
    social-governance), deterministic greedy-modularity communities per
    projection, then a module graph: modules from different projections link
    when they share min(2, hinge_capacity) hinge-tier nodes, where
    hinge_capacity is the smaller module's node count in the tier the two
    projections share. Two shared hinge nodes normally; one suffices exactly
    when either module only HAS one hinge-tier node, so chain-shaped models
    (one activity -> one pressure) are not structurally excluded — a flat
    >=2 rule measures ZERO hypermodules on data/sample_ses.json.

    A hypermodule is the node union of a module-graph component containing
    at least two modules; hypermodules sharing any node are then merged to
    a fixed point, so membership is a partition (a node's modules from
    different projections need not land in one component otherwise).

    RECONSTRUCTION NOTE: the HyperMod paper (doi:10.1098/rspb.2026.1348)
    was not reachable when this was designed; the hinge threshold and the
    merge rule are documented assumptions — check against the paper when
    available. Same caveat class as #22's ALC and #23's depth scheme.
    """
    from networkx.algorithms import community

    tier = {el.id: _TIER.get(el.type, "") for el in isa.elements}
    tiered = sorted(nid for nid, t in tier.items() if t)
    n_untyped = sum(1 for t in tier.values() if not t)

    pairs = [("ecological", "social"), ("ecological", "governance"),
             ("social", "governance")]
    hinge_of = {(0, 1): "ecological", (0, 2): "social", (1, 2): "governance"}

    modules: list[tuple[int, frozenset]] = []
    n_wired = 0
    for pi, (a, b) in enumerate(pairs):
        g = nx.Graph()
        for c in sorted(isa.connections, key=lambda c: (c.source, c.target)):
            if {tier.get(c.source, ""), tier.get(c.target, "")} == {a, b}:
                g.add_edge(c.source, c.target)
        if g.number_of_edges() == 0:
            continue
        n_wired += 1
        for m in community.greedy_modularity_communities(g):
            modules.append((pi, frozenset(m)))

    def _result(hms: list[list[str]], note: str) -> dict:
        node_hm: dict[str, int] = {}
        for hid, members in enumerate(hms):
            for n in members:
                node_hm[n] = hid
        # n_congruent: other nodes of the same hypermodule sharing at least
        # one projection module with this node.
        mod_sets = [set(m) for _, m in modules]
        rows = []
        for nid in tiered:
            hid = node_hm.get(nid)
            n_cong = 0
            if hid is not None:
                partners = set()
                for ms in mod_sets:
                    if nid in ms:
                        partners |= (ms & set(hms[hid]))
                partners.discard(nid)
                n_cong = len(partners)
            rows.append({"node": nid, "tier": tier[nid],
                         "hypermodule_id": hid, "n_congruent": n_cong})
        rows.sort(key=lambda r: (r["hypermodule_id"] is None,
                                 r["hypermodule_id"]
                                 if r["hypermodule_id"] is not None else -1,
                                 r["node"]))
        score = (sum(1 for r in rows if r["hypermodule_id"] is not None)
                 / len(tiered)) if tiered else 0.0
        return {"rows": rows, "hypermodularity": score,
                "n_hypermodules": len(hms), "n_untyped": n_untyped,
                "note": note}

    if n_wired == 0:
        return _result([], "no_coupling")
    if n_wired == 1:
        return _result([], "single_projection")

    # Module graph: size-aware hinge linking.
    mg = nx.Graph()
    mg.add_nodes_from(range(len(modules)))
    for i in range(len(modules)):
        for j in range(i + 1, len(modules)):
            pi, mi = modules[i]
            pj, mj = modules[j]
            if pi == pj:
                continue
            h = hinge_of[(min(pi, pj), max(pi, pj))]
            cap = min(sum(1 for n in mi if tier[n] == h),
                      sum(1 for n in mj if tier[n] == h))
            need = min(2, cap)
            if need >= 1 and len(mi & mj) >= need:
                mg.add_edge(i, j)

    candidates = []
    for comp in nx.connected_components(mg):
        if len(comp) < 2:
            continue        # a single bipartite module is not a hypermodule
        candidates.append(set().union(*(modules[i][1] for i in comp)))

    # Merge candidates sharing any node, to a fixed point -> a partition.
    merged = True
    while merged:
        merged = False
        for i in range(len(candidates)):
            for j in range(i + 1, len(candidates)):
                if candidates[i] & candidates[j]:
                    candidates[i] |= candidates[j]
                    del candidates[j]
                    merged = True
                    break
            if merged:
                break

    hms = sorted((sorted(c) for c in candidates))
    return _result(hms, "" if hms else "no_congruence")


def _axis_sums(isa: IsaData) -> tuple[dict[str, float], dict[str, float], dict[tuple[str, str], float]]:
    """Per-node Σ edge weights: (influence, dependence, weight_by_pair).
    Parallel (source,target) edges deduplicated (last-wins); self-loops and
    dangling refs skipped. Shared by influence_dependence and influence_skew."""
    influence = {el.id: 0.0 for el in isa.elements}
    dependence = {el.id: 0.0 for el in isa.elements}
    ids = set(influence)
    weight_by_pair: dict[tuple[str, str], float] = {}
    for c in isa.connections:
        if c.source == c.target or c.source not in ids or c.target not in ids:
            continue
        weight_by_pair[(c.source, c.target)] = _edge_weight(c)
    for (src, tgt), w in weight_by_pair.items():
        influence[src] += w
        dependence[tgt] += w
    return influence, dependence, weight_by_pair


def axis_threshold(values: list[float], split: str) -> float:
    """Cross-hair statistic for one quadrant axis. 'median' -> median (robust to
    a hub); anything else -> arithmetic mean. Used by BOTH influence_dependence
    (classification) and the quadrant plot (cross-hair lines) so they agree.
    Assumes a non-empty list (callers guard the empty-graph case first)."""
    import statistics
    return statistics.median(values) if split == "median" else statistics.mean(values)


def influence_dependence(isa: IsaData, *, split: str = "mean") -> dict[str, dict]:
    """Vester influence × dependence per node — weighted, sign-agnostic.

    influence  = Σ _edge_weight over a node's outgoing edges (to OTHERS)
    dependence = Σ _edge_weight over a node's incoming edges (from OTHERS)
    quadrant   = active | critical | reactive | buffering, split at the mean
                 (default) or median of each axis (>= threshold = high side);
                 or 'undetermined' when the system has no structural
                 differentiation. `split` ('mean'|'median') only changes the
                 classification cross-hair, never the degeneracy guard.

    Parallel (source, target) edges are deduplicated (last-wins); self-loops are
    skipped. Returns {} for an empty graph; never raises.
    """
    elements = isa.elements
    if not elements:
        return {}

    influence, dependence, weight_by_pair = _axis_sums(isa)
    n = len(elements)

    # Degeneracy guard: ALWAYS about the mean (split-independent by design).
    mean_inf = sum(influence.values()) / n
    mean_dep = sum(dependence.values()) / n

    def _variance(values: dict[str, float], mean: float) -> float:
        return sum((v - mean) ** 2 for v in values.values()) / n

    if not weight_by_pair or (
        _variance(influence, mean_inf) < 1e-12
        and _variance(dependence, mean_dep) < 1e-12
    ):
        return {
            el.id: {"influence": influence[el.id], "dependence": dependence[el.id],
                    "quadrant": "undetermined"}
            for el in elements
        }

    # Classification cross-hair follows the chosen split.
    thr_inf = axis_threshold(list(influence.values()), split)
    thr_dep = axis_threshold(list(dependence.values()), split)

    out: dict[str, dict] = {}
    for el in elements:
        i, d = influence[el.id], dependence[el.id]
        hi_i, hi_d = i >= thr_inf, d >= thr_dep
        if hi_i and not hi_d:
            quadrant = "active"
        elif hi_i and hi_d:
            quadrant = "critical"
        elif hi_d:
            quadrant = "reactive"
        else:
            quadrant = "buffering"
        out[el.id] = {"influence": i, "dependence": d, "quadrant": quadrant}
    return out


def influence_skew(isa: IsaData, *, k: float = 3.0) -> bool:
    """True when the influence distribution is hub-skewed: max(v) > k * median(v)
    over the non-zero influence values. False when <2 non-zero values. Pure."""
    import statistics
    influence, _, _ = _axis_sums(isa)
    nz = [v for v in influence.values() if v > 0]
    if len(nz) < 2:
        return False
    return max(nz) > k * statistics.median(nz)


def top_n_by_metric(
    isa: IsaData,
    metric: str,
    *,
    n: int = 10,
) -> list[dict]:
    """Return the top-N nodes by `metric`, annotated with element label/type.
    Each row: {rank, id, label, type, value}.
    """
    if metric not in CENTRALITY_METRICS:
        raise ValueError(f"unknown metric {metric!r}; expected one of {CENTRALITY_METRICS}")

    scores = centrality_metrics(isa)[metric]
    by_id = {el.id: el for el in isa.elements}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:n]
    out: list[dict] = []
    for rank, (nid, value) in enumerate(ranked, start=1):
        el = by_id.get(nid)
        out.append({
            "rank": rank,
            "id": nid,
            "label": el.label if el else nid,
            "type":  el.type  if el else "",
            "value": round(float(value), 4),
        })
    return out


# ---------------------------------------------------------------------------
# Network simplification — port of functions/network_analysis.R helpers used
# by modules/analysis_simplify.R. Two reduction modes:
#   - by minimum strength label (drop weak edges below a category)
#   - by top-N edge weight (rank by strength × confidence, keep top-N)
# Both also drop now-isolated nodes by default so the simplified graph is
# the connected core, not a sea of orphans.
# ---------------------------------------------------------------------------

_STRENGTH_RANK: dict[str, int] = {"weak": 1, "medium": 2, "strong": 3}
_RANK_TO_STRENGTH: dict[int, str] = {1: "weak", 2: "medium", 3: "strong"}


def _signed_ratings(connection) -> list:
    """The connection's ratings whose polarity is '+' or '-'. Any other rating
    (None, unknown text) says nothing about the sign (#41)."""
    return [r for r in connection.ratings if r.polarity in ("+", "-")]


def recompute_consensus(connection):
    """Return a copy of `connection` with scalar strength/confidence/polarity/
    delay rewritten as the consensus of its `ratings`. No-op (equivalent copy)
    when there are no ratings. The SOLE writer of the consensus scalars.

    confidence = mean rounded, clamped [1,5]; strength = confidence-weighted
    mean of ranks (plain mean if total weight 0); delay = mode (ties by first
    occurrence). polarity = majority of the ratings whose polarity is '+' or
    '-' (a rating without a sign casts no vote); a tie in the count is broken
    by the summed `_rating_weight` per sign; only an exact tie in both (which
    includes no signed rating at all) keeps the stored `connection.polarity`."""
    ratings = connection.ratings
    if not ratings:
        return replace(connection)

    confs = [_coerce_confidence(r.confidence) for r in ratings]
    confidence = max(1, min(5, round(sum(confs) / len(confs))))

    ranks = [_STRENGTH_RANK.get(r.strength, 2) for r in ratings]
    wsum = sum(confs)
    avg = (sum(rk * c for rk, c in zip(ranks, confs)) / wsum) if wsum > 0 \
        else (sum(ranks) / len(ranks))
    strength = _RANK_TO_STRENGTH[max(1, min(3, round(avg)))]

    signed = _signed_ratings(connection)
    plus = [r for r in signed if r.polarity == "+"]
    minus = [r for r in signed if r.polarity == "-"]
    if len(plus) != len(minus):
        polarity = "+" if len(plus) > len(minus) else "-"
    else:
        # Weights are k/5 floats; compare in fifths so equal sums tie exactly.
        w_plus = round(5 * sum(_rating_weight(r) for r in plus))
        w_minus = round(5 * sum(_rating_weight(r) for r in minus))
        if w_plus != w_minus:
            polarity = "+" if w_plus > w_minus else "-"
        else:
            polarity = connection.polarity

    counts = Counter(r.delay for r in ratings)
    top = max(counts.values())
    delay = next(r.delay for r in ratings if counts[r.delay] == top)

    return replace(connection, strength=strength, confidence=confidence,
                   polarity=polarity, delay=delay)


def connection_disagreement(connection) -> dict:
    """Per-connection rater divergence (pure; computed on demand, not stored).

    polarity_contested: the ratings with a '+' or '-' are not unanimous (a
    rating without a sign does not disagree; False for <2 ratings).
    strength_spread / confidence_spread: max-min over rating ranks / confidences
    of ALL ratings (0.0 for <2 ratings)."""
    ratings = connection.ratings
    if len(ratings) < 2:
        return {"polarity_contested": False, "strength_spread": 0.0,
                "confidence_spread": 0.0}
    ranks = [_STRENGTH_RANK.get(r.strength, 2) for r in ratings]
    confs = [_coerce_confidence(r.confidence) for r in ratings]
    return {
        "polarity_contested": len({r.polarity for r in _signed_ratings(connection)}) > 1,
        "strength_spread": float(max(ranks) - min(ranks)),
        "confidence_spread": float(max(confs) - min(confs)),
    }


def disagreement_cell(d: dict, *, contested_label: str) -> str:
    """Column cell text for a connection's disagreement, from a
    connection_disagreement() result + a pre-translated contested label. Pure
    (no t() inside) so every branch — including the spread numbers — is
    unit-testable directly."""
    if d["polarity_contested"]:
        return f"⚠ {contested_label}"
    if d["strength_spread"] > 0 or d["confidence_spread"] > 0:
        return f"~ {d['strength_spread']:.0f}/{d['confidence_spread']:.0f}"
    return "—"


def displayed_pairs(connections, *, contested_only: bool, bayesian: bool = False):
    """Pure core of the C3 index contract: (true_idx, connection) pairs — all
    connections when not contested_only, else only contested ones. true_idx
    is always the position in `connections`, so a contested row keeps its
    true full-list index after filtering (the lookup the UI persists by).
    `bayesian` switches the contested criterion from 'raters not unanimous'
    to 'raters not unanimous AND the posterior credible interval straddles
    0.5' (bayesian_contested) — a lone dissenter among many is discounted."""
    pairs = list(enumerate(connections))
    if not contested_only:
        return pairs
    if bayesian:
        return [(i, c) for i, c in pairs if bayesian_contested(c)]
    return [(i, c) for i, c in pairs
            if connection_disagreement(c)["polarity_contested"]]


def upsert_rating(connection, rating):
    """Return a copy of `connection` with `rating` replacing any existing entry
    by the same rater_id (else appended), consensus recomputed. Pure."""
    kept = [r for r in connection.ratings if r.rater_id != rating.rater_id]
    return recompute_consensus(replace(connection, ratings=[*kept, rating]))


def remove_rating(connection, rater_id: str):
    """Return a copy of `connection` with `rater_id`'s rating dropped, consensus
    recomputed (no-op when no ratings remain). Pure."""
    kept = [r for r in connection.ratings if r.rater_id != rater_id]
    return recompute_consensus(replace(connection, ratings=kept))


_STRENGTH_ORDER: tuple[str, ...] = ("weak", "medium", "strong")


def _rating_weight(rating) -> float:
    """Pseudo-count contributed by one rating: confidence/5, confidence
    clamped to [1, 5]. A confidence-5 rater is one full observation; a
    confidence-1 rater is a fifth of one."""
    return _coerce_confidence(rating.confidence) / 5.0


def _polarity_counts(connection, *, prior: tuple[float, float] = (1.0, 1.0)) -> tuple[float, float]:
    """Weighted Beta(alpha, beta) counts for P(polarity == '+') over
    `connection.ratings`: alpha = prior[0] + Σ w_i·[r_i == '+'],
    beta = prior[1] + Σ w_i·[r_i == '-'], w_i = _rating_weight. A rating
    without a sign adds to neither. No signed ratings -> the prior unchanged,
    which is no evidence for either sign: callers that need a sign must then
    use the stored one. Pure; never reads the stored consensus scalars."""
    a, b = float(prior[0]), float(prior[1])
    for r in _signed_ratings(connection):
        w = _rating_weight(r)
        if r.polarity == "+":
            a += w
        else:
            b += w
    return a, b


def polarity_posterior(connection, *, prior: tuple[float, float] = (1.0, 1.0)) -> dict:
    """Beta posterior for P(polarity == '+') over `connection.ratings`.

    alpha = prior[0] + Σ w_i·[r_i == '+'], beta = prior[1] + Σ w_i·[r_i == '-'],
    w_i = _rating_weight. Returns p_plus (posterior mean), a 95% equal-tailed
    credible interval, the parameters and `n`, the number of ratings with a
    '+' or '-' (others say nothing about the sign). No signed ratings -> the
    prior. Pure; never reads the stored consensus scalars."""
    from scipy.stats import beta as _beta

    a, b = _polarity_counts(connection, prior=prior)
    return {
        "p_plus": a / (a + b),
        "ci_low": float(_beta.ppf(0.025, a, b)),
        "ci_high": float(_beta.ppf(0.975, a, b)),
        "alpha": a, "beta": b, "n": len(_signed_ratings(connection)),
    }


def strength_posterior(connection, *,
                       prior: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> dict:
    """Dirichlet posterior over (weak, medium, strong).

    alpha_k = prior_k + Σ w_i·[strength_i == k]. `map` is the label with the
    largest posterior mean; ties go to the lowest rank (weak < medium <
    strong) so the result is deterministic. Pure."""
    alpha = [float(x) for x in prior]
    for r in connection.ratings:
        k = _STRENGTH_RANK.get(r.strength, 2) - 1
        alpha[k] += _rating_weight(r)
    total = sum(alpha)
    mean = {lab: alpha[i] / total for i, lab in enumerate(_STRENGTH_ORDER)}
    best = max(range(3), key=lambda i: (alpha[i], -i))
    return {"mean": mean, "map": _STRENGTH_ORDER[best],
            "alpha": tuple(alpha), "n": len(connection.ratings)}


def bayesian_consensus(connection):
    """Copy of `connection` whose polarity/strength/confidence are posterior
    values: polarity '+' iff p_plus >= 0.5; strength = Dirichlet MAP;
    confidence = round(1 + 4·(1 - width)) clamped to [1, 5], width being the
    polarity credible-interval width (narrow -> confident). delay is kept.
    With ratings but none signed, polarity and confidence are kept too: only
    the strength is rated. No ratings -> equivalent copy. NEVER the writer of
    stored scalars — recompute_consensus keeps that role; this is
    display/analysis-only."""
    if not connection.ratings:
        return replace(connection)
    strength = strength_posterior(connection)["map"]
    if not _signed_ratings(connection):
        return replace(connection, strength=strength)
    pol = polarity_posterior(connection)
    width = pol["ci_high"] - pol["ci_low"]
    confidence = max(1, min(5, round(1 + 4 * (1 - width))))
    return replace(connection,
                   polarity="+" if pol["p_plus"] >= 0.5 else "-",
                   strength=strength,
                   confidence=confidence)


def bayesian_contested(connection, *, band: tuple[float, float] = (0.2, 0.8)) -> bool:
    """True when the raters who gave a sign are NOT unanimous, AND the
    95% credible interval for P(+) straddles 0.5 — a disagreement the
    posterior cannot resolve. Unanimity short-circuits to False whatever n:
    with the flat Beta(1,1) prior, 2–4 unanimous confidence-5 raters still
    straddle 0.5, and that is 'sign not yet established', not a dispute.
    `band` is reserved for a future width criterion and is not read today."""
    if len({r.polarity for r in _signed_ratings(connection)}) < 2:
        return False
    pol = polarity_posterior(connection)
    return pol["ci_low"] < 0.5 < pol["ci_high"]


def _perturb_prob(confidence: int, base: float) -> float:
    """Per-draw drop/flip probability for one edge: base*(5-conf)/4.

    confidence 5 -> 0 (certain edge never perturbed); confidence 1 -> base.
    Confidence goes through _coerce_confidence (clamped to [1, 5]; None or
    text that is not a number counts as 3)."""
    c = _coerce_confidence(confidence)
    return base * (5 - c) / 4.0


def _flip_prob(c, base: float, flip_mode: str) -> float:
    """Per-draw sign-flip probability for one edge.

    'confidence': the D2D heuristic _perturb_prob(confidence, base).
    'posterior': probability the STORED sign is wrong under the rater
    posterior — 1 - p_plus when the stored polarity is '+', p_plus when it
    is '-'. The stored sign comes from recompute_consensus (majority by
    count, confidence only breaking a tie) or straight from a file, so it can disagree with
    the confidence-weighted posterior mode; such an edge then flips more
    often than not, which is the point. Edges with no signed rating fall back
    to the confidence heuristic so a partially rated model still behaves."""
    if flip_mode == "posterior" and _signed_ratings(c):
        a, b = _polarity_counts(c)
        p = a / (a + b)
        return (1.0 - p) if c.polarity == "+" else p
    return _perturb_prob(c.confidence, base)


def _perturbed_connections(isa: IsaData, base: float, rng,
                           flip_mode: str = "confidence") -> list[Connection]:
    """One Monte Carlo draw of structural uncertainty.

    Each connection independently: drops out with _perturb_prob (omitted from
    the result), or — if kept — flips polarity with _flip_prob(flip_mode).
    Pure: `isa` is never mutated; returns a fresh connection list."""
    out: list[Connection] = []
    for c in isa.connections:
        p_drop = _perturb_prob(c.confidence, base)
        if rng.random() < p_drop:
            continue  # dropped
        if rng.random() < _flip_prob(c, base, flip_mode):
            flipped = "-" if c.polarity == "+" else "+"
            out.append(replace(c, polarity=flipped))
        else:
            out.append(c)
    return out


def _edge_weight(c) -> float:
    """Composite weight = strength rank × confidence. R uses the same
    multiplicative model in functions/network_analysis.R::edge_weight."""
    s = _STRENGTH_RANK.get(c.strength, 2)
    conf = _coerce_confidence(c.confidence)
    return float(s * conf)


def simplify_by_strength(
    isa: IsaData,
    *,
    min_strength: str = "medium",
    drop_isolated: bool = True,
) -> IsaData:
    """Drop edges weaker than `min_strength`. With `drop_isolated=True`,
    nodes with no surviving edges are also dropped — the result is the
    connected core, not a clutter of orphans.
    """
    threshold = _STRENGTH_RANK.get(min_strength, 2)
    kept = [
        c for c in isa.connections
        if _STRENGTH_RANK.get(c.strength, 2) >= threshold
    ]
    if not drop_isolated:
        return IsaData(elements=isa.elements, connections=kept)
    referenced = {c.source for c in kept} | {c.target for c in kept}
    return IsaData(
        elements=[el for el in isa.elements if el.id in referenced],
        connections=kept,
    )


def simplify_top_n_edges(
    isa: IsaData,
    *,
    keep_top_n: int,
    drop_isolated: bool = True,
) -> IsaData:
    """Keep only the top-N edges by composite weight (strength × confidence).
    Mirrors R analysis_simplify's "keep strongest N" reduction."""
    ranked = sorted(isa.connections, key=_edge_weight, reverse=True)[:keep_top_n]
    if not drop_isolated:
        return IsaData(elements=isa.elements, connections=ranked)
    referenced = {c.source for c in ranked} | {c.target for c in ranked}
    return IsaData(
        elements=[el for el in isa.elements if el.id in referenced],
        connections=ranked,
    )


def remove_nodes(isa: IsaData, node_ids: list[str]) -> IsaData:
    """Return a new IsaData with the given node ids and any incident
    connections dropped. Same hygiene as the data-entry cascade-delete:
    no dangling references survive.
    """
    drop = set(node_ids)
    return IsaData(
        elements=[el for el in isa.elements if el.id not in drop],
        connections=[c for c in isa.connections
                     if c.source not in drop and c.target not in drop],
    )


def intervention_impact(
    isa: IsaData,
    node_ids: list[str],
    *,
    metric: str = "pagerank",
) -> dict[str, dict[str, float]]:
    """Compute the "before" and "after" centrality of every remaining
    node when `node_ids` are removed. Mirrors the R analysis_intervention
    module's "node ablation" scenario.

    Returns a dict shaped like:
        {node_id: {"before": x, "after": y, "delta": y - x}}

    Removed nodes themselves don't appear in the result. Nodes whose
    connections didn't go through any removed node typically have small
    deltas; nodes downstream of an ablated node show the biggest swings.
    """
    if metric not in CENTRALITY_METRICS:
        raise ValueError(f"unknown metric {metric!r}")
    before = centrality_metrics(isa)[metric]
    reduced = remove_nodes(isa, node_ids)
    after = centrality_metrics(reduced)[metric]
    out: dict[str, dict[str, float]] = {}
    for nid, before_v in before.items():
        if nid in node_ids:
            continue
        after_v = after.get(nid, 0.0)
        out[nid] = {
            "before": float(before_v),
            "after": float(after_v),
            "delta": float(after_v - before_v),
        }
    return out


def delay_edge_kwargs(c) -> dict:
    """vis.js edge kwargs encoding a connection's delay as a dashed line + a
    delay tooltip. Spread into add_edge(...) at every full-graph edge builder
    (CLD, Leverage, Metrics, Simplify, Intervention) so the delay cue is one
    definition, identical across views. `dashes` is an orthogonal channel — it
    composes with the width/opacity cues some of those views overload."""
    from .constants import normalize_delay
    delay = normalize_delay(c.delay)
    return {"title": f"{c.polarity} · {delay}", "dashes": delay != "immediate"}


def uncertainty_scores(
    isa: IsaData,
    *,
    cycles: list[list[str]] | None = None,
    n_samples: int = 500,
    seed: int | None = 0,
    base: float = 0.5,
    max_length: int = 6,
    max_loops: int = LOOP_ENUMERATION_CAP,
    contested_band: tuple[float, float] = (0.2, 0.8),
    flip_mode: str = "confidence",
) -> dict:
    """Monte-Carlo leverage & loop uncertainty under edge drop + sign-flip.

    Each of `n_samples` draws perturbs the graph via `_perturbed_connections`
    (drop and/or flip per edge, probability decreasing in confidence), then
    recomputes leverage and checks each baseline loop's survival + polarity.

    Returns per-node leverage {mean, ci_low, ci_high, std} (95% percentile CI)
    and per-baseline-loop existence/polarity probabilities with a `contested`
    flag (polarity probability inside `contested_band`). With every edge at
    confidence 5 (or base=0) the result collapses to the point estimate.
    flip_mode='posterior' flips by rater posterior (see _flip_prob).

    The same seed gives the same draws, and so the same result up to rounding
    in the last digits (the eigenvector solver starts from a random vector).
    `seed=None` draws at random.

    The eigenvector term of the leverage score cannot be computed for every
    graph (typically one without feedback). `leverage_has_eigenvector` says
    whether the model itself has it, `leverage_draws_without_eigenvector` in
    how many draws it could not be computed. If the model lacks the term, no
    draw uses it. If the model has it, a draw without it counts the term as 0
    and stays in the intervals: such draws are mostly those that broke the
    feedback, and leaving them out would report a fragile model as certain.

    Loop ids follow `_numbered_cycles`, as in `classify_loops`.
    """
    import numpy as np

    if flip_mode not in ("confidence", "posterior"):
        raise ValueError(f"flip_mode must be 'confidence' or 'posterior', got {flip_mode!r}")

    node_ids = [el.id for el in isa.elements]
    if not node_ids:
        return {"n_samples": n_samples, "leverage": {}, "loops": [],
                "leverage_has_eigenvector": True,
                "leverage_draws_without_eigenvector": 0}

    if cycles is None:
        cycles = feedback_loops(isa, max_length=max_length, max_loops=max_loops)
    cycles = _numbered_cycles(cycles)
    has_eigenvector = _centrality_with_status(isa)[1]
    draws_without = 0

    rng = np.random.default_rng(seed)
    lev_samples: dict[str, list[float]] = {nid: [] for nid in node_ids}
    survived = [0] * len(cycles)
    reinforcing = [0] * len(cycles)

    for _ in range(n_samples):
        pert = IsaData(
            elements=isa.elements,
            connections=_perturbed_connections(isa, base, rng, flip_mode=flip_mode),
        )
        metrics, draw_has_eigenvector = _centrality_with_status(pert)
        draws_without += not draw_has_eigenvector
        lev = _leverage_from_metrics(metrics, eigenvector=has_eigenvector)
        for nid in node_ids:
            lev_samples[nid].append(lev.get(nid, 0.0))
        present = {(c.source, c.target) for c in pert.connections}
        for i, cyc in enumerate(cycles):
            n = len(cyc)
            if all((cyc[k], cyc[(k + 1) % n]) in present for k in range(n)):
                survived[i] += 1
                if loop_polarity(cyc, pert) == "Reinforcing":
                    reinforcing[i] += 1

    leverage_out: dict[str, dict] = {}
    for nid in node_ids:
        arr = np.asarray(lev_samples[nid], dtype=float)
        leverage_out[nid] = {
            "mean": float(arr.mean()),
            "ci_low": float(np.percentile(arr, 2.5)),
            "ci_high": float(np.percentile(arr, 97.5)),
            "std": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
        }

    label_by_id = {el.id: el.label for el in isa.elements}
    lo, hi = contested_band
    loops_out: list[dict] = []
    for i, cyc in enumerate(cycles):
        exist_p = survived[i] / n_samples
        if survived[i] > 0:
            rein_p = reinforcing[i] / survived[i]
            bal_p = 1.0 - rein_p
            contested = lo <= rein_p <= hi
        else:
            rein_p = bal_p = 0.0
            contested = False
        loops_out.append({
            "id": f"L{i + 1:03d}",
            "nodes": cyc,
            "path": " → ".join(label_by_id.get(x, x) for x in cyc)
            + f" → {label_by_id.get(cyc[0], cyc[0])}",
            "existence_prob": exist_p,
            "reinforcing_prob": rein_p,
            "balancing_prob": bal_p,
            "contested": contested,
        })

    return {"n_samples": n_samples, "leverage": leverage_out, "loops": loops_out,
            "leverage_has_eigenvector": has_eigenvector,
            "leverage_draws_without_eigenvector": draws_without}


def classify_loops(cycles: list[list[str]], isa: IsaData) -> list[dict]:
    """Annotate each cycle with id, length, type, delayed, behavior, and a
    human-readable path.

    Rows come in id order, whatever the order of `cycles`, and each path starts
    at its lexicographically-least node id (see `_numbered_cycles`)."""
    label_by_id = {el.id: el.label for el in isa.elements}
    out: list[dict] = []
    for idx, cycle in enumerate(_numbered_cycles(cycles), start=1):
        loop_type = loop_polarity(cycle, isa)
        delayed = loop_has_delay(cycle, isa)
        if loop_type == "Balancing" and delayed:
            behavior = "oscillating"
        elif loop_type == "Balancing":
            behavior = "balancing"
        else:                       # Reinforcing (and any unexpected value)
            behavior = "reinforcing"
        out.append({
            "id": f"L{idx:03d}",
            "length": len(cycle),
            "type": loop_type,
            "delayed": delayed,
            "behavior": behavior,
            "nodes": cycle,
            "path": " → ".join(label_by_id.get(n, n) for n in cycle)
            + f" → {label_by_id.get(cycle[0], cycle[0])}",
        })
    return out
