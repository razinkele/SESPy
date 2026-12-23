"""ISA data model — minimal port of functions/data_structure.R.

The R app keeps project state in a nested reactiveVal. Here the same shape is
expressed as a dataclass tree. The JSON on-disk schema matches the R version,
so existing project files would load (subject to camelCase/snake_case fixups).
"""

from __future__ import annotations

import copy
import json
import logging
import math
from dataclasses import asdict, dataclass, field, fields
from dataclasses import replace as _dc_replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Literal

_log = logging.getLogger(__name__)

PROJECT_SCHEMA_VERSION = 12

# Oldest SESPy release that reads each schema without dropping data.
# Project.to_dict() stamps metadata.min_sespy_version from this table, so a
# schema bump must add an entry (guarded by tests/test_schema_v7.py).
SCHEMA_MIN_READER: dict[int, str] = {
    7: "1.13.0", 8: "1.15.0", 9: "1.16.0", 10: "1.22.0", 11: "1.23.0",
    12: "1.24.0"}

# Schema 10 (food web) is written only when a model uses a food-web field;
# every other project is still written as schema 9 (see Project.to_dict).
UNMARKED_SCHEMA_VERSION = 9
# Schema 10 = food-web marks; schema 11 = numeric connection weights;
# schema 12 = element biomass / non-living marks. Each is written only when
# the model uses it (the highest one in use wins).
FOOD_WEB_SCHEMA_VERSION = 10
WEIGHT_SCHEMA_VERSION = 11
BIOMASS_SCHEMA_VERSION = 12

# Allowed Connection.feeding values ("" = not a feeding link).
FEEDING_VALUES: tuple[str, ...] = ("target_eats_source", "source_eats_target")


# ---------------------------------------------------------------------------
# Wizard target → SESPy Element.type mapping for steps 4-10.
#
# Authoritative source for the wizard-target → element-type relationship.
# The id prefixes in sespy/constants.py::ELEMENT_ID_PREFIX encode the same
# relationship via the id prefix (impacts→ES→Ecosystem Services,
# welfare→GB→Goods & Benefits).
#
# Lives in data_structure.py (not wizard.py) so sespy/connection_scorer.py
# can import it without creating a cycle: wizard.py imports
# connection_scorer.py for suggest_connections, and connection_scorer.py
# needs the element-type → slug mapping. Anchoring the constant here
# (alongside the Element.type strings it references) gives a linear
# import graph: data_structure → (stdlib only); wizard → data_structure,
# regional_seas, connection_scorer; connection_scorer → data_structure.
#
# Re-exported from sespy/wizard.py for SP1 caller compatibility.
# ---------------------------------------------------------------------------

ELEMENT_TYPE_MAP: dict[str, str] = {
    "drivers": "Drivers",
    "activities": "Activities",
    "pressures": "Pressures",
    "states": "Marine Processes & Functioning",
    "impacts": "Ecosystem Services",
    "welfare": "Goods & Benefits",
    "responses": "Responses",
}

# ---------------------------------------------------------------------------
# DAPSI(W)R(M) connection-type topology — single source of truth for both
# the SP3 rule-based scorer (`connection_scorer.py`) and the SP4 Claude API
# backend (`claude_backend.py`). Co-located with ELEMENT_TYPE_MAP because
# this IS data structure (defines the framework's directed-graph topology).
# ---------------------------------------------------------------------------

Slug = Literal[
    "drivers", "activities", "pressures", "states",
    "impacts", "welfare", "responses",
]

# 11 type-pairs as (from_slug, to_slug, conn_type_key) 3-tuples: the
# canonical targets of constants.DAPSIWRM_ADJACENCY_RULES (the single source
# of truth; tests/test_link_rules.py asserts set equality). Kept as an
# explicit literal so the order (which the scorer's output follows) is fixed
# and readable. responses_states (R->MPF, Rule 11) was added in P1a after
# responses_activities, so the existing pairs keep their order.
_CONN_TYPES: list[tuple[Slug, Slug, str]] = [
    ("drivers", "activities", "drivers_activities"),
    ("activities", "pressures", "activities_pressures"),
    ("pressures", "states", "pressures_states"),
    ("states", "impacts", "states_impacts"),
    ("impacts", "welfare", "impacts_welfare"),
    ("responses", "pressures", "responses_pressures"),
    ("responses", "drivers", "responses_drivers"),
    ("responses", "activities", "responses_activities"),
    ("responses", "states", "responses_states"),
    ("welfare", "drivers", "welfare_drivers"),
    ("welfare", "responses", "welfare_responses"),
]

# 2-tuple projection of _CONN_TYPES — used by validation pipelines for
# O(1) membership testing of model-emitted (from, to) pairs.
_VALID_TYPE_PAIRS: frozenset[tuple[Slug, Slug]] = frozenset(
    (from_slug, to_slug) for from_slug, to_slug, _key in _CONN_TYPES
)


INDICATOR_FIELDS: tuple[str, ...] = (
    "indicator", "indicator_unit", "data_source",
    "registry_id", "registry_version", "policy_target",
)
"""Element indicator fields (schema v8): R's ISA_INDICATOR_COLUMNS
(constants.R:855, v1.33.0), lowercased as R's JSON loader does
(data_structure.R:947-949). Serialised only when non-empty."""


def indicator_text(value: Any) -> str:
    """Text of an imported indicator value (R template mapper, Excel import):
    None or NaN -> "", an integral float -> its int text (a numeric Excel
    column reads 2 as 2.0), anything else -> str(value)."""
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value.is_integer():
            return str(int(value))
    return str(value)


@dataclass
class Element:
    id: str
    label: str
    type: str  # one of DAPSIWRM_ELEMENTS
    description: str = ""
    confidence: int = 3
    # Opaque passthrough for fields SESPy has no column for (R template
    # extras, r_type, r_kind). Serialised only when non-empty (schema v7).
    r_extra: dict[str, Any] = field(default_factory=dict, kw_only=True)
    # Schema v8 indicator fields (INDICATOR_FIELDS). Hidden in the edit panel
    # for Responses (R functions/isa_form_builders.R:74-86) but kept on load and save.
    indicator: str = field(default="", kw_only=True)
    indicator_unit: str = field(default="", kw_only=True)
    data_source: str = field(default="", kw_only=True)
    registry_id: str = field(default="", kw_only=True)
    registry_version: str = field(default="", kw_only=True)
    policy_target: str = field(default="", kw_only=True)
    # Schema v10 food web: member of the food web (only MPF elements count).
    # Serialised only when True.
    food_web: bool = field(default=False, kw_only=True)
    # Schema v12: standing stock (>= 0, unitless here; 0.0 is a value, not
    # absence) and a non-living mark (detritus, nutrients). Serialised only
    # when set (biomass not None, non_living True).
    biomass: float | None = field(default=None, kw_only=True)
    non_living: bool = field(default=False, kw_only=True)


@dataclass
class Rating:
    """One stakeholder's rating of a connection. `rater_id` keys to a
    Stakeholder.id (free-form for now)."""
    rater_id: str
    strength: str = "medium"     # weak | medium | strong
    confidence: int = 3
    polarity: str = "+"          # "+" | "-"
    delay: str = "immediate"     # immediate | short | long


@dataclass
class Connection:
    source: str  # element id
    target: str  # element id
    polarity: str = "+"  # "+" reinforcing, "-" opposing
    strength: str = "medium"  # weak | medium | strong
    confidence: int = 3
    delay: str = "immediate"
    ratings: list["Rating"] = field(default_factory=list)
    # Free-text rationale (R template connection descriptions, Excel
    # description/rationale columns). Serialised only when non-empty (v7).
    description: str = field(default="", kw_only=True)
    # Optional numeric magnitude (>= 0; the sign stays in `polarity`),
    # independent of `strength`: nothing derives one from the other, so a
    # weighted connection without a strength keeps "medium". Used only by
    # loop_strengths and press_intervention. Serialised only when set (v11);
    # 0.0 is a value, not absence.
    weight: float | None = field(default=None, kw_only=True)
    # Schema v10 food web: "" | "target_eats_source" | "source_eats_target".
    # Serialised only when non-empty.
    feeding: str = field(default="", kw_only=True)


@dataclass
class IsaData:
    elements: list[Element] = field(default_factory=list)
    connections: list[Connection] = field(default_factory=list)

    def element_count(self) -> int:
        return len(self.elements)

    def connection_count(self) -> int:
        return len(self.connections)

    def elements_by_type(self) -> dict[str, list[Element]]:
        out: dict[str, list[Element]] = {}
        for el in self.elements:
            out.setdefault(el.type, []).append(el)
        return out


def _is_signed(polarity: Any) -> bool:
    """The one rule of the write guard and the load leave-out (#41): a
    connection is kept only if its polarity is "+" or "-". A tuple, not a
    set, so an unhashable value read from a file is simply "not signed"."""
    return polarity in ("+", "-")


@dataclass(frozen=True)
class UnsignedRow:
    """A connection left out of a validated payload for want of a sign.
    `position` is its index in the payload's `connections` list (for the
    importers, the file row/link order); `connection.polarity` is None."""
    position: int
    connection: Connection


def has_weights(isa: IsaData) -> bool:
    """True when at least one connection carries a numeric weight (schema 11)."""
    return any(c.weight is not None for c in isa.connections)


def has_biomass(isa: IsaData) -> bool:
    """True when any element has a biomass or is marked non-living (schema 12)."""
    return any(e.biomass is not None or e.non_living for e in isa.elements)


def has_food_web_marks(isa: IsaData) -> bool:
    """True if any element has `food_web` or any connection a non-empty `feeding`."""
    return (any(e.food_web for e in isa.elements)
            or any(c.feeding for c in isa.connections))


def load_sample(path: Path | str) -> IsaData:
    """Load an ISA dataset from a JSON file shaped like the R app's exports.
    A connection without a "+"/"-" polarity is dropped and logged."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return _isa_from_dict(raw, schema=_file_schema(raw))


def _file_schema(raw: dict[str, Any]) -> int:
    """The schema version a payload is stamped with (absent or malformed: 0)."""
    meta = raw.get("metadata")
    v = meta.get("schema_version") if isinstance(meta, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def _isa_from_dict(raw: dict[str, Any],
                   schema: int = PROJECT_SCHEMA_VERSION, *,
                   left_out: list[Connection] | None = None) -> IsaData:
    # A connection whose polarity is present but not "+"/"-" (null, or a bad
    # value reaching Project.from_dict directly) is left out with a warning,
    # as the write guard in Project.to_dict would; with polarity None it is
    # appended to `left_out` when given. An absent key still loads as "+"
    # (every SESPy writer writes it), counted in one INFO line.
    # Unknown element keys (fields a newer SESPy adds) are dropped, as for
    # connections below, instead of raising TypeError in Element(**e).
    el_keys = {f.name for f in fields(Element)} - {"r_extra"}
    elements = []
    hoisted = 0
    for e in raw.get("elements", []):
        el_fields = {k: v for k, v in e.items() if k in el_keys}
        for f in INDICATOR_FIELDS:          # schema v8: tolerant, never fatal
            v = el_fields.get(f)
            if v is None:
                el_fields.pop(f, None)      # absent or null: default ""
            elif not isinstance(v, str):
                _log.warning("element %r: %s is %s, not a string; stored as %r",
                             e.get("id"), f, type(v).__name__, str(v))
                el_fields[f] = str(v)
        fw = el_fields.get("food_web")
        if fw is None:
            el_fields.pop("food_web", None)  # absent or null: default False
        elif not isinstance(fw, bool):
            _log.warning("element %r: food_web is %r, not a boolean; stored as False",
                         e.get("id"), fw)
            el_fields["food_web"] = False
        # Schema v12 fields: read only from files stamped >= 12 (an older
        # file's keys are dropped silently). Absent or null: default, no log.
        # A bad value is logged and stored as the default, never fatal.
        biomass = el_fields.pop("biomass", None)
        non_living = el_fields.pop("non_living", None)
        if schema >= BIOMASS_SCHEMA_VERSION:
            if biomass is not None:
                el_fields["biomass"] = _load_biomass(e.get("id"), biomass)
            if non_living is not None:
                if isinstance(non_living, bool):
                    el_fields["non_living"] = non_living
                else:
                    _log.warning("element %r: non_living is %r, not a boolean; "
                                 "stored as False", e.get("id"), non_living)
        r_extra = e.get("r_extra")
        if r_extra is None:                 # absent or null: silently {}
            r_extra = {}
        elif not isinstance(r_extra, dict):
            # Opaque passthrough data: never fatal, but say it was lost.
            _log.warning(
                "element %r: r_extra is %s, not an object; dropped",
                e.get("id"), type(r_extra).__name__,
            )
            r_extra = {}
        # Spec §4.3 hoist: a project saved from the v1.14.x Caribbean template
        # keeps R's `indicator` in r_extra; it belongs in the v8 field.
        moved = r_extra.get("indicator")
        if not el_fields.get("indicator") and isinstance(moved, str) and moved:
            el_fields["indicator"] = moved
            r_extra = {k: v for k, v in r_extra.items() if k != "indicator"}
            hoisted += 1
        elements.append(Element(**el_fields, r_extra=dict(r_extra)))
    if hoisted:
        _log.info("moved r_extra['indicator'] into the Indicator field of %d element(s)",
                  hoisted)
    conn_keys = {f.name for f in fields(Connection)} - {"ratings", "description", "weight"}
    rating_keys = {f.name for f in fields(Rating)}
    connections = []
    no_key = 0
    for c in raw.get("connections", []):
        unsigned = "polarity" in c and not _is_signed(c["polarity"])
        if "polarity" not in c:
            no_key += 1
        ratings = [
            Rating(**{k: v for k, v in r.items() if k in rating_keys})
            for r in (c.get("ratings") or [])
        ]
        conn_fields = {k: v for k, v in c.items() if k in conn_keys}
        if unsigned:
            _log.warning("connection %s -> %s: polarity %r is not '+' or '-'; left out",
                         c.get("source"), c.get("target"), c["polarity"])
            conn_fields["polarity"] = None
        desc = c.get("description")
        if desc is None:
            desc = ""
        elif not isinstance(desc, str):
            desc = str(desc)
        weight = c.get("weight") if schema >= 11 else None
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            weight = None                   # v11 field: absent or not a number
        else:
            try:
                weight = float(weight)
            except OverflowError:           # int too large for a float
                weight = None
        feeding = conn_fields.pop("feeding", None)
        if feeding is None or feeding == "":
            feeding = ""
        elif feeding not in FEEDING_VALUES:
            _log.warning("connection %r -> %r: feeding %r is not one of %s; stored as ''",
                         c.get("source"), c.get("target"), feeding, list(FEEDING_VALUES))
            feeding = ""
        conn = Connection(ratings=ratings, description=desc, feeding=feeding,
                          weight=weight, **conn_fields)
        if not unsigned:
            connections.append(conn)
        elif left_out is not None:
            left_out.append(conn)
    if no_key:
        _log.info("%d connections had no polarity key and were loaded as +", no_key)
    return IsaData(elements=elements, connections=connections)


def _load_biomass(el_id: Any, v: Any) -> float | None:
    """A loaded biomass as a float >= 0, or None (logged) when it is a bool,
    not a number, too large for a float, non-finite or negative."""
    out: float | None = None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        try:
            f = float(v)
        except OverflowError:           # int too large for a float
            f = math.nan
        if math.isfinite(f) and f >= 0:
            out = f
    if out is None:
        _log.warning("element %r: biomass is %r, not a number >= 0; stored as None",
                     el_id, v)
    return out


def _element_to_dict(e: Element) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": e.id, "label": e.label, "type": e.type,
        "description": e.description, "confidence": e.confidence,
    }
    for f in INDICATOR_FIELDS:          # omitted when empty: v7 element shape
        v = getattr(e, f)
        if v:
            d[f] = v
    if e.food_web:                      # omitted when False: pre-v10 element shape
        d["food_web"] = True
    if e.biomass is not None:           # omitted when unset: pre-v12 element shape
        d["biomass"] = e.biomass
    if e.non_living:                    # omitted when False: pre-v12 element shape
        d["non_living"] = True
    if e.r_extra:                       # omitted when empty: v6 element shape
        d["r_extra"] = copy.deepcopy(e.r_extra)
    return d


def _connection_to_dict(c: Connection) -> dict[str, Any]:
    d: dict[str, Any] = {
        "source": c.source, "target": c.target, "polarity": c.polarity,
        "strength": c.strength, "confidence": c.confidence, "delay": c.delay,
        "ratings": [asdict(r) for r in c.ratings],
    }
    if c.description:                   # omitted when empty: v6 connection shape
        d["description"] = c.description
    if c.weight is not None:            # omitted when unset: v9 connection shape
        d["weight"] = c.weight
    if c.feeding:                       # omitted when empty: pre-v10 connection shape
        d["feeding"] = c.feeding
    return d


def empty() -> IsaData:
    return IsaData()


# ---------------------------------------------------------------------------
# Project envelope — wraps IsaData with metadata so the on-disk file is
# round-trippable, version-tagged, and forward-compatible. Mirrors the R
# app's project shape (functions/data_structure.R::init_session_data) but
# only the fields we actually use yet.
# ---------------------------------------------------------------------------

@dataclass
class ProjectMetadata:
    name: str = "Untitled Project"
    description: str = ""
    da_site: str = ""
    regional_sea: str = ""
    ecosystem_type: str = ""
    # PIMS Project Setup fields (added with schema v2).
    focal_issue: str = ""
    definition_statement: str = ""
    temporal_scale: str = ""
    spatial_scale: str = ""
    system_in_focus: str = ""
    created_at: str = ""
    modified_at: str = ""
    schema_version: int = PROJECT_SCHEMA_VERSION
    # Schema v7, always serialised. origin: e.g. "r_template".
    # r_template_version: R's metadata.version. min_sespy_version: stamped
    # by Project.to_dict() (see _min_reader_stamp), never by hand.
    origin: str = field(default="", kw_only=True)
    r_template_version: str = field(default="", kw_only=True)
    min_sespy_version: str = field(default="", kw_only=True)
    # Schema v9, always serialised. Reference-data provenance (K1):
    # {file key: {version, sha256, ...}}; every value must be a dict.
    reference_data: dict = field(default_factory=dict, kw_only=True)

    @staticmethod
    def new(name: str = "Untitled Project") -> "ProjectMetadata":
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return ProjectMetadata(name=name, created_at=now, modified_at=now)


@dataclass
class Stakeholder:
    """A single PIMS stakeholder. Ported from pims_stakeholder_module.R.

    Controlled-vocabulary fields store canonical CODE strings (see
    sespy/modules/pims_stakeholders.py for the code->label maps), not the
    translated label — codes are i18n-stable. `created_at` mirrors R's
    DateAdded.
    """
    id: str
    name: str
    stakeholder_type: str = ""
    sector: str = ""
    contact: str = ""
    interests: str = ""
    role: str = ""
    power: str = ""            # "HIGH" | "MEDIUM" | "LOW" | ""
    interest: str = ""         # "HIGH" | "MEDIUM" | "LOW" | ""
    attitude: str = ""
    engagement_level: str = ""
    created_at: str = ""
    # Schema v8 (P1b, R WS-9a). ne_roles: ";"-joined, ordered subset of
    # stakeholders.STAKEHOLDER_ROLES (R NERoles). source_id: "d54:<actor id>"
    # for actors loaded from a D5.4 profile (R SourceId); never user-entered.
    # Always serialised (asdict).
    ne_roles: str = field(default="", kw_only=True)
    source_id: str = field(default="", kw_only=True)


@dataclass
class Engagement:
    """A planned/completed engagement activity for one stakeholder.

    Ported from pims_stakeholder_module.R Tab 3 (add_engagement ~639-650).
    References a `Stakeholder` by id (no denormalized name — resolved at render
    time so it never goes stale on rename).
    """
    id: str
    stakeholder_id: str
    method: str = ""
    date: str = ""
    objectives: str = ""
    outcomes: str = ""
    status: str = "planned"
    facilitator: str = ""
    created_at: str = ""


@dataclass
class Communication:
    """A planned/tracked stakeholder communication item.

    Ported from pims_stakeholder_module.R Tab 4 (add_communication ~677-686).
    `audience` is a category code (not a Stakeholder FK).
    """
    id: str
    audience: str = ""
    comm_type: str = ""
    date: str = ""
    frequency: str = "one_time"
    message: str = ""
    responsible: str = ""
    created_at: str = ""


@dataclass
class ResponseRegister:
    """R's response register (schema v8, spec §4.2): rows are plain dicts keyed
    by R's column names (sespy.response_register.RM_REGISTER_COLUMNS,
    IMPACT_COLUMNS, MILESTONE_COLUMNS); `counter` is R's
    response_measures$counter. Serialised by Project.to_dict only when not
    is_empty(). Edit it through the helpers in sespy.response_register,
    which return new objects."""
    measures: list[dict[str, Any]] = field(default_factory=list)
    impacts: list[dict[str, str]] = field(default_factory=list)
    milestones: list[dict[str, str]] = field(default_factory=list)
    counter: int = 0

    def is_empty(self) -> bool:
        return not (self.measures or self.impacts or self.milestones) and self.counter == 0

    def to_dict(self) -> dict[str, Any]:
        # Row-wise, as R's jsonlite::toJSON writes a data.frame; deep copies.
        return {
            "measures": copy.deepcopy(self.measures),
            "impacts": copy.deepcopy(self.impacts),
            "milestones": copy.deepcopy(self.milestones),
            "counter": self.counter,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "ResponseRegister":
        # Lazy: sespy.response_register imports this module.
        from .response_register import normalize_impacts, normalize_measures, normalize_milestones
        if raw is None:              # a null block: silently empty, like every other null
            return cls()
        if not isinstance(raw, dict):
            _log.warning("response_measures is %s, not an object; loaded as empty",
                         type(raw).__name__)
            return cls()
        counter = (_coerce_counter(raw["counter"], "response_measures.counter")
                   if "counter" in raw else 0)
        return cls(
            measures=normalize_measures(raw.get("measures")),
            impacts=normalize_impacts(raw.get("impacts")),
            milestones=normalize_milestones(raw.get("milestones")),
            counter=counter,   # kept as loaded (R response_module.R:494-501)
        )


def _running_version() -> str:
    # Lazy: sespy/__init__.py must stay importable without data_structure.
    from . import __version__
    return __version__


def newer_build_info(raw: Any) -> dict[str, Any]:
    """Return why a raw project payload needs a newer SESPy than this one,
    as data (empty if it does not):
      - "schema", "schema_max": the file's format vs the newest this build reads;
      - "min_version", "running": the SESPy version the file asks for vs this one.

    Reads the payload's own stamps — `Project.from_dict` overwrites
    `schema_version` with the running build's, so the loaded object cannot
    answer this. A missing or malformed stamp counts as "not newer": a bad
    stamp must never block an otherwise valid project from loading.
    """
    meta = raw.get("metadata") if isinstance(raw, dict) else None
    if not isinstance(meta, dict):
        return {}
    info: dict[str, Any] = {}
    schema = meta.get("schema_version")
    # Only a real int counts. SESPy writes ints; a float such as 7.0 or a
    # bool is treated as malformed, i.e. "not newer".
    if isinstance(schema, int) and not isinstance(schema, bool) \
            and schema > PROJECT_SCHEMA_VERSION:
        info.update(schema=schema, schema_max=PROJECT_SCHEMA_VERSION)
    wanted = meta.get("min_sespy_version")
    if isinstance(wanted, str) and wanted:
        try:
            from packaging.version import InvalidVersion, Version
        except ImportError:
            return info
        try:
            running = _running_version()
            if Version(wanted) > Version(running):
                info.update(min_version=wanted, running=running)
        except InvalidVersion:
            pass
    return info


def newer_build_note(info: dict[str, Any]) -> str:
    """English one-line summary of `newer_build_info()` for logs."""
    reasons: list[str] = []
    if "schema" in info:
        reasons.append(
            f"file format {info['schema']}, this version reads up to {info['schema_max']}"
        )
    if "min_version" in info:
        reasons.append(
            f"requires SESPy {info['min_version']} or newer, this is {info['running']}"
        )
    return "; ".join(reasons)


def _min_reader_stamp(current: Any, *, newer_build: bool, floor: str) -> str:
    """The `min_sespy_version` that `Project.to_dict()` writes.

    A stamp at or below the running version is written as exactly `floor`, the
    SCHEMA_MIN_READER entry of the schema being written (compared with
    packaging.version), so a model whose food-web marks were cleared drops back
    to the older floor. A stamp above the running version is never lowered
    (unless `newer_build` resets it, see below). A stamp that
    is not a string or not a valid version is replaced by the floor. When the
    project came from a newer build (`newer_build`), that build's data is
    already gone, so the stamp is RESET to the floor: otherwise the
    "-older-format" copy would be flagged again on every load.
    """
    # packaging is a declared hard dependency (pyproject.toml); imported
    # here, not at module top, so data_structure stays stdlib-only at import.
    from packaging.version import InvalidVersion, Version

    if newer_build or not isinstance(current, str):
        return floor
    try:
        stamp = Version(current)
        if stamp <= Version(_running_version()):
            # A stamp this build could have written itself: write exactly the
            # output schema's floor, so a file whose marks were cleared goes
            # back to the older floor. Stamps above the running version are
            # never lowered.
            return floor
        return current if stamp >= Version(floor) else floor
    except InvalidVersion:
        return floor


def _coerce_counter(value: Any, where: str) -> int:
    """A loaded ID counter (schema v8: `stakeholder_counter`, the register's
    `counter`). JSON null -> 0 silently (an absent key never reaches here:
    callers default it to 0); an int (not a bool) as is; a numeric string or
    a finite float -> int(float(v)); a negative result or anything else -> 0
    with one warning. The counter is kept as loaded: safe_counter applies
    only when an ID is allocated (R response_module.R:494-509,
    pims_stakeholder_module.R:458)."""
    if value is None:
        return 0
    n: int | None = None
    if isinstance(value, int) and not isinstance(value, bool):
        n = value
    elif isinstance(value, (float, str)):
        try:
            f = float(value)
        except ValueError:
            f = math.nan
        if math.isfinite(f):
            n = int(f)
    if n is not None and n >= 0:
        return n
    _log.warning("%s: counter %r is not a non-negative number; using 0", where, value)
    return 0


@dataclass
class Project:
    """A complete saveable project: metadata + ISA data."""
    metadata: ProjectMetadata
    isa_data: IsaData
    stakeholders: list["Stakeholder"] = field(default_factory=list)
    engagements: list["Engagement"] = field(default_factory=list)
    communications: list["Communication"] = field(default_factory=list)
    # Schema v8 (P1b): R's pims$stakeholder_counter (data_structure.R:222).
    # New stakeholder IDs are safe_counter(counter, ids, "SH") + 1, so a
    # deleted ID is never handed out again. Serialised only when > 0.
    stakeholder_counter: int = field(default=0, kw_only=True)
    # Schema v8 (P1b): R's Response register (spec §4.2). Serialised only
    # when not empty.
    response_measures: ResponseRegister = field(default_factory=ResponseRegister, kw_only=True)
    # Runtime only, never serialised: set by from_dict when the file came
    # from a newer SESPy (see newer_build_info()). Data this build does not
    # understand was dropped on load, so autosave refuses such a project.
    # dataclasses.replace() carries it across every edit; rebuilding a
    # Project from parts would drop it, so always edit through .replace().
    newer_build: dict[str, Any] = field(
        default_factory=dict, kw_only=True, compare=False
    )
    # Runtime only, never serialised (#41): the connections from_dict left
    # out because their polarity was not "+"/"-" (each with polarity None).
    # It describes one load: replace(), with_modified_now() and from_isa()
    # give an empty list, so only the load site sees it.
    unsigned_on_load: list[Connection] = field(
        default_factory=list, kw_only=True, compare=False
    )

    @property
    def newer_build_note(self) -> str:
        """English summary of `newer_build` ("" for a normal project)."""
        return newer_build_note(self.newer_build)

    def to_dict(self, *, reference_data: dict | None = None) -> dict[str, Any]:
        # `reference_data` (when not None) replaces metadata.reference_data in
        # the OUTPUT only, like the min_sespy_version stamp below.
        # Stamping changes only the output dict, never self.metadata:
        # Project equality includes metadata, and a newer-build object must
        # keep its raw stamp.
        meta = asdict(self.metadata)
        if reference_data is not None:
            meta["reference_data"] = copy.deepcopy(reference_data)
        # Write guard (#41, as R): a connection without a "+"/"-" sign is
        # never written. The stamp below is chosen from the kept ones.
        isa = self.isa_data
        if not all(_is_signed(c.polarity) for c in isa.connections):
            for c in isa.connections:
                if not _is_signed(c.polarity):
                    _log.error("connection %s -> %s has no sign (polarity %r); not saved",
                               c.source, c.target, c.polarity)
            isa = IsaData(elements=isa.elements,
                          connections=[c for c in isa.connections if _is_signed(c.polarity)])
        # Schema 10 only when a food-web field is used: an unmarked project
        # must not look newer to older readers (spec, Data model).
        if has_biomass(isa):
            out_schema = BIOMASS_SCHEMA_VERSION
        elif has_weights(isa):
            out_schema = WEIGHT_SCHEMA_VERSION
        elif has_food_web_marks(isa):
            out_schema = FOOD_WEB_SCHEMA_VERSION
        else:
            out_schema = UNMARKED_SCHEMA_VERSION
        meta["schema_version"] = out_schema
        meta["min_sespy_version"] = _min_reader_stamp(
            self.metadata.min_sespy_version, newer_build=bool(self.newer_build),
            floor=SCHEMA_MIN_READER[out_schema])
        out: dict[str, Any] = {
            "metadata": meta,
            "isa_data": {
                "elements": [_element_to_dict(e) for e in isa.elements],
                "connections": [_connection_to_dict(c) for c in isa.connections],
            },
            "stakeholders": [asdict(s) for s in self.stakeholders],
            "engagements": [asdict(e) for e in self.engagements],
            "communications": [asdict(c) for c in self.communications],
        }
        if self.stakeholder_counter > 0:     # omitted when 0: v7 project shape
            out["stakeholder_counter"] = self.stakeholder_counter
        if not self.response_measures.is_empty():   # omitted when empty: v7 shape
            out["response_measures"] = self.response_measures.to_dict()
        return out

    def to_json(self, *, indent: int = 2, reference_data: dict | None = None) -> str:
        return json.dumps(self.to_dict(reference_data=reference_data),
                          indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Project":
        meta_raw = raw.get("metadata", {}) or {}
        valid_keys = {f.name for f in fields(ProjectMetadata)}
        meta_filtered = {k: v for k, v in meta_raw.items() if k in valid_keys}
        dropped = sorted(set(meta_raw.keys()) - valid_keys)
        if dropped:
            _log.warning(
                "Project metadata had unknown keys (dropped): %s", dropped
            )
        if "reference_data" in meta_filtered:
            rd = meta_filtered["reference_data"]
            if not (isinstance(rd, dict) and all(isinstance(v, dict) for v in rd.values())):
                _log.warning("Project metadata reference_data is malformed (dropped)")
                del meta_filtered["reference_data"]
        meta = ProjectMetadata(**meta_filtered)
        # The file's own stamp, read before it is overwritten on upgrade below.
        unsigned: list[Connection] = []
        isa = _isa_from_dict(raw.get("isa_data", raw),   # tolerate flat shapes
                             schema=_file_schema(raw), left_out=unsigned)
        # Lazy: sespy.stakeholders imports this module.
        from .stakeholders import normalize_ne_roles
        sh_keys = {f.name for f in fields(Stakeholder)}
        stakeholders = []
        for s in (raw.get("stakeholders") or []):
            sh = {k: v for k, v in s.items() if k in sh_keys}
            sh["ne_roles"] = normalize_ne_roles(sh.get("ne_roles"))
            src = sh.get("source_id")
            if src is None:                  # absent or null: default "", silently
                sh.pop("source_id", None)
            elif not isinstance(src, str):
                _log.warning("stakeholder %r: source_id is %s, not a string; stored as %r",
                             s.get("id"), type(src).__name__, str(src))
                sh["source_id"] = str(src)
            stakeholders.append(Stakeholder(**sh))
        stakeholder_counter = (
            _coerce_counter(raw["stakeholder_counter"], "stakeholder_counter")
            if "stakeholder_counter" in raw else 0)
        response_measures = (ResponseRegister.from_dict(raw["response_measures"])
                             if "response_measures" in raw else ResponseRegister())
        eng_keys = {f.name for f in fields(Engagement)}
        engagements = [
            Engagement(**{k: v for k, v in e.items() if k in eng_keys})
            for e in (raw.get("engagements") or [])
        ]
        comm_keys = {f.name for f in fields(Communication)}
        communications = [
            Communication(**{k: v for k, v in c.items() if k in comm_keys})
            for c in (raw.get("communications") or [])
        ]
        # Read before the stamp below is overwritten.
        newer = newer_build_info(raw)
        if newer:
            _log.warning("Project was written by a newer SESPy: %s",
                         newer_build_note(newer))
        meta.schema_version = PROJECT_SCHEMA_VERSION   # upgrade-on-load (no down-convert)
        return cls(
            metadata=meta,
            isa_data=isa,
            stakeholders=stakeholders,
            engagements=engagements,
            communications=communications,
            stakeholder_counter=stakeholder_counter,
            response_measures=response_measures,
            newer_build=newer,
            unsigned_on_load=unsigned,
        )

    @classmethod
    def from_json(cls, text: str) -> "Project":
        return cls.from_dict(json.loads(text))

    @classmethod
    def from_isa(cls, isa: IsaData, *, name: str = "Untitled Project") -> "Project":
        return cls(metadata=ProjectMetadata.new(name), isa_data=isa)

    def replace(self, **changes: Any) -> "Project":
        """Return a copy with `changes` applied, preserving all other fields
        (incl. stakeholders). Use this for every partial Project edit instead
        of `Project(metadata=…, isa_data=…)`, which silently drops new fields.
        `unsigned_on_load` describes one load and is not carried over."""
        changes.setdefault("unsigned_on_load", [])
        return _dc_replace(self, **changes)

    def with_modified_now(self) -> "Project":
        meta = ProjectMetadata(
            **{**asdict(self.metadata),
               "modified_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        )
        return self.replace(metadata=meta)


def to_visnetwork(
    isa: IsaData,
    *,
    size_scale: float = 1.0,
    font_scale: float = 1.0,
) -> dict[str, list[dict]]:
    """Project ISA data into the {nodes, edges} payload that vis.js expects.

    Each node carries an explicit DAPSIWRM `level` so vis.js's hierarchical
    layout puts elements on the right rows. Mirrors
    functions/visnetwork_helpers.R::create_nodes_df — without explicit levels
    the directed-sort algorithm picks roots heuristically and the visual
    flow drifts.

    size_scale: multiplier on per-type node size and label-wrap width.
    font_scale: separate multiplier on label font size — independent so the
                user can crank labels up without making the shapes bigger.
    """
    from .constants import (
        CONFIDENCE_OPACITY,
        DAPSIWRM_FONT_SIZE,
        DAPSIWRM_LABEL_WIDTH,
        DAPSIWRM_LEVEL,
        DAPSIWRM_NODE_SIZE,
        DEFAULT_GROUP_COLOR,
        DEFAULT_GROUP_SHAPE,
        EDGE_COLORS,
        ELEMENT_COLORS,
        ELEMENT_SHAPES,
    )

    label_max = max(60, int(DAPSIWRM_LABEL_WIDTH * size_scale))

    nodes = []
    for el in isa.elements:
        base_size = DAPSIWRM_NODE_SIZE.get(el.type, 80)
        base_font = DAPSIWRM_FONT_SIZE.get(el.type, 24)
        nodes.append(
            {
                "id": el.id,
                "label": el.label,
                "group": el.type,
                "color": ELEMENT_COLORS.get(el.type, DEFAULT_GROUP_COLOR),
                "shape": ELEMENT_SHAPES.get(el.type, DEFAULT_GROUP_SHAPE),
                "title": f"{el.type}: {el.label}",
                "level": DAPSIWRM_LEVEL.get(el.type, 3),
                "size": max(15, int(base_size * size_scale)),
                "font": {
                    "size": max(8, int(base_font * font_scale)),
                    "multi": "html",
                },
                "widthConstraint": {"maximum": label_max},
            }
        )

    edges = [
        {
            "from": c.source,
            "to": c.target,
            "color": {
                "color": EDGE_COLORS["reinforcing" if c.polarity == "+" else "opposing"],
                "opacity": CONFIDENCE_OPACITY.get(c.confidence, 0.7),
            },
            "arrows": "to",
            "label": c.polarity,
            "smooth": {"type": "curvedCW", "roundness": 0.15},
        }
        for c in isa.connections
    ]
    return {"nodes": nodes, "edges": edges}


def filter_elements(isa: IsaData, types: Iterable[str]) -> IsaData:
    """Return a new IsaData restricted to the given element types."""
    keep_types = set(types)
    kept_elements = [e for e in isa.elements if e.type in keep_types]
    kept_ids = {e.id for e in kept_elements}
    kept_connections = [
        c for c in isa.connections if c.source in kept_ids and c.target in kept_ids
    ]
    return IsaData(elements=kept_elements, connections=kept_connections)


# ---------------------------------------------------------------------------
# AI-ISA Wizard contract types (added with SP1).
#
# WizardState is constructed at step-11 entry from wizard_answers + the
# current project_data and passed to suggest_connections(). SP3 (TF-IDF)
# and SP4 (Claude API) consume it as a frozen snapshot.
#
# ConnectionSuggestion is what suggest_connections() returns. It mirrors
# Connection's source/target/polarity but adds confidence (float 0..1) and
# rationale (free-text). SP3/SP4 must define the float→int confidence
# mapping when converting accepted suggestions to Connection objects (see
# spec §9).
# ---------------------------------------------------------------------------


@dataclass
class WizardState:
    """Snapshot of the wizard's accumulated context at the moment
    suggest_connections() is invoked. Holds the current SES element list
    plus the wizard-only ephemeral fields (countries, main_issue) that
    don't persist to the project file.

    `countries` holds ISO codes (K1: R's governance data); `country_names`
    holds their display names, resolved from the session snapshot when the
    wizard assembles the state, for the SP4 prompt."""
    regional_sea: str = ""
    ecosystem_type: str = ""
    countries: list[str] = field(default_factory=list)
    main_issue: list[str] = field(default_factory=list)
    elements: list[Element] = field(default_factory=list)
    country_names: list[str] = field(default_factory=list)


@dataclass
class ConnectionSuggestion:
    """One suggested connection from a scoring backend (SP3 or SP4).
    SP1 returns an empty list of these from the stub."""
    source: str  # element id
    target: str  # element id
    # "+" reinforcing, "-" opposing, None when there is no evidence for a
    # sign (#41): the user must pick one before the row is accepted.
    polarity: str | None
    relevance: float  # 0..1 (rule-based: R's relevance; Claude: its score)
    rationale: str  # short string explaining the suggestion
    strength: str = "medium"  # "weak" | "medium" | "strong"
    confidence: int = 3  # 1..5; rule-based: 4 exact KB match, else 3
    # Citation of the evidence for the sign (R's polarity_source), "" when
    # unsigned. In memory only, never saved (#41 D1).
    polarity_source: str = ""
