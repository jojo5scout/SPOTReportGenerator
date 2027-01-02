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

## Stage 3 (presentation foundation): done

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
| R51 Content pack v3 (private repository) | done (approved 2026-12-07) | SPOTReportContent#1 | #106 |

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

## Stage 4 (figures and chapters): done

| Task | State | PR | Issue |
|---|---|---|---|
| R72 Figures of chapters 4 and 5 | done | #137 | #127 |
| R73 Figures of chapters 6 and 7 | done | #137 | #128 |
| R74 Figure of chapter 8 (wishes file) | done | #137 | #129 |
| R75 Cover and chapters 1 to 3 | done | #138 | #130 |
| R76 Chapter 4 psychological burden | done | #139 | #131 |
| R77 Chapter 5 help, diagnoses and stigma | done | #140 | #132 |
| R78 Chapters 6 and 7 school life and resilience | done | #141 | #133 |
| R79 Chapters 8 and 9 wishes and conclusion | done | #142 | #134 |
| R80 Appendices A, B, D and E | done | #143 | #135 |
| R39 References appendix (C and F), reference-key check | done | #143 | #136 |

Before the stage, the answers of Johannes to the stage 3 questions (2026-12-07) were
applied: rule A on the printed whole percentages, rule D on the rounded share (#123);
HarfBuzz-Subset, a working demo command and exit code 2 as final (#124);
`comparable_since` `2026.2` for the two `*_diagnosis` cut-off ids (#125); `min_group_size`
and `decimal_separator` in the `settings` of `pack.yaml`, and the checks of the wishes
file (#126); R51 merged in the content repository (SPOTReportContent#1).

The chapter and appendix templates are in the private content repository, as stacked
pull requests (reviewed by Johannes and merged on 2026-12-27, see below):
SPOTReportContent#2 (figure labels, example wishes file) ← #3 (cover, chapters 1–3) ←
#4 (chapter 4) ← #5 (chapter 5) ← #6 (chapters 6, 7) ← #7 (chapters 8, 9) ← #8
(appendices). Each lists where it deviates from `report-v3-template.md`.

`main` after #143: 2674 tests pass; ruff and format check clean.

**Full build (2026-12-07).** `spot-report build` with the 600-response fixture, the
example school `gymnasium-beispiel`, the content pack of SPOTReportContent#8 (all
content pull requests) and its example wishes file: exit code 0, 0 warnings, 35 pages
(the design has 34), cover variant A (the example school has no photo).

**Comparison with the 34 design pages.** Text, numbers and layout were compared block by
block. Everything else matches.
- Cover and appendix A: the fieldwork period shows only its end, because `build` has no
  fieldwork start. The contact is the one of `pack.yaml` (decided in R51), not the
  design's placeholder.
- Table 3: the design shows 80 girls (GAD-7), 26 boys (PHQ-9) and 18 boys (GAD-7) at 10
  or more points; the report shows 79, 25 and 19, which are also the prototype's numbers
  (`tests/fixtures/expected/synthetic_2026_2_600.json`). The shares are equal.
- 4.3, group without diagnosis: the design says the group differs little from the
  diagnosed group in absences and impairment; rule A gives "less often" for absences
  (55 % against 60 %) and "similarly often" for impairment (35 % against 37 %).
- Chapter 7 and table 9: a five-digit reference sample size has a thousands separator
  in the design and none in the report (counts have no separator, R25).
- Chapter 8: the design says the answers contain "two" suggestions, the template (and
  the report) "several".
- Table A4: the two rows with «<5» that follow each other are ordered by their exact
  counts; the design has the opposite order.
- Layout: pages 3–11 start exactly as in the design. In 4.5 the help box (kept
  together) no longer fits on page 11, so chapter 5 starts on page 13 and every later
  page is one page later than in the design. The callout title has no icon. The
  crosstab tables of appendix E have no `id`. Links in the bibliography are plain text.

## Preparation of stage 5: done

The decisions of Johannes of 2026-12-27 on the content pull requests and on the open
questions of stage 4, and the change that `RES` is asked in both languages since
2026-12-18.

| Change | State | PR |
|---|---|---|
| `build --fieldwork-start` (optional; the script of R41 always sets the start) | done | #145 |
| `settings.thousands_separator` in `pack.yaml`: from five digits on, default U+202F | done | #146 |
| Bibliography: URLs and DOIs are links with unchanged look; the placeholder for a callout icon is removed | done | #147 |
| `sentence()`: a sentence with a hidden group is replaced by one text; `pct_words`, `cmp_share_sum` (V17); `gender_sentence` prints words instead of `<5` | done | #148 |
| `RES` in both languages: comments only, no logic depended on the language | done | #149 |
| Demo pack: templates and tests follow the reviewed chapters (hidden groups, zeros, V17, V24, `RES` in both languages) | done | #150 |
| Order of ranked tables and of the wish themes; themes with 1 to 4 mentions shown as `<5`; amendment of ADR 0006 | done | #151 |
| ADR 0005 appendix A: `RES` in both languages | done | #152 |

**Content repository.** Johannes approved SPOTReportContent#2 to #8 with changes. The
changes are worked in and all seven are merged there, in this order.

**Checks.** The content pack was rendered for about 20 extreme synthetic datasets (12 to
600 responses, groups below the minimum size, counts of 0 and of 1 to 4, a minimum size
of 10 to 100, small wish themes): no value of a hidden group and no `<5` in running
text, and the verbs fit a count of 0.

**Full build (2026-12-27).** 600-response fixture, example school, merged content pack:
exit code 0, 0 warnings, 36 pages, cover variant A. One page more than in stage 4: the
table of instruments in appendix B names its sources and is longer, so the last lines of
appendix B stand alone on page 28.

## Stage 5 (R38, full pass): done

Johannes approved the full report on 2026-12-30. With this M4 and M5 are complete.

| Change | State | PR |
|---|---|---|
| Layout: call box of 4.5 on page 11, width of the wishes table, logo on cover B, core results on one page | done | #155 |
| No-break space before the percent sign | done | #157 |
| Core result 5, appendix D, tables A5 and E3: metric list, demo pack, tests | done | #158 |
| The same in the content pack (final wording) | done | content repository #9 |

**Full builds (2026-12-30), merged content pack, exit code 0, 0 warnings.**
600-response fixture: 35 pages with cover A and with cover B (a photo used locally only).
Small fixture (63 responses, an invented local wishes file with small numbers): 34 pages.

**Checks.** Text, numbers, numbering and cross-references compared block by block with the
34 design pages; every page viewed. No heading or caption at the end of a page, no split
table, no table wider than the text area. Small fixture: tables E4 to E8, E10 and E11 agree
with a separate count from the raw fixture (group size, `–`, `<5`, shares); no count of 1 to
4 and no group size below 10 in the text. `<1 %` cannot occur with 63 or 600 responses (it
needs 5 of more than 1000); checked with the 600 fixture tripled.

**Remaining differences to the design pages** (besides the decisions of 2026-12-27):
- Table 3 and 4.3 (V22): as recorded in stage 4; the generator is right.
- Section 5.4 starts on page 15 (design: 14), and page 19 starts one paragraph earlier than
  in the design. Chapters still start on the design's pages.
- Appendix B needs one page more (page 27, accepted by Johannes), so appendix C starts on
  page 28 and every later page is one page later: 35 pages instead of 34.
- Wishes table, logo on cover B, spacing of the core results and of 4.5: corrected in #155.

## Sample report for the website

| Change | State | PR |
|---|---|---|
| `build --sample`: notice on the cover, marker in the header of every other page | done | #161 |
| The German words (`REPORT.sample_label`, `REPORT.sample_notice`) in the content pack | done | content repository #10 |

Without the option `report.html` and `report.pdf` are byte-identical to before (checked
with the 600-response fixture and the content pack). With it the report has the same 35
pages with the same text per page apart from the added words. `--sample` with a content
pack that lacks the two words is exit code 3.

The specialist services of the example school come from the canton file, whose first entry
names a real office. Johannes decided on 2027-01-02 to keep them; the notice therefore
calls the school, the data and the school's contacts invented and the specialist services
examples.

**Build for the website (2027-01-02), merged content pack.** 600-response fixture, cover A:
exit code 0, 0 warnings, 35 pages.

## Notes for the next session

- Stage 4 conventions: the demo templates in `examples/content-demo/reports/initial/`
  carry the Jinja logic of the content pack's templates with every word a placeholder and
  one `Platzhalter [marker]` per if/elif/else branch (`chapter_testkit.markers`); the
  chapter tests check which variant is chosen. When a content template changes, its demo
  must be regenerated the same way (the conversion script was a local helper, not in the
  repository). Per-chapter metric lists in `reports/initial.py` were traced from a render.
- `chapter_testkit.APPENDIX_TABLES` lists the A and E table keys with the appendix that
  numbers them; a part rendered alone declares the others (and, for an appendix, the
  figure keys), so cross-references resolve.
- `build` checks before rendering that every reference value and bibliography section
  the pack's templates use exists in `references.yaml` (`contentpack/reference_keys.py`).
- Canton files may have `name` (printed name, `school.canton_name`).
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

None from stage 5: Johannes answered the four questions on 2026-12-30 (#157, #158 and
#9 in the content repository).

- Table E3: the total "in treatment" is a number of persons and follows the rule for counts
  (`0`, `<5` or the number), also if fewer than 10 pupils have a diagnosis. Table A5 stays
  hidden then; no privacy rule changed.
- Appendix D: a hidden cut-off group is named, and one sentence covers both. Sections 4.3
  and 6.1 keep the general replacement sentence.
- Core result 5 has a new text for all reports: those without support, split by diagnosis;
  no split if one of the two groups is below `min_group_size` or if nobody went without
  support; the replacement sentence once if the whole group is hidden. The item on school
  psychology is only in 5.4.
- Table A5: the note says only what applies to the table.
- A no-break space stands before every percent sign.

None from stage 4: Johannes answered them on 2026-12-27.

- Fieldwork start: optional, with the fallback wording; the script of R41 sets it.
- V17: "also absent longer" only if the share with 6 or more days (of the whole group) is
  higher by rule A with increased burden, independent of "absent at all".
- V22: no new rule; "differ little" only if both comparisons are "similar" by rule A.
- Table 3: the design numbers are from an older state; the generator is right.
- Thousands separator from five digits on, U+202F, a setting of `pack.yaml`.
- Table A4 and all ranked lists: from 5 on by number; `<5` and 0 after them in the fixed
  order of the questionnaire; "other" last.
- Chapter 8: all themes with at least 1 mention; 1 to 4 as `<5` without examples, in the
  order of `WISH_CATEGORIES` in `labels.yaml` (not that of `wishes.yaml`).
- No `source` link in `references.yaml`; the bibliography stays a fixed, reviewed list.
- Callouts have no icon; URLs and DOIs are links with unchanged look.
