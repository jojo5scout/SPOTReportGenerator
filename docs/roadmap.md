# Roadmap

Milestones are worked on in order. Each task has a roadmap id (`R01`, `R02`, …). When a
task becomes a GitHub issue, the issue title starts with its roadmap id; GitHub's own
issue numbers are independent of these ids. Acceptance criteria are the definition of
done. Ids are never renumbered: a task added later gets the next free id and is placed
where it belongs, so ids are not always in reading order.

---

## M0 Foundation

### R01 Repository skeleton
- `pyproject.toml` (uv, Python 3.12, package `spot_report` under `src/`, console script
  `spot-report`), `README.md`, `LICENSE` (AGPL-3.0).
- **Done when:** `uv sync` works on a fresh clone; `uv run spot-report --help` prints
  usage.

### R02 Ignore rules and data guard
- Extend `.gitignore` (archive directory, SQLite files). JSON files are **not** ignored
  globally, because fixtures and manifests are legitimate JSON.
- Data guard script: rejects data files (`*.xlsx`, `*.xls`, `*.csv`, `*.sqlite`, …)
  outside `tests/fixtures/` and `examples/content-demo/`. Runs as a pre-commit hook.
- Name check (pre-commit only): rejects tracked files containing a name from a local,
  untracked denylist, so the names themselves are never committed.
- **Done when:** committing a dummy `.xlsx` in `src/` is rejected; committing a fixture
  in `tests/fixtures/` is allowed; a denylisted word in a file is rejected.

### R03 Lint, format and tests
- ruff (lint + format) and pytest configured in `pyproject.toml`; one trivial test.
- **Done when:** `uv run ruff check .` and `uv run pytest` pass.

### R04 Continuous integration
- GitHub Actions workflow: install uv and Pango, run ruff, the data guard (without the
  local name check) and pytest on every push and pull request.
- **Done when:** a pull request shows green checks; a pull request adding a data file
  in `src/` fails.

### R05 Contribution basics
- Issue templates (bug, feature), pull request template with checklist (tests, docs,
  hard rules), `CONTRIBUTING.md` summarising the conventions from `CLAUDE.md`.
- **Done when:** templates appear when opening an issue or pull request.

---

## M1 Ingest and validation

### R06 Synthetic fixtures
- Add a selection of the existing synthetic datasets (path in `CLAUDE.local.md`) to
  `tests/fixtures/`. Check that headings are question codes and that no question or
  answer texts are contained.
- `tests/fixtures/README.md` describes each dataset and what it is meant to test.
- **Done when:** fixtures are committed and a test loads each of them.

### R07 Questionnaire spec
- `questionnaire/specs/2026.1.yaml`: for every item its column code, answer codes,
  scale range and the score it belongs to, and which columns are multi-select options
  (empty = not selected, architecture D12). No item texts. Display conditions are not
  modelled.
- `spec.py` loads a spec by version and gives typed access
  (e.g. `spec.scale("PHQ9").columns`).
- **Done when:** all column codes used by the previous program are covered; a test
  checks the spec against every fixture.

### R08 Manifest and readers
- Manifest model (schema version 1, architecture §3) with validation; `fieldwork_end`
  required; optional `responses.counts`.
- Readers for LimeSurvey CSV (`code`/`short`) and XLSX, both returning the same
  normalised DataFrame (codes stripped, numeric scales as numbers, empty → NA).
- The CSV format (delimiter, encoding, BOM, heading format) is taken from the CSV
  exports with dummy answers in the synthetic data folder named in `CLAUDE.local.md`.
  They are used only to read off the format: neither the files nor their headings are
  copied into the repository. CSV test fixtures are generated from the XLSX fixtures in
  that format.
- **Done when:** the same dataset as CSV and XLSX produces identical DataFrames.

### R09 Validation
- Structural checks only: required columns present, answer codes within the allowed set
  (including numeric values within range), duplicate response ids, file readable in the
  expected format. Findings contain column code, rule and count, never response values
  or row contents.
- Empty cells are never a finding, neither error nor warning, including a column that
  is empty for every respondent (architecture D12).
- `spot-report validate <bundle>` prints the findings; exit code 3 on errors.
- **Done when:** a fixture with injected errors produces the expected findings; a
  fixture with empty cells, including a column empty for every respondent, produces no
  findings.

### R10 Bundle archive
- Successful runs copy the bundle to `SPOT_ARCHIVE_DIR/<school>/<wave>/<seq>/`. An
  existing copy is never overwritten; a new bundle for the same school and wave gets the
  next sequence number (architecture D13).
- **Done when:** a test run produces the archive copy; a second run for the same school
  and wave adds `002/` and leaves `001/` unchanged; nothing is written inside the
  repository.

---

## M2 Metrics

### R11 Metric types and registry
- `Proportion`, `Summary`, `Distribution` with `n_missing` (architecture §6.1), JSON
  round trip, `MetricSet`, registry with metadata per id, id pattern validation.
- Fixed conventions: SD `ddof=1`, NumPy/pandas default quantiles.
- **Done when:** round-trip tests pass for every type; invalid ids are rejected.

### R12 Derived features
- `features.py`: PHQ-9 and GAD-7 sum scores and severity buckets, cut-off flags,
  "burdened" flag, diagnosis yes/no, any treatment, RES sum score, SBI subscale sums.
- Empty cells as in architecture D12, without errors, warnings or log messages:
  - multi-select option empty → not selected; the respondent stays in the denominator;
  - any other question empty → not shown; the respondent is left out of that
    question's denominator;
  - a scale score is computed only if all its items are present, otherwise it is
    missing for that respondent.
- No display conditions are modelled.
- **Done when:** unit tests cover complete responses, a scale with one empty item
  (score missing, no error), an empty multi-select option (counted as not selected) and
  an empty follow-up question (excluded from its denominator).

### R13 Legacy parity baseline
- Run the previous program locally (path in `CLAUDE.local.md`) on every fixture and
  store its data-derived numbers as `tests/fixtures/expected/<dataset>.json`. No
  reference values from literature. Keys that contain the real name of an aliased
  instrument (the previous program uses it in variable names) are renamed to the
  alias.
- **Done when:** the expected files exist and a helper loads them in tests.

### R14 – R21 Domain metrics (one task each)
- R14 demography · R15 diagnoses, help sources and treatment (incl. pattern counts for
  the help-source chart) · R16 absences · R17 symptoms (PHQ-9, GAD-7, combined, item 9,
  impairment) · R18 association (symptoms × diagnosis, by school level) · R19 stigma
  (STIG) · R20 burnout (SBI) · R21 resilience (RES)
- **Done when (each):** unit tests pass and the legacy parity test for that domain
  passes, or every deviation is documented as an intentional fix in the pull request.

---

## M3 Snapshot store

### R22 SQLite store
- Schema from architecture §6.4, `save_snapshot`, `load_snapshot`,
  `list_waves(school)` ordered by `fieldwork_end`, upsert behaviour, schema version table
  for future migrations.
- **Done when:** save → load round trip is lossless; running twice for the same wave
  keeps one snapshot; wave order is by `fieldwork_end`.

### R23 Snapshot CLI
- `spot-report snapshot list` and `spot-report snapshot export`.
- **Done when:** export of a stored fixture snapshot produces readable JSON.

---

## M4/M5 Report v3

The initial report follows the report v3 template (ADR 0005). M4 (presentation
foundation) and M5 (initial report) are planned together in five stages, worked on in
order; tasks inside a stage may run in parallel where noted. The tasks R24 to R29, R38,
R39 and R51 keep their ids with a v3 scope; R30 to R37 are replaced (see the end of this
milestone); the new tasks are R53 to R81. ADR 0005 and ADR 0006 are accepted; the
answers Q0 to Q15 of ADR 0005 §4 are referenced where a task follows one of them.

**Parallel work.** Two tasks may run at the same time only if they change no file in
common. These files count as shared, so a task that changes one of them runs alone:
`metrics/registry.py`, `metrics/domains.py`, `questionnaire/spec.py` and
`questionnaire/specs/*.yaml`, `features.py`, `tests/fixtures/expected/known_deviations.yaml`,
`present/context.py`, `templates/base.html` and `docs/architecture.md` (a task that only
follows the planned state of the architecture does not change it).

**Common acceptance for every task:** `uv run ruff check .` and `uv run pytest` pass; no
report texts, item texts, reference values or real instrument names in tracked files;
architecture updated where the task deviates from it.

### Stage 1: Questionnaire 2026.2 and fixtures

#### R53 Spec format extensions
- `questionnaire/spec.py`: optional `no_answer_code` next to `yes_code` (yes code then
  one of three codes); `reverse` columns in a scale; optional metadata columns; a
  `language` entry naming an analysed metadata column and its codes; code `groups` in
  multi-select and single-choice questions; an item offset per scale (Q7).
  Validation checks the language codes like single-choice codes (ADR 0005 §3.6).
- **Done when:** each extension is accepted and each malformed variant rejected in unit
  tests with hand-made mappings; spec 2026.1 loads unchanged.
- **Depends on:** ADR 0005. **Parallel:** no (spec).

#### R54 Spec 2026.2 and adjustments to 2026.1
- `specs/2026.2.yaml` as in ADR 0005 appendix A.3, which follows the corrected survey
  structure of 2026-12-05 (date-stamped; `startdate` and `datestamp` are optional
  metadata that no metric reads); spec 2026.1 gets the STIG `reverse` (Q6) and the SBI
  offset (Q7). Codes and scoring rules only.
- **Done when:** both specs load; tests check the codes, ranges, groups and reversed
  columns of A.3; `available_versions()` lists both.
- **Depends on:** R53. **Parallel:** no (spec).

#### R55 Fixtures for questionnaire 2026.2
- `tools/import_synthetic.py`: reads a synthetic CSV from the folder named in
  `CLAUDE.local.md`, checks that headings are codes of spec 2026.2 and cells are codes
  or values within the spec, replaces every filled free-text cell (`HELPALL[other]`,
  `DIAGQ1[other]`, `DIAGQ3[other]`, `ANGE2`) by one short neutral token, so fill
  counts stay, and writes the fixture. The source file is never copied as is. The
  600-response source is the fully synthetic dataset of the design's example pages
  (Q4); the token replacement applies to it all the same.
- A 600-response fixture and a small-school fixture derived from it deterministically:
  fewer than 10 respondents in some level × gender cells, a "diverse" group below 10,
  cells with 0 and with 1 to 4 respondents, "prefer not to answer" answers.
- CSV is the source format of these fixtures; `tests/fixtures/README.md` and
  `tests/test_fixtures.py` cover them; a test validates every 2026.2 fixture against
  the spec without findings.
- **Done when:** the fixtures are committed, load through the production readers and
  validate; the import tool has a `--check` mode and a unit test on a hand-made file.
- **Depends on:** R54. **Parallel:** with R56.

#### R56 Features for 2026.2
- `features.py`: `diagnosis` stays "`DIAGQ0` is yes" (`False` for no and for "prefer not
  to answer", ADR 0005 §2.2); new `burden_group` (`nonburdened`, `burdened_diagnosed`,
  `burdened_not_diagnosed`; `NA` when `burdened` or `DIAGQ0` is undetermined); new
  `help_sought` (`HELPNEED` is the yes code); reversed STIG items and SBI sums from the
  spec (reverse, offset), through one helper that metrics reuse.
- **Done when:** unit tests cover every new or changed column for 2026.1 and 2026.2,
  including empty and "prefer not to answer" answers; legacy parity on the 2026.1
  fixtures still passes.
- **Depends on:** R54. **Parallel:** with R55.

### Stage 2: Metrics

Every metric task: the ids of ADR 0005 appendix A.1 for its domain are registered and
computed (for 2026.1 too where the inputs exist), with the populations of architecture
§6.2.1; each new id has a unit test on a hand-made DataFrame, including subgroups and
`n_missing`; legacy parity on the 2026.1 fixtures passes or the deviation is recorded
in `known_deviations.yaml`; the numbers on the 600-response fixture match the prototype
baseline of R58 or the difference is documented. Only metrics that the template, its
figures or its appendix use are added (ADR 0005 §3.15).

#### R57 Subgroups and new domains
- `metrics/subgroups.py`: the standard subgroup suffixes and populations of
  architecture §6.2.1 as pure functions (mask and `n_missing` per suffix), used by all
  domains. Empty modules `metrics/help.py` and `metrics/wishes.py` registered in
  `DOMAINS`, so that the later domain tasks do not touch `domains.py`.
  `MetricDefinition` gets `comparable_since` (Q8).
- **Done when:** unit tests cover every suffix on a hand-made table, including `NA` in
  `burdened` and `DIAGQ0`; the registry for both specs builds.
- **Depends on:** R56. **Parallel:** no (domains, registry).

#### R81 Remove metrics the report does not use
- Delete the ids listed in ADR 0005 §3.15 with their code, registry entries and tests;
  then `PatternCounts`, `top_patterns` and `metrics.stats.box_whiskers`, which lose their
  last user (the `pattern_counts` kind in the store schema comment and the store tests
  included). Deleted, not commented out; no migration (no snapshot stored yet). Where it
  is unclear whether code is still needed, it is commented out with a comment that says
  why, and the pull request lists those places.
- Parity tests of removed ids are deleted and their entries in `known_deviations.yaml`
  removed; the legacy expected files stay as generated. ADR 0003 is already marked as
  superseded.
- **Done when:** none of the removed ids, types or helpers appears in `src/` or `tests/`
  outside such marked comments;
  the registry for spec 2026.1 builds; the remaining legacy parity checks pass.
- **Depends on:** R57. **Parallel:** with R58 only; runs before R59–R68 (registry,
  domain modules, `known_deviations.yaml`).

#### R58 Prototype baseline for questionnaire 2026.2
- `tools/prototype_baseline.py`, like `tools/legacy_baseline.py`: runs the prototype
  scripts read-only on the 600-response fixture and writes their numbers to
  `tests/fixtures/expected/` (ADR 0005 §3.18). Only values computed from the data
  (counts, shares, means, SDs); nothing from `wish_mentions()` or any other assignment of
  free texts; no reference values from the prototype's configuration; keys use the
  aliases only. Not run in CI.
- **Done when:** the expected file exists, passes the name check, and `tests/parity.py`
  can compare with it.
- **Depends on:** R55. **Parallel:** with R81, R59–R68.

#### R59 Demography v3
- `demography.age.summary`, `demography.level_gender.distribution`,
  `demography.language.distribution`, `demography.gender.female.burdened_not_diagnosed`.
- **Depends on:** R81. **Parallel:** with R58, R60–R68.

#### R60 Symptoms v3
- Cut-offs by gender and diagnosis option, `symptoms.combined.burdened.<sub>`,
  `only_phq9` / `only_gad7` / `both`, `symptoms.groups.*` with subgroups, impairment by
  burden and diagnosis group, `symptoms.phq9_item9.cutoff1`.
- **Depends on:** R81. **Parallel:** with R58, R59, R61–R68.

#### R61 Help-seeking domain (`help`)
- `help.need.*` (distribution, sought, none) and `help.source.*` / `help.source_group.*`
  for all bases of §6.2.1, option groups from the spec, `NIEM` overriding the other
  sources, a filled `HELPALL[other]` as the source `other` (Q9, D14 as amended by ADR
  0005 §3.7). Known limitation, documented in the metric's docstring and in architecture
  §6.2.1: a tick at "other" without text next to other sources is not stored, so counts
  of `other` are lower bounds. Ids renamed as in ADR 0005 §3.5 (Q10).
- **Depends on:** R81. **Parallel:** with R58–R60, R62–R68.

#### R62 Diagnoses v3
- `diagnoses.diagnosis.distribution`, `diagnoses.treatment.any.diagnosed`, treatment
  options from the spec (`notrn` for 2026.2), `diagnoses.help*` only for specs with
  `DIAGQ2`.
- **Depends on:** R81. **Parallel:** with R58–R61, R63–R68.

#### R63 Association v3
- Category `no_answer` in `association.*.diagnosis_status` for specs with a no-answer
  code in `DIAGQ0` (ADR 0005 §3.9).
- **Depends on:** R81. **Parallel:** with R58–R62, R64–R68.

#### R64 Absences v3
- `absences.absence.reported.<sub>`, `absences.days.distribution.{burdened,nonburdened}`,
  `absences.days.6plus.burdened_not_diagnosed` (population as in Q11); buckets from the
  spec.
- **Depends on:** R81. **Parallel:** with R58–R63, R65–R68.

#### R65 Stigma v3
- Reverse scoring of items 1 and 3 from the spec before every statistic; subgroups
  `.nonburdened` and the crosstab set.
- **Depends on:** R81. **Parallel:** with R58–R64, R66–R68, except R66
  (`known_deviations.yaml`).

#### R66 Burnout v3
- SBI on the 1–6 basis (Q7), subgroups of all three scales (crosstab set and burden
  groups), item summaries `burnout.sbi.item1` to `item9`.
- **Depends on:** R81. **Parallel:** with R58–R64, R67, R68, except R65.

#### R67 Resilience v3
- `resilience.res.total.<sub>` (crosstab set).
- **Depends on:** R81. **Parallel:** with R58–R66, R68.

#### R68 Wishes domain (`wishes`)
- `wishes.suggestion.reported` from `ANGE1`. The free text `ANGE2` is never read.
- **Depends on:** R81. **Parallel:** with R58–R67.

### Stage 3: Presentation foundation

#### R24 Design tokens, CSS and page layout
- `templates/design.toml` with the colours, font sizes and spacing derived from the
  design's `report.css`, rendered into CSS custom properties; every colour of the report,
  charts included, comes from it (Q13; the chart palette is added in R27);
  `templates/css/` with the design's rules (without the canvas block, key-based ids,
  style for `.grouprow`); `@page` A4 with margins 24 / 20 / 22 mm, running header and
  footer with page numbers, cover page without them; Inter and Jost bundled under
  `templates/fonts/` with their OFL licence texts (ADR 0005 appendix A.6).
- **Done when:** a test page with cover, table of contents, chapter head, key-finding
  box, data table, crosstab, figure and callout renders without WeasyPrint warnings;
  both fonts are embedded in the PDF; Johannes approved the test page in the pull
  request.
- **Depends on:** –. **Parallel:** with R25, R26, R69, R71, R51.

#### R25 Formatting, Jinja environment and numbering
- `present/formatting.py` (half-up rounding via `Decimal`, configurable decimal
  separator, German dates), `render/environment.py` (content pack first, then
  `templates/`), numbering of tables and figures with keys: main tables and figures
  in order, appendix E tables `E1`…, fixed numbers A1–A5 untouched, forward references
  resolved by a first pass that collects the keys in order.
- **Done when:** unit tests cover rounding edge cases (`0.5`, `2.5`, `-0.5`), dates and
  a template with a forward reference to an appendix E table.
- **Depends on:** –. **Parallel:** with R24, R26, R69, R71, R51.

#### R26 Privacy layer
- `present/privacy.py`: rule 1 of architecture §9 unchanged (minimum group size 10,
  configuration rejects lower values, no report below 10 respondents, exit code 4) and
  the small-number rule of ADR 0006 (architecture §9 rule 2, already updated).
- **Done when:** tests cover shown and hidden groups, the whole-school threshold, and
  counts 0, 1, 4, 5 and a share that rounds to 0.
- **Depends on:** –. **Parallel:** with R24, R25, R69, R71, R51.

#### R69 Comparison rules A to D
- `present/rules.py`: thresholds of ADR 0005 §2.3 as a frozen dataclass, `cmp_share`,
  `cmp_mean`, `effect`, `effect_value`, `share_phrase` (returns band keys; wording in
  `labels.yaml`). Pure functions on metrics, `None` when a group is below 30.
- **Done when:** unit tests cover every band edge (exactly 5 percentage points, 0.2 SD,
  each band of C and D), groups of 29 and 30, and `n == 0`.
- **Depends on:** –. **Parallel:** with R24, R25, R26, R71, R51.

#### R70 Report macros and filters
- The macros and filters of ADR 0005 appendix A.4 in `templates/macros/` and
  `present/`, all display through `present/formatting.py` and `present/privacy.py`;
  `crosstab`, per-table `<5` footnote state, `gender_sentence`, text helpers, `box`,
  `bibliography`. No Jinja `round`.
- **Done when:** each macro renders in a test template from constructed metric sets,
  including groups below 10, counts of 1 to 4, zero, and comparison results `None`.
- **Depends on:** R25, R26, R69. **Parallel:** with R27, R71, R51.

#### R71 Report inputs
- Loaders with validation for the school configuration (Q1, with the optional
  `cover_photo` of ADR 0005 §3.16; a missing entry or file means cover variant A), the
  canton configuration, the wishes file of the input bundle (Q2, ADR 0005 §3.17),
  `labels.yaml` and `references.yaml`; demo versions with placeholders in
  `examples/content-demo/` (no photo). Errors name the file and the field, never a value
  from the wishes file.
- **Done when:** valid demo inputs load; each malformed variant gives a clear error;
  the wishes file is checked against the number of yes answers to `ANGE1`; a school
  configuration with and without a photo resolves to variant B and A.
- **Depends on:** –. **Parallel:** with R24, R25, R26, R69, R70, R51.

#### R27 Chart style and chart helpers
- `present/charts/style.py`: style from `design.toml` via `matplotlib.rc_context`, fixed
  `svg.hashsalt`, text as paths; helpers for the chart types of the design (grouped
  bars, stacked 100 % bars, dot and dumbbell panels with reference lines, bubble rows,
  horizontal bars) that apply rule 1 and ADR 0006 to labels.
- Proposes the chart palette in `design.toml`, derived from `report.css` (the
  prototype's colours were placeholders): series colours, girls and boys, with and
  without elevated burden, reference lines; legible in greyscale print.
- **Done when:** each helper renders inside the test page with matching fonts and
  colours; the same input gives byte-identical SVGs; Johannes approved the palette on
  the test page in the pull request.
- **Depends on:** R24, R26. **Parallel:** with R70, R71, R51.

#### R28 PDF pipeline, `build` and demo content pack
- `render/pdf.py`, `spot-report build` end to end (bundle or single file), outputs and
  exit codes of architecture §11, `result.json`, archive and store as in ADR 0004,
  `--report-date` for reproducible output, `--draft` (Q15: draft marker on the cover,
  placeholder in chapter 8), the optional `wishes.yaml` of the bundle and exit code 3
  when `ANGE1` has yes answers, no wishes file is given and `--draft` is not set (ADR 0005
  §3.17), refusal of questionnaire versions before 2026.2 (Q5); `examples/content-demo/`
  with one placeholder chapter.
- **Done when:** CI renders the demo report from a 2026.2 fixture without warnings, as
  draft and as final report; exit codes 3, 4 and 5 are tested, including the missing
  wishes file.
- **Depends on:** R24, R25, R26, R71. **Parallel:** with R27, R70, R51.

#### R29 Report definition and context
- `reports/initial.py`: chapters 1 to 9 and appendices A to F, one template per
  chapter, table of contents from the headings; `present/context.py` builds the whole
  template context once (metrics, school, wave, contact, references, wishes, rules,
  labels, configuration), so that chapter tasks need not change it.
- **Done when:** the demo report renders every chapter heading and the table of
  contents with page numbers; a test checks that the context has every key the
  template list of ADR 0005 appendix A.5 names.
- **Depends on:** R28, R70, stage 2. **Parallel:** with R27, R51.

#### R51 Content pack v3 (private repository)
- Work happens in the private content pack repository (path in `CLAUDE.local.md`), not
  in this repository: `labels.yaml`, `references.yaml` (current values from the
  template's variable list and its appendix C comment, full citations from the
  reference notes, the SBI validation study added, a withdrawn study removed),
  `pack.yaml`, canton configuration, the logo, and the structure of architecture §8.
  The chapter templates follow in stage 4.
- Nothing from the content pack is copied into this repository.
- **Done when:** the files load with the loaders of R71, and Johannes has reviewed them.
  Until then no report uses them (D15).
- Each school with a cover photo gets `schools/<school_id>/cover.jpg` and the
  `cover_photo` entry; photos stay in the private repository.
- **Depends on:** loaders of R71 for the check. **Parallel:** with every stage 3 task.

### Stage 4: Figures and chapter templates

Every chapter task: the chapter template in the content pack (pull request in the
private repository) and a placeholder version in `examples/content-demo/`, both with the
classes and structure of the design pages; render tests with constructed metric sets for
every text variant (each comparison result including `None`, small-number branches);
the chapter renders with real content locally from the 600-response fixture and with
placeholders in CI without warnings. Figures are built from metrics only (ADR 0005
appendix A.2). Errors of the template are corrected while writing the chapter templates
(ADR 0005 §3.19); each task lists those it corrects, and the pull request names every
correction.

#### R72 Figures 1, 2 and 5
- Grouped bars by level and gender (figure 1), stacked bars of help-seeking by group
  (figure 2) and of absence days by group (figure 5).
- **Depends on:** R27, R60, R61, R64. **Parallel:** with R73–R80, R39.

#### R73 Figures 4, 6 and 7
- Dumbbell of the STIG means (figure 4), dot panels of SBI (figure 6) and RES
  (figure 7) with reference lines from `references.yaml`.
- **Depends on:** R27, R65, R66, R67, R51. **Parallel:** with R72, R74–R80, R39.

#### R74 Figures 3 and 8
- Bubble rows of help sources by burden group (figure 3); bars of wish categories from
  the wishes file (figure 8).
- Template corrections (also for R72): the template's lists of metrics behind figures 2
  and 3 lack two ids (ADR 0005 appendix A.2); the figures use the complete set.
- **Depends on:** R27, R61, R71. **Parallel:** with R72, R73, R75–R80, R39.

#### R75 Cover, table of contents and chapters 1 to 3
- Cover in both variants in `templates/`: B with the school's photo, A without; the
  generator picks A when the photo is missing (Q3, ADR 0005 §3.16); the demo pack shows
  A. Core results on one page with the selection note, introduction, participation and
  demography (participation rate per level, level × gender table).
- Template corrections: `demography.level_gender.count` becomes
  `demography.level_gender.distribution` (ADR 0005 §3.5); the Jinja `round` in the core
  results is replaced by formatting filters; the `date` filter it uses is added to the
  macro list.
- **Depends on:** R29, R59, R60, R61, R64, R65, R67. **Parallel:** with R72–R74,
  R76–R80, R39.

#### R76 Chapter 4
- Psychological burden: PHQ-9, GAD-7, combined groups with figure 1 and the group
  profile table, impairment, PHQ-9 item 9 with the support box.
- Template corrections: the severity categories of table 3 use the codes of the
  metrics, not score ranges written as keys; the help-source ids of table 4 and its
  text variable follow the renames of ADR 0005 §3.5
  (`help.source_group.school.burdened_diagnosed_all` / `_not_diagnosed_all`).
- **Depends on:** R29, R60, R61, R64, R72. **Parallel:** with R72–R75, R77–R80, R39.

#### R77 Chapter 5
- Help-seeking, help sources, diagnoses and treatment, stigma; figures 2, 3 and 4.
- Template corrections: the association sum in section 5.3 adds the categories of the
  partition including `no_answer` correctly (ADR 0005 §3.9); counts go through the
  small-number filter; the `lt5` filter it uses is added to the macro list.
- **Depends on:** R29, R61, R62, R63, R65, R72, R73, R74. **Parallel:** with R72–R76,
  R78–R80, R39.

#### R78 Chapters 6 and 7
- Absences with figure 5, school burnout with figure 6 and reference comparison,
  resilience with figure 7 and reference comparison.
- Template corrections: the Jinja `round` of the reference comparisons is replaced by
  formatting filters; the case "difference 0.0" of the two comparison sentences that the
  template notes as not handled gets its own variant.
- **Depends on:** R29, R64, R66, R67, R72, R73. **Parallel:** with R72–R77, R79, R80,
  R39.

#### R79 Chapters 8 and 9
- Wishes from the wishes file with figure 8 and its table; conclusion, support
  contacts and specialist services from the school and canton configuration. In a draft
  (`--draft` without wishes file) chapter 8 shows the placeholder.
- Template corrections: the persons with text and the number of mentions are printed
  raw in the template; they go through the small-number filter (ADR 0006 item 4).
- **Depends on:** R29, R68, R71, R74. **Parallel:** with R72–R78, R80, R39.

#### R80 Appendices A, B, D and E
- Methods (including the comparison and small-number rules), instruments, item-level
  tables A2 to A5, appendix E tables E1 to E11 with `crosstab`.
- Template corrections: raw counts in A4, A5 and E3 go through the small-number filter;
  the association sum of E3 as in R77; the `help_label` filter it uses is added to the
  macro list.
- **Depends on:** R29, stage 2. **Parallel:** with R72–R79, R39.

#### R39 References appendix (appendices C and F)
- Table A1 and the bibliography generated from `references.yaml`; every reference value
  shown in the report has a row in A1 and a bibliography entry.
- **Done when:** a test fails if a reference key used by a template has no entry.
- **Depends on:** R29, R51. **Parallel:** with R72–R80.

### Stage 5: Full pass

#### R38 Full pass against the design pages
- Render the complete report from the 600-response fixture with the reviewed content
  pack and compare it page by page with the 34 design pages: layout, page breaks,
  numbering (tables 1–12, figures 1–8, A1–A5, E1–E11), cross-references, figures, and
  the numbers (the fixture is the dataset of the example pages, Q4).
- **Done when:** the differences are fixed or accepted, and Johannes approved the
  report.
- **Depends on:** stage 4.

### R30 – R37 (replaced)
- The per-domain section tasks of the previous report (charts as in the previous
  report, including the burnout/resilience scatter plot) are replaced by R72 to R80 and
  R39 (ADR 0005). The ids are not reused.

---

## M6 References appendix

R39 moved to M4/M5 stage 4 (appendices C and F of report v3).

---

## M7 Production on the server

The automation script lives in its own repository (architecture §2.1). Tasks R40–R42
and R52 are carried out there, not in this repository. The old Word-based generator
stays in use until the new report has been approved (R38) and free-text answers reach
SPOT separately (R52).

### R40 Automation script under version control
- Put `spot_automation.py` into its own private repository. Move hard-coded e-mail
  addresses and paths into the existing secrets/env files.
- **Done when:** the script runs unchanged on the server from the repository checkout.

### R41 Survey registry and bundle creation
- `surveys.yaml` registry (architecture §2.2) with a validation on load.
- Export as CSV instead of XLS; write an input bundle with `manifest.json` (school and
  wave from the registry, fieldwork dates from `startdate`/`expires`, counts from
  `get_summary`). `wave.fieldwork_start` is optional for the generator, but the script
  always writes it: the report then names the whole period.
- The fieldwork dates come from these API calls. Surveys before 2026-12-05 are not
  date-stamped, so their responses carry no usable start or submit times (ADR 0004);
  the corrected 2026 survey is date-stamped, but the generator never reads those
  columns (ADR 0005 §3.6).
- Expired survey without registry entry: one error e-mail, then skipped silently
  (state flag), no daily repetition.
- **Done when:** for a registered test survey (`TEST_SID`), the script writes a bundle
  that `spot-report validate` accepts.

### R52 Free-text answers for manual review
- The automation script writes the free-text answers of a survey to a separate file
  for manual review by SPOT (architecture D14). The previous report contained them, so
  this must work before the new generator replaces the old one.
- The file never goes to `spot-report`, into a log or into any repository. Its format
  is decided in this task; it reaches SPOT by e-mail together with the draft report
  (R42).
- Report v3 (ADR 0005 §3.17, architecture §2.1): SPOT reviews the `ANGE2` answers and
  writes `wishes.yaml` (categories, mentions, paraphrased examples), which SPOT copies
  into the bundle on the server (`scp`); the raw free-text file itself never reaches
  `build`.
- **Done when:** for a registered test survey (`TEST_SID`), the script produces the
  free-text file next to the bundle and e-mails it to SPOT with the draft.

### R42 Calling the new generator
- Depends on R52: the switch to the new generator happens only once free-text answers
  reach SPOT separately.
- Two runs (architecture §2.1):
  1. At survey expiry the cron run calls `spot-report build <bundle> --out <dir>
     --draft` and e-mails the draft and the free-text file (R52) to SPOT only.
  2. After SPOT has copied `wishes.yaml` into the bundle, SPOT starts the final run by
     hand with a command of the automation script, `--final <SID>` (internally like
     `FORCE_SID`, R43): it calls `build` without `--draft` on the existing bundle,
     without a new export, and e-mails the final report to SPOT only.
- The script never reads incoming e-mails. The report never goes to the school from the
  script: SPOT forwards it. Sending it to the school directly may become an option
  later; it is not part of R42.
- Read `result.json` after each call. Exit code 3 for a missing wishes file in the
  final run produces an error e-mail that names the missing file.
- Set `SPOT_ARCHIVE_DIR` and `SPOT_STORE` explicitly for the call instead of relying on
  the cron environment (ADR 0004).
- Retry only the LimeSurvey export, not the generator; exit codes 3 and 4 are final and
  produce an error e-mail with the message from `result.json`.
- Attach the PDF with MIME type `application/pdf`.
- Switch between old and new generator with one setting, so the old one can stay
  active until R38 is approved.
- **Done when:** for a test survey the cron run e-mails draft and free-text file to
  SPOT; after a wishes file is copied into the bundle, `--final <SID>` e-mails the
  final report to SPOT; `--final` without wishes file reports exit code 3; switching
  back to the old generator works.

### R43 Script robustness
- Timestamps on every log line.
- Top-level error handling: connection failures (e.g. DNS errors) produce a log entry
  and one error e-mail instead of an unhandled traceback.
- Optional `FORCE_SID=<id>` to regenerate the report of one survey on purpose.
- **Done when:** a simulated connection failure is logged with timestamp and reported.

### R44 Server installation of the generator
- Install this program at a path without spaces with uv; Pango, HarfBuzz-Subset
  (`libharfbuzz-subset0`) and fonts; environment variables
  for content pack, store and archive; locations of log, store and archive; backup of
  the SQLite file and the archive.
- **Done when:** the cron job produces a report for a registered test survey on the
  server with the new generator.

---

## M8 Follow-up report

Starts once the content of the follow-up report has been defined with SPOT.

### R45 Content definition (document, not code)
- Which comparisons, which wording, how to handle new or changed questions.

### R46 Comparison engine
- `compare/`: differences between a wave and its predecessor for every comparable
  metric, statistical assessment (method decided in an ADR), handling of missing
  metrics, warning on suspected school-id changes.

### R47 Follow-up report definition and sections
- `reports/followup.py` and content-pack templates.

---

## M9 Response quality checks

Last milestone. Design requirements in architecture §4.1. All logic about missing
answers, display conditions and response cleaning belongs here; until then the input is
assumed to be clean (architecture D12).

### R48 Rule definition (document, not code)
- Which patterns count as implausible (e.g. straight-lining across scales,
  contradictory answers, implausible demographic combinations), agreed with SPOT.
- Rules for missing or inconsistent answers.

### R49 Quality stage
- `quality/` with a versioned rule set; flagged responses excluded from all metrics;
  rule-set version stored with the wave; number of exclusions in the methods section.
- **Done when:** fixtures with injected implausible responses are excluded as expected;
  reports show the number of exclusions.

### R50 Recompute
- `spot-report recompute` rebuilds snapshots from archived bundles, e.g. after the
  quality rules or metric definitions change. It uses the latest archived copy of each
  wave, the one the stored snapshot points to (architecture D13).

---

## Later

- Free-text answers to schools: for the wishes question decided by ADR 0005 (categories
  and paraphrased examples in chapter 8); for any other free text not started until the
  procedure is decided.
- AI summary of free-text answers (requires privacy assessment first).
- Trend charts over three or more waves.
- Dashboard (separate project) reading the SQLite store.
- Publish the automation script once it contains no server-specific configuration.
