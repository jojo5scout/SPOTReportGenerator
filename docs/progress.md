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

## Next: stage 2 (metrics)

Not started. Order from the roadmap: R57 alone (subgroups, empty `help` and `wishes`
modules, `comparable_since`; shared files), then R81 (with R58 in parallel), then
R59–R68 in parallel (R65 and R66 not together: both touch `known_deviations.yaml`).
No GitHub issues exist yet for stage 2.

## Notes for the next session

- Spec format keys (R53): `no_answer_code`, `optional_metadata`, `language`, `groups`
  (single-choice and multi-select; `other` = the free-text column), scale `reverse` and
  `item_offset`. Accessors: `no_code`, `no_answer_code`, `groups_of`, `code_group`,
  `code_group_columns`, `Scale.score_min` / `score_max`.
- `default_registry(load_spec("2026.2"))` fails on `DIAGQ2` until stage 2 (R57, R81,
  R62); validation and features of 2026.2 already work.
- Features (R56): `burden_group`, `help_sought` (all `NA` for 2026.1), and
  `features.scored_items` as the one scoring helper; SBI sums of 2026.1 are on the 1–6
  basis (9 entries in `known_deviations.yaml`, task R56). R65 and R66 must use
  `scored_items` instead of reading raw items.
- Fixtures (R55): `tests/fixtures/synthetic_2026_2_600.csv` and
  `synthetic_2026_2_small.csv` (55 responses, first-k rows per level × gender cell),
  made by `tools/import_synthetic.py` (source path as argument; `--check` needs the
  local source). The small fixture has no filled `[other]` text; `tests/test_features.py`
  skips the `*_2026_2_*` fixtures (they need spec 2026.2).
- Worktrees of subagents need a copy of the untracked `.denylist.txt`, or the name check
  hook fails; `.claude/worktrees/` is excluded locally via `.git/info/exclude`.
- The archive directory named in `CLAUDE.local.md` does not exist on the development
  machine; stage 1 did not need it.

## Open questions

- R58 (prototype baseline) needs the prototype scripts in `vorlagen/v3/referenz-skripte/`
  of the content pack; not checked yet whether they run unchanged on the fixture.
- Small-school fixture without filled `HELPALL[other]`: enough for R61, or should the
  fixture include one (change of the quotas in `tools/import_synthetic.py`)?
