# Evidenced Polarity (R parity, issue #41) Implementation Plan

**Plan status:** approved by the user 2026-12-16. Execution starts at L0 once PR #53 is merged and `v1.24.0` is tagged.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** SESPy never puts a sign on a connection unless there is evidence for it or the user chose it. Every entry point offers a translated sign picker with nothing preselected. R's pin moves to v1.37.16.

**Architecture:**
- **Library `sespy` 1.25.0:**
  - persistence: the write guard in `Project.to_dict`, the load-side leave-out, `Project.unsigned_on_load`, `ValidationResult.unsigned`;
  - evidence-only signs in the scorer, the importers, consensus and the Claude backend;
  - translation keys;
  - the R re-pin;
  - finally, removal of the sign-inventing helpers.
- **App `sespy-app` 1.6.0:** pins the library, adds one shared picker, and wires it into Standard Entry, the wizard, Rate Connections, import and the load warning.
- **No schema bump** (D1).

**Tech Stack:** Python 3.12, Shiny for Python (1.10.1 in the `sespy` env here, 1.9.0 in CI), pytest, Playwright (standalone e2e scripts), R (capture scripts only).

**Spec:** `docs/superpowers/specs/2026-11-19-evidenced-polarity-design.md`, approved 2026-12-16 (rev 3). Read it with this plan. Where they differ, the spec wins, with one deliberate exception: the spec's "full app e2e" and "MosaicSES full e2e" gates run in CI (or on a machine that can hold them), never as a whole suite on these laptops, which run out of memory. Locally only single e2e files run (see Global Constraints). The spec's "one manual run through each entry point" is A10 Step 2b. Two further deviations, both about execution, not design: (1) the MosaicSES gate is **reduced** (MosaicSES CI runs no tests; locally only single e2e files run, L12), and the user accepts that at L12's stop; (2) R at the tag comes from a **separate clone** outside OneDrive (L1 Step 2), not from "a clean worktree" of the R checkout as the spec's re-pin step 1 says, so the shared R `.git` is never written to. Below, "spec L5" means the spec's library item L5 and "spec A3" its app item A3. The plan's own tasks are numbered L0-L13 and A1-A10 and do not match the spec's numbers.

**Versions:**
- **sespy 1.25.0**: the next minor after #53's 1.24.0. No other branch claims 1.25.0.
- **sespy-app 1.6.0**: the biomass plan (`docs/food-web-biomass`, Task 13) claims app 1.5.0 for its sespy 1.24.0 pin, and DELL's unpushed 1.4.3 claims 1.4.3. 1.6.0 is the next free app minor.

## Global Constraints

- **The user does the releases.** Changes reach `main` only through PRs. Never merge, tag, publish to conda or deploy without the user's explicit go-ahead.
  - At each stop point the controller pushes the branch and opens the PR (`gh pr create`). `gh` is at `/c/Program Files/GitHub CLI/gh.exe`, not on PATH. Alternatively, write the house hand-off scripts (`~/prNNN.sh` / `~/tagNNN.sh`, with REVIEWED pinned to the reviewed head) if the user prefers.
  - The user merges and tags.
- **Shared `.git`.** The SESPy and SESToolbox `.git` directories are OneDrive-synced between two laptops.
  - Never run `git worktree prune` or `git gc --prune`.
  - Remove a worktree only with a targeted `git worktree remove <path>`.
  - Never check out, commit to or move `docs/evidenced-polarity` (owned by the other machine).
- **Worktrees go outside OneDrive and are locked.**
  - Create each one with `git -C <repo> worktree add <path> -b <branch> <base>`.
  - Then lock it: `git -C <repo> worktree lock --reason "evidenced polarity (#41), <machine>" <path>`.
  - Paths on this machine (rasin):
    - library: `C:/Users/rasin/AppData/Local/sespy-lib-evpol`, branch `feat/evidenced-polarity`, from the library repo `C:/Users/rasin/OneDrive - ku.lt/HORIZON_EUROPE/Marine-SABRES/SESPy`;
    - app: `C:/Users/rasin/AppData/Local/sespy-app-evpol`, branch `feat/evidenced-polarity`, from the app repo whose `.git` is `C:/Users/rasin/AppData/Local/sespy-app-36/.git`;
    - R at the tag: `C:/Users/rasin/AppData/Local/sestool-v1.37.16`, a separate clone (Task L1), never a worktree of the shared R checkout.
- **Never read `deploy/config.env`** in any app tree.
- **Python.** Only through micromamba, env `sespy`. It has shiny 1.10.1, pytest and playwright, sespy 1.23.1 in site-packages, and `sespy_app` installed editable from `sespy-app-36`.
  - Always run from the worktree root with `python -m`, so the worktree's own package comes first on `sys.path`.
  - App tests also need the library branch on the path:
    ```bash
    export PYTHONPATH=C:/Users/rasin/AppData/Local/sespy-lib-evpol MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
    micromamba run -n sespy python -m pytest <files> -q
    ```
  - Task L0 checks with one line that `sespy.__file__` and `sespy_app.__file__` point into the two worktrees.
  - ruff is not installed in any env. Task L0 installs it: `micromamba install -n sespy -c razinka -c conda-forge ruff`.
  - Lint before every commit, from the worktree root:
    - library: `micromamba run -n sespy ruff check sespy tests scripts`;
    - app: `micromamba run -n sespy ruff check sespy_app tests app.py`.
  - mypy is non-blocking in CI and is skipped locally.
- **Test commands.**
  - Library, per task: the named files, `micromamba run -n sespy python -m pytest <files> -q`.
  - Library, full suite (release task only, as CI runs it): `micromamba run -n sespy python -m pytest tests/ -q`.
  - App, per task: the named files with the `PYTHONPATH` above.
  - A bare "Run:" or "Run → PASS" step reruns the same command as that task's first Run step. App-task commands always carry the `PYTHONPATH` above.
  - App unit suite, as CI runs it (release tasks only):
    ```bash
    micromamba run -n sespy python -m pytest tests/ --ignore-glob='*e2e*' --ignore=tests/test_burger.py --ignore=tests/test_stepper.py --ignore=tests/test_stepper_click.py -q
    ```
    Record the baseline reds in Task L0. Anything red that is not in the baseline is a regression.
- **Browser tests: one per entry point, one at a time.** Full local e2e gates (`tests/run_e2e.py`) have run out of memory on these laptops, so never run the whole suite locally; CI runs it on the PR. A local e2e run is:
  1. Start the server in the background from the app worktree, with the environment `tests/run_e2e.py` sets (the feedback DB goes to the scratch dir, never the real store):
     ```bash
     PYTHONPATH="<app worktree>;<lib worktree>" SHINY_TESTMODE=1 SESPY_R_DATA_DIR=off \
       SESPY_FEEDBACK_DB=<scratch dir>/e2e_feedback.db MPLBACKEND=Agg \
       micromamba run -n sespy python -m shiny run --port 8000 app.py
     ```
     For the wizard file, prefix `env -u ANTHROPIC_API_KEY`.
  2. Wait for `curl -s http://127.0.0.1:8000`. A cold server can time out on the first page load: load the page once before the script (or allow one retry of the script), and report a second failure as a real one.
  3. Run `micromamba run -n sespy python tests/<file>_e2e.py`. It is a standalone `asyncio.run(main())` script that exits non-zero on failure, as `tests/test_import_e2e.py` does.
  4. Stop that server by its own PID, in PowerShell:
     ```powershell
     Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'shiny run --port 8000' } | % { Stop-Process -Id $_.ProcessId -Force }
     ```
  5. Only then start the next file.
- **Shiny.**
  - Read the Shiny reference before any app task. It is under `C:/Users/rasin/micromamba/envs/sespy/Lib/site-packages/shiny/.agents/skills/shiny-for-python/references/` (printed by `micromamba run -n sespy shiny skills path shiny-for-python`): `reactivity.md`, `modules-core.md`, `dynamic-ui.md`, `test-server.md`, `testing.md`, `debugging.md`.
  - Use no private Shiny internals (CI's Shiny 1.9.0 removed `ReactiveEnvironment._lock`).
  - `ui.input_radio_buttons(selected=None)` checks the first choice, and `update_radio_buttons` ignores `selected=None`. That is why the picker needs an explicit empty choice (Task A1).
- **App anchors are by function name, not line number.** sespy-app PR #13 (open) and DELL's unpushed 1.4.3 will move lines. Fetch the app (`git fetch -q origin`) before each app task. The spec's line numbers are for orientation only.
- **Characterise before changing behaviour.** The rule applies to changes of an **existing** result a user or a caller can see: the five changes in Review Focus item 5 and L4-L6 (consensus nulls, consensus ties, sign vs Strength, word polarity cells, plain Labels, QSEM neutral links, KB synonym signs). Tasks that add a refusal or a picker where none existed (L2, L7, L9, A2-A6) do not get a separate characterise commit: the existing tests that pin the old behaviour (e.g. `tests/test_rate_connections_e2e.py` saving without a sign, `tests/test_claude_backend.py`'s `invalid_polarity` invariant) are rewritten in the change commit, and the CHANGELOG entry names the change. Every library task that changes behaviour or names adds a CHANGELOG entry (L2-L9, L11). For the characterised changes:
  1. Commit a test that pins today's behaviour (`test: characterise …`).
  2. In the change commit, flip that test to the new behaviour.
  3. Add a CHANGELOG `### Changed` entry under `## [Unreleased]`.
- **Translations.** Every new string is a key in the library's `sespy/translations/core.json`, in all nine languages (`en es fr de lt pt it no el`). The seven verbatim R keys use R's text in each language. SESPy-only keys copy the English into every language, as earlier keys did.
- **Commits** end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Use the git identity `-c user.name=razinkele -c user.email=arturas.razinkovas-baziukas@ku.lt` if none is configured.
  - Message style: `feat(<area>): …`, `test: characterise …`, `fix(…)`, `release: …`.

## Review Focus

1. **A null sign never reaches a saved file**, whatever the entry point. This is the write guard plus every builder. Tests: L2 `test_to_dict_skips_unsigned_and_logs`, `test_save_paths_never_write_null`.
2. **Old projects load and save byte-identically.** Templates, the sample and test fixtures are compared with goldens captured on 1.24.0. Test: L2 `test_old_projects_round_trip_unchanged`.
3. **A sign pick stays with its connection.**
   - Wizard: through Back/Next, a Claude re-render, Reverse, and a rebuilt suggestion set.
   - Import: two uploads in a row, and two rows with the same pair.
   - Tests: A4 `test_back_next_keeps_picks_when_elements_unchanged`, A4 `test_pick_survives_claude_rerender`, A6 `test_duplicate_pairs_keep_separate_picks`, A6 `test_second_upload_gets_fresh_ids`.
4. **The picker starts unset and every reset path returns to unset.** No radio button may be checked by default. Tests: A1 `test_picker_initial_value_is_none`, plus the per-entry-point reset tests.
5. **The three result changes the user approved:**
   - a null rating is ignored (L3);
   - consensus ties are broken by confidence-weighted votes (L3);
   - an explicit sign beats a numeric Strength (L4).
   Each has a characterisation commit before it.

## Execution order and stop points

1. **Task L0 (gate).** Nothing else starts until #53 is merged and `v1.24.0` is tagged.
2. **Library `feat/evidenced-polarity`, Tasks L1-L10.** L1, the R re-pin, comes first. Then a whole-branch review. **Stop:** push and open a draft PR, "do not merge".
3. **App `feat/evidenced-polarity`, Tasks A1-A9**, against the library branch on `PYTHONPATH`.
   - Prefer branching after app 1.5.0 (biomass) is merged: its Task 12 also edits `import_data.py`'s preview.
   - If 1.5.0 is not merged by then, branch from `origin/main`, do A6 last, and rebase onto 1.5.0 before A9.
   - Whole-branch review. **Stop:** push, draft PR.
4. **Library Tasks L11-L13:**
   - L11 removes the old helpers, after the app has stopped importing them.
   - L12 asks for the MosaicSES cap decision.
   - L13 prepares the 1.25.0 release. **Stop:** the user merges and tags `v1.25.0`.
5. **App Task A10:** re-pin to `v1.25.0` and release 1.6.0 straight after the tag. **Stop:** the user merges, tags and deploys.
6. **After the deploy:** re-check MosaicSES, close #41 and open the follow-ups (A10, Step 6).

The controller runs whole-branch reviews and stop-point actions, never a task implementer. A fix round changes the head, so the PR is opened after the last fix.

---

## Library tasks (sespy 1.25.0)

### Task L0: Gate, worktrees, baselines

**Gate:** razinkele/SESPy PR #53 ("sespy 1.24.0 — food-web biomass and keystoneness", branch `feat/food-web-biomass`; still OPEN on 2026-12-16) is merged, and tag `v1.24.0` exists (`git ls-remote --tags origin v1.24.0`). Until then, stop.

**Files:** none changed. This task produces a report of anchors and baselines.

- [x] **Step 1: Create the library worktree.**
  - Run `git -C "<library repo>" fetch origin`.
  - Create the worktree at `C:/Users/rasin/AppData/Local/sespy-lib-evpol` with branch `feat/evidenced-polarity` from `origin/main`, then lock it.
  - Run `git merge --no-ff origin/docs/evidenced-polarity-v2` (docs only), so the spec and this plan ship in the library PR. If the docs branch is not pushed, merge the local branch `docs/evidenced-polarity-v2`.
- [x] **Step 2: Set up the environment.**
  - `micromamba install -n sespy -c razinka -c conda-forge ruff`.
  - Check that the worktree's own `sespy` is imported:
    ```bash
    micromamba run -n sespy python -c "import sespy; print(sespy.__version__, sespy.__file__)"
    ```
    Expected: 1.24.0, a path inside `sespy-lib-evpol`.
- [x] **Step 3: Record the library baseline.** Run the full library suite and record the pass, skip and fail counts in the task report.
- [x] **Step 4: Re-anchor.** #53 moved `excel_import.py`, `data_structure.py` and `persistent_storage.py`.
  - For every library anchor in the spec's table "Where SESPy invents a sign today" and in spec L1-L10, record the current line range of the named function or block.
  - Write the result as a table in the task report: spec anchor → current anchor.
  - Every later task uses the current anchors.
- [x] **Step 4b: Capture the 1.24.0 goldens**, before L1's sync rewrites the marinesabres templates.
  - Inputs: the 11 templates (`sespy/templates/*.json`, `sespy/templates/marinesabres/*.json`) and `data/sample_ses.json`. That is the corpus; the library's tests hold no other project JSON files.
  - Ship the capture as a script file, `scripts/capture_polarity_goldens.py` (multi-line `python -c` fails under `micromamba run` on Windows). It writes `json.dumps(Project.from_dict(d).to_dict(), sort_keys=True)` for each input to `tests/fixtures/golden_1_24_0/<name>.json`. Run it with `micromamba run -n sespy python scripts/capture_polarity_goldens.py`.
  - `to_dict` writes no running version and no timestamp: `min_sespy_version` is the schema's floor (`_min_reader_stamp`), and `modified_at` changes only in `with_modified_now`. So the goldens survive the 1.25.0 bump.
  - Commit `test: capture 1.24.0 to_dict goldens for the evidenced-polarity regression`.
- [x] **Step 5: Check CodeRabbit's open finding on #53.**
  - The finding: `excel_import._try_float` catches `(TypeError, ValueError)` but not `OverflowError`, so `float(10**400)` raises.
  - Check whether the merged `_try_float` catches `OverflowError`.
  - If it does not, Task L4 fixes it, with the test `test_try_float_overflow_returns_none`.
- [x] **Done when:**
  - the gate passes;
  - the worktree is locked;
  - the baseline counts and the anchor table are in the report.

### Task L1: Re-pin R to v1.37.16 (fixtures, DB, sync, triage)

**Depends on it:** only L6 (it removes L1's xfails, and its golden block compares against the new fixtures) and A8 (it copies the fixtures). L2-L5 and L7-L10 do not need R. If R is not ready, do those first and run L1 before L6.

**Prerequisite: R.**
- R was **not found on this machine** on 2026-12-16: no `Rscript` on PATH and no `C:/Program Files/R`. Other install locations were not searched.
- The capture scripts need **R + jsonlite** (their only `pkg::` use is `jsonlite::`). The R files they `source()` are checked on the first run; any further missing package is named there.
- Before starting, the user chooses one of:
  - (a) install R system-wide here, plus jsonlite;
  - (b) run Steps 2-4 on a machine that has R (unverified on DELL). Transport: there, check out `feat/evidenced-polarity` (pushed from here first), commit the regenerated files, push; here, `git fetch` and fast-forward;
  - (c) a conda R env, no system install: `micromamba create -n rcap -c conda-forge r-base r-jsonlite`, then `micromamba run -n rcap Rscript …` in Step 3. **Verified 2026-12-16:** env `rcap` exists on this laptop (R 4.6.2, jsonlite 2.0.0). Run against a separate clone at the current pin v1.35.6, all three capture scripts regenerated the 8 fixtures and the KB export byte-identical to the committed files. Use (c). A dry run on 2026-12-16 solved on win-64 (r-base 4.6.2, r-jsonlite 2.0.0); repeat `micromamba create -n rcap --dry-run -c conda-forge r-base r-jsonlite` first.
- Hand-editing `r_tag`/`r_commit` in a fixture is **not** allowed. `sync()` treats the fixtures as captured provenance.
- **Fallback:** if no R is available by the time L6 is next, **stop**. L6, A8 and L13 are blocked until L1 is done; never hand-edit the fixtures to get past it.

**Do the fixtures need regenerating?** Yes, all of them:
- `sync()` refuses to move the pin until every local pin already carries the new tag (`_local_pin_hashes`, `_generated_hashes`). The local pins are:
  - 5 k1 fixtures;
  - 3 k1b fixtures;
  - `sespy/data/r_kb/ses_connection_db.json`.
- The k1 fixtures and the DB change only in their tag and commit fields (the R inputs are unchanged).
- The k1b fixtures also change in content: synonym rows lose their sign, and rows gain `polarity_source`.

**Files:**
- `scripts/capture_k1_fixtures.R` (`K1_TAG`)
- `scripts/capture_k1b_fixtures.R` (`K1B_TAG`, sources `functions/polarity_evidence.R`, `expected_worked`, `polarity_source`/`source` columns)
- `scripts/export_r_connection_db.R` (tag)
- `tests/parity/k1_fixtures.py`, `tests/parity/k1b_fixtures.py` (tag)
- `tests/parity/test_k1_fixture_shape.py`, `tests/parity/test_k1b_fixture_shape.py`
- `sespy/r_template_catalogue.py` (`K1B_R_SOURCES` += `functions/polarity_evidence.R`)
- regenerated `tests/parity/r_fixtures/k1/*`, `tests/parity/r_fixtures/k1b/*`, `sespy/data/r_kb/ses_connection_db.json`, `tests/parity/r_sync.json`, `sespy/templates/marinesabres/*`
- `docs/parity/R_SYNC.md`
- `docs/parity/k1b/R_SCORER_NOTES.md`
- `tests/test_connection_scorer.py` (strict xfails, see Step 5)

- [x] **Step 1: Write the failing tests first.** In `tests/parity/test_k1b_fixture_shape.py`, allow a `None` polarity and require `polarity_source` on the connection rows and `source` on the lookup `match`. Then run:
  ```bash
  micromamba run -n sespy python -m pytest tests/parity/test_k1b_fixture_shape.py -q
  ```
  Expected: FAIL (the old fixtures have no such fields).
- [x] **Step 2: Get R at the tag** with a separate clone, never a worktree or checkout in the shared repo:
  ```bash
  git clone --branch v1.37.16 "C:/Users/rasin/OneDrive - ku.lt/HORIZON_EUROPE/Marine-SABRES/SESToolbox" C:/Users/rasin/AppData/Local/sestool-v1.37.16
  R_APP=C:/Users/rasin/AppData/Local/sestool-v1.37.16/MarineSABRES_SES_Shiny
  git -C "$R_APP" describe --tags   # must print v1.37.16
  ```
- [x] **Step 3: Update and rerun the capture scripts.**
  - Set the tags in the three scripts and the two `tests/parity/*_fixtures.py` files.
  - Extend the k1b harness to source `functions/polarity_evidence.R`.
  - From the library worktree root, run:
    ```bash
    Rscript scripts/capture_k1_fixtures.R "$R_APP"
    Rscript scripts/capture_k1b_fixtures.R "$R_APP"
    Rscript scripts/export_r_connection_db.R "$R_APP"
    ```
  - Then update `expected_worked` to R's output.
- [x] **Step 4: Sync.**
  - Add `functions/polarity_evidence.R` to `K1B_R_SOURCES`.
  - Move the pin:
    ```bash
    micromamba run -n sespy python -m scripts.sync_r_templates --r-root "$R_APP" --rev v1.37.16
    ```
  - Review the `hash …: old -> new` lines.
  - Check for drift:
    ```bash
    micromamba run -n sespy python -m scripts.sync_r_templates --r-root "$R_APP" --check
    ```
    Expected: no drift.
  - Expected sync results:
    - The 7 converted templates are unchanged, since all are signed.
    - `translations/modules/response_measures.json` brings 6 changed strings.
- [x] **Step 5: Mark the scorer cases that L6 will fix.**
  - Run `micromamba run -n sespy python -m pytest tests/parity/` and `tests/test_connection_scorer.py`.
  - Each k1b golden case now red only because R no longer signs synonym rows gets `pytest.mark.xfail(strict=True, reason="evidenced polarity: Task L6")`. Task L6 removes these marks.
  - Any other red: stop and report.
  - `tests/parity/test_r_rules_parity.py` must stay green: R kept `target_polarities`.
- [x] **Step 6: Triage table.**
  - In `docs/parity/R_SYNC.md`, add a table "R changes v1.35.6 → v1.37.16" with one row per path of:
    ```bash
    git -C "$R_APP" diff --name-status v1.35.6 v1.37.16 -- .
    ```
    That is 197 paths; give each an owner or "not relevant".
  - Add the spec's rows for the seven pinned inputs.
  - Record laguna's `VERSION` if it can be read; otherwise write "not verified".
  - Update `docs/parity/k1b/R_SCORER_NOTES.md`.
- [x] **Step 7: Run the gate:**
  ```bash
  micromamba run -n sespy python -m pytest tests/parity tests/test_r_template_mapper.py tests/test_r_template_catalogue.py tests/test_templates.py tests/test_k1_sync.py tests/test_connection_scorer.py -q
  ```
  Expected: green, apart from the strict xfails.
- [x] **Step 8: Commit** `feat(parity): re-pin R to v1.37.16 (evidenced polarity fixtures, Remove-this-link release)`.
- [x] **Done when:**
  - `--check` reports no drift;
  - the gate above is green with only the listed xfails;
  - `git diff` of the 5 k1 fixtures and `sespy/data/r_kb/ses_connection_db.json` shows changes **only** in `r_tag`/`r_commit` (anything else means R's inputs changed: stop and report);
  - the triage table covers all 197 paths.

### Task L2: Persistence — write guard, load leave-out, `unsigned_on_load`, `ValidationResult.unsigned`

**Files:**
- `sespy/data_structure.py`: `Project.to_dict`, `_isa_from_dict`, `Project.from_dict`, `Project.replace`, `with_modified_now`, `Project.from_isa`, `load_sample`, new `UnsignedRow`
- `sespy/persistent_storage.py`: `ValidationResult`, `validate_project_payload` unchanged in behaviour
- Tests: new `tests/test_unsigned_persistence.py`; goldens in `tests/fixtures/golden_1_24_0/`

**Interfaces produced:**
- `Project.unsigned_on_load: list[Connection]`, declared as `field(default_factory=list, kw_only=True, compare=False)` and never serialised.
- `_isa_from_dict(raw, schema, *, left_out: list[Connection] | None = None)`.
- `UnsignedRow(position: int, connection: Connection)`, a frozen dataclass. `position` is the index, in the raw payload's `connections` list, of each row whose polarity is not `+`/`-`, listed in that order; `validate_project_payload` fills `ValidationResult.unsigned` this way (the importers in L4/L5 build their payloads in file row/link order, so the index is the file position).
- `ValidationResult.unsigned: list[UnsignedRow]` (default empty).

- [x] **Step 1: Write the failing tests** in `tests/test_unsigned_persistence.py`:
  - `test_to_dict_skips_unsigned_and_logs`: a project with one `polarity=None` connection. `to_dict` omits it, and `caplog` holds an ERROR naming `src→tgt`.
  - `test_save_paths_never_write_null`: the same, through `save_project_atomic` and `project_to_bytes`.
  - `test_skip_keeps_schema_stamp`: the stamp equals the stamp of the same project without the unsigned row.
  - `test_null_polarity_left_out_on_load`: through `Project.from_dict`, `load_project` and `read_autosave`, a row with `polarity: null` is left out, logged as WARNING, and listed in `unsigned_on_load`.
  - `test_bad_polarity_string_left_out_like_null`: `"positive"` passed directly to `Project.from_dict` is treated like null.
  - `test_missing_key_loads_plus_and_logs_count`: two connections without the key give `+`, plus one INFO line "2 connections had no polarity key and were loaded as +".
  - `test_load_sample_drops_null_and_logs`.
  - `test_unsigned_on_load_is_per_load`: `replace`, `with_modified_now` and `from_isa` all give `[]`.
  - `test_validate_payload_still_rejects_bad_non_null`: `"x"` is still a validation error.
  - `test_saved_connection_has_no_polarity_source_key`.
  - `test_validate_payload_fills_unsigned_with_positions`: a payload whose connections 1 and 3 are `null` gives `[UnsignedRow(1, …), UnsignedRow(3, …)]`, and the project holds the others.
  - `test_old_projects_round_trip_unchanged`: every golden from L0 Step 4b is equal, and `unsigned_on_load == []`.
- [x] **Step 2: Run** `micromamba run -n sespy python -m pytest tests/test_unsigned_persistence.py -q`. Expected: FAIL.
- [x] **Step 3: Implement** as spec "Representation and persistence". The write guard and the load leave-out use one rule: keep a connection only if its polarity is in `("+", "-")`.
- [x] **Step 4: Run** the new file together with the existing persistence and schema tests:
  ```bash
  micromamba run -n sespy python -m pytest tests/test_unsigned_persistence.py tests/test_persistent_storage.py tests/test_schema_v*.py tests/test_autosave.py -q
  ```
  Expected: PASS. Schema tests must be unchanged (no schema bump). (Git Bash expands the glob.)
- [x] **Step 5: Commit** `feat(data): never save an unsigned connection; leave unsigned rows out on load`. Add a CHANGELOG `### Changed` entry for the leave-out on load.
- [x] **Done when:** the tests above pass and the goldens are byte-equal.

### Task L3: Consensus — ignore null ratings, confidence-weighted ties (spec L8)

**Files:**
- `sespy/network.py`: `recompute_consensus` and its docstring
- `tests/test_bayes_consensus.py`, the tie test near "UNWEIGHTED majority (tie -> '+')"
- `CHANGELOG.md`

- [x] **Step 1: Characterise today's behaviour.** Add to `tests/test_bayes_consensus.py`:
  - `test_characterise_null_rating_counts_as_minus`: ratings `+`, `None`, `None` give `-` today.
  - `test_characterise_tie_gives_plus`: `+`(conf 1) against `-`(conf 5) gives `+` today.
  Run:
  ```bash
  micromamba run -n sespy python -m pytest tests/test_bayes_consensus.py -q
  ```
  Expected: PASS. Commit `test: characterise consensus null-rating and tie behaviour`.
- [x] **Step 2: Rewrite the tests for the new rule:**
  - `test_null_rating_is_ignored`: `+`, `None`, `None` gives `+`.
  - `test_no_valid_rating_keeps_sign`.
  - `test_count_tie_broken_by_confidence`: `+`(1) against `-`(5) gives `-`.
  - `test_exact_double_tie_keeps_stored_sign`: stored `-`, with `+`(3) against `-`(3), stays `-`; stored `+` stays `+`.
  - Update the existing tie test. Run: FAIL.
- [x] **Step 3: Implement.**
  - Count only ratings whose polarity is `+` or `-`.
  - If the counts are equal, compare the sum of `_rating_weight` per sign.
  - Only an exact tie in both keeps `connection.polarity`.
- [x] **Step 4: Run** `micromamba run -n sespy python -m pytest tests/test_bayes_consensus.py tests/test_network.py -q`. Expected: PASS.
- [x] **Step 5: Commit** `feat(network): consensus ignores unsigned ratings; ties broken by confidence`. CHANGELOG `### Changed`: a rating without a sign no longer counts as "−"; a tied vote is decided by the raters' confidence instead of defaulting to "+".
- [x] **Done when:** the characterisation commit exists before the change commit, and both test files are green.

### Task L4: Excel/Kumu import — explicit sign first, unsigned rows, warnings (spec L5)

**Files:**
- `sespy/excel_import.py`: `_row_polarity`, `fcm_weight_to_fields`, the per-row sign decision, `parse_excel`, and `_try_float` if L0 Step 5 found it open
- `tests/test_excel_import.py`
- `CHANGELOG.md`

- [x] **Step 1: Characterise today's behaviour.**
  - `test_characterise_numeric_strength_beats_polarity_cell`: `{Strength: 2, Polarity: "-"}` gives `+` today.
  - `test_characterise_word_polarity_fails_workbook`: `"positive"` gives `valid is False` today.
  - `test_characterise_plain_label_gives_plus`.
  Run `micromamba run -n sespy python -m pytest tests/test_excel_import.py`: PASS. Commit `test: characterise Excel sign precedence`.
- [x] **Step 2: Write the new tests.**
  - The three characterisation tests flip to:
    - `test_explicit_sign_beats_numeric_strength_and_warns`: `-` and one warning naming the row; strength still taken from the number.
    - `test_word_polarity_makes_row_unsigned_with_warning`.
    - `test_plain_label_is_unsigned`.
  - New tests:
    - `test_strength_zero_gives_weak_and_no_sign`.
    - `test_strength_zero_with_polarity_cell`.
    - `test_minus_sign_u2212_cell`.
    - `test_label_leading_spaces_plus` (`"  +strong:4"` gives `+`).
    - `test_magnitude_kept_on_unsigned_row`.
    - `test_unsigned_rows_carry_positions`.
    - `test_all_unsigned_file_is_valid`: elements present, no connections, every row in `unsigned`.
    - `test_try_float_overflow_returns_none`, if needed.
  - Run: FAIL.
- [x] **Step 3: Implement** per spec L5:
  - The order is: polarity cell, then a signed Label, then a non-zero numeric Strength.
  - `fcm_weight_to_fields(0)` returns `(None, "weak")`.
  - Correct the `_row_polarity` docstring.
- [x] **Step 4: Run** `micromamba run -n sespy python -m pytest tests/test_excel_import.py tests/test_persistent_storage.py -q`. Expected: PASS.
- [x] **Step 5: Commit** `feat(excel): explicit signs win; rows without evidence come back unsigned`. CHANGELOG `### Changed`: an explicit polarity beats a numeric Strength, with a warning on conflict; unrecognised polarity text no longer fails the file; a plain Label no longer means "+".
- [x] **Done when:** the tests are green and the three behaviour changes each have a characterisation commit.

### Task L5: QSEM import (spec L6)

**Files:** `sespy/qsem_import.py` (`qsem_to_isa`, `build_project`, `parse_qsem`), `tests/test_qsem_import.py`, `CHANGELOG.md`.

- [x] **Step 1: Characterise.** `test_characterise_neutral_and_absent_give_plus`. Run `micromamba run -n sespy python -m pytest tests/test_qsem_import.py`: PASS. Commit.
- [x] **Step 2: Write the new tests:**
  - `test_neutral_absent_unknown_are_unsigned` (in `ValidationResult.unsigned`, with positions);
  - `test_duplicate_links_keep_distinct_positions`;
  - `test_remap_build_keeps_link_order`: `build_project` with a theme map gives the same `(source, target)` sequence.
  Run `micromamba run -n sespy python -m pytest tests/test_qsem_import.py -q`: FAIL.
- [x] **Step 3: Implement.**
- [x] **Step 4: Run** `micromamba run -n sespy python -m pytest tests/test_qsem_import.py -q`. Expected: PASS.
- [x] **Step 5: Commit** `feat(qsem): links without positive/negative come back unsigned`, with a CHANGELOG `### Changed` entry.
- [x] **Done when:** the tests are green.

### Task L6: KB evidence and the rule-based scorer (spec L2)

**Files:**
- `sespy/r_connection_kb.py`: `KBMatch.source` appended last, `lookup_knowledge_base`
- `sespy/connection_scorer.py`: `detect_polarity`, `_polarity_from_match`, `_select_verb`, `_generate_smart_connections`; remove the heuristic lists, `_analyze_polarity_phrase` and the final `+`
- `sespy/data_structure.py`: `ConnectionSuggestion.polarity: str | None`, `polarity_source: str = ""`
- `tests/test_connection_scorer.py` (remove L1's strict xfails), `tests/test_r_connection_kb.py`, `tests/test_connection_polarity.py`
- `CHANGELOG.md`

- [x] **Step 1: Characterise.** `test_characterise_synonym_match_gives_sign` and `test_characterise_heuristic_gives_sign`. Run `micromamba run -n sespy python -m pytest tests/test_connection_scorer.py tests/test_connection_polarity.py -q`: PASS. Commit.
- [x] **Step 2: Write the new tests.**
  - `test_exact_match_with_source_is_evidence`: returns `("-", "<citation>")`.
  - `test_synonym_best_match_is_not_evidence`: also when an exact entry exists further down.
  - `test_no_heuristic_sign`.
  - `test_unsigned_rationale_uses_affects`.
  - `test_kbmatch_has_source`.
  - `test_suggestion_carries_polarity_source`.
  - Delete L1's xfail marks.
  Run `micromamba run -n sespy python -m pytest tests/test_connection_scorer.py tests/test_r_connection_kb.py tests/test_connection_polarity.py -q`: FAIL.
- [x] **Step 3: Implement** per spec L2 and "What counts as evidence". Update the "port of R v1.35.6" docstrings to v1.37.16, and `docs/parity/k1b/SESPY_SCORER_NOTES.md`.
- [x] **Step 4: Run** the same command plus `tests/parity -q`. Expected: PASS, with the k1b golden block equal to R.
- [x] **Step 5: Commit** `feat(scorer): sign only from exact KB evidence, with its citation`, with a CHANGELOG `### Changed` entry.
- [x] **Done when:** no strict xfail is left, and the golden block matches the v1.37.16 fixtures.

### Task L7: Claude backend (spec L3, D6)

**Files:** `sespy/claude_backend.py` (`_SYSTEM_PROMPT`, the JSON schema, `DropReason`, the `invalid_polarity` check, suggestion construction), `tests/test_claude_backend.py`.

- [x] **Step 1: Write the failing tests:**
  - `test_schema_has_no_polarity`;
  - `test_no_invalid_polarity_drop_reason`, with the `drops_by_reason` invariant test following;
  - `test_suggestions_arrive_unsigned`;
  - `test_prompt_asks_for_sign_neutral_rationale`: no "polarity" rubric line, no signed JSON example.
  Run `micromamba run -n sespy python -m pytest tests/test_claude_backend.py -q`: FAIL.
- [x] **Step 2: Implement.** **Step 3: Run:** PASS.
- [x] **Step 4: Commit** `feat(claude): the backend no longer proposes a sign`, with a CHANGELOG `### Changed` entry.
- [x] **Done when:** green.

### Task L8: Link rules — renumber, docstrings, stale comments (spec L4, no deletion yet)

**Files:** `sespy/link_rules.py` (docstring), `sespy/constants.py` (`RuleTarget.rule_id` strings, the comment block around `DAPSIWRM_ADJACENCY_RULES`, the "Rule 14" comment), `sespy/data_structure.py` and `sespy/network.py` ("Rule 12" comments), `tests/test_link_rules.py`.

- [x] **Step 1:** Update the expected ids in `tests/test_link_rules.py` to the v1.2 numbers:
  - "6-7"→"6", "8"→"7", "9"→"8", "10"→"9", "11"→"10", "12"→"11", "14"→"13", "16"→"15", "17"→"16", "18"→"17".
  - Run `micromamba run -n sespy python -m pytest tests/test_link_rules.py -q`: FAIL.
- [x] **Step 2: Implement.** Also fix the three stale comments and the docstrings saying that the table decides only which transitions are valid. `default_polarity` and `seed_polarity` stay until L11.
- [x] **Step 3: Run** `micromamba run -n sespy python -m pytest tests/test_link_rules.py tests/parity/test_r_rules_parity.py -q`. Expected: PASS.
- [x] **Step 4: Commit** `fix(link_rules): rule ids follow R's rules v1.2 numbering`, with a CHANGELOG `### Changed` entry (`RuleTarget.rule_id` strings follow rules v1.2).
- [x] **Done when:** green, and `grep -rn "Rule 1[24]" sespy` shows only correct numbers.

### Task L9: Templates and the R template mapper (spec L7)

**Files:** `sespy/r_template_mapper.py` (absent sign raises `ValueError`), `tests/test_r_template_mapper.py`, new `tests/test_template_signs.py`.

- [x] **Step 1: Write the failing tests:**
  - `test_every_shipped_template_connection_is_signed`: 11 files, 389 connections today;
  - `test_mapper_refuses_absent_sign`: the message names the template and the row.
  Run `micromamba run -n sespy python -m pytest tests/test_template_signs.py tests/test_r_template_mapper.py -q`: the mapper test FAILs; the coverage test passes.
- [x] **Step 2: Implement.** **Step 3: Run** `micromamba run -n sespy python -m pytest tests/test_r_template_mapper.py tests/test_template_signs.py tests/test_r_template_catalogue.py -q`. Expected: PASS.
- [x] **Step 4: Commit** `feat(templates): every shipped template sign is explicit; the mapper refuses a missing one`, with a CHANGELOG `### Changed` entry (the mapper raises instead of defaulting to `+`).
- [x] **Done when:** green.

### Task L10: Translation keys (spec "Translations")

**Files:** `sespy/translations/core.json`; new `tests/fixtures/r_v1_37_16_polarity_strings.json` (R's 9-language text for the 7 verbatim keys); new `tests/test_translations_polarity.py`; `tests/test_i18n.py`.

- [x] **Step 1: Build the fixture** from R's files at the tag. L10 needs only L1's clone, not R itself. Shell variables do not carry across steps, so write the path each time (`git show` takes a path relative to the repo root, hence the `./` form from inside the app dir):
  ```bash
  git -C C:/Users/rasin/AppData/Local/sestool-v1.37.16/MarineSABRES_SES_Shiny show v1.37.16:./translations/common/choices.json
  git -C C:/Users/rasin/AppData/Local/sestool-v1.37.16/MarineSABRES_SES_Shiny show v1.37.16:./translations/common/labels.json
  ```
  If L1's clone does not exist yet, read the same paths from the shared R checkout with `git show` (read-only). Never type a translation by hand.
- [x] **Step 2: Write the failing tests:**
  - `test_verbatim_keys_equal_r` (7 keys × 9 languages);
  - `test_sespy_only_keys_present_in_all_languages`, for the keys in the table below (English as given, copied to all 9 languages; final wording is the builder's, spec "Left to the builder"):

    | key | English |
    |---|---|
    | `polarity.add_needs_sign` | Choose a sign for the connection before adding it. |
    | `isa.connection_needs_ends` | Pick source and target elements. |
    | `isa.connection_self_loop` | Source and target must differ. |
    | `isa.connection_exists` | That connection already exists. |
    | `polarity.rating_needs_sign` | Choose a sign before saving the rating. |
    | `polarity.finish_needs_sign` | {n} connections need a sign before you can finish. |
    | `import.commit_leave_out` | Import, leaving out {n} links without a sign |
    | `import.commit_load` | Load into project |
    | `import.none_signed` | No connection was signed, so only the elements were imported. |
    | `import.no_file` | No file uploaded yet. |
    | `import.preview` | Preview |
    | `import.errors` | Errors |
    | `import.warnings` | Warnings |
    | `import.signs_header` | Links without a sign |
    | `import.signs_instruction` | Choose a sign for each link, or remove it. Links left unset are not imported. |
    | `import.imported` | Imported {elements} elements and {connections} connections. |
    | `import.left_out` | {n} links without a sign were left out. |
    | `load.unsigned_left_out` | {n} connections without a sign were left out. They are gone once the project is saved. |
    | `import.preview_workbook` | Workbook: {name} *(added in L10: the spec lists the preview list; A6 uses these four)* |
    | `import.preview_elements` | Elements: {n} |
    | `import.preview_connections` | Connections: {n} |
    | `import.preview_types` | Element types: {types} |

    The three `isa.connection_*` texts are today's hard-coded notifications in `isa_data_entry._add_connection` (app eeedf68), copied verbatim; the `import.no_file`, `import.preview`, `import.errors`, `import.commit_load` texts are today's hard-coded strings in `import_data.py`. Key names are proposals; check `core.json` for an existing key with the same text before adding one. In short, the keys cover:
    - Add refused;
    - the three Standard Entry notifications;
    - rating refused;
    - Finish refused ("N connections need a sign before you can finish");
    - the two Commit labels;
    - "no connection was signed";
    - the import preview strings, card header and instruction;
    - the import result;
    - the load warning;
    - the left-out count after Commit.

  Run `micromamba run -n sespy python -m pytest tests/test_translations_polarity.py -q`: FAIL.
- [x] **Step 3: Implement.** **Step 4: Run** `micromamba run -n sespy python -m pytest tests/test_translations_polarity.py tests/test_i18n.py -q`. Expected: PASS.
- [x] **Step 5: Commit** `feat(i18n): sign-picker keys in 9 languages (R v1.37.16 wording)`.
- [x] **Done when:** green. Then the controller runs the whole-branch review and opens the library **draft** PR.

---

## App tasks (sespy-app 1.6.0), against the library branch

Setup, once:
1. In the app repo, run `git fetch origin`.
2. Create the worktree `C:/Users/rasin/AppData/Local/sespy-app-evpol` with branch `feat/evidenced-polarity` from `origin/main`, and lock it. Prefer starting after app 1.5.0 is merged (see "Execution order").
3. With the `PYTHONPATH` from Global Constraints, check that `sespy_app.__file__` is in `sespy-app-evpol` and `sespy.__file__` in `sespy-lib-evpol`.
4. Run the app unit suite (CI command) and record the baseline reds. Expect wizard and import tests to go red against the library branch until A4-A6 are done; list them.

### Task A1: Shared sign picker

**Files:** new `sespy_app/modules/_sign_picker.py`, new `tests/test_sign_picker.py`.

**Interfaces produced:**
- `sign_picker(id, t, *, selected=None, source="")`. It renders an explicit empty choice, `+` and `−`, using `polarity.choose_sign`, `polarity.reinforcing` and `polarity.opposing`. When `source` is set, it shows "from: <citation>" underneath.
- `read_sign(value) -> str | None`.
- `reset_sign(session, id)`.

Choose a select with an empty first option, or radios with a hidden empty option. Do not use `input_radio_buttons(selected=None)`.

- [ ] **Step 1: Write the failing tests** (`test_server`, see `test-server.md`):
  - `test_picker_initial_value_is_none`;
  - `test_picker_shows_choose_a_sign_prompt_while_unset`;
  - `test_picker_selected_evidence_shows_source`;
  - `test_reset_returns_to_none`;
  - `test_read_sign_maps_empty_to_none`.

  Run:
  ```bash
  micromamba run -n sespy python -m pytest tests/test_sign_picker.py -q
  ```
  Expected: FAIL.
- [ ] **Step 2: Implement.** **Step 3: Run:** PASS.
- [ ] **Step 4: Commit** `feat(ui): shared sign picker, nothing preselected`.
- [ ] **Done when:** green. The browser check comes with A2.

### Task A2: Standard Entry (spec A2)

**Files:** `sespy_app/modules/isa_data_entry.py` (`isa_data_entry_ui`, `isa_data_entry_server`: remove the `_seed_polarity` effect and the `seed_polarity`/`CONNECTION_POLARITY_LABELS` imports; change `_add_connection`); `tests/test_isa_entry_link_rules.py`; new `tests/test_isa_entry_sign.py`; `tests/test_data_entry_e2e.py`, `tests/test_link_rules_e2e.py`; `tests/test_mosaicses_contract.py`, which must stay unchanged and green.

- [ ] **Step 1: Write the failing tests:**
  - `test_add_refused_without_sign` (translated message, nothing added);
  - `test_picker_resets_after_add`;
  - `test_endpoint_change_does_not_seed_sign`;
  - `test_notifications_are_translated`.

  Run `micromamba run -n sespy python -m pytest tests/test_isa_entry_sign.py tests/test_isa_entry_link_rules.py -q`: FAIL.
- [ ] **Step 2: Implement.** **Step 3: Run** the same files plus `tests/test_mosaicses_contract.py`. Expected: PASS, apart from baseline reds.
- [ ] **Step 4: Browser test, this entry point only.** Update `tests/test_data_entry_e2e.py`:
  - open Standard Entry and assert no sign is checked;
  - Add is refused;
  - pick `−`, then Add;
  - the link has `−` and the picker is unset again.

  Run it alone, as in Global Constraints. Expected: exit 0. Update `tests/test_link_rules_e2e.py` for "no seeding". It runs in CI; run it locally only if Step 3 touched its flow.
- [ ] **Step 5: Commit** `feat(standard-entry): choose a sign before Add`.
- [ ] **Done when:** the unit tests and the one e2e pass, and the `isa_data_entry_server` signature is unchanged.

### Task A3: Wizard review — picker, citation, Reverse, keyed state, Finish (spec A3)

**Files:**
- `sespy_app/modules/ai_isa_wizard.py`:
  - `ROW_JS` and `_render_suggestions_table`, with generation-numbered row ids;
  - a new review-state dict in `ai_isa_wizard_server`;
  - `_apply_row_edits`, `_on_finish`; `_dedup_accepted` is unchanged.
- Tests: `tests/test_wizard_review_polarity.py`, `tests/test_wizard_completion.py`, `tests/test_wizard_dedup.py`, `tests/test_wizard_k1b.py`.

Keying: the review-state dict uses A4's 5-tuple (table, source id, source label, target id, target label) from the start, so A4 adds no key change. If the task grows large, split the Finish gate (the last two tests and the `_on_finish` change) into its own commit.

- [ ] **Step 1: Write the failing tests.** All go in `tests/test_wizard_review_polarity.py`, except the two Finish tests, which go in `tests/test_wizard_completion.py`. Some of these files are already red against the library branch (the setup baseline): "FAIL" here means the **new** tests fail; the baseline reds in these files are expected to turn green by Step 3.
  - `test_unsigned_row_shows_affects_and_no_glyph`;
  - `test_unset_row_shows_choose_a_sign_prompt`;
  - `test_claude_sp4_row_starts_unsigned`;
  - `test_evidenced_row_shows_from_and_hides_after_change`;
  - `test_reverse_clears_evidenced_keeps_picked`;
  - `test_row_ids_carry_generation`;
  - `test_new_suggestion_set_starts_unpicked`;
  - `test_pick_never_moves_to_another_connection`;
  - `test_finish_refused_while_accepted_row_unsigned` (message with N; first unsigned row marked);
  - `test_finish_builds_only_signed_connections`.

  Run `micromamba run -n sespy python -m pytest tests/test_wizard_review_polarity.py tests/test_wizard_completion.py tests/test_wizard_dedup.py tests/test_wizard_k1b.py -q`: the new tests FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run:** PASS.
- [ ] **Step 4: Commit** `feat(wizard): sign picker per suggestion; Finish needs every accepted row signed`.
- [ ] **Done when:** green.

### Task A4: Wizard — Back keeps picks, picks survive a Claude re-render (spec A3)

**Files:** `sespy_app/modules/ai_isa_wizard.py` (`_on_back`, `_on_next` at the 10→11 rebuild, `_on_claude_generate_clicked`, the step-11 render, Start over in `_on_start`/`_on_modal_replace`), `tests/test_wizard_review_polarity.py`, `tests/test_wizard_e2e.py`, `tests/test_kb_wizard_e2e.py`.

- [ ] **Step 1: Write the failing tests:**
  - `test_back_next_keeps_picks_when_elements_unchanged`: pick and tick, Back, Next, Finish keeps both;
  - `test_renamed_element_resets_only_its_rows`;
  - `test_back_drops_sp4_entries`;
  - `test_start_over_empties_state`;
  - `test_pick_survives_claude_rerender`: stub the backend; pick on SP3 row 0, generate, Finish keeps the pick.

  Run `micromamba run -n sespy python -m pytest tests/test_wizard_review_polarity.py -q`: FAIL.
- [ ] **Step 2: Implement.**
  - The dict keeps A3's 5-tuple key; this task makes it survive the 10→11 rebuild.
  - Re-render each control from the dict: use the isolate()-restore pattern, or move SP4 to its own output.
- [ ] **Step 3: Run:** PASS.
- [ ] **Step 4: Browser test, this entry point only.** In `tests/test_wizard_e2e.py`, add `case_sign_pick_back_finish` to `main_no_key`, after `case_back_preserves`. It reuses `case_full_run`'s navigation to step 11 and checks:
  - Finish is refused with an unsigned accepted row;
  - pick a sign, then Back and Next: the pick is still there;
  - Finish succeeds.

  Also make `case_full_run` and `case_review_flip_and_reverse` pick a sign before Finish.

  Start the server **without** `ANTHROPIC_API_KEY` (Global Constraints, step 1), then run:
  ```bash
  micromamba run -n sespy python tests/test_wizard_e2e.py --mode=no-key
  ```
  Expected: exit 0. Stop the server. `--mode=fake-key` and `tests/test_kb_wizard_e2e.py` run in CI. In `tests/test_kb_wizard_e2e.py`, add a step before its step 6 (Finish) that picks a sign on every accepted row, since Finish would otherwise be refused; update its `r_tag` read to v1.37.16. It runs in CI; run it locally alone (server with `SHINY_TESTMODE=1`) only if CI fails on it.
- [ ] **Step 5: Commit** `feat(wizard): picks survive Back/Next and a Claude re-render`.
- [ ] **Done when:** the unit tests and the one e2e pass.

### Task A5: Rate Connections (spec A4)

**Files:** `sespy_app/modules/rate_connections.py` (`rating_editor`, `_save`; the `CONNECTION_POLARITY_LABELS` import goes), new `tests/test_rate_connections_sign.py`, `tests/test_rate_connections_e2e.py`.

- [ ] **Step 1: Write the failing tests:**
  - `test_new_rating_sign_starts_unset`;
  - `test_existing_rating_keeps_its_sign`;
  - `test_save_refused_without_sign`;
  - `test_row_change_resets_sign`: selecting another connection resets the picker to unset (or to that row's existing rating).

  Run `micromamba run -n sespy python -m pytest tests/test_rate_connections_sign.py -q`: FAIL.
- [ ] **Step 2: Implement.** Remove `or "+"`. **Step 3: Run:** PASS.
- [ ] **Step 4: Browser test, this entry point only.** `tests/test_rate_connections_e2e.py` currently saves without a sign. Change it to:
  - assert that the refusal appears;
  - pick a sign, save, and assert the rating.

  Run it alone. Expected: exit 0.
- [ ] **Step 5: Commit** `feat(rate): a rating needs a chosen sign`.
- [ ] **Done when:** green.

### Task A6: Import — choose-signs step, Remove this link, left-out count (spec A5)

**Files:** `sespy_app/modules/import_data.py` (`import_data_server`: a new per-upload counter next to `seq`, `_on_upload`, `preview`, the reactive Commit label, `_on_commit` including the QSEM re-map); `tests/test_import_data_module.py`; `tests/test_import_e2e.py`; `tests/test_qsem_map_e2e.py`, `tests/test_qsem_map_override_e2e.py`.

If app 1.5.0's import-warnings change is already on `main`, reuse its warnings list in `preview` rather than adding a second one. If it is not, this task lists `ValidationResult.warnings` in the preview itself.

`_on_commit` calls `event_bus.emit_project_loaded()` with the committed project. That project must carry an **empty** `unsigned_on_load` (build it with `Project.replace(..., unsigned_on_load=[])` or from `Project.from_isa`), or A7's load warning would fire after every import.

Fixtures (new, under `tests/fixtures/`): `import_two_unsigned.xlsx` (Connections sheet with two unsigned rows, one signed row, and one row with `Strength 2`, `Polarity -` for the conflict warning) and `qsem_neutral_dup.json` (two identical `neutral` links between the same pair, one `positive` link).

- [ ] **Step 1: Write the failing tests:**
  - `test_unsigned_rows_listed_with_picker_and_remove`;
  - `test_second_upload_gets_fresh_ids`, including Excel then Excel;
  - `test_duplicate_pairs_keep_separate_picks`;
  - `test_commit_label_follows_picks` ("Import, leaving out N links…" changes to "Load into project");
  - `test_commit_imports_signed_and_chosen_leaves_rest`;
  - `test_all_unsigned_none_chosen_imports_elements_only`;
  - `test_notification_gives_left_out_count`;
  - `test_qsem_remap_keeps_chosen_signs_by_position`;
  - `test_preview_strings_translated`;
  - `test_preview_lists_import_warnings` (the L4 conflict warning from `import_two_unsigned.xlsx` appears in the preview);
  - `test_import_commit_does_not_raise_load_warning` (after Commit, `project_data.get().unsigned_on_load == []` and no load-warning notification).

  Run `micromamba run -n sespy python -m pytest tests/test_import_data_module.py -q`: FAIL.
- [ ] **Step 2: Implement.** **Step 3: Run:** PASS.
- [ ] **Step 4: Browser test, this entry point only.** Update `tests/test_import_e2e.py`:
  - upload `tests/fixtures/import_two_unsigned.xlsx` (two unsigned rows); the Commit label shows the leave-out text;
  - pick `+` on one row and Remove on another; Commit;
  - assert the counts in the notification.

  Run it alone. Expected: exit 0. The two QSEM e2e files run in CI.
- [ ] **Step 5: Commit** `feat(import): choose signs for unsigned rows, or leave them out`.
- [ ] **Done when:** green.

### Task A7: Load warning and the shipped sample (spec A6, A8)

**Files:**
- `sespy_app/modules/project_io.py`: a new effect next to `_newer_build_warning`, keyed on `event_bus.project_loaded`, reading `project_data.get().unsigned_on_load`. Confirm that `recent_projects._wire_load` and autosave restore (`_do_restore`) fire `project_loaded`. If either does not, add the same check at that site.
- New `tests/test_load_unsigned_warning.py`, `tests/test_templates_module.py`, new `tests/test_load_unsigned_e2e.py`.

- [ ] **Step 1: Write the failing tests:**
  - `test_warning_after_load_with_null_sign` (count; says the links are gone once saved);
  - `test_no_warning_for_clean_project`;
  - `test_warning_not_repeated_on_edit`;
  - `test_sample_ses_fully_signed` (20 connections).

  Run `micromamba run -n sespy python -m pytest tests/test_load_unsigned_warning.py tests/test_templates_module.py -q`: FAIL, except the sample test.
- [ ] **Step 2: Implement.** **Step 3: Run:** PASS.
- [ ] **Step 4: Browser test, this entry point only.** Write `tests/test_load_unsigned_e2e.py`, on the pattern of `tests/test_newer_build_e2e.py`:
  - load `tests/fixtures/project_one_null_sign.json` (new: a small project with one `polarity: null` row and two signed rows);
  - assert the warning and its count.

  Run it alone. Expected: exit 0.
- [ ] **Step 5: Commit** `feat(load): warn when connections without a sign were left out`.
- [ ] **Done when:** green.

### Task A8: App parity fixtures and tag references (re-pin step 9)

**Files:** `tests/parity/r_fixtures/k1/` (copy from the library), `tests/parity/k1_fixtures.py`, `tests/parity/r_fixtures/k1b/` (refresh, or delete since no app test reads it), `tests/test_topbar_reference_data.py`, `tests/test_report_regional.py`.

- [ ] **Step 1:** Copy the files and update the tags. Run:
  ```bash
  micromamba run -n sespy python -m pytest tests/test_report_regional.py tests/test_topbar_reference_data.py -q
  ```
  Expected: PASS.
- [ ] **Step 2: Commit** `test(parity): app fixture copies at R v1.37.16`.
- [ ] **Done when:** green.

### Task A9: Manual, screenshots, whole-branch check

**Files:**
- `docs/MANUAL.md`: wizard, Standard Entry "Polarity" and the "Link rules" pre-fill paragraph, Rate Connections, Import Data, the FCM weight sentence, file formats. Find each by its section heading.
- `tests/make_docs_screenshots.py`, for the Standard Entry, wizard and import shots.
- `CHANGELOG.md` (`## [Unreleased]`).

- [ ] **Step 1:** Write the manual text and the CHANGELOG, one user-visible change per entry point. Regenerate the three screenshots.
- [ ] **Step 2:** Run the app unit suite (CI command). Expected: only baseline reds.
- [ ] **Step 3: Commit** `docs(manual): choosing signs`.
- [ ] **Step 4: Pin the library branch for CI.**
  - App CI installs the library from the pin in `pyproject.toml` (`pip install -e .[test]`). Before `v1.25.0` exists, it would test the old library.
  - Add a temporary commit `ci: TEMP pin sespy to the evidenced-polarity branch head`, setting `sespy[pdf,bayes] @ git+https://github.com/razinkele/SESPy@<library branch head SHA>`. The library draft PR must already be pushed.
  - `tests/conftest.py` rejects only the monolith (`sespy.modules`), not an untagged library. But `tests/test_deploy_script.py` asserts at import time that the pin matches `@v(\d+\.\d+\.\d+)` (`_PIN_MATCH`, `assert _PIN_MATCH`), and `deploy/deploy.sh` parses the pin the same way. In the **same** TEMP commit, change that module to skip itself when the pin is not a tag: `if not _PIN_MATCH: pytest.skip("TEMP: sespy pinned to a commit, not a tag", allow_module_level=True)` in place of the assert. Never deploy from this commit.
  - Refresh the SHA after L11. A10 replaces this pin with the tag and restores the assert in `tests/test_deploy_script.py`.
- [ ] **Done when:** the suite shows only baseline reds. Then the controller runs the whole-branch review and opens the app **draft** PR. CI (unit and full e2e) runs there against the pinned SHA.

---

## Library tasks after the app (removal, release)

### Task L11: Remove the sign-inventing helpers (D7)

**Files:**
- `sespy/link_rules.py`: delete `default_polarity` and `seed_polarity`.
- `sespy/constants.py`: delete `CONNECTION_POLARITY_LABELS`.
- `tests/test_link_rules.py`, `tests/test_public_api.py` (if they are listed).
- `CHANGELOG.md`: `### Removed`.

- [ ] **Step 1: Check for callers.** In the library worktree, the app worktree and MosaicSES (`C:/Users/rasin/OneDrive - ku.lt/HORIZON_EUROPE/Marine-SABRES/MosaicSES`), grep for `default_polarity|seed_polarity|CONNECTION_POLARITY_LABELS`. Only the library definitions and their tests may match. If the app still uses them, A2 or A5 is unfinished.
- [ ] **Step 2: Write a failing test.** `test_sign_inventing_helpers_are_gone`: `hasattr(sespy.link_rules, "seed_polarity") is False`, and so on. Run `micromamba run -n sespy python -m pytest tests/test_link_rules.py -q`: FAIL.
- [ ] **Step 3: Delete them.** Run, from the library worktree: `micromamba run -n sespy python -m pytest tests/test_link_rules.py tests/test_public_api.py -q`. Then, from the app worktree with the `PYTHONPATH` above: `micromamba run -n sespy python -m pytest tests/test_isa_entry_link_rules.py tests/test_isa_entry_sign.py tests/test_rate_connections_sign.py -q`. Expected: PASS in both.
- [ ] **Step 4: Commit** `refactor(link_rules)!: remove default_polarity, seed_polarity, CONNECTION_POLARITY_LABELS`.
- [ ] **Done when:** green and the grep is clean.

### Task L12: MosaicSES gate and the cap decision

MosaicSES declares `sespy>=1.13.0` and loads the app's Standard Entry through `multises_app/sespy_ui.py`. From the `v1.25.0` tag on, a fresh MosaicSES environment can resolve 1.25.0 with an older app and fail at import (D7).

- [ ] **Step 1: Gate (reduced).** MosaicSES CI (`.github/workflows/ci-cd.yml`) only checks imports and runs no tests, and its README says to run the suite locally. Its e2e tests are pytest files that start their own app (`mosaicses_app_url` fixture), so no separate server is needed. From the MosaicSES root (`C:/Users/rasin/OneDrive - ku.lt/HORIZON_EUROPE/Marine-SABRES/MosaicSES`), with `PYTHONPATH="<lib worktree>;<app worktree>"`, env `sespy` (the README's `shiny` env does not exist on this machine; first check `micromamba run -n sespy python -c "import multises, multises_app"`, and install any missing MosaicSES dependency into `sespy` from its `pyproject.toml`):
  - unit suite: `micromamba run -n sespy python -m pytest tests --ignore-glob='*e2e*' -q`;
  - the e2e files that drive the embedded Standard Entry, **one at a time**: `micromamba run -n sespy python -m pytest tests/test_overlay_editors_e2e.py -q`, then `micromamba run -n sespy python -m pytest tests/test_cross_view_e2e.py -q` (both use the compartments editor that loads `isa_data_entry`).

  Record the results. The rest of MosaicSES's e2e suite is not run (memory), which is a reduction of the spec's "full e2e gate".
- [ ] **Step 2: Ask the user** (a stop, not an implementer decision):
  - (a) Publish sespy 1.25.0 and sespy-app 1.6.0 close together, with no cap; or
  - (b) open a MosaicSES PR capping `sespy<1.25` until MosaicSES moves to the pair.

  In the same stop, ask the user to accept the reduced MosaicSES gate (Step 1), or to name a machine where the full `tests/test_*_e2e.py` suite can run. Record both answers in the library PR description.
- [ ] **Done when:** the gate result and the user's choice are recorded. For (b), the cap PR is open.

### Task L13: Release sespy 1.25.0 (stop for the user)

**Files:**
- `pyproject.toml`, `sespy/__init__.py`: `1.25.0`.
- `README.md`: install line `@v1.25.0`.
- `CHANGELOG.md`: `## [1.25.0] — <date>`, with:
  - the expert review, rules v1.2, R v1.36.0 and the v1.37.16 pin;
  - the API changes listed in spec "Release" item 2;
  - the 6 Response Measures strings;
  - "R's non-English strings await native-speaker review";
  - "requires sespy-app ≥ 1.6.0 for the UI".

- [ ] **Step 1:** Make the bumps and write the CHANGELOG. Lint.
- [ ] **Step 2: Full library suite.** Expected: the L0 baseline plus the new tests, nothing else red.
- [ ] **Step 3: Consumer check, local.** Run the app unit suite on the app branch against this worktree. Expected: only the baseline reds.
- [ ] **Step 4: Commit and push** `release: sespy 1.25.0 — evidenced polarity (R v1.37.16)` to the library PR branch.
- [ ] **Step 5: Consumer check, CI.** Re-point the app draft PR's temporary pin (A9 Step 4) at the pushed release commit's SHA, push the app branch, and wait for app CI. **App CI, unit and full e2e, must be green on it.** Then mark the library PR ready for review.
- [ ] **Step 6: Stop.** The user reviews, merges and tags `v1.25.0`; conda publishes on the tag.
- [ ] **Done when:** the PR is ready, library CI is green, and app CI is green on the pinned head. **Do not tag.**

## App release

### Task A10: Re-pin and release sespy-app 1.6.0 (immediately after `v1.25.0`)

**Files:**
- `pyproject.toml`: version `1.6.0`, pin `sespy @ …@v1.25.0`.
- `sespy_app/__init__.py`: `1.6.0`.
- `README.md`: the "currently `v…`" line.
- `docs/MANUAL.md`: the version line.
- `CHANGELOG.md`: `## 1.6.0`, "Library pinned to sespy 1.25.0".
- `tests/test_deploy_script.py`: restore the `assert _PIN_MATCH` that A9's TEMP commit replaced with a module skip.

- [ ] **Step 0: Is app 1.5.0 out?** Check `git -C <app repo> tag -l v1.5.0`. If it is tagged, go on. If not, **stop and ask the user**: (a) wait for 1.5.0, or (b) ship 1.6.0 carrying the app side of 1.24.0. For (b), merge the biomass app branch (`origin/feat/food-web-biomass` in the app repo) into this branch, rerun its tests (`tests/test_food_web_view.py tests/test_food_web_panel.py`) and the food-web e2e alone, and write the CHANGELOG `## 1.6.0` to include the biomass entries, saying they are the app side of sespy 1.24.0.
- [ ] **Step 1:** Rebase onto `origin/main`.
  - Replace A9's temporary pin with `@v1.25.0`, and make the bumps.
  - Do **not** `pip install` into the shared `sespy` env: its editable `sespy_app` belongs to `sespy-app-36`.
  - Instead, check out the tag in a fresh library tree and lock it:
    ```bash
    git -C "C:/Users/rasin/OneDrive - ku.lt/HORIZON_EUROPE/Marine-SABRES/SESPy" worktree add --detach C:/Users/rasin/AppData/Local/sespy-lib-v1250 v1.25.0
    git -C "C:/Users/rasin/OneDrive - ku.lt/HORIZON_EUROPE/Marine-SABRES/SESPy" worktree lock --reason "sespy 1.25.0 release check (#41), rasin" C:/Users/rasin/AppData/Local/sespy-lib-v1250
    ```
    Put it on `PYTHONPATH` in place of the branch worktree.
  - Restore the assert in `tests/test_deploy_script.py` and run `micromamba run -n sespy python -m pytest tests/test_deploy_script.py -q` → PASS with the tag pin.
- [ ] **Step 2:** Run the app unit suite. Run the five entry-point e2e files **one at a time**:
  - `test_data_entry_e2e.py`;
  - `test_wizard_e2e.py --mode=no-key`;
  - `test_rate_connections_e2e.py`;
  - `test_import_e2e.py`;
  - `test_load_unsigned_e2e.py`.

  CI runs the full e2e on the PR and must be green.
- [ ] **Step 2b: Manual run** (spec Testing). On a local server, make one pass through each entry point:
  - Standard Entry;
  - the wizard;
  - Rate Connections;
  - Excel and QSEM import;
  - loading a file with a `null` sign.

  Record what you saw in the PR description.
- [ ] **Step 3: Commit** `release: sespy-app 1.6.0, library pinned to sespy 1.25.0`. Mark the PR ready.
- [ ] **Step 4: Stop.** The user merges and tags `v1.6.0`. Deploy only on their go-ahead:
  - from fresh trees (`sespy-app-v160`, library at `v1.25.0`);
  - with `deploy/deploy.sh`, which vendors the pinned library.
- [ ] **Step 5: After the deploy:**
  - re-check MosaicSES on the server: Edit Data refuses Add without a sign;
  - if option (b) was chosen in L12, tell the user the cap can be lifted once MosaicSES moves to the pair.
- [ ] **Step 6: Close out.**
  - Close #41, with its acceptance item updated to the v1.37.16 pin.
  - Open the MosaicSES follow-up: its own sign defaults in `bowtie_bridge`, archetypes, `materialise`, `seed_loader` and `curonian` must never pass `polarity=None`.
  - Open the rating-validation follow-up.
- [ ] **Done when:** the release is tagged by the user and the follow-ups are open.

---

## Self-check: issue #41 acceptance → tasks

| Acceptance item | Tasks |
|---|---|
| No code path assigns a sign without evidence; persistence refuses an unsigned connection | L2 (write guard, load leave-out), L3, L4, L5, L6, L7 (sources), L11 (helpers removed); A2-A7 (UI) |
| Sign picker, nothing preselected, in every entry point that can create an unsigned connection; R's wording in 9 languages | A1 (picker); A2, A3/A4, A5, A6 (entry points); L10 (verbatim-key test); one browser test each in A2, A4, A5, A6, A7 |
| Import blocks direct import with unsigned rows and keeps picks made in review | A6 (no bypass; picks by position, including the QSEM re-map; Remove this link; left-out count) |
| Every shipped template connection has an explicit sign | L9 (11 templates), A7 (app sample) |
| R pin moves; existing saved projects load unchanged | L1 (v1.37.16), L2 (`test_old_projects_round_trip_unchanged`, D3 missing key → `+`) |

The spec's Testing list is covered as follows:
- **Library items:** L2-L10.
- **App items:** A1-A8.
- **Full e2e suites:** CI on both PRs.
- **MosaicSES gate:** L12.

## Open risks

- **R was not found on this machine** (PATH, `C:/Program Files/R`). L1 needs R + jsonlite: a system install, another machine, or the conda env `rcap` (option (c), dry-run solves on win-64). Without R, L6, A8 and L13 are blocked.
- **#53 is still open.** Everything waits on Task L0's gate, and the anchors move when it merges.
- **App 1.5.0 (biomass) and PR #13 overlap with this work.** Both are unmerged and touch `import_data.py` and deploy files. A6 may need a rebase.
- **Laguna's R version is unverified.** It is recorded in L1 if readable.
- **D7 window.** Between the `v1.25.0` tag and app 1.6.0, a fresh MosaicSES env can pick the new library with an old app. L12 asks the user to choose how to close that window.
- **Local e2e memory.** Only single-file runs are planned locally. The full suites rely on CI, and MosaicSES has no test CI at all, so its gate is reduced to its unit suite plus two e2e files (L12, accepted by the user at that stop).
