"""Build SESPy's MarineSABRES template gallery from R's curated templates (P2).

`sync()` reads the 7 R `*_SES_Template.json` files (from an R git checkout
with `git show`, or from the pinned fixtures under tests/parity/), converts
them with P1a's mapper, and produces the shipped projects and
`catalogue.json` under sespy/templates/marinesabres/. When it reads from R it
also produces the fixtures, the pin (tests/parity/r_sync.json) and the
generated block of docs/parity/R_SYNC.md. Everything is built in memory
first: any failure writes nothing.

Every SESPy data file is read and written under `repo_root`, so tests point
it at a tmp_path copy; code and constants (the mapper, regional_seas.json)
come from the imported package. Shiny-free, no clock, no logging: the caller
prints `SyncResult.lines`.

R reference: functions/template_loader.R:359-371 (v1.33.0) for the category
rule (ported in `determine_category`, guarded by
tests/parity/test_r_category_parity.py).
"""
from __future__ import annotations

import gzip
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .r_sync import sha256_norm, sha256_text_norm
from .r_template_mapper import ConversionReport, convert_r_template
from .regional_seas import get_regional_seas

STEMS = ("Aquaculture", "Caribbean", "ClimateChange", "Fisheries",
         "OffshoreWind", "Pollution", "Tourism")
TEMPLATE_FILES = tuple(f"{s}_SES_Template.json" for s in STEMS)
SUFFIX = " (MarineSABRES)"
OUT_DIR = "sespy/templates/marinesabres"
CATALOGUE_PATH = f"{OUT_DIR}/catalogue.json"
PIN_PATH = "tests/parity/r_sync.json"
MD_PATH = "docs/parity/R_SYNC.md"
BEGIN, END = "<!-- r-sync:begin -->", "<!-- r-sync:end -->"
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+$")

# P1b: R sources the register / stakeholder ports are checked against
# (fixtures only, never shipped), and the R translation files whose key
# subsets ship as sespy/translations/modules/<stem>.json (spec §7, §9).
R_SOURCES = ("constants.R", "functions/response_measures_schema.R",
             "functions/stakeholder_schema.R")
VENDORED_DIR = "sespy/translations/modules"
# File stem -> key prefixes to vendor (empty tuple = the whole file).
TRANSLATION_SUBSETS: dict[str, tuple[str, ...]] = {
    "response_measures": (),
    "response_governance": (),
    "wp5_vocabulary": ("modules.wp5_vocabulary.instrument.", "modules.wp5_vocabulary.measure.",
                       "modules.wp5_vocabulary.tenet."),
    "wp5_scenarios": ("modules.wp5_scenarios.pestle.",),
    "wp5_governance": ("modules.wp5_governance.role.", "modules.wp5_governance.ne_roles"),
    "indicator_registry": ("modules.indicator_registry.policy_target",
                           "modules.indicator_registry.field_"),
    # K1: knowledge-base wizard and report labels.
    "isa_data_entry": ("modules.isa.ai_assistant.from_knowledge_database",
                       "modules.isa.ai_assistant.governance_suggestion_tooltip",
                       "modules.isa.ai_assistant.socioeconomic_suggestion_tooltip",
                       "modules.isa.ai_assistant.tailored_for",
                       "modules.isa.ai_assistant.eu_member_states",
                       "modules.isa.ai_assistant.non_eu_countries",
                       "modules.isa.ai_assistant.skip_this_question"),
    "report_context": ("modules.report_context.include_context",),
}
_TR_PREFIX = "translations/modules/"

# K1: R sources the knowledge-base ports are checked against (fixtures only).
K1_R_SOURCES = ("functions/ses_knowledge_db_loader.R", "modules/ai_isa_knowledge_base.R",
                "functions/country_governance_loader.R", "functions/kb_report_helpers.R",
                "functions/report_generation.R")
# K1b: R sources the connection scorer is checked against (hashed, not parsed).
K1B_R_SOURCES = ("data/ses_connection_knowledge_base.R",
                 "modules/ai_isa/connection_generator.R")
# K1: R data files SESPy ships and reads at runtime (R path -> vendored target),
# the manifest that records their hashes, and the local captured fixtures
# whose r_tag must equal the pinned tag.
RUNTIME_INPUTS: dict[str, str] = {
    "data/ses_knowledge_db.json": "sespy/data/r_kb/ses_knowledge_db.json",
    "data/country_governance_db.json": "sespy/data/r_kb/country_governance_db.json",
}
# K1b: runtime files generated from R by a script (script -> output). They are
# read from the repo in both sync modes (R has no such file in git), hashed into
# the manifest and the pin, and their r_tag must equal the pinned tag.
GENERATED_RUNTIME: dict[str, str] = {
    "scripts/export_r_connection_db.R": "sespy/data/r_kb/ses_connection_db.json",
}
MANIFEST_PATH = "sespy/data/r_kb/manifest.json"
LOCAL_PINS: tuple[str, ...] = (
    *(f"tests/parity/r_fixtures/k1/{n}.json.gz"
      for n in ("lookup", "suggestions_grid", "habitat_specific", "countries", "report")),
    *(f"tests/parity/r_fixtures/k1b/{n}.json.gz"
      for n in ("connections", "lookup", "polarity")))
# Inputs retired from the pin. Edited deliberately at a re-pin that drops an
# input; never derived, or the build_pin guard would be vacuous.
REMOVED_INPUTS: frozenset[str] = frozenset()

# R app path -> fixture path under repo_root (spec §3.2, §3.3 step 6). A
# template added or removed in R is a deliberate change to this list.
INPUTS: dict[str, str] = {
    **{f"data/{f}": f"tests/parity/r_templates/{f}" for f in TEMPLATE_FILES},
    "functions/dapsiwrm_connection_rules.R": "tests/parity/r_rules/dapsiwrm_connection_rules.R",
    "functions/template_loader.R": "tests/parity/r_source/template_loader.R",
    **{p: f"tests/parity/r_source/{p.rsplit('/', 1)[-1]}" for p in (*R_SOURCES, *K1_R_SOURCES, *K1B_R_SOURCES)},
    **{f"{_TR_PREFIX}{s}.json": f"tests/parity/r_translations/{s}.json"
       for s in TRANSLATION_SUBSETS},
}

# Port of R's .determine_template_category, in R's order (first match wins).
CATEGORY_NULL = "General"          # main_issues is NULL
CATEGORY_MULTI = "Multi-Stressor"  # more than one issue
CATEGORY_FALLBACK = "General"      # no rule matched
CATEGORY_RULES: tuple[tuple[str, str], ...] = (
    ("fish", "Extraction"),
    ("touris", "Recreation"),
    ("aqua|farm", "Production"),
    ("pollut|contamin", "Pollution"),
    ("climat|warm|sea level", "Climate"),
    ("wind|energy", "Energy"),
)
DEFAULT_COMPLEXITY = "simple"      # R's stated default

CATALOGUE_KEYS = ("file", "name", "description", "category", "complexity",
                  "version", "regional_sea_label", "source", "usage_notes",
                  "element_count", "connection_count")
ALWAYS_NON_EMPTY = ("file", "name", "description", "category", "complexity",
                    "version")
_WARNING_SORT_FIELDS = ("template", "kind", "from", "to", "text")


@dataclass(frozen=True)
class SyncResult:
    code: int
    lines: list[str] = field(default_factory=list)


# ---- catalogue fields (spec §4) -------------------------------------------

def determine_category(raw: dict) -> str:
    """R `.determine_template_category`: NULL main_issues -> General; more
    than one issue -> Multi-Stressor; else the first matching rule
    (unanchored, case-insensitive); else General. A scalar counts as one
    issue; an empty list falls through to General."""
    rc = raw.get("regional_context")
    issues = rc.get("main_issues") if isinstance(rc, dict) else None
    if issues is None:
        return CATEGORY_NULL
    if not isinstance(issues, list):
        issues = [issues]
    if len(issues) > 1:
        return CATEGORY_MULTI
    for pattern, category in CATEGORY_RULES:
        if any(re.search(pattern, str(i), re.IGNORECASE) for i in issues):
            return category
    return CATEGORY_FALLBACK


def regional_sea_label(slug: str, raw: dict) -> str:
    """Display label for a card: the regional-seas name for a known slug, an
    unknown slug title-cased, else R's `regional_context.region` text."""
    if slug:
        seas = get_regional_seas()
        if slug in seas:
            return seas[slug]["name"]
        return slug.replace("_", " ").title()
    rc = raw.get("regional_context")
    region = rc.get("region") if isinstance(rc, dict) else None
    return region if isinstance(region, str) and region.strip() else ""


def complexity_of(raw: dict) -> str:
    """R `complexity`; absent, null or "" -> "simple"."""
    value = raw.get("complexity")
    return DEFAULT_COMPLEXITY if value is None or value == "" else str(value)


def _text(value: Any) -> str:
    return "" if value is None else str(value)


# ---- warnings ---------------------------------------------------------------

def warning_entries(stem: str, report: ConversionReport) -> list[dict[str, str]]:
    """One entry per off-rule link / type mismatch, scoped to the template
    (ids like D001 repeat across templates)."""
    out = [{"template": stem, "kind": "off_rule_link", "from": a, "to": b}
           for a, b in report.off_rule_links]
    out += [{"template": stem, "kind": "type_mismatch", "text": m}
            for m in report.type_mismatches]
    return out


def warning_sort_key(entry: dict) -> tuple[str, ...]:
    return tuple(str(entry.get(k, "")) for k in _WARNING_SORT_FIELDS)


def format_warning(entry: dict) -> str:
    if entry.get("kind") == "off_rule_link":
        return f"{entry['template']}: off_rule_link {entry['from']} -> {entry['to']}"
    return f"{entry.get('template')}: {entry.get('kind')} {entry.get('text', '')}"


# ---- build (pure) -----------------------------------------------------------

def build_outputs(raw_by_file: dict[str, dict], *, r_tag: str, r_commit: str
                  ) -> tuple[dict[str, bytes], list[dict[str, str]], list[str]]:
    """Convert the 7 templates and build the catalogue, in memory.

    Returns (outputs {repo-relative path: bytes}, warning entries, errors).
    A mapper ValueError propagates; errors lists empty always-non-empty
    catalogue fields."""
    outputs: dict[str, bytes] = {}
    warnings: list[dict[str, str]] = []
    entries: list[dict[str, Any]] = []
    for fname in TEMPLATE_FILES:
        raw = raw_by_file[fname]
        stem = fname[: -len(".json")]
        project, report = convert_r_template(raw, key=stem)
        warnings += warning_entries(stem, report)
        md = project.metadata
        md.name = md.name + SUFFIX      # the mapper already applied R's fallbacks
        # to_json, never project_to_bytes/save_project_atomic: those stamp
        # modified_at with the clock. LF only; write_bytes, never write_text.
        # Shipped templates carry no connection weights, so they stay stamped
        # schema 9 / 1.16.0 and stay readable by 1.16.0+ (schema 10 adds only
        # Connection.weight). Pinned here, not by hand-editing the shipped files.
        doc = project.to_dict()
        doc["metadata"]["schema_version"] = 9
        doc["metadata"]["min_sespy_version"] = "1.16.0"
        outputs[f"{OUT_DIR}/{fname}"] = (
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        meta = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
        entries.append({
            "file": fname,
            "name": md.name,
            "description": md.description,
            "category": determine_category(raw),
            "complexity": complexity_of(raw),
            "version": md.r_template_version,
            "regional_sea_label": regional_sea_label(md.regional_sea, raw),
            "source": _text(meta.get("source")),
            "usage_notes": _text(raw.get("usage_notes")),
            "element_count": project.isa_data.element_count(),
            "connection_count": project.isa_data.connection_count(),
        })
    errors: list[str] = []
    for e in entries:
        errors += [f"{e['file']}: empty {k}" for k in ALWAYS_NON_EMPTY if not e[k]]
        errors += [f"{e['file']}: {k} is 0" for k in ("element_count", "connection_count")
                   if e[k] <= 0]
    entries.sort(key=lambda e: e["name"].casefold())
    catalogue = {"r_tag": r_tag, "r_commit": r_commit, "templates": entries}
    outputs[CATALOGUE_PATH] = (
        json.dumps(catalogue, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return outputs, warnings, errors


def build_vendored_translations(raw_by_stem: dict[str, Any]
                                ) -> tuple[dict[str, bytes], list[str]]:
    """The shipped R key subsets (P1b spec §7), in memory.

    Each output is {"languages": R's list, "translation": the selected keys
    in R's order}, indent=2, ensure_ascii=False, LF, newline-terminated.
    Returns (outputs, errors); a prefix that selects no key is an error, so a
    renamed R key family surfaces at re-pin instead of shipping fewer labels."""
    outputs: dict[str, bytes] = {}
    errors: list[str] = []
    for stem, prefixes in TRANSLATION_SUBSETS.items():
        src = f"{_TR_PREFIX}{stem}.json"
        raw = raw_by_stem[stem]
        tr = raw.get("translation") if isinstance(raw, dict) else None
        if not isinstance(tr, dict):
            errors.append(f"{src}: no translation object")
            continue
        selected = {k: v for k, v in tr.items() if not prefixes or k.startswith(prefixes)}
        errors += [f"{src}: prefix {p!r} selects no key" for p in prefixes
                   if not any(k.startswith(p) for k in selected)]
        doc = {"languages": raw.get("languages", []), "translation": selected}
        outputs[f"{VENDORED_DIR}/{stem}.json"] = (
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return outputs, errors


def render_block(r_tag: str, r_commit: str, files: dict[str, str],
                 accepted: list[dict]) -> str:
    """The generated R_SYNC.md block (without the surrounding newlines)."""
    rows = "\n".join(f"| `{p}` | `{h}` |" for p, h in sorted(files.items()))
    if accepted:
        tail = "**Accepted sync warnings:**\n" + "\n".join(
            f"- {format_warning(w)}" for w in accepted)
    else:
        tail = "**Accepted sync warnings:** none."
    return (f"- **R release:** MarineSABRES_SES_Shiny **{r_tag}**, commit `{r_commit}`.\n"
            f"\n| File | Hash |\n|---|---|\n{rows}\n\n{tail}")


def splice_block(md: str, block: str) -> str:
    """Replace everything between the markers with "\\n" + block + "\\n".
    Raises ValueError unless there is exactly one BEGIN before one END."""
    md = md.replace("\r\n", "\n")
    if md.count(BEGIN) != 1 or md.count(END) != 1 or md.index(BEGIN) > md.index(END):
        raise ValueError(f"{MD_PATH}: needs exactly one {BEGIN} before one {END}")
    start = md.index(BEGIN) + len(BEGIN)
    return md[:start] + "\n" + block + "\n" + md[md.index(END):]


# ---- I/O ----------------------------------------------------------------------

def _git(r_root: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", "-c", "core.longpaths=true", "-C", str(r_root), *args],
        check=True, capture_output=True).stdout


def _hash(rel: str, data: bytes) -> str:
    text = data.decode("utf-8-sig")
    return sha256_norm(json.loads(text)) if rel.endswith(".json") else sha256_text_norm(text)


def _same(path: Path, data: bytes) -> bool:
    """--check comparison: JSON parsed, text with CRLF -> LF."""
    if not path.is_file():
        return False
    disk = path.read_bytes().decode("utf-8-sig")
    new = data.decode("utf-8-sig")
    if path.suffix == ".json":
        try:
            return json.loads(disk) == json.loads(new)
        except ValueError:
            return False
    return disk.replace("\r\n", "\n") == new.replace("\r\n", "\n")


def hash_local_pin(path: Path) -> str:
    """Hash of a gzipped JSON fixture: the parsed content, so gzip mtime and
    compression level never reach it."""
    return sha256_norm(json.loads(gzip.decompress(Path(path).read_bytes())))


def _gz_doc(path: Path) -> Any:
    return json.loads(gzip.decompress(Path(path).read_bytes()))


def fixture_r_tag(path: Path) -> str:
    """The top-level r_tag of a gunzipped fixture; "" when absent."""
    doc = _gz_doc(path)
    tag = doc.get("r_tag") if isinstance(doc, dict) else None
    return tag if isinstance(tag, str) else ""


def _local_pin_hashes(repo_root: Path, r_tag: str) -> tuple[dict[str, str], list[str]]:
    """Gunzip each local pin once; return ({path: hash}, errors). A fixture
    whose r_tag differs from `r_tag`, or that cannot be read, is an error."""
    hashes: dict[str, str] = {}
    errors: list[str] = []
    for rel in LOCAL_PINS:
        try:
            doc = _gz_doc(repo_root / rel)
        except (OSError, EOFError, ValueError) as e:
            errors.append(f"cannot read {rel}: {type(e).__name__}: {e}")
            continue
        tag = doc.get("r_tag") if isinstance(doc, dict) else None
        if tag != r_tag:
            errors.append(f"{rel}: r_tag {tag!r} does not match the target {r_tag!r}; "
                          "recapture the fixture first")
            continue
        hashes[rel] = sha256_norm(doc)
    return hashes, errors


def _generated_hashes(repo_root: Path, r_tag: str) -> tuple[dict[str, str], list[str]]:
    """Hash each generated runtime file, read from the repo. One whose r_tag
    differs from `r_tag`, or that cannot be read, is an error."""
    hashes: dict[str, str] = {}
    errors: list[str] = []
    for rel in GENERATED_RUNTIME.values():
        try:
            doc = _read_json(repo_root / rel)
        except (OSError, ValueError) as e:
            errors.append(f"cannot read {rel}: {type(e).__name__}: {e}")
            continue
        tag = doc.get("r_tag") if isinstance(doc, dict) else None
        if tag != r_tag:
            errors.append(f"{rel}: r_tag {tag!r} does not match the target {r_tag!r}; "
                          f"rerun the exporter ({_script_for(rel)}) first")
            continue
        hashes[rel] = sha256_norm(doc)
    return hashes, errors


def _script_for(target: str) -> str:
    return next(s for s, t in GENERATED_RUNTIME.items() if t == target)


def build_manifest(r_tag: str, r_commit: str, runtime_hashes: dict[str, str]) -> bytes:
    """manifest.json: the release plus each vendored runtime file's hash,
    keyed by basename. indent=2, LF, newline-terminated."""
    files = {p.rsplit("/", 1)[-1]: h for p, h in sorted(runtime_hashes.items())}
    doc = {"r_tag": r_tag, "r_commit": r_commit, "files": files}
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def build_pin(pin_old: dict, files_new: dict[str, str], warnings_new: list[dict], *,
              r_tag: str, r_commit: str,
              removed_inputs: frozenset[str] = frozenset()) -> dict:
    """The new pin. Raises ValueError when a previously pinned path is
    neither in `files_new` nor a declared removal: a retired input must be a
    deliberate edit. Accepted warnings are regenerated from this run."""
    dropped = set(pin_old.get("files", {})) - set(files_new) - set(removed_inputs)
    if dropped:
        raise ValueError("pinned path(s) dropped without being declared removed: "
                         + ", ".join(sorted(dropped)))
    accepted: list[dict] = []
    for w in sorted(warnings_new, key=warning_sort_key):
        if w not in accepted:
            accepted.append(w)
    return {"r_tag": r_tag, "r_commit": r_commit,
            "files": dict(sorted(files_new.items())), "accepted_warnings": accepted}


def _read_json(path: Path) -> Any:
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def sync(*, repo_root: Path, r_root: Path | None = None, rev: str | None = None,
         from_fixtures: bool = False, check: bool = False,
         accept_warnings: bool = False) -> SyncResult:
    """Spec §3.3. Exit code 0 = written (or, with check, no drift)."""
    repo_root = Path(repo_root)
    if from_fixtures and accept_warnings:
        return SyncResult(1, ["--accept-warnings needs --r-root: fixture mode never "
                              "writes tests/parity/r_sync.json, so the acceptance would be lost"])
    if from_fixtures and (r_root is not None or rev is not None):
        return SyncResult(1, ["--from-fixtures takes neither --r-root nor --rev"])
    if not from_fixtures and r_root is None:
        return SyncResult(1, ["--r-root is required unless --from-fixtures"])
    try:
        pin_old = _read_json(repo_root / PIN_PATH)
    except (OSError, ValueError) as e:
        return SyncResult(1, [f"cannot read {PIN_PATH}: {e}"])
    if not (isinstance(pin_old, dict)
            and all(isinstance(pin_old.get(k), str) and pin_old[k] for k in ("r_tag", "r_commit"))
            and isinstance(pin_old.get("files", {}), dict)
            and isinstance(pin_old.get("accepted_warnings", []), list)
            and all(isinstance(w, dict) for w in pin_old.get("accepted_warnings", []))):
        return SyncResult(1, [f"{PIN_PATH}: needs non-empty string r_tag and r_commit, "
                              "a files object and an accepted_warnings list of objects"])
    accepted_old = list(pin_old.get("accepted_warnings", []))

    raw_bytes: dict[str, bytes] = {}
    if from_fixtures:
        r_tag, r_commit = pin_old["r_tag"], pin_old["r_commit"]
    else:
        r_tag = rev if rev is not None else pin_old["r_tag"]
        if not TAG_RE.fullmatch(r_tag):        # fullmatch: "$" alone accepts a trailing "\n"
            return SyncResult(1, [f"--rev must be a release tag like v1.31.0, got {r_tag!r}"])
    # K1: the local captured fixtures must belong to the target release; this
    # runs before any input is read.
    local_hashes, pin_errors = _local_pin_hashes(repo_root, r_tag)
    gen_hashes, gen_errors = _generated_hashes(repo_root, r_tag)
    pin_errors += gen_errors
    if pin_errors:
        return SyncResult(1, pin_errors)
    if from_fixtures:
        for r_path, fixture in INPUTS.items():
            # Templates and translation subsets are converted, so fixture mode
            # reads them; the .R fixtures are only hashed (git mode).
            if r_path.startswith(("data/", _TR_PREFIX)):
                try:
                    raw_bytes[r_path] = (repo_root / fixture).read_bytes()
                except OSError as e:
                    return SyncResult(1, [f"cannot read {fixture}: {e}"])
        for r_path, target in RUNTIME_INPUTS.items():
            try:
                raw_bytes[r_path] = (repo_root / target).read_bytes()
            except OSError as e:
                return SyncResult(1, [f"cannot read {target}: {e}"])
    else:
        try:
            prefix = _git(r_root, "rev-parse", "--show-prefix").decode().strip()
            r_commit = _git(r_root, "rev-parse", "--short=7", f"{r_tag}^{{commit}}").decode().strip()
        except (subprocess.CalledProcessError, OSError) as e:
            detail = e.stderr.decode(errors="replace").strip() if isinstance(
                e, subprocess.CalledProcessError) else str(e)
            return SyncResult(1, [f"git failed for {r_tag}: {detail}"])
        for r_path in (*INPUTS, *RUNTIME_INPUTS):
            try:
                raw_bytes[r_path] = _git(r_root, "show", f"{r_tag}:{prefix}{r_path}")
            except subprocess.CalledProcessError as e:
                return SyncResult(1, [f"git show {r_tag}:{prefix}{r_path} failed: "
                                      f"{e.stderr.decode(errors='replace').strip()}"])

    try:
        raw_by_file = {f: json.loads(raw_bytes[f"data/{f}"].decode("utf-8-sig"))
                       for f in TEMPLATE_FILES}
        outputs, warnings, errors = build_outputs(raw_by_file, r_tag=r_tag, r_commit=r_commit)
        raw_by_stem = {s: json.loads(raw_bytes[f"{_TR_PREFIX}{s}.json"].decode("utf-8-sig"))
                       for s in TRANSLATION_SUBSETS}
        vendored, tr_errors = build_vendored_translations(raw_by_stem)
        outputs.update(vendored)
        errors += tr_errors
        runtime_hashes = {target: _hash(target, raw_bytes[r_path])
                          for r_path, target in RUNTIME_INPUTS.items()}
        runtime_hashes.update(gen_hashes)
        outputs[MANIFEST_PATH] = build_manifest(r_tag, r_commit, runtime_hashes)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        # JSON or mapper error, or a template that is not the expected shape
        # (e.g. not an object): exit 1, never a traceback.
        return SyncResult(1, [f"conversion failed: {type(e).__name__}: {e}"])

    lines: list[str] = []
    unaccepted = [w for w in warnings if w not in accepted_old]
    for w in warnings:
        state = "unaccepted" if w in unaccepted and not accept_warnings else "accepted"
        lines.append(f"warning ({state}): {format_warning(w)}")
    if unaccepted and not accept_warnings:
        errors.append(f"{len(unaccepted)} unaccepted warning(s); review them, "
                      "then rerun with --accept-warnings")
    if errors:
        return SyncResult(1, lines + errors)

    if not from_fixtures:
        files: dict[str, str] = {}
        for r_path, fixture in INPUTS.items():
            outputs[fixture] = raw_bytes[r_path]            # raw bytes as read
            files[fixture] = _hash(fixture, raw_bytes[r_path])
        for r_path, target in RUNTIME_INPUTS.items():
            outputs[target] = raw_bytes[r_path]             # raw bytes as read
            files[target] = runtime_hashes[target]
        files.update(gen_hashes)
        files[MANIFEST_PATH] = _hash(MANIFEST_PATH, outputs[MANIFEST_PATH])
        files.update(local_hashes)
        for path, new_hash in files.items():
            old = pin_old.get("files", {}).get(path)
            if old != new_hash:
                lines.append(f"hash {path}: {old or '(none)'} -> {new_hash}")
        try:
            pin_new = build_pin(pin_old, files, warnings, r_tag=r_tag, r_commit=r_commit,
                                removed_inputs=REMOVED_INPUTS)
        except ValueError as e:
            return SyncResult(1, lines + [str(e)])
        accepted_new = pin_new["accepted_warnings"]
        outputs[PIN_PATH] = (json.dumps(pin_new, indent=2, ensure_ascii=False)
                             + "\n").encode("utf-8")
        try:
            md_old = (repo_root / MD_PATH).read_bytes().decode("utf-8-sig")
            md_new = splice_block(md_old, render_block(r_tag, r_commit, files, accepted_new))
        except (OSError, ValueError) as e:
            return SyncResult(1, lines + [str(e)])
        outputs[MD_PATH] = md_new.encode("utf-8")

    if check:
        differing = [p for p, data in outputs.items() if not _same(repo_root / p, data)]
        if from_fixtures:        # the pin is not rebuilt here, so compare the local pins to it
            differing += [p for p, h in {**local_hashes, **gen_hashes}.items()
                          if pin_old.get("files", {}).get(p) != h]
        lines += [f"differs: {p}" for p in differing]
        return SyncResult(1 if differing else 0, lines)
    for p, data in outputs.items():
        dst = repo_root / p
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        lines.append(f"wrote {p}")
    return SyncResult(0, lines)
