# Evidenced Polarity in SESPy (R v1.36 parity)

**Date:** 2026-11-19. **Issue:** razinkele/SESPy#41. **Base:** `main` 0c38fbb
(v1.17.0, schema 9, R pin v1.35.6). **Target:** SESPy v1.18.0.
**Authority:** the R design `MarineSABRES_SES_Shiny/docs/superpowers/specs/2026-11-17-evidenced-polarity-design.md`
(SESTool, shipped in R v1.36.0, live as v1.36.3). Where this document is
silent, the R design decides; where SESPy has no counterpart, this document
says so.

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
- No new evidence sources beyond R's. The context knowledge base's
  `references` (used by the KB report's evidence table) stay report-only.
  *(Our call: R does not use them; adding them would diverge.)*
- No sign editing for existing connections in the Standard Entry edit panel
  (it edits the description only today). Out of scope.
- MosaicSES needs no change (it loads compartments with `Project.from_dict`;
  saved signs are unchanged).

## Anti-goals

- A sign control that looks optional but silently becomes `+` (today's
  radios preselect `+`, the wizard switch is boolean, and `or "+"` backs both
  up).
- "Typical: −" hints next to the picker.

## SESPy today (from a code survey of `main` 0c38fbb)

| Entry point | Today with no evidence | File |
|---|---|---|
| Standard Entry add link | rule sign, else `+`; radio preselects `+`; re-seeds on endpoint change, overriding the user | `modules/isa_data_entry.py` L89-94, L186-193, L494-496; `link_rules.py` L55-72 |
| SES Wizard, rule-based scorer | KB sign for exact **and** synonym matches; keyword heuristics; final `+` | `connection_scorer.py` L127-184 (port of R `detect_polarity`) |
| SES Wizard, Claude backend | the LLM's sign | `claude_backend.py` L214-260, L395-458 |
| SES Wizard review/Finish | boolean switch per row (cannot be unset) | `modules/ai_isa_wizard.py` L382-386, L1300-1405 |
| Rate Connections | radio preselects `+`; `or "+"`; consensus tie → `+` | `modules/rate_connections.py` L194-196, L277; `network.py` L1315-1344 |
| Excel/Kumu import | first polarity cell, else Label `-` → `-`, else `+`; FCM weight 0 → `+` | `excel_import.py` L120-147 |
| QSEM import | absent/unknown/"neutral" → `+` | `qsem_import.py` L156-160 |
| R templates | absent sign → `+` (never fires on the 11 shipped templates) | `r_template_mapper.py` L163 |
| Data model | `Connection.polarity` defaults to `+`; JSON `null` passes the validator and round-trips as `None` | `data_structure.py` L152-163, L190-243; `persistent_storage.py` L104-109 |

KB matches already carry a literature `source` (all 137 entries of
`data/r_kb/ses_connection_db.json`), but `KBMatch` drops it.

SESPy has no CLD editor and no graphical SES creator, so R entry points 3
and 4 have no counterpart.

## What counts as evidence

As R (its section "What counts as evidence"):

- an **exact** knowledge-base match: `r_connection_kb.lookup_knowledge_base`
  with `match_quality == "exact"` (both regex patterns hit) **and** a
  non-empty `source`. Wherever such a sign is shown, its citation is shown as
  "from: <citation>";
- a sign in a shipped template;
- a `+`/`-` in an imported file (polarity column, Kumu Label starting with
  `+`/`-`/U+2212, a non-zero FCM weight, a QSEM `positive`/`negative`);
- a sign the user chose earlier, including a rater's own rating.

Not evidence: synonym KB matches, the keyword/phrase heuristics, the rule
table's signs, and signs proposed by the Claude backend. *(Our call for
Claude, following R's treatment of ML predictions: a model's guess is not
evidence.)*

## Design

### Representation

A suggested-but-not-accepted connection may carry `polarity = None`. That
state lives only in pending objects (wizard suggestion rows, the import
"choose signs" step, the Standard Entry form before Add). It never reaches
`Project.isa.connections`.

Persistence guards this. `validate_project_payload` rejects a connection
whose `polarity` is not `+` or `-`, **including `null`** (today `null`
passes). An absent `polarity` key on load keeps today's `+` default, since
every SESPy writer always writes the key and old files must load unchanged.
*(Our call.)* The `Connection` dataclass default stays `+` for internal and
test construction; no user-facing path may rely on it (the anti-goal is
enforced at each entry point and by the validator on save).

`ConnectionSuggestion` (`data_structure.py` L793-803) gets
`polarity: str | None` and a new `source: str = ""` (citation). These are
in-memory only and never serialised, so there is no schema bump.

### Shared sign picker

One small builder (for example in `sespy/ui_helpers.py` or next to the
existing polarity widgets), used at every entry point: two choices,
reinforcing (+) and opposing (−), with **nothing selected** unless a sign is
evidenced or already chosen, and a "Choose a sign" prompt while unset. When
the sign is KB evidence it shows "from: <citation>" underneath; the line
disappears once the user changes the sign. Value `"+"`, `"-"` or `None`.
Labels come from new translated keys in all 9 languages (the current
`CONNECTION_POLARITY_LABELS` are hard-coded English); reuse R's wording.
The widget is the builder's choice (radio buttons with no `selected`, or a
select with an empty first choice), provided "unset" is a real, visible
state. Read the Shiny for Python skill references (see CLAUDE.md) before
writing it.

### Entry points

1. **SES Wizard: rule-based scorer** (`connection_scorer.py`,
   `r_connection_kb.py`).
   - `KBMatch` carries `source`. `_polarity_from_match` returns
     `(sign, source)` only for an exact match with a source, otherwise
     `(None, "")`. The heuristic layers and the final `+` go.
     `_generate_smart_connections` keeps its scoring (confidence 4 exact,
     3 synonym), but a synonym match no longer supplies the sign.
2. **SES Wizard: Claude backend** (`claude_backend.py`). Suggestions keep
   the LLM's rationale but arrive with `polarity = None`. The prompt and JSON
   schema stop asking for a sign (or the returned sign is discarded; the
   builder decides which, with the validation at L395-458 adjusted).
3. **SES Wizard review and Finish** (`modules/ai_isa_wizard.py`).
   - The per-row switch becomes the shared picker (nothing selected when
     unset, "from:" line for KB evidence).
   - Finish refuses while any kept suggestion is unsigned and says "N
     connections need a sign before you can finish", scrolling to or marking
     the first unsigned row. *(Our call: SESPy has a single Finish, not R's
     per-card approve; refusing keeps "must pick before accept".)*
   - The dedup at L514-527 keys on polarity; it must treat unsigned rows
     consistently (two unsigned duplicates collapse; an unsigned row does not
     collapse into a signed one).
4. **Standard Entry** (`modules/isa_data_entry.py`, `link_rules.py`).
   - The `new_polarity` radio starts unset; the `_seed_polarity` effect and
     `seed_polarity`/`default_polarity` are removed (R removed
     `default_polarity_for_matrix` and `get_rule_default_polarity`).
     `link_rules.classify` and the off-rule note stay.
   - Add is refused with a translated message while no sign is chosen; the
     `or "+"` goes. The three hard-coded English notifications at
     L480/484/491 move to translated keys while this code is touched.
   - After Add, the picker resets to unset (not to the last sign).
5. **Rate Connections** (`modules/rate_connections.py`, `network.py`).
   - A new rating's sign starts unset (an existing rating keeps its sign);
     saving a rating without a sign is refused; the `or "+"` goes.
   - `recompute_consensus` on a tie keeps the connection's current sign
     instead of choosing `+` (the raters disagree evenly, so neither side is
     evidence; the sign it already had was chosen earlier). *(Our call.)*
   - `bayesian_consensus` and `_perturbed_connections` are analysis only and
     stay.
6. **Excel/Kumu import** (`excel_import.py`, `modules/project_io.py` or
   wherever the import modal lives).
   - `_row_polarity` returns `None` instead of the final `+`; a weight of 0
     gives no sign. Rows with a sign keep it.
   - A new "Choose signs" step after reading a file lists the unsigned rows
     (from → to, shared picker each). Import completes once every row has a
     sign; Cancel imports everything else and reports how many were left
     out. A file with no signed row and nothing chosen imports no
     connections and says so. *(Our call, mirroring R's Standard Entry sign
     dialog and its import review; SESPy has no import review.)*
   - The rule that a numeric weight overrides an explicit polarity column
     (L223-227) is left as is.
7. **QSEM import** (`qsem_import.py`). `positive`/`negative` keep their
   sign; absent, unknown or `neutral` give `None` and go through the same
   "Choose signs" step.
8. **Templates** (`r_template_mapper.py`). Template signs are evidence. Add
   a test that every connection in every shipped template (7 MarineSABRES +
   4 SESPy examples) has an explicit `+`/`-`, then make an absent sign an
   error in the mapper instead of `+` (R removed its `%||% "+"`).

### Left as is

- `load_sample` (`data/sample_ses.json`, fully signed) and the template
  loader path.
- `link_rules.classify` and the rule table: they still decide which
  transitions are valid. The rule table's signs stay in `constants.py` only
  because the R rules parity test pins the table to R; nothing reads them to
  seed a sign. *(Our call.)*

## R pin and parity fixtures

R v1.36.0 changed `detect_polarity` and removed the rule-default helpers, so
the k1b parity fixtures (`tests/parity/r_fixtures/k1b/*.json.gz`, pinned to
R v1.35.6) encode signs SESPy will no longer produce. The pin moves to the
current R release, v1.36.3 (`31e06e5`), via `python -m scripts.sync_r_templates`
(never hand-edited), and the k1b fixtures are regenerated from R at that tag.
Fixtures for behaviour R deleted are retired, not hand-edited.

## Testing

- Unit: `_polarity_from_match` returns `None` for synonym-only and
  heuristic-only cases and `(sign, source)` for exact matches with a source;
  the picker renders unset; Standard Entry Add is refused without a sign;
  Excel/QSEM rows without a sign come back `None`; the template coverage
  test; the validator rejects `polarity: null`; the consensus tie keeps the
  current sign.
- Behaviour: wizard Finish refused while a row is unsigned and allowed once
  signed; the "from:" line shows for KB evidence and hides after a change;
  the import "Choose signs" step (complete, cancel); Rate Connections refuses
  an unsigned rating.
- Update the tests that assert default or seeded signs (from the survey:
  `test_link_rules.py`, `test_isa_entry_link_rules.py`,
  `test_link_rules_e2e.py`, `test_excel_import.py`, `test_r_template_mapper.py`,
  `test_r_template_catalogue.py`, `test_connection_scorer.py`,
  `test_connection_polarity.py`, `test_network.py`, the wizard tests,
  `test_rate_connections_e2e.py`).
- i18n: new keys in all 9 languages with a keys-present test; full unit
  suite and the **full** e2e suite green (never gated on `-k "not e2e"`);
  one manual run through each entry point.

## Release

SESPy v1.18.0 (minor: user-visible behaviour change), CHANGELOG entry citing
the expert review, rules v1.2 and the R release, the MANUAL version line and
any manual text that describes automatic signs, R pin v1.36.3. Close #41.

## Left to the builder

Widget choice for the picker, the import step's layout, exact message wording
(in 9 languages), how the Claude backend stops supplying signs, task order,
and whether `default_polarity`/`seed_polarity` are deleted outright or
reduced to private helpers used only by tests (deleting is preferred).
