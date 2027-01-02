# Architecture

This document describes how SPOTReportGenerator is built and why. It is the reference
for all implementation work. If code and this document disagree, either the code is
wrong or this document must be updated in the same pull request.

## 1. Purpose and scope

SPOT is an anonymous survey on the mental health of upper secondary school students.
After a school has completed a survey wave, its school leadership receives a written
report. This program turns the survey responses of one school and one wave into that
report as a PDF.

There are two report types:

- **Initial report** (`initial`): the first wave at a school. Results are put into
  context with published reference values.
- **Follow-up report** (`followup`): every later wave. Results are compared with the
  school's own earlier waves.

Both types share all computation and rendering infrastructure but have their own
structure, templates and texts.

### Out of scope

- **Talking to LimeSurvey.** The program never calls the LimeSurvey API. The
  automation script on the server (section 2) detects finished surveys, exports the
  responses and calls this program with an input bundle (section 3).
- **Delivering reports.** The program writes files. The automation script e-mails a
  draft report to SPOT; after the review of the free texts SPOT builds the final report
  and forwards it to the school (section 2.1).
- **Free-text answers.** The program ignores their content; it only uses whether the
  "other" text of `DIAGQ1` to `DIAGQ3` is filled (D14). The automation script writes
  the free-text answers to a separate file that SPOT reviews manually. For the wishes
  question, SPOT's review produces a wishes file (categories, mentions, paraphrased
  examples) that the report shows (section 8, ADR 0005); how other reviewed answers
  are passed on to schools is not decided (section 14).
- **The web dashboard.** It is a separate project that will read the same SQLite
  store (section 6).

## 2. System context

```
 LimeSurvey ──API──▶ automation script (cron, separate repository)
                         │  reads survey registry, writes input bundle, then calls:
                         ▼
              spot-report build <bundle> --out <dir>
                         │
        ┌────────────┬───┴────────────┬────────────────┬─────────────┐
        ▼            ▼                ▼                ▼             ▼
   report PDF   result.json   snapshot in SQLite   archived bundle   run log
                         │
                         ▼
        automation script e-mails the draft PDF and the free-text file to SPOT
```

The program is a command-line tool. It runs on a developer laptop during development
and on the SPOT server in production. It must behave identically in both places.

### 2.1 The automation script

`spot_automation.py` runs on the server via cron and lives in its own repository (it
contains server-specific configuration). Its current behaviour:

- Lists all surveys (`list_surveys`) and reads their status from `active`, `startdate`
  and `expires` (`get_survey_properties`).
- Processes a survey **once**, when its status is `expired` (end date reached) and no
  report has been generated yet. Progress is kept in `evaluation_state.json`.
- Exports complete responses with question codes and answer codes
  (`export_responses`, headings `code`, responses `short`).
- Writes the free-text answers of the survey to a separate file for manual review by
  SPOT (planned, roadmap R52, D14). This program never uses their content.
- Calls the report generator with `--draft`, then e-mails the draft report and the
  free-text file to SPOT only, and sends an error e-mail on failure (planned, R42).
- `--final <SID>`, started by hand, builds the final report of one survey from its
  existing bundle (planned, R42).
- `TEST_SID=<id>` processes a single survey for testing.

One LimeSurvey survey corresponds to exactly one school and one wave. The changes the
script needs for this program are tracked in milestone M7 of the roadmap.

**Draft and final report** (ADR 0005 §3.17). A report never goes to a school straight
from the automated run:

1. The cron run builds a **draft** (`build --draft`): all chapters except the wishes,
   which show a placeholder, and a draft marker on the cover. It archives the bundle and
   stores the snapshot like any run.
2. SPOT reviews the free-text file, assigns the wishes answers to categories and writes
   `wishes.yaml` (section 8): numbers of mentions and paraphrased examples, never
   original answers.
3. SPOT copies `wishes.yaml` into the bundle on the server (`scp`; named in the
   manifest) and starts the final run by hand with the automation script's
   `--final <SID>`, which calls `build` without `--draft` on the existing bundle. This
   **final** report is archived as the next sequence number of the wave (D13), replaces
   the wave's snapshot (same numbers) and is e-mailed to SPOT only; SPOT forwards it to
   the school.

The script never reads incoming e-mails and never sends a report to a school. Direct
delivery to the school may become an option later.

`build` without `--draft` stops with exit code 3 when `ANGE1` has yes answers and the
bundle has no wishes file.

### 2.2 Survey registry

LimeSurvey does not know which school a survey belongs to. The automation script
therefore reads a **survey registry**, a small file maintained by hand on the server
whenever a new survey is set up:

```yaml
# surveys.yaml next to the automation script (not in any public repository)
515973:
  school_id: gym-example
  school_name: Gymnasium Beispiel
  wave: "2026"
  questionnaire_version: "2026.1"
```

An expired survey without a registry entry is not processed; the script sends one error
e-mail asking for the entry. Test surveys are simply not registered.

The wave label is for display and identification only (unique per school). The order
of waves, e.g. "the wave before this one" for a follow-up report, always comes from
`fieldwork_end`, never from the label. A school that takes part twice in one school
year gets a suffixed label such as `2026-27-2` (ADR 0004).

## 3. Input bundle

The cron script hands over a directory, the **input bundle**:

```
bundle/
├── manifest.json
├── responses.csv        # or responses.xlsx
└── wishes.yaml          # optional; added by SPOT for the final report (section 2.1)
```

`manifest.json` (schema version 1, draft):

```json
{
  "schema_version": 1,
  "school": { "id": "gym-example", "name": "Gymnasium Beispiel" },
  "wave": {
    "label": "2026",
    "fieldwork_start": "2026-04-20",
    "fieldwork_end": "2026-05-15"
  },
  "survey": { "limesurvey_id": 123456, "questionnaire_version": "2026.1" },
  "responses": { "file": "responses.csv", "format": "csv" }
}
```

Where the values come from:

| Field | Source |
|---|---|
| `school.*`, `wave.label`, `survey.questionnaire_version` | survey registry (section 2.2) |
| `wave.fieldwork_start`, `wave.fieldwork_end` | LimeSurvey survey properties `startdate` and `expires` (date part) |
| `survey.limesurvey_id` | LimeSurvey survey id |
| `responses.counts` (optional) | LimeSurvey `get_summary`: completed and incomplete responses, for the methods section |

The survey of questionnaire 2026.1 is not date-stamped, so its responses carry no usable
timestamps (`startdate` and `datestamp` are empty, `submitdate` holds no real time). The
survey of 2026.2 is date-stamped since 2026-12-05, but the program still never reads
response timestamps: the fieldwork dates come only from the survey properties via the
LimeSurvey API (ADR 0004, ADR 0005 §3.6).

`fieldwork_end` is required: it defines the order of waves (section 7).
`fieldwork_start` is optional; without it the cover and the methods appendix name only
the end. The automation script always sets it (roadmap R41). Optional
`responses.counts`:

```json
"responses": { "file": "responses.csv", "format": "csv",
               "counts": { "completed": 287, "incomplete": 41 } }
```

Optional `wishes` (ADR 0005 §3.17; a manifest field added without a schema version
change, because older manifests stay valid; `ingest/manifest.py`, `ingest/wishes.py`):

```json
"wishes": { "file": "wishes.yaml" }
```

Rules for the responses file:

- Column headings are **question codes** (e.g. `PHQ9[PHQQ1]`), never question texts.
- Cell values are **answer codes** (e.g. `0`–`3`, `M`, `Gym1`, `Y`), never answer texts.
- The file contains **complete responses only**. Selecting them is the job of the cron
  script (LimeSurvey export with completion status `complete`).
- **Empty cells** are never an error and never a warning (D12). Until the quality stage
  exists (section 4.1), responses are assumed to be clean, and an empty cell has exactly
  two meanings:
  - **multi-select option** (marked in the questionnaire spec): the option was not
    selected; the respondent stays in the denominator;
  - **any other question**: the question was not shown to this respondent because a
    display condition was not met; the respondent is left out of that question's
    denominator.

  The program does not model display conditions anywhere.
- Supported formats: CSV as produced by the LimeSurvey RemoteControl `export_responses`
  call (headings `code`, responses `short`), and XLSX with the same structure (used by
  the existing synthetic datasets).

Reading (`ingest/readers.py`) turns both formats into the same DataFrame. The CSV is
UTF-8 (a BOM is tolerated), comma-separated, with one heading row of question codes
and one row per response. Headings and cells are stripped; empty or whitespace-only
cells become `NA` and nothing else is interpreted (D12). Response id and numeric
columns of the questionnaire spec are `Int64`, all other columns `string`. A numeric
column with a value that is not an integer stays `string` with the raw text, so that
validation can report it by column code and count (`unconverted_columns`); values are
never silently turned into `NA`. Format details: ADR 0001.

Validation (`ingest/validate.py`) checks structure only, against the questionnaire spec.
All findings are errors; each has a rule, a column code and a count of offending cells
(never a value, an id or a row):

| Rule | Meaning |
|---|---|
| `missing_column` | a required column of the spec is absent (optional columns may be) |
| `invalid_code` | single-choice cell not among the allowed codes, or a cell of the spec's language column not among its language codes |
| `invalid_marker` | multi-select option cell not equal to the `selected` code |
| `out_of_range` | numeric cell outside the inclusive range of the spec |
| `not_an_integer` | numeric cell that is not an integer (column left as text by the reader) |
| `duplicate_id`, `empty_id` | response id repeated (rows repeating an earlier id) or missing |
| `unreadable_file`, `invalid_manifest`, `unknown_version` | the bundle cannot be read; the message is the reason from the reader and contains no cell values |

Empty cells are never counted by any rule, not even in a column that is empty for every
respondent (D12). Free-text columns, metadata (except the response id and the language
column, ADR 0005 §3.6) and columns the spec does not know are not value-checked; an
unknown column is not a finding.
`spot-report validate <bundle>` prints one line per finding and exits with code 3 if
there is an error.

For local development, `spot-report build` also accepts a single responses file plus
`--school`, `--wave`, `--fieldwork-end` and `--questionnaire-version` options instead of
a bundle, optionally with `--fieldwork-start`, `--school-name` and `--wishes` (synopsis
in section 11).

### Questionnaire spec

Reading, validation, features and metrics take every column and answer code from the
questionnaire spec of the bundle's `questionnaire_version`: one YAML file per version in
`questionnaire/specs/` (`2026.1.yaml`, `2026.2.yaml`), loaded and checked by
`questionnaire/spec.py` (`load_spec`; unknown keys, codes or columns are a `SpecError`).
A spec holds codes and scoring rules only, never item texts or labels (those are in the
content pack, section 8), and it does not model display conditions (D12). Top-level
keys:

| Key | Meaning |
|---|---|
| `version` | the questionnaire version, equal to the file name (e.g. `"2026.2"`) |
| `response_id` | the metadata column that identifies a response (`id`) |
| `metadata` | LimeSurvey system columns that must be present; never analysed, except the language column |
| `optional_metadata` | metadata columns that may be absent from a file (2026.2: `startdate`, `datestamp`, present in real exports, absent from the synthetic data); never analysed, like all metadata |
| `language` | the one analysed metadata column: `{column: startlanguage, codes: [de, en]}`; validation checks its codes (ADR 0005 §3.6) |
| `single_choice` | per column: `codes` (allowed answer codes), optional `required`, `yes_code`, `no_answer_code`, `groups` |
| `numeric` | per column: inclusive integer `min` and `max`, optional `required` |
| `multi_select` | per question: `selected` (the code of a ticked option), `options`, optional `optional_options`, `none_option`, `groups`; one column `<question>[<option>]` per option |
| `free_text` | list of `code`, optional `group` (the multi-select question whose "other" text it is) and `required`; the text is never read (D14) |
| `scales` | per scale: `scoring` (`sum` or `items`), `range` `[min, max]` of every answer, `columns`, optional `subscales`, `reverse`, `item_offset` |

Keys with scoring meaning:

- `yes_code` marks a yes/no question and names its yes code. The question has exactly
  two codes, or three when `no_answer_code` names the "prefer not to answer" code
  (2026.2: `DIAGQ0` `NOANS`, `HELPNEED` `HNOAN`); the remaining code means no. Features
  and subgroups read yes, no and no-answer from these keys (`no_code`, `no_answer_code`
  accessors).
- `none_option` names the multi-select option that means "none of the others" (`NIEM`,
  `NOT` in 2026.1, `NOTRN` in 2026.2); it overrides the other options where a metric
  says so.
- `groups` names sets of codes: answer codes of a single-choice question (2026.2:
  `FEHLTAGQ1` `6plus`) or option codes of a multi-select question, where `other` stands
  for its free-text "other" column (2026.2: `HELPALL` `private`, `school`,
  `professional`, `other`, `nobody`). Group names are lowercase id segments; their
  labels are in the content pack.
- `reverse` lists scale items scored `min + max - answer` (STIG items 1 and 3 in both
  specs).
- `item_offset` (an integer, default 0) is added to every scored item of the scale,
  after reversal: SBI in spec 2026.1 has `item_offset: 1`, so that its answers 0-5 are
  scored 1-6 like the answers of 2026.2 (ADR 0005 §3.8). Scale item scores come only
  from `features.scored_items` (section 6.5), so no metric applies `reverse` or
  `item_offset` itself.

A column is required unless it is listed under `optional_metadata` or
`optional_options` or has `required: false`; validation reports missing required
columns only (`missing_column`).

### Archive

Every bundle that is processed successfully is copied to an archive directory outside
the repository (`SPOT_ARCHIVE_DIR`), as `<school>/<wave>/<seq>/`, where `<seq>` is a
sequence number starting at `001`. An archived bundle is never overwritten: a new
bundle for the same school and wave (e.g. after a corrected export) is stored next to
the existing ones with the next sequence number (D13). The wave record in the store
points to the latest copy, the one its snapshot was computed from. This makes it
possible to recompute snapshots later when a metric definition changes. There is no
retention limit for archived bundles.

Only `manifest.json` and the files named in it (responses and, if present, the wishes
file) are copied, byte for byte; other files next to them (e.g. the free-text file,
D14) are never archived. The copy is
written to a hidden temporary directory and renamed to the next free number, so an
interrupted run leaves no incomplete `<seq>/` and concurrent runs cannot take the same
number. The next number is the highest all-digit directory name plus one (gaps and other
entries are ignored), padded to three digits and simply longer after `999`.
`school.id` and `wave.label` become directory names, so they must match
`[A-Za-z0-9][A-Za-z0-9._-]*` (at most 100 characters); anything else is rejected before
anything is written. This is an input rule, not a privacy rule. `build` aborts with a
clear message when `SPOT_ARCHIVE_DIR` is not set: cron does not load the user's
environment, and skipping the archive would lose every bundle silently. Local test runs
pass `--no-archive` explicitly (ADR 0004, implemented with the CLI in R28).

## 4. Pipeline

```
ingest ─▶ validate ─▶ (quality) ─▶ features ─▶ metrics ─▶ store ─▶ compare ─▶ present ─▶ render
                       later                                       follow-up
                                                                     only
```

| Stage | Input | Output | Notes |
|---|---|---|---|
| ingest | bundle | `Dataset` (DataFrame + manifest) | Reading and type normalisation only |
| validate | `Dataset` | `Dataset` + findings | Structural checks against the questionnaire spec (columns, answer codes, file format); empty cells are never a finding |
| quality | `Dataset` | `Dataset` + exclusion record | Plausibility checks on responses; planned for the end of the roadmap (section 4.1) |
| features | `Dataset` | per-person derived table | Sum scores, severity buckets, "burdened" flag, … |
| metrics | features + dataset | `MetricSet` | Aggregates only, **numbers only**, no formatting, no I/O |
| store | `MetricSet` + wave meta | snapshot in SQLite | Upsert per (school, wave) |
| compare | current + earlier snapshot | `Comparison` | Follow-up report only |
| present | `MetricSet` (+ `Comparison`) | template context + SVG charts | Formatting, privacy rules, charts |
| render | template context | HTML → PDF | Jinja2 + WeasyPrint |

Each stage only depends on the stages to its left. In particular:

- `metrics` never formats numbers as strings and never writes files.
- Charts are created only in `present`, never in `metrics`.
- Only `render` knows about HTML and WeasyPrint.

### 4.1 Response quality checks (planned)

`validate` checks whether the data are structurally correct (columns present, codes
allowed, file readable). `quality` will check whether individual responses are
plausible, e.g. identical answers across whole scales (straight-lining), contradictory
answers, or implausible combinations of demographic answers. Flagged responses are
excluded from all metrics.

All logic about missing answers, display conditions and response cleaning belongs to
this stage (roadmap R48–R50). Until it exists, the input is assumed to be clean and
empty cells are interpreted as described in section 3 (D12).

Requirements for when this stage is built:

- Rules are defined in a versioned rule set; the version is stored with every wave so
  that comparisons between waves can tell whether the same rules were applied.
- The number of excluded responses (not which ones, not their values) is recorded and
  shown in the methods section of the report.
- Until the stage exists, no responses are excluded and the rule-set version is empty.

## 5. Package layout

```
SPOTReportGenerator/
├── CLAUDE.md
├── LICENSE                         # AGPL-3.0
├── README.md
├── pyproject.toml
├── docs/
│   ├── architecture.md             # this file
│   ├── roadmap.md
│   └── decisions/                  # one short ADR per significant decision
├── src/spot_report/
│   ├── cli.py                      # entry point `spot-report`
│   ├── config.py                   # settings, env vars, paths
│   ├── build.py                    # pipeline of `spot-report build`, run log, result.json
│   ├── ingest/
│   │   ├── manifest.py             # manifest model + loading
│   │   ├── readers.py              # csv / xlsx → DataFrame
│   │   ├── validate.py
│   │   ├── archive.py
│   │   └── wishes.py               # wishes file, checked against ANGE1 yes answers
│   ├── contentpack/                # loaders: pack, labels, references, school, canton
│   │                               # (not named content/: that name is gitignored)
│   ├── questionnaire/
│   │   ├── spec.py                 # typed access to a questionnaire version
│   │   └── specs/
│   │       ├── 2026.1.yaml         # codes and scoring rules only, no item texts
│   │       └── 2026.2.yaml
│   ├── quality/                    # planned (section 4.1)
│   ├── features.py                 # per-person derived variables
│   ├── metrics/
│   │   ├── types.py                # Proportion, Summary, Distribution, …
│   │   ├── registry.py             # metric ids + metadata
│   │   ├── domains.py              # DOMAINS tuple, default_registry(spec)
│   │   ├── compute.py              # compute_metrics(): all domains, merged
│   │   ├── subgroups.py            # subgroup suffixes: membership, n / n_missing
│   │   └── <domain>.py             # demography, diagnoses, absences, symptoms,
│   │                               # association, stigma, burnout, resilience,
│   │                               # help, wishes
│   ├── store/
│   │   ├── schema.sql              # package data, run on a new database
│   │   ├── snapshot.py             # Snapshot: MetricSet + wave metadata
│   │   └── sqlite_store.py         # open_store, save/load snapshot, list_waves
│   ├── compare/                    # follow-up comparisons
│   ├── present/
│   │   ├── design.py               # design.toml → frozen DesignTokens, CSS custom properties
│   │   ├── formatting.py           # shared number formatting (filters + charts)
│   │   ├── privacy.py              # display rules of section 9 as decision objects
│   │   ├── rules.py                # comparison rules A–D
│   │   ├── macro_context.py        # MacroContext, label sections the macros read
│   │   ├── macro_values.py         # value helpers, raw values that refuse printing
│   │   ├── macro_compare.py        # comparison wrappers over rules.py
│   │   ├── macro_text.py           # text helpers (ranked lists, number words, …)
│   │   ├── macro_tables.py         # crosstab, per-table `<5` footnote state
│   │   ├── macros.py               # install_report_helpers: Jinja globals and filters
│   │   ├── context.py              # the whole template context, built once from loaded objects
│   │   ├── figures.py              # the eight report figures from metrics (labels FIGURES)
│   │   └── charts/                 # style.py (tokens → rc_context), render.py (SVG text),
│   │                               # common.py, bars.py, bubbles.py, dots.py, samples.py
│   ├── render/
│   │   ├── environment.py          # Jinja2 loaders (public base + content pack)
│   │   ├── numbering.py            # table and figure numbers by key, two passes
│   │   └── pdf.py                  # WeasyPrint, warning count
│   └── reports/
│       ├── base.py                 # ReportDefinition
│       ├── initial.py              # INITIAL_REPORT: chapters 1–9, appendices A–F
│       └── followup.py             # planned (M8)
├── tools/                          # repository tooling (hooks, render_test_page.py, test_page/,
│                                   # chart_review.py)
├── templates/                      # PUBLIC: design.toml, css/ (fonts, page, report), fonts/,
│                                   # base.html, cover.html, report.html,
│                                   # macros/ (layout, tables, headings)
├── examples/content-demo/          # PUBLIC: demo content pack with placeholder texts
├── tests/
│   ├── fixtures/                   # synthetic datasets only (code headings)
│   │   └── expected/               # legacy parity numbers (data-derived only)
│   ├── parity.py                   # loads expected/, assert_parity
│   └── …
└── content/                        # PRIVATE content pack, gitignored (section 8)
```

## 6. Data contracts

### 6.1 Metric types

All metrics are immutable dataclasses holding raw numbers. Derived values (shares,
percentages) are computed properties, never stored separately. Every type records its
actual `n` (respondents counted for this metric) and `n_missing` (respondents left
out: question not shown, or a scale score that could not be computed), so reports can
show "n of N answered". The valid answers that section 9 counts are this `n`; the
privacy rules themselves are unchanged.

```python
@dataclass(frozen=True)
class Proportion:          # "k of n"
    k: int
    n: int                 # valid answers (denominator)
    n_missing: int

@dataclass(frozen=True)
class Count:               # a number of respondents that is not a share, e.g. all
    n: int
    n_missing: int         # 0 unless the metric defines it

@dataclass(frozen=True)
class Summary:             # numeric scale or score
    n: int
    n_missing: int
    mean: float | None
    sd: float | None       # sample SD, ddof=1
    median: float | None
    q1: float | None       # quantiles: NumPy/pandas default ("linear")
    q3: float | None
    min: float | None
    max: float | None

@dataclass(frozen=True)
class Distribution:        # counts per category, in a defined order
    categories: tuple[str, ...]
    counts: tuple[int, ...]
    n_missing: int
```

Computation conventions are fixed here because legacy parity and comparisons between
waves depend on them: standard deviation with `ddof=1`, quantiles with the NumPy/pandas
default method. The set of types may grow (`Count` was added for the number of
respondents), but every type must be JSON-serialisable and must contain enough
information for statistical comparison (counts and denominators, or mean, SD and n).

Details fixed in `metrics/types.py`:

- Invariants are checked on construction (non-negative integer counts, `k <= n`,
  categories unique and as many as counts, floats finite). Violations raise
  `MetricError`.
- `Summary`: with `n == 0` all statistics are `None`; with `n == 1` the sample SD is
  undefined and `None`, the other statistics are defined; from `n == 2` all are numbers.
  Median and quartiles come from `numpy.quantile` (`linear`); no rounding.
- `Proportion.share` is `None` for `n == 0`; `Distribution.n` is the sum of the counts
  and `Distribution.shares` is `None` for `n == 0`.
- Constructors from data live next to the types so that all domains use the same
  conventions: `Summary.from_values(values, n_missing)`,
  `Proportion.from_mask(mask, n_missing)`,
  `Distribution.from_values(values, categories, n_missing)`. They take only the valid
  respondents (no missing values; the left-out respondents are passed as `n_missing`)
  and their errors never contain values.
- JSON: every metric converts to a dict tagged with `"kind"`
  (`proportion | count | summary | distribution`, the same strings as the
  store's `kind` column), e.g. `{"kind": "proportion", "k": 3, "n": 10, "n_missing": 1}`. `None` is
  written as `null`, there is no NaN, and floats round-trip exactly. Parsing is strict
  (unknown or missing keys raise `MetricFormatError`). A new type is added to
  `METRIC_TYPES` with its own kind tag; existing payloads do not change.

### 6.2 Metric ids

Pattern: `domain.instrument.measure[.subgroup]`, lowercase, `[a-z0-9_]` per segment.

```
symptoms.phq9.severity              Distribution
symptoms.phq9.cutoff10              Proportion
symptoms.combined.burdened          Proportion
resilience.res.total                Summary
resilience.res.total.burdened       Summary
stigma.stig.item1                   Summary
```

Ids are part of the snapshot format. Renaming an id is a breaking change and needs a
migration. The registry (`metrics/registry.py`) records for every id: type, domain,
questionnaire items it depends on, and since which questionnaire version it exists.

`validate_metric_id` (in `metrics/types.py`) enforces the pattern: 3 or 4 segments of
`[a-z0-9_]`, none empty. Anything else raises `MetricIdError`. It is used by `MetricSet`
and by the registry.

The registry is built from `MetricDefinition(id, kind, domain, items, since,
comparable_since=None)` tuples that each domain module exposes (there is no mutable module-level registry). It rejects
duplicate ids and a `domain` that differs from the first id segment, and
`MetricRegistry.check(metric_set)` verifies that every id is registered with the
registered kind. `METRICS_VERSION` (an integer in `metrics/registry.py`, stored per
wave) is bumped when numbers under an existing id become incomparable with earlier
snapshots. `comparable_since` (ADR 0005 §3.8, Q8) is the first questionnaire version
whose numbers are comparable under the id, set for ids whose questions changed meaning
between versions: the absence ids get `2026.2` (roadmap R64), and so does every id whose
`items` include a column of `DIAGQ0` or `DIAGQ3` (`DIAGQ0` gained "prefer not to answer",
`DIAGQ3` asks about current treatment with changed options; decided 2026-12-06), and
the two ids `symptoms.phq9.cutoff10.depression_diagnosis` and
`symptoms.gad7.cutoff10.anxiety_diagnosis`, which rest on `DIAGQ1` only (decided
2026-12-07); `default_registry` applies this when it assembles the domains; the default `None` means
"the same as `since`", and `MetricDefinition.comparable_from` returns the effective
version. It is validated like `since`; versions are not ordered by the registry. The
comparison engine reads it (R46).

### 6.2.1 Domain modules

Every domain has a module `metrics/<domain>.py` with two public names:

- `definitions(spec) -> tuple[MetricDefinition, ...]`, one entry per metric id of the
  domain for that questionnaire spec (a pure function without file access; ids that
  depend on the options of a multi-select question are derived from the spec);
- `compute(responses, features, spec) -> MetricSet`, a pure function of the validated
  responses, the feature table (section 6.5) and the questionnaire spec. It takes
  answer codes and ranges from the spec, never formats, writes or suppresses anything,
  and computes every subgroup regardless of its size (the minimum group size rule lives
  in `present/privacy.py`). Respondents who did not answer are left out of `n` and
  counted in `n_missing` (D12).

`metrics/domains.py` lists the domain modules in the tuple `DOMAINS` and builds the
registry from their `definitions(spec)` (`default_registry(spec)`). `metrics/compute.py`
`compute_metrics(responses, features, spec)` runs `compute` of every module in
`DOMAINS`, merges the sets (an id produced twice raises `MetricError`) and checks the
result with the default registry. A new domain is added to `DOMAINS` and nowhere else.
Each domain test checks that its `definitions(spec)` and the ids it computes agree, and
compares the numbers with the legacy baseline (section 12).

Demography (`demography.gender.distribution`, `demography.level.distribution`) sets
the pattern: one `Distribution` per question, in spec order, with `n + n_missing`
equal to the number of respondents. The number of respondents itself is
`demography.respondents.count`, a `Count` of the response rows (ADR 0004): the most
important number of the report, used in the methods section and by the privacy rules.

Diagnoses (`diagnoses.*`) shows the group conventions for questions that apply to a
subgroup and for multi-select questions: one `Proportion` per option; the population is
named in the id (`...diagnosed`) when it is the respondents with a diagnosis, whose
`n_missing` counts the respondents whose diagnosis answer is empty and who therefore
cannot be assigned (respondents without a diagnosis are not part of the group and not
counted as missing). The type of diagnosis keeps the previous program's denominator, all
respondents (confirmed in ADR 0004). Each of `DIAGQ1` and `DIAGQ3` also has an "other"
choice without an option column: a pupil who chooses it must type a text, so a filled
`[other]` column counts as the option `other`, after the spec's options, in the
per-option metrics and in `treatment_any`. Only whether the column is filled is used,
never the text (D14 as amended in ADR 0004); no other free-text column is read.

Absences (`absences.*`) applies D12 to a question and its follow-up: `FEHLTAGQ0` (yes
code from the spec) gives one `Proportion` of the respondents who answered it, and
`FEHLTAGQ1` gives one `Distribution` over the spec's bucket codes among the respondents
who answered it. Whether the respondent said yes to `FEHLTAGQ0` is not checked (display
conditions are not modelled); an empty follow-up answer, including that of respondents
who were not shown the question, counts in `n_missing`.

Symptoms (`symptoms.*`) reads the symptom features (section 6.5): severity
`Distribution`s and cut-off `Proportion`s for PHQ-9 and GAD-7, the combined `burdened`
proportion, and the distribution and the "at least 2" proportion of PHQ-9 item 9
(`symptoms.phq9_item9.*`) and of the impairment question (`symptoms.impairment.*`). A
score that could not be computed, an undeterminable `burdened` and an empty answer count
in `n_missing`. The threshold 2 for item 9 and impairment is the previous report's
definition.

Stigma (`stigma.stig.item1` … `item5`, and the same with the suffix `.burdened`) holds
one `Summary` per item of the `STIG` scale, in the order of the spec's columns (the
items are not combined into a score). The subgroup is `burdened == True`; respondents
with `burdened` `NA` or `False` are not part of it and not counted as missing. Within a
group an empty item answer is `n_missing` (D12). Report v3 shows group means and builds
charts from metrics only (section 10, ADR 0005).

Association (`association.*`) cross-tabulates the feature `symptom_category` with the
diagnosis status. The status is a partition of
the respondents with a `DIAGQ0` answer: `diagnosed_treated` (diagnosis and
`treatment_any`), `diagnosed_untreated`, `not_diagnosed`. For each symptom category
there is one `Distribution` over these three statuses
(`association.<category>.diagnosis_status`); `association.symptoms.category` is the
`Distribution` of the category
itself, where the respondents whose category is undetermined are visible as `n_missing`.
Within a group, respondents with an empty `DIAGQ0` are `n_missing`; respondents of
other categories are not part of the group. The previous report's counts
(`known_diag`, `treated`, `unknown_diag`, the overlap sentences) are sums of rows of
these distributions. Small groups are computed as well; the minimum group size rule is
applied by the presentation.

Resilience (`resilience.res.*`) holds the `Summary` of the `RES` sum (`resilience.res.total`),
the same for the burdened (`.total.burdened`, `burdened == True`) and for the non-burdened
(`.total.nonburdened`, `burdened == False`: both symptom scores present and below their
cut-offs, ADR 0004). A respondent without a sum (an empty item, D12) is `n_missing`;
respondents outside a subgroup, including those whose `burdened` is `NA`, are not counted
as missing. The previous report also counted a respondent with one score below its
cut-off and the other missing as non-burdened; with complete symptom data both
definitions agree.

#### Report v3 additions (roadmap R57–R68)

Report v3 (ADR 0005) needs many more subgroups, a help-seeking domain and the wishes
question. This subsection describes them as implemented in stage 2 of M4/M5 (roadmap
R57–R68); appendix A.1 of ADR 0005 lists every id. Where it differs from the paragraphs
above, it takes precedence. Only metrics that the template, its figures or its appendix
use exist: a subgroup is computed only where the report shows it (ADR 0005 §3.15). Each
id is registered for every spec whose questions it needs (2026.1 too, unless noted);
an id whose question is missing from a spec is neither registered nor computed for it.

**Subgroup suffixes.** A fourth id segment names the population. `metrics/subgroups.py`
defines each suffix once (mask, and who counts as missing) and all domains use it:

| Suffix | Population |
|---|---|
| `.w`, `.m`, `.d` | `DQSEX` code of the spec in lowercase |
| `.gym1` … `.gym4` | `DQSTUFE` code in lowercase |
| `.gym1_w` … `.gym4_d` | level × gender (`<level>_<gender>`) |
| `.burdened`, `.nonburdened` | `burdened` is `True` / `False` |
| `.diagnosed` | `DIAGQ0` is the yes code |
| `.not_diagnosed_no` | `DIAGQ0` is the "no" code (not "prefer not to answer") |
| `.burdened_diagnosed`, `.burdened_not_diagnosed` | feature `burden_group`; "not diagnosed" includes "prefer not to answer" (ADR 0005 §2.2) |
| `.seekers`, `.seekers_burdened`, `.seekers_nonburdened`, `.seekers_diagnosed` | `HELPNEED` is the yes code, alone or within the burden or diagnosis group (help domain) |
| `.all`, `.burdened_all`, `.burdened_diagnosed_all`, `.burdened_not_diagnosed_all` | the whole population or group, for help sources whose share is taken of everyone (help domain) |
| `.depression_diagnosis`, `.anxiety_diagnosis` | the `DIAGQ1` option ticked; `DIAGQ0` not consulted (existing) |

Ids keep three or four segments: a whole-group denominator is the suffix `<group>_all`,
never a fifth segment (ADR 0005 §3.5). The `_all` suffixes have the membership of their
group; they differ only in what the help domain counts in them.

The module is pure (no I/O, no state) and its API is the contract for the domain
modules:

- `membership(responses, features, spec, suffix)` returns a nullable boolean Series:
  `True` member, `False` not a member, `NA` undeterminable. Combined suffixes use
  Kleene logic (a respondent in `Gym2` with an empty `DQSEX` is not in `gym1_w`, and
  undeterminable for `gym2_w`). `members(...)` is the plain `bool` mask.
- Suffixes are derived from the spec: gender and level codes in spec order, lowercase;
  yes, no and no-answer codes from `yes_code` and `no_answer_code`; the two `DIAGQ1`
  options that mean depression and anxiety are constants of the module (the spec does
  not say which option is which diagnosis). A suffix whose question is missing from the
  spec is not offered (2026.1 has no `HELPNEED`, so no `seekers…`); asking for it
  raises `UnknownSubgroupError`.
- Listing: `available_suffixes(spec)` (canonical order of the table above),
  `is_available`, and named sets `gender_suffixes`, `level_suffixes`,
  `level_gender_suffixes`, `crosstab_suffixes` (the crosstab set of ADR 0005 appendix A:
  gender, level, level × gender; the first, second and fourth accept a subset of
  the gender codes, e.g. without the "diverse" code), `burden_suffixes`,
  `diagnosis_suffixes`, `burden_group_suffixes`, `seeker_suffixes`,
  `whole_group_suffixes`, `diagnosis_option_suffixes`.
- `subgroup_items(spec, suffix)` gives the spec columns membership depends on (for the
  registry's `items`), `subgroup_id(base, suffix)` the validated id.
- Counting: `counts(population, answered)` returns `n` (members who answered) and
  `n_missing` (members who did not); `answered_members` the mask of the members in `n`;
  `proportion(flags, population)`, `summary(values, population)` and
  `distribution(values, categories, population)` build the metric from a per-respondent
  value whose `NA` means "not answered" (`population=None` is everyone).

**Populations.** Respondents outside a subgroup are not part of it and not counted as
missing; respondents whose membership cannot be determined (empty `DQSEX`, `DQSTUFE`,
`DIAGQ0` or `HELPNEED`, `burdened` or `burden_group` `NA`) are not part of any subgroup
defined by it and are not counted as missing either; inside a subgroup,
an empty answer to the measured question is `n_missing` (D12). Multi-select options
count as not selected when empty, so shares of everyone in a group need no exception.
Definitions of the new group metrics (ADR 0005, Q11):

- `symptoms.groups.<group>`: `k` = respondents in the group, `n` = respondents whose
  `burden_group` is determined, `n_missing` = the others.
- `symptoms.combined.only_phq9`, `.only_gad7`, `.both`: among respondents with both
  scores.
- `demography.gender.female.<group>`: `k` = `W` within the group, `n` = group members
  who answered `DQSEX`.
- `help.need.sought[.<sub>]` and `help.need.none.<group>`: `k` = yes or no code, `n` =
  respondents who answered `HELPNEED`, including "prefer not to answer".
- `absences.days.6plus.<group>`: `k` = `FEHLTAGQ1` in the spec's code group "6 days or
  more", `n` = group members who answered `FEHLTAGQ0`; a "no" to `FEHLTAGQ0` counts as
  fewer than 6 days. This uses the display condition of `FEHLTAGQ1` and is an explicit
  exception to D12, like the diagnosed populations.

**Help (`help.*`).** `HELPNEED` gives `help.need.distribution` (categories in spec order,
"prefer not to answer" included) with burden and diagnosis subgroups,
`help.need.sought` (yes code) with the crosstab subgroups, and `help.need.none.<group>`.
`HELPALL` gives one `Proportion` per option, `help.source.<code>.<base>` (codes in
lowercase), and one per option group of the spec, `help.source_group.<group>.<base>`
(respondents with at least one option of the group). A filled `HELPALL[other]` counts as
the source `other` (D14 as amended by ADR 0005); the group `other` consists of it alone,
so its numbers are `help.source_group.other.<base>` and there is no
`help.source.other.<base>`. Bases are the `seekers…` and `…all` suffixes above, in the
combinations of ADR 0005 appendix A.1 only. The domain exists only for specs with
`HELPNEED` and `HELPALL` (2026.2). "Nobody"
(`NIEM`, the spec's none option) overrides every other option, including `other`, as in
ADR 0004. A ticked "other" without text cannot be seen in the export, so the counts of
`other` are lower bounds (known limitation, ADR 0005 §3.7). `HELPALL` replaces `DIAGQ2`.

**Wishes (`wishes.*`).** `wishes.suggestion.reported` is the `Proportion` of the yes code
of `ANGE1` among respondents who answered it, for specs with `ANGE1` (2026.2). The free
text `ANGE2` is never read, not even whether it is filled; the categories shown in the
report come from the wishes file (section 8).

**Changes to the existing domains (report v3):**

- Demography: `demography.age.summary` (`DQAGE`), `demography.level_gender.distribution`
  (categories `<level>_<gender>` with the spec's codes, levels outer, both in spec
  order; an empty level or gender is `n_missing`), `demography.language.distribution`
  from the spec's language column (only for specs with a `language` entry, 2026.2), and
  `demography.gender.female.burdened_not_diagnosed` (the female code `W` is a constant
  of the module, `FEMALE_CODE`).
- Symptoms: cut-offs by gender (`.w .m`) and by diagnosis option
  (`symptoms.phq9.cutoff10.depression_diagnosis`,
  `symptoms.gad7.cutoff10.anxiety_diagnosis`), `symptoms.combined.burdened.<sub>` (crosstab
  set, `.diagnosed`, `.not_diagnosed_no`), `symptoms.combined.{only_phq9,only_gad7,both}`,
  `symptoms.groups.{burdened_diagnosed,burdened_not_diagnosed}` and
  `symptoms.groups.burdened_not_diagnosed.<sub>` (`.w .m`, levels, level × `W`/`M`),
  impairment by burden (`.burdened .nonburdened`) and by burden group (`cutoff2` only),
  and `symptoms.phq9_item9.cutoff1`. Definitions of the existing ids are unchanged.
- Diagnoses: `diagnoses.diagnosis.distribution` over the `DIAGQ0` codes in spec order
  (replacing `diagnoses.diagnosis.reported`); `diagnoses.treatment.any.diagnosed` from
  `treatment_any`, with the population and `n_missing` of the other treatment ids;
  treatment and type options from the spec (`notrn` instead of `not` in 2026.2).
- Association: for a spec whose `DIAGQ0` has a no-answer code, the `diagnosis_status`
  distributions have a fourth category: `diagnosed_treated`, `diagnosed_untreated`,
  `not_diagnosed` (the "no" code only), `no_answer`
  (`association.status_categories(spec)`); 2026.1 keeps three. Sums such as "diagnosed"
  (treated plus untreated) are computed by the presentation, never stored.
- Absences: `absences.absence.reported.<sub>` (crosstab set, `.burdened .nonburdened
  .burdened_diagnosed .burdened_not_diagnosed`), `absences.days.distribution.{burdened,
  nonburdened}` (buckets from the spec, among members who answered `FEHLTAGQ1`) and
  `absences.days.6plus.burdened_not_diagnosed` (only for specs with the code group
  `6plus`, 2026.2; population above). Every absence id has `comparable_since` `2026.2`
  (the questions changed meaning, ADR 0005 §3.8).
- Stigma: item scores come from `features.scored_items`, so the items under `reverse`
  (1 and 3) are scored `min + max − answer` before every statistic; new
  `stigma.stig.itemN.nonburdened` for all five items and `stigma.stig.{item1,item5}.<sub>`
  for the crosstab set.
- Burnout: `burnout.sbi.{exhaustion,cynicism,total}` on the scored 1–6 basis (spec 2026.1
  adds 1 per item, ADR 0005 §3.8); subscales by level and burden
  (`.gymN .burdened .nonburdened`), the total for the crosstab set and burden; one
  `Summary` per item (`burnout.sbi.item1` … `item9`, spec column order, scored items).
  A sum or item that could not be computed is `n_missing` within its group.
- Resilience: `resilience.res.total.<sub>` for the crosstab set; inside a subgroup a
  respondent without a sum is `n_missing`, whatever the reason. `RES` is asked in both
  languages since 2026-12-18 (before that in the German version only).

**Removed metrics.** Roadmap R81 (ADR 0005 §3.15) deleted the metrics the report does
not use, together with the `PatternCounts` type, `top_patterns` and the box-whisker
helper. No snapshot had been stored yet, so there is no migration; archived bundles
and `recompute` can restore a metric if it is needed again.

### 6.3 MetricSet and snapshot

A `MetricSet` is an immutable mapping of metric ids to metric values, validated on
construction and iterated in sorted id order. Its JSON form is one object
`{metric_id: metric}` with sorted keys, so equal sets give identical text. A **snapshot** is a `MetricSet` plus
wave metadata (school, wave label, fieldwork dates, questionnaire version, program
version, metrics version, quality rule-set version, archive path).

`store/snapshot.py` defines the frozen dataclass `Snapshot` with the fields `school_id`,
`school_name`, `wave_label`, `fieldwork_end`, `questionnaire_version`, `program_version`,
`metrics_version`, `metrics` (the `MetricSet`) and the optional `fieldwork_start`,
`limesurvey_id`, `quality_rules_version`, `archive_path`. Dates are `datetime.date`;
the constructor rejects empty ids and versions, an end before the start and wrongly
typed fields (`SnapshotError`). `Snapshot` lives in the store package because the
store is where it is created and read; `compare` and `present` import it from there.
`archive_path` is the archived bundle the metrics were computed from (section 3,
"Archive"), relative to the archive root, and is stored as given.

A snapshot holds the full, unsuppressed metrics; privacy rules are applied at
presentation (section 9).

### 6.4 SQLite schema

`store/schema.sql` (shipped as package data and read with `importlib.resources`) is
run on an empty database file:

```sql
CREATE TABLE schema_version (
    id      INTEGER PRIMARY KEY CHECK (id = 1),   -- exactly one row
    version INTEGER NOT NULL
);
INSERT INTO schema_version (id, version) VALUES (1, 1);

CREATE TABLE school (
    id   TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE wave (
    id                    INTEGER PRIMARY KEY,
    school_id             TEXT NOT NULL REFERENCES school(id),
    label                 TEXT NOT NULL,
    fieldwork_start       TEXT,
    fieldwork_end         TEXT NOT NULL,
    limesurvey_id         INTEGER,
    questionnaire_version TEXT NOT NULL,
    program_version       TEXT NOT NULL,
    metrics_version       INTEGER NOT NULL,
    quality_rules_version TEXT,
    archive_path          TEXT,
    created_at            TEXT NOT NULL,
    UNIQUE (school_id, label)
);

CREATE TABLE metric (
    wave_id   INTEGER NOT NULL REFERENCES wave(id) ON DELETE CASCADE,
    metric_id TEXT NOT NULL,
    kind      TEXT NOT NULL,     -- proportion | count | summary | distribution
    payload   TEXT NOT NULL,     -- JSON
    PRIMARY KEY (wave_id, metric_id)
);
```

Compared with the first draft, only the `schema_version` table is new (for future
migrations); the other tables are unchanged.

Conventions of `store/sqlite_store.py` (standard library `sqlite3`, no ORM):

- `open_store(path, create=True)` returns a `SQLiteStore` (a context manager). The path
  is always passed in by the caller; the store has no default location. A missing file
  is created (not its directory) unless `create=False`, which is for read-only
  commands. Every connection sets `PRAGMA foreign_keys = ON`.
- **Schema version.** A new database records `SCHEMA_VERSION` (currently 1). Opening a
  database with a newer version raises `StoreVersionError` ("update the program"), as
  does any other version this code cannot read; a database that is not a snapshot
  store raises `StoreError` and is not touched. There is no migration framework: a
  migration is added together with the first schema change.
- **Dates and times** are ISO 8601 text: `YYYY-MM-DD` for fieldwork dates, so that text
  order is date order, and a timezone-aware timestamp for `created_at`.
- **`save_snapshot(snapshot)`** is one transaction. It inserts or updates the school
  (the name is overwritten) and upserts the wave on `(school_id, label)`: the metadata
  is overwritten, the wave row and its `id` stay, all `metric` rows of the wave are
  deleted and written again, so metric ids missing from the new snapshot disappear and
  a failure leaves the old snapshot intact. Each metric row holds `metric.kind` and
  `metric.to_json()`; floats round-trip exactly.
- **`load_snapshot(school_id, wave_label)`** returns the `Snapshot` and raises
  `SnapshotNotFoundError` if there is none. A row whose payload cannot be parsed or
  whose `kind` column differs from the payload raises `StoreError` (the message names
  ids, never values).
- **`list_waves(school_id)`** returns `WaveInfo` headers ordered by `fieldwork_end`,
  earliest first; waves with equal `fieldwork_end` are ordered by `label` (plain text
  order). An unknown school has no waves.
- **`list_schools()`** returns `SchoolInfo(id, name)` for every school in the store,
  ordered by id (plain text order). Together with `list_waves` it backs
  `spot-report snapshot list`.
- **`created_at`** is the time of the last save of the wave. It is store bookkeeping,
  not part of `Snapshot`: it is reported in `WaveInfo` and does not take part in the
  save/load round trip (`save_snapshot` accepts it as an argument for tests).

Running the program again for the same school and wave replaces that wave's snapshot.
`spot-report snapshot export` writes a snapshot as JSON for inspection (section 11).
`Snapshot.to_dict()` is that JSON object: the metadata in a fixed key order, dates as
ISO text, absent optional fields as `null`, and `metrics` as the `MetricSet` object of
section 6.3. `created_at` is not part of it.

### 6.5 Feature table

`features.compute_features(responses, spec)` derives one row per respondent, with the
same index as the responses. It is a pure function (no I/O, logging, warnings or
aggregates); column and answer codes come from the questionnaire spec, which names the
yes code of a yes/no question (`yes_code`, with an optional `no_answer_code` for "prefer
not to answer"), the "none of the others" option of a multi-select question
(`none_option`) and the scoring of a scale (`reverse`, `item_offset`). Missing is always an explicit `NA` (nullable
dtypes), following D12:

| Column | Dtype | Meaning; `NA` when |
|---|---|---|
| `phq9_sum`, `gad7_sum` | `Int64` | sum of the items; any item empty |
| `phq9_severity`, `gad7_severity` | ordered `category` | standard bands (PHQ-9 `minimal` 0–4, `mild` 5–9, `moderate` 10–14, `moderately_severe` 15–19, `severe` 20–27; GAD-7 the same up to `severe` 15–21); sum `NA` |
| `phq9_cutoff`, `gad7_cutoff` | `boolean` | sum ≥ 10; sum `NA` |
| `burdened` | `boolean` | PHQ-9 or GAD-7 cut-off, three-valued: `True` if one cut-off is `True`, `False` only if both are `False`; `NA` otherwise |
| `symptom_category` | ordered `category` | combined symptom load, `mildnone` < `medium` < `severe`: `severe` if PHQ-9 or GAD-7 ≥ 10 (even if the other score is missing); else, with both scores present, `medium` if one is ≥ 5 and `mildnone` if both are < 5; `NA` where `burdened` is `NA` (a missing score could be ≥ 10) |
| `phq9_item9`, `impairment` | `Int64` | PHQ-9 item 9 and `SIPHQ`, passed through; empty |
| `burden_group` | `category` (`nonburdened`, `burdened_diagnosed`, `burdened_not_diagnosed`, in this order; not ordered) | `nonburdened` if `burdened` is `False`; `burdened_diagnosed` if `burdened` and `diagnosis` are `True`; `burdened_not_diagnosed` if `burdened` is `True` and `diagnosis` is `False` (`DIAGQ0` no or prefer not to answer, ADR 0005 §2.2); `burdened` or `diagnosis` is `NA` (so a not burdened respondent with an empty `DIAGQ0` is `NA`) |
| `diagnosis` | `boolean` | `DIAGQ0` is the yes code (`False` for no and for prefer not to answer); empty |
| `help_sought` | `boolean` | `HELPNEED` is the yes code (`HJA`; `False` for no and for prefer not to answer); empty, or the spec has no `HELPNEED` (2026.1: the question was not asked, so the column exists and is `NA` for everyone, which keeps the schema the same for every version) |
| `treatment_any` | `boolean` | any `DIAGQ3` option except the none option selected, or the `DIAGQ3[other]` text filled (ADR 0004); never `NA` (empty option = not selected) |
| `res_sum` | `Int64` | RES sum; any item empty |
| `sbi_<subscale>_sum`, `sbi_total_sum` | `Int64` | SBI subscale sums (subscale name in lowercase) and total, on the scored basis (below); any item of that (sub)scale empty |

Every scale sum adds the *scored* items, produced by one helper,
`features.scored_items(df, scale, columns=None)`: the answer, or `min + max - answer`
for an item in the scale's `reverse`, plus the scale's `item_offset`; `Int64`, an empty
answer stays `NA`. `features.scale_sum` sums them (`NA` unless every item is present).
Metrics that need item scores (the reversed STIG items 1 and 3, `11 - answer`; SBI item
means) call the helper and never apply `reverse` or `item_offset` themselves. For SBI in
spec 2026.1 (answers 0–5, `item_offset` 1) the sums are therefore on the 1–6 basis of
2026.2: subscales plus 4 and plus 5, total plus 9 (ADR 0005 §3.8, Q7); the legacy
parity differences of the SBI means are in `known_deviations.yaml`.

The column names and severity category codes are a contract for the metric domains
and, through `Distribution` categories, for stored snapshots. Display conditions are
not modelled: restricting a denominator to a subgroup (e.g. treatment among diagnosed
respondents) is a decision of the metric. A metric leaves a respondent with `NA` out
of `n` and counts them in `n_missing`. The feature table is never persisted.

## 7. Report types and selection

A `ReportDefinition` (`reports/base.py`) lists the chapters of a report (key, template,
subsection keys, metric ids, whether the chapter needs the wishes file) and its
appendices (key, template, metric ids), in order. Numbers and letters follow the order;
titles are words and come from the section `REPORT` of `labels.yaml`; HTML ids are built
from the keys (`chap-<key>`, `sec-<chapter>-<section>`, `anh-<key>`). `initial.py` defines
`INITIAL_REPORT`; `followup.py` will define the follow-up report (M8).

Waves of a school are ordered by `fieldwork_end`. Report type selection
(`--report-type auto|initial|followup`, default `auto`):

- `auto` → `followup` if the store contains a wave of the same school with an earlier
  `fieldwork_end`, otherwise `initial`.
- A follow-up report compares with the latest wave *before* the current one. Re-running
  an old wave therefore compares it with its own predecessor, not with newer waves.
- If `auto` selects `initial` but the store contains a school with the same name and a
  different id, the program logs a warning (the school id may have changed).
- If a metric is missing in the earlier wave (e.g. new question), the follow-up report
  shows it without comparison and says so.

The content and the statistical method of the follow-up report are not decided yet
(section 14).

## 8. Templates and content packs

Report text, labels and anything instrument-specific live in a **content pack**, a
directory outside the public repository. The public repository contains only layout and
infrastructure.

| Location | Public | Contents |
|---|---|---|
| `templates/` | yes | base layout, page rules (`@page`), Jinja macros (tables, crosstab, figure, key-finding box, callout, numbering), CSS of the v3 design, `design.toml`, bundled open-licence fonts (Inter, Jost) |
| `examples/content-demo/` | yes | content pack with placeholder texts, a fictitious school and wishes file, used by tests, CI and anyone trying the project |
| `content/` (gitignored) | no | real chapter templates and texts, labels, reference values with citations, school and canton configurations, logo |

The content directory is set via `SPOT_CONTENT_DIR` (default `./content`). Jinja looks
up templates in the content pack first and falls back to `templates/`.

The real content pack is a separate private repository. For report v3 it is filled from
the v3 template, not from the previous Word template, and reviewed by Johannes before any
report uses it (D15 as amended by ADR 0005, roadmap R51). The template's Jinja expressions
are kept; each chapter becomes an HTML template.

Content pack structure (v3, ADR 0005 §4):

```
content/
├── pack.yaml               # SPOT contact, logo file, content pack version, settings
├── reports/
│   ├── initial/            # one template per chapter (<key>.html) and appendix
│   │                       # (appendix_<key>.html) of reports/initial.py (v3)
│   └── followup/           # section templates of the follow-up report (later)
├── labels.yaml             # answer, item and group labels, wordings of comparison
│                           # results and verbal share bands, report words (German)
├── references.yaml         # reference values, rows of table A1, citations and
│                           # bibliography sections
├── schools/
│   ├── <school_id>.yaml    # school configuration
│   └── <school_id>/
│       └── cover.jpg       # optional cover photo of the school
├── cantons/<canton>.yaml   # specialist services per canton
└── assets/                 # logo, images
```

**Public and private.** `templates/` holds only what is the same for every report and
contains no report text: base layout, `@page` rules, macros, the CSS of the design,
`design.toml` and the bundled fonts. Everything with words a reader sees (chapter texts,
labels, table headings, variant sentences, contacts, the logo) and every photo is in the
content pack; photos never enter the public repository.
`examples/content-demo/` mirrors the structure with placeholder texts, a fictitious
school and a fictitious wishes file, and is what CI renders.

**School configuration** (`schools/<school_id>.yaml`). Keyed by the school id
of the manifest, which stays the source of the school id and name. Stable fields: name
with preposition for running text, canton, names of the school psychology and school
social work services, the wording used for the school psychology service in the survey,
their contacts, and an optional list of specialist services that replaces or extends the
canton's list, and optionally the cover photo (`cover_photo: cover.jpg`, a file in
`schools/<school_id>/`). Per wave (`waves.<label>`): enrolment per level and a description of how
the survey was conducted. `build` stops with exit code 3 when the file or the wave entry
is missing. Contacts are business contacts of school staff; they stay in the private
repository. `specialist_services` has `mode: replace | extend` and `services`: `replace`
shows only the school's services, `extend` the canton's followed by the school's; without
it the canton's list is used. The keys of `waves` are the wave labels; enrolment is given
for `Gym1` to `Gym4`. A missing file raises `MissingSchoolConfigError`, a missing wave
entry `MissingWaveError` (both `ContentPackError`, exit code 3).

**Labels** (`labels.yaml`). Besides the sections the loader knows (levels, symptom
and item labels, help sources, wish categories, …) it holds `REPORT` (words of the
cover, running header and footer, table of contents and draft marker, and the titles of
chapters
(`chapters`), subsections (`sections`), appendices (`appendices`) and `appendix_title`,
all by key) and `MONTHS` (the twelve month names), and the sections the report macros
read, listed in the docstring of `present/macro_context.py` (`LABEL_SECTIONS`).
`templates/report.html` and `cover.html` contain structure only; every word comes from
here.

**Settings** (`settings` in `pack.yaml`). The minimum group size of rule 1
(`min_group_size`, default 10, values below 10 rejected), the decimal separator of the
report (`decimal_separator`, `.` or `,`, default `.`) and its thousands separator
(`thousands_separator`: U+202F, the default, U+00A0, U+2019 or empty for none) are set
here and nowhere else (decided by Johannes on 2026-12-07 and 2026-12-27). `build` reads `pack.yaml` before the whole-school
check of section 9, so the configured minimum also applies to it.

**Canton configuration** (`cantons/<canton>.yaml`). The specialist services shown in the
conclusion (name, scope, contact), shared by all schools of a canton, and optionally the
canton's name as printed (`name`; without it the templates get the canton key).

**Wishes file**. SPOT's manual review of the `ANGE2` answers (D14) produces
`wishes.yaml` per wave: schema version, number of persons with a text, number of
mentions, and per category its key, number of mentions and paraphrased examples. Labels
and explanations of the categories come from `labels.yaml` by key. The file is part of
the input bundle (named in the manifest, archived with it; D13 amended), never contains
original answers, and is validated against the number of yes answers to `ANGE1`. The
program reads only this file, never the free text. It is written after the draft report
(section 2.1). Schema: `schema_version: 1`, `persons_with_text`, `mentions_total`,
`categories` (`key`, `mentions`, `examples`). Checks: types, non-negative integers,
unique keys, `mentions_total` equal to the sum of the categories' mentions and at least
`persons_with_text`, `persons_with_text` at most the number of yes answers to `ANGE1`
(the text question is shown only after a yes and is optional), and every category key
present in `WISH_CATEGORIES` of `labels.yaml` (also in a draft); each failure is exit
code 3. Error messages name file, field and counts,
never a value from the file.

**References.** `references.yaml` is the only source of reference values and citations
used by the templates, table A1 and the bibliography. Reference values never appear in
this repository, also not in tests (section 12). Before rendering, `build` checks that
every reference value (`ref.<group>.<field>`, through an alias, or `ref_pct(...)`) and
every bibliography section a template of the pack uses has an entry in
`references.yaml` (`contentpack/reference_keys.py`, R39); a missing one is invalid
input (exit 3), and the message names the template and the key. Whether each value
also has a row in table A1 and a bibliography entry is part of the content review.

The schemas of the content pack files are documented in the module docstrings of
`contentpack/` and described in `examples/content-demo/README.md`.

### Instrument aliases

Some instruments are referred to inside this repository only by neutral aliases:

| Alias | Instrument |
|---|---|
| `RES` | resilience scale |
| `STIG` | stigma questionnaire |

This stays so for report v3, although the report itself now names them and the STIG
questionnaire may be published: metric ids are a stored contract (ADR 0005 §3.4).
Their real names, item texts and reference values appear only in the private content
pack; the mapping is kept in the untracked `CLAUDE.local.md`, the forbidden terms in the
untracked `.denylist.txt`. Pre-commit hooks reject these terms in tracked files and in
commit messages. The column codes of the current questionnaire do not contain them; if a
future questionnaire version did, the codes would have to be renamed in LimeSurvey. All other instruments
(PHQ-9, GAD-7, School Burnout Inventory / SBI) may be named normally. No item texts of
any instrument are stored in this repository; questionnaire specs contain codes and
scoring rules only.

## 9. Privacy

The data are anonymous survey responses of minors about their mental health. The
privacy rules of the previous report were reviewed by the responsible authority without
objections. **This program implements exactly those rules plus the small-number display
rule that SPOT decided for report v3 (rule 2, ADR 0006).** Other suppression rules are
not part of the scope; any change to the rules requires approval by SPOT.

1. **Minimum group size.** A subgroup is only shown if it has at least
   `min_group_size` valid answers (10, as in the reviewed report). Values below 10 are
   rejected by the configuration (`settings.min_group_size` in `pack.yaml`, section 8). Below `min_group_size` answers for the whole school
   (10 by default), no report is produced: the whole-school threshold follows
   `min_group_size`, so it rises when the configuration is raised (decided by Johannes
   for SPOT on 2026-12-06; ADR 0006). The rule is implemented once in
   `present/privacy.py` and used by every section.
2. **Small counts** (ADR 0006). For a group that may be shown under rule 1, every
   number of respondents the report displays follows one rule: 0 is shown as `0`; 1 to
   4 as `<5` without a share; from 5 the number, and its share rounded half-up, where a
   share that rounds to 0 is shown as `<1 %`. In running text a count of 1 to 4 is never
   written as a number (word form, alternative sentence or no sentence); ranked lists
   name only entries with at least 5; ranked tables and charts sort only entries of 5 or
   more by number, `<5` and 0 follow in a fixed order (questionnaire, or
   `WISH_CATEGORIES` in `labels.yaml` for the wishes) and "other" comes last; wish
   categories with 1 to 4 mentions are shown without examples, those without a mention
   are left out; a table with a `<5` gets a footnote. In stacked 100 % bars a segment
   of 1 to 4 keeps its true width with the label `<5`; other charts leave such marks out.
   The rule serves readability: totals and neighbouring cells are not suppressed in
   addition, and the participation rate per level is shown even below 5 participants.
   Means, SDs and medians follow rule 1 only. Metrics and snapshots keep exact counts;
   the rule is implemented once in `present/privacy.py` and used by formatting, macros
   and charts.
3. **No real data in the repository.** Only synthetic datasets in `tests/fixtures/`,
   exported with code headings. A data guard rejects data files elsewhere, both as a
   pre-commit hook and in CI.
4. **Logs and validation messages** contain counts, column codes and file names, never
   response values or free text.
5. **Secrets** (server paths, credentials of the cron script) are never in the
   repository.

## 10. Presentation and rendering

Planned for report v3 (roadmap M4/M5 stages 3 and 4, ADR 0005). The design made in
Claude Design (print stylesheet and 34 example pages in the content pack) is the
reference for classes, structure and look.

- **Formatting**: all number formatting lives in `present/formatting.py`. Jinja filters
  and macros and chart labels call these functions. Decimal separator is configurable
  (`settings.decimal_separator` in `pack.yaml`), default `.` (as in previous reports). Rounding is half-up, implemented with
  `decimal.Decimal` (Python's `round()` and Jinja's `round` filter round half to even,
  so templates never round themselves). Means are shown with one decimal, shares as
  whole percentages, dates in German format. `NumberFormat` (frozen dataclass:
  `decimal_sep`, `percent_sep`, `thousands_sep`) carries the configuration; shares are shown as `25 %`
  (no-break space, so no line breaks before the `%`), means and SDs with one decimal, medians as whole numbers or with one
  decimal between two scale points, counts as integers, dates as `2. November 2026`
  with the month names passed in from `labels.yaml`. Ties are rounded away from zero;
  floats are converted by their shortest representation. A number with five or more
  digits gets a thousands separator (`settings.thousands_separator`, default the narrow
  no-break space U+202F: `24 499`, but `1570`).
- **Display rules**: every value a reader sees passes `present/privacy.py` (minimum group
  size and small counts, section 9). It returns decisions (`PrivacyConfig`,
  `count_decision`, `proportion_decision`, `chart_label`, …), not text; the formatting
  stays in `present/formatting.py`. Templates print values only through macros; raw
  values (`count_raw`, `sd_raw`, `mean_raw`) are for conditions only. `mean_raw` is the
  mean as shown (half-up to one decimal), for comparisons with reference values (ADR
  0005 §3.12). Hand-written table cells use `num_td` of `templates/macros/tables.html`,
  which gives `<5`, the dash and `(n = …)` the classes of the crosstab cells.
- **Comparison rules**: `present/rules.py` implements rules A to D of ADR 0005 §2.3 as
  pure functions on metrics, with the thresholds as a frozen dataclass of public method
  constants. A comparison returns `None` when a group is below 30 respondents, and the
  template then leaves the sentence out (30 valid answers `n` of the metric). Rules A
  and D compare the shares as printed, rounded half-up to whole percentages; rules B
  and C use the exact means (ADR 0005 §2.3, amended 2026-12-07). These rules decide
  wording, not visibility; they are not privacy rules. They return keys (`higher` / `similar` / `lower`, rule C
  `very_small` / `small` / `medium` / `large`, ten share-phrase band keys), never
  wording; wording lives in `labels.yaml`.
- **Macros**: value macros (count, share, count with share, group cell with `n`, mean
  with `n`, sums and free denominators), comparison sentences, text helpers (ranked
  lists, level sentences, most frequent help source), `crosstab` (levels in rows,
  gender in columns, totals last; a "diverse" column only from the minimum group size),
  boxes and the bibliography. The list is in ADR 0005 appendix A.4. Report text is
  never part of a macro in `templates/`; wordings come from the content pack. In running
  text every sentence with values stands in `{% call sentence() %}…{% endcall %}`: if one
  of its values belongs to a hidden group, the whole sentence is replaced by one text of
  the pack (`SENTENCES.hidden_group`), so a dash never stands in a sentence. Counts of 1
  to 4 are words there (`kp_words`, `pct_words`, `gender_sentence`). URLs and
  DOIs in the bibliography become links (`present/links.py`) without a different look.
  The helpers are pure functions of a `MacroContext` (`present/macro_*.py`);
  `present/macros.py` registers them as Jinja globals and filters with
  `jinja2.pass_context`. The render context has to provide `metrics`, `labels`,
  `privacy` (and optionally `number_format`, `rules`, `school`, `references`,
  `figures`); the label sections that are not in the loader's schema are listed in
  `present/macro_context.py`. Raw helpers return values that raise when printed. The
  `<5` footnote state is kept per table and starts at `tab()`.
- **Context**: `present/context.py` builds the whole template context once from loaded
  objects (no file loading): `metrics`/`m`, `school`, `wave`, `contact`,
  `references`/`ref`, `wishes`, `rules`, `labels`, `privacy`, `number_format`,
  `config.min_group_size`, `figures`, `draft`, `sample` and the structure (`chapters` with
  `sections`, `appendices`, cover and layout variables). The keys are listed in the
  module docstring and in `CONTEXT_KEYS`; a test compares them with ADR 0005 appendix
  A.5 and the keys the macros require. `build` loads the files and passes them in. The
  totals of the wishes file come as raw numbers; label sections can be addressed by
  their file names (`labels.LEVELS`).
- **Figure and table numbers** are assigned in the template by key, not in chart
  titles: main tables and figures in order of appearance, appendix E tables `E1` …,
  appendix C and D tables with the fixed numbers A1 to A5. References may point
  forward (e.g. to appendix E), so rendering makes a first pass that collects the keys
  in order and a second pass that prints the numbers. The numbering is implemented in
  `render/numbering.py`; the Jinja environment (`render/environment.py`,
  `ReportEnvironment`) owns it and exposes `tab(key, appendix)`, `tab_ref(key)`,
  `fig(key)` and `fig_ref(key)` as globals. `render_two_pass` renders twice; duplicate
  keys and references to unknown keys are errors naming the key.
- **Design tokens** (colours, font sizes, spacing, chart palette) are defined once in
  `templates/design.toml`; fonts, text and table colours are derived from the design's
  `report.css`, the chart palette uses the colours of the prototype figures (decided by
  Johannes on 2026-12-06, ADR 0005 §3.14); every colour, also in charts, comes from
  there. They are rendered into CSS custom properties and also read
  by the chart style, so text and charts always match. The CSS of the design uses these
  properties and key-based ids (never ids that contain a table or chapter number); the
  design's preview-only rules are not shipped.
- **Charts** are built from metrics only: the `MetricSet` of the current wave, reference
  values from `references.yaml`, the wishes file and design tokens; never from responses
  or the feature table (ADR 0005 §3.10). They are matplotlib figures exported as SVG with
  text as paths. The shared style is applied with `matplotlib.rc_context` (no global
  state) and `svg.hashsalt` is fixed so that SVG output is identical on every machine.
  Each chart applies the display rules to its labels and shows a group below the minimum
  size as "–". Simple elements (key-finding boxes, callouts) are HTML/CSS.
  Chart helpers return SVG text and do no file I/O. The look comes from `design.toml`
  (`[chart]` for data colours and chart structure; text colours from `[color]`). Per
  chart `matplotlib.rc_context` sets `svg.fonttype: path`, a fixed `svg.hashsalt` and the
  paper background; no global `rcParams`, no `pyplot`. Inter and Jost are addressed by
  file path, not registered globally. A hidden group (rule 1) shows a dash and no group
  size; rule 2 labels come from `privacy.chart_label`.
- **Figures**: `present/figures.py` turns the `MetricSet`, `references.yaml`, the
  questionnaire spec (scale ends) and the wishes file into the eight figures of report
  v3 (keys `abb_es_ohne_diagnose` … `abb_wuensche`) with the chart helpers. Every word
  comes from the section `FIGURES` of `labels.yaml` (schema in the module docstring);
  reference lines name `ref.<key>.<field>` there, so the code knows no reference.
  `build` draws them with the pack's minimum group size and decimal separator and
  passes them to the context as `figures`; figure 8 is left out in a draft and without
  a wishes file. Column labels of figure 3 are wrapped to ten characters, long words at
  a soft hyphen, after `/` or `-`, or at a German hyphenation point (`pyphen`). A
  missing label, metric or reference value is exit code 3 naming the key.
- **Cover**: two variants in `templates/`. Variant B shows the school's photo from the
  content pack (`schools/<school_id>/cover.jpg`, named in the school configuration);
  without an entry or file the cover falls back to variant A without photo. The demo
  pack uses variant A. The rows of the cover table come from the content pack's
  `reports/<type>/cover_meta.html` (written with the macros, e.g. the participation
  rate); without that template `templates/cover_meta.html` prints the default rows of
  `cover.meta`.
- **Chapter templates** (stage 4): the content pack's templates under
  `reports/initial/` hold the report text; `examples/content-demo/` has placeholder
  versions with the same Jinja logic, in which the first text of every `if` branch
  carries a marker derived from the condition (`[v_higher]`), so that CI tests can
  render every text variant. `ChapterSpec.metrics` lists the ids a chapter reads; a test
  renders each demo chapter with only those metrics.
- **PDF**: WeasyPrint with CSS Paged Media: A4, margins 24 mm (top), 20 mm (sides) and
  22 mm (bottom), a running header with the report title and school on the left and the
  current chapter (`string-set`) on the right, a footer with "page X of Y", a cover page
  without header and footer, a table of contents with page numbers (`target-counter`),
  controlled page breaks. A draft marker on the cover appears only with `--draft` and in
  the demo pack; with `--sample` the cover has a notice and the running header of every
  other page starts with a marker (`REPORT.sample_notice` and `REPORT.sample_label` in
  `labels.yaml`, required only with the option). Both are outside the text flow, so page
  breaks stay where they are; `--report-date` fixes the report date for reproducible output.
  Header, footer and running chapter name are filled from the document:
  `templates/base.html` writes the running header and footer elements from context
  variables (`report_title`, `school_name`, `page_label`, `of_label`, `footer_note`),
  `page.css` places them with `position: running()`, and chapter headings (or
  `data-chapter`) set the `chapter` string. `templates/base.html` takes an optional
  `assets_url` prefix for its stylesheets; the renderer passes the template directory as
  base URL. `report.html` writes `dcterms.created` from the report date.
- **Fonts**: Inter (text) and Jost (headings) are bundled with their OFL licence texts
  so that the laptop and the server produce identical output. WeasyPrint needs Pango
  and HarfBuzz-Subset (`libharfbuzz-subset0`) to embed subsetted fonts without warnings;
  CI installs both, and so must the server.
- **Stylesheets** (`templates/css/`: `fonts.css`, `page.css`, `report.css`) contain no
  words and no colour literals. The token sections of `design.toml` are `color`, `font`,
  `size`, `space`, `line`, `radius`, `page` (rendered as `--<section>-<name>`, once for
  `:root` and once for `@page`, because page margin boxes do not inherit from `:root`)
  and `chart` (read by the chart style, not rendered into CSS). Inline SVG cannot read
  CSS custom properties in WeasyPrint, so templates pass colours from the tokens into
  SVG attributes.

## 11. Command-line interface (draft)

```
spot-report build <bundle> [--out DIR] [--store PATH] [--content-dir DIR]
                           [--no-archive] [--report-date DATE] [--draft] [--sample]
spot-report build --responses FILE --school ID --wave LABEL --fieldwork-end DATE
                  --questionnaire-version V [--fieldwork-start DATE]
                  [--school-name NAME] [--wishes FILE] [--out DIR] [--store PATH]
                  [--content-dir DIR] [--no-archive] [--report-date DATE] [--draft]
                  [--sample]
spot-report validate <bundle>
spot-report snapshot list   [--store PATH] [--school ID]
spot-report snapshot export [--store PATH] --school ID --wave LABEL
```

The snapshot store is the file named by `--store`, or else by the environment variable
`SPOT_STORE`; there is no default location, and if neither is given the command stops
with a message and exit code 3 (ADR 0004). The automation script sets the variable
itself rather than relying on the cron environment. The snapshot commands open the
store with `create=False`, so a missing file is an error and is never created. `snapshot list` prints one line per wave
(`key=value` fields: school, wave, fieldwork dates, questionnaire version, metrics
version, save time, school name), schools ordered by id and waves by fieldwork end;
without `--school` it lists all schools, and an empty store prints `No snapshots`.
`snapshot export` writes the snapshot (section 6.4) as indented UTF-8 JSON to standard
output and nothing else; redirect it to keep it. A missing or unreadable store, an
unsupported schema version, or an unknown school or wave gives a one-line message on
standard error (store file name, school id, wave label; never metric values) and exit
code 3.

`--sample` marks a report as a sample with invented data (section 10). It is meant for
synthetic responses only and changes no number; `run.log` records it.

`--out` defaults to `out`. `--report-type auto|initial|followup` (section 7) comes with
the follow-up report (M8).

Outputs per run in `<out>/<school>/<wave>/`: `report.pdf`, `report.html` (for
debugging), `run.log` and `result.json`. `run.log` and `result.json` are written as soon
as school and wave are known; for an unreadable manifest or an unsafe school id or wave
label there are no outputs and the message goes to standard error. A run removes
`report.pdf` and `report.html` of an earlier run first. Order: everything that can fail
with code 3 or 4 happens before archive and store; the report is rendered after them (a
rendering error keeps the archive copy and the snapshot). `result.json` is the machine-readable result
for the automation script:

```json
{ "status": "ok", "exit_code": 0, "report_type": "initial",
  "report": "report.pdf", "warnings": 2, "message": "" }
```

Exit codes for the cron script:

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | unexpected internal error (Python's default for uncaught exceptions) |
| 2 | invalid command line (argparse) |
| 3 | invalid input (manifest, file or validation errors; questionnaire version before 2026.2; missing school configuration or wave entry; missing or inconsistent wishes file, also `ANGE1` yes answers without a wishes file unless `--draft`; missing figure label or reference value; archive or store not configured) |
| 4 | too few answers for a report (minimum group size) |
| 5 | rendering error, including an error of a report helper (unknown metric id, missing label key) |

Guidance for the automation script: codes 2, 3 and 4 are final (retrying cannot help;
code 2 means the script called the program wrongly); they produce an error e-mail with
the message from `result.json` (for code 2 the message on standard error, because
argparse stops before `result.json` is written). Only the LimeSurvey
export (network) should be retried, not the report generation.

## 12. Testing

- **Unit tests** per metric on small hand-made DataFrames with known results.
- **Fixture tests** on the synthetic datasets in `tests/fixtures/`.
- **Prototype baseline** (planned, R58): for the 600-response 2026.2 fixture, the numbers
  of the v3 prototype scripts are stored once in `tests/fixtures/expected/` and compared
  like legacy parity; only values computed from the data, nothing from free texts, no
  reference values, keys with aliases only (ADR 0005 §3.18).
- **Legacy parity tests**: for every fixture, the numbers computed by the previous
  program are stored once as JSON in `tests/fixtures/expected/`. Only numbers computed
  from the data are stored, never reference values from literature. The new metrics must
  reproduce them, or deviations must be documented as intentional fixes. The files are
  generated by `tools/legacy_baseline.py` (not run in CI); domain tests compare with
  `tests.parity.assert_parity`, and documented deviations are recorded in
  `tests/fixtures/expected/known_deviations.yaml` so the check keeps guarding the new
  value (ADR 0002).
- **Render smoke test**: the demo content pack renders a draft and a final PDF from the
  600-response 2026.2 fixture without WeasyPrint warnings (CI installs
  `libharfbuzz-subset0`).
- CI (GitHub Actions) runs linting, the data guard and all tests on every pull request.

## 13. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | HTML/CSS → PDF with WeasyPrint | Full design freedom, print features via CSS Paged Media, no browser dependency |
| D2 | Two report types on a shared core | Different structure and texts, no duplicated computation |
| D3 | Metrics are numbers; formatting only in presentation | Comparisons between waves need numbers |
| D4 | Snapshots in SQLite, JSON export | Fast comparisons; same store for the dashboard |
| D5 | No LimeSurvey dependency; input bundle from external script | Program stays independent of LimeSurvey updates |
| D6 | Private content pack; neutral aliases for some instruments | No instrument content in the public repository |
| D7 | AGPL-3.0 | Improvements by others stay open |
| D8 | Python 3.12, uv, ruff, pytest, Conventional Commits | Current standard tooling, clean history |
| D9 | Privacy rules exactly as in the reviewed report, plus the small-number display rule decided by SPOT on 2026-12-05 (ADR 0006) | Reviewed by the responsible authority; changes only with SPOT approval; the added rule only hides values |
| D10 | Input bundles are archived by this program | Snapshots can be recomputed when metric definitions change; one owner for the archive |
| D11 | Survey registry maps LimeSurvey surveys to school and wave | LimeSurvey has no notion of schools; follow-up reports need a stable school id |
| D12 | Empty cells are never an error or warning. Multi-select option empty = not selected (respondent stays in the denominator); any other question empty = not shown (respondent left out of that question's denominator). A scale score is computed only if all its items are present, otherwise it is missing for that respondent, silently. Display conditions are not modelled. This clean-data assumption holds until the quality stage exists (R48–R50) | Real exports contain only completed responses and the synthetic data reflect this; follow-up questions can legitimately be empty, even for every respondent. Keeping all handling of missing or inconsistent answers in one later stage avoids ad-hoc rules spread across validation and features |
| D13 | Archived bundles are never overwritten; a new bundle for the same school and wave gets the next sequence number; the snapshot points to the latest. Amended 2026-12-05 (ADR 0005): the wishes file named in the manifest is archived with the bundle | Every input that ever produced a report stays available and traceable |
| D14 | Free-text answers go to a separate file written by the automation script for manual review by SPOT; this program keeps ignoring their content; required before the new generator replaces the old one. Amended 2026-11-11 (ADR 0004): for `DIAGQ1[other]` to `DIAGQ3[other]` the program uses whether the column is filled, which means the "other" option was chosen, never the text. Amended 2026-12-05 (ADR 0005): the same for `HELPALL[other]`; for report v3 the reviewed wishes reach the report only through the wishes file | The previous report contained free-text answers; they may identify students and need a human review before anything reaches a school |
| D15 | The real content pack is a private repository, reviewed by Johannes before use. First planned from the previous Word template and program; amended 2026-12-05 (ADR 0005): filled from the report v3 template | Texts and reference values stay out of the public repository; v3 replaces the previous report as the basis |

Larger future decisions get their own ADR in `docs/decisions/`.

## 14. Open questions

- Content and structure of the follow-up report.
- Statistical method for "relevant change" between waves (e.g. confidence intervals
  for differences of proportions, Welch test for means).
- Free-text answers: how answers reviewed by SPOT are passed on to schools (format,
  delivery). Extraction for the review is decided (D14); for the wishes question the
  report shows categories and paraphrased examples from the review (ADR 0005).
- Response quality rules, including rules for missing or inconsistent answers
  (section 4.1).
