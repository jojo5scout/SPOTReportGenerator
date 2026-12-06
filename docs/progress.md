# Progress

Working state of the roadmap (`docs/roadmap.md`), kept up to date after every merge so
that a new session can pick up where the last one stopped. The roadmap stays the
definition of the tasks; this file only records their state.

## Stage 1 of M4/M5 (questionnaire 2026.2 and fixtures): done

| Task | State | PR | Issue |
|---|---|---|---|
| R53 Spec format extensions | done | #59 | #55 |
| R54 Spec 2026.2 and adjustments to 2026.1 | done | #61 | #56 |
| R55 Fixtures for questionnaire 2026.2 | done | #63 | #57 |
| R56 Features for 2026.2 | done | #64 | #58 |

`main` after #64: 1138 tests pass; ruff and format check clean.

## Stage 2 of M4/M5 (metrics): done

| Task | State | PR | Issue |
|---|---|---|---|
| R57 Subgroups and new domains | done | #80 | #66 |
| R81 Remove metrics the report does not use | done | #82 | #67 |
| R58 Prototype baseline for questionnaire 2026.2 | done | #84 | #68 |
| R59 Demography v3 | done | #90 | #69 |
| R60 Symptoms v3 | done | #86 | #70 |
| R61 Help-seeking domain (`help`) | done | #88 | #71 |
| R62 Diagnoses v3 | done | #89 | #72 |
| R63 Association v3 | done | #92 | #73 |
| R64 Absences v3 | done | #94 | #74 |
| R65 Stigma v3 | done | #87 | #75 |
| R66 Burnout v3 | done | #91 | #76 |
| R67 Resilience v3 | done | #93 | #77 |
| R68 Wishes domain (`wishes`) | done | #95 | #78 |

Also merged: #79 (small-school fixture with exactly one filled `HELPALL[other]`,
63 responses), progress updates #81, #83, #85, and the architecture follow-up of the
domain tasks (this pull request).

`main` after #95: 1468 tests pass; ruff and format check clean. The registry has 314
ids for spec 2026.2 and 235 for 2026.1; for 2026.2 they are exactly the ids of ADR 0005
appendix A.1 and A.2 (checked by expanding the appendix). Legacy parity passes on the
2026.1 fixtures; every new or changed id is compared with the prototype baseline where
the prototype computes the same number. Recorded deviations: R65 (42, legacy: STIG items
1 and 3 reversed) and R64 (12, prototype: absence buckets by burden group among those
who answered `FEHLTAGQ1` instead of the whole group; the bucket counts are equal).

## Stage 3 (presentation foundation): done except R51

| Task | State | PR | Issue |
|---|---|---|---|
| R24 Design tokens, CSS and page layout | done (test page approved 2026-12-06) | #111 | #97 |
| R25 Formatting, Jinja environment and numbering | done | #110 | #98 |
| R26 Privacy layer | done (approved 2026-12-06) | #108 | #99 |
| R69 Comparison rules A to D | done | #114 | #100 |
| R70 Report macros and filters | done | #119 | #101 |
| R71 Report inputs | done | #112 | #102 |
| R27 Chart style and chart helpers | done (palette approved 2026-12-06) | #117 | #103 |
| R28 PDF pipeline, `build` and demo content pack | done | #118 | #104 |
| R29 Report definition and context | done | #120 | #105 |
| R51 Content pack v3 (private repository) | waiting for Johannes's review | SPOTReportContent#1 | #106 |

Also merged: #107 (dependencies `jinja2`, `weasyprint`, `matplotlib` and the empty
packages `present` and `render`, so that parallel tasks do not conflict in `uv.lock`),
#109 (`comparable_since` `2026.2` on every id whose items include a column of `DIAGQ0` or
`DIAGQ3`, decided by Johannes on 2026-12-06; applied in `default_registry`), progress
and architecture updates #113, #115, #116, #121, and the architecture follow-up of
R26–R29 and R70 (this pull request).

`main` after #120: 2401 tests pass; ruff and format check clean. `main` is protected by
a ruleset since 2026-12-06: merges only through pull requests with the check "Lint, data
guard, tests" green and the branch up to date with `main`.

`spot-report build` renders the demo report (cover, table of contents with page numbers,
chapters 1–9 and appendices A–F as placeholders) from the 600-response 2026.2 fixture
and `examples/content-demo` without WeasyPrint warnings, as draft and final.

Approvals by Johannes (not merged by the orchestrator): the test page (R24), the chart
palette (R27), the privacy layer (R26, privacy rules), the content pack (R51, pull request
in the private repository). Architecture changes proposed by the tasks are collected in
their pull requests ("Architecture follow-up") and applied in one docs pull request,
because `docs/architecture.md` is a shared file.

## Notes for the next session

- Stage 3 interfaces for the chapter tasks of stage 4: the template context is built
  once in `present/context.py` (`CONTEXT_KEYS`; chapters add no keys); helpers take
  metric ids (`present/macro_*.py`, registered by `install_report_helpers`); words come
  from `labels.yaml` (sections in `present/macro_context.py`, plus `REPORT` and
  `MONTHS`); chapter and appendix templates are `reports/initial/<key>.html` and
  `appendix_<key>.html` of the content pack, in the order of `reports/initial.py`;
  `figures` is an empty mapping until the figure tasks fill it.
- `CLAUDE.md`'s demo command needs `--store <file>` and `--no-archive` (or
  `SPOT_STORE` / `SPOT_ARCHIVE_DIR`), and `--questionnaire-version 2026.2` with the
  2026.2 fixture: `build` refuses questionnaire versions before 2026.2 (exit code 3).
- Decisions of Johannes (2026-12-06, stage 3): test page approved (`.grouprow` like total
  rows, `tabular-nums` only in tables, table of contents and lists); chart palette = the
  prototype colours (ADR 0005 §3.14 amended, greyscale limitation for female/male
  accepted); the whole-school threshold follows `min_group_size` (architecture §9 and
  ADR 0006, in #108).
- Answers of Johannes (2026-12-06) to the stage 2 questions: `comparable_since` for the
  ids resting on `DIAGQ0` / `DIAGQ3` (done in #109); the content pack's variable list is
  aligned with ADR 0005 appendix A.1 in R51; the `tests/parity.py` extension of R58 and
  `help.source_group.other.<base>` carrying the option `other` are confirmed.
- Spec format keys (R53): `no_answer_code`, `optional_metadata`, `language`, `groups`
  (single-choice and multi-select; `other` = the free-text column), scale `reverse` and
  `item_offset`. Accessors: `no_code`, `no_answer_code`, `groups_of`, `code_group`,
  `code_group_columns`, `Scale.score_min` / `score_max`.
- R57: `metrics/subgroups.py` is the only place for subgroup membership and
  `n` / `n_missing` (API in its module docstring and architecture §6.2.1);
  `MetricDefinition.comparable_since` exists (set on the absence ids by R64); the
  registry builds for both specs.
- Domain modules R59–R68 each build `definitions` and `compute` from one plan per
  spec; ids whose question a spec lacks are not registered for it (`help.*`,
  `wishes.*`, `demography.language.distribution` and `absences.days.6plus.*` are 2026.2
  only). There is no `help.source.other.<base>`: the group `other` consists of the
  filled `HELPALL[other]` alone, so `help.source_group.other.<base>` carries it (the
  template's table E1 lists options only for groups with more than one).
- The template uses the shares of absence buckets over the whole burden group; it gets
  them from the counts of `absences.days.distribution.<group>` and the `n` of
  `absences.absence.reported.<group>` (`kp_of`), so no extra metric is needed.
- R58: `tests/fixtures/expected/synthetic_2026_2_600.json` holds the prototype's numbers
  (1007 values, keys named like the A.1 ids); `tests.parity.expected_datasets()` lists
  the legacy files, `expected_datasets(generator=PROTOTYPE_GENERATOR)` the prototype
  file. Prototype deviations go to `known_deviations.yaml` with dataset
  `synthetic_2026_2_600`. Where the prototype's definitions differ (whole-group
  denominators, `NIEM` not overriding, absence buckets by burden group with a `none`
  category): `tests/fixtures/README.md`, "Prototype baseline".
- Spec keys `item_offset` and `optional_metadata` (confirmed by Johannes) are described
  in architecture §3 "Questionnaire spec".
- Features (R56): `burden_group`, `help_sought` (all `NA` for 2026.1), and
  `features.scored_items` as the one scoring helper; SBI sums of 2026.1 are on the 1–6
  basis (9 entries in `known_deviations.yaml`, task R56). R65 and R66 must use
  `scored_items` instead of reading raw items.
- Fixtures (R55): `tests/fixtures/synthetic_2026_2_600.csv` and
  `synthetic_2026_2_small.csv` (55 responses, first-k rows per level × gender cell),
  made by `tools/import_synthetic.py` (source path as argument; `--check` needs the
  local source). The small fixture (63 responses since #79) has exactly one filled
  `HELPALL[other]`; `tests/test_features.py`
  skips the `*_2026_2_*` fixtures (they need spec 2026.2).
- Worktrees of subagents need a copy of the untracked `.denylist.txt`, or the name check
  hook fails; `.claude/worktrees/` is excluded locally via `.git/info/exclude`.
- The archive directory named in `CLAUDE.local.md` exists on the development machine
  (created 2026-12-05, empty).

## Open questions

- `comparable_since` (#109): `symptoms.phq9.cutoff10.depression_diagnosis` and
  `symptoms.gad7.cutoff10.anxiety_diagnosis` rest on `DIAGQ1` only (option ticked;
  `DIAGQ0` is not consulted), so they keep `comparable_since` unset. Should they also get
  `2026.2`?
- Medians (R25): `format_median` shows a whole number when the median is whole and one
  decimal otherwise (e.g. `5.5`); the design pages show whole numbers only and the
  reference script rounds to 0 digits. Keep, or always round to a whole number?
- Wishes file (R71): the number of persons with a text must be at most the number of yes
  answers to `ANGE1` (orchestrator's reading of "validated against the number of yes
  answers": `ANGE2` is shown only after a yes and is not mandatory). Confirm? Not
  implemented, because not documented: total mentions at least the persons with a text;
  examples per category at most its mentions; every category key present in
  `labels.yaml`; enrolment of 0.
- Comparison rules (R69), implemented as noted, to confirm: rule A compares exact shares
  (not the rounded whole percentages the reader sees); rules B and C between groups use
  exact means (reference distances use the mean rounded to one decimal, ADR 0005 §3.12);
  the minimum of 30 counts the valid answers `n` of the metric; rule C keys `very_small`,
  `small`, `medium`, `large`.
- Server: WeasyPrint needs `libharfbuzz-subset0` besides Pango for font subsetting (CI
  installs it since #111); `CLAUDE.md`'s install line names only Pango. Should it be
  extended?
- Configuration (R26, R25): where `min_group_size` and the decimal separator are set;
  so far `build` uses the defaults (10 and `.`).
- `build` (R28): `result.json` is not written when the output directory cannot be
  determined (unreadable manifest, unsafe school id or wave label; message on standard
  error); command-line errors exit with argparse's code 2; the additional options
  `--wishes`, `--school-name`, `--no-archive`, `--report-date`, `--draft`, `--out`;
  archive and store are written before rendering (a rendering error keeps both).
  Confirm?
- Charts (R27): a group hidden by rule 1 shows "–" without its `n`. Confirm?
- Macros (R70): which helpers the template still needs that are not in ADR 0005 A.4
  (`top_diagnoses`, `range_text`, `level_gender_note`, `top_source`, `bibliography`
  arguments), and the label sections R51 has to adopt (`LABEL_SECTIONS`).
- Report definition (R29): subsections 4.1–4.5, 5.1–5.4, 6.1–6.2 and 9.1 as in ADR 0005
  §2.4; appendices under one heading `appendix_title`; chapter numbers printed with two
  digits as on the design pages; `wave.incomplete` is a raw number; metric lists per
  chapter are still empty (filled by the chapter tasks).
- Content pack (R51, SPOTReportContent#1): nine open points listed in its pull request;
  it has to add the sections `REPORT` and `MONTHS` and the macro sections, and use R69's
  keys in `SHARE_BANDS`.
