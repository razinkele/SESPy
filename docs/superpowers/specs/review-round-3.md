# Review round 3: Evidenced Polarity in SESPy (spec at 1a2936e)

An independent reviewer checked the spec at 1a2936e against the following:
- the library (SESPy `main` 15fa804);
- the app at eeedf68;
- R v1.37.16;
- MosaicSES.

**Verdict:** nothing is blocking. Seven findings are Important and the rest Minor.

The rev 2 author applied the fixes and checked each finding against the code:
- 1-3, 5: the cited lines in the app and library;
- 4: the `_isa_from_dict` / `load_sample` / `Project.from_dict` call chain;
- R pin: `git diff v1.35.6 v1.36.0` on the pinned inputs.

One fix the reviewer suggested was wrong for QSEM: keying the re-map by (source, target), because duplicate QSEM links are not skipped. See finding 2.

## Important

### 1. Wizard Back drops sign picks (fixed)
**Finding.** `_on_back` (`sespy_app/modules/ai_isa_wizard.py` L1280-1291) leaves the suggestions to be rebuilt, and the 10→11 step rebuilds them (L1110-1113). So Back then Next loses every pick. R fixed the same problem in 1.37.2 and 1.37.6. The spec said those R changes had no counterpart.

**Resolution (A3, Non-goals, R table).**
- The review dict is keyed by (table, source id, source label, target id, target label). It survives the rebuild.
- An entry is applied again when both of its elements are unchanged. It is dropped when an element was removed, renamed or retyped.
- SP4 entries are dropped, and Start over empties the dict.
- New behaviour tests cover both cases.
- The Non-goals and the R table now say that 1.37.2/1.37.6 are ported for picks.

### 2. Import generation counter (fixed, with a correction)
**Finding.** `seq` (`import_data.py` L122, raised at L145) goes up only for valid QSEM/JSON uploads, so Excel uploads reuse picker ids. Picks keyed by (source, target) can also collide.

**Resolution (A5).**
- A new counter goes up on every upload.
- Picks are keyed by the row's index in `result.unsigned`.
- For the QSEM re-map, the reviewer's suggestion was to carry picks by (source, target) after id mapping. That is unsafe: `qsem_to_isa` does not skip duplicate links (`qsem_import.py` L148-163).
- Instead, each `ValidationResult.unsigned` entry is an `UnsignedRow(position, connection)`. The re-map applies picks by position, checked against the pair. This works because the re-map changes only element types, so the same data gives the same link order.

### 3. Numeric Strength overrode an explicit sign (verified, fixed)
**Finding, verified.** `excel_import.py` L284-290 reads a numeric Strength first, so `{strength: 2, polarity: "-"}` imports as `+` via `fcm_weight_to_fields(2)`.

**Resolution (L5).**
- An explicit polarity cell, then a signed Label, wins over the Strength's sign.
- A numeric Strength still sets the strength, and gives a sign only when no explicit sign exists.
- A conflict is kept explicit and warned about.
- A test covers it. The manual's FCM sentence (L424) follows.

### 4. Load and write guards disagreed (fixed)
**Finding.** The write guard skips anything other than `+`/`-`, but the load side spoke only of `null`. The spec did not say how left-out rows reach `Project.from_dict`: `_isa_from_dict` returns only `IsaData`, and `load_sample` shares it.

**Resolution (Representation, load side).**
- `_isa_from_dict` leaves out any polarity other than `+`/`-`.
- It gains an out-parameter, `left_out: list[Connection] | None`.
- `Project.from_dict` passes a list into `unsigned_on_load`. `load_sample` passes none, so it drops and logs.
- `validate_project_payload` still rejects a non-null bad value, as today.
- Tests are added.

### 5. A null rating counted as `-` (fixed)
**Finding.** `recompute_consensus` (`network.py` L1756-1757) counts `+` votes and treats everything else as `-`.

**Resolution.** Moved from Non-goals into L8:
- only `+`/`-` ratings count toward the sign;
- with none valid, the connection keeps its sign;
- rejecting bad ratings on load stays a follow-up.

### 6. Consensus ties depended on history (fixed)
**Resolution (L8).**
- A count tie is broken by the summed confidence per sign (`_rating_weight`, the weighting `polarity_posterior` uses).
- Only an exact tie in both keeps the stored sign. That sign is itself a chosen or evidenced one, and the connection already shows as contested, so the facilitator settles it.
- `tests/test_bayes_consensus.py` L145-152 ("UNWEIGHTED majority (tie -> '+')") is added to the Update list.

The suggested option "keep the current sign only if a rater chose it" is not used: in a tie, both signs always have a rater.

### 7. D3 versus Goal 1 (fixed)
**Resolution.** Goal 1 and the load side now say plainly that D3 is a deliberate exception for backward compatibility. Every scanned project, template and sample has the key. `_isa_from_dict` counts missing-key connections and logs them once per load, and a test checks the log.

## Minor

### 8. Mixed languages in the import preview (fixed)
- The card header and a one-line instruction become keys, with the other preview strings.
- The library's `ValidationResult.errors`/`warnings` stay English, as today. This is stated as a known limit.

### 9. Divergences from R (fixed)
A new "Divergences from R" section lists:
- Standard Entry: refusing Add instead of R's dialog;
- D4 versus R's Confirm needing every row;
- Wizard Finish;
- the Kumu Label rule and the U+2212 extension;
- numeric Strength versus an explicit sign;
- the Claude backend;
- loading (D2, D3);
- consensus.

Two changes went into the text:
- The left-out count is added to the notification after Commit (A5).
- L5 now states R's Label rule exactly: the first character after trimming, so `+strong:4` gives `+`. SESPy's planned rule already matched it.

### 10. Stale rule-number comments (fixed)
L4 adds `constants.py` L211 ("Rule 14" → 13), and `data_structure.py` L87 and `network.py` L1391 ("Rule 12" → 11).

### 11. R pin compared from the wrong tag (fixed)
"R pin" item 3 now also compares from the current pin, v1.35.6. Three more pinned inputs changed at v1.36.0, each with the tests it feeds:
- `functions/dapsiwrm_connection_rules.R` feeds `test_r_rules_parity.py`;
- `functions/template_loader.R` feeds `test_r_category_parity.py` and the catalogue/sync tests;
- `modules/ai_isa/connection_generator.R` feeds the k1b fixtures and the scorer golden block.

The triage therefore covers seven pinned inputs.

### 12. Anchor slips (fixed)
- `_row_id` (`ai_isa_wizard.py` L170) serves the free-text rows, not the suggestions; the spec now says so.
- The app's `README.md` L15 ("currently `v1.23.1`") is added to the Release step.
- `docs/MANUAL.md` L424 is added to the manual list.

### 13. Test gaps (fixed)
Added tests:
- `replace`, `with_modified_now` and `from_isa` emptying `unsigned_on_load`;
- an all-unsigned Excel file staying valid with every row in `unsigned`;
- the write guard's log line;
- the app's left-out count after Commit;
- the new Back, upload-counter and duplicate-pair cases.

### 14. Release order (fixed)
Release now says:
- Get both branches green, then tag v1.25.0 and re-pin and tag the app immediately.
- MosaicSES declares `sespy>=1.13.0`, so either publish the two close together or cap MosaicSES at `sespy<1.25` until it moves to the pair.
- If no app release pinned 1.24.0 first, app 1.5.0 also carries the app side of 1.24.0.

## Still not verified
These are carried over from round 2:
- which R release laguna runs;
- the app beyond the eeedf68 read copy;
- that #53 merges as is;
- the R capture scripts were not run.

## Post-approval corrections (2026-12-16)
These were found while writing the implementation plan. Neither changes the design.
- **R-pin table.** Finding 1 said the 1.37.2 and 1.37.6 rows were corrected, but they still read "no counterpart". They now say "ported (A3)", matching the A3 text the user approved.
- **Testing.** A stale line, "Consensus tie keeps the current sign", contradicted L8 and is removed.
- **App version.** sespy-app 1.5.0 is already claimed by the biomass release, which pins sespy 1.24.0 (`docs/food-web-biomass` plan, Task 13). This work therefore ships as sespy-app 1.6.0. The library stays at 1.25.0.
