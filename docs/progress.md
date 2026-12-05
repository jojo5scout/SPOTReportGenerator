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

## Stage 2 of M4/M5 (metrics): in progress

| Task | State | Branch / PR | Issue |
|---|---|---|---|
| R57 Subgroups and new domains | done | #80 | #66 |
| R81 Remove metrics the report does not use | done | #82 | #67 |
| R58 Prototype baseline for questionnaire 2026.2 | done | #84 | #68 |
| R59 Demography v3 | open | | #69 |
| R60 Symptoms v3 | in progress | `feat/r60-symptoms-v3` | #70 |
| R61 Help-seeking domain (`help`) | in progress | `feat/r61-help-domain` | #71 |
| R62 Diagnoses v3 | open | | #72 |
| R63 Association v3 | open | | #73 |
| R64 Absences v3 | open | | #74 |
| R65 Stigma v3 | in progress | `feat/r65-stigma-v3` | #75 |
| R66 Burnout v3 | open | | #76 |
| R67 Resilience v3 | open | | #77 |
| R68 Wishes domain (`wishes`) | open | | #78 |

Also merged: #79 (small-school fixture with exactly one filled `HELPALL[other]`,
63 responses; follow-up of R55 for R61).

Order: R59–R68, at most three at a time (R65 and R66 not together): first R61, R65,
R60; then R66 (after R65), R59, R62, R63, R64, R67, R68.

`main` after #82: 1172 tests pass; ruff and format check clean. R81 removed 29 ids
(registry 2026.1: 48 ids, 2026.2: 47), `PatternCounts`, `top_patterns`, `metrics/stats.py`
and 34 entries of `known_deviations.yaml`; the legacy expected files are unchanged.

## Notes for the next session

- Spec format keys (R53): `no_answer_code`, `optional_metadata`, `language`, `groups`
  (single-choice and multi-select; `other` = the free-text column), scale `reverse` and
  `item_offset`. Accessors: `no_code`, `no_answer_code`, `groups_of`, `code_group`,
  `code_group_columns`, `Scale.score_min` / `score_max`.
- R57: `metrics/subgroups.py` is the only place for subgroup membership and
  `n` / `n_missing` (API in its module docstring and architecture §6.2.1);
  `MetricDefinition.comparable_since` exists (set on the absence ids by R64); the
  registry builds for both specs.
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

- None open at the moment. Answered on 2026-12-05: `help_sought` is `NA` for 2026.1
  (D12); spec keys `item_offset` and `optional_metadata` confirmed; small-school fixture
  with one filled `HELPALL[other]` (#79); R58 runs the prototype scripts on the original
  600-response source in the synthetic data folder.
