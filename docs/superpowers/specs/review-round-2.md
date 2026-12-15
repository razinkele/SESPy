# Review round 2: Evidenced Polarity in SESPy (design rev 2, 2026-12-15)

Reviewed against library `sespy-evpol-v2` (SESPy `main` 15fa804, sespy 1.23.1,
plus `origin/feat/food-web-biomass` for PR #53), app read copy
`sespy-app-41-read` (eeedf68, sespy-app 1.4.2), MosaicSES checkout 850ea39 and
R `MarineSABRES_SES_Shiny` at v1.36.0 (`a2d4ea7`), v1.36.3 (`31e06e5`) and
v1.37.16 (`eb7c33d`), read with `git show` only.

**Reviewer:** the author of rev 2, reading it again as a fresh reader. This is
not an independent review.

**Method.**
- Every backticked file path in the spec was script-checked for existence in
  the library, the app, MosaicSES and R v1.37.16 (`git cat-file -e`).
  Every path exists, except: short R names where the full path is also given;
  the two template globs (contents checked separately: 389 connections, all
  signed); the proposed new file `sespy_app/modules/_sign_picker.py`; and the
  skill reference names.
- Line anchors were spot-checked by printing the cited lines (fixes in R2-1).
- Every entry point that writes `project_data` in the app was grepped
  (`project_data.set`, `Connection(`, `polarity=`) in both trees.
- The issue's acceptance list and the 24 round-1 findings were mapped to the
  spec (tables at the end).

**Verdict: ready for the user's decisions after these fixes.** No blocking
item is left open; seven open questions (Q1-Q7) need the user.

---

## Findings

### R2-1. Stale or imprecise line anchors (Important, fixed)
- `excel_import.py`: sign decision is L284-290 (was L282-290); payload and
  validation L322-334 (was L316-333).
- `ai_isa_wizard.py`: `_render_suggestions_table` L339-413, `_on_finish`
  L1314-1405, step render L1438-1494.
- `constants.py` `RuleTarget` L216-219; `data_structure.py` weight read gate
  L291, `out_schema` chain L650-655; `network.py` consensus docstring L1741.
- Template count: 389 connections (4 SESPy examples 69 + 7 MarineSABRES
  320), not 349.

**Resolution:** corrected in the spec.

### R2-2. The i18n test covered English only; the issue asks for R's 9 languages (Blocking, fixed)
The issue's acceptance says the picker matches "R's wording and its 9
languages". Rev 2 first tested only the English strings of the verbatim keys.
**Resolution:** all 9 languages of the 7 verbatim keys are copied from R
v1.37.16. A library test compares every language string with R's, read with
`git show` and stored as a small fixture. SESPy-only keys still need 9
languages, but no R comparison.

### R2-3. `Project.unsigned_on_load` would be copied by `Project.replace` (Important, fixed)
`Project.replace` is `dataclasses.replace` (`data_structure.py` L756-760). It
copies every field, `compare=False` ones included, so every later edit would
carry the list and could repeat the warning.
**Resolution:** the list describes one load only. `replace`,
`with_modified_now` and `from_isa` return an empty list, and the app reads it
only at the three load sites (A8).

### R2-4. Leaving connections out on load is permanent after the next save (Important, fixed)
Autosave rewrites the project without the left-out rows, so they are gone
after one autosave. Rev 2 did not say so.
**Resolution:** the spec states it, and the warning text must say it.
Q2 (picker on load) remains the alternative.

### R2-5. Display of an unsigned rationale was underspecified (Important, fixed)
The library builds the rationale in English ("X affects Y", needed for k1b
parity). Rev 2 said the app shows "the translated verb" without saying how.
`ROW_JS` also treats a row as changed only when the picked sign differs from
`data-pol`.
**Resolution (A3):**
- For an unset row the app rebuilds the text as
  `from-label + t("polarity.affects") + to-label` from the row's
  `data-from-label`/`data-to-label`.
- Picking a sign on an unset row counts as a change, so the row shows the
  signed neutral wording (`wizard.verb_positive`/`verb_negative`).

### R2-6. The "old projects load unchanged" test had no corpus (Important, fixed)
"Every saved project fixture under `tests/`" did not say what is compared.
**Resolution:** the regression loads the 11 templates, the sample and every
project JSON fixture under `tests/`. Each must load with an empty
`unsigned_on_load`, and `to_dict()` must equal golden output captured on
sespy 1.24.0 before the change.

### R2-7. The library repo also ships `data/sample_ses.json` (Minor, fixed)
The library's repo-root copy is byte-identical to the app's and is used by
`tests/test_autosave.py` and `tests/test_bayes.py`. **Resolution:** it is in
the library regression corpus. The app keeps its own sample test (A6).

### R2-8. The issue pins v1.36.0; the spec pins v1.37.16 (Minor, fixed)
**Resolution:** Q5 says to update the issue's acceptance item when the pin is
decided.

### R2-9. The re-pin ships 6 changed Response Measures strings (Minor, fixed)
`translations/modules/response_measures.json` is vendored whole and changes
between v1.36.3 and v1.37.16. **Resolution:** named in the library CHANGELOG
item (Release step 2).

### R2-10. A MosaicSES builder passing `None` would lose links silently (Minor, fixed)
MosaicSES builds connections in its own code (`bowtie_bridge._add`,
`archetypes`, `materialise`, `seed_loader`, `curonian`). Today all of them
pass `+`/`-`, but the write guard would drop a `None` with only a log line.
**Resolution:** the MosaicSES follow-up issue must check this. The MosaicSES
full gate stays in Release.

### R2-11. The app anchors come from an unrefreshed read copy (Minor, noted)
The app copy was not fetched for this review.
**Resolution:** stated in the header. Re-check the anchors on the app's
`main` before building. App 1.5.0 is "or the next minor".

### R2-12. The Claude prompt teaches signs beyond the JSON examples (Important, fixed)
`_SYSTEM_PROMPT` (L134-225) has a whole sign section: rules, and worked sign
examples at L150-164 ("the response REDUCES the pressure"). It also has the
rubric (L169-170) and the "polarity choice" line (L189). Rev 2 named only the
JSON examples and the rubric.
**Resolution (L3 and the table):** all of these are removed or reworded.

### R2-13. The import Commit label must follow the picks (Minor, fixed)
Today the label is set once, on upload (`import_data.py` L151-155).
**Resolution:** A5 says the label updates reactively.

### R2-14. "Blocks direct import" in the issue vs Q4 (Important, fixed)
SESPy has no direct import that bypasses the preview.
**Resolution:** A5 states how the acceptance item is met: no unsigned row is
imported, and nothing is imported silently. Q4 keeps the stricter
alternative: Commit disabled until every row is signed or removed.

### R2-15. Entry-point sweep: no further paths found (checked, no change)
An unfiltered grep of `sespy_app/` and `app.py` for `project_data.set`,
`Connection(`, `IsaData(`, `_replace(`, `_persist(` and `connections=`
finds connections written only by the entry points in the spec. The wizard's
Next (L1012, L1018, L1081-1086) writes metadata and elements and keeps or
prunes existing connections; PIMS, stakeholders and the Response Register
write other project parts. In detail:
- `ai_isa_wizard.py` Finish
- `isa_data_entry.py` Add and edit; the edit panel saves the description only
- `rate_connections.py`
- `import_data.py`
- `templates.py`, `project_io.py` and `recent_projects.py`: loads
- `analysis_food_web.py` L120-150: sets `feeding` and `food_web` on existing
  connections and elements, adds no connection

The simplifier does not write the project. Two library sites assign signs
only to derived, never-persisted graphs: `food_web.py` L260-262 and the
`network.py` loop polarity. Both are listed in the spec. No other library
writer of `Connection(` exists besides those in the table.

### R2-16. Short R file names in the spec (Minor, fixed)
`common/choices.json`, `common/labels.json` and `SESPY_SCORER_NOTES.md` now
carry their full paths.

### R2-17. Rules v1.2 renumbered the framework rules (Important, fixed)
At v1.35.6, `DAPSIWRM_FRAMEWORK_RULES.md` numbered R → R as rule 14; at
v1.36.0 (rules v1.2) it is rule 13. Rules 6/7 were merged into rule 6, and the
later rules moved down by one. SESPy's `RuleTarget.rule_id` strings come from
the old numbering. `rule_id` is not shown in the app, but the re-pin makes
the comment and the table wrong.
**Resolution:** L4 lists the renumbering, and `tests/test_link_rules.py`
follows it. R still carries `target_polarities` at v1.37.16: v1.36.0
removed only the helpers that read them (`get_rule_default_polarity`,
`default_polarity_for_matrix`, `infer_connection_polarity`). So
`test_r_rules_parity.py` and `RuleTarget.polarity` stay valid.

### R2-18. A new library can meet an old app outside the server (Important, fixed)
MosaicSES declares `sespy>=1.13.0` and resolves the UI through
`multises_app/sespy_ui.py`. A dev environment can therefore pair sespy
1.25.0 with an older `sespy_app`. A deprecation shim would let the old wizard
start and turn every `None` sign into `-`.
**Resolution:** Release explains the pairing. New Q7 recommends removing the
names, so a mismatched pair fails loudly at import.

### R2-19. Q1's "R saves no citation" was too strong (Minor, fixed)
R keeps no citation on accepted connections (matrix cells). It does save
the AI assistant's pending suggestions, `polarity_source` included, for
session recovery (`modules/ai_isa/data_persistence.R:22-33, 558-562`).
**Resolution:** the Schema paragraph and Q1 say exactly that. SESPy has no
saved wizard review state, so the recommendation stands.

### R2-20. R wording reuse was inconsistent (Minor, fixed)
`polarity.sign_dialog_title` was listed as verbatim, while "import step
title" was listed as SESPy-only. R strings that exist but are not reused
were not explained.
**Resolution:** the import step title is `polarity.sign_dialog_title`. The
spec lists the R keys it does not reuse (`needs_sign_count`,
`left_out_unsigned`, `approve_blocked`, `direct_import_blocked`,
`model_*_unsigned`, `export_left_out_unsigned`, `closes_loop`, `unset`),
with the reason: each names an R control or feature SESPy lacks.

### R2-21. The import step would mix languages (Minor, fixed)
"Load into project", the preview strings and the "Imported N elements…"
summary are hard-coded English (`import_data.py` L151-155, L160-190,
L265-269). A translated Commit label would sit next to them.
**Resolution:** they become keys in the same release.

### R2-22. QSEM re-map key checked (no change)
`qsem_to_isa` numbers elements by position (`N001`…, `qsem_import.py`
L129-131), independent of the assigned type. So signs keyed by mapped
(source, target) survive the re-map. The spec now says so.

### R2-23. Version targets assumed the next numbers (Minor, fixed)
The app may need a release pinning sespy 1.24.0 before this one.
**Resolution:** the targets read "first library minor after 1.24.0"
and "first app minor after the one pinning 1.24.0", expected 1.25.0 and
1.5.0.

---

## Issue #41 acceptance → spec

| Acceptance item | Where met |
|---|---|
| No code path assigns a sign without evidence; persistence refuses an unsigned connection | L2-L8 (sources), A2-A5 (UI), L1 write guard; tests in Testing (library and app) |
| Sign picker, nothing preselected, in every entry point that can create an unsigned connection; R's wording, 9 languages | Shared picker (A1) in A2, A3, A4, A5 (and on load if Q2 = picker); R2-2 nine-language test; entry-point sweep R2-15; R entry points without a SESPy counterpart listed |
| Import blocks direct import with unsigned rows and keeps signs picked in review | A5 (no bypass; picks kept, including through the QSEM re-map), R2-14, Q4 |
| Test that every shipped template connection has an explicit sign | L7 (11 templates), A6 (app sample), R2-7 |
| R pin moves; existing saved projects load unchanged | "R pin" (v1.37.16, Q5); L1 load side; R2-6 regression |

## Round-1 findings → rev 2

| # | Round-1 finding | Addressed in rev 2 |
|---|---|---|
| 1 | Validator change breaks Excel/QSEM import before Choose-signs | `ValidationResult.unsigned` (Representation), L5, L6, A5 |
| 2 | Persistence guard on the wrong side; strict load loses autosave | Write guard in `Project.to_dict`; load side leaves out with `unsigned_on_load`; Q2; R2-3, R2-4 |
| 3 | `ConnectionSuggestion.source` clash | `polarity_source` (Representation); `KBMatch.source` |
| 4 | Pin move and fixtures cannot work as written | "Re-pin procedure" steps 1-9 (library and app, all 8 local pins, DB export, harness sourcing, `K1B_R_SOURCES`, triage) |
| 5 | Radio with no `selected` preselects `+` | Shared picker constraints and tests |
| 6 | Neutral verb when unset | L2 ("affects"), A3 display rule (R2-5) |
| 7 | Reverse clears an evidenced sign | A3 Reverse |
| 8 | Claude rationale carries a direction | L3, Q6, R2-12 |
| 9 | MosaicSES embeds Standard Entry | MosaicSES section (re-located to `sespy_ui.py`/`compartments.py`), signature kept (A2), R2-10 |
| 10 | Weight 0 next to a polarity cell; non-`+`/`-` cell | L5 (FCM Strength 0 → consult column/Label; other cell → unsigned + warning) |
| 11 | QSEM re-map loses chosen signs | A5 QSEM re-map |
| 12 | Re-render wipes picks | A3 Re-render and keyed review state |
| 13 | Test list incomplete | Testing, split into library and app lists |
| 14 | Unsigned dedup unreachable | A3 Finish (check before dedup) |
| 15 | Approve-all is the closer R analogue | A3 Finish note; R 1.37.9 row in the R table |
| 16 | "Exact" = R's best match | What counts as evidence |
| 17 | Context-KB `references` | Non-goals (anchors updated to v1.37.16 L725-747) |
| 18 | Kumu Label rule | What counts as evidence; L5 |
| 19 | `detect_polarity` signature; scorer notes | Representation signatures; Re-pin (scorer notes) |
| 20 | Rating polarity | Non-goals (follow-up) |
| 21 | `CONNECTION_POLARITY_LABELS`, `link_rules` docstring | Shared picker (deleted, no shim needed), L4 |
| 22 | How R's wording is brought over | Translations (hand-copied, 9 languages tested, R2-2) |
| 23 | Manual and screenshots | Release step 3 (manual now in the app repo, anchors re-checked) |
| 24 | Excel Cancel semantics | A5 explicit Commit label and "Remove this link"; Q4 |

## Not verified

- Which R release laguna runs today (R_SYNC's pin policy). Q5 depends on it.
- The app's current `main` beyond the read copy at eeedf68 (R2-11).
- That #53 merges as is: its `ValidationResult.warnings` and schema 12 are
  assumed.
- The R capture scripts were not run. That the k1b fixtures are unchanged
  between v1.36.0 and v1.37.16 (apart from tag and commit) is inferred from
  the unchanged R sources.
