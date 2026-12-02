# Numeric Weights, Loop Strengths and Press Intervention Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An optional numeric `Connection.weight` in SESPy, and two new analyses that use it, `network.loop_strengths` and `dynamics.press_intervention`, with no change to any existing result.

**Architecture:** The weight is a kw-only optional field saved only when set (schema 10), following the v7 `description` precedent. One shared builder, `dynamics.isa_to_weighted_matrix`, turns a fully weighted `IsaData` into a signed matrix and refuses partial weighting. Both analyses consume it.

**Tech Stack:** Python >= 3.11, numpy, networkx (`simple_cycles(length_bound=...)`), pytest, ruff (line length 120).

**Spec:** `docs/superpowers/specs/2026-12-02-numeric-weights-loops-press-design.md` (approved 2026-12-02).

## Global Constraints

- Repository: `~/work/SESPy` (fresh GitHub clone), branch `feat/numeric-weights-loops-press`. Never the OneDrive copy.
- Environment: a scratch env only, `micromamba create -p ~/spikes/sespy-dev-env python=3.13 -c conda-forge -y`, then `~/spikes/sespy-dev-env/bin/pip install -e "$HOME/work/SESPy[test,lint]"`. Never install into `/opt/micromamba/envs/shiny`.
- CI's commands (`.github/workflows/ci.yml`), mirrored by every "run the suite" step: `pytest tests/ -q`, `python scripts/run_library_tests.py` (UI packages blocked), `ruff check sespy tests scripts` (blocking), `mypy sespy` (non-blocking: no new errors in touched files). New test files are added to `tests/library_tests.txt` (guarded by `tests/test_split_manifest.py`).
- The library has no UI dependencies (the app is a separate repository, razinka/sespy-app); nothing here touches UI code.
- `weight` is honoured only in files stamped schema >= 10. A `weight` key in an older file is ignored (as today) and not validated.
- Shipped templates (`sespy/templates/**`, stamped schema 9) stay as they are; they load and upgrade on load.
- Option A: no existing function's inputs, outputs or behaviour change. The existing Excel `weight`/`Weight` column keeps meaning a signed FCM weight mapped to polarity and strength.
- `weight`: non-negative finite float or `None`; the sign stays in `polarity`.
- `PROJECT_SCHEMA_VERSION = 10`, `SCHEMA_MIN_READER[10] = "1.22.0"`; package version `1.22.0`.
- Pseudo-inverse tolerance: `rcond = sqrt(np.finfo(float).eps)` (MASS::ginv's, as EwE/Rpath mixed trophic impacts).
- `loop_strengths` default `max_length=3`, ceiling `MAX_LOOP_LENGTH = 4` (raise only if Task 3's timing on a 45-node network allows; record the timing in the commit message).
- No food-web vocabulary in SESPy code or docs (no trophic level, fleet, biomass) except in the fixture's provenance note.
- No push, PR, merge or release without the user's word.

## Review Focus

- A file saved by 1.21.x (v9) with no weights: loads, and re-saving writes connections identical to before (only schema stamps differ). Test: Task 1 `test_v9_connections_round_trip_unchanged`.
- A weight of `0.0`: a valid, saved value, distinct from `None` (absent). Test: Task 1 `test_zero_weight_is_kept`.
- An Excel sheet carrying both the legacy `weight` column and the new magnitude column: polarity/strength from the legacy column as today, `weight` from the new one. Test: Task 2 `test_legacy_weight_and_magnitude_together`.
- A network where only some connections have weights: both analyses refuse with the ids of the unweighted connections in the message (fishery models mixing weighted and unweighted links). Test: Task 3 `test_partial_weights_refused`.
- `I - W` singular (e.g. a loop of gain exactly 1): the press returns a least-squares result and says so instead of raising. Test: Task 4 `test_singular_system_flagged`.

---

### Task 0: Baseline

- [ ] **Step 1:** Create the scratch env and install as in Global Constraints, on the branch with no code changes.
- [ ] **Step 2:** Run CI's four commands and write the pass/skip/fail counts, and any pre-existing failures by name, into `docs/superpowers/plans/2026-12-02-numeric-weights-loops-press-baseline.txt`. Commit `chore: test baseline for 1.22.0 work`. Every later "everything still passes" means against this file.

### Task 1: `Connection.weight`, schema 10, validation

**Files:**
- Modify: `sespy/data_structure.py` (`Connection`, `PROJECT_SCHEMA_VERSION`, `SCHEMA_MIN_READER`, `_isa_from_dict`, `_connection_to_dict`)
- Modify: `sespy/persistent_storage.py` (connection validation block, next to the description check)
- Modify: `tests/test_schema_v9.py:24` (`== 9` becomes `>= 9`, as `test_schema_v8.py` already reads `>= 8`) and `tests/test_data_structure.py:17-18` (`test_schema_version_is_9` becomes `>= 9`)
- Modify: `tests/library_tests.txt` (add `tests/test_schema_v10.py`)
- Test: `tests/test_schema_v10.py`

**Interfaces:**
- Produces: `Connection.weight: float | None = field(default=None, kw_only=True)`; serialised key `"weight"` present only when not `None`; `PROJECT_SCHEMA_VERSION == 10`.

- [ ] **Step 1: Write the failing tests** in `tests/test_schema_v10.py`:

```python
def test_schema_10_and_floor():
    assert PROJECT_SCHEMA_VERSION == 10
    assert SCHEMA_MIN_READER[10] == "1.22.0"

def test_weight_round_trip():
    isa = IsaData(elements=[Element("a", "A", "Drivers"), Element("b", "B", "Pressures")],
                  connections=[Connection("a", "b", weight=0.37)])
    back = Project.from_dict(Project.from_isa(isa).to_dict()).isa_data
    assert back.connections[0].weight == 0.37

def test_unset_weight_not_serialised():
    d = Project.from_isa(IsaData(connections=[Connection("a", "b")],
                                 elements=[Element("a", "A", "Drivers"), Element("b", "B", "Pressures")])).to_dict()
    assert "weight" not in d["isa_data"]["connections"][0]

def test_zero_weight_is_kept():
    # 0.0 is a value, not absence
    ...  # round trip Connection("a", "b", weight=0.0); assert serialised d["weight"] == 0.0 and loaded weight == 0.0

def test_v9_connections_round_trip_unchanged():
    # a v9 payload without weights: from_dict -> to_dict gives the same connection dicts
    ...

def test_weight_in_pre_v10_file_ignored():
    # a schema-9 payload whose connection carries a foreign "weight" (e.g. -3 or "strong") loads, weight None,
    # and validation does not reject it
    ...

def test_invalid_weight_fails_validation():
    for bad in (-1, float("nan"), float("inf"), "x", True):
        res = validate_project_payload(_payload_with_connection_weight(bad))
        assert not res.ok and "connection[0] has invalid weight" in res.errors[0]
```

(`_payload_with_connection_weight` builds a minimal valid payload like `test_schema_v9._raw`. `True` is refused: bool is an int subclass.)

- [ ] **Step 2: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_schema_v10.py -q`. Expected: FAIL (`PROJECT_SCHEMA_VERSION == 9`, no `weight`).

- [ ] **Step 3: Implement.**
  - Add the field after `description`, with a comment in the style of the v7 one: magnitude >= 0, sign in polarity, independent of `strength` (nothing derives one from the other; a weighted connection without a strength keeps "medium"), used only by `loop_strengths` and `press_intervention`.
  - Give `_isa_from_dict` a keyword `schema: int = PROJECT_SCHEMA_VERSION`; `Project.from_dict` passes the file's own `metadata.schema_version` (absent: 0) **before** it overwrites the stamp on upgrade. Exclude `"weight"` from `conn_keys`; read it only when `schema >= 10`, floated when it is a number (not bool), else `None`. A bare IsaData dict (`isa_from_dict`, line ~187) uses the default (current schema).
  - In `_connection_to_dict`, write it when `c.weight is not None`.
  - Bump the schema to 10 and add `10: "1.22.0"` to the table.
  - In validation, skip the check when the payload's `metadata.schema_version` is below 10; otherwise accept `None`/absent and require a finite real number >= 0 that is not a bool. Message: `connection[{i}] has invalid weight {w!r} (expected a finite number >= 0)`.

- [ ] **Step 4: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_schema_v10.py tests/test_schema_v9.py tests/test_schema_v8.py tests/test_schema_v7.py tests/test_persistent_storage.py tests/test_data_structure.py -q`. Expected: all pass.

- [ ] **Step 5: Commit** `feat(data): optional numeric Connection.weight (schema 10)`.

### Task 2: Excel magnitude column and carry-through

**Files:**
- Modify: `sespy/excel_import.py` (new `CONN_MAGNITUDE_COLS`, connection loop near line 221, module docstring's column list)
- Test: `tests/test_excel_import.py` (new tests at the end)

Note for the user (decision recorded, not a task): a sheet with only the legacy signed `weight` column does not fill `Connection.weight`.

**Interfaces:**
- Consumes: Task 1's `Connection.weight`.
- Produces: `CONN_MAGNITUDE_COLS = ("magnitude", "Magnitude", "numeric_weight", "Numeric weight")`. A distinct header, because `weight`/`Weight` already means a signed FCM weight here (option A keeps that).

- [ ] **Step 1: Write the failing tests:**
  - `test_magnitude_column_sets_weight`: a Connections sheet with `magnitude` 0.25 gives `weight == 0.25`, strength `"medium"`.
  - `test_no_magnitude_column_leaves_weight_none`: an existing fixture workbook still loads with every `weight is None`.
  - `test_legacy_weight_and_magnitude_together`: `weight` -0.8 and `magnitude` 0.4 in one row give polarity `"-"`, strength `"strong"` and `weight == 0.4`.
  - `test_bad_magnitude_reported`: a cell `-2` or `abc` adds a row error naming the row (`Connections row N: invalid magnitude ...`) and leaves `weight` `None`; the rest of the workbook loads.
  - `test_replace_keeps_weight`: `network.recompute_consensus` and a flip via `dataclasses.replace` keep `weight` (it rides along with `replace`; this pins it).

- [ ] **Step 2: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_excel_import.py -q -k "magnitude or replace_keeps"`. Expected: FAIL.

- [ ] **Step 3: Implement.** Read the magnitude with `_pick(row, CONN_MAGNITUDE_COLS, default="")` and `_try_float`. An empty cell gives `None`. A valid value (finite, >= 0) goes to `weight=`. Anything else appends the row error. Add the column to the docstring's Connections list. `qsem_import.py` and `r_template_mapper.py` create connections with no weight source and stay unchanged; say so in the commit message.

- [ ] **Step 4: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_excel_import.py tests/test_network.py -q`. Expected: all pass.

- [ ] **Step 5: Commit** `feat(excel): optional magnitude column for Connection.weight`.

### Task 3: `isa_to_weighted_matrix` and `loop_strengths`

**Files:**
- Modify: `sespy/dynamics.py` (new public `isa_to_weighted_matrix`)
- Modify: `sespy/network.py` (new public `loop_strengths`, `MAX_LOOP_LENGTH`, TypedDicts `LoopStrengthRow`, `LoopStrengthResult`)
- Modify: `tests/test_public_api.py` (add the names to `"network"` and `"dynamics"`), `tests/library_tests.txt`
- Test: `tests/test_loop_strengths.py`

**Interfaces:**
- Produces:
  - `isa_to_weighted_matrix(isa: IsaData) -> tuple[np.ndarray, list[str]]`: `W[i, j] = sign(polarity) * weight`, row = source, parallel edges summed, self-connections on the diagonal, node order = `isa.elements`. Raises `ValueError("unweighted connections: a->b, c->d ...")`, listing up to 10, when any connection's weight is `None`, and also when there are no connections.
  - `loop_strengths(isa: IsaData, *, max_length: int = 3) -> LoopStrengthResult`, where `LoopStrengthResult = {"rows": list[LoopStrengthRow], "self_loops": list[dict], "diagnostics": dict}` and `LoopStrengthRow = {"members": list[str], "length": int, "gain_forward": float, "gain_reverse": float | None, "net": float, "cycle_forward": list[str], "cycle_reverse": list[str] | None}`. Rows are sorted by the larger of `abs(gain_forward)` and `abs(gain_reverse)`, descending, ties by members (the two directions often have opposite signs and cancel in `net`, which would bury the strongest loops). `diagnostics = {"spectral_radius_abs": float, "trace_bound": {k: float for k in 2..max_length+3}, "longer_loops_bounded": bool}`.

- [ ] **Step 1: Write the failing tests** with a hand network `a->b (+0.5), b->a (-0.4), b->c (+0.2), c->a (+0.3), a->c (-0.1), c->b (+0.6)` plus a self-connection `c->c (-0.05)`:
  - `test_two_and_three_loops_by_hand`: the row `{a,b}` has `gain_forward == -0.2` (0.5 * -0.4; a 2-cycle is its own reverse, so `gain_reverse is None` and `net == gain_forward`); `{a,c}` has -0.03. `{a,b,c}` has its two directions, 0.5*0.2*0.3 = 0.03 and (-0.1)*0.6*(-0.4) = 0.024, with net 0.054. The loop `{b,c}` is 0.2*0.6 = 0.12.
  - `test_sorted_by_larger_gain`, and `test_self_loops_listed_separately` (`c` with -0.05, not in rows).
  - `test_partial_weights_refused` (Review Focus): unset one weight; the `ValueError` message contains `b->c`.
  - `test_diagnostics_trace_bound`: `trace_bound[2]` and `[3]` equal the summed |gains| of the 2- and 3-loops (the equality holds at k = 2 and 3); `longer_loops_bounded` is False when the spectral radius of |W| >= 1.
  - `test_max_length_ceiling`: `max_length=MAX_LOOP_LENGTH + 1` raises `ValueError`; `max_length=1` raises too.
  - `test_existing_loop_functions_untouched`: on the same network `feedback_loops` and `isa_to_numeric_matrix` return what they return with every weight removed (option A).

- [ ] **Step 2: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_loop_strengths.py -q`. Expected: FAIL (import error).

- [ ] **Step 3: Implement.** Import `isa_to_weighted_matrix` inside `loop_strengths` (`dynamics` imports `network`, as `adjusted_loop_centrality` already does). Use `nx.simple_cycles(g, length_bound=max_length)` on a DiGraph of the off-diagonal non-zero entries of `W`, with no count cap. Merge two cycles when their member sets are equal and one is the other reversed, comparing canonical rotations (reuse the canonicalisation idea of `_canonical_cycles`, but do not call the private function from another module's test). Gain = product of `W` along the cycle. The spectral radius comes from `np.linalg.eigvals(np.abs(W_offdiag))`, and the trace bound is `np.trace(np.linalg.matrix_power(abs_offdiag, k)) / k`. Docstrings say what `longer_loops_bounded = False` means: longer loops may carry as much gain, so the list is complete only up to `max_length`.

- [ ] **Step 4: Measure** the time for `max_length` 3 and 4 on a random 45-node, 530-edge weighted digraph (a throwaway script, not committed). If 4 takes under 10 s, keep `MAX_LOOP_LENGTH = 4`; otherwise set 3. Run `~/spikes/sespy-dev-env/bin/pytest tests/test_loop_strengths.py tests/test_public_api.py tests/test_network.py -q`. Expected: all pass.

- [ ] **Step 5: Commit** `feat(network): loop_strengths on numeric weights` (timings in the message).

### Task 4: `press_intervention`

**Files:**
- Modify: `sespy/dynamics.py` (new public `press_intervention`, TypedDicts `PressRow`, `PressResult`)
- Modify: `tests/test_public_api.py`, `tests/library_tests.txt`
- Test: `tests/test_press_intervention.py`

**Interfaces:**
- Consumes: `isa_to_weighted_matrix` (Task 3).
- Produces: `press_intervention(isa: IsaData, source: str | dict[str, float], *, change: float = 0.1) -> PressResult`, where `PressResult = {"rows": list[PressRow], "diagnostics": dict}` and `PressRow = {"id": str, "is_source": bool, "direct": float, "total": float, "indirect": float, "scaled_effect": float, "sign": str}`. `sign` is `"+"`, `"-"` or `"0"`, with `"0"` when `abs(total) <= 1e-12 * max(abs(T[source]))` (round-off from the pseudo-inverse). A str `source` means `{source: change}`. Rows are listed for every element, sources included, in element order. `diagnostics = {"spectral_radius": float, "condition_number": float, "rank_deficient": bool, "rcond": float}`.

- [ ] **Step 1: Write the failing tests:**
  - `test_total_effects_by_hand`: a 2-node `a->b (+0.5), b->a (-0.4)`. Total from `a` = row `a` of `inv(I - W) - I`: with W = [[0, .5], [-.4, 0]], inv(I - W) = [[1, .5], [-.4, 1]] / 1.2, so total[a->b] = 0.5/1.2 and total[a->a] = 1/1.2 - 1. Assert to 1e-12, with `indirect = total - direct` and `scaled_effect = 0.1 * total`.
  - `test_combined_source_is_linear_sum`: `{a: 0.1, b: -0.05}` equals the sum of the two single presses, row by row; both rows are marked `is_source`.
  - `test_unknown_source_raises` (`ValueError` naming it); `test_partial_weights_refused`.
  - `test_singular_system_flagged` (Review Focus): `a->b (+1), b->a (+1)` makes `I - W` singular. No exception; `rank_deficient is True`.
  - `test_matches_reference_impacts` (fixture, Task 5): skipped until Task 5 adds the file.

- [ ] **Step 2: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_press_intervention.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement.** `T = np.linalg.pinv(np.eye(n) - W, rcond=sqrt(eps)) - np.eye(n)`. The rank comes from `np.linalg.matrix_rank(I - W, tol=rcond * largest singular value)`, and the condition number from `np.linalg.cond`. The docstring names the result a linear, long-run screening of direct and indirect effects, not a forecast. It reads as a relative change only when the weights are relative effects. It doesn't list paths, because the series `W + W^2 + ...` diverges when the spectral radius is >= 1, which is common.

- [ ] **Step 4: Run** `~/spikes/sespy-dev-env/bin/pytest tests/test_press_intervention.py tests/test_public_api.py tests/test_dynamics.py tests/test_propagation.py -q`. Expected: all pass, the fixture test skipped.

- [ ] **Step 5: Commit** `feat(dynamics): press_intervention on numeric weights`.

### Task 5: Reference fixture, release notes, version

**Files:**
- Create: `tests/fixtures/press_reference_reco.json` (generated once from PyPath, see Step 1)
- Modify: `tests/test_press_intervention.py` (drop the skip)
- Modify: `CHANGELOG.md` (new `## [1.22.0] — <date>` entry), `pyproject.toml` and `sespy/__init__.py` (1.22.0), `README.md` (install line `@v1.22.0`)

**Interfaces:**
- Consumes: Tasks 1-4.

- [ ] **Step 1: Generate the fixture** with a throwaway script run in the shared PyPath environment (read-only use of PyPath: `/opt/micromamba/envs/shiny/bin/python`). Use Rpath's REco from `~/PyPath/packages/pypath/tests/data/rpath_reference/ecopath`, loaded as `tests/continuous_support.reco_plain()` does. Build the direct matrix the way `pypath.core.analysis.mixed_trophic_impacts` does before its inversion, `D = dcc - fc.T`, and the reference `mixed_trophic_impacts(model)`. Write JSON with:
  - `elements`: id = group name, type "Drivers";
  - `connections`: one per non-zero `D[i, j]`, including the diagonal, with polarity from the sign and `weight = abs`;
  - `detritus_ids`;
  - `reference`: the MTI matrix as a list of lists, in element order; `condition_number`: of `I - D`;
  - `provenance`: one line, "PyPath <version> mixed_trophic_impacts on Rpath REco".

  Keep the script out of both repositories.
- [ ] **Step 2: Test** `test_matches_reference_impacts`: for every element `s`, `press_intervention(isa, s, change=1.0)` rows' `total` equals `reference[s]` within `atol = 1e-13 * condition_number * max|reference|`, except each detritus group's own entry (`s == target`, both detritus), which PyPath sets to 0; say so in the test.
- [ ] **Step 3: Run the full suite** `~/spikes/sespy-dev-env/bin/pytest -q` and `~/spikes/sespy-dev-env/bin/ruff check sespy tests`. Expected: everything that passed on 1.21.1 still passes, plus the new tests; ruff is clean.
- [ ] **Step 4: Write the release notes** in the CHANGELOG's style:
  - Added: `Connection.weight` (schema 10), the Excel magnitude column, `isa_to_weighted_matrix`, `loop_strengths`, `press_intervention`.
  - Unchanged: every existing analysis (option A).
  - Note: files saved by 1.22 are stamped schema 10, so older SESPy builds flag them as newer even when they hold no weights.
- [ ] **Step 5: Commit** `release prep: sespy 1.22.0` (no tag; tagging and the release wait for the user's word).
