"""Association metrics: symptom category by diagnosis and treatment status.

The report cross-tabulates the combined symptom load (PHQ-9 and GAD-7) with whether a
respondent reports a diagnosis and whether a diagnosed respondent is in treatment.
Everything is read from the feature table (architecture section 6.5):
``symptom_category``, ``diagnosis`` and ``treatment_any``.

Symptom category
----------------
``symptom_category`` is derived in :mod:`spot_report.features` from the two sums, in
three-valued logic (decision D12: a missing score is never replaced by a value):

* ``severe``: PHQ-9 or GAD-7 at or above 10, even if the other score is missing
  (this is exactly ``burdened``);
* ``medium``: both scores present, both below 10, at least one at or above 5;
* ``mildnone``: both scores present and both below 5;
* ``NA`` otherwise (a present score below 10 and a missing score, or both missing),
  because the missing score could be 10 or more. Such a respondent is counted in no
  category.

This is the same reading as for ``burdened``; the previous program put every
respondent with at least one valid score into a category. ``medium`` is the previous
program's ``moderate`` (the 5-9 band), renamed so that it cannot be mistaken for the
PHQ-9/GAD-7 band ``moderate`` (ADR 0004); its legacy keys keep the old name.

Diagnosis status
----------------
A partition of the respondents by ``DIAGQ0`` and the feature ``treatment_any``:

* ``diagnosed_treated``: diagnosis reported and at least one treatment option ticked;
* ``diagnosed_untreated``: diagnosis reported and no treatment option ticked;
* ``not_diagnosed``: ``DIAGQ0`` is the "no" code;
* ``no_answer``: ``DIAGQ0`` is the "prefer not to answer" code. Only for a spec whose
  ``DIAGQ0`` has a ``no_answer_code`` (2026.2); the categories of such a spec are the
  four above in this order, those of 2026.1 the first three (ADR 0005 §3.9). The
  presentation's helper category ``diagnosed`` (treated plus untreated) is a sum, not
  stored.

An empty ``DIAGQ0`` (D12: not shown) belongs to none of them and is counted in
``n_missing``. The previous program's counts follow from the partition:
``known_diag`` = ``diagnosed_treated`` + ``diagnosed_untreated``, ``treated`` =
``diagnosed_treated``, ``unknown_diag`` = ``not_diagnosed`` (the previous program's
three columns overlapped; ``treated`` is a part of ``known_diag``).

Populations
-----------
* ``association.symptoms.category``: every respondent; those whose category is
  undetermined are ``n_missing``. This is where they are visible.
* Per category and status: the respondents in that category. Respondents of other
  categories are not part of the group and not counted as missing (the convention of
  the diagnosis metrics). Of the group, those with an empty ``DIAGQ0`` are
  ``n_missing``.
* Nothing is suppressed here; suppression is the presentation's job.

The overlap counts of the previous program are rows of these metrics (symptoms
``burdened`` is the category ``severe``): symptoms and diagnosis = ``severe`` known
(treated + untreated), symptoms and diagnosis and treated = ``severe`` treated,
symptoms without diagnosis = ``severe`` not diagnosed, moderate without diagnosis =
``medium`` not diagnosed.

Metric ids (a stored contract)
------------------------------
In the ids ``<category>`` is ``mildnone``, ``medium`` or ``severe``.

``association.symptoms.category``
    ``Distribution`` of the symptom category over all respondents, categories
    ``mildnone medium severe``.
``association.<category>.diagnosis_status``
    ``Distribution`` of the diagnosis status among the respondents of the category,
    categories ``diagnosed_treated diagnosed_untreated not_diagnosed`` and, for a spec
    with a no-answer code in ``DIAGQ0``, ``no_answer`` (:func:`status_categories`).

Shares are derived by the presentation stage. Nothing is suppressed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd

from spot_report.features import (
    DIAGNOSIS_QUESTION,
    GAD7_SCALE,
    PHQ9_SCALE,
    SYMPTOM_CATEGORIES,
    TREATMENT_QUESTION,
)
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Distribution, Metric, MetricSet

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "NO_ANSWER",
    "STATUS_CATEGORIES",
    "category_id",
    "compute",
    "definitions",
    "status_categories",
]

DOMAIN = "association"
SINCE = "2026.1"

CATEGORY_ID = "association.symptoms.category"

#: Diagnosis status, a partition of the respondents with a known ``DIAGQ0``. Stored as
#: ``Distribution`` categories; never rename them. ``STATUS_CATEGORIES`` is the set of
#: a spec without a no-answer code; see :func:`status_categories`.
DIAGNOSED_TREATED = "diagnosed_treated"
DIAGNOSED_UNTREATED = "diagnosed_untreated"
NOT_DIAGNOSED = "not_diagnosed"
NO_ANSWER = "no_answer"
STATUS_CATEGORIES: tuple[str, ...] = (
    DIAGNOSED_TREATED,
    DIAGNOSED_UNTREATED,
    NOT_DIAGNOSED,
)


def status_categories(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """The diagnosis status categories of ``spec``, in storage order.

    ``no_answer`` is the fourth one when ``DIAGQ0`` has a no-answer code.
    """
    if spec.no_answer_code(DIAGNOSIS_QUESTION) is None:
        return STATUS_CATEGORIES
    return (*STATUS_CATEGORIES, NO_ANSWER)


def category_id(category: str) -> str:
    """Id of the status distribution of a symptom category."""
    return f"{DOMAIN}.{category}.diagnosis_status"


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for the levels and options of ``spec``."""
    scores = (*spec.scale(PHQ9_SCALE).columns, *spec.scale(GAD7_SCALE).columns)
    treatment = tuple(
        q.code
        for q in spec.multi_select_options(TREATMENT_QUESTION)
        if not q.none_option
    )
    status_items = (*scores, DIAGNOSIS_QUESTION, *treatment)

    def definition(metric_id: str, *items: str) -> MetricDefinition:
        return MetricDefinition(metric_id, "distribution", DOMAIN, items, SINCE)

    return (
        definition(CATEGORY_ID, *scores),
        *(
            definition(category_id(category), *status_items)
            for category in SYMPTOM_CATEGORIES
        ),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The association metrics of one wave; see the module docstring for the ids."""
    category = features["symptom_category"].astype(object)
    categories = status_categories(spec)
    status = _diagnosis_status(responses, features, spec)

    metrics: dict[str, Metric] = {
        CATEGORY_ID: _distribution(category, SYMPTOM_CATEGORIES)
    }
    for name in SYMPTOM_CATEGORIES:
        in_category = category.eq(name).fillna(False).astype(bool)
        metrics[category_id(name)] = _distribution(status[in_category], categories)
    return MetricSet(metrics)


def _diagnosis_status(
    responses: pd.DataFrame, features: pd.DataFrame, spec: QuestionnaireSpec
) -> pd.Series:
    """Diagnosis status per respondent as text; ``NA`` where ``DIAGQ0`` is empty.

    "No" and "prefer not to answer" come from the answer code itself, because the
    feature ``diagnosis`` is ``False`` for both.
    """
    diagnosed = subgroups.members(responses, features, spec, subgroups.DIAGNOSED)
    refused = _no_answer(responses, spec)
    answered = responses[DIAGNOSIS_QUESTION].notna()
    treated = features["treatment_any"].fillna(False).astype(bool)
    status = pd.Series(pd.NA, index=features.index, dtype=object)
    status[answered] = NOT_DIAGNOSED
    status[diagnosed] = DIAGNOSED_UNTREATED
    status[diagnosed & treated] = DIAGNOSED_TREATED
    status[refused] = NO_ANSWER
    return status


def _no_answer(responses: pd.DataFrame, spec: QuestionnaireSpec) -> pd.Series:
    """Respondents whose ``DIAGQ0`` is the no-answer code (nobody without one)."""
    code = spec.no_answer_code(DIAGNOSIS_QUESTION)
    if code is None:
        return pd.Series(False, index=responses.index, dtype=bool)
    return responses[DIAGNOSIS_QUESTION].eq(code).fillna(False).astype(bool)


def _distribution(values: pd.Series, categories: tuple[str, ...]) -> Distribution:
    """Counts of the respondents with a value; the ``NA`` ones are ``n_missing``."""
    known = values.notna()
    return Distribution.from_values(
        values[known], categories, n_missing=int((~known).sum())
    )
