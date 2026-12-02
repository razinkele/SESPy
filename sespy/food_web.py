"""Food-web structure, trophic levels and feeding-link suggestions.

Pure functions over an `IsaData`; no app imports. Members are Marine Processes
& Functioning (MPF) elements ticked `food_web`; a `Connection.feeding` mark
counts only when both ends are members.
"""
from __future__ import annotations

import numpy as np

from sespy.data_structure import IsaData

MPF = "Marine Processes & Functioning"

_WEIGHT = {"weak": 1, "medium": 2, "strong": 3}


def members(isa: IsaData) -> list[str]:
    """Ids of MPF elements with `food_web` set, in model order."""
    return [e.id for e in isa.elements if e.type == MPF and e.food_web]


def feeding_pairs(isa: IsaData) -> dict[tuple[str, str], int]:
    """`(prey, predator) -> weight` (1/2/3) over counted marks, de-duplicated.

    A pair marked on several connections (e.g. both link directions) takes the
    largest weight. Self-pairs (cannibalism) are kept here; `trophic_levels`
    and `roles` ignore them (the keystone-index task handles loops).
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
    # Self-pairs (prey == predator) are ignored for levels and roles.
    return {p: w for p, w in feeding_pairs(isa).items() if p[0] != p[1]}


def trophic_levels(isa: IsaData) -> dict[str, float | None]:
    """Prey-averaged trophic level of every member (None when not placed).

    Basal members (placed, no prey) are level 1; members reachable from a basal
    member along prey -> predator solve TL = 1 + W.TL with diet weights
    normalised per predator over placed prey; all others are None.
    """
    mem = members(isa)
    pairs = _non_self_pairs(isa)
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
            total = sum(diet.values())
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
        if (b, a) in minus and frozenset((a, b)) not in marked:
            out.append({"prey": a, "predator": b, "source": a, "target": b})
    return out
