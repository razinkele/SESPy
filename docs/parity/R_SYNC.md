# R sync record

SESPy reads a few files from the R MarineSABRES SES Toolbox. The copies under
`tests/parity/` are **test fixtures**: they never ship to the server. Since
SESPy 1.14.0 the 7 R templates also ship, as SESPy projects converted from
those fixtures (`sespy/templates/marinesabres/`). This page is the human
record of which R release they come from. The machine-readable pin is
[`tests/parity/r_sync.json`](../../tests/parity/r_sync.json), which
`tests/parity/test_r_sync.py` checks; it also checks that this page lists
exactly the same hashes. The sync script
(`python -m scripts.sync_r_templates`) updates the pin, the hashes and the
generated block below together; never edit the block by hand.

## Current pin

<!-- r-sync:begin -->
- **R release:** MarineSABRES_SES_Shiny **v1.37.16**, commit `eb7c33d`.

| File | Hash |
|---|---|
| `sespy/data/r_kb/country_governance_db.json` | `4b66223f001b092ba2879b4e267b2ee62eef6440bb7ed17621f521326dfabc78` |
| `sespy/data/r_kb/manifest.json` | `436d9d6a91054e90b6cbab9824daab18fe0783eb254cb8c26da244aea58e39a5` |
| `sespy/data/r_kb/ses_connection_db.json` | `3c6d7c525fb8164bc87cb68c127d2d8236bff9579bbb304a068317b7635eca43` |
| `sespy/data/r_kb/ses_knowledge_db.json` | `4ca4c3d2023bb571f3015cc6fc95138ac11f43847b58a29b60b7e93f86db3519` |
| `tests/parity/r_fixtures/k1/countries.json.gz` | `660de93d96b5ab88c24319c6fd4a003d712db9ffdc95a1fb1ff8cbef1e393936` |
| `tests/parity/r_fixtures/k1/habitat_specific.json.gz` | `24d0e61aca717cf9b20a9138eff9115bb8822a5393c9e12272e39b946e847ac9` |
| `tests/parity/r_fixtures/k1/lookup.json.gz` | `3196fac8f5455faad221ad84972725b11b843928ad8f7cd986a6264a1221c1d9` |
| `tests/parity/r_fixtures/k1/report.json.gz` | `18321471231260db767cfb16f0b352e71b93ac97b2475e8474bb426c61fe9add` |
| `tests/parity/r_fixtures/k1/suggestions_grid.json.gz` | `c31debb8f25f44b793c1c6e3cd7903b3f1bb5a3b361bc0e0e93005ab07c61b7f` |
| `tests/parity/r_fixtures/k1b/connections.json.gz` | `6b6d39368803f3f40e87b06549b3b577ad9553d51b7b7ca6ac64197d8ae44ea8` |
| `tests/parity/r_fixtures/k1b/lookup.json.gz` | `a0ef4f410ee2616ece5b73ff3b6d0ca4b6f0dbd0e5a95e12cb9ff2d103d3a8fa` |
| `tests/parity/r_fixtures/k1b/polarity.json.gz` | `ba382f9543b5278a726ed91a9a5206b7ffab101e46beffff38bbf393067ab8c4` |
| `tests/parity/r_rules/dapsiwrm_connection_rules.R` | `7a38d0e0c26ab315450b52aa43db1259271cbd21b5ccbb36425a98e4d2dcb6fe` |
| `tests/parity/r_source/ai_isa_knowledge_base.R` | `32c782fd1cbc3720f7bd3924ad6454aee0247328a811bd231f163693acc04c9d` |
| `tests/parity/r_source/connection_generator.R` | `727f86aa3f3112bbfc1c80a55db06eba9f86b06d8bf8683e2d4cf971841d0c73` |
| `tests/parity/r_source/constants.R` | `b47b8fd88734bc25c3026196b15cde8c2b787d8e17ede69a5c344f588eaa18fa` |
| `tests/parity/r_source/country_governance_loader.R` | `f30965e866d8193d1a79ef0857f252dfa98433c5a2b43ece1eb05ad475173bea` |
| `tests/parity/r_source/kb_report_helpers.R` | `45d7b069eb05789bb636cc8d002ae282474e57777e17824d8081aec827aa1848` |
| `tests/parity/r_source/polarity_evidence.R` | `3d95216a630487dab100b43b76bf47eadb118cbf4ec27261e50907cf057e9158` |
| `tests/parity/r_source/report_generation.R` | `d0a08a8db79b2bcbd97ef0c92994952583be1d5e100dafdc7891def573329631` |
| `tests/parity/r_source/response_measures_schema.R` | `ac3de5f9dbfb87d9451ae6cc3c8a0e3e12594c10a7253def09565e55ce34c9b7` |
| `tests/parity/r_source/ses_connection_knowledge_base.R` | `3ba77ae69380866bfbc84df0a5e60e8f02c35ad839b0dd0ea2766a7c4c64bc69` |
| `tests/parity/r_source/ses_knowledge_db_loader.R` | `d7a1151f40aa8ec0dc14bf4cd229414cbdb38bedf3899e10cd42e58d613f0aa4` |
| `tests/parity/r_source/stakeholder_schema.R` | `489311719ba13863a0ae84934fa4116378736b52c41374d1b957da1354ee1bce` |
| `tests/parity/r_source/template_loader.R` | `c6baf7a49b9b18051766a12ba506bb18cebaa440b7e4512360364663ffc69961` |
| `tests/parity/r_templates/Aquaculture_SES_Template.json` | `d24154498ce843d0f10e2b724340ca63878002e63486132d933ef777d844c946` |
| `tests/parity/r_templates/Caribbean_SES_Template.json` | `7c38efa11232215eea9754c2831e8beaec31eb8d7a90618a16d3834af9bd5961` |
| `tests/parity/r_templates/ClimateChange_SES_Template.json` | `ab8cbaca91842fdc8cf87e46d0b0d20e14d298f38c21379dcaf27c8650f92ae3` |
| `tests/parity/r_templates/Fisheries_SES_Template.json` | `f04c3673afad34f2424e3ebaf3944f9e117dda87efb537960e4c14ef16c04da6` |
| `tests/parity/r_templates/OffshoreWind_SES_Template.json` | `a7657b88a1046d0590e4dcfdea39852cf2a4cdfa7629a2f14564753079c6debf` |
| `tests/parity/r_templates/Pollution_SES_Template.json` | `d3da39cf77605a35c7d3accbdd4b37830753443230f88d22c59e971c60332e56` |
| `tests/parity/r_templates/Tourism_SES_Template.json` | `1c0af86d3737cdb306ccc8eb0107fbe1ac75b41c4fede2dd56dc265c9983662e` |
| `tests/parity/r_translations/indicator_registry.json` | `b8ec68a82ca57afdf160db2c1e7dc479e9b2721d8843555c1ca637efa3bbc4f8` |
| `tests/parity/r_translations/isa_data_entry.json` | `ee821f0d2a3ca4cd6d402fd438d5ad7c7d1fe2b46c7a6f32ca2c9b8a8ae82f2d` |
| `tests/parity/r_translations/report_context.json` | `d5c68f4bee464fc641791701fab52ffa9aab414bf628372134ad5f54248a3646` |
| `tests/parity/r_translations/response_governance.json` | `ff962cd5156fcbd14c33c3b17d74fc1073e99270b00f1aef102982fe2d2fc6a6` |
| `tests/parity/r_translations/response_measures.json` | `f03df1649e8d409982154ca12d58ebd6d8e73fb2df25900505a3037ad5241cae` |
| `tests/parity/r_translations/wp5_governance.json` | `ebeb2c7553879c58f733654525f0c3e570c5fc92889df2b6e2355bd1a3e40276` |
| `tests/parity/r_translations/wp5_scenarios.json` | `5ba25f38cfda9b2bbbcba6b2d0d18594ba8638de34bf38f15caa0998d6af4ef6` |
| `tests/parity/r_translations/wp5_vocabulary.json` | `e4607ea6dadebea817e65aa873e9584d2ae65ec0e119e5d7be7293f48762591a` |

**Accepted sync warnings:** none.
<!-- r-sync:end -->

- **Adopted in:** SESPy 1.16.0 (K1: knowledge-base suggestions, governance
  countries, Regional Context report section, reference-data layer). The
  previous pin, v1.33.0 (`4017feb`), was adopted in SESPy 1.15.0 (P1b);
  before it, v1.31.0 (`4b53b7d`) in SESPy 1.14.0 (P2) and v1.29.0 (`e33faea`)
  in SESPy 1.13.0 (P1a).
- **K1 adds** 2 vendored runtime files (`sespy/data/r_kb/`) and their
  generated manifest, 5 R sources (`tests/parity/r_source/`), the
  `isa_data_entry` and `report_context` translation subsets and 5 K1 fixtures
  (`tests/parity/r_fixtures/k1/`, pinned from disk).
- **K1b adds** two R sources (`ses_connection_knowledge_base.R`,
  `connection_generator.R`, hashed only) and one generated runtime file,
  `sespy/data/r_kb/ses_connection_db.json`. R has no such file: it is generated
  by `scripts/export_r_connection_db.R` from `SES_CONNECTION_DB` and
  `SES_SYNONYM_DB`, read from the repo in both sync modes, hashed into the
  manifest and the pin, and its `r_tag` must equal the pinned tag.
- **Roadmap baseline:** K1 moved it from v1.33.0 (`4017feb`) to v1.35.6
  (`d1a655a`), the release laguna runs (triage below). Before that, P1b
  moved it from v1.31.0 (`4b53b7d`) to v1.33.0 (`4017feb`), then the
  release laguna ran. The 9 files pinned since P2 are
  unchanged between the two tags (`git diff --quiet v1.31.0 v1.33.0 -- <the
  9 paths>` exits 0). P1b adds 9 fixtures: `constants.R`,
  `functions/response_measures_schema.R`, `functions/stakeholder_schema.R`
  (the register and stakeholder ports are tested against them) and 6
  `translations/modules/*.json` files, whose key subsets ship as
  `sespy/translations/modules/*.json` (written by the sync).

The JSON templates are hashed with `sespy.r_sync.sha256_norm` (the parsed
JSON, so key order, CRLF and a BOM do not matter). The `.R` files are hashed
with `sespy.r_sync.sha256_text_norm` (text with CRLF normalised to LF).
`Caribbean_SES_Template_backup.json` is not a fixture.

## Laguna verification (2026-10-17)

The R app deployed on laguna (`/srv/shiny-server/marinesabres`) was
v1.29.0 on 2026-10-17. Its 7 templates and its
`functions/dapsiwrm_connection_rules.R` have the same hashes as the local
checkout, so the pin above matches what users run. This check covered the 8
files P1a pinned; `functions/template_loader.R` (pinned since SESPy 1.14.0)
is pinned from git only and was not checked on laguna. The 9 pinned files
are identical at v1.29.0 and v1.31.0, so a laguna R still at v1.29.0 does
not affect them.

**Re-checked 2026-10-20 (SESPy 1.14.0 release):** laguna's R app had moved
to v1.33.0 (`VERSION` and `DESCRIPTION`). All 9 pinned files, now including
`functions/template_loader.R`, hash identically on laguna and at the
v1.31.0 pin. The checked files were the 7 `data/*_SES_Template.json`, the
connection rules and the template loader, hashed with `sha256_norm` /
`sha256_text_norm`. The pin therefore still matches what laguna users run.

## Adopting a new R release

1. From the SESPy repo root run
   `micromamba run -n shiny python -m scripts.sync_r_templates --r-root <R app dir> --rev vX.Y.Z`
   (`<R app dir>` is `.../SESToolbox/MarineSABRES_SES_Shiny`). It reads the
   inputs with `git show` (it never checks out, switches or stashes in the R
   repo), converts the 7 templates, and rewrites the fixtures,
   `tests/parity/r_sync.json`, the shipped `sespy/templates/marinesabres/`
   files and the generated block above in one go. Off-rule links or type
   mismatches make it fail; after reviewing them, rerun with
   `--accept-warnings` and they are listed in the block.
2. Review the diff (`git diff --stat`, and the `hash ...: old -> new` lines
   the script prints), then triage R's changes since the previous pin into a
   table like the one below: one row per path of
   `git -C <R app dir> diff --name-status <old tag> <new tag>`, each with an
   owner sub-project or "not relevant".
3. Run the gates: `tests/parity/`, `tests/test_r_template_mapper.py`,
   `tests/test_r_template_catalogue.py`, `tests/test_templates.py`, then the
   CI unit command and the full e2e gate. A red `test_r_rules_parity.py`
   means R's rule table changed (`sespy/constants.py::DAPSIWRM_ADJACENCY_RULES`
   must follow); a red `test_r_category_parity.py` means R's
   `.determine_template_category` changed (`sespy/r_template_catalogue.py`
   must follow). Finally `python -m scripts.sync_r_templates --r-root <R app dir> --check`
   must report no drift.

Live drift against laguna (`tests/parity/check_live.py`) is owned by **K1**
in the R-parity roadmap; P1a and P2 read R only through these fixtures and
the sync script.

## K1 spec errata (2026-11-14)

The K1 design (`docs/superpowers/specs/2026-11-09-k1-knowledge-base-parity-design.md`,
rev 6, on branch `docs/k1-design`) is not on the K1 implementation branch, so
its corrections are recorded here. Where they differ, this list and the code
win over the spec.

- **Pin.** Every "v1.34.2" / `edb42fd` in the spec reads **v1.35.6** /
  `d1a655a` (user decision, 2026-11-13: laguna runs 1.35.6). The triage is
  one "v1.33.0 → v1.35.6" table of 103 paths (below), not the 44-path
  v1.33.0 → v1.34.2 list of §4.9. The knowledge base has 1,183 connections
  at v1.35.6, not 1,185 (§1.2); the governance counts (105 countries, 15
  conventions, 11 seas) are unchanged.
- **§4.2 cell counts.** R ignores `main_issue` from v1.35.0, so the issue
  branching is gone. The suggestion grid is 69 choices × 7 categories × 2
  issue sets × 4 country sets = **3,864 cells**, all matching R, not 13,524.
  The suggestion lists and `deduplicate_suggestions(..., protected=)` were
  ported straight from R v1.35.6 (`kbport.py` is reused for the lookup only).
- **F3.** The issue-matching trap is unreachable at R v1.35.6, because R
  v1.35+ ignores `main_issue`. The `issue` source enum is kept.
- **§4.2 / plan Task 6, macaronesia.** SP1's legacy `macaronesia` slug
  resolves like R, so it is not an "unknown slug": with "Open coast" it
  resolves **exact** to `macaronesia_open_coast`; only habitats with no
  macaronesia context (e.g. "Coral reef") fall back `sea_only` to
  `macaronesia_island`. The wizard's own sea list has no macaronesia entry,
  so the three `macaronesia_*` contexts are unreachable from its 69 choices.
- **§4.3, prompt content.** "SP4 prompt content stays the same for the same
  picks" is false. Arctic DK is now "Denmark" (was "Denmark (Greenland)"), so
  the prompt text changes for that pick; the Caribbean "France (overseas)"
  and "Netherlands (overseas)" entries no longer exist (FR and NL are not in
  R's Caribbean list; GP, MF and MQ are), so those picks cannot be repeated.
- **§4.3 chip rule 6, caption.** The caption is R's `tailored_for` text in
  the key's own casing ("tailored for"), then the sea name, then
  " - <ecosystem>" only when an ecosystem is set. The sea name is English
  (`REGIONAL_SEAS[slug]["name"]`; SESPy has no per-sea translations).
- **§4.3, container id.** The chip container's DOM id is
  `wizard-freeform_{target}_container`, built with `resolve_id`.
- **§4.7, checkbox id.** The Regional Context checkbox's DOM id is
  `report-include_regional_context`.
- **§4.8, env override.** `deploy.sh` does not honour an environment
  `DEPLOY_SERVER` / `DEPLOY_DIR` when `deploy/config.env` exists:
  `config.env` is sourced after the environment, so its values win.
- **§4.8.5, rollback.** A rollback runs the **current** `deploy.sh` with
  `DEPLOY_REPO_ROOT` (absolute) pointing at a worktree of the old tag
  (`git worktree add <abs-dir> v1.15.1`, then
  `DEPLOY_REPO_ROOT=<abs-dir> deploy/deploy.sh --rollback`), because the old
  tag's script has no atomic swap. The rollback target is v1.15.1, the
  release live before K1, not v1.15.0.
- **§4.9, prefix rule.** The translation prefix rule does **not** pull in
  `modules.isa.ai_assistant.eu_member_state`; the vendored
  `isa_data_entry.json` subset holds exactly the seven listed keys.
- **§4.9, fixture mode.** The `data/` prefix rule does not cover
  `RUNTIME_INPUTS` in `--from-fixtures` mode.
- **§4.10, MosaicSES version.** The deployed MosaicSES version lives in
  `multises/__init__.py` (`__version__`, the file `deploy/verify_live.py`
  reads); `multises_app/__init__.py` has no version.
- **§9, R_SYNC row reference.** The P14 note belongs to the
  `functions/report_generation.R` row of the v1.31.0 → v1.33.0 table (row
  18), found by content; the line number `R_SYNC.md:227` is stale.

## R changes v1.35.6 → v1.37.16 (triaged 2026-12-17)

`git -C <R app dir> diff --name-status v1.35.6 v1.37.16 -- .`: 197 paths, all
under `MarineSABRES_SES_Shiny/` (prefix omitted). The pin moved from v1.35.6
(`d1a655a`) to v1.37.16 (`eb7c33d`) for evidenced polarity (#41, Task L1). R
1.36.0 = evidenced polarity (a sign only from evidence, the user picks the
rest) and framework rules v1.2; 1.36.1-1.36.3 = CLD and SES Models fixes;
1.37.0-1.37.1 = companion tools (DA Viewer, HG&OG); 1.37.2-1.37.9 = AI
assistant review and Standard Entry feedback fixes, 1.37.5 "Remove this link";
1.37.10-1.37.16 = WP3 tool review fixes (translations, Getting Started,
reports, Boolean stability, intervention comparison, BOT).

**Laguna:** whether laguna runs v1.37.16 is **not verified** (`VERSION` not
read). The pin is v1.37.16 by user decision (D5) either way.

**Pinned inputs that changed** (7 of the pinned R paths, plus the new
`functions/polarity_evidence.R`, now pinned as a k1b source):

| Pinned input | Change v1.35.6 → v1.37.16 | Effect in SESPy |
|---|---|---|
| `functions/dapsiwrm_connection_rules.R` | −128 lines: default-sign helpers removed; `target_polarities` kept (1.36.0) | `tests/parity/test_r_rules_parity.py` green; L8 |
| `functions/template_loader.R` | `%\|\|% "+"` fallback is now a `stop()` (1.36.0) | `test_r_category_parity.py` green; L9 mirrors it |
| `modules/ai_isa/connection_generator.R` | evidenced polarity: only an exact KB match with a source is signed; unsigned rows say "affects" (1.36.0) | k1b fixtures regenerated: 518 connection rows, 338 polarity rows unsigned; strict xfails until L6 |
| `constants.R` | adds `DSS_COMPANION_TOOLS` (1.37.0) | hash only; not ported |
| `functions/report_generation.R` | report introduction; elements section column match (1.37.11-1.37.12) | hash only; outside `kb_report`; k1 `report` fixture unchanged |
| `translations/modules/isa_data_entry.json` | Getting Started, lt and el strings | hash only; none of the 7 vendored keys changed |
| `translations/modules/response_measures.json` | 6 strings (2 lt, 4 el); English unchanged | vendored whole; ships |
| `functions/polarity_evidence.R` (new) | `evidenced_polarity()`, picker helpers (1.36.0) | added to `K1B_R_SOURCES`; sourced by the k1b harness |

The 7 templates, `data/ses_connection_knowledge_base.R` and the K1 knowledge
bases are unchanged, so the 5 k1 fixtures and
`sespy/data/r_kb/ses_connection_db.json` differ only in `r_tag`/`r_commit`,
and the 7 converted templates are byte-identical.

| # | Status | Path | Change | Owner |
|---|---|---|---|---|
| 1 | M | `.claude/skills/deploy/SKILL.md` | deploy skill: docs-only changes need a release | not relevant |
| 2 | M | `CHANGELOG.md` | 1.36.0-1.37.16 entries (source of this triage) | not relevant |
| 3 | M | `CLAUDE.md` | contributor notes follow framework rules v1.2 | not relevant |
| 4 | M | `DAPSIWRM_FRAMEWORK_RULES.md` | rules v1.2 from the expert review of 12 Nov: rules renumbered, "How Polarity Is Assigned" (sign only from evidence), "being implemented" note gone (1.36.0) | L8 (`RuleTarget.rule_id` renumbering, docstrings) |
| 5 | M | `DESCRIPTION` | version 1.37.16 | not relevant |
| 6 | M | `README.md` | grant number corrected to 101058956 (1.37.0) | not relevant |
| 7 | A | `SESModels/Martinique DA/Martinique - most important elements and connections.xlsx` | Martinique DA source workbook for the SES Models library (1.37.2) | not relevant |
| 8 | M | `SESModels/SES_MODELS_ANALYSIS_REPORT.md` | no longer says unsigned rows default to `+` (1.36.0) | not relevant |
| 9 | M | `VERSION` | version 1.37.16 | not relevant |
| 10 | M | `VERSION_INFO.json` | version metadata for 1.37.16 | not relevant |
| 11 | M | `app.R` | Related Marine SABRES tools box (DA Viewer, HG&OG) on the dashboard (1.37.0); empty PIMS pages hidden (1.37.10) | not relevant |
| 12 | M | `config/entry_points.R` | Getting Started answers mapped to AI-assistant suggestions for pre-selection (1.37.11) | not relevant |
| 13 | M | `constants.R` | adds `DSS_COMPANION_TOOLS` (DA Viewer, HG&OG links) (1.37.0). Pinned: hash only; the P1b constants are untouched, not ported | L1 (pin hash only) |
| 14 | A | `data/Martinique - most important elements and connections.xlsx` | copy of the Martinique DA workbook read by `scripts/build_martinique_model.R` (1.37.2) | not relevant |
| 15 | M | `deployment/required_packages.R` | lists shinycssloaders | not relevant |
| 16 | M | `docs/MarineSABRES_User_Manual_EN.html` | "Companion tools" section (1.37.0) | not relevant |
| 17 | M | `docs/MarineSABRES_User_Manual_EN.md` | "Companion tools" section (1.37.0) | not relevant |
| 18 | M | `docs/MarineSABRES_User_Manual_EN.pdf` | PDF regenerated from the HTML manual (1.37.1) | not relevant |
| 19 | M | `docs/MarineSABRES_User_Manual_FR.html` | "Companion tools" section (1.37.0) | not relevant |
| 20 | M | `docs/MarineSABRES_User_Manual_FR.md` | "Companion tools" section (1.37.0) | not relevant |
| 21 | M | `docs/MarineSABRES_User_Manual_FR.pdf` | PDF regenerated from the HTML manual (1.37.1) | not relevant |
| 22 | A | `docs/superpowers/plans/2026-11-17-evidenced-polarity.md` | R's evidenced-polarity implementation plan | #41 (reference only) |
| 23 | A | `docs/superpowers/specs/2026-11-17-evidenced-polarity-design.md` | R's evidenced-polarity design (the source of SESPy's spec) | #41 (reference only) |
| 24 | M | `functions/cld_interaction_helpers.R` | CLD: drag saves every node position; template/project load rebuilds a stale CLD; saved simplification kept; edges never reference a deleted node (1.36.0-1.36.3) | not relevant (SESPy's CLD is a read-only view) |
| 25 | M | `functions/dapsiwrm_connection_rules.R` | -128 lines: the default-sign helpers removed, `target_polarities` kept (1.36.0). Pinned; `test_r_rules_parity.py` stays green | L1 (pinned), L8 |
| 26 | M | `functions/excel_import_helpers.R` | import keeps an explicit file sign (Label start, matrix cell), leaves other rows unsigned for the review; review amendments kept (1.36.0) | L4 (spec L5), A6 |
| 27 | M | `functions/export_functions.R` | data export: the responses component exports the response measures (1.37.10) | not relevant |
| 28 | M | `functions/feedback_reporter.R` | feedback records the current page (1.37.4) | not relevant |
| 29 | M | `functions/impact_assessment_report.R` | unused Word builder removed (1.37.11) | not relevant |
| 30 | M | `functions/isa_form_builders.R` | Standard Entry: loop table shows Goods & Benefits -> Driver with names and delete; Mechanism hints; no rule-default sign seeding (1.36.0, 1.37.4, 1.37.7) | A2 (no default sign in Standard Entry) |
| 31 | M | `functions/matrix_from_linked.R` | Standard Entry sign dialog for new Linked-to links; "Remove this link" unticks the link (1.36.0, 1.37.5); open Linked-to selects refresh (1.37.2) | A2 (sign dialog, Remove this link); the Linked-to workbook import has no counterpart |
| 32 | M | `functions/ml_ensemble.R` | ML suggestions carry only evidenced signs (1.36.0) | not relevant (no ML in SESPy) |
| 33 | M | `functions/ml_feedback_logger.R` | ML feedback log accepts unsigned suggestions (1.36.0) | not relevant (no ML in SESPy) |
| 34 | M | `functions/ml_inference.R` | ML inference returns no sign without evidence (1.36.0) | not relevant (no ML in SESPy) |
| 35 | M | `functions/ml_response_bandit.R` | bandit state kept out of the source tree in tests | not relevant |
| 36 | A | `functions/polarity_evidence.R` | new: `evidenced_polarity()` (exact KB match with a source), `read_polarity_pick`, shared sign picker (1.36.0). Now pinned and sourced by the k1b harness | L1 (pinned), L6, A1 |
| 37 | M | `functions/report_generation.R` | "About this report" paragraph in the Executive Summary (1.37.11); elements section matches a capitalised `Name` column (1.37.12). Pinned: hash only; outside the regional-context lines `kb_report` ports and not in the k1 `report` fixture | L1 (pin hash only) |
| 38 | M | `functions/ses_dynamics.R` | Boolean: connected components counted from the graph, stability sentence from structural connectivity (1.37.13); intervention compared as a lasting measure (1.37.15) | follow-up (not #41): compare `dynamics.laplacian_stability`; SESPy's `press_intervention` is already a press (lasting) screening |
| 39 | M | `functions/standard_entry_excel_import.R` | Standard Entry workbook import: no rule-default signs; unsigned links go to the sign dialog (1.36.0) | not relevant (no Standard Entry workbook import in SESPy) |
| 40 | M | `functions/template_loader.R` | the `%\|\|% "+"` fallback is now a `stop()`: a template connection without a sign is a load error (1.36.0). Pinned | L1 (pinned), L9 (spec L7) |
| 41 | M | `functions/ui_components.R` | companion-tool link helper (1.37.0) | not relevant |
| 42 | M | `functions/ui_sidebar.R` | empty PIMS pages hidden (1.37.10) | not relevant |
| 43 | M | `functions/visnetwork_helpers.R` | sharp PNG export with labels (1.37.4); reverse-named matrix links drawn (1.37.2); neutral verb and unset label for unsigned ghosts (1.36.0) | not relevant (no counterpart) |
| 44 | M | `global.R` | sources `functions/polarity_evidence.R` and `modules/sign_choice_module.R` | not relevant |
| 45 | M | `guidebook/guidebook.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 46 | M | `guidebook/guidebook_de.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 47 | M | `guidebook/guidebook_el.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 48 | M | `guidebook/guidebook_en.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 49 | M | `guidebook/guidebook_es.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 50 | M | `guidebook/guidebook_fr.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 51 | M | `guidebook/guidebook_it.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 52 | M | `guidebook/guidebook_lt.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 53 | M | `guidebook/guidebook_no.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 54 | M | `guidebook/guidebook_pt.Rmd` | "Companion tools" section (1.37.0) | not relevant |
| 55 | M | `modules/ai_isa/action_handlers.R` | Getting Started pre-selection; Save with nothing changed writes nothing (1.37.3, 1.37.11); unsigned ML suggestions | not relevant |
| 56 | M | `modules/ai_isa/connection_generator.R` | -212/+53: `detect_polarity` and `generate_smart_connections` sign only from `evidenced_polarity()`; unsigned rows get the neutral verb "affects" and `polarity_source`; heuristic keyword layers removed (1.36.0). Pinned; feeds the k1b fixtures | L1 (pinned, k1b fixtures), L6 (spec L2) |
| 57 | M | `modules/ai_isa/data_persistence.R` | assistant Save merges into the project; suggestions waiting for review survive a Save; a new list no longer replays the last Approve/Reject (1.37.3-1.37.5); Getting Started record (1.37.11) | A3 (keyed review state: no replayed click); the rest no counterpart |
| 58 | A | `modules/ai_isa/prefill.R` | new: Getting Started pre-selection of suggestions (1.37.11-1.37.12) | not relevant |
| 59 | M | `modules/ai_isa/step_navigation.R` | connection review Back keeps the review; stale approvals cleared when elements change; regenerating keeps approved connections by name (1.37.2, 1.37.6) | A3, A4 |
| 60 | M | `modules/ai_isa/template_handlers.R` | suggesting connections again keeps the approved ones (1.37.6) | A3 |
| 61 | M | `modules/ai_isa_assistant_module.R` | review panel shows approved links as approved (1.37.8); unreachable "Approve all" observer removed (1.37.9); Getting Started pre-selection (1.37.11-1.37.12) | not relevant (spec: 1.37.8 no counterpart; 1.37.9 confirms the per-tab approve-all analogue) |
| 62 | M | `modules/analysis_boolean.R` | Stability card explanation, structural connectivity, Connected Components from the graph (1.37.13) | follow-up (not #41): see `functions/ses_dynamics.R` |
| 63 | M | `modules/analysis_bot.R` | New Project no longer ends the session; ISA series follows the project; hand-added points kept (1.37.16) | not relevant |
| 64 | M | `modules/analysis_intervention.R` | Quick compare as a lasting measure; (i) tips; Run Comparison hint (1.37.14-1.37.15) | not relevant (SESPy's press screening already models a lasting measure) |
| 65 | M | `modules/analysis_leverage.R` | scores added to the stored CLD instead of replacing it (1.36.3); sharp PNG (1.37.4) | not relevant |
| 66 | M | `modules/analysis_loops.R` | sharp PNG export (1.37.4) | not relevant |
| 67 | M | `modules/analysis_metrics.R` | centrality score ranges and shading (1.37.4) | not relevant |
| 68 | M | `modules/analysis_simplify.R` | Restore Original no longer ends the session (1.36.0); plain method explanations; no stray NULL (1.37.4-1.37.5) | not relevant |
| 69 | M | `modules/cld_visualization_module.R` | CLD editor asks for a drawn edge's sign; in-place saves; Edit Mode kept; node positions (1.36.0-1.36.3) | not relevant (SESPy's CLD is read-only) |
| 70 | M | `modules/connection_review_tabbed.R` | review cards require a sign; swap keeps user signs and withdraws approval; a new connection set starts a fresh review; no replayed click; approved links shown as approved (1.36.0-1.37.8) | A3 |
| 71 | M | `modules/create_ses_module.R` | Create SES help tips fully translated (1.37.11) | not relevant |
| 72 | M | `modules/entry_point_module.R` | Getting Started answers saved in the project; plain step labels; several roles fixed; DA Viewer link (1.37.0-1.37.11) | not relevant |
| 73 | M | `modules/export_reports_module.R` | responses export (1.37.10) | not relevant |
| 74 | M | `modules/graphical_ses_creator_module.R` | graphical creator: ghost suggestions carry an evidenced sign or none; accepting an unsigned one asks for it (1.36.0) | not relevant (no graphical creator in SESPy) |
| 75 | M | `modules/graphical_ses_ml_enhancer.R` | ML ghosts carry only evidenced signs; neutral rationale (1.36.0) | not relevant (no counterpart) |
| 76 | M | `modules/graphical_ses_network_builder.R` | no sign hints on unsigned ghosts; picker; export reports unsigned (1.36.0) | not relevant (no counterpart) |
| 77 | M | `modules/import_data_module.R` | import review: sign picker for unsigned rows, Direct import blocked while a row lacks a sign, validation counts unsigned rows, Remove this link, upload drops an open review (1.36.0, 1.37.5) | A6 |
| 78 | M | `modules/isa_data_entry_module.R` | Standard Entry: sign dialog for new links with Remove this link (1.36.0, 1.37.5); Exercise 0 subtitle, Add buttons below, plain instructions, loop table, Exercise 6 order, autosave of every exercise (1.37.2-1.37.9) | A2 (sign dialog); the rest no counterpart |
| 79 | M | `modules/pims_module.R` | DA Viewer link next to the DA selector (1.37.0) | not relevant |
| 80 | M | `modules/prepare_report_module.R` | unused Word report builder removed (1.37.11) | not relevant |
| 81 | M | `modules/ses_models_module.R` | SES Models library loads only signed connections and reports left-out unsigned and unplaceable rows; Martinique model; standard load dialog (1.36.0-1.37.2) | not relevant (no SES Models library in SESPy) |
| 82 | A | `modules/sign_choice_module.R` | new: shared sign dialog (Standard Entry, Import Data) with "Remove this link" per link (1.36.0, 1.37.5) | A1, A2, A5, A6 |
| 83 | M | `modules/template_ses_module.R` | template load rebuilds the CLD (1.36.2); matrix writers refuse a missing sign; unsigned ML suggestions (1.36.0) | not relevant (templates: covered by L9) |
| 84 | M | `modules/wp5_governance_context_module.R` | HG&OG link in the Governance context tab (1.37.0) | not relevant |
| 85 | A | `scripts/build_martinique_model.R` | builds the Martinique DA SES model (1.37.2) | not relevant |
| 86 | M | `server/export_handlers.R` | responses export (1.37.10) | not relevant |
| 87 | M | `server/modals.R` | About box lists the companion tools (1.37.0) | not relevant |
| 88 | M | `tests/shinytest2/test-expert-e2e.R` | R test for the changes above | not relevant |
| 89 | A | `tests/testthat/helper-0-bandit-store.R` | R test for the changes above | not relevant |
| 90 | A | `tests/testthat/helper-kb-stub.R` | KB stub for the polarity tests | not relevant |
| 91 | M | `tests/testthat/helper-stubs.R` | R test for the changes above | not relevant |
| 92 | A | `tests/testthat/test-ai-isa-back-navigation.R` | Back keeps the review; approved kept by name (1.37.2, 1.37.6) | A4 (reference) |
| 93 | A | `tests/testthat/test-ai-isa-prefill.R` | R test for the changes above | not relevant |
| 94 | A | `tests/testthat/test-ai-isa-preserve-imported-matrices.R` | R test for the changes above | not relevant |
| 95 | A | `tests/testthat/test-ai-isa-recovery-no-overwrite.R` | R test for the changes above | not relevant |
| 96 | A | `tests/testthat/test-analysis-bot-project-data.R` | R test for the changes above | not relevant |
| 97 | M | `tests/testthat/test-analysis-modules-batch.R` | R test for the changes above | not relevant |
| 98 | M | `tests/testthat/test-analysis-plot-downloads.R` | R test for the changes above | not relevant |
| 99 | A | `tests/testthat/test-boolean-stability-text.R` | R test for the changes above | not relevant |
| 100 | M | `tests/testthat/test-cld-edge-id.R` | R test for the changes above | not relevant |
| 101 | A | `tests/testthat/test-cld-saved-positions.R` | R test for the changes above | not relevant |
| 102 | M | `tests/testthat/test-cld-to-isa-sync.R` | R test for the changes above | not relevant |
| 103 | A | `tests/testthat/test-connection-review-polarity.R` | review cards require a sign; fresh review per set (1.36.0) | A3 (reference) |
| 104 | M | `tests/testthat/test-connection-review-rerender.R` | no replayed Approve/Reject on a new list (1.37.5) | A3 (reference) |
| 105 | A | `tests/testthat/test-create-ses-help-tips.R` | R test for the changes above | not relevant |
| 106 | M | `tests/testthat/test-dapsiwrm-connection-rules.R` | default-sign helpers gone, `target_polarities` kept (1.36.0) | L8 (reference) |
| 107 | M | `tests/testthat/test-entry-point-module.R` | R test for the changes above | not relevant |
| 108 | A | `tests/testthat/test-entry-point-recommendations.R` | R test for the changes above | not relevant |
| 109 | A | `tests/testthat/test-entry-point-saved-answers.R` | R test for the changes above | not relevant |
| 110 | M | `tests/testthat/test-excel-import-helpers.R` | import keeps file signs, leaves the rest unsigned (1.36.0) | L4 (reference) |
| 111 | M | `tests/testthat/test-feedback-reporter.R` | R test for the changes above | not relevant |
| 112 | M | `tests/testthat/test-graphical-export-isa.R` | R test for the changes above | not relevant |
| 113 | M | `tests/testthat/test-graphical-ses-ai-creation.R` | R test for the changes above | not relevant |
| 114 | M | `tests/testthat/test-i18n-duplicate-keys.R` | R test for the changes above | not relevant |
| 115 | M | `tests/testthat/test-i18n-enforcement.R` | R test for the changes above | not relevant |
| 116 | M | `tests/testthat/test-import-data-se-format.R` | R test for the changes above | not relevant |
| 117 | A | `tests/testthat/test-intervention-hints.R` | R test for the changes above | not relevant |
| 118 | A | `tests/testthat/test-intervention-press.R` | R test for the changes above | not relevant |
| 119 | A | `tests/testthat/test-isa-add-button-position.R` | R test for the changes above | not relevant |
| 120 | M | `tests/testthat/test-isa-batch1-remainder.R` | R test for the changes above | not relevant |
| 121 | A | `tests/testthat/test-isa-emptied-category.R` | R test for the changes above | not relevant |
| 122 | A | `tests/testthat/test-isa-ex0-subtitle.R` | R test for the changes above | not relevant |
| 123 | M | `tests/testthat/test-isa-import-handler.R` | R test for the changes above | not relevant |
| 124 | A | `tests/testthat/test-isa-loop-connections-table.R` | R test for the changes above | not relevant |
| 125 | A | `tests/testthat/test-isa-mechanism-hint.R` | R test for the changes above | not relevant |
| 126 | A | `tests/testthat/test-isa-plain-instructions.R` | R test for the changes above | not relevant |
| 127 | M | `tests/testthat/test-isa-responses-entry.R` | R test for the changes above | not relevant |
| 128 | M | `tests/testthat/test-isa-responses-matrices.R` | R test for the changes above | not relevant |
| 129 | M | `tests/testthat/test-json-matrix-roundtrip.R` | R test for the changes above | not relevant |
| 130 | M | `tests/testthat/test-kb-report-helpers.R` | R test for the changes above | not relevant |
| 131 | A | `tests/testthat/test-leverage-keeps-cld.R` | R test for the changes above | not relevant |
| 132 | M | `tests/testthat/test-linked-by-name.R` | R test for the changes above | not relevant |
| 133 | A | `tests/testthat/test-linked-choice-refresh.R` | R test for the changes above | not relevant |
| 134 | M | `tests/testthat/test-load-roundtrip-integrity.R` | R test for the changes above | not relevant |
| 135 | M | `tests/testthat/test-matrix-alignment-on-load.R` | R test for the changes above | not relevant |
| 136 | M | `tests/testthat/test-matrix-from-linked.R` | R test for the changes above | not relevant |
| 137 | A | `tests/testthat/test-metric-and-simplify-help.R` | R test for the changes above | not relevant |
| 138 | A | `tests/testthat/test-network-png-export.R` | R test for the changes above | not relevant |
| 139 | M | `tests/testthat/test-next-steps-and-finish-hint.R` | R test for the changes above | not relevant |
| 140 | M | `tests/testthat/test-pims-stakeholder-module.R` | R test for the changes above | not relevant |
| 141 | A | `tests/testthat/test-polarity-ai-suggestions.R` | suggestions signed only from evidence; neutral rationale (1.36.0) | L6 (reference) |
| 142 | A | `tests/testthat/test-polarity-cld.R` | R test for the changes above | not relevant |
| 143 | A | `tests/testthat/test-polarity-evidence.R` | `evidenced_polarity` and the picker helpers (1.36.0) | L6, A1 (reference) |
| 144 | A | `tests/testthat/test-polarity-graphical.R` | R test for the changes above | not relevant |
| 145 | A | `tests/testthat/test-polarity-import.R` | import signs and the review (1.36.0) | L4, A6 (reference) |
| 146 | A | `tests/testthat/test-polarity-persistence.R` | persistence refuses a missing sign (1.36.0) | L2 (reference) |
| 147 | A | `tests/testthat/test-polarity-ses-models.R` | R test for the changes above | not relevant |
| 148 | A | `tests/testthat/test-polarity-standard-entry.R` | Standard Entry sign dialog (1.36.0) | A2 (reference) |
| 149 | M | `tests/testthat/test-prepare-report-module.R` | R test for the changes above | not relevant |
| 150 | M | `tests/testthat/test-recover-isa-data.R` | R test for the changes above | not relevant |
| 151 | A | `tests/testthat/test-related-tools-links.R` | R test for the changes above | not relevant |
| 152 | M | `tests/testthat/test-report-sections.R` | R test for the changes above | not relevant |
| 153 | M | `tests/testthat/test-response-module.R` | R test for the changes above | not relevant |
| 154 | A | `tests/testthat/test-responses-export.R` | R test for the changes above | not relevant |
| 155 | A | `tests/testthat/test-review-panel-seed.R` | R test for the changes above | not relevant |
| 156 | A | `tests/testthat/test-ses-models-confirm-dialog.R` | R test for the changes above | not relevant |
| 157 | A | `tests/testthat/test-shownotification-types.R` | R test for the changes above | not relevant |
| 158 | A | `tests/testthat/test-sign-dialog-remove-link.R` | "Remove this link" (1.37.5) | A1, A5, A6 (reference) |
| 159 | A | `tests/testthat/test-simplify-no-null-print.R` | R test for the changes above | not relevant |
| 160 | M | `tests/testthat/test-stable-element-ids.R` | R test for the changes above | not relevant |
| 161 | A | `tests/testthat/test-standard-entry-autosave.R` | R test for the changes above | not relevant |
| 162 | A | `tests/testthat/test-template-polarity-coverage.R` | every shipped template link is signed (1.36.0) | L9 (reference) |
| 163 | M | `tests/testthat/test-template-ses-module.R` | R test for the changes above | not relevant |
| 164 | M | `tests/testthat/test-transition-rules-alignment.R` | rules table alignment after the helper removal (1.36.0) | L8 (reference) |
| 165 | M | `tests/testthat/test-ui-choice-translations.R` | R test for the changes above | not relevant |
| 166 | M | `tests/testthat/test-visnetwork-helpers.R` | R test for the changes above | not relevant |
| 167 | M | `translations/common/labels.json` | polarity picker, "Remove this link", neutral verb, unsigned-row warnings; lt "Veiksniai" (1.36.0-1.37.10) | L10 (verbatim R keys) |
| 168 | M | `translations/common/messages.json` | Save-nothing-changed message; Greek fixes (1.37.3, 1.37.10) | not relevant |
| 169 | M | `translations/modules/analysis_boolean.json` | Stability explanation strings (1.37.13) | not relevant |
| 170 | M | `translations/modules/analysis_bot.json` | Greek fixes (1.37.10) | not relevant |
| 171 | M | `translations/modules/analysis_intervention.json` | lasting-measure and (i) tip strings (1.37.14-1.37.15) | not relevant |
| 172 | M | `translations/modules/analysis_leverage.json` | lt "Veiksniai" (1.37.10) | not relevant |
| 173 | M | `translations/modules/analysis_simplify.json` | simplification explanations (1.37.4); lt fix | not relevant |
| 174 | M | `translations/modules/analysis_tools.json` | centrality ranges (1.37.4); lt and Greek fixes | not relevant |
| 175 | M | `translations/modules/cld_visualization.json` | lt and Greek fixes | not relevant |
| 176 | M | `translations/modules/connection_review.json` | lt "Veiksniai" (1.37.10) | not relevant |
| 177 | M | `translations/modules/entry_point.json` | plain Getting Started step labels; lt and Greek fixes (1.37.10) | not relevant |
| 178 | M | `translations/modules/import_data.json` | lt "Veiksniai" (1.37.10) | not relevant |
| 179 | M | `translations/modules/isa_data_entry.json` | pre-selection strings, plain step labels, lt and Greek fixes (1.37.10-1.37.11). Pinned: hash only; none of the 7 vendored keys changed | L1 (pin hash only) |
| 180 | M | `translations/modules/pims_stakeholder.json` | stakeholder drop-downs show their own labels; Greek fixes (1.37.10) | not relevant |
| 181 | M | `translations/modules/response_measures.json` | 6 strings: 2 lt ("Veiksniai") and 4 el (half-English) translations; English unchanged (1.37.10). Vendored whole: they ship in SESPy | L1 (vendored) |
| 182 | M | `translations/modules/scenario_builder.json` | lt and Greek fixes | not relevant |
| 183 | M | `translations/modules/ses_creation.json` | Create SES help tips; Greek fixes (1.37.11) | not relevant |
| 184 | M | `translations/modules/ses_models.json` | unplaceable-row warning; Greek fixes (1.36.3) | not relevant |
| 185 | M | `translations/ui/dashboard.json` | Related tools box strings; lt fix (1.37.0) | not relevant |
| 186 | M | `www/ISA_User_Guide_de.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 187 | M | `www/ISA_User_Guide_el.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 188 | M | `www/ISA_User_Guide_en.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 189 | M | `www/ISA_User_Guide_es.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 190 | M | `www/ISA_User_Guide_fr.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 191 | M | `www/ISA_User_Guide_it.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 192 | M | `www/ISA_User_Guide_lt.md` | lt "Veiksniai"; Exercise 6 direction (1.37.9-1.37.10) | not relevant |
| 193 | M | `www/ISA_User_Guide_no.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 194 | M | `www/ISA_User_Guide_pt.md` | Exercise 6 described as Goods & Benefits -> Drivers (1.37.9) | not relevant |
| 195 | M | `www/MarineSABRES_Complete_User_Guide.md` | Exercise 6 links Goods & Benefits -> Drivers; PIMS lists four pages (1.37.9-1.37.10) | not relevant |
| 196 | M | `www/custom.css` | sign picker prompt hidden while a sign is active (1.36.0) | A1 (reference) |
| 197 | M | `www/user_guide.html` | same as the complete user guide (1.37.9-1.37.10) | not relevant |

## R changes v1.33.0 → v1.35.6 (triaged 2026-11-13)

`git -C <R app dir> diff --name-status v1.33.0 v1.35.6 -- .`: 103 paths, all
under `MarineSABRES_SES_Shiny/` (prefix omitted). The pin moved from v1.33.0
(`4017feb`) to v1.35.6 (`d1a655a`) for K1 (knowledge-base parity). R 1.34.0 =
translation fixes (German capitalisation, hardcoded choices, Getting Started
options); 1.34.1 = connection review and PIMS case studies; 1.34.2 = template
review fix; 1.35.0 = static UI built per language (`usei18n()` calls removed
from every module); 1.35.1 = clickable progress strip, deploy routine; 1.35.2 =
fairer AI suggestions (knowledge-base lists and deduplication), dead next-step
cards; 1.35.3-1.35.4 = expert DAPSI(W)R(M) category rulings applied to the
knowledge base (1183 connections), glossary and explanations; 1.35.5 = card
contrast and loop chart axes; 1.35.6 = PowerPoint report graphs and loop
counts. The 7 templates and `functions/dapsiwrm_connection_rules.R` /
`functions/template_loader.R` are unchanged at these tags, so the sync's
template warnings are as before (none). Of the files pinned since P1b only
`constants.R` (row 15) and `translations/modules/isa_data_entry.json` (row 94)
changed; the other pinned files are identical. K1 vendors
`data/ses_knowledge_db.json` (row 16) and, from the same pin,
`modules/ai_isa_knowledge_base.R` (row 23). Known K1 difference, not ported in
K1: R renamed AI-assistant step 3 from "Main Issue" to "Focus Topics" (row 94).

| # | Status | Path | Change | Owner |
|---|---|---|---|---|
| 1 | M | `.claude/skills/deploy/SKILL.md` | deploy skill rewritten around the checked deploy routine `deployment/deploy-and-verify.sh` (1.35.1) | not relevant |
| 2 | M | `.claude/skills/new-module/SKILL.md` | module-creation skill no longer tells authors to call `usei18n()` (1.35.0) | not relevant |
| 3 | M | `.gitattributes` | `deployment/deploy-and-verify.sh` kept LF on checkout (bash breaks on CRLF) | not relevant |
| 4 | M | `.github/copilot-instructions.md` | contributor rule: module UI functions must not call `usei18n()` (1.35.0) | not relevant |
| 5 | M | `CHANGELOG.md` | 1.34.0-1.35.6 entries (source of this triage) | not relevant |
| 6 | M | `CLAUDE.md` | contributor rule: no `usei18n()` in module UI, `app.R` includes it once (1.35.0) | not relevant |
| 7 | M | `CONTRIBUTING.md` | same `usei18n()` rule; i18n guidance trimmed | not relevant |
| 8 | M | `DAPSIWRM_FRAMEWORK_RULES.md` | "Classification Rulings" section records the marine-science expert's category rulings (climate change, hypoxia, erosion are Pressures; policies are Responses; monitoring is not a measure) (1.35.3-1.35.4) | K1 (reference for the vendored knowledge base) |
| 9 | M | `DESCRIPTION` | version 1.35.6 | not relevant |
| 10 | M | `Documents/MODULE_SIGNATURE_STANDARD.md` | template example drops the `usei18n()` line | not relevant |
| 11 | M | `VERSION` | version 1.35.6 | not relevant |
| 12 | M | `VERSION_INFO.json` | version metadata for 1.35.6 | not relevant |
| 13 | M | `WORKFLOW.md` | workflow example drops the `usei18n()` line | not relevant |
| 14 | M | `app.R` | `ui` becomes `build_app_ui()`, built once per language; skip link and main-content label translated; glossary box added to the dashboard (1.35.0, 1.35.3) | not relevant |
| 15 | M | `constants.R` | adds `DA_CASE_STUDIES`, `DA_SITE_GROUPED_CHOICES` and `DA_SITE_CHOICES` (case studies grouped under each demonstration area; stored values keep the DA name) (1.34.1). Pinned fixture: its hash moves; the P1b constants (tenet, register and indicator columns) are untouched, so the P1b parity tests still hold | P4 (PIMS DA selector) |
| 16 | M | `data/ses_knowledge_db.json` | 14 contexts edited: category moves and renames (expert rulings), a WFD Driver duplicate and a self-refuting cod to hypoxia link removed, net -2 connections (baltic_offshore, north_sea_estuary); 1183 connections (1.35.3-1.35.4). Vendored by K1 | K1 |
| 17 | A | `deployment/deploy-and-verify.sh` | checked deploy routine for the R app (1.35.1) | not relevant |
| 18 | M | `functions/tool_recommendations.R` | "Response Measures" next step opens `response_measures` (was `create_ses_standard`); `next_step_available_tabs()` hides cards for pages the user level has no sidebar entry for (1.35.2) | not relevant |
| 19 | M | `functions/ui_sidebar.R` | new `sidebar_tab_ids()` returns the tab names present in a user level's sidebar (1.35.2) | not relevant |
| 20 | M | `modules/_module_template.R` | template drops the `usei18n()` line | not relevant |
| 21 | M | `modules/ai_isa/ui_renderers.R` | step heading and "Complete! Review your model" now come from i18n (`common.misc.step_d_of_d`, `common.choices.ai_flow_complete`) instead of English literals (1.34.0). SESPy's wizard headings are already translated | K1 (wizard heading wording) |
| 22 | M | `modules/ai_isa_assistant_module.R` | badge tooltip fix: Bootstrap 4 has no `Tooltip.getInstance`, so the instance is remembered on the element (`el._bsTooltip`) (1.34.1); `usei18n()` line removed (1.35.0). Browser-side only, nothing to port | not relevant |
| 23 | M | `modules/ai_isa_knowledge_base.R` | v1.35.0-1.35.2: `main_issue` no longer used; issue-triggered and regional driver lists removed; activities universal plus "Environmental monitoring"; responses lose "Monitoring programs"; some regional lists edited; `deduplicate_suggestions` gains `protected=` (knowledge-base labels are always kept, case-sensitive on the original label). K1 Task 6 ports the v1.35.6 behaviour from this file directly (kbport.py predates it) | K1 |
| 24 | M | `modules/analysis_boolean.R` | `usei18n()` line removed | not relevant |
| 25 | M | `modules/analysis_bot.R` | `usei18n()` removed; "Select element..." placeholder translated (1.34.0) | not relevant |
| 26 | M | `modules/analysis_decision_lens.R` | `usei18n()` removed; takes `user_level_reactive` so next-step cards only link to reachable pages (1.35.2) | not relevant |
| 27 | M | `modules/analysis_intervention.R` | `usei18n()` line removed | not relevant |
| 28 | M | `modules/analysis_leverage.R` | `usei18n()` removed; "About Leverage Points" explains in-degree and out-degree; takes `user_level_reactive` (1.35.2-1.35.3) | not relevant |
| 29 | M | `modules/analysis_loops.R` | dominance-score wording (100 / loop length), Loop Strength axis ends above the longest bar, scores to one decimal, "(Word)" label on the loop report button (1.35.3, 1.35.5) | not relevant |
| 30 | M | `modules/analysis_metrics.R` | `usei18n()` removed; centrality choices translated (1.34.0) | not relevant |
| 31 | M | `modules/analysis_simplify.R` | `usei18n()` line removed | not relevant |
| 32 | M | `modules/analysis_simulation.R` | `usei18n()` line removed | not relevant |
| 33 | M | `modules/cld_visualization_module.R` | `usei18n()` removed; polarity, strength and confidence choices translated (1.34.0) | not relevant |
| 34 | M | `modules/connection_review_tabbed.R` | approving or rejecting a connection updates the card in place instead of rebuilding every tab; Bootstrap 4 tooltip instances remembered on the element; scroll after "Approve all" (1.34.1, 1.35.3) | not relevant |
| 35 | M | `modules/create_ses_module.R` | `usei18n()` line removed | not relevant |
| 36 | M | `modules/entry_point_module.R` | progress-strip steps clickable once reached (`max_step`, `ep_jump`); `usei18n()` removed (1.35.0-1.35.1) | not relevant |
| 37 | M | `modules/export_reports_module.R` | `usei18n()` removed; export-component and report-type choices translated, label/value swap fixed (1.34.0) | not relevant |
| 38 | M | `modules/feedback_admin_module.R` | `usei18n()` line removed | not relevant |
| 39 | M | `modules/graphical_ses_creator_module.R` | `usei18n()` line removed | not relevant |
| 40 | M | `modules/guidebook_module.R` | `usei18n()` line removed | not relevant |
| 41 | M | `modules/impact_assessment_module.R` | `usei18n()` line removed | not relevant |
| 42 | M | `modules/import_data_module.R` | `usei18n()` line removed | not relevant |
| 43 | M | `modules/intervention_designer_module.R` | `usei18n()` line removed | not relevant |
| 44 | M | `modules/isa_data_entry_module.R` | tabs get fixed ids (i18n key as `tabPanel` value) so Back/Next work in every language; breadcrumb and Next/Finish translated; `usei18n()` removed (1.34.0) | not relevant |
| 45 | M | `modules/local_storage_module.R` | `usei18n()` line removed | not relevant |
| 46 | M | `modules/pilot_study_module.R` | `usei18n()` line removed | not relevant |
| 47 | M | `modules/pims_module.R` | demonstration-area selector uses `DA_SITE_GROUPED_CHOICES` (case studies grouped under their DA); `usei18n()` removed (1.34.1) | P4 (PIMS DA selector) |
| 48 | M | `modules/pims_stakeholder_module.R` | `usei18n()` line removed | not relevant |
| 49 | M | `modules/prepare_report_module.R` | PowerPoint report graphs (CLD network diagram, loop strength, loop types, participation, top-10 leverage) and loop counts from the detected loops (was always 2); `usei18n()` removed (1.35.5-1.35.6) | not relevant |
| 50 | M | `modules/recent_projects_module.R` | `usei18n()` line removed | not relevant |
| 51 | M | `modules/response_module.R` | two `usei18n()` lines removed; register logic unchanged | not relevant |
| 52 | M | `modules/scenario_builder_module.R` | `usei18n()` line removed | not relevant |
| 53 | M | `modules/ses_models_module.R` | `usei18n()` line removed | not relevant |
| 54 | M | `modules/template_ses_module.R` | approving a connection no longer re-renders the review (`isolate()` on `rv$template_connections`) (1.34.2); `usei18n()` removed | not relevant |
| 55 | M | `modules/valuation_calculator_module.R` | `usei18n()` line removed | not relevant |
| 56 | M | `modules/wp5_governance_context_module.R` | `usei18n()` line removed | not relevant |
| 57 | M | `modules/wp5_readiness_module.R` | `usei18n()` line removed | not relevant |
| 58 | M | `modules/wp5_scenario_reference_module.R` | `usei18n()` line removed | not relevant |
| 59 | M | `modules/wp5_workshop_module.R` | `usei18n()` line removed | not relevant |
| 60 | M | `scripts/kb_audit/audit_kb_quality.py` | knowledge-base audit scans every monitoring response and follows the new category rulings (1.35.3) | not relevant |
| 61 | M | `server/bookmarking.R` | bookmark restore whitelists `da_site` against `DA_SITE_CHOICES` (DAs plus case studies) (1.34.1) | P4 (PIMS DA selector) |
| 62 | M | `server/language_handling.R` | per-language static UI (`make_per_language_ui()`, language from the query string, cached per process) (1.35.0) | not relevant |
| 63 | M | `server/modals.R` | `shiny.i18n::update_lang()` dropped from the language switch (console error, no effect) (1.35.2) | not relevant |
| 64 | A | `tests/testthat/test-ai-isa-suggestion-wording.R` | R tests for the 1.35.2 suggestion removals and protected deduplication (reference for K1 Task 6) | K1 |
| 65 | A | `tests/testthat/test-connection-review-rerender.R` | R test that approving a connection does not re-render the review | not relevant |
| 66 | M | `tests/testthat/test-entry-point-module.R` | tests for progress-strip jumps | not relevant |
| 67 | A | `tests/testthat/test-explanations-and-autoscroll.R` | tests for the dominance-score wording, leverage explanations and scroll after "Approve all" | not relevant |
| 68 | A | `tests/testthat/test-feedback-2026-11-12.R` | tests for the 2026-11-12 feedback fixes (card contrast, loop chart axis, Word label) | not relevant |
| 69 | M | `tests/testthat/test-i18n-enforcement.R` | enforcement test follows the new module-UI rule (no `usei18n()`) | not relevant |
| 70 | A | `tests/testthat/test-i18n-german-capitalisation.R` | guards against capitalised German verbs in labels | not relevant |
| 71 | A | `tests/testthat/test-kb-category-rulings.R` | R tests pinning the expert's category rulings in the knowledge base (reference for the vendored data) | K1 |
| 72 | A | `tests/testthat/test-next-steps-and-finish-hint.R` | tests for the dead next-step cards and the finish hint | not relevant |
| 73 | A | `tests/testthat/test-per-language-ui.R` | tests for the per-language static UI | not relevant |
| 74 | M | `tests/testthat/test-performance.R` | `bind_rows` timing comparison warmed up and made robust | not relevant |
| 75 | A | `tests/testthat/test-pims-case-studies.R` | tests for the grouped DA/case-study choices and the bookmark whitelist | P4 |
| 76 | A | `tests/testthat/test-pptx-report-graphs.R` | tests for the PowerPoint report graphs and loop counts | not relevant |
| 77 | M | `tests/testthat/test-template-ses-module.R` | test that approving a connection leaves the review in place | not relevant |
| 78 | A | `tests/testthat/test-ui-choice-translations.R` | tests that dropdown and checkbox options are translated | not relevant |
| 79 | M | `translations/README.md` | i18n guide: static UI built per language from `?language=`, no `usei18n()` in module UIs | not relevant |
| 80 | M | `translations/common/buttons.json` | German verbs lowercased ("Projekt laden"; "Von Lokal Laden" becomes "Lokal laden") (1.34.0) | not relevant |
| 81 | A | `translations/common/choices.json` | 345 lines, 9 languages: translated option labels (polarity, confidence, report types, AI flow heading) (1.34.0, 1.35.2) | not relevant |
| 82 | M | `translations/common/misc.json` | German verbs lowercased; the finish hint reworded to "Use the button below to save your model and continue." in 9 languages (1.35.2) | not relevant |
| 83 | M | `translations/modules/analysis_boolean.json` | one German verb lowercased | not relevant |
| 84 | M | `translations/modules/analysis_bot.json` | German verbs lowercased; `select_element_placeholder` added | not relevant |
| 85 | M | `translations/modules/analysis_leverage.json` | in-degree and out-degree labels and descriptions, 9 languages (1.35.3) | not relevant |
| 86 | M | `translations/modules/analysis_loops.json` | dominance-score and strength-analysis wording, `download_report_word` in place of `download_pdf` (1.35.3, 1.35.5) | not relevant |
| 87 | M | `translations/modules/analysis_tools.json` | German verbs lowercased; loop dominance-score description corrected (1.34.0, 1.35.3) | not relevant |
| 88 | M | `translations/modules/cld_visualization.json` | one German verb lowercased | not relevant |
| 89 | M | `translations/modules/entry_point.json` | German verbs lowercased; `go_to_step` for the clickable progress strip (1.34.0, 1.35.1) | not relevant |
| 90 | A | `translations/modules/entry_point_options.json` | 1225 lines, 9 languages: translated Getting Started answer options (roles, needs, sectors, risks, knowledge topics) (1.34.0) | not relevant |
| 91 | M | `translations/modules/export_reports.json` | German verbs lowercased | not relevant |
| 92 | M | `translations/modules/feedback_admin.json` | German verbs lowercased | not relevant |
| 93 | M | `translations/modules/graphical_ses_creator.json` | one German verb lowercased | not relevant |
| 94 | M | `translations/modules/isa_data_entry.json` | AI-assistant step 3 renamed "Main Issue Identification" to "Focus Topics"; "Common Issues in Your Region" to "Common Topics..."; "Main Issue:" to "Focus topics:"; the prompt now asks which topics or sectors the study is about and the reply says "Noted. Your study focuses on..." instead of promising to focus suggestions (1.35.2, 9 languages). Pinned fixture: its hash moves and the sync re-vendors the SESPy subset. SESPy keeps "Main Issue": recorded as a K1 known difference, not ported in K1 | K1 (known difference) |
| 95 | M | `translations/modules/pims.json` | one German verb lowercased | not relevant |
| 96 | M | `translations/modules/prepare_report.json` | German verbs lowercased | not relevant |
| 97 | M | `translations/modules/tool_recommendations.json` | two German verbs lowercased ("Bericht erstellen") | not relevant |
| 98 | M | `translations/ui/dashboard.json` | glossary box strings ("Terms used in this tool": CLD, ISA, PIMS, DAPSI(W)R(M), leverage point), 9 languages (1.35.3) | not relevant |
| 99 | M | `translations/ui/header.json` | German verbs lowercased; `skip_to_main_content` and `main_content_label` added in 9 languages | not relevant |
| 100 | M | `translations/ui/modals.json` | German verbs lowercased | not relevant |
| 101 | M | `translations/ui/sidebar.json` | one German verb lowercased ("Bericht vorbereiten") | not relevant |
| 102 | M | `www/bs4dash-custom.css` | card-header titles take the header's white text (contrast fix) (1.35.5) | not relevant |
| 103 | M | `www/entry-point.css` | styling for the clickable progress-strip steps (1.35.1) | not relevant |

## R changes v1.31.0 → v1.33.0 (triaged 2026-10-22)

`git -C <R app dir> diff --name-status v1.31.0 v1.33.0`: 71 paths, all
under `MarineSABRES_SES_Shiny/` (prefix omitted). The 9 files SESPy pinned
before P1b (the 7 templates, `functions/dapsiwrm_connection_rules.R` and
`functions/template_loader.R`) are identical at the two tags (`git diff
--quiet v1.31.0 v1.33.0 -- <the 9 paths>` exits 0). P1b adds 3 R sources
(`constants.R`, `functions/response_measures_schema.R`,
`functions/stakeholder_schema.R`) and 6 translation files to the pin, at
v1.33.0; 3 of those 9 changed since v1.31.0 (rows 11, 19 and 67), the other 6
did not. R 1.32.0 = WS-10 workshop elicitation (D5.2); R 1.32.1–1.32.3 =
WS-10 follow-ups (tenet validation, translated workbooks); R 1.32.4 =
feedback-list fix and triage skill (not WS-10); R 1.33.0 = user-feedback fixes
(AI-assistant templates and connection review, reports and plot downloads,
loop plots, Scenario Builder, user level, Getting Started, Caribbean
countries). P15 is the proposed new sub-project for WS-10 (after P4; it
writes `TenetSource`).

| # | Status | Path | Change | Owner |
|---|---|---|---|---|
| 1 | D | `.claude/settings.local.json` | personal Claude Code permissions file untracked (`035a3d9`) | not relevant |
| 2 | M | `.claude/skills/feedback-triage/SKILL.md` | feedback-triage skill also triages the fallback feedback log; confirm step no longer puts the title in an ssh command | not relevant |
| 3 | M | `.claude/skills/feedback-triage/mark_resolved_remote.R` | marker writes `null` as null and keeps the log's group and mode | not relevant |
| 4 | M | `.gitattributes` | `text eol=lf` for `data/wp5_tenet_guiding_questions.json` | not relevant |
| 5 | M | `.gitignore` | ignores `.claude/settings.local.json` | not relevant |
| 6 | M | `CHANGELOG.md` | 1.32.0–1.33.0 entries (source of this triage) | not relevant |
| 7 | M | `DESCRIPTION` | version 1.33.0; `testthat (>= 3.1.7)` | not relevant |
| 8 | M | `VERSION` | version 1.33.0 | not relevant |
| 9 | M | `VERSION_INFO.json` | version metadata ("User feedback fixes (October 2026)") | not relevant |
| 10 | M | `app.R` | loads `modules/wp5_workshop_module.R`, adds the `pims_workshops` tab and passes the register API returned by `response_measures_server` to `wp5_workshop_server` (P15); passes `project_data` to the user-level modal handlers (P12) | P12, P15 |
| 11 | M | `constants.R` | `TenetSource` appended as the 34th and last `RM_REGISTER_COLUMNS` entry (after the 11 `Tenet_*`; default `""`; not in `RM_DISPLAY_COLUMNS`; R 1.32.0) (P1b); `WORKSHOP_*` constants and `WP5_WORKSHOP_MIN_APP_VERSION` = "1.32.0" (P15) | P1b, P15 |
| 12 | M | `data/country_governance_db.json` | 99 → 105 countries (+MQ, GP, MF as EU members; +HN, NI, GT as `latin_american`); Caribbean list 21 → 27; 11 seas and 15 conventions/bodies unchanged; `version` still `1.0` and `last_updated` unchanged | K1 |
| 13 | A | `data/wp5_tenet_guiding_questions.json` | D5.2 Annex 4 tenet guiding questions: 11 English texts in `EBM_TENETS` order with source page, plus the 5-point scale codes | P15 (§3 allow-list) |
| 14 | A | `docs/superpowers/plans/2026-10-18-wp5-ws10-workshop-elicitation.md` | R plan (reference reading) | not relevant |
| 15 | A | `docs/superpowers/specs/2026-10-18-wp5-ws10-workshop-elicitation-design.md` | R spec (reference for P15) | not relevant |
| 16 | M | `functions/data_structure.R` | JSON load runs `normalize_workshops` on `data$data$pims$workshops` and stamps `min_app_version` 1.32.0 when a workshop or a `TenetSource` value exists (P15); also calls `repair_template_connection_matrices` (R-only matrix storage, not relevant) | P15 |
| 17 | M | `functions/feedback_analyzer.R` | feedback-log loader tolerates `{}` and `[]` fields; mark functions write `null` as null (1.32.4) | not relevant |
| 18 | M | `functions/report_generation.R` | `generate_full_content(data, sections)` honours the Prepare Report section ids; new DAPSI(W)R(M) elements and CLD summary sections; recommendations text follows its checkbox. K1 (SESPy 1.16.0) ports only the Regional Context section; its knowledge-base regional recommendation lines (`report_generation.R:476-509`, behind the Recommendations option) are deferred to P14 | P14 / P6c |
| 19 | M | `functions/response_measures_schema.R` | `normalize_response_measures` validates tenet levels (1.32.1): case and spaces tidied, only `TENET_LEVELS` codes kept, `intermediate` only on `ecol_effective`, anything else blanked and logged | P1b |
| 20 | M | `functions/scenario_network.R` | `scenario_baseline_edges()`: a saved CLD without edge ids or labels gets `from->to` ids and node labels; removing links on a CLD without edges no longer errors | P8 |
| 21 | M | `functions/ui_sidebar.R` | PIMS menu item `pims_workshops` ("Workshop elicitation (D5.2)") | P15 |
| 22 | M | `functions/wp5_readiness.R` | `xl_translate_headers()`: readiness template and export workbooks get translated column headers, the `answers` sheets keep code headers; the workshop workbook shares the helper (1.32.2) | P4 |
| 23 | A | `functions/wp5_workshop.R` | workshop helpers: storage and `normalize_workshops`, poll and tenet summaries, write-back proposal (median ≥ 4 full; 3 to 4 intermediate on `ecol_effective`, otherwise minimal; below 3 minimal; at least 3 valid ratings), apply records with undo, multilingual template import, xlsx template and export | P15 |
| 24 | M | `global.R` | sources `functions/wp5_workshop.R` | P15 |
| 25 | M | `modules/ai_isa/action_handlers.R` | the preview window's Save calls the assistant's save (it only showed a message); AI wizard parity, re-check then | P13 |
| 26 | M | `modules/ai_isa/data_persistence.R` | connections go to the forward matrix of their category pair (`AI_ISA_FORWARD_MATRIX`); the reverse matrix of a swap starts as `""`, not `0`; `apply_connection_swaps` refuses a swap whose reversed pair is not a DAPSIWRM link; `repair_template_connection_matrices` rebuilds legacy-named matrices (R-only storage, not relevant); AI wizard parity, re-check then | P13 |
| 27 | M | `modules/ai_isa/template_handlers.R` | the 4 assistant templates (overfishing, pollution, tourism, climate) use the current matrix names (`d_a`, `a_p`, `p_mpf`, `mpf_es`, `es_gb`) instead of legacy ones (R-only storage); AI wizard parity, re-check then | P13 |
| 28 | M | `modules/ai_isa_assistant_module.R` | swaps go through `apply_connection_swaps` (refused ones are left out and reported); Save always saves the current state (it returned early after the auto-save) | P13 |
| 29 | M | `modules/analysis_decision_lens.R` | factor plot built once for the page and a new PNG download; headroom so the top labels are not clipped | P3 |
| 30 | M | `modules/analysis_leverage.R` | PNG export button on the leverage network; re-triage when the owning analysis is ported | not relevant |
| 31 | M | `modules/analysis_loops.R` | loop strength and reinforcing/balancing distribution plots were blank, now drawn; participation plot labels no longer cut off; PNG downloads and PNG export on the loop network; re-triage when the owning analysis is ported | not relevant |
| 32 | M | `modules/analysis_simplify.R` | PNG download of the impact chart and PNG export on the network views; re-triage when the owning analysis is ported | not relevant |
| 33 | M | `modules/entry_point_module.R` | Getting Started steps 2–4: checkbox ticks are stored when the user leaves the step, not on every tick (flicker, lost ticks); Skip clears the step | P11 |
| 34 | M | `modules/export_reports_module.R` | after the HTML report opens, a dialog offers it as a download and says the link only works during the session; SESPy's `report_export` already downloads directly | P14 / P6c |
| 35 | M | `modules/prepare_report_module.R` | HTML, PDF and Word pass the "Include sections" checkboxes (`options$sections`); Word uses `generate_report_content` and `render_report_safely` instead of `generate_word_report` (same content as HTML); same download dialog | P14 / P6c |
| 36 | M | `modules/response_module.R` | register API gains `update(id, fields)` (merges into the row, re-normalises, syncs to the project; FALSE for an unknown ID; `Cost` as a number) and the server now returns the API plus `data` (1.32.0) | P1b |
| 37 | M | `modules/scenario_builder_module.R` | uses `scenario_baseline_edges`, so creating a scenario on a CLD without edge ids no longer ends the session | P8 |
| 38 | A | `modules/wp5_workshop_module.R` | PIMS "Workshop elicitation (D5.2)" page: set-up, entry (form or xlsx/csv template, consent gate), results (poll ranking, tenet heat table, xlsx export), apply to the register with undo | P15 |
| 39 | A | `scripts/tests/test_wp5_tenet_questions.py` | R's data-file test: the 11 questions are found in D5.2 Annex 4 (pp. 219–222) | P15 |
| 40 | M | `server/modals.R` | `stash_project_before_reload()`: changing the user level keeps the project across the page reload, as the language change does; a failed stash cancels the change | P12 |
| 41 | M | `server/project_io.R` | toast after loading a project whose template links were rebuilt ("N links restored"); R-only repair, re-check with AI wizard parity | P13 |
| 42 | M | `tests/ci_run_file.R` | CI runner reads the zero-pass allowlist before running the test file | not relevant |
| 43 | A | `tests/testthat/test-ai-isa-save-after-autosave.R` | AI assistant Save and preview Save after the auto-save | P13 |
| 44 | A | `tests/testthat/test-ai-isa-swap-validity.R` | `apply_connection_swaps` refuses invalid reversals, applies valid ones | P13 |
| 45 | A | `tests/testthat/test-ai-isa-template-connections.R` | every approved connection of the 4 assistant templates appears in the diagram | P13 |
| 46 | A | `tests/testthat/test-analysis-loops-plots.R` | loop plots render and download | not relevant |
| 47 | A | `tests/testthat/test-analysis-plot-downloads.R` | Decision Lens factor plot and simplification impact chart PNG downloads, network PNG export | P3 |
| 48 | M | `tests/testthat/test-entry-point-module.R` | ticks committed on leaving the step; Skip clears them | P11 |
| 49 | M | `tests/testthat/test-feedback-analyzer.R` | feedback loader tolerates `{}` and `[]` fields | not relevant |
| 50 | M | `tests/testthat/test-knowledge-base.R` | Caribbean list includes MQ, GP, MF (EU members) and HN, NI, GT; every country listed for a sea has a record | K1 |
| 51 | M | `tests/testthat/test-prepare-report-module.R` | HTML download dialog; Word report uses the shared content | P14 / P6c |
| 52 | A | `tests/testthat/test-repair-template-matrices.R` | `repair_template_connection_matrices` rebuilds forward matrices from the saved connection list | not relevant |
| 53 | A | `tests/testthat/test-report-sections.R` | `generate_full_content(sections)`: section ids, DAPSI(W)R(M) elements, CLD summary | P14 / P6c |
| 54 | M | `tests/testthat/test-response-measures-schema.R` | tenet-level validation: invalid values and `intermediate` outside `ecol_effective` blanked, case and spaces tidied, idempotent | P1b |
| 55 | M | `tests/testthat/test-response-module.R` | register API: `update` merges and re-normalises, FALSE for an unknown ID, the server returns the API | P1b |
| 56 | M | `tests/testthat/test-scenario-builder-module.R` | activating a scenario on a CLD without edge ids does not close the session | P8 |
| 57 | M | `tests/testthat/test-scenario-network.R` | `scenario_baseline_edges` ids and labels; removed links on a CLD without edges | P8 |
| 58 | A | `tests/testthat/test-user-level-keeps-project.R` | changing the user level stashes the project before the reload | P12 |
| 59 | M | `tests/testthat/test-wp5-readiness.R` | translated workbook headers; the answers sheets keep their import codes | P4 |
| 60 | A | `tests/testthat/test-wp5-workshop-integration.R` | real register and real workshop page on one project: apply and undo survive later register edits | P15 |
| 61 | A | `tests/testthat/test-wp5-workshop-module.R` | workshop module: consent gate, set-up lock, apply and undo through a fake register | P15 |
| 62 | A | `tests/testthat/test-wp5-workshop.R` | workshop helpers: storage, summaries, write-back mapping, import and export, version stamp | P15 |
| 63 | M | `translations/common/buttons.json` | `common.buttons.download_png` ("Download PNG"), used by the Decision Lens plot (P3) and by loop, leverage and simplify (not relevant) | P3 |
| 64 | M | `translations/common/messages.json` | new `context_user_level_change_save` (P12), `html_report_link_temporary` (P14 / P6c) and `template_links_restored` (P13); `progress_restored_after_language_change` now says "after the page reload" (P12) | P12, P13, P14 / P6c |
| 65 | M | `translations/modules/analysis_loops.json` | 3 new keys for the loop plots (`length_axis`, `dominance_axis`, `download_png`) | not relevant |
| 66 | M | `translations/modules/isa_data_entry.json` | AI-assistant strings only (all five keys are `modules.isa.ai_assistant.*`): "Save to project", "connections saved to the project", new `swap_refused`, two "navigate to ISA Data Entry" keys removed; no ISA-entry string changed, nothing for P1b | P13 |
| 67 | M | `translations/modules/response_measures.json` | register titles reworded (1.32.2): `modules.response.measures.response_measures_register` in lt, no, el and `modules.response.measures.response_register` in de, lt, no, el; both keys are in the subset SESPy ships | P1b |
| 68 | M | `translations/modules/scenario_builder.json` | `modules.scenario.builder.create`: "Create CLD networks and run analysis tools" → "Create" | P8 |
| 69 | M | `translations/modules/wp5_readiness.json` | 15 new `modules.wp5_readiness.xl.*` workbook header keys, 9 languages (1.32.2, LT label word 1.32.3) | P4 |
| 70 | A | `translations/modules/wp5_workshop.json` | 127 keys, 9 languages: page strings and the 11 tenet questions (`modules.wp5_workshop.question.<tenet>`); outside `data/`, so always vendored | P15 |
| 71 | M | `translations/ui/sidebar.json` | `ui.sidebar.workshop_elicitation` | P15 |

Load DA actor list: P4 (user decision 2026-10-21).

## R changes v1.29.0 → v1.31.0 (triaged 2026-10-18)

`git -C <R app dir> diff --name-status e33faea v1.31.0`: 42 paths, all
under `MarineSABRES_SES_Shiny/` (prefix omitted). None of them is a pinned
file. R 1.30.0 = WP5 governance profiles (WS-9a), R 1.31.0 = WP5
governance-readiness check (WS-9b).

| # | Status | Path | Change | Owner |
|---|---|---|---|---|
| 1 | M | `.gitattributes` | `text eol=lf` for the two new WP5 data files | not relevant |
| 2 | M | `CHANGELOG.md` | 1.30.0 and 1.31.0 entries (source of this triage) | not relevant |
| 3 | M | `DESCRIPTION` | version 1.31.0 | not relevant |
| 4 | M | `VERSION` | version 1.31.0 | not relevant |
| 5 | M | `VERSION_INFO.json` | version metadata | not relevant |
| 6 | M | `app.R` | registers the readiness page and the governance-context sub-module | P4 |
| 7 | M | `constants.R` | `Policy_Target` in `ISA_INDICATOR_COLUMNS`; stakeholder columns `NERoles`, `SourceId` (P1b); `WP5_GOV_*`, `WP5_POLICY_TARGETS`, readiness constants and min-app versions (P4) | P1b, P4 |
| 8 | M | `data/country_governance_db.json` | 97 → 99 countries (Greenland, Faroe Islands), 8 → 15 regional conventions/bodies | K1 |
| 9 | A | `data/wp5_governance_profiles.json` | D5.4 governance profiles (curated data) | P4 (§3 allow-list) |
| 10 | A | `data/wp5_readiness_items.json` | D5.4 readiness item bank | P4 (§3 allow-list) |
| 11 | A | `docs/superpowers/plans/2026-10-17-wp5-ws9a-governance-profiles.md` | R plan (reference reading) | not relevant |
| 12 | A | `docs/superpowers/plans/2026-10-17-wp5-ws9b-readiness-check.md` | R plan (reference reading) | not relevant |
| 13 | A | `docs/superpowers/specs/2026-10-17-wp5-ws9a-governance-profiles-design.md` | R spec (reference for P1b/P4) | not relevant |
| 14 | A | `docs/superpowers/specs/2026-10-17-wp5-ws9b-readiness-check-design.md` | R spec (reference for P4) | not relevant |
| 15 | M | `functions/data_structure.R` | stakeholder register gains `NERoles`/`SourceId`; `next_element_id`/`safe_counter` (duplicate-row fix `33ddd96`) (P1b); empty `pims$readiness` block and its load normalisation (P4) | P1b, P4 |
| 16 | M | `functions/indicator_snapshot.R` | `Policy_Target` input id; `project_has_policy_target()` | P1b |
| 17 | M | `functions/isa_form_builders.R` | `Policy_Target` field in the indicator row; free-text select | P1b |
| 18 | A | `functions/stakeholder_schema.R` | stakeholder schema and D5.4 roles (Newton & Elliott typology) | P1b |
| 19 | M | `functions/ui_sidebar.R` | "Governance readiness (D5.4)" menu item | P4 |
| 20 | A | `functions/wp5_governance.R` | D5.4 governance-profile helpers | P4 |
| 21 | A | `functions/wp5_readiness.R` | readiness scoring, storage, import/export | P4 |
| 22 | M | `global.R` | sources the three new function files | P1b, P4 |
| 23 | M | `modules/isa_data_entry_module.R` | stamps min app version when an element has a `Policy_Target` | P1b |
| 24 | M | `modules/pims_stakeholder_module.R` | D5.4 roles column, "Load DA actor list"; duplicate-row fix `33ddd96` | P1b |
| 25 | M | `modules/response_module.R` | "Governance context (D5.4)" tab, register add API; duplicate-row fix `33ddd96` | P4 |
| 26 | A | `modules/wp5_governance_context_module.R` | governance-context tab with "Add to register" | P4 |
| 27 | A | `modules/wp5_readiness_module.R` | WS-9b readiness page in PIMS | P4 |
| 28 | A | `scripts/tests/test_wp5_governance_profiles.py` | R's data-file tests | P4 |
| 29 | A | `scripts/tests/test_wp5_readiness_items.py` | R's data-file tests | P4 |
| 30 | M | `tests/testthat/test-indicator-snapshot.R` | `Policy_Target` tests | P1b |
| 31 | M | `tests/testthat/test-pims-stakeholder-module.R` | roles, actor list, duplicate-row tests | P1b |
| 32 | M | `tests/testthat/test-response-module.R` | register add / duplicate-row tests | P4 |
| 33 | A | `tests/testthat/test-wp5-governance-context-module.R` | governance tab tests | P4 |
| 34 | A | `tests/testthat/test-wp5-governance-profiles.R` | profile data tests | P4 |
| 35 | A | `tests/testthat/test-wp5-governance.R` | governance helper tests | P4 |
| 36 | A | `tests/testthat/test-wp5-readiness-items.R` | item bank tests | P4 |
| 37 | A | `tests/testthat/test-wp5-readiness-module.R` | readiness page tests | P4 |
| 38 | A | `tests/testthat/test-wp5-readiness.R` | readiness scoring tests | P4 |
| 39 | M | `translations/modules/indicator_registry.json` | `Policy_Target` strings | P1b |
| 40 | A | `translations/modules/wp5_governance.json` | governance strings (9 languages) | P4 |
| 41 | A | `translations/modules/wp5_readiness.json` | readiness strings (9 languages) | P4 |
| 42 | M | `translations/ui/sidebar.json` | `ui.sidebar.governance_readiness` | P4 |

**Check item (SESPy stakeholders page):** R commit `33ddd96` ("adding a
second stakeholder or measure no longer creates duplicate rows") fixed
`generate_element_id(prefix, n)` returning every id 1..n at the stakeholder,
engagement, communication and response-measure add sites. Check that
SESPy's stakeholders page (`sespy/modules/pims_stakeholders.py`) adds exactly
one row per click and allocates ids safely for loaded projects. Owners: P1b
(stakeholder schema), P4 (response register).

**Outcome (P1b, v1.15.0):** the stakeholders page adds one row per click (`tests/test_stakeholders_module.py::test_add_adds_exactly_one_row`) and allocates ids from R's persisted counter (`Project.stakeholder_counter`); response-measure ids use `safe_counter` (`add_measure`).
