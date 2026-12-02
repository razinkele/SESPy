# Food web: trophic levels and keystone species — design

Status: draft for approval (2026-12-02). Library `sespy` 1.22.0 + app `sespy-app` 1.4.0.

## Intent

Part of a marine SES model is an aquatic food web: seagrass, plankton, fish
stocks, predators. Today SESPy treats those elements and links like any other
(one DAPSIWRM type, "Marine Processes & Functioning" (MPF); signed causal
links), so it cannot say **which trophic level each species or group sits at**
or **which ones are keystones** (whose change ripples furthest through the
web). Workshop users and report readers want both answers.

The missing ingredient is *who eats whom*. An SES link says "A influences B";
in a food web influence runs both ways (prey support predators +, predators
reduce prey −), so the feeding direction must be stated, not guessed.

## Goals

1. Users mark which MPF elements form the food web and which links are feeding
   links (who eats whom). SESPy *suggests* likely feeding links; the user
   confirms each one.
2. SESPy computes, for every food-web member: trophic level, Jordán's keystone
   index (with bottom-up / top-down parts), topological importance, and an
   impact score from the existing signed propagation.
3. One new app panel, **Food Web**, holds the marking and the results (table,
   CSV, a chart layered by trophic level). The exported report gains a Food
   Web section when the model has one.
4. The marks are saved in the model file and survive save/load.

## Non-goals (this version)

- Biomass / abundance fields and Libralato keystoneness (planned next step).
- Importing a diet matrix (Ecopath or similar).
- Editing the marks in Edit Data, or laying the CLD out by trophic level (the
  saved flags make both possible later).
- Embedding the Food Web panel in MosaicSES.
- R parity: the R toolbox has no food-web feature; this is a SESPy extension.

## Anti-goals

- **Silent inference.** A link is never treated as feeding unless the user
  marked it (accepting a suggestion counts as marking). Wrong trophic levels
  that nobody chose are worse than none.
- Changing any existing analysis or any score of a model without food-web
  marks. A model with no marks loads, saves and analyses exactly as before.

## Constraints

- Library first, app second: the app pins the library tag (`sespy[...] @ ...@vX.Y.Z`).
  Library CI must stay green (it was repaired in 1.21.1).
- New user-visible strings need translation keys, which live in the library
  (`sespy/translations/`), in all the app's languages.
- Save format: `PROJECT_SCHEMA_VERSION` is 9. New fields follow the existing
  pattern of optional keyword-only fields (as `indicator`, `data_source`).
  Files without the new fields load as "no food web"; the schema-floor tests
  (`tests/test_schema_v7.py` style) must be updated.
- The existing `signed_propagation(isa, source, ...)` engine is reused, not
  copied.
- MosaicSES shares the deployed library and reads project files: run its
  test suite against `sespy` 1.22.0 before deploying.
- Deploy: a new library tree beside the app tree, as for 1.3.3
  (`DEPLOY_LIBRARY_ROOT` on the command line until `config.env` is updated).

## Approaches considered

**Where the feeding information comes from**

1. Inferred from existing links (a "+ one way, − the other" pair among MPF
   elements read as prey → predator). Nothing to enter, but it cannot tell
   feeding from competition or habitat links, so levels can be silently wrong.
2. **User-marked (chosen)**: members and feeding links are tagged by the user;
   the inference in 1 only *proposes* links for confirmation. Exact and
   visible; small extra entry.
3. A separate diet matrix: most rigorous, but a second dataset most workshop
   models will not have.

**Keystone measures**

1. **Structure only: Jordán's keystone index K and topological importance TI
   (chosen).** Needs only the feeding links; well cited; easy to explain.
2. **Impact from signed propagation (chosen).** Reuses the existing engine on
   the food-web links; close in spirit to Ecopath's mixed trophic impact.
3. Libralato keystoneness (impact × low biomass): the classic definition, but
   needs biomass, which models lack. Deferred to the next version.

**Where it lives in the app**

1. **A new Food Web analysis panel doing marking and results (chosen).**
   Self-contained; the editor and the MosaicSES embedding contract are untouched.
2. Marking columns in Edit Data plus a results panel: integrated, but Edit Data
   is dense and embedded in MosaicSES.
3. Extra columns in Network Metrics: least UI, but marking must live somewhere
   and results would be buried among general measures.

## Design (decided)

### Data model (library, `sespy/data_structure.py`)

- `Element.food_web: bool = False` (keyword-only). Only MPF elements can be
  members; the panel offers only MPF elements, and the analysis ignores the
  flag on other types.
- `Connection.feeding: str = ""` (keyword-only), one of:
  - `""`: not a feeding link;
  - `"target_eats_source"`: the target feeds on the source (typical for a "+"
    prey → predator link);
  - `"source_eats_target"`: the source feeds on the target (typical for a "−"
    predator → prey link).
  The value states the feeding direction independently of the link's own
  direction and sign, so both a "+" and a "−" link between the same pair can
  carry it; the analysis de-duplicates to one (prey, predator) pair.
- A feeding mark counts only when both ends are food-web members.
- Save format → `PROJECT_SCHEMA_VERSION = 10`, with `SCHEMA_MIN_READER[10]`
  = 1.22.0. Defaults are omitted on save (as the other optional fields), and
  older files load with defaults. *Builder-check call:* a file is written as
  schema 10 / `min_sespy_version` 1.22.0 **only when it carries a food-web
  field**; an unmarked model is written exactly as today (schema 9, its
  current stamp). Reason: a 1.3.x reader warns on any `schema_version` above 9
  (not only on the stamp) and silently drops unknown element and connection
  keys, so unmarked files must not look newer, while marked files must, so
  that an old app warns before a re-save loses the marks. `to_dict` and
  `_min_reader_stamp` change accordingly, with tests for both shapes.
  *Erratum (implementation):* an unmarked model is written with schema 9 and
  that schema's floor stamp (1.16.0), so a model whose marks were cleared stops
  looking newer.

### Analysis (library, new module `sespy/food_web.py`)

Input: an `IsaData`. Build the food web: members = MPF elements with
`food_web=True`; a directed feeding graph with an edge prey → predator for
every distinct marked pair.

- **Who is in the web**: a member with no counted feeding link at all is not
  placed (level "—", note "no feeding links marked"); a member with predators
  but no prey is basal at level 1 and labelled "basal (no prey marked)", so a
  predator whose prey links were forgotten shows up instead of silently
  passing as a producer (*advisor call*). Unticking a member keeps the feeding
  marks on its connections but stops counting them; re-ticking restores them.
- **Trophic level** (prey-averaged, Levine 1980): basal members (no prey,
  e.g. phytoplankton, seagrass, detritus) have level 1; every other member has
  1 + the weighted mean of its prey's levels. Diet weights from the feeding
  link's `strength`: weak 1, medium 2, strong 3, normalised per predator (with
  every link at the default "medium" this is the plain average). Solve the
  linear system TL = 1 + W·TL so loops (cannibalism, mutual predation) are
  handled; a member with no feeding path down to a basal member gets no level
  (shown as "—" with a note). If there are two marks for one pair, use the
  stronger strength.
- **Keystone index K** (Jordán, Takács-Sánta & Molnár 1999, *Oikos* 86:453):
  the bottom-up part K_bu (via the predators a species feeds) and the top-down
  part K_td (via its prey), each summing direct and indirect effects along the
  feeding graph; K = K_bu + K_td; also report K_dir and K_indir. Defined on an
  acyclic web: if the feeding graph has cycles, compute K on the graph with
  cycle-closing edges removed in a deterministic order and say so in a note.
- **Topological importance TI³** (Jordán, Liu & van Veen 2003, *Community
  Ecology* 4:79): effects spread over the undirected feeding graph for up to 3
  steps, each step dividing a node's effect equally among its neighbours;
  TI³ = mean of the 1-, 2- and 3-step effect sums.
- **Impact**: `signed_propagation` run from each member on a derived
  *trophic interaction graph*, not on the SES links themselves (*builder-check
  call*): every counted (prey, predator) pair gives two edges, prey → predator
  "+" and predator → prey "−", both with the pair's strength. So Impact
  depends on the food web, not on which of the two SES links the user
  happened to mark. Engine settings: `signed_propagation`'s own defaults
  (n_steps 8, n_tokens 1000, decay 0.8, stop_prob 0.15, weighted, seed 0),
  so the panel and the report always agree (*builder-check call*; no app
  preset is involved). Impact = the expected number of other members reached
  (the sum of their reach probabilities); the table also gives the share of
  reached members with a negative net sign. Cost: one run per member; 25
  runs on a 92-link web took 0.06 s locally, so the panel and the report
  compute it inline (a builder may move it to a background task if a real
  web is much larger).
  *Erratum (implementation):* contributions to the same directed edge combine by net signed weight; a zero net drops the edge.
- **Suggestions**: for every pair of MPF elements (members or not) linked both
  ways with opposite signs, suggest a feeding mark where the source of the "−"
  link eats the source of the "+" link. Pairs already marked, or linked only
  one way, are not suggested. Accepting marks the "+" link
  `target_eats_source` (the result is the same either way, since Impact uses
  the derived graph). The shipped sample models have no MPF-to-MPF links, so
  suggestions find nothing there; tests and the e2e use their own small
  food-web fixture.
- Public API: `food_web_summary(isa) -> dict` (rows per member with id, label,
  level, K, K_bu, K_td, K_dir, K_indir, TI3, impact, negative share, plus
  notes) and `suggest_feeding_links(isa) -> list[...]`. Pure functions; no app
  imports.

### App panel (sespy-app, new module `analysis_food_web.py`)

A new nav panel **Food Web** (beside Intervention under the analysis stage),
three parts:

1. **Members**: checkboxes for the model's MPF elements, labelled
   "id · label" (the panel convention), with "Select all MPF" / "Clear".
2. **Feeding links**: a row per connection between two members, with a
   select "— / {target} eats {source} / {source} eats {target}". A banner
   shows the suggestions ("N likely feeding links found") with Accept all and
   per-row accept; accepting only sets the select, the user can change it.
   **Accepting a suggestion also ticks both species as members** (decided on
   the advisor's recommendation); "Accept all" first lists the species it will
   add, and a note names the species just added.
3. **Results**: the summary table (sortable; the top K and top impact rows
   highlighted), a CSV download (same formula guard and CRLF terminator as the
   propagation CSV), and a chart with members placed by trophic level (y) and
   spread horizontally, feeding links drawn prey → predator, the keystone
   candidates emphasised.

Edits to members and feeding marks change the project (`project_data`) and
emit the ISA change event (the only model-change signal), so autosave and the
report see them; a side effect is that the Intervention panel's results clear,
as for any model edit. The app has no undo. Results recompute from the saved
marks. Empty states: no MPF elements; no
members; members but no feeding links ("mark at least one feeding link").

### Report

When the model has at least one counted feeding link, the HTML/PDF/Word
report gets a "Food web" section: the summary table, with one line on how
levels and K are defined. Otherwise no section (reports of existing models
are unchanged). *Builder-check call:* the renderers live in the library
(`sespy/report.py`), so the section ships in **library 1.22.0**, and it is a
table only: `report.py` draws no charts today, and embedding one in
HTML/PDF/Word is out of scope; the layered chart stays in the panel.

### Releases

- `sespy` 1.22.0: data fields, schema 10, `food_web.py`, the report section,
  translation keys, tests.
- `sespy-app` 1.4.0: pin 1.22.0, the panel, MANUAL section, tests (unit + an
  e2e that marks a small web and reads the table).

## Left to the builder

- The exact K and TI formulas, checked against the papers' worked examples
  (a published example web as a golden test).
- The chart library and layout details (follow the existing matplotlib
  charts in the Intervention panel).
- Translation strings and their placement in `sespy/translations/`.
- The cycle-breaking order for K, as long as it is deterministic and noted.
- Test structure, following the existing library and app test patterns.
