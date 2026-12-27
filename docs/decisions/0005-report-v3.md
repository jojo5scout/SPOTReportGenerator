# 0005 Report v3

Status: accepted (2026-12-05, Johannes). Section 2 records decisions Johannes took
between 2026-11-20 and 2026-12-03. Section 3 resolves the conflicts with CLAUDE.md, the
architecture and earlier ADRs, and section 4 lists the answers to the questions of the
first draft of this record (Q0 to Q15).

## 1. Context

The initial report is rewritten as "report v3". Its master is a Jinja template written in
Markdown (final version of 2026-12-03), with a list of metric ids and inputs, a list of
open points, questionnaire version 2026.2 and a design made in Claude Design: a print
stylesheet and 34 example pages. All of these are in the private content pack repository
(`vorlagen/v3/`), because they contain report texts, item texts and reference values.
Two prototype scripts there computed the example numbers and drew the eight figures from
raw data; they are a reference for computation and look only.

The roadmap milestones M4 and M5 described the previous report (Word-based content pack,
old charts). This record states what v3 changes for the generator, and appendix A
compares the template with `main` as of 2026-12-05 (spec 2026.1, metrics of R14–R21 and
ADR 0004) and with the LimeSurvey structure of survey 751658 as corrected on 2026-12-05.
Nothing in this record contains report texts, item texts, reference values or real
instrument names.

## 2. Decisions taken before this record (open points, sections 0 to 3)

### 2.1 How the report is generated

- No language-model interface. The report is a fixed template with number placeholders
  and text variants V1 to V24 (V4, V5 and V12 are no longer used); the variant shown is
  chosen by fixed comparison rules (2.3) and small-number conditions (ADR 0006).
- Every report has the same six core results in the same order, on one page, followed by
  a visible note that the order says nothing about importance.

### 2.2 Definitions

- "Burdened" (`burdened == True`: PHQ-9 ≥ 10 or GAD-7 ≥ 10) keeps its definition and its
  metric suffixes `.burdened` / `.nonburdened`; only the German term in the report
  changed.
- "No diagnosis reported" means `DIAGQ0` is "no" **or** "prefer not to answer"
  (2026-11-20). The groups of chapter 4.3 are therefore: not burdened, burdened with a
  reported diagnosis (`burdened_diagnosed`), burdened without a reported diagnosis
  (`burdened_not_diagnosed`). The spelling of these suffixes is fixed (2026-11-27).
- School levels are fixed to `Gym1` to `Gym4`; their labels come from `labels.yaml`, not
  from the school configuration.
- Answers "prefer not to answer" (`DIAGQ0`, `HELPNEED`) are shown as a category of
  their own, never folded into "no" in tables.

### 2.3 Comparison rules A to D

Thresholds confirmed on 2026-11-27; they are the same for every school:

| Rule | Compares | Result | Threshold |
|---|---|---|---|
| A | shares of two groups | higher / similar / lower | difference below 5 percentage points is "similar"; only if both groups have at least 30 respondents, otherwise no sentence |
| B | means of two groups | higher / similar / lower | difference below 0.2 SD (SD of all respondents) is "similar"; both groups at least 30 |
| C | size of a mean difference | four bands | below 0.2 SD, 0.2 to below 0.5, 0.5 to below 0.8, from 0.8; also for the distance to a reference value, using the reference's SD |
| D | one share in words | eight verbal bands | bands of the rounded share at 20, 30, 34, 46, 55, 65 and 75 %; counts 1 to 4 and 0 have their own wording |

No statistical tests are computed. A level's participation rate below 50 % triggers a
caution sentence. The wording of the bands is report text and lives in the content pack.

Amended 2026-12-07 (Johannes): rules A and D work with the shares as the report prints
them, rounded half-up to whole percentages, so that text and numbers agree (rule D as
in the template and its appendix A; rule A so that "similar" never stands next to two
printed shares 5 or more points apart). Rules B and C use the exact means (rule C
against a reference value uses the mean rounded to one decimal, 3.12). The minimum of
30 counts the valid answers `n` of each compared metric.

### 2.4 Structure and numbering

- Chapters 1 to 9 and appendices A to F. Chapter 5 holds help-seeking (5.1, 5.2),
  diagnoses (5.3) and stigma (5.4); chapter 9 is the conclusion with support contacts.
- Tables 1 to 12 and figures 1 to 8 are numbered in order of appearance. Appendix C and D
  tables have fixed numbers A1 to A5 (A1 references, A2 SBI items, A3 STIG items, A4
  diagnoses, A5 treatment). Appendix E tables are numbered E1 to E11 in order of the
  appendix. The table in appendix B has no number.
- All tables by school level and gender are in appendix E and share one layout: levels in
  rows, gender in columns, totals in the last row and column; a "diverse" column only
  from 10 respondents (the minimum group size).

### 2.5 Instruments and scoring

- STIG items 1 and 3 are reverse-scored, value = 11 − answer, so that a higher value is
  more favourable for all five items (2026-11-30). Their figure shows group means instead
  of box plots; quartiles per item are no longer needed.
- The appendix no longer has item tables for PHQ-9, GAD-7 and RES. It has item means and
  SDs for the nine SBI items (A2), SD and median of the STIG items by burden group (A3),
  diagnoses (A4) and type of current treatment (A5).
- SBI is reported with the two subscales of ADR 0004 on the 1–6 answer scale of
  questionnaire 2026.2.

### 2.6 Small numbers

Counts of 1 to 4 are shown as `<5` without a share: ADR 0006 (accepted 2026-12-05).

### 2.7 Free texts and wishes

The generator never reads free-text content (D14). Wish categories, numbers of mentions
and paraphrased examples come from SPOT's manual review as a separate input (3.17). The
yes/no question `ANGE1` is analysed (`wishes.suggestion.reported`); this replaces the line
"`ANGE1` not analysed" of ADR 0004.

### 2.8 Public and private content

The report itself now names the RES instrument and shows its reference values and
citations; STIG wording is shown in full. This changes what a *report* may contain, not
what this repository may contain (3.4). The licence for the RES instrument must be
confirmed before the first report reaches a school; this is tracked outside the
repository.

## 3. Resolution of conflicts

### 3.1 Small-number rule

The rule adds a suppression rule to architecture §9, which CLAUDE.md does not allow
without SPOT's decision. It is documented in ADR 0006, accepted on 2026-12-05;
architecture §9 and D9 are updated accordingly, and roadmap R26 implements it.

### 3.2 Roadmap M4 and M5

The tasks R24 to R38 and R51 described the previous report. They are rewritten for v3:
tasks that keep their purpose keep their id with a v3 scope (R24 to R29, R38, R39, R51);
R30 to R37 are replaced by new tasks R53 to R81 in five stages. The burnout/resilience
scatter plot and the help-pattern chart of the previous report are dropped.

### 3.3 Content pack v3

The private content pack is filled from the v3 template, not from the previous Word
template (D15 amended). It holds the chapter templates (HTML with the template's Jinja
expressions), `labels.yaml`, `references.yaml`, the school and canton configurations,
cover photos and the SPOT logo. The public repository holds only layout, macros, CSS,
fonts and `examples/content-demo/` with placeholder texts. Details: architecture §8.

### 3.4 Instrument aliases

`RES` and `STIG` stay the names in this repository, including metric ids, spec, code and
docs, although the STIG questionnaire may now be public: metric ids are a stored
contract, and the name check keeps working unchanged. Real names, item wording and
reference values appear only in the content pack.

### 3.5 Metric id segments (Q10)

Ids keep three or four segments (`validate_metric_id`). The template's
`help.source_group.school.all.burdened_diagnosed` and `.burdened_not_diagnosed` (five
segments) become `help.source_group.school.burdened_diagnosed_all` and
`help.source_group.school.burdened_not_diagnosed_all`: a denominator "the whole group"
is the suffix `<group>_all`, as the template already does with `burdened_all`.
`demography.level_gender.count` becomes `demography.level_gender.distribution`, because
the measure segment `count` is used for the kind `Count` elsewhere. The template in the
content pack adopts both.

### 3.6 Questionnaire spec format

Spec 2026.2 needs features the loader rejects today:

- a single-choice question with a yes code **and** a "prefer not to answer" code
  (`DIAGQ0`, `HELPNEED`): `yes_code` currently requires exactly two codes. New optional
  key `no_answer_code`; `yes_code` is then one of three codes.
- `reverse: [<columns>]` in a scale: the score of these items is
  `min + max − answer`, applied wherever the item is scored (features and metrics read
  it from the spec; never hard-coded).
- an item offset per scale, for SBI in spec 2026.1 (3.8).
- optional metadata columns. The survey of 2026.2 was first not date-stamped; the
  corrected structure of 2026-12-05 is date-stamped, so real exports contain
  `startdate` and `datestamp` again, while the synthetic 2026.2 data lack them. Both are
  optional in spec 2026.2 and, like all metadata, never analysed: fieldwork dates still
  come from the manifest (ADR 0004), and response timestamps are neither read nor
  logged.
- an analysed language column: `startlanguage` (codes `de`, `en`) is metadata, and
  metadata is "never analysed"; `demography.language.distribution` needs it. The spec
  names it as `language: {column: startlanguage, codes: [de, en]}`; validation checks
  its codes; no other metadata becomes analysed.
- code groups: of a multi-select question (`groups:` under `HELPALL`: which options form
  "private", "school", "professional", "other", "nobody") and of a single-choice
  question (`FEHLTAGQ1`: the buckets of "6 days or more"). These are scoring rules
  (codes only) and belong in the spec, so that metric modules hard-code no answer codes;
  their labels belong in `labels.yaml`.

### 3.7 Decision D14 amended for `HELPALL[other]` (Q9)

D14 as amended in ADR 0004 allows reading whether `DIAGQ1[other]` to `DIAGQ3[other]` are
filled. It is extended to `HELPALL[other]`: a filled column counts as the help source
`other`, after the spec's options, in the per-option and per-group metrics of the help
domain. "Nobody" (`NIEM`, the spec's none option, exclusive in the survey) overrides it as
in ADR 0004 (11a). Only whether the column is filled is used, never the text; the text is
never interpreted, logged, stored or shown. `DIAGQ2` and its `[other]` column do not exist
in 2026.2.

**Known limitation.** In LimeSurvey multi-select questions only the "other" text is
stored; there is no option column, and the setting `other_comment_mandatory` does not
exist for this question type. A respondent who ticks "other" without typing a text,
next to other answers, leaves no trace in the export. The counts of `other` in `HELPALL`,
`DIAGQ1` and `DIAGQ3` (and through `DIAGQ3` the feature `treatment_any`) are therefore
lower bounds. The methods appendix of the report may say so; the program cannot detect
it.

### 3.8 One metric id across questionnaire versions (Q5 to Q8)

2026.2 changes the meaning of numbers under existing ids: STIG items 1 and 3 are
reversed, SBI answers move from 0–5 to 1–6, `FEHLTAGQ0` asks about the last 3 months
instead of the school year, and `FEHLTAGQ1` has new buckets (`FE01` keeps its code with a
new meaning). Decided:

- the report v3 is rendered for questionnaire 2026.2 and later only; `build` for 2026.1
  stops with a clear message (exit code 3); validation and snapshots of 2026.1 keep
  working (Q5);
- spec 2026.1 gets the same STIG `reverse` (identical items, Q6);
- spec 2026.1 gets an SBI item offset of +1, so every stored SBI number is on the 1–6
  basis (Q7);
- absence ids stay; `MetricDefinition` gets `comparable_since`, the first questionnaire
  version whose numbers are comparable under the id (`2026.2` for the absence ids),
  which the comparison engine (R46) uses (Q8).

`METRICS_VERSION` is not bumped and no migration is needed: no snapshot has been written
outside tests yet (as in ADR 0004). These changes must be merged before `build` (R28)
stores real snapshots. Differences from the previous program on the 2026.1 fixtures go
to `known_deviations.yaml`.

### 3.9 Stored distributions stay partitions

A `Distribution` is a partition (`n` is the sum of its counts). The template's helper
category `diagnosed` (treated plus untreated) in `association.*.diagnosis_status` is a sum
computed in the presentation, not stored. For a spec whose `DIAGQ0` has a no-answer code
the distributions get a fourth category `no_answer`; respondents with an empty `DIAGQ0`
stay `n_missing`.

### 3.10 Charts are built from metrics only

All v3 figures are drawn from the `MetricSet`, reference values, the wishes file (figure
8) and design tokens. No figure needs person-level values, so the read-only access to the
feature table in architecture §10 is withdrawn. Appendix A.2 lists the metrics each
figure needs, including two the template does not list.

### 3.11 Names in `present/`

The template names the comparison rules `present/compare.py`. `compare/` is the package
of the follow-up comparison engine (architecture §5, R46), so the rules module is
`present/rules.py`. The thresholds of 2.3 are public method constants there (a frozen
dataclass), not per-school configuration.

### 3.12 Rounding inside templates

Jinja's `round` filter uses Python's `round` (half to even). Templates never round
themselves; rounded values come from `present/formatting.py` (half-up via `Decimal`),
including the rounded means that feed comparisons with reference values.

### 3.13 Free-text answers to schools

Architecture §1 and §14 said it is open how reviewed free-text answers reach schools.
For the wishes question, v3 decides it: categories, numbers of mentions and paraphrased
examples from SPOT's review appear in chapter 8; examples only from 5 mentions
(ADR 0006). No other free text reaches a report.

### 3.14 Design and colours (Q13, Q15)

- `report.css` addresses tables and chapters by number-based ids (`#tab-10`, `#tab-A1`,
  `#tab-A3`, `#kap-1`, `#anh-E`). With automatic numbering these become key-based ids
  (`#tab-wishes`, `#chap-core`, …); the fixed numbers A1 to A5 may keep theirs.
- The block "Nur Design-Canvas" at the end of `report.css` is for the browser preview
  only and overrides print rules (chapter page breaks, table-of-contents page numbers);
  it is not shipped.
- **All colours come from `templates/design.toml`**, derived from `report.css`,
  including the chart colours. The colours of the prototype figures were placeholders
  and are not used. Roadmap R27 proposes a chart palette from these tokens (including
  colours for female and male students and for respondents with and without elevated
  burden); Johannes approves it on the test page.
- The cover's draft marker appears only with `--draft` and in the demo pack (Q15).
- The SPOT logo is a brand asset of the content pack; the demo pack uses a neutral
  placeholder.

Amended 2026-12-06 (Johannes): the chart palette uses the colours of the prototype
figures, defined in `templates/design.toml`; fonts, text and table colours stay from
`report.css`. The colour `#1F5FAE` serves four roles (elevated burden, boys dark, help
sought, the bars of figure 8) but never two in the same figure. Known limitation,
accepted for now: in greyscale print the colours for female and male students are hard
to tell apart (light pair the same grey, dark pair close); in figure 1 they stay
distinguishable by position, legend and the group size under each bar. The pair "1 to
5 days" / "no days" of figure 5 is also close in greyscale; each segment carries its
share label.

### 3.15 Metrics the report does not use are removed (Q14)

Only metrics that the template, its figures or its appendix use are kept. The others are
deleted, not commented out: archived bundles and `recompute` (R50) can restore them, and
no snapshot has been stored yet, so no migration is needed. Where it is unclear whether
a piece of code is still needed, it is commented out instead, with a comment that says
why it was kept and which decision removes it for good. Removed in roadmap R81:

| Id | Reason |
|---|---|
| `demography.age.distribution` | replaced by `demography.age.summary` |
| `diagnoses.diagnosis.reported` | replaced by `diagnoses.diagnosis.distribution` |
| `diagnoses.help.<option>.diagnosed` (`bera haus kind klin niem other psya psyo schu selb`) | `DIAGQ2` removed; help sources come from `HELPALL` |
| `diagnoses.help_usage.sources.diagnosed` | as above |
| `diagnoses.help_patterns.combinations.diagnosed` | as above; the help-pattern chart is dropped |
| `symptoms.phq9.severity.depression_diagnosis`, `symptoms.gad7.severity.anxiety_diagnosis` | the appendix uses `symptoms.*.cutoff10.*_diagnosis` |
| `association.<category>.diagnosis_status.<level>` (`mildnone medium severe` × `gym1`…`gym4`) | appendix table E3 has no level breakdown |
| `resilience.res.histogram` | the RES figure shows group means |

With these ids, `PatternCounts`, `top_patterns` (ADR 0003) and `metrics.stats.box_whiskers`
lose their last user; R81 removes them too (with the `pattern_counts` kind in the
store schema comment), and ADR 0003 is marked as superseded for the
type. Parity tests of removed ids are deleted and their entries in
`known_deviations.yaml` removed; the legacy expected files stay as generated. The new ids
of appendix A.1 are limited in the same way: only the subgroups the template, figures and
appendix use are computed.

### 3.16 Cover (Q3)

The cover has two variants in `templates/`: variant B with a school-specific photo and
variant A without. The photo lies in the content pack under
`schools/<school_id>/cover.jpg` and is named in `schools/<school_id>.yaml`; if the
entry or the file is missing, the generator uses variant A automatically. Photos are
never in the public repository; the demo pack uses variant A.

### 3.17 Draft and final report (Q2)

The report no longer reaches the school directly from the automated run. The cron job
produces a draft report and the free-text file (R52); SPOT reviews the free texts and
writes `wishes.yaml` and copies it into the bundle on the server; SPOT then starts the
final run by hand (`--final <SID>` of the automation script, roadmap R42). Draft and
final report are e-mailed to SPOT only; SPOT forwards the final report to the school.
The script reads no incoming e-mails; direct delivery to schools may become an option
later. `wishes.yaml` (schema version, persons with text, mentions in total, categories
with key, mentions, paraphrased examples) is an optional file of the input bundle, named
in the manifest and archived with it (D13 amended). `build` stops (exit code 3) when
`ANGE1` has yes answers and no wishes file is given, unless `--draft` is set; a draft
shows a placeholder in chapter 8 and the draft marker on the cover.

### 3.18 Prototype baseline (Q12)

For the 600-response fixture, a local tool stores the prototype's numbers once in
`tests/fixtures/expected/`, compared like legacy parity. Conditions: only values computed
from the data; nothing from `wish_mentions()` or any other assignment of free texts; no
reference values from the prototype's configuration; keys use the aliases only.

### 3.19 Template errors

Errors found in the template are corrected when the chapter templates are written
(roadmap stage 4); each chapter task lists those of its chapters: raw counts that bypass
the small-number rule, Jinja `round`, severity category codes written as score ranges,
filters used but missing from the macro list (`lt5`, `date`, `help_label`), the ids of
3.5, the association sum of 3.9, and the cases "difference 0.0" of V19 and V24 that the
template notes as not handled.

## 4. Answers to the questions of the draft

| # | Question | Decision (2026-12-05) |
|---|---|---|
| Q0 | Accept ADR 0006 | accepted, including the stacked-bar rule of its open point |
| Q1 | School configuration | one YAML file per school in the content pack, `schools/<school_id>.yaml` (stable fields, `waves.<label>` with enrolment and fieldwork description, optional cover photo); canton services in `cantons/<canton>.yaml`, overridable per school; SPOT contact in `pack.yaml`; school id and name from the manifest; missing file or wave entry: exit code 3 |
| Q2 | Wishes file | as in 3.17 |
| Q3 | Cover | variant B with a school-specific photo, automatic fallback to variant A (3.16) |
| Q4 | Fixtures 2026.2 | `results-survey751658.csv` is the dataset of the example pages and fully synthetic, including its free texts; import script and small-school fixture as proposed (roadmap R55) |
| Q5 | Report v3 only from 2026.2 | yes (3.8) |
| Q6 | STIG reversal in 2026.1 | yes |
| Q7 | SBI 2026.1 on the 1–6 basis | yes, item offset +1 |
| Q8 | Absence ids | kept, `comparable_since` |
| Q9 | `HELPALL[other]` | counts as source `other`, `NIEM` overrides; D14 extended (3.7) with the known limitation |
| Q10 | Id renames | as in 3.5 |
| Q11 | Denominators of new group metrics | as in architecture §6.2.1, including the D12 exception for `absences.days.6plus.<group>` |
| Q12 | Prototype baseline | yes, with the conditions of 3.18 |
| Q13 | Chart colours | from `design.toml`, derived from `report.css`; palette proposed in R27 (3.14) |
| Q14 | Unused metrics | removed (3.15) |
| Q15 | Draft marker | with `--draft` and in the demo pack |

## 5. Consequences

- Stage 1 (spec 2026.2 and fixtures) blocks almost all metric work.
- The registry gains the domains `help` and `wishes` and loses the ids of 3.15.
- The content pack template adopts the id renames of 3.5 and the corrections of 3.19.
- Architecture §2.1, §6.2.1, §8, §9, §10 and the decisions D9, D13, D14 and D15 are
  updated with this record.

## Appendix A. Template compared with `main` (2026-12-05)

Status: **exists** (id and meaning as needed), **change** (exists, needs a change),
**new**, **removed** (on `main`, deleted by R81, 3.15). The status of 2026-11-25 in the
template's variable list was checked again against the code; differences are noted.

Subgroup suffixes (architecture §6.2.1): `.w .m .d` gender; `.gym1`…`.gym4` level;
`.gym1_w` … `.gym4_d` level × gender; `.burdened .nonburdened`; `.diagnosed`;
`.not_diagnosed_no` (`DIAGQ0` "no"); `.burdened_diagnosed .burdened_not_diagnosed`;
help bases `.seekers .seekers_burdened .seekers_nonburdened .seekers_diagnosed` and
`.burdened_all .burdened_diagnosed_all .burdened_not_diagnosed_all`. The **crosstab
set** is `.w .m .d`, `.gymN` and `.gymN_w .gymN_m .gymN_d` (the "diverse" column and
its cells are shown only from 10 respondents).

### A.1 Metrics

| Id | Kind | Status | Subgroups and notes |
|---|---|---|---|
| `demography.respondents.count` | Count | exists | |
| `demography.gender.distribution` | Distribution | exists | |
| `demography.level.distribution` | Distribution | exists | |
| `demography.age.distribution` | Distribution | removed | |
| `demography.age.summary` | Summary | new | |
| `demography.level_gender.distribution` | Distribution | new | template: `.count` (3.5); categories `Gym1_W` … `Gym4_D` |
| `demography.language.distribution` | Distribution | new | language column (3.6) |
| `demography.gender.female.burdened_not_diagnosed` | Proportion | new | |
| `symptoms.phq9.severity`, `symptoms.gad7.severity` | Distribution | exists | template writes score ranges; must use the category codes |
| `symptoms.{phq9,gad7}.severity.{depression,anxiety}_diagnosis` | Distribution | removed | |
| `symptoms.phq9.cutoff10`, `symptoms.gad7.cutoff10` | Proportion | exists | |
| `symptoms.{phq9,gad7}.cutoff10.{w,m}` | Proportion | new | |
| `symptoms.phq9.cutoff10.depression_diagnosis`, `symptoms.gad7.cutoff10.anxiety_diagnosis` | Proportion | new | group = option ticked |
| `symptoms.combined.burdened` | Proportion | exists | |
| `symptoms.combined.burdened.<sub>` | Proportion | new | crosstab set, `.diagnosed`, `.not_diagnosed_no` |
| `symptoms.combined.{only_phq9,only_gad7,both}` | Proportion | new | among respondents with both scores |
| `symptoms.groups.{burdened_diagnosed,burdened_not_diagnosed}` | Proportion | new | |
| `symptoms.groups.burdened_not_diagnosed.<sub>` | Proportion | new | `.w .m`, `.gymN`, `.gymN_w .gymN_m` (figure 1, level sentences) |
| `symptoms.impairment.distribution`, `.cutoff2` | Distribution, Proportion | exists | |
| `symptoms.impairment.{distribution,cutoff2}.{burdened,nonburdened}` | | new | |
| `symptoms.impairment.cutoff2.{burdened_diagnosed,burdened_not_diagnosed}` | Proportion | new | |
| `symptoms.phq9_item9.distribution`, `.cutoff2` | | exists | |
| `symptoms.phq9_item9.cutoff1` | Proportion | new | |
| `association.symptoms.category` | Distribution | exists | |
| `association.<cat>.diagnosis_status` | Distribution | change | category `no_answer` for 2026.2 (3.9) |
| `association.<cat>.diagnosis_status.<level>` | Distribution | removed | |
| `absences.absence.reported` | Proportion | exists | meaning changes with 2026.2 (3.8) |
| `absences.absence.reported.<sub>` | Proportion | new | crosstab set, `.burdened .nonburdened .burdened_diagnosed .burdened_not_diagnosed` |
| `absences.days.distribution` | Distribution | change | categories from spec 2026.2 (`FE01 FE03 FE06 FE11 FE20`) |
| `absences.days.distribution.{burdened,nonburdened}` | Distribution | new | |
| `absences.days.6plus.burdened_not_diagnosed` | Proportion | new | population: architecture §6.2.1 |
| `burnout.sbi.{exhaustion,cynicism,total}` | Summary | change | ranges from the spec; 2026.1 offset (3.8) |
| `burnout.sbi.{exhaustion,cynicism}.<sub>` | Summary | new | `.gymN .burdened .nonburdened` (table E9, figure 6) |
| `burnout.sbi.total.<sub>` | Summary | new | crosstab set, `.burdened .nonburdened` |
| `burnout.sbi.item1` … `item9` | Summary | new | position = spec column order |
| `resilience.res.total`, `.burdened`, `.nonburdened` | Summary | exists | `n_missing` = no complete answer (until 2026-12-18 also the English version) |
| `resilience.res.total.<sub>` | Summary | new | crosstab set |
| `resilience.res.histogram` | Distribution | removed | |
| `stigma.stig.item1` … `item5`, `.burdened` | Summary | change | items 1 and 3 reversed (3.6, 3.8); `stigma.py` reverses nothing today |
| `stigma.stig.itemN.nonburdened` | Summary | new | all five items (missing on `main` although the template's list implies it exists) |
| `stigma.stig.{item1,item5}.<sub>` | Summary | new | crosstab set (tables E6, E7, comparison sentences by gender) |
| `help.need.distribution` | Distribution | new | `HJA HNEIN HNOAN`; `.burdened .nonburdened .diagnosed .burdened_diagnosed .burdened_not_diagnosed` (`.burdened_diagnosed` is not in the template's list; figure 2) |
| `help.need.sought` | Proportion | new | crosstab set |
| `help.need.none.{burdened_diagnosed,burdened_not_diagnosed}` | Proportion | new | |
| `help.source.<code>.{seekers,seekers_burdened}` | Proportion | new | the ten option codes (table E1, figure 3, most frequent source) |
| `help.source.<code>.seekers_nonburdened` | Proportion | new | the ten option codes; not in the template's list (figure 3) |
| `help.source.niem.seekers_diagnosed`, `help.source.schu.seekers_diagnosed`, `help.source.schu.burdened_all` | Proportion | new | chapter 5.3 and 5.4 sentences |
| `help.source_group.<group>.{seekers,seekers_burdened}` | Proportion | new | groups `private school professional other nobody` (table E1) |
| `help.source_group.{private,school,professional}.seekers_diagnosed` | Proportion | new | chapter 5.3 |
| `help.source_group.school.{burdened_all,burdened_diagnosed_all,burdened_not_diagnosed_all}` | Proportion | new | chapter 5, table 4, V21; template: five segments for the last two (3.5) |
| `diagnoses.diagnosis.reported` | Proportion | removed | |
| `diagnoses.diagnosis.distribution` | Distribution | new | `Ja Nein NOANS` |
| `diagnoses.type.<code>` | Proportion | exists | `bord` becomes a required option in 2026.2 |
| `diagnoses.treatment.<code>.diagnosed` | Proportion | change | 2026.2 options `notrn medi ther` and `other`; `not` and `stat` only in 2026.1 (spec-driven) |
| `diagnoses.treatment.any.diagnosed` | Proportion | new | from the existing feature `treatment_any` |
| `diagnoses.help.*.diagnosed`, `diagnoses.help_usage.*`, `diagnoses.help_patterns.*` | | removed | |
| `wishes.suggestion.reported` | Proportion | new | `ANGE1` (not in spec 2026.1) |

Ids the template lists as dropped but which never existed on `main` (PHQ-9, GAD-7 and RES
item summaries, PHQ-9/GAD-7 total summaries, STIG item distributions,
`symptoms.combined.burdened.absent`) need no work.

### A.2 Metrics behind the eight figures

| Figure (key) | Metrics |
|---|---|
| 1 `abb_es_ohne_diagnose` | `symptoms.combined.burdened` and `symptoms.groups.burdened_not_diagnosed`, each `.gymN_w .gymN_m .w .m` (k and n) |
| 2 `abb_hilfesuche_diagnose` | `help.need.distribution.{nonburdened,burdened_diagnosed,burdened_not_diagnosed}` |
| 3 `abb_quellen_blasen` | `help.source.<code>.{seekers_nonburdened,seekers_burdened}` for the ten option codes (no `other`); `n` of these metrics in the legend |
| 4 `abb_stigma_mittelwerte` | `stigma.stig.item1`…`item5` `.nonburdened` and `.burdened` (means, n) |
| 5 `abb_fehltage_gruppe` | `absences.days.distribution.{nonburdened,burdened}` and `absences.absence.reported.{nonburdened,burdened}` (k, n) |
| 6 `abb_burnout_gruppen` | `burnout.sbi.{exhaustion,cynicism,total}` without suffix, `.gym1`…`.gym4`, `.nonburdened`, `.burdened`; reference line from `references.yaml` |
| 7 `abb_resilienz_gruppen` | `resilience.res.total` without suffix, `.w .m .nonburdened .burdened`; two reference lines from `references.yaml` |
| 8 `abb_wuensche` | not a metric: categories and mentions from the wishes file (3.17) |

Every figure applies rule 1 (a group below 10 is shown as "–") and ADR 0006 to its labels.

### A.3 Questionnaire spec 2026.2 compared with 2026.1

Checked against the LimeSurvey structure of survey 751658 as corrected on 2026-12-05.
Compared with the structure of 2026-11-16 only survey settings changed (date-stamping
switched on); questions, codes, exclusive options and "other" settings are the same.

| Column or scale | 2026.1 | 2026.2 |
|---|---|---|
| metadata | `startdate`, `datestamp` present but empty | `startdate`, `datestamp` optional: present in real exports (date-stamped since 2026-12-05), absent from the synthetic data; never analysed (3.6) |
| `startlanguage` | metadata, not analysed | analysed language column, codes `de en` (3.6) |
| `DQAGE` | numeric 12–20 | numeric 10–25 |
| `DIAGQ0` | `Ja Nein`, yes `Ja` | `Ja Nein NOANS`, yes `Ja`, no-answer `NOANS` (3.6) |
| `DIAGQ1` | options `DEPR ANGS ESST ADHS PTBS BIPO PSYC`, optional `BORD`, `[other]` | `BORD` required; otherwise unchanged |
| `DIAGQ2` | options `NIEM HAUS KIND SCHU PSYO PSYA SELB BERA`, optional `KLIN`, `[other]` | removed |
| `DIAGQ3` | options `NOT MEDI THER`, none `NOT`, optional `STAT`, `[other]` | options `NOTRN MEDI THER`, none `NOTRN` (exclusive), `[other]`; `STAT` removed; asks about current treatment |
| `FEHLTAGQ0` | `FEJA FENE`, school year | same codes, last 3 months |
| `FEHLTAGQ1` | `FE01 FE05 FE10 FE20` | `FE01 FE03 FE06 FE11 FE20`; `FE01` changes meaning; code group "6 days or more" `FE06 FE11 FE20` |
| `HELPNEED` | – | new: `HJA HNEIN HNOAN`, yes `HJA`, no-answer `HNOAN` |
| `HELPALL` | – | new multi-select, selected `Y`: `FAMI FREU HAUS SCHU LEHR PSYO PSYA BERA NIEM SOZI`, none `NIEM` (exclusive), `[other]`; groups private `FAMI FREU`, school `SCHU SOZI LEHR`, professional `HAUS PSYO PSYA BERA`, other `other`, nobody `NIEM` |
| `SBI` | range 0–5 (item offset +1, 3.8) | range 1–6; subscales unchanged (sums 4–24, 5–30, 9–54) |
| `STIG` | range 1–10, `reverse` items 1 and 3 (3.8) | range 1–10, `reverse` items 1 and 3 |
| `RES` | range 0–4 | unchanged; asked in both languages since 2026-12-18 (amended 2026-12-27, Johannes; before that in the German version only) |
| `ANGE1` | in the survey, not in the spec | single choice `Ja Nein`, yes `Ja` |
| `ANGE2` | optional free text | free text, never read |
| `DQSEX`, `DQSTUFE`, `PHQ9`, `GAD7`, `SIPHQ` | | unchanged |

### A.4 Presentation

Nothing of `present/`, `render/`, `reports/`, `templates/` or `examples/` exists on
`main` yet; every item is new.

| Group | Items | Notes |
|---|---|---|
| Value formatting | `count pct kp pk pk_sum kp_words cell n mean sd median mcell num ref_pct`, filters `zahlwort lt5 date join_de` | all apply rule 1 and ADR 0006; one decimal for means; `lt5`, `date` and `help_label` are used by the template but missing from its macro list |
| Raw helpers | `count_raw sd_raw count_sum_raw` | for conditions only, never printed |
| Sums and free denominators | `count_sum pct_sum_of kp_sum_of pct_of kp_of kp_not kp_of_all` | |
| Comparison rules | `cmp_share cmp_mean effect effect_value share_phrase gender_sentence` | `present/rules.py` (3.11); `None` when a group is below 30 |
| Text helpers | `sentence_count sentence_nobody range_text levels_all_ge5 level_gender_note level_subgroups top_source top_diagnoses top_categories diagnosis_codes_sorted help_label` | lists only with entries ≥ 5 (ADR 0006) |
| Tables | `crosstab(id, kind)`, `footnote_lt5()`, `table_has_lt5()` | crosstab: rows `Gym1`–`Gym4` and all levels, columns W, M, D (only if D ≥ 10), total; `table_has_lt5` needs per-table state |
| Numbering | `tab(key, appendix)`, `tab_ref(key)`, `figure(key, title, caption)`, `fig_ref(key)` | tables 1–12 and E1–E11 automatic; A1–A5 fixed in the template; references point forward (e.g. to appendix E), so numbering needs a first pass that collects keys in order |
| Layout | `box(title)`, `bibliography(ref, sections)`, cover variants A and B, table of contents from headings | |

### A.5 Inputs

| Input | Status | Source |
|---|---|---|
| `school.name` | exists (manifest) | manifest |
| `school.name_dative`, `.canton`, `.school_psychology`, `.school_psychology_item_text`, `.school_social_work`, `.school_psychology_contact`, `.school_social_work_contact`, `.cover_photo` (optional) | new | `schools/<school_id>.yaml` |
| `school.enrolment[level]`, `.enrolment_total`, `.fieldwork_description` | new | `schools/<school_id>.yaml`, per wave |
| `school.specialist_services` | new | `cantons/<canton>.yaml`, overridable per school |
| `wave.fieldwork_start`, `.fieldwork_end`, `.questionnaire_version` | exists | manifest |
| `wave.incomplete` | exists (optional) | manifest `responses.counts.incomplete` |
| `wave.report_date` | new | run date; `--report-date` fixes it for reproducible tests |
| `contact.name`, `.email` | new | content pack `pack.yaml` |
| `wishes` | new | `wishes.yaml` in the input bundle (3.17) |
| `ref.*`, `ref.appendix_rows`, bibliography | new | `references.yaml` (content pack); the variable list and the template comment of appendix C are the current values, the reference notes of 2026-11-26 only the citations |
| `labels.*` (levels, answers, items, help groups and their dative forms, wish categories, comparison wordings) | new | `labels.yaml` (content pack) |
| `rules.*` | new | `present/rules.py` (3.11) |
| `config.min_group_size` | new | configuration, values below 10 rejected (§9) |

### A.6 Design

| Item | Where | Status |
|---|---|---|
| `report.css` without the canvas block | `templates/css/report.css`, colours and sizes as CSS custom properties | new (3.14) |
| `@page` A4, margins 24 / 20 / 22 mm, header (report title and school; running chapter string), footer "page X of Y", cover without header and footer | `templates/css/page.css` | missing in `report.css` |
| `@font-face` Inter and Jost, bundled with their OFL licence texts | `templates/fonts/` | missing |
| Design tokens (colours, font sizes, spacing, chart palette), all derived from `report.css` | `templates/design.toml`, rendered to CSS and read by the chart style | missing |
| Chart style from the same tokens, `rc_context`, fixed `svg.hashsalt`, text as paths; palette proposed in R27 | `present/charts/style.py` | missing |
| Cover variants A and B (photo from the content pack, fallback A) | templates and CSS (`.cover-a`, `.cover-b` exist in `report.css`) | new (3.16) |
| Number-based ids, missing `.grouprow` style, draft marker | CSS and macros | change (3.14) |
| Logo, cover photos, chapter templates, real texts | content pack | 3.3 |
