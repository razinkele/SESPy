# Evidenced Polarity in SESPy (R v1.36 parity)

**Date:** 2026-11-19 (revised after review round 1). **Issue:** razinkele/SESPy#41.
**Base:** `main` 0c38fbb (v1.17.0, schema 9, R pin v1.35.6). **Target:** SESPy v1.18.0.
**Authority:** the R design `MarineSABRES_SES_Shiny/docs/superpowers/specs/2026-11-17-evidenced-polarity-design.md`
(SESTool, shipped in R v1.36.0, live as v1.36.3 `31e06e5`). Where this
document is silent, the R design decides; where SESPy has no counterpart,
this document says so.

## Why

The expert review of the DAPSIWRM framework rules (rules v1.2, "How Polarity
Is Assigned") found that the same category pair can carry either sign
depending on the system and on how each element is phrased. Filling in a
"typical" sign restricts modelling and quietly puts wrong loops into models.
R now fills a sign only from evidence and otherwise makes the user choose
before a connection is accepted. SESPy treats R as the source of truth and
still invents signs in several places (see "SESPy today").

## Goals

1. No connection enters a SESPy project with a sign the user did not choose,
   unless the sign is evidenced.
2. Every place that creates connections offers a clear, translated way to
   pick the sign, with nothing preselected when there is no evidence.
3. Saved data is unchanged in format: every saved connection still has `+`
   or `-`. No schema bump (no new serialised field).

## Non-goals

- No third "unknown" polarity in saved projects, exports or analysis.
- No migration: signs already saved stay as they are.
- No change to analysis or simulation code (loops, dynamics, Bayes,
  Monte-Carlo perturbation), which only ever sees saved `+`/`-`.
- No new evidence sources beyond R's. R's only use of knowledge-base
  `references` as evidence is in its unreachable knowledge-DB seeding branch
  (`connection_generator.R:731-741`; its only caller passes no regional sea or
  habitat), and SESPy has no counterpart, so the context KB's `references`
  stay report-only.
- No sign editing for existing connections in the Standard Entry edit panel
  (it edits the description only today).
- `Rating.polarity` validation on load (today unchecked; a `null` rating is
  counted as `-` by `recompute_consensus`). Follow-up issue. *(Our call.)*
- MosaicSES code changes. MosaicSES's own sign defaults (`bowtie_bridge.py:714`,
  channel and archetype defaults) are a follow-up issue in the MosaicSES repo.
  See "MosaicSES" below for what does change for its users.

## Anti-goals

- A sign control that looks optional but silently becomes `+` (today's
  radios preselect `+`, the wizard switch is boolean, and `or "+"` backs both
  up).
- "Typical: −" hints next to the picker, including signs implied by
  rationale text.

## SESPy today (from a code survey of `main` 0c38fbb, verified in review)

| Entry point | Today with no evidence | File |
|---|---|---|
| Standard Entry add link | rule sign, else `+`; radio preselects `+`; re-seeds on endpoint change, overriding the user | `modules/isa_data_entry.py` L89-94, L186-193, L494-496; `link_rules.py` L55-72 |
| SES Wizard, rule-based scorer | KB sign for exact **and** synonym matches; keyword heuristics; final `+` | `connection_scorer.py` L127-184 (port of R `detect_polarity`) |
| SES Wizard, Claude backend | the LLM's sign | `claude_backend.py` L214-260, L395-458 |
| SES Wizard review/Finish | boolean switch per row (cannot be unset) | `modules/ai_isa_wizard.py` L382-386, L1300-1405 |
| Rate Connections | radio preselects `+`; `or "+"`; consensus tie → `+` | `modules/rate_connections.py` L194-196, L277; `network.py` L1315-1344 |
| Excel/Kumu import | first polarity cell, else Label `-` → `-`, else `+`; FCM weight 0 → `+`; a non-`+`/`-` polarity cell fails the whole workbook | `excel_import.py` L120-147, L223-228 |
| QSEM import | absent/unknown/"neutral" → `+` | `qsem_import.py` L156-160 |
| R templates | absent sign → `+` (never fires on the 11 shipped templates) | `r_template_mapper.py` L163 |
| Data model | `Connection.polarity` defaults to `+`; JSON `null` passes the load validator and round-trips as `None`; nothing validates on save | `data_structure.py` L152-163, L190-268; `persistent_storage.py` L104-109, L145-187 |

KB matches already carry a literature `source` (all 137 entries of
`data/r_kb/ses_connection_db.json`), but `KBMatch` drops it.

SESPy has no CLD editor and no graphical SES creator, so R entry points 3
and 4 have no counterpart. The import UI is `modules/import_data.py`.

## What counts as evidence

As R (`functions/polarity_evidence.R`):

- the match `r_connection_kb.lookup_knowledge_base` returns (its **single
  best-scoring** match) having `match_quality == "exact"` (both regex
  patterns hit), a `+`/`-` polarity and a non-blank `source`. A higher-scoring
  synonym match means no evidence; do not search for another exact entry.
  Wherever such a sign is shown, its citation is shown as "from: <citation>";
- a sign in a shipped template;
- a sign in an imported file: a `+`/`-` polarity cell; a Kumu Label that,
  stripped, starts with `+` (gives `+`) or `-`/U+2212 (gives `-`; U+2212 is a
  SESPy extension); a non-zero FCM weight; a QSEM `positive`/`negative`;
- a sign the user chose earlier, including a rater's own rating.

Not evidence: synonym KB matches, the keyword/phrase heuristics, the rule
table's signs, and signs proposed by the Claude backend. *(Our call for
Claude, following R's treatment of ML predictions: a model's guess is not
evidence.)*

## Design

### Representation and persistence

A suggested-but-not-accepted connection may carry `polarity = None`. That
state lives only in pending objects (wizard suggestion rows, import rows
awaiting a sign, the Standard Entry form before Add). It never reaches
`Project.isa.connections`.

Two guards, as R guards the write side:

- **Write side.** `_connection_to_dict` (or `Project.to_dict`) refuses a
  connection whose polarity is not `+`/`-`: it logs an error naming
  source→target and skips that connection. So `save_project_atomic`,
  `project_to_bytes` and autosave can never write `null`. A unit test covers
  each of the three paths.
- **Load side.** `validate_project_payload` keeps accepting `null`
  structurally (as today). The loader leaves such connections out of
  `isa.connections` and the UI shows a translated warning with the count
  ("N connections without a sign were left out"). No SESPy writer has ever
  written `null`, so this only affects hand-edited or foreign files; autosave
  recovery and recent projects keep working. An absent `polarity` key keeps
  today's `+` default (every SESPy writer always writes the key, and old
  files must load unchanged). *(User decision needed: the alternative is a
  sign picker on load, as for imports. Recommended: leave out with a
  warning.)*

The `Connection` dataclass default stays `+` for internal and test
construction (about 66 test constructions rely on it); no user-facing path may
rely on it, which each entry point below enforces and the write guard backs up.

`ConnectionSuggestion` (`data_structure.py` L793-803; its `source` field is
the element id) gets `polarity: str | None` and a new
`polarity_source: str = ""` (the citation, R's name). `KBMatch` gets
`source: str` (no clash there). Both are in-memory only, so there is no schema
bump.

Signatures: `connection_scorer.detect_polarity(...) -> str | None` (sign only,
as R); `_polarity_from_match(kb) -> tuple[str | None, str]` (sign, citation).

### Shared sign picker

One small builder used at every entry point: two choices, reinforcing (+) and
opposing (−), with **nothing selected** unless a sign is evidenced or already
chosen, and a "Choose a sign" prompt while unset. When the sign is KB evidence
it shows "from: <citation>" underneath; the line disappears once the user
changes the sign. Value `"+"`, `"-"` or `None`. Read the Shiny for Python
skill references (see CLAUDE.md) before writing it.

- `ui.input_radio_buttons(selected=None)` checks the **first** choice, and
  `update_radio_buttons` drops `selected=None`. The builder must therefore use
  an explicit empty selection (for example a select with an empty first
  choice, or a radio group with a hidden empty option) and must prove with a
  `test_server` test and a Playwright test that (a) the initial render has no
  checked sign and the input reads `None`, and (b) every reset path (after
  Standard Entry Add, after a Rate Connections row change) returns to that
  state.
- Stale picks: as R (`sign_choice_module.R:46-49`), put a generation number in
  the input ids of any list of pickers that can be rebuilt (import rows,
  wizard rows).
- Labels are new translated keys. R's wording is hand-copied into
  `sespy/translations` under SESPy key names (R's keys sit outside the sync's
  `translations/modules/` subset), with a test that the English strings equal
  R v1.36.3's (`common.choices.polarity_reinforcing/_opposing`,
  `common.polarity.choose_sign`, `from_source`, `affects`,
  `left_out_unsigned`), and all 9 languages present. *(Our call.)*
- `CONNECTION_POLARITY_LABELS` (hard-coded English; users
  `isa_data_entry.py:25,91`, `rate_connections.py:15,195`; MosaicSES does not
  import it) is deleted.

### Entry points

1. **SES Wizard: rule-based scorer** (`connection_scorer.py`,
   `r_connection_kb.py`).
   - `KBMatch` carries `source`. `_polarity_from_match` returns
     `(sign, source)` only for evidence as defined above, otherwise
     `(None, "")`. The heuristic layers and the final `+` go.
     `_generate_smart_connections` keeps its scoring (confidence 4 exact,
     3 synonym), but a synonym match no longer supplies the sign.
   - With no evidenced sign the rationale is `<from> <affects> <to>` (R
     `common.polarity.affects`; English "affects" in the fixture path).
     `_select_verb` is called only for a signed suggestion. A directional KB
     rationale is kept only when signed (R rule R5,
     `connection_generator.R:745-747`).
2. **SES Wizard: Claude backend** (`claude_backend.py`). The prompt asks for
   a sign-neutral rationale ("describe the mechanism, not its direction"),
   the JSON schema drops `polarity`, and the `invalid_polarity` drop reason
   (`DropReason`, L53-57, used L431-433) is removed along with its badge and
   tests. Suggestions arrive with `polarity = None`. *(Our call, following
   R5 and the anti-goal.)*
3. **SES Wizard review and Finish** (`modules/ai_isa_wizard.py`).
   - The per-row switch becomes the shared picker. `ROW_JS` (L313-331), the
     `wiz-pol-label` span and `data-pol` handle three states (`+`, `-`,
     unset); unset shows the neutral verb and no sign glyph.
   - **Reverse:** reversing a row whose sign is still the evidenced one
     clears it to unset and hides the "from:" line; a sign the user picked
     survives the reverse; un-reversing does not restore the evidence (as R,
     `connection_review_tabbed.R:1233-1258`).
   - **Re-render:** picks, reverses and accept ticks survive a re-render of
     step 11 (today "Generate with Claude" re-renders the whole step,
     L1490-1494, wiping them). Keep them in a server-side dict keyed by
     (table, source, target) and render each control from it, using the
     isolate()-restore pattern already used for selects inside re-rendered
     `output_ui`; or move the SP4 table into its own output. Behaviour test:
     pick a sign on SP3 row 0, generate with Claude (stubbed), Finish keeps
     the pick.
   - **Finish:** the unsigned check runs first. Finish refuses while any
     accepted row is unsigned and says "N connections need a sign before you
     can finish", marking the first unsigned row. Dedup (L514-527) then sees
     only signed rows and stays as today. *(Our call. R's closer analogue is
     approve-all, which commits signed rows and reports the rest; that was
     rejected because Finish ends the wizard, L1401-1402, so unsigned
     accepted rows would be silently lost.)*
4. **Standard Entry** (`modules/isa_data_entry.py`, `link_rules.py`).
   - The `new_polarity` picker starts unset; the `_seed_polarity` effect and
     `seed_polarity`/`default_polarity` are deleted (R removed
     `default_polarity_for_matrix` and `get_rule_default_polarity`).
     `link_rules.classify` and the off-rule note stay; the `link_rules.py`
     module docstring and the `constants.py` L203-212 comment are updated.
   - Add is refused with a translated message while no sign is chosen; the
     `or "+"` goes. The hard-coded English notifications at L480/484/491 move
     to translated keys.
   - After Add, the picker resets to unset.
   - `isa_data_entry_server`'s signature stays
     `(project_data, event_bus, translator)` (MosaicSES pins it).
5. **Rate Connections** (`modules/rate_connections.py`, `network.py`).
   - A new rating's sign starts unset (an existing rating keeps its sign);
     saving a rating without a sign is refused; the `or "+"` goes.
   - `recompute_consensus` on a tie keeps the connection's current sign
     instead of choosing `+` (the raters disagree evenly, so neither side is
     evidence; the current sign was chosen earlier). *(Our call.)*
   - `bayesian_consensus` and `_perturbed_connections` are analysis only and
     stay.
6. **Excel/Kumu import** (`excel_import.py`, `modules/import_data.py`).
   - Sign rules per row: a numeric non-zero weight gives its sign (today's
     rule, weight before polarity column); a weight of 0 gives no sign from
     the weight, and the polarity column, then the Label, are consulted as
     for a non-numeric strength; a polarity cell that, stripped, is `+`, `-`
     or U+2212 gives that sign; any other polarity cell (for example
     "positive") is **unsigned**, not a validation error (as R,
     `excel_import_helpers.R:30-41`); the Label rule is as in "What counts as
     evidence"; otherwise unsigned. The docstring "not stripped, as R" is
     corrected.
   - `parse_excel` validates the **signed** connections and returns the
     unsigned rows separately: `ValidationResult` gains
     `unsigned: list[Connection]` (polarity `None`, already checked for
     references, self-loops, strength and delay). The validator never accepts
     `None` in `connections`.
   - **Choose-signs step:** when `result.unsigned` is non-empty, the import
     preview card lists those rows (from → to, a picker each, generation-
     numbered ids). Commit imports the signed rows plus every row the user
     signed. While any row is unset, the Commit button reads "Import, leaving
     out N links without a sign" (so its meaning is explicit, matching R's
     "leave those out"). A file whose rows are all unsigned and none chosen
     imports its elements and no connections, and says so. *(Our call,
     mirroring R's sign dialog; SESPy has no import review.)*
7. **QSEM import** (`qsem_import.py`, `modules/import_data.py`).
   - `positive`/`negative` keep their sign; absent, unknown or `neutral`
     give `None`. `build_project` returns unsigned links in
     `ValidationResult.unsigned` as for Excel, and the same Choose-signs step
     shows them.
   - The DAPSIWRM re-map rebuilds connections on Commit
     (`import_data.py:229-249`), so chosen signs are keyed by (source id,
     target id) after id mapping and applied after the re-map build; the
     re-map does not reopen the step.
8. **Templates** (`r_template_mapper.py`). Template signs are evidence. Add a
   test that every connection in every shipped template (7 MarineSABRES + 4
   SESPy examples) has an explicit `+`/`-`, then make an absent sign an error
   in the mapper instead of `+` (R removed its `%||% "+"`).

### MosaicSES

MosaicSES needs no code change, but its per-compartment Edit Data panel is
SESPy's Standard Entry (`multises_app/modules/compartments.py:41,164,363`),
so entry point 4 ships to MosaicSES users. Run the MosaicSES unit and **full**
e2e gate against this branch before release, and re-check MosaicSES after the
SESPy deploy. MosaicSES's own sign defaults are a follow-up issue there.

### Left as is

- `load_sample` (`data/sample_ses.json`, fully signed) and the template loader
  path.
- `link_rules.classify` and the rule table: they still decide which
  transitions are valid. The rule table's signs stay in `constants.py` because
  the R rules parity test pins the table to R; nothing reads them to seed a
  sign.

## R pin and parity fixtures

R v1.36 changed `detect_polarity` and removed the rule-default helpers, so the
k1b parity fixtures encode signs SESPy will no longer produce. `sync()` refuses
to move the pin until every local pin (5 k1 + 3 k1b fixtures,
`r_template_catalogue.py:95-98`) and `sespy/data/r_kb/ses_connection_db.json`
already carry the new tag, so the order is:

1. Check out R at v1.36.3 (`31e06e5`) in a clean worktree (the capture
   scripts need `git describe --tags` to equal the tag).
2. Set `K1_TAG`/`K1B_TAG` (`scripts/capture_k1_fixtures.R:10`,
   `scripts/capture_k1b_fixtures.R:24`) and `K1_FIXTURE_TAG`/`K1B_FIXTURE_TAG`
   (`tests/parity/k1_fixtures.py:13`, `tests/parity/k1b_fixtures.py:13`) to
   v1.36.3.
3. Extend the k1b harness to source `functions/polarity_evidence.R` (R's
   `detect_polarity` and `generate_smart_connections` call
   `evidenced_polarity()`); update `expected_worked` to R's v1.36.3 output;
   add `polarity_source` to the connections rows and `source` to the lookup
   `match`.
4. Rerun `capture_k1_fixtures.R`, `capture_k1b_fixtures.R` and
   `export_r_connection_db.R`.
5. Add `functions/polarity_evidence.R` to `K1B_R_SOURCES`
   (`r_template_catalogue.py:76-77`).
6. Run `python -m scripts.sync_r_templates --r-root … --rev v1.36.3`, then
   `--check`.
7. Write the v1.35.6→v1.36.3 triage table in `docs/parity/R_SYNC.md` (87
   changed paths, per its step 2).
8. Update `tests/parity/test_k1b_fixture_shape.py` to allow `None` polarity
   and the new fields, and its pinned first worked row.

No fixture is retired: all three k1b fixtures still map to live R functions.
Update `docs/parity/k1b/R_SCORER_NOTES.md` and `SESPY_SCORER_NOTES.md`, which
describe the removed heuristic layers.

## Testing

- Unit: `detect_polarity`/`_polarity_from_match` return `None` for
  synonym-only, heuristic-only and best-match-is-synonym cases and
  `(sign, source)` for evidence; the rationale uses "affects" when unsigned;
  the picker renders unset and every reset path returns to unset; Standard
  Entry Add refused without a sign; Excel/QSEM unsigned rows come back in
  `ValidationResult.unsigned` (weight 0, "positive", plain Label); the
  template coverage test; the write guard on all three save paths; load with
  `polarity: null` leaves the connection out with a warning; the consensus tie
  keeps the current sign; the R wording test.
- Behaviour: wizard Finish refused while an accepted row is unsigned and
  allowed once signed; the "from:" line shows for KB evidence and hides after
  a change; Reverse clears an evidenced sign but keeps a picked one; picks
  survive a Claude re-render; the import Choose-signs step (all signed, some
  left out, re-map keeps chosen signs); Rate Connections refuses an unsigned
  rating.
- Update the tests that assert default, seeded or switch-based signs:
  `test_link_rules.py`, `test_isa_entry_link_rules.py`,
  `test_link_rules_e2e.py`, `test_excel_import.py`, `test_r_template_mapper.py`,
  `test_r_template_catalogue.py`, `test_connection_scorer.py`,
  `test_connection_polarity.py`, `test_network.py`,
  `test_wizard_review_polarity.py`, `test_wizard_k1b.py`,
  `test_wizard_e2e.py`, `test_kb_wizard_e2e.py`, `test_wizard_completion.py`,
  `test_claude_backend.py`, `tests/parity/test_k1b_fixture_shape.py`,
  `test_r_connection_kb.py`, `test_k1_sync.py`, `test_rate_connections_e2e.py`
  (L50-57 saves a rating without choosing a sign), and check
  `test_import_e2e.py` and `test_qsem_map_e2e.py`.
- i18n keys-present test for the new keys; full unit suite and the **full**
  e2e suite green (never gated on `-k "not e2e"`); the MosaicSES unit + full
  e2e gate against this branch; one manual run through each entry point.

## Release

SESPy v1.18.0 (minor: user-visible behaviour change). CHANGELOG entry citing
the expert review, rules v1.2 and the R release; R pin v1.36.3. Update
`docs/MANUAL.md` where it describes automatic signs (L148 polarity rules,
L150, L160 "Polarity (+ reinforcing or − opposing)", L166 rule pre-fill,
L190), bump its version line, and rerun `tests/make_docs_screenshots.py`
(Standard Entry and wizard screenshots change). Close #41; open the MosaicSES
follow-up and the rating-validation follow-up.

## Left to the builder

The picker widget (within the constraints above), the import step's exact
layout, message wording (in 9 languages), task order, and whether the
re-render fix keeps state in a dict or splits the SP4 output.
