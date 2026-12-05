# 0005 Report v3

Status: proposed. Section 2 records decisions Johannes took between 2026-11-20 and
2026-12-03; they are final. Section 3 resolves conflicts with CLAUDE.md, the
architecture and earlier ADRs: entries marked *decided* were settled by Johannes, entries
marked *proposed* wait for the answers listed in section 4. The record becomes accepted
when section 4 is answered.

## 1. Context

The initial report is rewritten as "report v3". Its master is a Jinja template written in
Markdown (final version of 2026-12-03), with a list of metric ids and inputs, a list of
open points, questionnaire version 2026.2 and a design made in Claude Design: a print
stylesheet and 34 example pages. All of these are in the private content pack repository
(`vorlagen/v3/`), because they contain report texts, item texts and reference values.
Two prototype scripts there computed the example numbers and drew the eight figures from
raw data; they are a reference for computation and look only.

The roadmap milestones M4 and M5 still describe the previous report (Word-based content
pack, old charts). This record states what v3 changes for the generator, and appendix A
compares the template with `main` as of 2026-12-05 (spec 2026.1, metrics of R14–R21 and
ADR 0004). Nothing in this record contains report texts, item texts, reference values or
real instrument names.

## 2. Decisions already taken (open points, sections 0 to 3)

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

Counts of 1 to 4 are shown as `<5` without a share; see ADR 0006 (proposed).

### 2.7 Free texts and wishes

The generator never reads free-text content (D14). Wish categories, numbers of mentions
and paraphrased examples come from SPOT's manual review as a separate input. The yes/no
question `ANGE1` is analysed (`wishes.suggestion.reported`); this replaces the line
"`ANGE1` not analysed" of ADR 0004.

### 2.8 Public and private content

The report itself now names the RES instrument and shows its reference values and
citations; STIG wording is shown in full. This changes what a *report* may contain, not
what this repository may contain (see 3.4). The licence for the RES instrument must be
confirmed before the first report reaches a school; this is tracked outside the
repository.

## 3. Resolution of conflicts

### 3.1 Small-number rule (decided)

The rule adds a suppression rule to architecture §9, which CLAUDE.md does not allow
without SPOT's decision. It is documented in ADR 0006 (proposed). Architecture §9 and D9
are updated only after ADR 0006 is accepted, and no code for it is written before
(roadmap R26).

### 3.2 Roadmap M4 and M5 (decided)

The tasks R24 to R38 and R51 described the previous report. They are rewritten for v3:
tasks that keep their purpose keep their id with a v3 scope (R24 to R29, R38, R39, R51);
R30 to R37 are replaced by new tasks R53 to R79 in five stages. The burnout/resilience
scatter plot and the help-pattern chart of the previous report are dropped.

### 3.3 Content pack v3 (decided)

The private content pack is filled from the v3 template, not from the previous Word
template (D15 amended). It holds the chapter templates (HTML with the template's Jinja
expressions), `labels.yaml`, `references.yaml`, the school and canton configurations and
the SPOT logo. The public repository holds only layout, macros, CSS, fonts and
`examples/content-demo/` with placeholder texts. Details: architecture §8.

### 3.4 Instrument aliases (decided)

`RES` and `STIG` stay the names in this repository, including metric ids, spec, code and
docs, although the STIG questionnaire may now be public: metric ids are a stored
contract, and the name check keeps working unchanged. Real names, item wording and
reference values appear only in the content pack.

### 3.5 Metric id segments (proposed, question Q10)

Ids have three or four segments (`validate_metric_id`). The template's
`help.source_group.school.all.burdened_diagnosed` and `.burdened_not_diagnosed` have
five. Proposal: a denominator "the whole group" is written as the suffix
`<group>_all`, as the template already does with `burdened_all`:
`help.source_group.school.burdened_diagnosed_all` and
`help.source_group.school.burdened_not_diagnosed_all`; `help.source_group.<g>.all`
(all respondents) stays. The id rule is not relaxed. In the same step
`demography.level_gender.count` becomes `demography.level_gender.distribution`, because
the measure segment `count` is used for the kind `Count` elsewhere.

### 3.6 Questionnaire spec format (proposed)

Spec 2026.2 needs features the loader rejects today:

- a single-choice question with a yes code **and** a "prefer not to answer" code
  (`DIAGQ0`, `HELPNEED`): `yes_code` currently requires exactly two codes. New optional
  key `no_answer_code`; `yes_code` is then one of three codes.
- `reverse: [<columns>]` in a scale: the score of these items is
  `min + max − answer`, applied wherever the item is scored (features and metrics read
  it from the spec; never hard-coded).
- optional metadata columns: 2026.2 is not date-stamped, so `startdate` and `datestamp`
  are absent from the export, while metadata columns are required today.
- an analysed language column: `startlanguage` (codes `de`, `en`) is metadata, and
  metadata is "never analysed"; `demography.language.distribution` needs it. Proposal:
  the spec names it as `language: {column: startlanguage, codes: [de, en]}`; validation
  checks its codes; no other metadata becomes analysed.
- code groups: of a multi-select question (`groups:` under `HELPALL`: which options form
  "private", "school", "professional", "other", "nobody") and of a single-choice
  question (`FEHLTAGQ1`: the buckets of "6 days or more"). These are scoring rules
  (codes only) and belong in the spec, so that metric modules hard-code no answer codes;
  their labels belong in `labels.yaml`.

### 3.7 Free text of `HELPALL` (proposed, question Q9)

D14 as amended in ADR 0004 allows reading *whether* `DIAGQ1[other]` to `DIAGQ3[other]`
are filled. The template counts "other person or service" as a help source, which needs
the same for `HELPALL[other]`. Proposal: extend D14 to `HELPALL[other]`; a filled column
is the option `other`, "nobody" (`NIEM`) overrides it as in ADR 0004 (11a). `DIAGQ2`
and its `[other]` column no longer exist in 2026.2. In the survey structure of
2026-11-16, `other_comment_mandatory` is not set for `HELPALL`, `DIAGQ1` or `DIAGQ3`,
so a ticked "other" without text is invisible in the export (the gap ADR 0004 noted for
`DIAGQ3`).

### 3.8 One metric id across questionnaire versions (proposed, questions Q5 to Q8)

2026.2 changes the meaning of numbers under existing ids: STIG items 1 and 3 are
reversed, SBI answers move from 0–5 to 1–6 (subscale and total sums shift by the number
of items), `FEHLTAGQ0` asks about the last 3 months instead of the school year, and
`FEHLTAGQ1` has new buckets (`FE01` keeps its code with a new meaning). A metric id is a
contract (CLAUDE.md), but the registry knows only `since`. Proposals:

- the report v3 is rendered for questionnaire 2026.2 and later only; 2026.1 bundles can
  still be validated and stored (Q5);
- STIG reversal is a scoring rule of the items, which are identical in both versions:
  spec 2026.1 gets the same `reverse` (Q6);
- SBI: spec 2026.1 gets an item offset of +1 so that every stored SBI number is on the
  1–6 basis (Q7);
- absences: ids stay; `MetricDefinition` gets `comparable_since` (the first
  questionnaire version whose numbers are comparable under this id; `2026.2` for the two
  absence families), which the comparison engine (R46) uses (Q8).

`METRICS_VERSION` is not bumped and no migration is needed: no snapshot has been written
outside tests yet (as in ADR 0004). These changes must be merged before `build` (R28)
stores real snapshots. Differences from the previous program on the 2026.1 fixtures go
to `known_deviations.yaml`.

### 3.9 Stored distributions stay partitions (proposed)

A `Distribution` is a partition (`n` is the sum of its counts). The template asks for a
helper category `diagnosed` (treated plus untreated) in `association.*.diagnosis_status`;
that sum is computed in the presentation, not stored. For a spec whose `DIAGQ0` has a
no-answer code the distributions get a fourth category `no_answer`; respondents with an
empty `DIAGQ0` stay `n_missing`.

### 3.10 Charts are built from metrics only (decided)

All v3 figures are drawn from the `MetricSet`, reference values, the wishes input (figure
8) and design tokens. No figure needs person-level values, so the read-only access to the
feature table in architecture §10 is withdrawn. Appendix A.2 lists the metrics each
figure needs, including two the template does not list.

### 3.11 Names in `present/` (proposed)

The template names the comparison rules `present/compare.py`. `compare/` is the package
of the follow-up comparison engine (architecture §5, R46), so the rules module is
`present/rules.py`. The thresholds of 2.3 are public method constants there (a frozen
dataclass), not per-school configuration.

### 3.12 Rounding inside templates (decided by the conventions)

Jinja's `round` filter uses Python's `round` (half to even). Templates never round
themselves; rounded values come from `present/formatting.py` (half-up via `Decimal`),
including the rounded means that feed comparisons with reference values.

### 3.13 Free-text answers to schools (decided)

Architecture §1 and §14 said it is open how reviewed free-text answers reach schools.
For the wishes question, v3 decides it: categories, numbers of mentions and paraphrased
examples from SPOT's review appear in chapter 8; examples only from 5 mentions
(ADR 0006). No other free text reaches a report.

### 3.14 Design (proposed)

- `report.css` addresses tables and chapters by number-based ids (`#tab-10`, `#tab-A1`,
  `#tab-A3`, `#kap-1`, `#anh-E`). With automatic numbering these become key-based ids
  (`#tab-wishes`, `#chap-core`, …); the fixed numbers A1 to A5 may keep theirs.
- The block "Nur Design-Canvas" at the end of `report.css` is for the browser preview
  only and overrides print rules (chapter page breaks, table-of-contents page numbers);
  it is not shipped.
- The cover's "draft with example data" marker is shown only for draft renders and the
  demo pack.
- The SPOT logo is a brand asset of the content pack; the demo pack uses a neutral
  placeholder.

## 4. Decisions still needed

Each question has a proposal; the roadmap tasks follow the proposal until answered.

| # | Question | Proposal |
|---|---|---|
| Q0 | Accept ADR 0006 (small numbers)? | yes, with the stacked-bar proposal in its open point |
| Q1 | Format and location of the school configuration | one YAML file per school in the content pack, `schools/<school_id>.yaml`: stable fields plus `waves.<label>` with enrolment per level and fieldwork description; canton services in `cantons/<canton>.yaml`, overridable per school; SPOT contact in `pack.yaml`; the manifest stays the source of school id and name; a missing file stops `build` (exit code 3) |
| Q2 | Format, place and workflow of the wishes file | `wishes.yaml` (schema version, persons with text, mentions in total, categories with key, mentions, examples), written by SPOT after the manual review; an optional file of the input bundle named in the manifest and archived with it (D13 amended); `build` stops when `ANGE1` has yes answers and no wishes file is given, unless an explicit draft option renders chapter 8 with a placeholder. Consequence for M7: the report is built after the review, not at survey expiry |
| Q3 | Cover variant A (no photo) or B (photo) | A; B can follow later if schools supply photos |
| Q4 | How the 2026.2 fixtures are made | an import script checks the synthetic CSV (codes only, ids unique, values within the spec) and replaces every filled free-text cell (`HELPALL[other]`, `DIAGQ1[other]`, `DIAGQ3[other]`, `ANGE2`) by one short neutral token, so fill counts stay; the CSV is the fixture source; a small-school fixture (small groups, a "diverse" group below 10, zero and 1–4 cells) is derived from it deterministically |
| Q5 | Report v3 only for questionnaire 2026.2 and later? | yes; `build` for 2026.1 stops with a clear message (exit code 3); validation and snapshots keep working |
| Q6 | Reverse STIG items 1 and 3 in 2026.1 data too? | yes, same items |
| Q7 | SBI numbers of 2026.1 on the 1–6 basis? | yes, item offset +1 in spec 2026.1 |
| Q8 | Absence ids whose meaning changed with 2026.2 | keep the ids; `comparable_since` in the registry |
| Q9 | `HELPALL[other]` filled counts as the help source "other" (D14 extension)? | yes; and set `other_comment_mandatory` for `HELPALL`, `DIAGQ1`, `DIAGQ3` in LimeSurvey |
| Q10 | Id renames of 3.5 | yes; the template in the content pack adopts them |
| Q11 | Denominators of the new group metrics | see architecture §6.2.1 "Populations"; in particular `absences.days.6plus.<group>` counts respondents with `FEHLTAGQ0` "no" as "fewer than 6 days" (an explicit exception to D12, like the diagnosed populations) |
| Q12 | Baseline from the prototype scripts for the 2026.2 fixture? | yes: a local tool writes the prototype's data-derived numbers once to `tests/fixtures/expected/`, compared like legacy parity, differences documented; the 600-response synthetic file appears to be the dataset of the example pages (RES n matches) |
| Q13 | Colours of the charts | chart tokens from the prototype figures as shown in the design pages, text and table tokens from `report.css`; both in `templates/design.toml` |
| Q14 | Metrics the template no longer uses (`demography.age.distribution`, `resilience.res.histogram`, `symptoms.*.severity.*_diagnosis`, `diagnoses.diagnosis.reported`) | keep computing them (stored contract, cheap); drop only ids whose input disappears (`DIAGQ2`) |
| Q15 | Draft marker on the cover | shown with an explicit `--draft` option and always in the demo pack |

## 5. Consequences

- Stage 1 (spec 2026.2 and fixtures) blocks almost all metric work; stage 3 needs
  ADR 0006 for R26.
- The registry gains the domains `help` and `wishes`; `diagnoses.help*` ids exist only for
  specs with `DIAGQ2`.
- The content pack template must adopt: the id renames of 3.5, the severity category
  codes (`minimal`, `mild`, `moderate`, `moderately_severe`, `severe`; not score ranges),
  key-based ids, and no raw counts or Jinja rounding in output.
- Architecture §6.2.1, §8 and §10 describe the planned state; §9 waits for ADR 0006.

## Appendix A. Template compared with `main` (2026-12-05)

Status: **exists** (id and meaning as needed), **change** (exists, needs a change),
**new**, **dropped** (on `main`, not used by v3). The status of 2026-11-25 in the
template's variable list was checked again against the code; differences are noted.

Subgroup suffixes (architecture §6.2.1): `.w .m .d` gender; `.gym1`…`.gym4` level;
`.gym1_w` … `.gym4_d` level × gender; `.burdened .nonburdened`; `.diagnosed`;
`.not_diagnosed_no` (`DIAGQ0` "no"); `.burdened_diagnosed .burdened_not_diagnosed`;
help bases `.seekers .seekers_burdened .seekers_nonburdened .seekers_diagnosed` and
`.all .burdened_all .burdened_diagnosed_all .burdened_not_diagnosed_all`. "Crosstab
set" means base id plus `.w .m .d`, `.gymN` and `.gymN_w/_m/_d`.

### A.1 Metrics

| Id | Kind | Status | Note |
|---|---|---|---|
| `demography.respondents.count` | Count | exists | |
| `demography.gender.distribution` | Distribution | exists | |
| `demography.level.distribution` | Distribution | exists | |
| `demography.age.distribution` | Distribution | dropped | categories from the spec range (2026.2: 10–25); keep (Q14) |
| `demography.age.summary` | Summary | new | |
| `demography.level_gender.distribution` | Distribution | new | template: `.count` (Q10); categories `Gym1_W` … `Gym4_D` |
| `demography.language.distribution` | Distribution | new | needs the language column (3.6) |
| `demography.gender.female.burdened_not_diagnosed` | Proportion | new | |
| `symptoms.phq9.severity`, `symptoms.gad7.severity` | Distribution | exists | template writes score ranges; must use the category codes |
| `symptoms.phq9.cutoff10`, `symptoms.gad7.cutoff10` | Proportion | exists | |
| `symptoms.{phq9,gad7}.cutoff10.{w,m}` | Proportion | new | |
| `symptoms.phq9.cutoff10.depression_diagnosis`, `symptoms.gad7.cutoff10.anxiety_diagnosis` | Proportion | new | group = option ticked (as the existing severity subgroups); derivable from them |
| `symptoms.{phq9,gad7}.severity.{depression,anxiety}_diagnosis` | Distribution | dropped | keep (Q14) |
| `symptoms.combined.burdened` | Proportion | exists | |
| `symptoms.combined.burdened.<sub>` | Proportion | new | crosstab set, `.diagnosed`, `.not_diagnosed_no` |
| `symptoms.combined.{only_phq9,only_gad7,both}` | Proportion | new | among all respondents with both scores |
| `symptoms.groups.{burdened_diagnosed,burdened_not_diagnosed}` | Proportion | new | |
| `symptoms.groups.burdened_not_diagnosed.<sub>` | Proportion | new | `.w .m`, `.gymN`, `.gymN_w/_m` (figure 1) |
| `symptoms.impairment.distribution`, `.cutoff2` | Distribution, Proportion | exists | |
| `symptoms.impairment.{distribution,cutoff2}.{burdened,nonburdened}` | | new | |
| `symptoms.impairment.cutoff2.{burdened_diagnosed,burdened_not_diagnosed}` | Proportion | new | |
| `symptoms.phq9_item9.distribution`, `.cutoff2` | | exists | |
| `symptoms.phq9_item9.cutoff1` | Proportion | new | |
| `association.symptoms.category` | Distribution | exists | |
| `association.<cat>.diagnosis_status[.<level>]` | Distribution | change | category `no_answer` for 2026.2 (3.9); `diagnosed` is a presentation sum |
| `absences.absence.reported` | Proportion | exists | meaning changes with 2026.2 (3.8) |
| `absences.absence.reported.<sub>` | Proportion | new | crosstab set, `.burdened .nonburdened .burdened_diagnosed .burdened_not_diagnosed` |
| `absences.days.distribution` | Distribution | change | categories from spec 2026.2 (`FE01 FE03 FE06 FE11 FE20`), no code change beyond the spec |
| `absences.days.distribution.{burdened,nonburdened}` | Distribution | new | |
| `absences.days.6plus.burdened_not_diagnosed` | Proportion | new | denominator Q11 |
| `burnout.sbi.{exhaustion,cynicism,total}` | Summary | change | ranges from spec 2026.2; 2026.1 offset (Q7) |
| `burnout.sbi.<scale>.<sub>` | Summary | new | crosstab set and `.burdened .nonburdened`, all three scales |
| `burnout.sbi.item1` … `item9` | Summary | new | position = spec column order |
| `resilience.res.total`, `.burdened`, `.nonburdened` | Summary | exists | `n_missing` = English version in 2026.2 (not shown) |
| `resilience.res.total.<sub>` | Summary | new | crosstab set |
| `resilience.res.histogram` | Distribution | dropped | keep (Q14) |
| `stigma.stig.item1` … `item5`, `.burdened` | Summary | change | items 1 and 3 reversed (3.6, Q6); `stigma.py` reverses nothing today |
| `stigma.stig.itemN.<sub>` | Summary | new | `.nonburdened` (missing on `main` although the template's list implies it exists), crosstab set |
| `help.need.distribution` | Distribution | new | `HJA HNEIN HNOAN`; subgroups `.burdened .nonburdened .diagnosed .burdened_diagnosed .burdened_not_diagnosed` (`.burdened_diagnosed` is not in the template's list; figure 2) |
| `help.need.sought` | Proportion | new | crosstab set |
| `help.need.none.{burdened_diagnosed,burdened_not_diagnosed}` | Proportion | new | |
| `help.source.<code>.<base>` | Proportion | new | codes `fami freu haus schu lehr psyo psya bera niem sozi other`; bases `seekers seekers_burdened seekers_nonburdened seekers_diagnosed burdened_all` (`seekers_nonburdened` is not in the template's list; figure 3) |
| `help.source_group.<group>.<base>` | Proportion | new | groups `private school professional other nobody`; bases as above plus `all` |
| `help.source_group.school.{burdened_diagnosed,burdened_not_diagnosed}_all` | Proportion | new | template: five segments (3.5) |
| `diagnoses.diagnosis.reported` | Proportion | exists | with 2026.2 `n` includes "prefer not to answer"; not used by v3 (Q14) |
| `diagnoses.diagnosis.distribution` | Distribution | new | `Ja Nein NOANS` |
| `diagnoses.type.<code>` | Proportion | exists | `bord` becomes a required option in 2026.2 |
| `diagnoses.treatment.<code>.diagnosed` | Proportion | change | 2026.2 options `notrn medi ther` and `other`; `not` and `stat` only in 2026.1 (spec-driven) |
| `diagnoses.treatment.any.diagnosed` | Proportion | new | from the existing feature `treatment_any` |
| `diagnoses.help.*.diagnosed`, `diagnoses.help_usage.*`, `diagnoses.help_patterns.*` | | dropped | only for specs with `DIAGQ2` (2026.1) |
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
| 8 `abb_wuensche` | not a metric: categories and mentions from the wishes file (Q2) |

Every figure applies rule 1 (a group below 10 is shown as "–") and ADR 0006 to its labels.

### A.3 Questionnaire spec 2026.2 compared with 2026.1

| Column or scale | 2026.1 | 2026.2 |
|---|---|---|
| metadata | `startdate`, `datestamp` present but empty | absent (survey not date-stamped): optional |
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
| `SBI` | range 0–5 | range 1–6; subscales unchanged (sums 4–24, 5–30, 9–54) |
| `STIG` | range 1–10, no reversal | range 1–10, `reverse` items 1 and 3 (Q6: also 2026.1) |
| `RES` | range 0–4 | unchanged; asked in the German version only (empty for `en`, D12) |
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
| Layout | `box(title)`, `bibliography(ref, sections)`, table of contents from headings | |

### A.5 Inputs

| Input | Status | Source (proposal) |
|---|---|---|
| `school.name` | exists (manifest) | manifest |
| `school.name_dative`, `.canton`, `.school_psychology`, `.school_psychology_item_text`, `.school_social_work`, `.school_psychology_contact`, `.school_social_work_contact` | new | school configuration (Q1) |
| `school.enrolment[level]`, `.enrolment_total`, `.fieldwork_description` | new | school configuration, per wave (Q1) |
| `school.specialist_services` | new | canton configuration, overridable per school (Q1) |
| `wave.fieldwork_start`, `.fieldwork_end`, `.questionnaire_version` | exists | manifest |
| `wave.incomplete` | exists (optional) | manifest `responses.counts.incomplete` |
| `wave.report_date` | new | run date; an option fixes it for reproducible tests |
| `contact.name`, `.email` | new | content pack `pack.yaml` (Q1) |
| `wishes` | new | wishes file (Q2) |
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
| Design tokens (colours, font sizes, spacing, chart palette) | `templates/design.toml`, rendered to CSS and read by the chart style | missing |
| Chart style from the same tokens, `rc_context`, fixed `svg.hashsalt`, text as paths | `present/charts/style.py` | missing |
| Number-based ids, missing `.grouprow` style, draft marker | CSS and macros | change (3.14) |
| Logo, chapter templates, real texts | content pack | 3.3 |
