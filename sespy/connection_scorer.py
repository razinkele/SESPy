"""Connection scoring backend for the AI-ISA wizard.

Rule-based scorer: an exact port of R v1.37.16 generate_connections (ML off)
on R's 10 type pairs (connection_generator.R:39-41, 253-399, 583-842;
functions/polarity_evidence.R; relevance and KB lookup live in
r_connection_kb). A suggestion is signed only from evidence: an exact KB
match with a citation (#41). Exposes suggest_connections(state,
snapshot=None), re-exported by sespy/wizard.py.
"""
from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from . import r_connection_kb as r_kb
from .data_structure import (
    _CONN_TYPES,  # noqa: F401  re-exported for SP3-era tests
    ELEMENT_TYPE_MAP,  # post-Task-2 home (data_structure.py)
    ConnectionSuggestion,
    Element,
    WizardState,
)
from .r_kb import VENDORED as _R_VENDORED

if TYPE_CHECKING:
    from .r_kb import Snapshot

_logger = logging.getLogger(__name__)

_TYPE_TO_SLUG = {v: k for k, v in ELEMENT_TYPE_MAP.items()}
# {"Drivers": "drivers", "Activities": "activities", ...,
#  "Marine Processes & Functioning": "states", "Ecosystem Services": "impacts",
#  "Goods & Benefits": "welfare", "Responses": "responses"}

_MAX_PER_TYPE = 15
_MIN_RELEVANCE = 0.3

# R's neutral rationale verb for an unsigned suggestion
# (connection_generator.R:334-336, English without i18n; the app translates
# it on display).
_NEUTRAL_VERB = "affects"


def detect_polarity(from_name: str, to_name: str, from_type: str,
                    to_type: str, db: dict) -> str | None:
    """Port of R's detect_polarity (connection_generator.R:39-41): the sign
    only when evidenced (see _polarity_from_match), otherwise None. Types are
    R's plural slugs."""
    kb = r_kb.lookup_knowledge_base(from_name, from_type, to_name, to_type, db)
    return _polarity_from_match(kb)[0]


def _polarity_from_match(kb: r_kb.KBMatch | None) -> tuple[str | None, str]:
    """(sign, citation) from the caller's KB lookup result; port of R's
    evidenced_polarity (functions/polarity_evidence.R). Evidence is the single
    best match being exact, with a "+"/"-" sign and a non-blank citation; the
    citation is returned as stored. Anything else, including a synonym best
    match, is (None, "")."""
    if kb is None or kb.match_quality != "exact":
        return (None, "")
    src = kb.source
    if not isinstance(src, str) or not src.strip():
        return (None, "")
    if kb.polarity not in ("+", "-"):
        return (None, "")
    return (kb.polarity, src)


def _select_verb(from_slug: str, polarity: str) -> str:
    """Verb for a signed suggestion's rationale, polarity-aware for some
    types. Matches R's verb selection at connection_generator.R:337-353 (an
    unsigned suggestion uses _NEUTRAL_VERB instead, R:334-336).

        drivers     -> "drives"                (polarity-insensitive)
        activities  -> "increases" (+) | "causes" (-)
        pressures   -> "increases" (+) | "decreases" (-)
        states      -> "impacts"               (polarity-insensitive)
        impacts     -> "increases" (+) | "reduces" (-)
        responses   -> "enables" (+)   | "restricts" (-)
        welfare     -> "motivates" (+) | "reduces" (-)
        default     -> "affects positively" (+) | "affects negatively" (-)

    The default branch is unreachable from _CONN_TYPES' 7 from-slugs
    (the test parameterization runs only the 7x2=14 valid cases) but
    is included for forward-compat with future Element-type additions.
    """
    if from_slug == "drivers":
        return "drives"
    if from_slug == "activities":
        return "increases" if polarity == "+" else "causes"
    if from_slug == "pressures":
        return "increases" if polarity == "+" else "decreases"
    if from_slug == "states":
        return "impacts"
    if from_slug == "impacts":
        return "increases" if polarity == "+" else "reduces"
    if from_slug == "responses":
        return "enables" if polarity == "+" else "restricts"
    if from_slug == "welfare":
        return "motivates" if polarity == "+" else "reduces"
    # Default fallback for forward-compat
    return "affects positively" if polarity == "+" else "affects negatively"


# R's generate_connections block order (connection_generator.R:762-834).
R_CONNECTION_PAIRS: tuple[tuple[str, str], ...] = (
    ("drivers", "activities"), ("activities", "pressures"),
    ("pressures", "states"), ("states", "impacts"), ("impacts", "welfare"),
    ("responses", "pressures"), ("welfare", "drivers"),
    ("welfare", "responses"), ("responses", "drivers"),
    ("responses", "activities"),
)

# R's double-negative filter list (connection_generator.R:257-261).
_LOSS_KEYWORDS = (
    "loss", "decline", "declin", "degrad", "reduc", "damag", "destruct",
    "decreas", "diminish", "deplet", "erosion", "collapse", "extinct",
    "mortality", "death", "disappear", "absent", "lack", "scarcity",
)
_LOSS_RX = re.compile("|".join(_LOSS_KEYWORDS))


def _is_loss(lowered: str) -> bool:
    return _LOSS_RX.search(lowered) is not None


def _generate_smart_connections(
    from_elements: list[Element],
    to_elements: list[Element],
    from_slug: str,
    to_slug: str,
    max_count: int = _MAX_PER_TYPE,
    min_relevance: float = _MIN_RELEVANCE,
    db: dict | None = None,
) -> list[ConnectionSuggestion]:
    """Port of R's generate_smart_connections (connection_generator.R:253-399,
    ML off): (i, j) candidates, inclusive threshold, double-negative filter,
    one KB lookup per candidate reused for relevance, evidenced polarity,
    strength and confidence, stable descending sort by relevance, cap. Any
    match sets strength and confidence (4 exact, 3 synonym); only evidence
    sets the sign and its citation."""
    if db is None:
        db = _R_VENDORED.connection_db()
    from_loss = [_is_loss(e.label.lower()) for e in from_elements]
    to_loss = [_is_loss(e.label.lower()) for e in to_elements]
    # (relevance, from element, to element, KB match). Polarity, verb and
    # rationale never feed the threshold, the filter or the sort, so they are
    # built only for the survivors of the cap.
    candidates: list[tuple[float, Element, Element, r_kb.KBMatch | None]] = []

    for i, from_el in enumerate(from_elements):
        for j, to_el in enumerate(to_elements):
            kb = r_kb.lookup_knowledge_base(
                from_el.label, from_slug, to_el.label, to_slug, db)
            relevance = r_kb.calculate_enhanced_relevance(
                from_el.label, to_el.label, from_slug, to_slug, db, kb=kb)
            if relevance < min_relevance:
                continue
            if from_loss[i] and to_loss[j]:
                continue  # skipped candidates do not use the cap
            candidates.append((relevance, from_el, to_el, kb))

    candidates.sort(key=lambda c: -c[0])  # stable: ties keep (i, j) order
    out: list[ConnectionSuggestion] = []
    for relevance, from_el, to_el, kb in candidates[:max_count]:
        polarity, polarity_source = _polarity_from_match(kb)
        verb = (_NEUTRAL_VERB if polarity is None
                else _select_verb(from_slug, polarity))
        out.append(ConnectionSuggestion(
            source=from_el.id,
            target=to_el.id,
            polarity=polarity,
            relevance=relevance,
            rationale=f"{from_el.label} {verb} {to_el.label}",
            strength=kb.strength if kb is not None else "medium",
            confidence=4 if kb is not None and kb.match_quality == "exact" else 3,
            polarity_source=polarity_source,
        ))
    return out


def suggest_connections(state: WizardState,
                        snapshot: Snapshot | None = None) -> list[ConnectionSuggestion]:
    """R's generate_connections with ML off: the 10 pairs in R's order, at
    most 15 per pair, no cross-pair dedup. ``snapshot`` None means the
    vendored R data."""
    snap = snapshot if snapshot is not None else _R_VENDORED
    db = snap.connection_db()
    grouped: dict[str, list[Element]] = {
        slug: [] for slug in _TYPE_TO_SLUG.values()
    }
    for el in state.elements:
        slug = _TYPE_TO_SLUG.get(el.type)
        if slug is None:
            _logger.warning(
                "unknown Element.type %r for id %r; skipping",
                el.type, el.id,
            )
            continue
        grouped[slug].append(el)

    out: list[ConnectionSuggestion] = []
    for from_slug, to_slug in R_CONNECTION_PAIRS:
        from_list = grouped[from_slug]
        to_list = grouped[to_slug]
        if not from_list or not to_list:
            continue
        out.extend(_generate_smart_connections(
            from_list, to_list, from_slug, to_slug, db=db))
    return out
