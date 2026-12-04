"""Food-web structure, trophic levels and feeding-link suggestions.

Pure functions over an `IsaData`; no app imports. Members are Marine Processes
& Functioning (MPF) elements ticked `food_web`; a `Connection.feeding` mark
counts only when both ends are members.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from collections.abc import Set as AbstractSet

import networkx as nx
import numpy as np

from sespy.data_structure import Connection, IsaData

MPF = "Marine Processes & Functioning"

_WEIGHT = {"weak": 1, "medium": 2, "strong": 3}


def members(isa: IsaData) -> list[str]:
    """Ids of MPF elements with `food_web` set, in model order."""
    return [e.id for e in isa.elements if e.type == MPF and e.food_web]


def non_living_members(isa: IsaData) -> set[str]:
    """Ids of members marked `non_living` (e.g. detritus)."""
    by_id = {e.id: e for e in isa.elements}
    return {m for m in members(isa) if by_id[m].non_living}


def feeding_pairs(isa: IsaData) -> dict[tuple[str, str], int]:
    """`(prey, predator) -> weight` (1/2/3) over counted marks, de-duplicated.

    A pair marked on several connections (e.g. both link directions) takes the
    largest weight. Self-pairs (cannibalism) are kept here. `trophic_levels`
    counts a self-pair's weight in the predator's diet normalisation; `roles`,
    the keystone index, TI and impact ignore them (see `_non_self_pairs`), as
    does `has_web` in `food_web_summary`.
    """
    member_set = set(members(isa))
    pairs: dict[tuple[str, str], int] = {}
    for c in isa.connections:
        if not c.feeding or c.source not in member_set or c.target not in member_set:
            continue
        if c.feeding == "target_eats_source":
            pair = (c.source, c.target)
        elif c.feeding == "source_eats_target":
            pair = (c.target, c.source)
        else:
            continue
        w = _WEIGHT.get(c.strength, _WEIGHT["medium"])
        pairs[pair] = max(pairs.get(pair, 0), w)
    return pairs


def _non_self_pairs(isa: IsaData) -> dict[tuple[str, str], int]:
    # Self-pairs (prey == predator) are ignored by roles, K, TI and impact.
    return {p: w for p, w in feeding_pairs(isa).items() if p[0] != p[1]}


def trophic_levels(isa: IsaData) -> dict[str, float | None]:
    """Prey-averaged trophic level of every member (None when not placed).

    Basal members (placed, no prey) are level 1; members reachable from a basal
    member along prey -> predator solve TL = 1 + W.TL with diet weights
    normalised per predator over placed prey; all others are None. A prey that
    is not placed (e.g. in an unreached loop) is dropped from the diet, so the
    remaining placed prey are renormalised; `food_web.note_unreached` counts the
    members left without a level. A self-pair (cannibalism) keeps its weight in
    the predator's normalisation (the diagonal of the system); a member whose
    only prey is itself has no prey for placement (basal if it has predators,
    else unplaced) and its self-weight does not enter.
    """
    mem = members(isa)
    all_pairs = feeding_pairs(isa)
    pairs = _non_self_pairs(isa)
    self_w = {p: w for (p, q), w in all_pairs.items() if p == q}
    prey_of: dict[str, dict[str, int]] = {m: {} for m in mem}
    preds_of: dict[str, list[str]] = {m: [] for m in mem}
    for (prey, pred), w in pairs.items():
        prey_of[pred][prey] = w
        preds_of[prey].append(pred)
    touched = {m for m in mem if prey_of[m] or preds_of[m]}
    basal = [m for m in mem if m in touched and not prey_of[m]]

    placed = set(basal)
    stack = list(basal)
    while stack:
        for pred in preds_of[stack.pop()]:
            if pred not in placed:
                placed.add(pred)
                stack.append(pred)

    levels: dict[str, float | None] = {m: None for m in mem}
    for m in basal:
        levels[m] = 1.0
    solve = [m for m in mem if m in placed and prey_of[m]]
    if solve:
        idx = {m: i for i, m in enumerate(solve)}
        a = np.eye(len(solve))
        b = np.ones(len(solve))
        for m in solve:
            diet = {p: w for p, w in prey_of[m].items() if p in placed}
            total = sum(diet.values()) + self_w.get(m, 0)
            a[idx[m], idx[m]] -= self_w.get(m, 0) / total
            for p, w in diet.items():
                if p in idx:
                    a[idx[m], idx[p]] -= w / total
                else:
                    b[idx[m]] += w / total  # basal prey, level 1
        for m, v in zip(solve, np.linalg.solve(a, b)):
            levels[m] = float(v)
    return levels


def roles(isa: IsaData) -> dict[str, str]:
    """`"unplaced"` (no counted pair), `"basal"` (predators, no prey), else `"consumer"`."""
    pairs = _non_self_pairs(isa)
    has_prey = {pred for _, pred in pairs}
    has_pred = {prey for prey, _ in pairs}
    out: dict[str, str] = {}
    for m in members(isa):
        if m not in has_prey and m not in has_pred:
            out[m] = "unplaced"
        elif m not in has_prey:
            out[m] = "basal"
        else:
            out[m] = "consumer"
    return out


def suggest_feeding_links(isa: IsaData) -> list[dict]:
    """Opposite-sign two-way MPF pairs that carry no feeding mark yet.

    For a "+" link A->B with a "-" link B->A, the source of the "-" link (B)
    eats the source of the "+" link (A); mark the "+" link
    `target_eats_source`. Non-member MPF pairs are included.
    """
    mpf = {e.id for e in isa.elements if e.type == MPF}
    marked = {frozenset((c.source, c.target)) for c in isa.connections if c.feeding}
    plus: dict[tuple[str, str], bool] = {}
    minus: set[tuple[str, str]] = set()
    for c in isa.connections:
        if c.source == c.target or c.source not in mpf or c.target not in mpf:
            continue
        if c.polarity == "+":
            plus[(c.source, c.target)] = True
        elif c.polarity == "-":
            minus.add((c.source, c.target))
    out: list[dict] = []
    for a, b in plus:
        if {(a, b), (b, a)} <= minus and (b, a) in plus:
            continue  # "+" and "-" both ways: ambiguous, no suggestion
        if (b, a) in minus and frozenset((a, b)) not in marked:
            out.append({"prey": a, "predator": b, "source": a, "target": b})
    return out


def _remove_loops(pairs: dict[tuple[str, str], int]) -> tuple[dict[tuple[str, str], int], int]:
    """Drop loop-closing pairs until the graph is acyclic.

    Repeatedly finds a cycle and removes the pair that sorts last by
    `(prey_id, predator_id)`; returns the acyclic pairs and the removal count.
    The graph is built from the sorted pairs, so the cycle found does not
    depend on the order the user marked the connections.
    """
    kept = dict(pairs)
    removed = 0
    while True:
        g = nx.DiGraph(sorted(kept))
        try:
            cycle = nx.find_cycle(g)
        except nx.NetworkXNoCycle:
            return kept, removed
        del kept[max((u, v) for u, v in cycle)]
        removed += 1


def keystone_index(isa: IsaData) -> tuple[dict[str, dict[str, float]], int]:
    """Keystone index K (Jordan, Takacs-Santa & Molnar 1999) per member.

    K_bu(x) = sum over predators c of (1 + K_bu(c)) / d_c (d_c = prey of c);
    K_td(x) = sum over prey e of (1 + K_td(e)) / f_e (f_e = predators of e);
    K = K_bu + K_td; K_dir sums 1/d_c and 1/f_e directly; K_indir = K - K_dir.
    Self-pairs are ignored; loop-closing pairs are removed deterministically
    first. Returns the per-member values and the number of pairs removed.
    """
    mem = members(isa)
    pairs, removed = _remove_loops(_non_self_pairs(isa))
    prey_of: dict[str, list[str]] = {m: [] for m in mem}
    preds_of: dict[str, list[str]] = {m: [] for m in mem}
    for prey, pred in pairs:
        prey_of[pred].append(prey)
        preds_of[prey].append(pred)

    k_bu: dict[str, float] = {}
    k_td: dict[str, float] = {}

    def bu(x: str) -> float:
        if x not in k_bu:
            k_bu[x] = sum((1 + bu(c)) / len(prey_of[c]) for c in preds_of[x])
        return k_bu[x]

    def td(x: str) -> float:
        if x not in k_td:
            k_td[x] = sum((1 + td(e)) / len(preds_of[e]) for e in prey_of[x])
        return k_td[x]

    out: dict[str, dict[str, float]] = {}
    for m in mem:
        direct = (sum(1 / len(prey_of[c]) for c in preds_of[m])
                  + sum(1 / len(preds_of[e]) for e in prey_of[m]))
        k = bu(m) + td(m)
        out[m] = {"K": k, "K_bu": bu(m), "K_td": td(m),
                  "K_dir": direct, "K_indir": k - direct}
    return out, removed


def topological_importance(isa: IsaData, n: int = 3) -> dict[str, float]:
    """Topological importance TI^n (Jordan, Liu & van Veen 2003) per member.

    Undirected feeding graph; A1[i][j] = 1/deg(j) for neighbours;
    TI^n_i = (1/n) * sum over m = 1..n of the row sum of A1^m.
    """
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    mem = members(isa)
    idx = {m: i for i, m in enumerate(mem)}
    adj = np.zeros((len(mem), len(mem)))
    for prey, pred in _non_self_pairs(isa):
        adj[idx[prey], idx[pred]] = adj[idx[pred], idx[prey]] = 1.0
    deg = adj.sum(axis=0)
    a1 = np.divide(adj, deg, out=np.zeros_like(adj), where=deg > 0)
    total = np.zeros(len(mem))
    power = np.eye(len(mem))
    for _ in range(n):
        power = power @ a1
        total += power.sum(axis=1)
    return {m: float(total[idx[m]] / n) for m in mem}


_STRENGTH = {1: "weak", 2: "medium", 3: "strong"}


def impact(isa: IsaData) -> dict[str, tuple[float, float]]:
    """`(expected members reached, negative share)` per member.

    Runs `signed_propagation` on the derived trophic graph, built per directed
    edge by net signed weight: each counted non-self pair (prey, predator, w)
    adds +w to the edge prey -> predator and -w to predator -> prey; the sums
    are taken per directed edge, the sign of the sum is the polarity, |sum|
    clamped to 1..3 is the strength (weak/medium/strong) and a zero sum drops
    the edge. So mutual predation nets out instead of one direction
    overwriting the other. Edges are emitted in sorted (source, target) order
    so the result does not depend on how the user marked them.

    Non-living members are never counted as reached: their rows are dropped
    before both the reach sum and the negative-share count. They stay in the
    propagation graph and keep their own entry as sources.
    """
    from sespy.dynamics import signed_propagation

    mem = members(isa)
    conns: list[Connection] = []
    net: dict[tuple[str, str], int] = {}
    for (prey, pred), w in _non_self_pairs(isa).items():
        net[(prey, pred)] = net.get((prey, pred), 0) + w
        net[(pred, prey)] = net.get((pred, prey), 0) - w
    for (src, tgt), v in sorted(net.items()):
        if v:
            conns.append(Connection(source=src, target=tgt,
                                    polarity="+" if v > 0 else "-",
                                    strength=_STRENGTH[min(abs(v), 3)]))
    by_id = {e.id: e for e in isa.elements}
    sub = IsaData(elements=[by_id[m] for m in mem], connections=conns)
    non_living = non_living_members(isa)
    out: dict[str, tuple[float, float]] = {}
    for m in mem:
        rows = [r for r in signed_propagation(sub, m)["rows"]
                if r["id"] != m and r["id"] not in non_living]
        reached = sum(r["reach_probability"] for r in rows)
        neg = sum(1 for r in rows if r["net_sign"] == "-") / len(rows) if rows else 0.0
        out[m] = (float(reached), float(neg))
    return out


def keystoneness(
    impacts: Mapping[str, float],
    biomass: Mapping[str, float | None],
    non_living: AbstractSet[str],
) -> dict[str, tuple[float | None, float | None]]:
    """`member -> (biomass_share, KS)`, Libralato-style keystoneness.

    p_i = B_i / sum of B_k over living members with a biomass, and
    KS_i = log10(Impact_i * (1 - p_i)) with SESPy's Impact (not Ecopath's mixed
    trophic impact). Both are None for a non-living member or one without a
    biomass (no imputation); KS is None when Impact_i * (1 - p_i) is not
    positive (Impact 0 or p_i = 1). Every member is None when fewer than two
    living members have a biomass or their total is 0 or overflows.
    """
    measured = {m: b for m in impacts
                if m not in non_living and (b := biomass.get(m)) is not None}
    total = sum(measured.values())
    out: dict[str, tuple[float | None, float | None]] = {m: (None, None) for m in impacts}
    if len(measured) < 2 or not math.isfinite(total) or total <= 0:
        return out
    for m, b in measured.items():
        share = b / total
        x = impacts[m] * (1 - share)
        out[m] = (share, math.log10(x) if x > 0 else None)
    return out


def food_web_summary(isa: IsaData) -> dict:
    """Per-member table, translation-keyed notes and whether a web exists.

    `show_biomass` is True when any living member has a biomass; the biomass
    notes are added only then.
    """
    if not _non_self_pairs(isa):
        return {"rows": [], "notes": [], "has_web": False, "show_biomass": False}
    labels = {e.id: e.label for e in isa.elements}
    levels = trophic_levels(isa)
    role = roles(isa)
    keystone, removed = keystone_index(isa)
    ti = topological_importance(isa, 3)
    imp = impact(isa)
    mem = members(isa)
    by_id = {e.id: e for e in isa.elements}
    non_living = non_living_members(isa)
    bio = {m: by_id[m].biomass for m in mem}
    ks = keystoneness({m: imp[m][0] for m in mem}, bio, non_living)
    rows = []
    for m in mem:
        k = keystone[m]
        rows.append({
            "id": m, "label": labels[m], "trophic_level": levels[m], "role": role[m],
            "K": k["K"], "K_bu": k["K_bu"], "K_td": k["K_td"],
            "K_dir": k["K_dir"], "K_indir": k["K_indir"],
            "TI3": ti[m], "impact": imp[m][0], "negative_share": imp[m][1],
            "biomass": bio[m], "biomass_share": ks[m][0], "keystoneness": ks[m][1],
            "non_living": m in non_living,
        })
    notes: list[tuple[str, dict]] = []
    if removed:
        notes.append(("food_web.note_cycles", {"n": removed}))
    unreached = sum(1 for r in rows if r["role"] == "consumer" and r["trophic_level"] is None)
    if unreached:
        notes.append(("food_web.note_unreached", {"n": unreached}))
    living = [m for m in mem if m not in non_living]
    measured = [m for m in living if bio[m] is not None]
    show_biomass = bool(measured)
    if show_biomass:
        total = sum(bio[m] for m in measured)
        if len(measured) < 2 or not math.isfinite(total) or total <= 0:
            notes.append(("food_web.note_biomass_too_few", {}))
        else:
            notes.append(("food_web.note_ks_definition", {}))
            missing = [labels[m] for m in living if bio[m] is None]
            if missing:
                notes.append(("food_web.note_biomass_missing", {"names": ", ".join(missing)}))
    return {"rows": rows, "notes": notes, "has_web": True, "show_biomass": show_biomass}
