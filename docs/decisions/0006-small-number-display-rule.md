# 0006 Small-number display rule

Status: proposed (draft for approval by Johannes for SPOT; nothing is implemented until
this record is accepted)

## Context

Architecture §9 and decision D9 fix the privacy rules: the program implements exactly
the rules of the previous report, which the responsible authority reviewed without
objections, and any change needs SPOT's approval. CLAUDE.md therefore forbids adding
suppression rules on the program's own initiative.

The report v3 template (private content pack) adds a display rule for small counts.
Johannes decided it for SPOT in November 2026 (open points of 2026-11-27); the
template's methods appendix states it and gives its purpose. It is a change to the
privacy rules in the sense of §9, so it is recorded here and needs explicit acceptance
before architecture §9 is updated and before any code for it is written (roadmap R26).

The rule only hides values; it never shows anything the previous rules would hide.

## Decision (proposed)

The existing rules stay unchanged, in particular rule 1 (minimum group size 10 valid
answers for a subgroup; no report below 10 respondents for the whole school). A new
rule is added to architecture §9:

**Small counts.** For a group that may be shown under rule 1, every number of
respondents that the report displays is shown as follows:

| Count `k` | Shown as | Share of this count |
|---|---|---|
| 0 | `0` (a true zero stays visible) | not shown, or `0 %` where a share column requires a value |
| 1 to 4 | `<5` | not shown |
| 5 or more | the number | the share, rounded half-up; a share that rounds to 0 is shown as `<1 %` |

The rule applies wherever a count reaches the reader:

1. **Tables.** Cells follow the table above; a cell may keep the group size, e.g.
   `<5 (n = 59)`. A table that contains at least one `<5` gets a footnote that explains
   the marker.
2. **Running text.** A count of 1 to 4 is never written as a number. Text macros use a
   word form ("fewer than 5") or a fixed alternative sentence, and a sentence that only
   makes sense with the exact number is left out. Ranked lists in the text (most
   frequent diagnoses, wish categories, school levels named one by one) include only
   entries with at least 5 respondents or mentions.
3. **Charts.** Labels follow the table above. Whether a mark (bar segment, bubble) for a
   count of 1 to 4 is drawn at its true size is open (see below).
4. **Wishes (manual review of free texts).** The number of mentions of a category
   follows the table above; paraphrased examples are shown only for categories with at
   least 5 mentions.

Scope and limits:

- The rule serves readability and cautious interpretation of small numbers. It is
  **not** a protection against recalculation: totals, complementary cells and other
  tables are not suppressed in addition (no secondary suppression). Anonymity rests on
  the anonymous survey and on rule 1.
- Known consequence of that choice, decided on 2026-11-27: the participation rate per
  school level is shown even when fewer than 5 pupils of a level took part. With the
  enrolment of the level in the same table, the exact count can be recalculated.
- The number of respondents of a category (e.g. how many chose "diverse" as gender) is
  a count, not a value *for* a subgroup: it follows this rule, while values computed
  for that subgroup (shares, means) need rule 1.
- Means, standard deviations and medians are not affected; they are shown or hidden by
  rule 1 only.
- Comparison sentences that need at least 30 respondents per group (comparison rule A
  and B, ADR 0005) are a reporting convention, not a privacy rule, and do not belong to
  §9.
- Metrics and snapshots are unchanged: they keep the exact counts (architecture §6.3).
  The rule is applied at presentation only, implemented once in `present/privacy.py`
  and used by the formatting functions, text macros and charts.

Open point for the approval: stacked 100 % bars (help-seeking and absence charts of the
v3 design) draw a segment of 1 to 4 respondents at its true width with the label `<5`,
so the bar still adds up to 100 %; the grouped bar and bubble charts leave such marks
out. Proposal: keep the true width in stacked bars (consistent with "no protection
against recalculation") and leave marks out elsewhere, as in the design.

## Alternatives

- **No small-number rule** (previous report). Rejected by SPOT's decision of
  November 2026: exact counts of 1 to 4 invite over-interpretation and draw attention to
  individuals.
- **Secondary suppression** (also hide totals or neighbouring cells so that a hidden
  value cannot be recalculated). Rejected: it would make most tables unreadable, and
  the rule's purpose is readability, not protection.
- **A different threshold** (e.g. 3 or 10). 5 is the threshold of the template and of
  the design's example pages; 10 is already the minimum group size of rule 1.

## Consequences

- After acceptance: architecture §9 (new rule) and D9 (wording "rules of the reviewed
  report plus the small-number rule of ADR 0006") are updated in a docs pull request,
  then roadmap R26 implements the rule in `present/privacy.py` with tests for 0, 1, 4,
  5, a share rounding to 0 and a table footnote.
- Every macro and chart helper that displays a count must go through `present/privacy.py`;
  templates never print raw counts (`count_raw` is for conditions only).
- The rule is stricter than the reviewed rules, so the reviewed protection is not
  weakened; whether the responsible authority should be informed is SPOT's decision.
