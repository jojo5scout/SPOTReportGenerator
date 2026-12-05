# Progress

Working state of the roadmap (`docs/roadmap.md`), kept up to date after every merge so
that a new session can pick up where the last one stopped. The roadmap stays the
definition of the tasks; this file only records their state.

## Current stage: M4/M5 stage 1 (questionnaire 2026.2 and fixtures)

Order: R53 → R54 → R55 ∥ R56 (R55 and R56 in parallel, in separate worktrees).

| Task | State | Branch / PR | Issue |
|---|---|---|---|
| R53 Spec format extensions | done | #59 (merged) | #55 |
| R54 Spec 2026.2 and adjustments to 2026.1 | done | #61 (merged) | #56 |
| R55 Fixtures for questionnaire 2026.2 | in progress (subagent, worktree) | `feat/r55-fixtures-2026-2` | #57 |
| R56 Features for 2026.2 | in progress (subagent, worktree) | `feat/r56-features-2026-2` | #58 |

## Notes for the next session

- Spec format keys added by R53: `no_answer_code`, `optional_metadata`, `language`,
  `groups` (single-choice and multi-select; `other` = free-text column), scale
  `reverse` and `item_offset`.
- `default_registry(load_spec("2026.2"))` fails on `DIAGQ2` until stage 2 (R57, R81,
  R62); validation of 2026.2 bundles already works.
- R56 applies the SBI item offset of spec 2026.1 in the features, so the 2026.1 burnout
  means move to the 1–6 basis; the differences go to `known_deviations.yaml`
  (ADR 0005 §3.8).
- Worktrees of subagents need a copy of the untracked `.denylist.txt`, or the name check
  hook fails.
- The archive directory named in `CLAUDE.local.md` does not exist on the development
  machine; stage 1 does not need it.

## Open questions

None yet.
