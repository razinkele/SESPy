"""Excel import — port of the R app's universal_excel_loader.R + the column-
name fallback constants from constants.R (FROM_COL_NAMES / TO_COL_NAMES).

Accepts an .xlsx with two sheets:
  * `Elements` (or `elements`) — columns: id, label, type, [description, confidence]
  * `Connections` (or `connections`) — columns: source/from, target/to, [polarity, strength, confidence, magnitude]
    (`magnitude`, also `numeric_weight`: optional non-negative number stored as
    Connection.weight; the legacy `weight` column stays a signed FCM weight)
  * `Elements` may also carry `biomass` (any case): an optional number >= 0
    stored as Element.biomass. A bad cell is ignored with a warning in
    `ValidationResult.warnings`; it never fails the import.
Sheet names and column headers match in any case.

Returns a `Project` ready to feed `project_data.set(...)`. Validation reuses
the same `validate_project_payload` the load_project handler uses, so
schema errors from upload look identical to schema errors from JSON load.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from .constants import DAPSIWRM_ELEMENTS, normalize_delay
from .data_structure import (
    PROJECT_SCHEMA_VERSION,
    Connection,
    Element,
    indicator_text,
)
from .persistent_storage import ValidationResult, validate_project_payload

# Column-name fallbacks (case-insensitive, port of constants.R)
ELEMENT_ID_COLS    = ("id", "ID", "Id", "node", "Node")
ELEMENT_LABEL_COLS = ("label", "Label", "name", "Name")
ELEMENT_TYPE_COLS  = ("type", "Type", "group", "Group", "category", "Category")
# P1b: "Indicator" no longer falls back into the description (spec §5(c));
# it fills Element.indicator, read with the five other indicator columns.
ELEMENT_DESC_COLS  = ("description", "Description")
ELEMENT_CONF_COLS  = ("confidence", "Confidence")
# Optional number >= 0 -> Element.biomass, matched in any case.
ELEMENT_BIOMASS_COLS = ("biomass",)
# Element field -> R's ISA_INDICATOR_COLUMNS header (constants.R:855,
# v1.33.0), matched in any case (spec §5(c)) by _pick_casefold.
ELEMENT_INDICATOR_COLS: dict[str, str] = {
    "indicator": "Indicator", "indicator_unit": "Indicator_Unit",
    "data_source": "Data_Source", "registry_id": "Registry_Id",
    "registry_version": "Registry_Version", "policy_target": "Policy_Target",
}

CONN_SOURCE_COLS   = ("source", "from", "from_node", "node1", "start",
                      "Source", "From")
CONN_TARGET_COLS   = ("target", "to", "to_node", "node2", "end",
                      "Target", "To")
CONN_POLARITY_COLS = ("polarity", "Polarity", "sign", "Sign")
CONN_STRENGTH_COLS = ("strength", "Strength", "weight", "Weight")
CONN_CONF_COLS     = ("confidence", "Confidence")
# Optional non-negative magnitude -> Connection.weight. A distinct header:
# `weight`/`Weight` already means a signed FCM weight here (polarity+strength).
CONN_MAGNITUDE_COLS = ("magnitude", "Magnitude", "numeric_weight", "Numeric weight")
CONN_DELAY_COLS    = ("delay", "Delay", "lag", "Lag")
CONN_DESC_COLS     = ("description", "Description", "rationale", "Rationale")
# Kumu's edge Label: its leading sign decides polarity when the row has no
# non-blank polarity cell (R import_label_polarity); it beats a numeric
# Strength (#41, _row_polarity).
CONN_LABEL_COLS    = ("Label", "label")

_MPF = "Marine Processes & Functioning"
# R's Excel type aliases (excel_import_helpers.R:160-175), matched
# case-insensitively after stripping (R is case-sensitive: a divergence).
# The canonical SESPy names are accepted the same way.
_TYPE_ALIASES: dict[str, str] = {
    **{t.lower(): t for t in DAPSIWRM_ELEMENTS},
    "driver": "Drivers",
    "activity": "Activities",
    "pressure": "Pressures",
    "marine process and function": _MPF,
    "marine process and functioning": _MPF,
    "state": _MPF,
    "state change": _MPF,
    "ecosystem service": "Ecosystem Services",
    "impact": "Ecosystem Services",
    "good and benefit": "Goods & Benefits",
    "goods and benefits": "Goods & Benefits",
    "welfare": "Goods & Benefits",
    "response": "Responses",
    "measure": "Responses",
}
# Kumu label prefixes that mean "-": ASCII (as R) plus U+2212, the sign
# SESPy's own polarity labels use (a divergence).
_NEGATIVE_LABEL_PREFIXES = ("-", "\u2212")

ELEMENTS_SHEET_NAMES    = ("Elements", "elements", "Nodes", "nodes")
CONNECTIONS_SHEET_NAMES = ("Connections", "connections", "Edges", "edges", "Links", "links")


def _pick(row: pd.Series, candidates: Sequence[str], default: Any = "",
          *, skip_blank: bool = False) -> Any:
    """Return the first candidate column value found in `row`, or `default`.
    Exact header spellings are tried first, over all candidates in order (so
    `from` still beats a `Source` citation column); only when none gives a
    value are headers matched in any case.
    With skip_blank, a whitespace-only string cell counts as empty, so the
    next column is tried (used for the polarity columns only)."""
    for exact in (True, False):
        for name in candidates:
            wanted = name.casefold()
            for col in row.index:
                if (col != name) if exact else (str(col).casefold() != wanted):
                    continue
                v = row[col]
                if pd.notna(v):
                    if skip_blank and isinstance(v, str) and not v.strip():
                        continue
                    return v
    return default


def _raw_cells(workbook: pd.ExcelFile, sheet: str, df: pd.DataFrame,
               names: Iterable[str]) -> None:
    """Replace each column of `df` named in `names` (any case) with the cells
    exactly as stored.
    pandas 3 hands back a TRUE cell as 1 (or a 1 as True) in a column that
    holds both, even with dtype=object, so a boolean would pass as a number.
    Row n of `df` is sheet row n + 2 (pandas keeps blank rows in the middle).
    A column whose header does not line up is left as pandas read it."""
    wanted = {m.casefold() for m in names}
    positions = [i for i, c in enumerate(df.columns) if str(c).casefold() in wanted]
    if not positions or len(df) == 0:
        return
    ws = workbook.book[sheet]
    rows = [tuple(_cell_value(c) for c in r)
            for r in ws.iter_rows(min_row=1, max_row=len(df) + 1)]
    header = rows[0] if rows else ()
    body = rows[1:] + [()] * (len(df) - len(rows[1:]))
    for i in positions:
        if i >= len(header) or str(header[i]) != str(df.columns[i]):
            continue
        df[df.columns[i]] = pd.Series(
            [r[i] if i < len(r) else None for r in body], index=df.index, dtype=object)


# pandas' default NA strings (read_excel na_values): such a cell means "no
# value", as it did before magnitude cells were read raw.
_NA_STRINGS = frozenset({
    "", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan",
    "1.#IND", "1.#QNAN", "<NA>", "N/A", "NA", "NULL", "NaN", "None", "n/a",
    "nan", "null"})


def _cell_value(cell: Any) -> Any:
    """A cell's stored value, with an Excel error cell (#DIV/0!) or a pandas
    NA string read as None, as pandas reads them."""
    if getattr(cell, "data_type", None) == "e":
        return None
    v = getattr(cell, "value", None)
    return None if isinstance(v, str) and v in _NA_STRINGS else v


def _pick_casefold(row: pd.Series, name: str, default: Any = "") -> Any:
    """Return the value of the first column whose header equals `name` in any
    case and whose cell is not NA, or `default`."""
    wanted = name.casefold()
    for col in row.index:
        if str(col).casefold() == wanted and pd.notna(row[col]):
            return row[col]
    return default


def _resolve_type(raw: Any) -> tuple[str, dict[str, Any]]:
    """Map an Elements-sheet type cell to (SESPy type, r_extra). A Measure
    becomes Responses with r_extra["r_kind"] = "measure". An unrecognised
    string is returned stripped, and validation rejects it as before."""
    text = str(raw).strip()
    key = text.lower()
    if key in _TYPE_ALIASES:
        return _TYPE_ALIASES[key], ({"r_kind": "measure"} if key == "measure" else {})
    return text, {}


def _sign_of(text: str) -> str | None:
    """"+" or "-" (U+2212 read as "-") for a one-character sign, else None."""
    if text == "+":
        return "+"
    return "-" if text in _NEGATIVE_LABEL_PREFIXES else None


def _row_polarity(row: pd.Series) -> tuple[str | None, str | None]:
    """The explicit sign of a row (#41), as (sign, bad polarity cell).

    The first non-blank polarity cell, stripped, decides when there is one:
    "+", "-" or U+2212 give that sign; any other text gives (None, text), an
    unsigned row the caller warns about. Otherwise the Kumu Label decides,
    as R's import_label_polarity: its first character after stripping, "+"
    or "-" (and U+2212, a SESPy divergence); anything else, or no Label,
    gives (None, None): no explicit sign."""
    cell = _pick(row, CONN_POLARITY_COLS, default="", skip_blank=True)
    if cell != "":
        text = str(cell).strip()
        sign = _sign_of(text)
        return (sign, None) if sign else (None, text)
    label = str(_pick(row, CONN_LABEL_COLS, default="")).strip()
    return _sign_of(label[:1]), None


def _resolve_sheet(workbook: pd.ExcelFile, candidates: Sequence[str]) -> str | None:
    """Find the first matching sheet name (case-insensitive)."""
    sheet_lower = {name.lower(): name for name in workbook.sheet_names}
    for c in candidates:
        if c.lower() in sheet_lower:
            return sheet_lower[c.lower()]
    return None


def fcm_weight_to_fields(weight: float) -> tuple[str | None, str]:
    """Map a signed FCM weight to (polarity, strength). Sign → polarity;
    |weight| (clamped to [0, 1]) → weak/medium/strong by the 1/3, 2/3
    thresholds. weight 0 → (None, 'weak'): 0 has no sign (#41);
    |weight| > 1 → clamped to 'strong'. Pure."""
    polarity = None if weight == 0 else ("+" if weight > 0 else "-")
    mag = min(abs(weight), 1.0)
    strength = "weak" if mag <= 1 / 3 else ("medium" if mag <= 2 / 3 else "strong")
    return polarity, strength


def _try_float(value) -> float | None:
    """Return `value` as a finite float, or None if it is not numeric
    (empty/text/None/NaN/inf). Used to detect an FCM weight cell."""
    try:
        f = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return f if math.isfinite(f) else None


def _confidence_cell(raw: Any, where: str, errors: list[str]) -> int:
    """A confidence cell as an int, 3 when blank. A cell int() cannot read
    ("high", infinity) is reported in `errors` instead of raising."""
    if raw is None or str(raw).strip() == "":
        return 3
    try:
        return int(raw)
    except (TypeError, ValueError, OverflowError):
        errors.append(f"{where}: invalid confidence {raw!r} (expected a whole number from 1 to 5)")
        return 3


def parse_excel(path: Path | str) -> ValidationResult:
    """Parse an .xlsx into a `Project`. Returns `ValidationResult`:
    * `result.valid` — schema check passed
    * `result.project` — populated Project (only if valid)
    * `result.errors` — list of string errors (e.g. missing sheets, bad refs)
    * `result.unsigned` — rows without a sign (#41), left out of the project
    * `result.warnings` — non-fatal notes (sign conflicts, ignored cells)
    """
    path = Path(path)
    if not path.exists():
        return ValidationResult(False, [f"File not found: {path.name}"])

    try:
        workbook = pd.ExcelFile(path, engine="openpyxl")
    except Exception as e:
        return ValidationResult(False, [f"Cannot open Excel file: {e}"])

    elements_sheet = _resolve_sheet(workbook, ELEMENTS_SHEET_NAMES)
    connections_sheet = _resolve_sheet(workbook, CONNECTIONS_SHEET_NAMES)

    errors: list[str] = []
    if elements_sheet is None:
        errors.append(
            f"No elements sheet found. Expected one of: {ELEMENTS_SHEET_NAMES}"
        )
    if connections_sheet is None:
        errors.append(
            f"No connections sheet found. Expected one of: {CONNECTIONS_SHEET_NAMES}"
        )
    if errors:
        return ValidationResult(False, errors)

    elements_df = pd.read_excel(workbook, sheet_name=elements_sheet)
    # Biomass cells too: TRUE must stay a bool so it can be refused.
    _raw_cells(workbook, elements_sheet, elements_df, ELEMENT_BIOMASS_COLS)
    # Magnitude columns keep their cell types: pandas would turn a column
    # mixing TRUE and 0.5 into 1.0/0.5 and so accept TRUE as 1.0.
    assert connections_sheet is not None          # an error above returned otherwise
    connections_df = pd.read_excel(workbook, sheet_name=connections_sheet)
    _raw_cells(workbook, connections_sheet, connections_df, CONN_MAGNITUDE_COLS)

    elements: list[Element] = []
    bad_biomass: list[str] = []
    for i, row in elements_df.iterrows():
        eid = _pick(row, ELEMENT_ID_COLS)
        if eid == "":
            errors.append(f"Elements row {i + 2}: missing id")
            continue
        el_conf = _pick(row, ELEMENT_CONF_COLS, default=3)
        # Resolved before the payload is built: validation would reject
        # "driver" or "Measure".
        el_type, r_extra = _resolve_type(_pick(row, ELEMENT_TYPE_COLS, default=""))
        raw_bio = _pick(row, ELEMENT_BIOMASS_COLS, default=None)
        biomass: float | None = None
        if raw_bio is not None and str(raw_bio).strip() != "":
            val = (None if isinstance(raw_bio, (bool, np.bool_))
                   else _try_float(raw_bio))
            if val is not None and val >= 0:
                biomass = val
            else:
                bad_biomass.append(f"row {i + 2} ({raw_bio!r})")
        elements.append(Element(
            id=str(eid),
            label=str(_pick(row, ELEMENT_LABEL_COLS, default=eid)),
            type=el_type,
            description=str(_pick(row, ELEMENT_DESC_COLS, default="")),
            confidence=_confidence_cell(el_conf, f"Elements row {i + 2}", errors),
            r_extra=r_extra,
            biomass=biomass,
            **{f: indicator_text(_pick_casefold(row, header, default=None))
               for f, header in ELEMENT_INDICATOR_COLS.items()},
        ))

    connections: list[Connection] = []
    sign_warnings: list[str] = []
    for i, row in connections_df.iterrows():
        src = _pick(row, CONN_SOURCE_COLS)
        tgt = _pick(row, CONN_TARGET_COLS)
        if src == "" or tgt == "":
            errors.append(f"Connections row {i + 2}: missing source/target")
            continue
        raw_strength = _pick(row, CONN_STRENGTH_COLS, default="")
        fcm = _try_float(raw_strength)
        if fcm is not None:                       # a numeric Strength sets the strength
            fcm_sign, strength = fcm_weight_to_fields(fcm)
        else:
            fcm_sign, strength = None, str(raw_strength) or "medium"
        # #41: an explicit sign (polarity cell, else signed Label) first; a
        # non-zero numeric Strength only without one. No evidence → None.
        explicit, bad_cell = _row_polarity(row)
        polarity: str | None
        if bad_cell is not None:
            polarity = None
            sign_warnings.append(
                f"Connections row {i + 2}: polarity {bad_cell!r} is not "
                "'+' or '-'; the connection has no sign.")
        elif explicit is not None:
            polarity = explicit
            if fcm_sign is not None and fcm_sign != explicit:
                sign_warnings.append(
                    f"Connections row {i + 2}: sign {explicit!r} kept; the "
                    f"numeric Strength {raw_strength!r} has the other sign.")
        else:
            polarity = fcm_sign
        raw_mag = _pick(row, CONN_MAGNITUDE_COLS, default="")
        weight: float | None = None
        if str(raw_mag).strip() != "":
            mag = None if isinstance(raw_mag, (bool, np.bool_)) else _try_float(raw_mag)
            if mag is not None and mag >= 0:
                weight = mag
            else:
                errors.append(
                    f"Connections row {i + 2}: invalid magnitude {raw_mag!r} "
                    "(expected a finite number >= 0)"
                )
        conn_conf = _pick(row, CONN_CONF_COLS, default=3)
        connections.append(Connection(
            source=str(src),
            target=str(tgt),
            # None: validate_project_payload leaves the row out of the
            # project and returns it in `unsigned`, at its row position.
            polarity=polarity,  # type: ignore[arg-type]
            strength=strength,
            confidence=_confidence_cell(conn_conf, f"Connections row {i + 2}", errors),
            delay=normalize_delay(_pick(row, CONN_DELAY_COLS, default="immediate")),
            # An empty/NaN cell is "" (as for element descriptions), so one
            # numeric cell never fails a whole workbook.
            description=str(_pick(row, CONN_DESC_COLS, default="")),
            weight=weight,
        ))

    if errors:
        return ValidationResult(False, errors)

    # Build the same dict shape the JSON loader uses, then run it through
    # the shared validator so a bad Excel file fails the same way a bad
    # JSON file does (dangling refs, duplicate ids, etc.)
    payload = {
        "metadata": {
            "name": path.stem,
            "description": f"Imported from {path.name}",
            # Stamped current: from schema 11 a connection's weight is honoured.
            "schema_version": PROJECT_SCHEMA_VERSION,
        },
        "isa_data": {
            "elements":    [e.__dict__ for e in elements],
            "connections": [c.__dict__ for c in connections],
        },
    }
    result = validate_project_payload(payload)
    result.warnings.extend(sign_warnings)
    if bad_biomass:
        result.warnings.append(
            f"Elements: biomass ignored in {', '.join(bad_biomass)} "
            "(expected a number >= 0); those elements have no biomass.")
    return result
