# Plan review, round 1: evidenced polarity plan (2026-12-16)

An independent fresh-read review of `2026-12-16-evidenced-polarity.md` (at 037dbb8) found 1 blocking, 11 important and several minor findings. All are applied in the plan. Each entry gives the finding, what was checked, and the fix.

## Blocking

**1. The temporary SHA pin breaks app CI.**
- Checked: `tests/test_deploy_script.py` asserts at import that the pin matches `@v(\d+\.\d+\.\d+)` (`_PIN_MATCH`), and `deploy/deploy.sh` parses the pin the same way.
- Fix: A9 Step 4 makes the same TEMP commit replace the assert with `pytest.skip(..., allow_module_level=True)` when the pin is not a tag, and says never to deploy from it. A10 restores the assert (in its Files list and in Step 1) and runs that test with the tag pin.

## Important

**2. A4: `tests/test_kb_wizard_e2e.py` clicks Finish (its step 6).**
Fix: a new step picks a sign on every accepted row before Finish. The file runs in CI; run it locally only if CI fails on it.

**3. A6/A7: an import would raise the load warning.**
- Checked: `_on_commit` calls `event_bus.emit_project_loaded()`.
- Fix: A6 commits a project with an empty `unsigned_on_load`, and `test_import_commit_does_not_raise_load_warning` is added.

**4. L10 Step 1 command.**
Fix: the command uses the full clone path in each command and `v1.37.16:./translations/...`. The step says L10 needs only L1's clone, not R, and gives a read-only fallback to the shared checkout.

**5. L2: the source of `UnsignedRow.position` was undefined.**
- Fix: `position` is defined as the index, in the raw payload's `connections` list, of each row whose polarity is not `+`/`-`, in order.
- `test_validate_payload_fills_unsigned_with_positions` is added.

**6. L12: the MosaicSES gate named a non-existent file.**
- Checked: there is no "Edit Data" e2e file. MosaicSES CI (`ci-cd.yml`) only checks imports and runs no tests. Its e2e tests are pytest files with their own app fixture. The README's `shiny` env does not exist on this machine.
- Fix: L12 Step 1 gives:
  - the env (`sespy`, with an import check first);
  - the unit command;
  - two named e2e files, one at a time: `test_overlay_editors_e2e.py` and `test_cross_view_e2e.py`. Both use the compartments editor that loads `isa_data_entry`.
- The header and L12 call the gate "reduced". Accepting that reduction is part of L12's stop question.

**7. L13: the release steps were in the wrong order.**
Fix: L13 now runs:
1. a local consumer check;
2. commit and push the release commit;
3. re-point the app pin to that SHA and wait for app CI;
4. mark the library PR ready.

**8. The characterise-first rule was applied unevenly.**
- Fix: the rule is limited explicitly to changes of an **existing** visible result: Review Focus item 5 and L4-L6.
- Tasks that add a refusal or a picker (L2, L7, L9, A2-A6) rewrite the old tests in the change commit instead. The rule text says so.
- L8 and L9 now have CHANGELOG entries.

**9. Missing tests.** Added:
- `test_row_change_resets_sign` (A5);
- `test_claude_sp4_row_starts_unsigned` (A3);
- `test_preview_lists_import_warnings`, with A6 listing warnings itself when app 1.5.0 has not landed;
- `test_picker_shows_choose_a_sign_prompt_while_unset` (A1) and `test_unset_row_shows_choose_a_sign_prompt` (A3).

**10. L10: no table of the SESPy-only keys.**
- Fix: a table of 18 keys with their English text.
- Five texts are copied verbatim from today's hard-coded strings:
  - three in `isa_data_entry._add_connection`: "Pick source and target elements.", "Source and target must differ.", "That connection already exists.";
  - two in `import_data.py`: "No file uploaded yet.", "Load into project".
- The key names are proposals; the builder checks `core.json` for duplicates first.

**11. A10: the fallback "1.6.0 also carries the app side of 1.24.0" had no step.**
Fix: A10 Step 0 checks whether app `v1.5.0` is tagged. If it is not, it stops and asks the user to choose:
- (a) wait for 1.5.0;
- (b) merge the biomass app branch, rerun its tests and the food-web e2e, and write a combined CHANGELOG.

**12. L1: R access and checks were underspecified.**
- Checked: the capture scripts' only `pkg::` use is `jsonlite::`. On 2026-12-16, `micromamba create --dry-run -c conda-forge r-base r-jsonlite` solved on win-64 (r-base 4.6.2, r-jsonlite 2.0.0).
- Fixes:
  - "R + jsonlite" replaces "packages unknown".
  - New option (c): the conda env `rcap`, with the dry run to repeat first.
  - Option (b) now gives the transport: push the branch, commit on the other machine, fetch here.
  - New done-check: the k1 fixtures and the DB differ only in `r_tag`/`r_commit`.
  - New fallback: with no R by L6, stop; L6, A8 and L13 stay blocked, and the fixtures are never hand-edited.

## Minor

- **L0 4b, golden capture.** The corpus is the 11 templates plus `data/sample_ses.json`. The capture ships as `scripts/capture_polarity_goldens.py`, because multi-line `python -c` fails under `micromamba run` on Windows.
- **L2.** The command uses `tests/test_schema_v*.py`.
- **L11.** The tests are split into a library run and an app run.
- **L9 Step 1.** The command is added.
- **A10.** The lock command is added for `sespy-lib-v1250`.
- **A6/A7 fixtures.** Named:
  - `import_two_unsigned.xlsx`: two unsigned rows, plus a conflict row;
  - `qsem_neutral_dup.json`;
  - `project_one_null_sign.json`.
- **Local e2e.** A cold server gets a warm-up load or one retry.
- **A3.** Each test now names its file. "FAIL" means the new tests fail; baseline reds in those files are expected to turn green.
- **A3/A4.** A3 uses A4's 5-tuple key from the start. A3 may split off the Finish gate into its own commit.
- **Header.** Two deviations from the spec are listed: the separate R clone instead of a worktree, and the reduced MosaicSES gate.
