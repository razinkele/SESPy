# Review round 1: Evidenced Polarity in SESPy (design 2026-11-19)

Reviewed against the worktree `sespy-evpol` (origin/main, v1.17.0), MosaicSES at
`b5daf1e` (v0.9.1) and R `MarineSABRES_SES_Shiny` at v1.36.3 (`31e06e5`).

**Verdict: Ready after fixes.** Four Blocking items. Each has a recommended
default below, so none needs a fresh brainstorm, but B2 needs the user to
confirm the default.

Most file:line references in the "SESPy today" table are accurate (spot-checked:
isa_data_entry L89-94/186-193/494-496, link_rules L55-72, connection_scorer
L127-184, claude_backend L214-260/395-458, ai_isa_wizard L382-386/1300-1405,
rate_connections L194-196/277, network L1315-1344, excel_import L120-147/223-227,
qsem_import L156-160, r_template_mapper L163, data_structure L152-163/190-243/793-803,
persistent_storage L104-109). Exceptions are noted in the findings.

---

## Blocking

### 1. The validator change breaks the Excel and QSEM imports before the "Choose signs" step can run
**Evidence.** `excel_import.parse_excel` builds its payload and ends in
`return validate_project_payload(payload)` (`sespy/excel_import.py:244-257`).
`qsem_import.build_project` does the same (`sespy/qsem_import.py:183-195`).
`modules/import_data.py:129-136` calls `parse_upload` on upload, then shows the
`result.errors` list and disables Commit when the result is invalid (`:150-158`, `:164-171`).
Under the design, `_row_polarity` returns `None` and QSEM gives `None`, so
`Connection(polarity=None)` reaches the validator. The validator now rejects
`null` (design §Representation), so the whole file fails as invalid and the
user sees "connection[i] has invalid polarity None" instead of a sign picker.
**Fix (design text).** In §Entry points 6/7 add: "`parse_excel` / `parse_qsem` /
`build_project` validate the **signed** connections only and return the unsigned
rows separately: `ValidationResult` gains `unsigned: list[Connection]` (polarity
`None`, already checked for refs, self-loops, strength and delay). The validator
itself never accepts `None`. The import module shows the Choose-signs step when
`result.unsigned` is non-empty and appends the signed rows to `result.project`
before `project_data.set`." Also correct the module name: the import UI is
`sespy/modules/import_data.py`, not `modules/project_io.py`.

### 2. "Persistence guards this" is wrong: the validator runs on load only, and a strict-load `null` causes silent loss of autosave work
**Evidence.**
- `validate_project_payload` is called only from load paths (`persistent_storage.load_project:173-181`)
  and from the two importers. `save_project_atomic` (`:145-169`) and
  `project_to_bytes` (`:184-187`) serialise with no check. Autosave writes
  through `save_project_atomic` (`sespy/autosave.py:102-103`). So "enforced …
  by the validator on save" (design L102-103) is false. Nothing stops a leaked
  `None` from being written.
- Today a file with `"polarity": null` loads. It passes `:104-109`, becomes
  `Connection(polarity=None)` via `_isa_from_dict:229-242`, and round-trips as
  `null` through `_connection_to_dict:260-263`. No SESPy writer emits `null`
  today, but an external or hand-edited file can. After the change, such a file
  re-saved by autosave makes `read_autosave` hit `ValueError`, which it swallows
  (`sespy/autosave.py:124-127`). The recovery offer silently disappears.
  `recent_projects.py:173` and `project_io.py:439` would refuse the whole
  project over one connection.
- R does not reject on load. Its persistence guard is on the **write** side:
  the matrix writer and `sync_cld_to_isa_data` "log an error and skip that
  connection instead of inventing `+`" (R design §Representation).

**Fix (design text).** Replace the Persistence paragraph with:
"Two guards. (a) **Write side, as R:** `_connection_to_dict` (or
`Project.to_dict`) refuses a connection whose polarity is not `+`/`-`. It logs
an error naming source→target and skips it, so `save_project_atomic`,
`project_to_bytes` and autosave can never write `null`. A unit test covers each
of the three paths. (b) **Load side:** `validate_project_payload` keeps
accepting `null` structurally, but the loaded project carries those connections
as `unsigned`. They are not placed in `isa_data.connections`. The UI opens the
same Choose-signs step as import, and Cancel leaves them out with a count.
An absent key keeps today's `+` default (every SESPy writer writes the key)."
If the user prefers strict rejection on load, the design must at least say that
`read_autosave` logs the reason and the UI tells the user that the autosave
could not be restored. Whichever is chosen, list it as a user decision.
Also say whether `Rating.polarity` is validated. Today nothing checks it, and a
`null` rating is counted as `-` by `recompute_consensus`
(`network.py:1336-1337`) (see also #20).

### 3. `ConnectionSuggestion` already has a field named `source`
**Evidence.** `ConnectionSuggestion.source: str  # element id`
(`sespy/data_structure.py:797`). The design adds "a new `source: str = ""`
(citation)" (design L105-107), which is a duplicate field name. Every
`s.source` read (wizard `_apply_row_edits:1307`, `_dedup_accepted:528`, Finish
`:1388`, `data-from-id:398`) means the element id.
**Fix.** Name it as R does: `polarity_source: str = ""` (R's
`conn$polarity_source`, `connection_generator.R:364`). Use the same name on
`KBMatch` (or `source` there, since `KBMatch` has no clash, but say which).

### 4. The R pin move and fixture regeneration cannot work as written
**Evidence.**
- `sync()` refuses to run until every local pin already carries the target tag.
  `_local_pin_hashes` checks all **8** fixtures (5 k1 + 3 k1b, `LOCAL_PINS`,
  `sespy/r_template_catalogue.py:95-98`) and fails with "recapture the fixture
  first" (`:349-366`). `_generated_hashes` does the same for
  `sespy/data/r_kb/ses_connection_db.json` (`:369-390`). So "via
  `python -m scripts.sync_r_templates` … and the k1b fixtures are regenerated"
  has the order backwards, and it omits the 5 **k1** fixtures and the
  generated connection DB.
- Fixtures are produced by R scripts, not by the sync.
  `scripts/capture_k1b_fixtures.R:24` hard-codes `K1B_TAG <- "v1.35.6"` and
  stops unless `git describe --tags` equals it (`:41`). The same holds for
  `scripts/capture_k1_fixtures.R:10` (`K1_TAG`). The loaders also pin the tag:
  `tests/parity/k1b_fixtures.py:13` and `tests/parity/k1_fixtures.py:13`.
  `scripts/export_r_connection_db.R` must be rerun so that the DB's `r_tag`
  matches.
- At v1.36.3 the k1b capture harness fails. It sources only
  `data/ses_connection_knowledge_base.R` and `modules/ai_isa/connection_generator.R`
  (`capture_k1b_fixtures.R:37,51`), but `detect_polarity` and
  `generate_smart_connections` now call `evidenced_polarity()`
  (`connection_generator.R:40,284`), which lives in `functions/polarity_evidence.R`.
  R's app loads that file from `global.R:701`.
- The capture self-check hard-codes v1.35.6 signs (`expected_worked`,
  `capture_k1b_fixtures.R:~180-195`, e.g. `…|Nutrient enrichment|+|strong|3|kb`
  is a synonym row that becomes NA). The shape test asserts `polarity in ("+","-")`
  (`tests/parity/test_k1b_fixture_shape.py:35,87`) and pins the first worked row (`:94-96`).
- The scorer will now depend on `functions/polarity_evidence.R`, but it is not
  in `K1B_R_SOURCES` (`r_template_catalogue.py:76-77`), so future drift there
  goes undetected.
- `docs/parity/R_SYNC.md` step 2 requires a triage table of every R path
  changed between the pins. `git diff --name-status v1.35.6 v1.36.3` lists **87**
  paths, including `functions/dapsiwrm_connection_rules.R` (−132 lines; the
  parity parser still finds the table and `get_allowed_targets`),
  `functions/template_loader.R` and `translations/modules/isa_data_entry.json`
  (the removed key `import_links_defaulted` is not in SESPy's 7-key subset).

**Fix (design text).** Replace §"R pin and parity fixtures" with an ordered procedure:
1. Check out R at v1.36.3 (a clean worktree; the capture scripts need
   `describe --tags` = tag).
2. Edit `K1_TAG`/`K1B_TAG` and `K1_FIXTURE_TAG`/`K1B_FIXTURE_TAG` to v1.36.3.
3. Extend the k1b harness to source `functions/polarity_evidence.R`. Update
   `expected_worked` to R's v1.36.3 output. Add `polarity_source` to the
   connections rows and `source` to the lookup `match`.
4. Rerun `capture_k1_fixtures.R`, `capture_k1b_fixtures.R` and
   `export_r_connection_db.R`.
5. Add `functions/polarity_evidence.R` to `K1B_R_SOURCES`.
6. Run `sync_r_templates --r-root … --rev v1.36.3`, then `--check`.
7. Write the v1.35.6→v1.36.3 triage table in R_SYNC.md.
8. Update the shape test to allow `None`.

Say which fixtures, if any, are "retired" (today all three k1b fixtures still
map to live R functions, so probably none). Retiring one means adding it to
`REMOVED_INPUTS` (`r_template_catalogue.py:101`).

---

## Important

### 5. In Shiny for Python, a radio group with no `selected` preselects the first choice (`+`)
**Evidence.** `shiny/ui/_input_check_radio.py:326-328`:
`if selected is None: if type == "radio": selected = list(choicez.keys())[0]`.
`update_radio_buttons` drops `selected=None` from the message
(`_input_update.py:438-443`, `drop_none`), and with `choices=` it regenerates
options through the same first-choice default. The design's suggested widget
("radio buttons with no `selected`", L119-120) therefore produces exactly the
anti-goal. The "reset to unset after Add" requirement (L155) has no
obvious API.
**Fix.** Add to §Shared sign picker: "`ui.input_radio_buttons(selected=None)`
checks the first choice, so the builder must pass an explicit empty selection
(or use a select with an empty first choice). The builder must prove with a
`test_server` test and a Playwright test that (a) the initial render has no
checked input and the input reads `None`, and (b) the reset path after Add,
and after a Rate Connections row change, returns to that state." R's sign
dialog avoids stale picks by putting a generation number in the input ids
(`sign_choice_module.R:46-49`). Recommend the same for the import step and the
wizard rows.

### 6. Rationale wording when the sign is unset is not specified (R uses a neutral verb)
**Evidence.** R: "rationale text uses a neutral verb ('affects') when the sign
is unset" (R design §Representation). The code is `connection_generator.R:334-336`
(`common.polarity.affects`) and `:745-747` (R5: a directional KB rationale is
kept only when signed). SESPy builds the rationale with
`_select_verb(from_slug, polarity)` (`connection_scorer.py:280-286`). With
`None` it falls to the `-` branch ("causes", "decreases", "reduces",
"restricts"), which shows a sign in the text. The wizard's `ROW_JS`
(`ai_isa_wizard.py:313-331`) reads `.wiz-pol input` as a boolean, rewrites the
rationale with `d.vpos`/`d.vneg`, and the label span shows `−` for anything
that is not `+` (`:383`). The regenerated k1b `connections` fixture records
R's rationale ("X affects Y"), so parity tests fail without this rule.
**Fix.** Add to entry point 1: "With no evidenced sign the rationale is
`<from> <t('…affects')> <to>` (R `common.polarity.affects`, English 'affects'
in the fixture path). `_select_verb` is only called for a signed suggestion."
Add to entry point 3: "`ROW_JS`, the `wiz-pol-label` span and `data-pol` handle
three states (`+`, `-`, unset). Unset shows the neutral verb and no sign glyph."

### 7. The wizard's Reverse control must clear an evidenced sign (R does)
**Evidence.** SESPy rows have a reverse checkbox `swap_{tag}{i}`
(`ai_isa_wizard.py:388-389`), applied in `_apply_row_edits:1300-1312`. R clears
an evidenced sign on swap because "a sign that came from evidence describes the
old direction". A user-chosen sign survives, and the "from:" line is hidden
(`connection_review_tabbed.R:1233-1258`, `sign_is_evidenced:431-436`). The
design is silent, so a reversed KB row would keep the old direction's sign and
citation.
**Fix.** Add to entry point 3: "Reversing a row whose sign is still the
evidenced one (not changed by the user) clears the sign to unset and hides the
'from:' line. A sign the user picked survives the reverse. Un-reversing does not
restore the evidence."

### 8. The Claude rationale names a direction; the design keeps it while dropping the sign
**Evidence.** The prompt's examples ("more residents drive recreational vessel
demand", "speed limits deter pleasure-boat traffic", `claude_backend.py:214-219`)
and real outputs encode a sign in the rationale. R's rule R5 keeps a
directional rationale only for a signed connection
(`connection_generator.R:745-747`), and the anti-goal forbids "typical: −"
hints. The design keeps "the LLM's rationale" (L133-134) without saying how
this fits those rules. Also, `DropReason` includes `"invalid_polarity"`
(`claude_backend.py:53-57`, used `:431-433`), which the drop badge and tests use.
**Fix.** Decide and state it: either (a) the prompt asks for a sign-neutral
rationale ("describe the mechanism, not the direction") and the schema drops
`polarity` together with the `invalid_polarity` drop reason, or (b) the sign is
requested but discarded and the rationale is shown as is, marked as our call
and diverging from R5. Recommend (a). Update `test_claude_backend.py`.

### 9. "MosaicSES needs no change" overlooks that MosaicSES embeds SESPy's Standard Entry
**Evidence.** `multises_app/modules/compartments.py:41,164,363` imports and
mounts `isa_data_entry_ui`/`isa_data_entry_server` ("Edit Data" per
compartment). Every Standard Entry change in entry point 4 (unset picker,
refused Add, translated notifications) ships to MosaicSES users. MosaicSES
pins the server's keyword set (`tests/test_compartments_module.py:281-293`:
`{"project_data","event_bus","translator"}`). MosaicSES also invents signs in
its own code, outside this design: `multises/bowtie_bridge.py:714`
(`polarity="+"`), and channel defaults (`tests/test_channels.py:27`).
**Fix.** Replace the non-goal with: "MosaicSES needs no code change, but its
Edit Data panel is SESPy's Standard Entry and changes with it.
`isa_data_entry_server`'s signature stays
`(project_data, event_bus, translator)`. Run the MosaicSES unit and full e2e
gate against this branch before release (re-check MosaicSES after the SESPy
deploy). MosaicSES's own sign defaults (bowtie bridge, channels, archetypes)
are a follow-up issue in the MosaicSES repo."

### 10. A weight of 0 next to an explicit polarity cell: the design discards file evidence
**Evidence.** A numeric strength cell is treated as an FCM weight and decides
the sign before the polarity column is read (`excel_import.py:223-228`).
The design keeps "numeric weight overrides an explicit polarity column" (L174-175)
and makes weight 0 unsigned. A row with `strength=0, polarity="-"` would then be
unsigned even though the file carries a sign, which goes against "a +/- in an
imported file" being evidence. Also, a polarity cell that is neither `+` nor `-`
("positive", U+2212) currently fails the whole workbook in the validator. R
treats any non-`+`/`-` cell as unsigned (`excel_import_helpers.R:30-41`).
**Fix.** State: "Weight 0 gives no sign from the weight. The polarity column,
then the Label, is consulted as for a non-numeric strength. A polarity cell
other than `+`/`-`/U+2212 after stripping is unsigned (goes to Choose signs),
not a validation error." Or keep today's behaviour and say so explicitly as a
divergence.

### 11. The QSEM DAPSIWRM re-map rebuilds connections at Commit, so chosen signs would be lost
**Evidence.** On Commit with "assign DAPSIWRM" ticked, `_on_commit` calls
`build_project(data, …, theme_map)` again from the raw QSEM
(`modules/import_data.py:229-249`), which rebuilds every connection from
`qsem_to_isa`.
**Fix.** Add to entry point 7: "Chosen signs are keyed by the link's
(source id, target id) after id mapping and applied after the re-map build.
The re-map must not reopen the Choose-signs step." Also say whether
Choose-signs runs before Commit, as a step in the preview card, or as a modal
on Commit. With R's dialog the confirm button stays disabled until every row is
signed (`sign_choice_module.R:76-80`).

### 12. Re-rendering step 11 wipes the user's picks
**Evidence.** `wizard_step_render` reads `wizard_claude_status.get()`
(`ai_isa_wizard.py:1490-1494`), so clicking "Generate with Claude"
(Loading → Returned) re-renders the whole step, the SP3 table included. Every
input starts from its initial value again (`input_switch(value=s.polarity == "+")`
`:385`, accept `value=False` `:393`). Today a flip and a tick are lost. With
mandatory signs, every pick on the SP3 rows is lost too, and Finish then
refuses.
**Fix.** Add to entry point 3: "Picks and accept ticks survive a re-render of
step 11. Keep them in a server-side dict keyed by (table, source, target) and
render each picker from it, using the isolate()-restore pattern already used for
selects inside re-rendered output_ui. Alternatively, move the SP4 table into
its own output so that Generate does not re-render SP3." Add a behaviour test:
pick a sign on SP3 row 0, generate with Claude (stubbed), then Finish keeps the pick.

### 13. The test-update list is missing files that assert today's signs or depend on the switch
**Evidence.** Not listed, but affected:
- `tests/test_wizard_review_polarity.py:53-60,116-124`: `pol_sp3_0` switch, `data-pol`, "+ starts on".
- `tests/test_wizard_k1b.py:86,121`: `data-pol="([+-])"` regex, boolean `pol_sp3_0`.
- `tests/test_wizard_e2e.py:510-524`: clicks `#wizard-pol_sp3_0`, then Finish.
- `tests/test_kb_wizard_e2e.py:271` and `tests/test_wizard_completion.py:73-75`: Finish.
- `tests/test_claude_backend.py`: schema, `invalid_polarity`.
- `tests/parity/test_k1b_fixture_shape.py:35,87,94-96`: see #4.
- `tests/test_r_connection_kb.py`: the `KBMatch` shape.
- `tests/test_k1_sync.py`: the pin.
- `tests/test_import_e2e.py` and `tests/test_qsem_map_e2e.py`: the import flow
  gains a step (their fixtures are fully signed, so they should pass, but check).
- `tests/test_rate_connections_e2e.py:50-57`: saves a new rating without
  touching the polarity, which is refused after the change.
- `tests/make_docs_screenshots.py`: the Standard Entry and wizard screenshots.

**Fix.** Add these files to §Testing. Add an explicit item: "MosaicSES unit +
full e2e against this branch" (see #9).

---

## Minor

### 14. The unsigned-row dedup rule is unreachable as written
`_dedup_accepted` runs after the accept reads (`ai_isa_wizard.py:1373`). If
Finish refuses while any accepted row is unsigned (design L140-143), every row
that reaches dedup is signed. **Fix:** "The unsigned check runs before dedup.
Dedup sees only signed rows and stays as today." Then drop the "two unsigned
duplicates collapse" sentence, or move dedup before the check and keep it, but
say which.

### 15. "Single Finish vs R's per-card approve": the closer R analogue is approve-all
R's approve-all approves the signed rows and reports how many still need a
sign (R design entry point 1). SESPy's Finish commits all accepted rows at
once, like approve-all. Refusing is defensible, but the design should name the
alternative and why it was rejected. For example: "Finish commits signed rows
and keeps unsigned accepted rows on the step" was rejected because Finish ends
the wizard (`wizard_active.set(False)`, `:1401-1402`). Keep it marked as our call.

### 16. Define "exact" as R's best match, not any exact entry
`lookup_knowledge_base` returns the single best-scoring entry. A synonym hit
scores `p*0.8` and can beat a lower-probability exact hit (`p*1.0`)
(`r_connection_kb.py:166-185`; R `ses_connection_knowledge_base.R:1115-1140`).
R's `evidenced_polarity` then sees `synonym` and returns NA
(`polarity_evidence.R:10-20`). **Fix:** "Evidence is the match
`lookup_knowledge_base` returns (its best match) having `match_quality ==
"exact"`, a `+`/`-` polarity and a non-blank source. Do not search for another
exact entry."

### 17. The context-KB `references` parenthetical is slightly wrong
R does treat `references` as evidence, for exact-name matches, in its
knowledge-DB seeding branch (`connection_generator.R:731-741`). That branch is
unreachable from the app: the only caller, `step_navigation.R:92`, passes no
`regional_sea`/`habitat`. **Fix:** "R's only use of KB `references` as
evidence is in its unreachable seeding branch, and SESPy has no counterpart, so
they stay report-only."

### 18. State the Kumu Label rule exactly
R v1.36 trims the Label and takes a leading `+`/`-` (`excel_import_helpers.R:38-41`).
SESPy does not strip and also accepts U+2212 (`excel_import.py:120-128`,
docstring "not stripped, as R" is now stale). **Fix:** "Label, stripped,
starting with `+` gives `+`; starting with `-` or U+2212 gives `-` (U+2212 is a
SESPy extension); anything else is unsigned (today it gives `+`)."

### 19. `detect_polarity` (public) changes too; specify both signatures
Tests import `connection_scorer.detect_polarity` (`tests/test_connection_polarity.py:15,25-28`).
**Fix:** "`detect_polarity(...) -> str | None` (sign only, as R);
`_polarity_from_match(kb) -> tuple[str | None, str]`." Also update
`docs/parity/k1b/R_SCORER_NOTES.md`/`SESPY_SCORER_NOTES.md`, which describe the
heuristic layers.

### 20. Rating polarity
`Rating.polarity` defaults to `+` (`data_structure.py:147`), and loaded
ratings are not validated (`persistent_storage.py` checks only connection
fields). **Fix:** either add `+`/`-` validation for rating polarity on load,
with the same null handling as #2, or say explicitly that it is out of scope.

### 21. Name the fate of `CONNECTION_POLARITY_LABELS` and the `link_rules` docstring
After the change its only users (`isa_data_entry.py:25,91`,
`rate_connections.py:15,195`) move to translated keys. MosaicSES does not import
it. **Fix:** "Delete `CONNECTION_POLARITY_LABELS`." Update the
`link_rules.py:1-2` docstring ("seed its default polarity") and the
`constants.py:203-210` comment if `default_polarity` goes.

### 22. Translation keys: say how R's wording is brought over
R's keys (`common.choices.polarity_reinforcing/_opposing`,
`common.polarity.choose_sign`, `from_source`, `affects`, `sign_dialog_title`,
`left_out_unsigned`) are outside the sync's `translations/modules/` subset
mechanism (`r_template_catalogue.py:_TR_PREFIX`). **Fix:** "Hand-copied into
`sespy/translations` under SESPy key names, with a test that the English (or
all 9) strings equal R v1.36.3's", or extend the subset list. Say which.

### 23. Manual and screenshots
`docs/MANUAL.md` describes automatic signs at L148 ("polarity rules"), L150,
L160 ("Polarity (+ reinforcing or − opposing)"), L166 (rule pre-fill, which is
removed) and L190. **Fix:** list these sections, and add "rerun
`tests/make_docs_screenshots.py`" to §Release.

### 24. Excel Cancel semantics
The import replaces the whole project (`import_data.py:252`). "Cancel imports
everything else" reads like "abort" to many users. **Fix:** label the two
buttons explicitly ("Import without these N links" / "Back"), or say that R's
dialog Cancel means "leave those out" (`sign_choice_module.R:7-8`) and SESPy
copies that meaning.
