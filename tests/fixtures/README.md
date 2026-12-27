# Synthetic test fixtures

All datasets in this folder are **generated synthetic data**. They contain no real
responses, no question texts and no answer texts: headings are question codes, cells
are numbers or short answer codes. `tests/test_fixtures.py` loads every file here and
checks this (headings match the code pattern, no cell has surrounding whitespace or
contains whitespace inside or a long string, response ids are unique). The loading
goes through the production readers in `spot_report.ingest`. Add new fixtures here only after they pass that test.

Only the layout of a LimeSurvey export (`export_responses`, headings `code`,
responses `short`) is imitated, see `docs/architecture.md` §3.

## Datasets

| File | Responses | Columns | Format |
|---|---|---|---|
| `synthetic_300.xlsx` | 300 | 75 | XLSX, one sheet, header in row 1 |
| `synthetic_500.xlsx` | 500 | 75 | XLSX, one sheet, header in row 1 |
| `synthetic_800.xlsx` | 800 | 75 | XLSX, one sheet, header in row 1 |
| `synthetic_300.csv` | 300 | 75 | LimeSurvey CSV, generated from the XLSX |
| `synthetic_500.csv` | 500 | 75 | LimeSurvey CSV, generated from the XLSX |
| `synthetic_800.csv` | 800 | 75 | LimeSurvey CSV, generated from the XLSX |
| `synthetic_2026_2_600.csv` | 600 | 79 | LimeSurvey CSV, questionnaire 2026.2, imported (see below) |
| `synthetic_2026_2_small.csv` | 63 | 79 | LimeSurvey CSV, questionnaire 2026.2, small school derived from the 600 |

The files without `2026_2` in the name are for questionnaire 2026.1. For these, the XLSX files are the source. The CSV files are generated from them in the format of
the LimeSurvey CSV export (UTF-8 without BOM, comma, LF line endings, one heading row
of codes, empty cells empty) and must not be edited by hand. After changing or adding
an XLSX fixture, regenerate them:

```bash
uv run python tools/make_csv_fixtures.py          # write the CSV files
uv run python tools/make_csv_fixtures.py --check  # fail if a CSV is out of date
```

`tests/ingest/test_fixture_parity.py` checks that each CSV and its XLSX read into
identical DataFrames; `tests/tools/test_make_csv_fixtures.py` checks that the committed
CSV files are up to date.

The three 2026.1 datasets have the same column structure and differ only in the number of
responses (and, as they are random draws, in the individual values). They are
meant to represent a small, a medium and a large school-wave sample.

### Column structure of the 2026.1 datasets (codes only)

- **Survey metadata** (7 columns): `id` (unique running number), `submitdate`,
  `lastpage`, `startlanguage`, `seed`, `startdate`, `datestamp`. `lastpage`,
  `seed` and `submitdate` are constant, and `startdate` and `datestamp` are empty in
  every row, so tests must not rely on them.
- **Demographics** (3): `DQSEX`, `DQSTUFE` (short codes), `DQAGE` (integer).
- **Diagnosis and help-seeking** (24): `DIAGQ0`, the multi-select blocks
  `DIAGQ1[...]`, `DIAGQ2[...]` and `DIAGQ3[...]` (one column per option, filled with
  a marker code when selected, empty otherwise), `FEHLTAGQ0` and `FEHLTAGQ1`
  (`FEHLTAGQ1` is only partly filled).
- **Symptoms**: `PHQ9[PHQQ1]` to `PHQ9[PHQQ9]` and `GAD7[GADQ1]` to `GAD7[GADQ7]`
  (integers 0 to 3), plus `SIPHQ`.
- **STIG**: five single-item columns, integers on scales of different length.
- **Burnout**: `SBI[SBIQ0]` to `SBI[SBIQ8]` (integers 0 to 5, nine items).
- **RES**: ten items, integers 0 to 4.

Besides the two empty metadata columns, only the 21 multi-select option columns and
`FEHLTAGQ1` contain empty cells; all scale items and the other columns are complete.

## Fixtures for questionnaire 2026.2

`synthetic_2026_2_600.csv` and `synthetic_2026_2_small.csv` follow spec 2026.2
(`src/spot_report/questionnaire/specs/2026.2.yaml`). Their source format is CSV, there
is no XLSX version, so `tools/make_csv_fixtures.py` and the XLSX-based tests do not touch
them. `tests/test_fixtures.py` reads them with spec 2026.2 and validates them against it
without findings.

**Columns (79, codes only).** Metadata `id`, `submitdate`, `lastpage`, `startlanguage`
(`de` or `en`), `seed` (`startdate` and `datestamp`, optional in the spec, are absent);
`DQSEX` (`M`, `W`, `D`), `DQSTUFE` (`Gym1` to `Gym4`), `DQAGE`; `DIAGQ0` (`Ja`, `Nein`,
`NOANS`) with the multi-select blocks `DIAGQ1[...]` and `DIAGQ3[...]`; `FEHLTAGQ0` and
`FEHLTAGQ1`; `PHQ9[...]`, `GAD7[...]`, `SIPHQ`; `SBI[...]` (1 to 6); `StigmaQ1` to
`StigmaQ5`; `HELPNEED` (`HJA`, `HNEIN`, `HNOAN`) with `HELPALL[...]`; `RESI[...]`
(empty for `startlanguage` `en`, as in the survey before 2026-12-18); `ANGE1`,
`ANGE2`. Questions that are not shown to a
respondent are empty (display conditions: `DIAGQ1`/`DIAGQ3` only after `DIAGQ0` `Ja`,
`HELPALL` only after `HELPNEED` `HJA`, `FEHLTAGQ1` only after `FEHLTAGQ0` `FEJA`);
`tests/test_fixtures.py` checks this. `submitdate` is the dummy timestamp of a survey
that is not date-stamped (the only cell with a space, allowed for timestamp columns).

**Free texts.** The four free-text columns (`HELPALL[other]`, `DIAGQ1[other]`,
`DIAGQ3[other]`, `ANGE2`) hold the token `TEXT` in every cell that was filled in the
source and are empty elsewhere, so the fill counts stay (600 responses: 4, 5, 4 and 154
filled cells) and no free text is in the repository.

**How they were produced.** `tools/import_synthetic.py` reads a fully synthetic
LimeSurvey CSV (600 responses, ADR 0005 Q4) from a path given on the command line,
checks it against spec 2026.2 (headings are codes of the spec, cells are codes or
numbers within the spec), replaces the filled free-text cells by the token and writes
both fixtures (UTF-8 without BOM, comma, LF, empty cells empty). Nothing else is
changed: every other cell, the response ids and the column order are those of the
source. The source is never copied as is and its path is not stored here.

The **small-school fixture** is derived from the 600 responses by a fixed rule, without
randomness and without edited cells: for each school level x gender cell, the first `k`
responses of that cell in file order are kept (the quotas are `SMALL_SCHOOL_QUOTAS` in
the tool). The result has 63 responses; the cells are

| Level | `M` | `W` | `D` | Level total |
|---|---|---|---|---|
| `Gym1` | 9 | 12 | 1 | 22 |
| `Gym2` | 6 | 10 | 0 | 16 |
| `Gym3` | 3 | 6 | 2 | 11 |
| `Gym4` | 12 | 0 | 2 | 14 |

so there are cells with 10 or more (3), 5 to 9 (3), 1 to 4 (4) and 0 (2) respondents,
a "diverse" group of 5, and a whole school above the minimum of 10 (privacy rule 1).
It contains `DIAGQ0` `NOANS` (1 response) and `HELPNEED` `HNOAN` (4 responses). The tool
refuses to write the fixture if a quota cannot be filled, one of these answers is
missing or `HELPALL[other]` is not filled in exactly one response. That one filled
`HELPALL[other]` (in `Gym4` `M`) gives the help source `other` a count below 5 (shown as
`<5`, ADR 0006); `DIAGQ1[other]` and `DIAGQ3[other]` are empty, `ANGE2` is filled in 14
responses.

To regenerate or check (the source is not in the repository, ask the maintainers where
the synthetic dataset is kept):

```bash
uv run python tools/import_synthetic.py <source.csv>          # write both fixtures
uv run python tools/import_synthetic.py <source.csv> --check  # fail if one differs
```

`tests/tools/test_import_synthetic.py` tests the tool on a hand-made file; the real
source is not used in CI. The two files must not be edited by hand.

The 2026.2 fixtures are for the readers, validation and (stage 2 of the roadmap) the
features and metrics of questionnaire 2026.2. There is no legacy parity baseline for
them: the previous program does not know questionnaire 2026.2. For the 600-response
fixture there is a prototype baseline instead (see "Prototype baseline" below).

## What they are meant to test

- Readers (R08) and validation (R09): loading CSV and XLSX into a DataFrame, mapping
  columns to codes, the codes-only heading check, id uniqueness.
- Multi-select handling: option column empty means not selected (decision D12).
- Questions that are partly filled (`FEHLTAGQ1`) and empty-by-design columns,
  to exercise the denominator rules of D12.
- Size independence: the same pipeline on 300, 500 and 800 responses.
- Smoke and end-to-end runs of the CLI (`spot-report build --responses ...`).

These datasets are **not** a source of expected numbers: the legacy parity values
belong in `expected/` and must be generated from a documented run, not from this file.

## Legacy parity baseline (`expected/`)

`expected/<dataset>.json` holds, for each XLSX fixture, the numbers the previous
program computed from that dataset (roadmap R13, ADR 0002 in `docs/decisions/`). Only
data-derived numbers are stored: no texts, no chart files, no warnings, no free-text
answers and no reference values from literature. Domain tests (R14–R21) compare their
results with these numbers through `tests/parity.py`; `tests/test_parity.py` checks
the files.

### Regenerating

The files are written by `tools/legacy_baseline.py`, which needs a checkout of the
previous program and an environment with its pinned requirements; see the script's
docstring for the commands. It is not run in CI. Regenerate only when a fixture
changes or the previous program is corrected, and say so in the pull request;
`--check` reports files that are out of date. Never edit the JSON by hand.

### Format

```json
{
  "header": {
    "schema_version": 1,
    "dataset": "synthetic_300",
    "source": "synthetic_300.xlsx",
    "generated_by": "previous program, commit <short sha>",
    "generator": "tools/legacy_baseline.py",
    "environment": "Python ..., pandas ..., numpy ..., matplotlib ..., openpyxl ...",
    "rounding": { "...": "how `value` was rounded, per kind" },
    "excluded": { "<key>": "why it is not stored" }
  },
  "values": {
    "demography.gender.count.M": {"kind": "count", "value": 155},
    "demography.gender.pct.M": {"kind": "percent", "value": 52, "decimals": 0,
      "unrounded": 51.666666666666664, "numerator": 155, "denominator": 300},
    "burnout.sbi.mean.total": {"kind": "statistic", "value": 31.2, "decimals": 2,
      "unrounded": 31.196666666666665},
    "stigma.all.chart.box.Q1.median": {"kind": "statistic", "value": 4.0,
      "decimals": null, "unrounded": null}
  }
}
```

Keys are the dotted paths of the previous program's report context (its own key
names, some German), plus a few `chart` groups for numbers that only its charts show.
The segment that names an aliased instrument is replaced by the alias (`res`).

| Kind | Fields | Meaning |
|---|---|---|
| `count` | `value` | exact integer |
| `percent` | `value`, `decimals`, `unrounded`, `numerator`, `denominator` | `value` is the percentage as shown (half-up rounded to `decimals`), `unrounded` the exact percentage `100 * numerator / denominator` (`null` for denominator 0, which the previous program showed as 0 %) |
| `statistic` | `value`, `decimals`, `unrounded` | mean or SD as shown (Python `format` to `decimals`) with the float behind it; `decimals: null` means the number was not shown as text (box plot lines) and `value` is unrounded; `value: null` means undefined |

### Key groups per domain

| Domain (task) | Keys | Notes on the legacy computation |
|---|---|---|
| Demography (R14) | `demography.all`, `.gender.{count,pct}.{M,W,D}`, `.level.{count,pct}.Gym1-4`, `.age_chart.count.<age>` | percentages use all respondents as denominator (an empty answer would not be dropped) |
| Diagnoses, help, treatment (R15) | `diagnoses.top.{n,pct}`; `.count.<type>`, `.pct.<type>`; `.help.{count,pct}.<option>`; `.help_usage.{n0..n3,n4p,p0..p3,p4p}`; `.help_upset.K1-K6.<pattern>`; `.treatment.{count,pct}.<option>` | type percentages use all respondents as denominator, help and treatment percentages the diagnosed; `help_usage` counts selected help sources per diagnosed respondent (`NIEM` counts as none; `KLIN` included; the filled "other" text not included); `<type>` `andereDiag` and `<option>` `OTHER` count filled "other" texts; `help_upset` holds the chart's six columns (two most frequent single, pair and triple patterns of help sources, ties by pattern name, padded with `empty`), the key naming the column and its pattern joined by `+` |
| Absences (R16) | `absences.top.{n,pct}`, `.bucket.{count,pct}.FE01/FE05/FE10/FE20` | `top` denominator: all respondents; bucket denominator: respondents with `FEJA` |
| Symptoms (R17) | `symptoms.{phq9,gad7}.top.{n,pct}`, `.sev.{count,pct,diagcount}.<band>`; `.combined.top`; `.suicidal.{top,dist}`; `.impairment.{top,dist}` | `top`: cut-off (sum ≥ 10; item 9 and impairment ≥ 2); `diagcount`: band × depression (PHQ-9) or anxiety (GAD-7) diagnosis option; band `mod_severe` is the new `moderately_severe` |
| Association (R18) | `assoc.overlap.*`, `assoc.table_all.<category>.<status>`, `assoc.by_level.Gym1-4.<category>.<status>` | categories `severe` (PHQ-9 or GAD-7 ≥ 10), `moderate` (either 5–9, not severe; called `medium` in the new metrics, ADR 0004), `mildnone`; status `known_diag`, `treated` (diagnosed and any treatment option), `unknown_diag` (not diagnosed) |
| Stigma (R19) | `stigma.all.stats.{mean,sd}.Q1-Q5`; `stigma.{all,burdened}.chart.box.Q1-Q5.{n,median,q1,q3,whislo,whishi}` | box plots from matplotlib (quartiles linear, whiskers 1.5 IQR); `burdened` = PHQ-9 or GAD-7 cut-off |
| Burnout (R20) | `burnout.sbi.{mean,sd}.{exhaustion,cynicism,total}` | means of per-person sums |
| Resilience (R21) | `resilience.res.{all,burdened,nonburdened}.{n,mean,sd}`, `resilience.res.hist.{n,count.<score>}` | `nonburdened`: at least one symptom score and no cut-off |

Key groups of removed metrics (roadmap R81). The files keep these keys as generated,
but no test compares them any more, because the metrics (or helper) they checked no
longer exist:

- `demography.age_chart.count.*` (age distribution);
- `diagnoses.top.*`, `diagnoses.help.*`, `diagnoses.help_usage.*`,
  `diagnoses.help_upset.*` (diagnosis share, help sources, help usage and combinations);
- `symptoms.{phq9,gad7}.sev.diagcount.*` (severity by diagnosis option);
- `assoc.by_level.*` (association per school level);
- `stigma.{all,burdened}.chart.box.Q1-Q5.{whislo,whishi}` (box-plot whiskers; the other
  box keys are still compared);
- `resilience.res.hist.*` (resilience histogram).

### Comparing in tests

```python
from tests.parity import assert_parity, load_expected

expected = load_expected("synthetic_300")  # typed access, e.g. .count(key)
assert_parity("synthetic_300", "demography.gender.pct.M", share)  # share in [0, 1]
```

`assert_parity` takes the new, unrounded value. Counts must be equal. For a
percentage the new value is a share and is compared as a percentage. Where the file
has an unrounded legacy value, the new value must match it within a relative
tolerance of 1e-9; otherwise it is rounded half-up (`decimal.Decimal`) to the legacy
`decimals` and must equal the shown value. `None` matches only `null`.

### Known deviations

A difference found by a domain task is not fixed in that task. It is recorded in
`expected/known_deviations.yaml` (dataset or `*`, key, legacy value as shown, new value
in the units of the entry, task id, reason) and explained in the pull request. For a
recorded key `assert_parity` requires the recorded **new** value, so later changes are
still caught, and fails when the key matches the legacy value again (stale entry: remove
it). The list starts empty.

## Prototype baseline (`expected/synthetic_2026_2_600.json`)

The numbers the report v3 prototype scripts compute from the 600-response fixture
(roadmap R58, ADR 0005 §3.18), for the comparisons of the stage 2 domain tasks
(R59–R68). The file has the format above and is read by the same helpers
(`load_expected`, `assert_parity`, known deviations); `expected_datasets()` lists only
the legacy files (the 2026.1 parity tests iterate over it),
`expected_datasets(generator=PROTOTYPE_GENERATOR)` the prototype file. Its header names
`tools/prototype_baseline.py` as `generator`, the commit of the private content pack and
a hash of the two scripts as `generated_by` and `prototype_sha256`, and lists in
`excluded` the groups of printed numbers that are not stored, with the reason.

**How it was produced.** `tools/prototype_baseline.py` (see its docstring for the
commands; not run in CI) imports the prototype read-only and runs its own loading and
scoring unchanged (STIG items 1 and 3 reversed, SBI on 1–6, the RES sum of the German
version, help-source flags and groups, the diagnosis flag). From that frame it computes
the unrounded numbers the prototype's number script prints, with the script's masks and
denominators, plus the group shares of the prototype's figures 1 to 3 (help sources of
non-burdened seekers, help answers of the burden groups, burdened without diagnosis per
gender cell). It runs on the synthetic source CSV the fixture was imported from, after
checking that it equals the fixture except for the free-text cells, so the numbers are
the fixture's. `--verify` also runs the number script itself with its output discarded
and lists every count, fraction and mean it formats that is not stored; all of them
belong to the `excluded` groups. Nothing derived from free texts (wish categories), no
reference value or display threshold of the prototype's configuration, no label and no
text is stored; keys use the aliases `res` and `stig`. Never edit the file by hand.

**Keys** mirror the metric ids of ADR 0005 appendix A.1 (with the suffixes of
architecture §6.2.1), followed by the measure:

| Metric kind | Keys | Kind |
|---|---|---|
| Proportion | `<id>.k`, `<id>.n`, `<id>.pct` | count, count, percent (`numerator` k, `denominator` n) |
| Distribution | `<id>.n`, `<id>.count.<category>`, `<id>.pct.<category>` | count, count, percent |
| Summary | `<id>.n`, `<id>.mean`, `<id>.sd`, `<id>.median` (`.min`, `.max` for age) | count, statistic |

Statistics are stored unrounded with the value as the prototype shows it (means and
SDs 1 decimal, scale medians 0, half-up). Where the prototype computed a number for a
population that has no id in appendix A.1 (e.g. PHQ-9 cut-off of the "diverse" group,
STIG item 4 by level and gender, SBI subscales by gender), the key still uses the
standard suffix; such keys are not a reason to add a metric. A key without suffix is
the whole school.

| Group | Keys | Prototype definition (where it differs from architecture §6.2.1, compare `n`) |
|---|---|---|
| `demography.respondents.count` | 1 | responses with a submit date |
| `demography.{level,gender,level_gender}.distribution` | 9, 7, 25 | `n` = all respondents |
| `demography.language.distribution.count.{de,en}` | 2 | counts only |
| `demography.age.summary.{mean,median,min,max}` | 4 | no `n` printed |
| `symptoms.{phq9,gad7}.severity` | 11, 9 | `n` = all respondents; sums with missing items count as complete (pandas `sum` skips gaps) |
| `symptoms.{phq9,gad7}.cutoff10[.w/.m/.d/.depression_diagnosis/.anxiety_diagnosis]` | 15, 15 | `n` = whole group; the diagnosis groups are the `DIAGQ1` option ticked |
| `symptoms.combined.burdened[.<crosstab>/.d/.gymN_d/.diagnosed/.not_diagnosed_no]` | 66 | `n` = whole group; burdened = PHQ-9 or GAD-7 sum ≥ 10, never undetermined |
| `symptoms.combined.both` | 3 | `n` = all respondents (A.1: respondents with both scores) |
| `symptoms.groups.{burdened_diagnosed,burdened_not_diagnosed}[.<gender cell>]` | 3, 33 | `n` = all respondents or the gender cell (figure 1); "not diagnosed" = `DIAGQ0` not `Ja`, including `NOANS` and empty |
| `symptoms.impairment.{distribution,cutoff2}[.burdened/.nonburdened]` | 27, 9 | `n` = whole group |
| `symptoms.phq9_item9.{distribution,cutoff1,cutoff2}` | 9, 3, 3 | `n` = all respondents |
| `association.symptoms.category` | 7 | `mildnone`/`medium`/`severe` as the prototype's combined grouping; `n` = all |
| `association.<category>.diagnosis_status` | 5 each | counts only; `n` = category size; `diagnosed_untreated` = diagnosed minus treated (the prototype prints diagnosed and treated); treated = medication, therapy or filled "other" |
| `absences.absence.reported[.<crosstab>/.burdened/.nonburdened]` | 51 | `n` = whole group, including empty `FEHLTAGQ0` |
| `absences.days.distribution` | 11 | `n` = respondents with `FEJA` |
| `absences.days.distribution.{burdened,nonburdened}` | 13 each | `n` = whole group, extra category `none` (not `FEJA`) |
| `absences.days.6plus[.burdened/.nonburdened]` | 9 | `n` = whole group |
| `burnout.sbi.{exhaustion,cynicism,total}[.<sub>]` | 36 each | whole school `n`, mean, SD, median; groups `.gymN`, `.w`, `.m`, burden (n = group size) and level × gender cells (mean, n) |
| `burnout.sbi.item1`…`item9` | 3 each | position = spec column order (`SBIQ0` is item 1) |
| `resilience.res.total[.<crosstab>/.burdened/.nonburdened]`, `.n_missing` | 40 | `n_missing` = responses without a complete RES (in this fixture the English ones) |
| `stigma.stig.item1`…`item5[.burdened/.nonburdened]` | 12 each | items 1 and 3 reversed by the prototype; `n`, mean, SD, median |
| `stigma.stig.{item1,item4,item5}.<crosstab>` | +28 each | mean and `n` |
| `help.need.distribution[.burdened/.nonburdened/.burdened_diagnosed/.burdened_not_diagnosed]` | 35 | `n` = all respondents or whole group, including empty `HELPNEED` |
| `help.need.sought[.<crosstab>/.diagnosed/.burdened_not_diagnosed]`, `help.need.none.burdened_not_diagnosed` | 51, 3 | `n` = whole group |
| `help.source.<code>.{seekers,seekers_burdened,seekers_diagnosed,seekers_nonburdened}` | 12 per code | `NIEM` does not override other sources; `.seekers_nonburdened` from figure 3; `NIEM` from the "nobody" group row |
| `help.source.schu.burdened_all`, `help.source_group.school.{burdened_all,all}` | 3, 6 | `n` = all burdened or all respondents |
| `help.source_group.<group>.{seekers,seekers_burdened,seekers_diagnosed}` | 9 each | group = any of its sources; `other` = filled `HELPALL[other]`, not overridden by `NIEM` |
| `diagnoses.diagnosis.distribution` | 7 | `n` = all respondents |
| `diagnoses.type.<code>` (incl. `other`) | 3 each | `n` = all respondents; `other` = filled `DIAGQ1[other]` |
| `diagnoses.treatment.{any,notrn,medi,ther,other}.diagnosed` | 3 each | `n` = `DIAGQ0` `Ja`; `medi`, `ther`, `other` count every filled cell, not only the diagnosed |
| `wishes.suggestion.reported` | 3 | `n` = all respondents, including empty `ANGE1` |

`<crosstab>` is the prototype's crosstab: `.gymN_w`, `.gymN_m`, `.gymN`, `.w`, `.m` and
the whole school (its "diverse" cells are not in the crosstab tables). In this fixture
no scale item, `DQSEX`, `DQSTUFE`, `DIAGQ0`, `HELPNEED` or `FEHLTAGQ0` is empty, so most
of the denominator differences above do not change a number here; a domain task that
finds a difference records it in `known_deviations.yaml` (dataset
`synthetic_2026_2_600`) like a legacy deviation.
