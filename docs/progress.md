# Progress

Working state of the roadmap (`docs/roadmap.md`), kept up to date after every merge so
that a new session can pick up where the last one stopped. The roadmap stays the
definition of the tasks; this file only records their state.

## Current stage: M4/M5 stage 1 (questionnaire 2026.2 and fixtures)

Order: R53 → R54 → R55 ∥ R56 (R55 and R56 in parallel, in separate worktrees).

| Task | State | Branch / PR | Issue |
|---|---|---|---|
| R53 Spec format extensions | done | #59 (merged) | #55 |
| R54 Spec 2026.2 and adjustments to 2026.1 | in progress | `feat/r54-spec-2026-2` | #56 |
| R55 Fixtures for questionnaire 2026.2 | open (after R54) | | #57 |
| R56 Features for 2026.2 | open (after R54) | | #58 |

## Notes for the next session

- Spec format keys added by R53: `no_answer_code`, `optional_metadata`, `language`,
  `groups` (single-choice and multi-select; `other` = free-text column), scale
  `reverse` and `item_offset`.
- The archive directory named in `CLAUDE.local.md` does not exist on the development
  machine; stage 1 does not need it.

## Open questions

None yet.
