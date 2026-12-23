# Evidenced Polarity in SESPy (R parity)

**Status:** **approved 2026-12-16** (rev 3). Revised for the library/app
split; review round 2 (`review-round-2.md`, self-review) and review round 3
(`review-round-3.md`, independent review of 1a2936e) are applied; the user's
decisions are under "Decisions". Implementation plan:
`docs/superpowers/plans/2026-12-16-evidenced-polarity.md`.
**Issue:** razinkele/SESPy#41.
**History:** rev 1 written 2026-11-19 against the monolith (`main` 0c38fbb,
v1.17.0, schema 9, R pin v1.35.6) and corrected by review round 1
(`review-round-1.md`, 24 findings). Rev 2 re-bases it on the split repos.

**Bases.**
- Library `razinkele/SESPy` (package `sespy`): `main` 15fa804, sespy
  **1.23.1**, project schema **11**, R pin **v1.35.6** (`d1a655a`).
  Open PR #53 (`feat/food-web-biomass`, sespy **1.24.0**) takes schema **12**
  and adds `ValidationResult.warnings`.
- App `razinkele/sespy-app` (package `sespy_app`): `main` eeedf68,
  sespy-app **1.4.2**, pinned to `sespy @ …@v1.23.1` (`pyproject.toml:9`).
  App anchors come from a read-only copy at eeedf68 that was not refreshed
  for this revision; re-check them on the app's `main` before building.
- R `razinkele/SESTool` (`MarineSABRES_SES_Shiny/`): evidenced polarity shipped
  in **v1.36.0** (`a2d4ea7`); latest release **v1.37.16** (`eb7c33d`).

**Targets.** Library: the first minor after #53's 1.24.0, expected
**sespy 1.25.0**. App: the first app minor after the release that pins
sespy 1.24.0. The biomass work claims sespy-app 1.5.0 for that pin
(`docs/food-web-biomass` plan, Task 13), so this is **sespy-app 1.6.0**,
pinning the library release. The numbers below assume 1.25.0 / 1.6.0.
R pin **v1.37.16** (D5, see "R pin"). **No schema bump** (D1: the citation
is not saved).

**Authority.** The R design `docs/superpowers/specs/2026-11-17-evidenced-polarity-design.md`
(SESTool, unchanged up to v1.37.16) plus R's post-1.36 changes listed under
"R pin". Where this document is silent, the R design decides; where SESPy has
no counterpart, this document says so.

## Changes since rev 1

- **Split.** Every reference is re-located to the library (`sespy/…`, this
  repo) or the app (`sespy_app/…`, sespy-app repo) with current line anchors
  (table "Where SESPy invents a sign today"). The work is split into a
  library part (L1-L10) and an app part (A1-A9).
  Rev 3 (review round 3) is summarised in `review-round-3.md`: wizard Back
  keeps picks, an import counter per upload, explicit signs beat a numeric
  Strength, one load/write rule for non-`+`/`-` values, null ratings and
  history-free consensus ties, D3 stated as an exception, a "Divergences
  from R" section. The library releases first;
  the app pins it.
- **Translations live in the library** (`sespy/translations/core.json`; the
  app reads them from the installed package, `tests/_paths.py`), so all new
  keys, in 9 languages, ship in the library release even though the app uses
  them.
- **Versions.** Target sespy 1.25.0 (was 1.18.0) after #53's 1.24.0;
  sespy-app 1.6.0 (1.5.0 is the biomass release). Schema stays at whatever is current (12 after #53): no
  new serialised field (D1).
- **R pin** v1.37.16 instead of v1.36.3. The polarity code is identical from
  v1.36.0 to v1.37.16 except the 1.37.5 "Remove this link" row option, which
  this design now ports. The pin move touches both repos (fixture copies and
  hard-coded tags in the app).
- **Load-side carrier.** The count of connections left out on load now has a
  defined home (`Project.unsigned_on_load`), reachable from `load_project`,
  `read_autosave`, `Project.from_dict` (MosaicSES) and the import parsers.
- **New since rev 1 in SESPy:** `Connection.weight` (schema 11, Excel
  magnitude column) must survive the choose-signs step and is never a sign;
  the food-web derived graph and loop polarity `"0"` are listed as derived,
  never persisted. "FCM weight" now always means the numeric Strength cell, never
  `Connection.weight`.
- **Templates.** `r_template_mapper` runs only at sync time; the coverage
  test now targets the 11 shipped JSON templates (library) and the app's
  `data/sample_ses.json` (app).
- **Wizard review state** now also follows R 1.37.2/1.37.5: state keyed by
  connection, never by row position, and generation-numbered ids for every
  rebuilt row input (not only the pickers).
- **MosaicSES** re-located (checkout 850ea39): it embeds the app's Standard
  Entry through `multises_app/sespy_ui.py`; its own sign defaults moved to
  `multises/bowtie_bridge.py:268-273, 852`.
- **Decisions** (D1-D7) replace the open questions: D1, D2, D4, D5 decided
  by the user on 2026-12-15; D3, D6, D7 recommended, then approved by the
  user with rev 3 on 2026-12-16.
- **Review round 2** (`review-round-2.md`, 23 findings) is applied: anchor
  fixes, a 9-language R wording test, the one-load lifetime of
  `unsigned_on_load`, the unsigned rationale display, a defined
  old-project regression corpus, the whole Claude sign section, and how the
  "blocks direct import" acceptance item is met.
- **Rules v1.2 numbering**: the `RuleTarget.rule_id` strings follow R's
  renumbered rules (L4).
- **D7**: a newer library meeting an older app fails at import, by design.

## Why

The expert review of the DAPSIWRM framework rules (rules v1.2, "How Polarity
Is Assigned") found that the same category pair can carry either sign
depending on the system and on how each element is phrased. Filling in a
"typical" sign restricts modelling and quietly puts wrong loops into models.
R now fills a sign only from evidence and otherwise makes the user choose
before a connection is accepted. SESPy treats R as the source of truth and
still invents signs in several places (next section).

## Goals

1. No connection enters a SESPy project with a sign the user did not choose,
   unless the sign is evidenced. One deliberate exception, for backward
   compatibility: a saved connection with **no** `polarity` key loads as `+`
   (D3).
2. Every place that creates connections offers a clear, translated way to
   pick the sign, with nothing preselected when there is no evidence.
3. Saved data is unchanged in format: every saved connection still has `+`
   or `-`. There is no new serialised field and no schema bump (D1).
4. Existing saved projects, templates and the sample load unchanged.

## Non-goals

- No third "unknown" polarity in saved projects, exports or analysis.
- No migration: signs already saved stay as they are.
- No change to analysis or simulation code (loops, dynamics, Bayes,
  Monte-Carlo perturbation, food web, propagation), which only ever sees
  saved `+`/`-`.
- No new evidence sources beyond R's. R's only use of knowledge-base
  `references` as evidence is its knowledge-DB seeding branch
  (`modules/ai_isa/connection_generator.R:725-747` at v1.37.16), which the app
  never reaches (its only caller passes no regional sea or habitat). SESPy has
  no counterpart, so the context KB's `references` stay report-only.
- No sign editing for existing connections in the Standard Entry edit panel
  (it edits the description only, `sespy_app/modules/isa_data_entry.py:416-470`).
- Rejecting a bad `Rating.polarity` on load stays a follow-up issue. A
  rating whose polarity is not `+`/`-` no longer counts toward the sign (L8).
- MosaicSES code changes. Its own sign defaults
  (`multises/bowtie_bridge.py:268-273` `_add(..., polarity, ...)` and `:852`
  `polarity="+"`, channel and archetype defaults) are a follow-up issue in the
  MosaicSES repo. See "MosaicSES".
- R 1.37.8 (template links shown as approved) has no SESPy counterpart: the
  wizard review lists only new suggestions. R 1.37.2/1.37.6 (Back keeps the
  review; regenerating keeps work on links whose elements remain) **are**
  ported for sign picks (A3).

## Anti-goals

- A sign control that looks optional but silently becomes `+` (today's
  radios preselect `+`, the wizard switch is boolean, and `or "+"` backs both
  up).
- "Typical: −" hints next to the picker, including signs implied by
  rationale text.

## Where SESPy invents a sign today

Surveyed on library 15fa804 and app eeedf68. "lib" = `razinkele/SESPy`,
"app" = `razinkele/sespy-app`.

| Entry point / item | Today with no evidence | Repo: file and lines |
|---|---|---|
| Standard Entry add link | radio preselects `+`; rule sign seeded on endpoint change, overriding the user; `or "+"` on Add | app: `sespy_app/modules/isa_data_entry.py` L23, L29 (imports), L88-93 (radio), L186-193 (`_seed_polarity`), L494-496 (`or "+"`); lib: `sespy/link_rules.py` L1-2 (docstring), L57-61 `default_polarity`, L69-74 `seed_polarity` |
| Rule table | per-pair `RuleTarget.polarity`; R's per-source `default_polarity` was never ported (comment) | lib: `sespy/constants.py` L203-213 (comment), L216-219 `RuleTarget` |
| Polarity labels | hard-coded English `CONNECTION_POLARITY_LABELS` | lib: `sespy/constants.py` L62-65; used by app `isa_data_entry.py` L23/L91, `rate_connections.py` L13/L195 |
| Wizard, rule-based scorer | KB sign for exact **and** synonym matches; keyword heuristics; final `+` | lib: `sespy/connection_scorer.py` L39-116 (heuristic lists, `_analyze_polarity_phrase`), L118-124 `detect_polarity`, L127-184 `_polarity_from_match`, L187 `_select_verb`, L280-291 (use in `_generate_smart_connections`) |
| KB match | `KBMatch` has no `source` (citation dropped) | lib: `sespy/r_connection_kb.py` L25-29, L169-197 `lookup_knowledge_base`; data `sespy/data/r_kb/ses_connection_db.json` (137 entries, all with `source`) |
| Wizard, Claude backend | the LLM's sign | lib: `sespy/claude_backend.py` L53-57 (`DropReason` incl. `invalid_polarity`), L134-225 `_SYSTEM_PROMPT` (sign rules and worked sign examples L150-164, rubric L169-170, L189, JSON examples L214-219), L255-270 (schema, `polarity` L260, required L266), L408, L430-433, L457 |
| Wizard review / Finish | boolean switch per row (cannot be unset); positional ids | app: `sespy_app/modules/ai_isa_wizard.py` L318-336 `ROW_JS`, L339-413 `_render_suggestions_table` (label L387-388, switch L389, swap L392, accept L398, `data-pol` L404), L513 `_dedup_accepted`, L1112 (suggestions set), L1300-1312 `_apply_row_edits`, L1314-1405 `_on_finish` (dedup L1373, `Connection(...)` L1387-1389, `wizard_active.set(False)` L1401), L1438-1494 step render (reads `wizard_claude_status` L1490) |
| Rate Connections | radio preselects `+`; `or "+"` | app: `sespy_app/modules/rate_connections.py` L194-196, L277 |
| Consensus | majority, tie → `+`; a `null` rating counts as `-` | lib: `sespy/network.py` L1735-1765 (tie L1756-1757) |
| Excel/Kumu import | FCM numeric Strength decides first (0 → `+`); else first polarity cell, stripped, passed through (a non-`+`/`-` value fails the whole workbook in the validator); else Label starting `-`/U+2212 → `-`, anything else `+` | lib: `sespy/excel_import.py` L178-186 `_row_polarity`, L198-206 `fcm_weight_to_fields`, L284-290 (sign decision), L291-301 (magnitude → `weight`), L303-314, L322-334 (payload → `validate_project_payload`) |
| QSEM import | absent/unknown/`neutral` → `+` | lib: `sespy/qsem_import.py` L159; `build_project` L181-195 |
| R template conversion (sync time only) | absent sign → `+` (never fires on the 7 R templates) | lib: `sespy/r_template_mapper.py` L163-165; imported only by `sespy/r_template_catalogue.py` L31 |
| Data model | `Connection.polarity` and `Rating.polarity` default `+`; JSON `null` passes the validator and round-trips as `None`; nothing validates on save | lib: `sespy/data_structure.py` L157-163 (`Rating`), L168-189 (`Connection`), L232-325 `_isa_from_dict`, L328-340 `_connection_to_dict`, L639-676 `Project.to_dict`, L887-896 `ConnectionSuggestion`; `sespy/persistent_storage.py` L33-37, L106-111, L162-188, L191-199, L202-205 |

Places that look like sign sources but are **evidence or derived**, and stay:
`fcm_weight_to_fields` for a non-zero numeric Strength (file evidence);
`recompute_consensus` majority (raters' own choices); `bayesian_consensus`
(`network.py` L1890-1906) and `_perturbed_connections` (L1950-1965), analysis
only; `food_web.py` L260-262 (signs of the derived trophic graph, never
persisted); `network.py` L1058 and L1095 (loop polarity, `"0"` = ambiguous,
analysis output).

**No counterpart in SESPy** (checked by grep in both trees):
- R's CLD editor (`modules/cld_visualization_module.R`). SESPy's CLD
  (`sespy_app/modules/cld_visualization.py`) is a read-only pyvis view: no
  manipulation/add-edge code.
- R's graphical SES creator (`modules/graphical_ses_creator_module.R`,
  `graphical_ses_network_builder.R`): no SESPy module.
- R's SES Models library (`modules/ses_models_module.R`): no SESPy module.
- R's adjacency-matrix import and Standard Entry "Linked to" workbooks
  (`functions/matrix_from_linked.R`): SESPy's Excel import reads a
  Connections sheet only.
- R's AI-assistant "Approve all": SESPy's analogue is the single Finish
  (entry point A3).

## What counts as evidence

As R (`functions/polarity_evidence.R`, `evidenced_polarity`):

- the match `r_connection_kb.lookup_knowledge_base` returns (its **single
  best-scoring** match) having `match_quality == "exact"` (both regex
  patterns hit), a `+`/`-` polarity and a non-blank `source`. A higher-scoring
  synonym match means no evidence; do not search for another exact entry.
  Wherever such a sign is shown, its citation is shown as "from: <citation>";
- a sign in a shipped template (the 11 JSON files under `sespy/templates/`)
  or in the app's shipped sample (`data/sample_ses.json`);
- a sign in an imported file: a polarity cell that, stripped, is `+`, `-` or
  U+2212; a Kumu Label that, stripped, starts with `+` (gives `+`) or
  `-`/U+2212 (gives `-`; U+2212 is a SESPy extension, R's
  `import_label_polarity` takes ASCII only); a non-zero FCM numeric Strength;
  a QSEM `positive`/`negative`;
- a sign the user chose earlier, including a rater's own rating.

Not evidence: synonym KB matches, the keyword/phrase heuristics, the rule
table's signs, signs proposed by the Claude backend *(our call, following R's
treatment of ML predictions)*, `Connection.weight` (a magnitude, never
signed), and an FCM Strength of 0.

## Design

### Representation and persistence (library)

A suggested-but-not-accepted connection may carry `polarity = None`. That
state lives only in pending objects (wizard suggestion rows, import rows
awaiting a sign, the Standard Entry form before Add, connections left out on
load). It never reaches `Project.isa_data.connections`.

**Write side (as R).** `Project.to_dict` (`data_structure.py` L639-676) skips
any connection whose polarity is not `+`/`-`, logging an error naming
source→target. `save_project_atomic`, `project_to_bytes`, autosave
(`sespy/autosave.py`, via `save_project_atomic`) and MosaicSES
(`c.project.to_dict()`) all go through it, so none can write `null`. A unit
test covers each of `to_dict`, `save_project_atomic`, `project_to_bytes`,
and that the error log line names the skipped connection.
The skip changes no schema stamp (`out_schema` is chosen from the remaining
connections).

**Load side.** `validate_project_payload` keeps accepting `null` structurally
(as today) and keeps checking a `null`-polarity row's refs, self-loop,
strength, delay, description and weight like any row (a non-null value other
than `+`/`-` stays a validation error there, as today). `_isa_from_dict`
(L232-325) applies the **same rule as the write guard**: any polarity other
than `+`/`-` (`null`, or a bad value reaching `Project.from_dict` directly,
as from MosaicSES) leaves the connection out of `IsaData.connections` with a
warning naming source→target. It returns only `IsaData`, so it gains an
out-parameter, `_isa_from_dict(raw, schema, *, left_out: list[Connection] |
None = None)`: the left-out rows (polarity `None`) are appended to
`left_out` when given. `load_sample` passes none, so it drops and logs.
`Project.from_dict` passes a list and stores it in a new
`Project.unsigned_on_load: list[Connection]` (`field(default_factory=list,
kw_only=True, compare=False)`, never serialised, like `newer_build`). So
`load_project`, `read_autosave`, recent projects, the template loader and
MosaicSES's `Project.from_dict` all see the same thing. `load_sample` (returns
`IsaData`) drops and logs. The list describes one load only:
`Project.replace` (L756-760, `dataclasses.replace`, which would otherwise
copy it), `with_modified_now` and `Project.from_isa` return a project with
an empty list, and the app reads it only at the load sites (A8), so a later
edit never repeats the warning.

- The app shows a translated warning with the count after any load that
  leaves connections out (A8). *(D2, user decision: leave out and warn; no
  picker on load.)*
- Leaving out is permanent once the project is saved or autosaved (the
  write side has nothing to write); the warning says so.
- No SESPy writer has ever written `null`, so this only affects hand-edited
  or foreign files. Autosave recovery and recent projects keep working (they
  no longer face a `None` sign downstream).
- An **absent** `polarity` key keeps today's `+` default: every SESPy writer
  always writes the key, and old files must load unchanged. This is a
  deliberate exception to Goal 1 (D3). Every scanned project, template and
  sample has the key. `_isa_from_dict` counts such connections and logs one
  line per load ("N connections had no polarity key and were loaded as +"),
  so the exception is visible. *(D3, approved.)*

`ValidationResult` (`persistent_storage.py` L33-37, plus `warnings` from #53)
gains `unsigned: list[UnsignedRow]`: the rows left out of `result.project`,
from `project.unsigned_on_load`. `UnsignedRow(position: int, connection:
Connection)` keeps each row's position among the file's connections (A5). The validator never puts `None` into
`project.isa_data.connections`. The importers (L5, L6) use this list.

The `Connection` and `Rating` dataclass defaults stay `+` for internal and
test construction (hundreds of `Connection(...)` calls in the library tests rely on it); no user-facing
path may rely on them, which each entry point enforces and the write guard
backs up.

`ConnectionSuggestion` (`data_structure.py` L887-896; its `source` field is
the element id) gets `polarity: str | None` and a new `polarity_source: str =
""` (the citation, R's name). `KBMatch` gets `source: str` (no clash there;
appended last so positional construction in `lookup_knowledge_base` is the
only change). Both are in-memory only.

**Schema.** None of the above is serialised, so there is **no schema bump**
(D1, user decision: the citation is not saved). R keeps no citation on an accepted connection: its matrix
writer (`modules/ai_isa/data_persistence.R:325-360`) refuses an unsigned
connection and writes only `+strong:4`-style cells. R does save the AI
assistant's pending review state, suggestions with their `polarity_source`
included, for session recovery (`data_persistence.R:22-33, 558-562`); SESPy's
wizard has no saved review state, so there is nothing to port there. The
citation lives only on `ConnectionSuggestion` and disappears when the row is
accepted; `Connection` gains no field and `PROJECT_SCHEMA_VERSION`,
`SCHEMA_MIN_READER` and the `to_dict` `out_schema` chain are untouched.

Signatures: `connection_scorer.detect_polarity(...) -> str | None` (sign only,
as R's `detect_polarity`); `_polarity_from_match(kb) -> tuple[str | None,
str]` (sign, citation); `excel_import.fcm_weight_to_fields(w) -> tuple[str |
None, str]` (0 → `(None, "weak")`); `excel_import._row_polarity(row) -> str |
None`.

### Shared sign picker (app)

One small builder in the app (for example `sespy_app/modules/_sign_picker.py`)
used at every entry point: two choices, reinforcing (+) and opposing (−),
with **nothing selected** unless a sign is evidenced or already chosen, and a
"Choose a sign" prompt while unset. When the sign is KB evidence it shows
"from: <citation>" underneath; the line disappears once the user changes the
sign. Value `"+"`, `"-"` or `None`. Read the Shiny for Python skill references
(see CLAUDE.md: `reactivity.md`, `modules-core.md`, `testing.md`) before
writing it.

- `ui.input_radio_buttons(selected=None)` checks the **first** choice, and
  `update_radio_buttons` drops `selected=None`. The builder must therefore use
  an explicit empty selection (for example a select with an empty first
  choice, or a radio group with a hidden empty option) and must prove with a
  `test_server` test and a Playwright test that (a) the initial render has no
  checked sign and the input reads `None`, and (b) every reset path (after
  Standard Entry Add, after a Rate Connections row change, a new wizard
  suggestion set, a new upload) returns to that state.
- Stale picks: as R (`modules/sign_choice_module.R:44-49`), put a generation
  number in the input ids of any list of pickers that can be rebuilt (import
  rows, wizard rows).
- A list of pickers that offers leaving a row out (the import step) adds a
  per-row "Remove this link" checkbox (R 1.37.5, `sign_choice_module.R`
  `_rm` ids, key `common.polarity.remove_link`). A removed row counts as
  resolved and is left out.
- `CONNECTION_POLARITY_LABELS` (lib `constants.py` L62-65) is deleted in the
  library; its only users are the two app modules, which move to the new keys
  in the same app release. No shim is needed: the server only ever runs the
  library tag the app pins (`deploy/deploy.sh` vendors it), and MosaicSES
  does not import it.

### Translations (library)

All keys go into `sespy/translations/core.json` with all 9 languages (en, es,
fr, de, lt, pt, it, no, el), and ship in sespy 1.25.0. R's wording is
hand-copied under SESPy key names (R's keys sit in `translations/common/`,
outside the sync's `translations/modules/` subsets, `r_template_catalogue.py`
L51-69). All 9 languages of these keys are copied from R, and a library test asserts
that every language string equals R v1.37.16's (the issue's acceptance asks
for R's wording in its 9 languages):

| SESPy key | R key (v1.37.16) | English |
|---|---|---|
| `polarity.reinforcing` | `common.choices.polarity_reinforcing` (`translations/common/choices.json`) | Reinforcing (+) |
| `polarity.opposing` | `common.choices.polarity_opposing` | Opposing (-) |
| `polarity.choose_sign` | `common.polarity.choose_sign` (`translations/common/labels.json`) | Choose a sign |
| `polarity.from_source` | `common.polarity.from_source` | from: |
| `polarity.affects` | `common.polarity.affects` | affects |
| `polarity.remove_link` | `common.polarity.remove_link` (new in 1.37.5) | Remove this link |
| `polarity.sign_dialog_title` | `common.polarity.sign_dialog_title` | Choose the sign for new connections |

`polarity.sign_dialog_title` is the import Choose-signs step's title.
R keys **not** reused, because their text names R controls SESPy lacks:
`common.polarity.needs_sign_count` ("…before they can be approved"),
`left_out_unsigned` ("Pick a sign for them in Review"), `approve_blocked`
(per-card approve), `direct_import_blocked` (R's Direct import),
`model_*_unsigned` and `export_left_out_unsigned` (no SESPy counterpart),
`closes_loop` (graphical creator) and `unset` (SESPy shows the
"Choose a sign" prompt instead).

SESPy-only keys (wording left to the builder, 9 languages, no R test):
Standard Entry Add refused without a sign; the three Standard Entry
notifications now hard-coded in English (`isa_data_entry.py` L480, L484,
L491); Rate Connections save refused without a sign; wizard Finish refused
("N connections need a sign before you can finish"); the import Commit
labels ("Import, leaving out N links without a sign" and today's hard-coded
"Load into project", `import_data.py` L151-155), "no connection was
signed, only the elements were imported", and the import strings next to
the new step that are hard-coded English today ("No file uploaded yet.",
"Preview", "Errors" and the preview list, L160-190; "Imported N elements
and N connections.", L265-269), so the step does not mix languages, including the card header and a one-line
instruction above the rows; the import errors and warnings that come from
the library (`ValidationResult.errors`/`warnings`) stay English, as today,
which the spec accepts as a known limit; load
warning "N connections without a sign were left out" (saying the links are
gone once the project is saved). R's own non-English strings still await
native-speaker review; say so in the CHANGELOG.

### Library part (sespy 1.25.0)

**L1. Data model and persistence** (`data_structure.py`,
`persistent_storage.py`): as "Representation and persistence".

**L2. KB evidence** (`r_connection_kb.py`, `connection_scorer.py`).
- `KBMatch` carries `source`. `_polarity_from_match` returns `(sign, source)`
  only for evidence, otherwise `(None, "")`. The heuristic layers (L39-116,
  the type rules in L127-184) and the final `+` go. `_analyze_polarity_phrase`
  goes unless another caller remains (none today).
- `_generate_smart_connections` keeps its scoring (confidence 4 exact,
  3 synonym; strength from any match), but a synonym match no longer supplies
  the sign.
- With no evidenced sign the rationale is `<from> affects <to>` (R
  `connection_generator.R:333-336`, the library writes English "affects" as R
  does without `i18n`; the app translates on display, A3). `_select_verb`
  is called only for a signed suggestion.
- Module docstrings that say "port of R v1.35.6" are updated to the new tag.

**L3. Claude backend** (`claude_backend.py`). The prompt asks for a
sign-neutral rationale ("describe the mechanism, not its direction"); the
sign rules and worked sign examples (L150-164), the confidence rubric's
"polarity uncontested" (L169-170), the "polarity choice" line (L189) and the
JSON examples (L214-219) are removed or reworded; the JSON schema drops `polarity`; the
`invalid_polarity` `DropReason` and its check (L430-433) are removed (the
`drops_by_reason` invariant test follows). Suggestions arrive with
`polarity=None`. *(Our call, following R5 and the anti-goal.)*

**L4. Link rules** (`link_rules.py`, `constants.py`). `default_polarity` and
`seed_polarity` are deleted (R removed `default_polarity_for_matrix` and
`get_rule_default_polarity`). `classify`, `rule_id`, `note_for` and the
off-rule note stay. Rules v1.2 (R v1.36.0) renumbered the rules, so the
`RuleTarget.rule_id` strings, copied from the v1.35.6 numbering, follow R's
new numbers: "6-7"→"6", "8"→"7", "9"→"8", "10"→"9", "11"→"10",
"12"→"11", "14"→"13" (R→R), "16"→"15", "17"→"16", "18"→"17"; "1"-"5"
and "ExUP" stay (`tests/test_link_rules.py` follows). `rule_id` is not shown
in the app (no caller outside the library and its tests). The module docstring (L1-2) and the `constants.py`
comment (L203-213) say the rule table decides only which transitions are
valid. The other comments that quote old rule numbers follow too:
`constants.py` L211 ("Rule 14" → 13), `data_structure.py` L87 and
`network.py` L1391 ("Rule 12" → 11). `RuleTarget.polarity` stays because `tests/parity/test_r_rules_parity.py`
pins the table to R, and R still carries `target_polarities` at v1.37.16
(v1.36.0 removed only the helpers that read them); nothing reads it to seed
a sign.

**L5. Excel/Kumu import** (`excel_import.py`). Per row, in this order:
- **An explicit sign wins.** A polarity cell that, stripped, is `+`, `-` or
  U+2212 gives that sign; otherwise a signed Label (rule below) does. Today a
  numeric Strength is read first (L284-290), so `{strength: 2, polarity:
  "-"}` imports as `+` (`fcm_weight_to_fields(2)`); that is the bug fixed
  here. A numeric Strength still sets the strength.
- Only when there is no explicit sign, a numeric, non-zero FCM Strength
  gives its sign. A Strength of 0 gives strength `weak` and no sign.
- When an explicit sign and a non-zero numeric Strength disagree, the
  explicit sign is kept and a warning in `ValidationResult.warnings` names
  the row.
- Any
  other non-blank polarity cell (for example "positive") makes the row
  **unsigned**, not a validation error (as R,
  `functions/excel_import_helpers.R:30-41` `import_label_polarity`); a warning
  in `ValidationResult.warnings` names the row and the value.
- The Label rule is R's `import_label_polarity` (`excel_import_helpers.R:38-41`):
  the first character after trimming, so `+strong:4` gives `+`; SESPy also
  takes U+2212 as `-`. Otherwise unsigned. The `_row_polarity` docstring
  "not stripped, as R" is corrected. The manual's FCM sentence
  (`docs/MANUAL.md` L424, app) follows.
- The magnitude column (`Connection.weight`, L291-301) is read as today and
  kept on unsigned rows; it never gives a sign.
- `parse_excel` returns the unsigned rows in `ValidationResult.unsigned`
  (polarity `None`, with description, strength, confidence, delay and weight,
  already checked like signed rows). The project in the result holds the
  signed rows only. A file whose rows are all unsigned is still **valid**
  (elements and an empty connection list, every row in `unsigned`).

**L6. QSEM import** (`qsem_import.py`). `positive`/`negative` keep their
sign, in any capitalisation (decided 2026-12-24); absent, unknown or
`neutral` give `None` (L159). `build_project`
(L181-195) and `parse_qsem` return unsigned links in
`ValidationResult.unsigned` as for Excel.

**L7. Templates.** Template signs are evidence. A library test asserts that
every connection in the 11 shipped templates (`sespy/templates/*.json` 4,
`sespy/templates/marinesabres/*.json` 7) carries an explicit `+`/`-`
(all 389 do today). `r_template_mapper.py` L163 makes an absent sign a
`ValueError` naming the template and row instead of `+` (R removed its
`%||% "+"`); this fires only in the sync, never at runtime.

**L8. Consensus** (`network.py` L1735-1765).
- Only ratings whose polarity is `+` or `-` count toward the sign. Today
  `n_plus` counts `+` and treats everything else as `-` (L1756-1757), so a
  `null` rating is a `-` vote. With no valid rating the connection keeps its
  sign.
- A tie in the count is broken by the raters' summed confidence per sign
  (`_rating_weight`, L1832, the weighting `polarity_posterior` uses), not by
  `+` and not by
  the connection's history.
- Only an exact tie in both keeps the stored sign. That sign is itself a
  chosen or evidenced one, and the connection is already shown as
  contested (`connection_disagreement`), so the facilitator is asked to
  settle it.
- Decided 2026-12-24: the Beta posterior, `connection_disagreement` and
  `bayesian_contested` ignore a rating without a sign as well; with no signed
  rating at all the analyses use the stored sign. Strength and the spreads
  use every rating.
- The docstring (L1741) and `tests/test_bayes_consensus.py` L145-152
  ("UNWEIGHTED majority (tie -> '+')") follow. *(Our call.)*

**L9. Translations**: as "Translations".

**L10. R re-pin and parity fixtures**: as "R pin".

### App part (sespy-app 1.6.0, pins sespy 1.25.0)

**A1. Shared sign picker**: as above.

**A2. Standard Entry** (`sespy_app/modules/isa_data_entry.py`).
- The `new_polarity` radio (L88-93) becomes the shared picker, starting
  unset. The `_seed_polarity` effect (L186-193) and the `seed_polarity`
  import (L29) go; `note_for` stays.
- Add (L472-499) is refused with a translated message while no sign is
  chosen; `or "+"` (L495) goes. The notifications at L480, L484, L491 move to
  translated keys.
- After Add, the picker resets to unset.
- `isa_data_entry_server`'s signature stays
  `(id, project_data, event_bus, translator)` (MosaicSES calls it by keyword;
  pinned by `tests/test_mosaicses_contract.py`).

**A3. SES Wizard review and Finish** (`sespy_app/modules/ai_isa_wizard.py`).
- The per-row switch (L389) becomes the shared picker. `ROW_JS` (L318-336),
  the `wiz-pol-label` span (L387-388) and `data-pol` (L404) handle three
  states (`+`, `-`, unset); unset shows the neutral verb (`polarity.affects`)
  and no sign glyph. The rationale of an unsigned rule-based row, built in
  English by the library, is rebuilt for display as `from-label +
  t("polarity.affects") + to-label` (the row already carries
  `data-from-label`/`data-to-label`). Picking a sign on an unset row counts
  as a change, so `ROW_JS` shows the signed neutral wording
  (`wizard.verb_positive`/`verb_negative`), as for a flipped row today.
- An evidenced row shows "from: <citation>" (`polarity_source`) under its
  picker; changing the sign hides it.
- **Reverse:** reversing a row whose sign is still the evidenced one clears
  it to unset and hides the "from:" line; a sign the user picked survives the
  reverse; un-reversing does not restore the evidence (as R,
  `modules/connection_review_tabbed.R:418-448, 1243, 1333-1369`).
- **Review state keyed by connection (R 1.36.0 "Review state", 1.37.5).**
  Picks, reverses and accept ticks are kept in a server-side dict keyed by
  (table, source, target) for the current suggestion set, and every row input
  id carries the set's generation number (the module already has
  `_row_id(gen, …)`, L170, for its free-text rows; the suggestion rows get
  the same scheme). Today's positional ids
  (`pol_sp3_0`, `swap_sp3_0`, `accept_sp3_0`) would let a stale pick land on a
  different connection.
- **Back keeps the picks (R 1.37.2, 1.37.6).** Back from step 11
  (`_on_back`, L1280-1291) leaves `wizard_suggestions_sp3` to be rebuilt by
  the next 10→11 (L1110-1113), so today Back then Next loses every pick.
  The dict is keyed by (table, source id, source label, target id, target
  label) and survives that rebuild. Entries whose two elements are unchanged
  are applied to the rebuilt set. An entry is dropped when either element
  was removed, renamed or retyped, because an evidenced sign may no longer
  hold. SP4 (Claude) entries are dropped, since Back resets the Claude
  table. Start over empties the dict. Behaviour test: pick a sign and tick a
  row, Back, Next with no change, Finish keeps both; rename one element,
  Back/Next, only that element's rows are reset.
- **Re-render:** picks, reverses and ticks survive a re-render of step 11
  ("Generate with Claude" re-renders the whole step, L1490). Render each
  control from the dict (the isolate()-restore pattern already used for
  selects inside re-rendered `output_ui`), or move the SP4 table into its own
  output. Behaviour test: pick a sign on SP3 row 0, generate with Claude
  (stubbed), Finish keeps the pick.
- **Finish:** the unsigned check runs first. Finish refuses while any
  accepted row is unsigned, says "N connections need a sign before you can
  finish" and marks the first unsigned row. Dedup (`_dedup_accepted`, L1373)
  then sees only signed rows and stays as today. *(Our call. R's closer
  analogue is the review panel's per-tab approve-all, which commits signed
  rows and reports the rest; rejected because Finish ends the wizard, L1401,
  so unsigned accepted rows would be silently lost.)*
- `_on_finish` builds `Connection(...)` (L1387-1389) only from signed rows.

**A4. Rate Connections** (`sespy_app/modules/rate_connections.py`).
- A new rating's sign starts unset (L194-196; an existing rating keeps its
  sign); saving a rating without a sign is refused with a translated message;
  `or "+"` (L277) goes.
- The consensus tie rule is the library's (L8).

**A5. Excel/Kumu and QSEM import** (`sespy_app/modules/import_data.py`).
- **Choose-signs step:** when `result.unsigned` is non-empty, the preview
  card (`preview`, L160-191) lists those rows: from → to (labels), a picker
  and a "Remove this link" box each. The ids carry a **new upload counter
  that goes up on every upload**. `seq` (L122, raised at L145) goes up only
  for valid QSEM/JSON files, so Excel uploads would reuse ids. Picks are
  keyed by the row's index in `result.unsigned`, not by (source, target),
  which two rows can share.
- Commit (`_on_commit`, L222-276) imports the signed rows plus every row the
  user signed, and leaves out removed and still-unset rows. While any row is
  unset and not removed, the Commit button reads "Import, leaving out N links
  without a sign" (so its meaning is explicit, as R's Cancel "leave those
  out"); otherwise "Load into project". A file whose rows are all unsigned
  and none chosen imports its elements and no connections, and says so.
  *(Our call. R blocks its "Direct import" and requires the review dialog;
  SESPy's preview card is its review, so the explicit leave-out label is the
  SESPy equivalent. SESPy has no import that bypasses the preview, so the
  issue's "blocks direct import with unsigned rows" is met by the step
  itself: no unsigned row is ever imported, and none is imported silently.
  D4, user decision.)*
- The notification after Commit adds the left-out count ("… N links without
  a sign were left out"), as R's `left_out_unsigned` does after its review.
- The Commit label follows the picks reactively (today it is set once on
  upload with `session.send_input_message`, L151-155).
- **QSEM re-map:** with "Assign DAPSIWRM types" ticked, Commit rebuilds the
  connections (`build_project` again, L245-249). Chosen signs and removals
  are applied after the re-map build by the link's position in the built
  connection list. `qsem_to_isa` builds the connections in the file's link
  order, and the theme map changes only element types, so the same data gives
  the same order. Each position is checked against its (source id, target id)
  before a pick is applied. Position, not the pair, is the key because
  `qsem_to_isa` does not skip duplicate links (L148-163). So each
  `ValidationResult.unsigned` row carries its position. The re-map does not
  reopen the step. The ids survive the
  re-map because `qsem_to_isa` numbers elements by position (`N001`…,
  `qsem_import.py` L129-131), not by type.
- Import warnings (`ValidationResult.warnings`, from #53, including L5's
  non-sign polarity cells) are listed in the preview.

**A6. Templates** (`sespy_app/modules/templates.py` L131-150). No code change
(the library refuses unsigned rows on load, L1). An app test asserts that
every connection in `data/sample_ses.json` (20, loaded by `load_sample` at
`app.py:196` and `project_io.py:477`, outside the validator) has an explicit
sign.

**A7. Wizard Claude table.** No sign in the table until the user picks one;
the Claude rationale is shown as returned (sign-neutral by L3).

**A8. Load paths.** After `load_project` (`project_io.py` L432-447),
autosave recovery (`project_io.py` L415-419) and recent projects
(`recent_projects.py` L173-181), a non-empty `project.unsigned_on_load`
shows the translated "N connections without a sign were left out" warning
(D2).

**A9. Manual, screenshots, fixtures**: see "Release".

### MosaicSES

MosaicSES (checkout 850ea39) needs no code change, but its per-compartment
"Edit Data" panel is the app's Standard Entry
(`multises_app/modules/compartments.py` L36, L48, L168, L367, loaded through
`multises_app/sespy_ui.py` L55), so A2 ships to MosaicSES users. It calls
`Project.from_dict` and `Project.to_dict` (`multises/data_structure.py`), so
L1's load and write rules apply there too. On the server MosaicSES symlinks
the SESPy app's `sespy/` and `sespy_app/` (app `deploy/deploy.sh` L11-19), so
it changes when the SESPy app deploys. Run the MosaicSES unit and **full**
e2e gate against the app branch with the library branch installed before
release, and re-check MosaicSES after the deploy. Its own sign defaults are a
follow-up issue there; that issue must also check that no MosaicSES builder
(`bowtie_bridge._add`, archetypes, `materialise`, `seed_loader`, `curonian`)
can pass `polarity=None`, because the write guard would then drop the link
with only a log line.

## R pin

**Pin v1.37.16** (`eb7c33d`, 2026-12-08), the latest R release, instead of
v1.36.0/v1.36.3. Why:

1. The evidenced-polarity code is the same at v1.36.0 and v1.37.16:
   `git log v1.36.0..v1.37.16` touches none of `functions/polarity_evidence.R`,
   `functions/dapsiwrm_connection_rules.R`, `DAPSIWRM_FRAMEWORK_RULES.md`,
   `modules/ai_isa/connection_generator.R`,
   `data/ses_connection_knowledge_base.R`, `functions/template_loader.R` or
   `functions/excel_import_helpers.R`. Only
   `modules/sign_choice_module.R` changed (334b412, "Remove this link"). So
   the k1b fixtures are the same at either tag apart from `r_tag`/`r_commit`.
2. R's behaviour users see includes 1.37.5's "Remove this link", which this
   design ports. Pinning an older tag while porting a later feature would
   misdescribe the pin.
3. The other pinned inputs that differ between v1.36.3 and v1.37.16 are few
   (of SESPy's 27 pinned R paths): `constants.R` (adds
   `DSS_COMPANION_TOOLS`, not ported), `functions/report_generation.R`
   (report introduction and the elements-section column match; outside the
   regional-context lines `kb_report` ports, and not in the k1 `report`
   fixture, which `scripts/capture_k1_fixtures.R` L127-155 builds from the
   `kb_report_helpers.R` functions), `translations/modules/isa_data_entry.json`
   (hash only: none of the 7 vendored keys changed) and
   `translations/modules/response_measures.json` (vendored whole: 6 English
   and translated strings change and ship). The templates, the KB and the
   rules are unchanged.
   Compared with the **current pin v1.35.6**, three more pinned inputs
   changed at v1.36.0:
   - `functions/dapsiwrm_connection_rules.R` (−132 lines: the default-sign
     helpers; `target_polarities` kept). It feeds
     `tests/parity/test_r_rules_parity.py`.
   - `functions/template_loader.R` (the `%||% "+"` fallback is now a
     `stop()`). It feeds `tests/parity/test_r_category_parity.py` and the
     template-catalogue/sync tests. L7 mirrors it.
   - `modules/ai_isa/connection_generator.R` (evidenced polarity). Hashed
     only, it feeds the k1b fixtures and `tests/test_connection_scorer.py`'s
     golden block.
   `translations/modules/isa_data_entry.json` also changed (hash only). So
   the v1.35.6→v1.37.16 triage covers seven pinned inputs: these three, plus
   `constants.R`, `report_generation.R` and the two translation files above.
4. R_SYNC.md's policy is "the release laguna runs" (user decision for K1).
   Whether laguna runs v1.37.16 was **not verified** here; check `VERSION` on
   laguna before re-pinning and note the result in R_SYNC.md; the pin is
   v1.37.16 by user decision (D5) either way.

R changes after v1.36.0 and their fate in this port:

| R release | Change | SESPy |
|---|---|---|
| 1.36.1 | CLD delete leaves Standard Entry stale | no counterpart (no CLD editor) |
| 1.36.2 | template reload showed the edited CLD | no counterpart; SESPy's CLD re-renders from the project |
| 1.36.3 | SES Models library reports unplaced signed rows; CLD positions | no counterpart |
| 1.37.2 | review Back keeps the review; stale approvals cleared when the elements change; reverse-named matrix links | Back and stale approvals: **ported** for sign picks and ticks (A3, "Back keeps the picks"); matrix links: no counterpart |
| 1.36.0 (rules v1.2) | rules renumbered in `DAPSIWRM_FRAMEWORK_RULES.md` | `RuleTarget.rule_id` follows (L4) |
| 1.37.5 | **"Remove this link" in the sign dialog** | **ported** (A1, A5; key `polarity.remove_link`) |
| 1.37.5 | last Approve/Reject replayed onto the row now at that index | ported as the keyed review state (A3) |
| 1.37.6 | regenerating keeps approved connections by name | **ported**: the rebuilt suggestion set keeps picks on links whose elements are unchanged (A3) |
| 1.37.8 | template links shown as approved | no counterpart |
| 1.37.9 | unreachable assistant "Approve all" observer removed (c4492ae) | none; confirms the per-tab approve-all is R's analogue |

### Re-pin procedure (library first, then app)

`sync()` refuses to move the pin until every local pin (5 k1 + 3 k1b
fixtures, `LOCAL_PINS`, `r_template_catalogue.py` L94-98) and
`sespy/data/r_kb/ses_connection_db.json` already carry the new tag
(`_local_pin_hashes` L349-366, `_generated_hashes` L369-390), so:

1. Get R at v1.37.16 in a clean worktree (the capture scripts need
   `git describe --tags` to equal the tag; never check out in the shared R
   checkout).
2. Set the tag in `scripts/capture_k1_fixtures.R` L10 (`K1_TAG`),
   `scripts/capture_k1b_fixtures.R` L24 (`K1B_TAG`),
   `scripts/export_r_connection_db.R` L11, `tests/parity/k1_fixtures.py` L13,
   `tests/parity/k1b_fixtures.py` L13, `tests/parity/test_k1_fixture_shape.py`
   L32 and L39, `tests/parity/test_k1b_fixture_shape.py` L21.
3. Extend the k1b harness to source `functions/polarity_evidence.R` (R's
   `detect_polarity` and `generate_smart_connections` call
   `evidenced_polarity()`); update `expected_worked`
   (`capture_k1b_fixtures.R` L189-209) to R's output (synonym rows become
   `NA`); add `polarity_source` to the connections rows and `source` to the
   lookup `match`.
4. Rerun `capture_k1_fixtures.R`, `capture_k1b_fixtures.R` and
   `export_r_connection_db.R`.
5. Add `functions/polarity_evidence.R` to `K1B_R_SOURCES`
   (`r_template_catalogue.py` L78-79).
6. Run `python -m scripts.sync_r_templates --r-root … --rev v1.37.16`, then
   `--check`.
7. Write the v1.35.6→v1.37.16 triage table in `docs/parity/R_SYNC.md` (197
   changed paths under `MarineSABRES_SES_Shiny/`, per its step 2), with the
   rows above for the pinned inputs.
8. Update `tests/parity/test_k1b_fixture_shape.py` to allow `None` polarity
   (L35, L87), the new fields (L16, L78) and its pinned first worked row
   (L94-96).
9. **App:** refresh the fixture copies in `tests/parity/r_fixtures/k1/` (used
   by `tests/test_report_regional.py`) and `tests/parity/k1_fixtures.py` L13;
   delete or refresh `tests/parity/r_fixtures/k1b/` (no app test reads it);
   update the tag in `tests/test_kb_wizard_e2e.py` L13 and L31 and
   `tests/test_topbar_reference_data.py` L28 and L39 (they read the vendored
   manifest's `r_tag`).

No fixture is retired: all three k1b fixtures still map to live R functions
(`REMOVED_INPUTS` stays empty). Update `docs/parity/k1b/R_SCORER_NOTES.md`
and `docs/parity/k1b/SESPY_SCORER_NOTES.md`, which describe the removed heuristic layers.

## Testing

**Library** (sespy repo, CI unit command and `tests/parity/`):
- `detect_polarity`/`_polarity_from_match` return `None` for synonym-only,
  heuristic-only and best-match-is-synonym cases and `(sign, source)` for
  evidence; the unsigned rationale uses "affects".
- `KBMatch.source`; `ConnectionSuggestion.polarity_source`.
- Claude backend: schema without `polarity`, no `invalid_polarity`,
  suggestions with `polarity=None`.
- Excel: weight 0 + polarity cell, weight 0 alone, "positive" cell (unsigned
  plus warning), U+2212 cell, plain Label, `+` Label with leading spaces, a
  magnitude on an unsigned row kept; all in `ValidationResult.unsigned`, none
  in the project. QSEM: `neutral`/absent → unsigned.
- Write guard on `to_dict`, `save_project_atomic`, `project_to_bytes`; the
  guard leaves the schema stamp as for the remaining connections.
- Load with `polarity: null` leaves the row out, logs, and fills
  `unsigned_on_load` (through `load_project`, `Project.from_dict`,
  `read_autosave`); an absent key still gives `+`.
- Old-project regression: the 11 templates, the repo's `data/sample_ses.json`
  (the same file as the app's, used by `tests/test_autosave.py` and
  `tests/test_bayes.py`) and every project JSON fixture under `tests/` load
  with an empty `unsigned_on_load`, and `to_dict()` gives the same output as
  on sespy 1.24.0 (golden files captured before the change).
- `Project.replace`, `with_modified_now` and `Project.from_isa` return an
  empty `unsigned_on_load`; `load_sample` drops a `null` row and logs; a bad
  polarity string through `Project.from_dict` is left out like `null`; the
  missing-key count is logged.
- Excel: `{strength: 2, polarity: "-"}` gives `-` with a conflict warning;
  `+strong:4` Label gives `+`; an all-unsigned file is valid with every row
  in `unsigned` (positions kept).
- Consensus: a `null` rating is ignored; a count tie is broken by summed
  confidence; only an exact double tie keeps the stored sign.
- Template coverage test (11 files); mapper refuses an absent sign.
- Translation keys present in 9 languages; for the verbatim keys all 9
  strings equal R v1.37.16's (`translations/common/choices.json`,
  `translations/common/labels.json`, read with `git show`, stored as a small
  test fixture).
- Schema tests unchanged (no schema bump, D1); a test that a saved
  connection carries no `polarity_source` key.
- Update: `tests/test_link_rules.py`, `tests/test_excel_import.py`,
  `tests/test_qsem_import.py`, `tests/test_r_template_mapper.py`,
  `tests/test_r_template_catalogue.py`, `tests/test_connection_scorer.py`
  (incl. the K1b golden parity block, L336ff),
  `tests/test_connection_polarity.py`, `tests/test_network.py`,
  `tests/test_claude_backend.py`, `tests/test_r_connection_kb.py`,
  `tests/test_k1_sync.py`, `tests/test_persistent_storage.py`,
  `tests/test_bayes_consensus.py` (L145-152, tie rule),
  `tests/parity/test_r_category_parity.py`,
  `tests/test_i18n.py`, `tests/parity/test_k1_fixture_shape.py`,
  `tests/parity/test_k1b_fixture_shape.py`.

**App** (sespy-app repo, against the library branch installed):
- Picker: initial render unset and reads `None` (`test_server` + Playwright);
  every reset path.
- Standard Entry Add refused without a sign, resets after Add; no seeding on
  endpoint change.
- Wizard: Finish refused while an accepted row is unsigned, allowed once
  signed; "from:" shows for KB evidence and hides after a change; Reverse
  clears an evidenced sign but keeps a picked one; picks survive a Claude
  re-render; a recomputed suggestion set starts with nothing picked; a pick
  never moves to another connection.
- Import: all signed; some left out; some removed; re-map keeps chosen signs;
  all unsigned and none chosen imports elements only; the notification after
  Commit gives the left-out count; two Excel uploads in a row never share
  picker ids; two rows with the same (source, target) keep separate picks.
- Wizard Back: Back/Next with unchanged elements keeps picks and ticks; a
  renamed element resets only its rows.
- Rate Connections refuses an unsigned rating.
- Load warning after loading a file with a `null` sign.
- `data/sample_ses.json` fully signed.
- Update: `tests/test_isa_entry_link_rules.py`, `tests/test_link_rules_e2e.py`,
  `tests/test_data_entry_e2e.py`, `tests/test_wizard_review_polarity.py`,
  `tests/test_wizard_k1b.py`, `tests/test_wizard_e2e.py`,
  `tests/test_kb_wizard_e2e.py`, `tests/test_wizard_completion.py`,
  `tests/test_wizard_dedup.py`, `tests/test_rate_connections_e2e.py` (saves a
  rating without choosing a sign), `tests/test_import_data_module.py`,
  `tests/test_import_e2e.py`, `tests/test_qsem_map_e2e.py`,
  `tests/test_qsem_map_override_e2e.py`, `tests/test_templates_module.py`,
  `tests/test_mosaicses_contract.py`, `tests/test_topbar_reference_data.py`,
  `tests/test_report_regional.py` (fixture copy).
- The **full** app unit and e2e suites green (never gated on
  `-k "not e2e"`); the MosaicSES unit + full e2e gate; one manual run through
  each entry point.

## Release

Order (each step merged and tagged before the next). Get **both** branches
green first, the library branch and the app branch installed against it;
then tag the library and re-pin and tag the app **immediately** after, so the
two releases are published close together.

1. **#53 lands** (sespy 1.24.0, schema 12, `ValidationResult.warnings`). This
   design builds on its `excel_import.py`, `data_structure.py` and
   `persistent_storage.py`; re-anchor line numbers after rebasing.
2. **Library: sespy 1.25.0** (minor: behaviour change). L1-L10, the re-pin,
   the translations. CHANGELOG entry citing the expert review, rules v1.2,
   R v1.36.0 and the pin v1.37.16, listing API changes (removed
   `default_polarity`, `seed_polarity`, `CONNECTION_POLARITY_LABELS`;
   `detect_polarity`, `fcm_weight_to_fields` may return `None`;
   `ValidationResult.unsigned`; `Project.unsigned_on_load`;
   `KBMatch.source`; `ConnectionSuggestion.polarity_source`) and the 6
   Response Measures strings the re-pin brings in
   (`sespy/translations/modules/response_measures.json`). Tag `v1.25.0`;
   the conda-publish workflow publishes it. MosaicSES declares
   `sespy>=1.13.0`, so from this tag a fresh MosaicSES environment can get
   1.25.0 with an older app (D7: it then fails at import). Either publish
   both releases close together, or cap MosaicSES at `sespy<1.25` until it
   moves to the pair.
3. **App: sespy-app 1.6.0**, `pyproject.toml` pinned to
   `sespy @ …@v1.25.0`, and `README.md` L15 (the "currently `v1.x`" line).
   App 1.5.0 is the biomass release pinning 1.24.0. If it has not shipped
   when 1.6.0 is cut, 1.6.0 also carries the app side of 1.24.0 and its
   CHANGELOG says so. A1-A9; CHANGELOG ("Library pinned to sespy 1.25.0",
   user-visible changes per entry point); `docs/MANUAL.md` (wizard L148,
   L150; Standard Entry L160 "Polarity (+ reinforcing or − opposing)", L166
   "Link rules" pre-fill paragraph; Rate Connections L190; Import Data L372,
   L376; FCM weight sentence L424; file formats L571, L573), its version line, and
   `tests/make_docs_screenshots.py` (Standard Entry, wizard and import
   screenshots change). Deploy (the deploy vendors the pinned library).
4. Re-check MosaicSES on the server. Close #41; open the MosaicSES follow-up
   and the rating-validation follow-up.

A library release alone is never deployed: the app pins an exact tag and
`deploy/deploy.sh` vendors it, so the server keeps the library the deployed
app pins until 1.6.0 ships. Outside the server a new library can meet an older
app, for example in a MosaicSES dev environment, which declares
`sespy>=1.13.0` and loads the app's modules through `sespy_ui.py`. With the
names removed (D7), such a pair fails at import (`seed_polarity`,
`CONNECTION_POLARITY_LABELS`) instead of silently turning a `None` sign into
`-` in the old wizard. The library CHANGELOG says "requires sespy-app ≥ 1.6.0
for the UI".

## Divergences from R

Deliberate differences from R v1.37.16, each also marked in the text:

- **Standard Entry.** R's Standard Entry saves ticked links, then opens a
  sign dialog for the new ones, and Cancel unticks them. SESPy adds one link
  at a time, so the picker sits in the form and Add is refused without a
  sign (A2).
- **Import.** R's dialog enables Confirm only when every row is signed or
  removed, and its Direct import is blocked. SESPy allows Commit and leaves
  the unset rows out, with an explicit label and a count (D4, A5).
- **Wizard Finish.** R approves signed rows per card or per tab and counts
  the rest. SESPy's Finish refuses while an accepted row is unsigned (A3).
- **Kumu Label.** Same rule as R (first character after trimming), plus
  U+2212 read as `-` (L5).
- **Explicit sign vs numeric Strength.** R has no FCM numeric-Strength sign.
  SESPy keeps it as evidence, but only when no explicit sign is present
  (L5).
- **Claude backend.** R has no LLM suggestion path. SESPy drops the LLM's
  sign by the same reasoning as R's ML predictions (D6, L3).
- **Load.** R loads saved projects as they are; it never wrote unsigned.
  SESPy leaves a `null` sign out with a warning (D2) and loads a missing key
  as `+` (D3).
- **Consensus.** R has no multi-rater consensus; L8 is SESPy's own.

## Decisions

User decisions (2026-12-15):

- **D1. Citation not saved.** "from: <citation>" is shown only while a
  suggestion is under review; an accepted connection keeps no citation (R
  parity for accepted connections). No new serialised field, **no schema
  bump**.
- **D2. `polarity: null` on load: leave out and warn.** Those connections
  are left out (`Project.unsigned_on_load`) and the app shows "N connections
  without a sign were left out", saying they are gone once the project is
  saved. No sign picker on load.
- **D4. Import with unsigned rows: allowed, leaving them out.** Commit stays
  enabled and reads "Import, leaving out N links without a sign" while any
  row is unset; each row also has "Remove this link".
- **D5. R pin v1.37.16** (`eb7c33d`). Update the issue's acceptance item
  (which says v1.36.0, `a2d4ea7`) accordingly.

Approved by the user with rev 3 (2026-12-16), together with the behaviour
changes of review round 3 (null ratings ignored, confidence-weighted ties,
explicit sign beats Strength):

- **D3. Absent `polarity` key on load keeps `+`.** Every SESPy writer writes
  the key, so only foreign files are affected, and old files load unchanged.
- **D6. Claude backend: no sign.** The schema drops `polarity` and the
  prompt asks for a sign-neutral rationale (R5).
- **D7. No compatibility shim.** `default_polarity`, `seed_polarity` and
  `CONNECTION_POLARITY_LABELS` are removed in 1.25.0, so a newer library with
  an older app fails loudly at import instead of inventing `-` for unsigned
  wizard rows.

## Left to the builder

The picker widget (within the constraints above), the import step's exact
layout, message wording (in 9 languages), task order inside each repo, the
name and module of the picker builder, and whether the re-render fix keeps
state in a dict or splits the SP4 output.
