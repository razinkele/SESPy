# Evidenced polarity (#41): Task L0 report

Date: 2026-12-17. Branch `feat/evidenced-polarity`, worktree
`C:/Users/rasin/AppData/Local/sespy-lib-evpol` (locked: "evidenced polarity
(#41), rasin"), based on `origin/main` 4eaee41 (PR #53 merge, tag `v1.24.0`).
The docs branch `origin/docs/evidenced-polarity-v2` is merged in (b150b06,
6 docs files only).

## Gate

- PR #53 merged on 2026-12-16 (merge commit 4eaee41).
- `v1.24.0` is on GitHub (annotated tag 5065112 → 4eaee41). conda-publish
  succeeded, and `sespy 1.24.0` (`py_0`) is on the `razinka` channel.

## Environment

- `ruff 0.17.7` installed in env `sespy` (`-c razinka -c conda-forge`).
- `micromamba run -n sespy python -c "import sespy; ..."` from the worktree
  root prints `1.24.0 C:\Users\rasin\AppData\Local\sespy-lib-evpol\sespy\__init__.py`.
- The env's Python is 3.14.11. The plan says 3.12; CI runs 3.11 and 3.12.

## Library baseline (full suite)

Command, from the worktree root on b150b06:
`MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1 micromamba run -n sespy python -m pytest tests/ -q -p no:cacheprovider`

**3137 passed, 3 skipped, 0 failed, 1 deselected** (the `slow` marker,
deselected by `addopts = "-m \"not slow\""` in `pyproject.toml`), with 7
warnings (numpy `RuntimeWarning`s from `dynamics.py`). It took 8 min 34 s.
The flaky `test_autosave.py::test_age_seconds_returns_value_after_write`
passed this time. Any later red is a regression.

## Anchors: spec → current

The spec was surveyed on library 15fa804. Between 15fa804 and 4eaee41 only
these library files changed: `__init__.py`, `data_structure.py`,
`excel_import.py`, `food_web.py`, `persistent_storage.py`, `report.py`,
`translations/core.json`. Every anchor in the other files is still exact:

- `link_rules.py`
- `constants.py`
- `connection_scorer.py`
- `r_connection_kb.py`
- `claude_backend.py`
- `network.py` (L1391, L1735-1765, tie L1756-1757, L1741)
- `qsem_import.py` (L159, `build_project` L181-195)
- `r_template_mapper.py` (L163-165)
- `r_template_catalogue.py` (L31)
- `tests/test_bayes_consensus.py` (L145-152)

The anchors that moved are below. The mapping is by diff, and each range is
checked against the function it names. "Changed" means #53 edited lines
inside the range.

| Spec anchor | Current | Note |
|---|---|---|
| `excel_import.py` L178-186 `_row_polarity` | L184-192 | |
| `excel_import.py` L198-206 `fcm_weight_to_fields` | L204-212 | |
| `excel_import.py` `_try_float` (L209-216) | L215-222 | already catches `OverflowError` (#53, 181a883) |
| `excel_import.py` L284-290 sign decision | L303-309 | |
| `excel_import.py` L291-301 magnitude → `weight` | L310-320 | |
| `excel_import.py` L303-314 `Connection(...)` | L322-333 | |
| `excel_import.py` L322-334 payload → `validate_project_payload` | L341-358 | changed: #53 appends a biomass warning to `result.warnings` after validation |
| `excel_import.py` `parse_excel` (L219-334) | L225-358 | |
| `data_structure.py` L87 | L90 | |
| `data_structure.py` L157-163 `Rating` | L165-172 | |
| `data_structure.py` L168-189 `Connection` | L176-197 | |
| `data_structure.py` L232-325 `_isa_from_dict` | L245-336 | changed: biomass loading; the new helper `_load_biomass` is L339-353 |
| `data_structure.py` `_element_to_dict` (inside the spec's L232-325) | L356-373 | changed: writes `biomass`/`non_living` |
| `data_structure.py` L328-340 `_connection_to_dict` | L376-388 | |
| `data_structure.py` L639-676 `Project.to_dict` | L687-726 | changed: biomass/schema 12 stamping |
| `data_structure.py` L683-746 `Project.from_dict` | L733-796 | |
| `data_structure.py` L756-760 `Project.replace` | L806-810 | |
| `data_structure.py` L887-896 `ConnectionSuggestion` | L937-946 | |
| `persistent_storage.py` L33-37 `ValidationResult` | L34-39 | already has `warnings` (#53) |
| `persistent_storage.py` L106-111 | L108-113 | |
| `persistent_storage.py` L162-188 `save_project_atomic` | L164-190 | |
| `persistent_storage.py` L191-199 `load_project` | L193-201 | |
| `persistent_storage.py` L202-205 `project_to_bytes` | L204-207 | |
| `food_web.py` L260-262 (derived trophic signs) | L274-276 | |

`translations/core.json` gained 19 lines in #53 (biomass keys). L10 adds its
keys by name, so no anchor there is affected.

## Goldens (Step 4b)

Commit da5fa70 adds `scripts/capture_polarity_goldens.py` and 12 goldens in
`tests/fixtures/golden_1_24_0/`: the 11 templates, with marinesabres ones
prefixed `marinesabres__`, and `sample_ses.json`. `--check` re-derives them
byte-for-byte.

**Deviation from the plan:** `data/sample_ses.json` is an R-style ISA export
(`name`/`elements`/`connections`), not a project. `Project.from_dict` would
read it as an empty project, and `Project.from_isa` stamps the current time
in its metadata. So the sample's golden is
`Project.from_isa(load_sample(p)).to_dict()["isa_data"]`. L2's
`test_old_projects_round_trip_unchanged` must import `corpus()` and
`golden_dict()` from the script, not re-implement the loading.

| Golden | Elements | Connections | `+` | `-` |
|---|---|---|---|---|
| coastal_tourism | 17 | 20 | 15 | 5 |
| minimal_demo | 5 | 6 | 5 | 1 |
| offshore_wind | 19 | 21 | 15 | 6 |
| small_scale_fisheries | 18 | 22 | 14 | 8 |
| marinesabres: Aquaculture | 28 | 30 | 18 | 12 |
| marinesabres: Caribbean | 78 | 140 | 114 | 26 |
| marinesabres: ClimateChange | 25 | 28 | 17 | 11 |
| marinesabres: Fisheries | 26 | 33 | 21 | 12 |
| marinesabres: OffshoreWind | 23 | 27 | 17 | 10 |
| marinesabres: Pollution | 28 | 29 | 17 | 12 |
| marinesabres: Tourism | 26 | 33 | 13 | 20 |
| sample_ses (isa_data) | 17 | 20 | 15 | 5 |

Every connection in the corpus is signed (no `null`).

## Step 5: CodeRabbit's `_try_float` finding

Closed: the merged `_try_float` catches `(TypeError, ValueError,
OverflowError)`, and `test_try_float_oversized_int_is_not_numeric` covers
it. L4 does not need `test_try_float_overflow_returns_none`.

## Notes for later tasks

- The plan's `gh` path (`/c/Program Files/GitHub CLI/gh.exe`) is not where gh
  is on this laptop. Use `C:/Users/rasin/micromamba/envs/work/Library/bin/gh.exe`.
- The branch was created with upstream `origin/main`. Push with
  `git push -u origin feat/evidenced-polarity` at the first stop point.
