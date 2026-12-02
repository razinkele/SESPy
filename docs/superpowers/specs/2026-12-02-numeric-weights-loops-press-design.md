# Numeric connection weights, loop strengths and press interventions: design

Date: 2026-12-02. Status: draft for the user's approval.

## Intent

Let a SESPy model carry a measured link strength, and add two analyses that use it:

1. **Loop strengths**: every feedback loop up to a short length, ranked by its real signed gain, with
   a test of whether longer loops could matter.
2. **Press intervention**: the net long-run effect on every element of pushing one element (a fleet's
   effort, a management measure, a species) up or down by a small fraction, the use case being
   fishery management.

The first user is PyPath (Ecopath with Ecosim in Python). Its `pypath-ewe` package will turn a
balanced food web into an `IsaData` with numeric weights and call these functions; that link and
a PyPath app page are a second, later project. The functions are written for any SES model whose
links are quantified, not for food webs only.

## The user's decisions

- Numeric weights live in SESPy (not reimplemented in PyPath).
- Option A: only the **new** functions use the weight. Every existing analysis (loop gain, loop
  dominance, dynamics, influence/dependence, centrality, propagation, R parity) keeps using
  strength classes, so no existing result changes, weighted model or not.
- Intervention analysis: the press intervention (the advisor's selection, for fishery management).

## Evidence behind the design (PyPath prototypes, 2026-12-02)

On three shipped Ecopath models and Rpath's REco (three fleets), with the direct impact matrix
`D[i, j] = DC[i, j] - FC[j, i]` (the matrix PyPath's mixed trophic impacts invert):

- `(I - D)^+ - I` with numpy's pseudo-inverse (`rcond = sqrt(machine eps)`, MASS::ginv's tolerance)
  equals PyPath's mixed trophic impacts exactly (detritus' own impact set to 0 there).
- The spectral radius of `D` is 1.13-1.49 and of `|D|` 1.46-1.69 on every model: the path series
  `D + D^2 + ...` diverges, and the total |gain| of loops of length k (bounded above by
  `trace(|D|^k) / k`, equal at k = 2 and 3) does not shrink with k. Only loops of 2 and 3 elements
  can be listed completely and meaningfully; a longer cap is arbitrary.
- Every 3-element food-web loop is a feeding triangle (omnivory, intraguild predation) and appears
  in both directions with opposite signs.
- Fleet effort +10 % for 20 years in Ecosim against the fleet's press row: sign agreement 0.55-1.00
  of the responding groups, rank correlation 0.52-0.93. The press is a screening tool, not a
  substitute for a dynamic simulation.

## Goals

### 1. `Connection.weight`

- `weight: float | None = field(default=None, kw_only=True)`: a non-negative magnitude; the sign
  stays in `polarity`. `None` = not quantified.
- Saved only when set, like `description` (v7). `PROJECT_SCHEMA_VERSION` 9 -> 10; a v9 file loads
  unchanged; a v10 file without weights is byte-identical in its connections to v9 output.
  Follow the existing schema mechanics (`SCHEMA_MIN_READER`, upgrade-on-load) exactly as the v7
  description change did.
- Validation (`persistent_storage.validate_project_payload`): a weight must be a finite number
  >= 0; anything else fails the load with a message naming the connection, like the description
  check.
- Excel import: an optional weight column (header matching rules as the existing columns; the
  builder picks the accepted header names and documents them). Absent column: no weights.
- `weight` and `strength` are independent: nothing derives one from the other. A connection with a
  weight but no strength keeps the default "medium", and the class-based analyses see that (option
  A). Callers that want classes set them themselves; PyPath will set them by tertiles of the
  weights, the user's earlier choice. The `weight` docstring says this. (My call, after the builder
  check.)
- Every other reader of `Connection` (JSON, .qsem import, reports, copies, `dataclasses.replace`
  call sites, consensus/rating recomputation) must carry the field through or ignore it without
  dropping it on a round trip. The builder lists the call sites in the plan.

### 2. `network.loop_strengths(isa, *, max_length=3)`

- Requires every connection to have a weight. A network with none or only some weighted raises
  `ValueError` saying which connections lack one (no silent fallback to classes: a fishery model
  mixing weighted food-web links with unweighted social links would otherwise lose the food-web
  weights without notice).
- Signed weight of a link = weight with the polarity's sign. Parallel connections between the same
  pair are summed (as `isa_to_numeric_matrix` sums them). Self-connections are one-element loops,
  reported in their own group.
- Enumerates **all** simple cycles up to `max_length` (no count cap; `max_length` is limited to a
  small number, default 3, upper limit set by the builder from timings on a 45-node model).
- Groups the two directions of a cycle over the same element set: one row per element set with the
  gain each way, the net, and the members. A cycle with no reverse gets an empty reverse.
- Returns rows sorted by |net| (or by the larger |gain|, the builder's call, documented), plus a
  `diagnostics` block: spectral radius of the |signed| matrix and `trace(|W|^k)/k` for
  k = 2..max_length+3, and a plain flag `longer_loops_bounded` (spectral radius < 1). The flag is
  what lets a caller say "loops longer than max_length may carry as much gain".

### 3. `dynamics.press_intervention(isa, source, *, change=0.1)`

- Requires full weights, same rule and error as above.
- Signed matrix `W[i, j]` (row = source, column = target), self-connections on the diagonal.
- Total effects `T = pinv(I - W, rcond=sqrt(eps)) - I` (MASS::ginv's tolerance, which reproduces
  EwE's and Rpath's mixed trophic impacts). Returns, for every other element: direct effect
  `W[source, j]`, total effect `T[source, j]`, indirect = total - direct, the `scaled_effect`
  `change * T[source, j]`, and the sign. The scaled effect reads as an expected **relative** change
  only when the weights are relative effects (a fractional change in the target per fractional
  change in the source, as Ecopath's diet and catch fractions are); the docstring says so and names
  it a linear, long-run approximation. The field keeps the neutral name for every model.
  (My call, after the builder check.)
- `source` may be one element id or a dict `{id: change}` for a combined measure (several fleets'
  efforts at once); the result is the linear sum. Every element is listed, the sources included
  (one fleet's effect on another is a result), with a column marking which rows are sources.
  (My call, after the builder check.)
- No path listing: the path series diverges on the networks this is meant for (evidence above).
  The docstring says why.
- A `diagnostics` block: spectral radius of `W`, the condition number of `I - W`, and whether the
  pseudo-inverse dropped singular values (then the result is a least-squares estimate; say so).

## Non-goals

- No change to any existing function's inputs, outputs or behaviour (option A).
- No path decomposition, no loops longer than the short limit, no dynamic simulation.
- No food-web-specific code or vocabulary in SESPy (no trophic levels, fleets, biomass); PyPath
  does the translation.
- No app (Shiny) UI in this project; the library only. App panels can follow as their own design.

## Anti-goals

- Any existing test, R-parity result or saved-file round trip changing.
- A weighted-and-unweighted mix silently analysed.
- Presenting the press as a forecast; it is a linear screening of direct and indirect effects.

## Constraints

- Work in a fresh clone (`~/work/SESPy`, from GitHub `razinkele/SESPy`, at 1.21.1), never in the
  OneDrive copy; never install a development SESPy into the shared live environment
  (`/opt/micromamba/envs/shiny`); use a scratch environment.
- SESPy's own conventions: its test layout, ruff/format settings, CHANGELOG style, version bump
  (1.22.0 for new features), release steps.
- No push, PR, merge or release without the user's word.

## Tests

- Round trip: weights survive save/load (v10); v9 files load; a v10 file without weights matches
  v9 output in its connections; invalid weights fail validation with the connection named; Excel
  import with and without the weight column.
- `loop_strengths`: a hand-built 4-element network whose cycles, both-direction grouping, gains
  and diagnostics are known by hand; the all-or-nothing weight rule; self-connections.
- `press_intervention`: a hand-built network with a known inverse; the combined-source sum; the
  rule; a singular `I - W` reported in diagnostics.
- A fixture of a small real food web (exported once from PyPath as JSON with weights, committed
  under tests) whose press rows equal the reference mixed trophic impacts within 1e-12, so the
  equivalence the PyPath link relies on is pinned in SESPy.
- The whole existing suite unchanged.

## Left to the builder

- Exact return types (TypedDicts like the existing ones), names of diagnostic fields, sort key.
- The Excel header names for the weight column.
- The `max_length` ceiling, from timings.
