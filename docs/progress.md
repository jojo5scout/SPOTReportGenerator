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

## Next: stage 3 (presentation foundation)

Not started; no GitHub issues yet. Tasks R24, R25, R26, R69, R71 and R51 can start in
parallel; R70 after R25, R26, R69; R27 after R24, R26; R28 after R24, R25, R26, R71; R29
after R28 and R70. Needs from Johannes: approval of the test page (R24) and of the chart
palette (R27) in their pull requests, review of the content pack files (R51, D15).

## Notes for the next session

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

- `comparable_since` beyond the absence ids: ADR 0005 §3.8 names only the absence ids.
  With 2026.2, `DIAGQ0` gained "prefer not to answer" (2026.1 respondents had to choose
  yes or no or skip) and `DIAGQ3` asks about current treatment with changed options.
  Should `comparable_since: "2026.2"` also be set on the ids that depend on them
  (`diagnoses.diagnosis.distribution`, `diagnoses.treatment.*`,
  `association.*.diagnosis_status`, and the `burden_group`-based groups such as
  `symptoms.groups.*`)? Not set until decided; it matters only for the follow-up
  comparison engine (R46).
- The content pack's list of template variables names more subgroups than ADR 0005
  appendix A.1 (e.g. crosstabs for all STIG items, SBI subscales by gender, every help
  option for every base). The template itself uses only the A.1 ids (checked against
  its `crosstab` calls and loops), so the list could be brought in line with A.1 in R51.
- R58 extended `tests/parity.py` (`expected_datasets` filters by the generator named in
  a file's header), so that the legacy parity tests do not pick up the prototype file.
  Accepted by the orchestrator; listed here for Johannes.
