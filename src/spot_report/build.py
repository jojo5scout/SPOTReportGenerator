"""``spot-report build``: from an input bundle to ``report.pdf`` (architecture §11).

The pipeline of one run (architecture section 4): ingest, validate, features, metrics,
privacy check of the whole school, content pack and wishes, figures, archive, store,
render.
:func:`run_build` runs it and never raises for expected problems: every problem is a
:class:`BuildError` with the exit code of architecture section 11, and every outcome
writes ``run.log`` and ``result.json`` to ``<out>/<school>/<wave>/`` as soon as school
and wave are known (that is, after the manifest has been read).

Exit codes:

3  invalid input: manifest, responses file, validation errors, questionnaire version
   before 2026.2 (ADR 0005 §3.8) or unknown, missing or invalid content pack, school
   configuration or wave entry, a wishes file that is missing (``ANGE1`` has yes answers
   and the run is not a draft) or inconsistent, a figure label or reference value that
   is missing, archive or store not configured or not usable.
4  too few answers for a report (``SchoolTooSmallError``, architecture section 9).
5  rendering error (template or WeasyPrint).
1  unexpected error (a bug); the run log holds the exception type and the stack frames,
   never the message, because the message of a library error may quote data.

Order of side effects: everything that can reject the input (exit codes 3 and 4) runs
before anything is written outside ``<out>``. Then the bundle is archived and the
snapshot is stored, and only then the report is rendered, as in the pipeline. A
rendering error (5) therefore leaves the archive copy and the snapshot of a good run.
Stale ``report.pdf`` and ``report.html`` of an earlier run are removed at the start, so
a failed run never leaves a report that looks current.

Run log and messages contain counts, column codes, ids, version numbers and file names,
never response values or free text.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import traceback
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import jinja2

from spot_report import __version__
from spot_report.contentpack import (
    ContentPackError,
    load_canton_config,
    load_labels,
    load_pack_config,
    load_references,
    load_school_config,
)
from spot_report.contentpack.reference_keys import check_template_references
from spot_report.features import FeatureInputError, compute_features
from spot_report.ingest import (
    ArchiveError,
    Finding,
    Manifest,
    ManifestError,
    ReadError,
    Severity,
    WishesError,
    archive_bundle,
    load_manifest,
    load_wishes,
    path_segment,
    read_responses,
    validate,
)
from spot_report.ingest.wishes import Wishes, check_category_keys
from spot_report.metrics import METRICS_VERSION
from spot_report.metrics.compute import compute_metrics
from spot_report.metrics.demography import RESPONDENTS_ID
from spot_report.metrics.types import Count, Metric, MetricError, MetricSet, Proportion
from spot_report.metrics.wishes import SUGGESTION_ID, SUGGESTION_QUESTION
from spot_report.present.charts import ChartConfig, chart_style
from spot_report.present.context import build_context
from spot_report.present.figures import FigureError, FigureInputs, build_figures
from spot_report.present.formatting import NumberFormat
from spot_report.present.macro_context import MacroError
from spot_report.present.macros import install_report_helpers
from spot_report.present.privacy import PrivacyConfig, SchoolTooSmallError
from spot_report.questionnaire import (
    QuestionnaireSpec,
    UnknownVersionError,
    load_spec,
)
from spot_report.render.environment import build_environment, render_two_pass
from spot_report.render.numbering import NumberingError
from spot_report.render.pdf import (
    PdfRenderError,
    render_pdf,
    templates_base_url,
)
from spot_report.reports import INITIAL_REPORT, ReportDefinition
from spot_report.store import Snapshot, StoreError, open_store

__all__ = [
    "EXIT_INVALID_INPUT",
    "EXIT_OK",
    "EXIT_RENDER_ERROR",
    "EXIT_TOO_FEW_ANSWERS",
    "EXIT_UNEXPECTED",
    "MIN_REPORT_VERSION",
    "BuildError",
    "BuildOutcome",
    "BuildRequest",
    "format_finding",
    "run_build",
]

EXIT_OK = 0
EXIT_UNEXPECTED = 1
EXIT_INVALID_INPUT = 3
EXIT_TOO_FEW_ANSWERS = 4
EXIT_RENDER_ERROR = 5

# Report v3 is rendered for questionnaire 2026.2 and later only (ADR 0005 §3.8).
MIN_REPORT_VERSION = "2026.2"
REPORT_TYPE = INITIAL_REPORT.report_type

MANIFEST_NAME = "manifest.json"
REPORT_PDF = "report.pdf"
REPORT_HTML = "report.html"
RUN_LOG = "run.log"
RESULT_JSON = "result.json"

_MAX_FINDINGS_IN_MESSAGE = 10
_MAX_LOGGED_WARNINGS = 20
_MAX_LOGGED_WARNING_LENGTH = 300


class BuildError(Exception):
    """An expected failure of a run. The message must not contain response values."""

    def __init__(self, exit_code: int, message: str) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.message = message


@dataclass(frozen=True)
class BuildRequest:
    """Everything a run needs, already resolved from options and environment.

    Either ``bundle`` (a directory with ``manifest.json``) or the single-file form
    (``responses`` with ``school``, ``wave``, ``fieldwork_end`` and
    ``questionnaire_version``; ``school_name`` defaults to the school id and ``wishes``
    is the optional wishes file, ``fieldwork_start`` the optional start of the
    fieldwork) is set.
    """

    out: Path
    content_dir: Path
    report_date: date
    draft: bool = False
    sample: bool = False
    store: Path | None = None
    archive_dir: Path | None = None
    no_archive: bool = False
    bundle: Path | None = None
    responses: Path | None = None
    school: str | None = None
    school_name: str | None = None
    wave: str | None = None
    fieldwork_start: date | None = None
    fieldwork_end: date | None = None
    questionnaire_version: str | None = None
    wishes: Path | None = None


@dataclass(frozen=True)
class BuildOutcome:
    """What ``build`` reports to the caller; the same facts are in ``result.json``."""

    exit_code: int
    message: str
    report: Path | None = None
    warnings: int = 0
    result_json: Path | None = None


def format_finding(finding: Finding) -> str:
    """One line: severity, rule, column code and count; never cell values."""
    parts = [finding.severity.value, finding.rule.value]
    if finding.column is not None:
        parts.append(f"column={finding.column}")
    parts.append(f"count={finding.count}")
    line = "  ".join(parts)
    return f"{line}  {finding.message}" if finding.message else line


class _Run:
    """The mutable state of one run: the log lines, the output directory, warnings."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.out_dir: Path | None = None
        self.warnings = 0

    def log(self, text: str) -> None:
        self.lines.append(text)


def run_build(request: BuildRequest) -> BuildOutcome:
    """Run the pipeline; map every failure to its exit code (module docstring)."""
    run = _Run()
    report: Path | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="spot-report-") as scratch:
            report = _pipeline(request, run, Path(scratch))
        exit_code, message = EXIT_OK, ""
    except BuildError as exc:
        exit_code, message = exc.exit_code, exc.message
    except Exception as exc:
        exit_code = EXIT_UNEXPECTED
        message = f"Unexpected error ({type(exc).__name__}); see {RUN_LOG}"
        run.log(f"error: unexpected {type(exc).__name__}")
        frames = traceback.extract_tb(exc.__traceback__)
        for frame in frames:
            run.log(f"  at {Path(frame.filename).name}:{frame.lineno} in {frame.name}")
    run.log(f"exit_code={exit_code}")
    if message:
        run.log(f"message: {message}")
    result_json = _write_outputs(run, exit_code, message, report)
    return BuildOutcome(
        exit_code=exit_code,
        message=message,
        report=report if exit_code == EXIT_OK else None,
        warnings=run.warnings,
        result_json=result_json,
    )


def _write_outputs(
    run: _Run, exit_code: int, message: str, report: Path | None
) -> Path | None:
    """Write ``run.log`` and ``result.json``; return the latter (None: no out dir)."""
    if run.out_dir is None:
        return None
    ok = exit_code == EXIT_OK
    result = {
        "status": "ok" if ok else "error",
        "exit_code": exit_code,
        "report_type": REPORT_TYPE,
        "report": report.name if ok and report is not None else None,
        "warnings": run.warnings,
        "message": message,
    }
    (run.out_dir / RUN_LOG).write_text("\n".join(run.lines) + "\n", encoding="utf-8")
    target = run.out_dir / RESULT_JSON
    target.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return target


# --- the pipeline ---------------------------------------------------------------------


def _pipeline(request: BuildRequest, run: _Run, scratch: Path) -> Path:
    bundle_dir = _bundle_dir(request, scratch)
    manifest = _read_manifest(bundle_dir)
    school_id, wave_label = manifest.school.id, manifest.wave.label
    out_dir = _prepare_out_dir(request.out, manifest, run)
    run.log(
        f"build: program={__version__} school={school_id} wave={wave_label} "
        f"questionnaire={manifest.survey.questionnaire_version} "
        f"draft={str(request.draft).lower()} sample={str(request.sample).lower()}"
    )

    spec = _spec_for_report(manifest.survey.questionnaire_version)
    _check_settings(request)

    responses_file = manifest.responses.file
    try:
        responses = read_responses(
            bundle_dir / responses_file, manifest.responses.format, spec
        )
    except ReadError as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
    run.log(
        f"responses: file={responses_file} rows={len(responses)} "
        f"columns={len(responses.columns)}"
    )
    findings = validate(responses, spec)
    errors = [f for f in findings if f.severity is Severity.ERROR]
    for finding in findings:
        run.log(f"validation: {format_finding(finding)}")
    if errors:
        shown = "; ".join(format_finding(f) for f in errors[:_MAX_FINDINGS_IN_MESSAGE])
        more = len(errors) - _MAX_FINDINGS_IN_MESSAGE
        suffix = f"; and {more} more" if more > 0 else ""
        raise BuildError(
            EXIT_INVALID_INPUT,
            f"Validation failed with {len(errors)} error(s): {shown}{suffix}",
        )

    try:
        features = compute_features(responses, spec)
        metrics = compute_metrics(responses, features, spec)
    except (FeatureInputError, MetricError) as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
    run.log(f"metrics: ids={len(metrics)} metrics_version={METRICS_VERSION}")

    respondents = metrics[RESPONDENTS_ID]
    assert isinstance(respondents, Count)
    run.log(f"respondents: {respondents.n}")
    # The settings of the content pack (pack.yaml) decide the minimum group size of the
    # whole-school check, so the pack configuration is read first.
    try:
        pack_config = load_pack_config(request.content_dir)
    except ContentPackError as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
    settings = pack_config.settings
    privacy = PrivacyConfig(min_group_size=settings.min_group_size)
    number_format = NumberFormat(
        decimal_sep=settings.decimal_separator,
        thousands_sep=settings.thousands_separator,
    )
    run.log(
        f"settings: min_group_size={settings.min_group_size} "
        f"decimal_separator={settings.decimal_separator} "
        f"thousands_separator={settings.thousands_separator!a}"
    )
    try:
        privacy.check_school(respondents.n)
    except SchoolTooSmallError as exc:
        raise BuildError(EXIT_TOO_FEW_ANSWERS, str(exc)) from None

    wishes = _wishes(request, manifest, bundle_dir, metrics.get(SUGGESTION_ID), run)

    try:
        labels = load_labels(request.content_dir)
        if wishes is not None:
            try:
                check_category_keys(wishes, labels.wish_categories)
            except WishesError as exc:
                raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
        references = load_references(request.content_dir)
        check_template_references(request.content_dir, references)
        school = load_school_config(request.content_dir, school_id)
        canton = load_canton_config(request.content_dir, school.canton)
        figures = _figures(
            FigureInputs(
                metrics=metrics,
                labels=labels,
                references=references,
                spec=spec,
                config=ChartConfig(
                    style=chart_style(),
                    privacy=privacy,
                    number_format=number_format,
                ),
                school=school,
                wishes=None if request.draft else wishes,
            ),
            run,
        )
        # A missing wave entry of the school is exit code 3 (raised by build_context).
        context = build_context(
            manifest=manifest,
            school=school,
            canton=canton,
            pack=pack_config,
            labels=labels,
            references=references,
            metrics=metrics,
            privacy=privacy,
            content_dir=request.content_dir,
            report_date=request.report_date,
            draft=request.draft,
            sample=request.sample,
            wishes=wishes,
            definition=INITIAL_REPORT,
            number_format=number_format,
            assets_url=templates_base_url(),
            figures=figures,
        )
    except ContentPackError as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
    run.log(f"content pack: version={pack_config.content_pack_version}")

    archive_path = _archive(request, bundle_dir, manifest, run)
    _store(request, manifest, spec.version, archive_path, metrics, run)

    html = _render_html(request, INITIAL_REPORT, context)
    (out_dir / REPORT_HTML).write_text(html, encoding="utf-8")
    try:
        result = render_pdf(html)
    except PdfRenderError as exc:
        raise BuildError(EXIT_RENDER_ERROR, str(exc)) from None
    run.warnings = result.warning_count
    for message in result.warnings[:_MAX_LOGGED_WARNINGS]:
        run.log(f"weasyprint warning: {message[:_MAX_LOGGED_WARNING_LENGTH]}")
    report = out_dir / REPORT_PDF
    report.write_bytes(result.pdf)
    run.log(
        f"render: {REPORT_HTML} bytes={len(html.encode('utf-8'))} "
        f"{REPORT_PDF} bytes={len(result.pdf)} warnings={result.warning_count}"
    )
    return report


# --- input ----------------------------------------------------------------------------


def _bundle_dir(request: BuildRequest, scratch: Path) -> Path:
    """The bundle directory; the single-file form is turned into a temporary bundle.

    Going through a real bundle gives both forms the same manifest checks, the same
    archive copy and the same snapshot provenance.
    """
    if request.bundle is not None:
        if not request.bundle.is_dir():
            raise BuildError(EXIT_INVALID_INPUT, "The bundle is not a directory")
        return request.bundle
    if (
        request.responses is None
        or request.school is None
        or request.wave is None
        or request.fieldwork_end is None
        or request.questionnaire_version is None
    ):
        raise BuildError(
            EXIT_INVALID_INPUT,
            "Pass a bundle, or --responses with --school, --wave, --fieldwork-end "
            "and --questionnaire-version",
        )
    suffix = request.responses.suffix.lower().lstrip(".")
    if suffix not in ("csv", "xlsx"):
        raise BuildError(EXIT_INVALID_INPUT, "The responses file must be .csv or .xlsx")
    if not request.responses.is_file():
        raise BuildError(EXIT_INVALID_INPUT, "The responses file does not exist")
    responses_name = f"responses.{suffix}"
    wave = {
        "label": request.wave,
        "fieldwork_end": request.fieldwork_end.isoformat(),
    }
    if request.fieldwork_start is not None:
        # A start after the end is rejected by the manifest checks.
        wave["fieldwork_start"] = request.fieldwork_start.isoformat()
    manifest: dict[str, object] = {
        "schema_version": 1,
        "school": {"id": request.school, "name": request.school_name or request.school},
        "wave": wave,
        "survey": {"questionnaire_version": request.questionnaire_version},
        "responses": {"file": responses_name, "format": suffix},
    }
    bundle = scratch / "bundle"
    bundle.mkdir()
    shutil.copyfile(request.responses, bundle / responses_name)
    if request.wishes is not None:
        if not request.wishes.is_file():
            raise BuildError(EXIT_INVALID_INPUT, "The wishes file does not exist")
        wishes_name = "wishes.yaml"
        shutil.copyfile(request.wishes, bundle / wishes_name)
        manifest["wishes"] = {"file": wishes_name}
    (bundle / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    return bundle


def _read_manifest(bundle_dir: Path) -> Manifest:
    try:
        return load_manifest(bundle_dir / MANIFEST_NAME)
    except ManifestError as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None


def _prepare_out_dir(out: Path, manifest: Manifest, run: _Run) -> Path:
    """Create ``<out>/<school>/<wave>`` and remove the report of an earlier run."""
    try:
        school = path_segment(manifest.school.id, "school.id")
        wave = path_segment(manifest.wave.label, "wave.label")
    except ArchiveError as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
    directory = out / school / wave
    directory.mkdir(parents=True, exist_ok=True)
    for stale in (REPORT_PDF, REPORT_HTML):
        (directory / stale).unlink(missing_ok=True)
    run.out_dir = directory
    return directory


def _figures(inputs: FigureInputs, run: _Run) -> dict[str, str]:
    """The figures of the report by key (``present/figures.py``).

    A missing figure label, metric or reference value is exit code 3; the message names
    keys and ids, never a value.
    """
    try:
        figures = build_figures(inputs)
    except FigureError as exc:
        raise BuildError(EXIT_INVALID_INPUT, f"figures: {exc}") from None
    run.log(f"figures: {len(figures)}")
    return figures


def _spec_for_report(version: str) -> QuestionnaireSpec:
    """The questionnaire spec, if report v3 can be rendered for this version."""
    try:
        spec = load_spec(version)
    except UnknownVersionError:
        raise BuildError(
            EXIT_INVALID_INPUT, "The questionnaire version is not known"
        ) from None
    if _version_key(spec.version) < _version_key(MIN_REPORT_VERSION):
        raise BuildError(
            EXIT_INVALID_INPUT,
            f"The report is only available for questionnaire {MIN_REPORT_VERSION} "
            f"and later, not for {spec.version} (validate and snapshots still work)",
        )
    return spec


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _check_settings(request: BuildRequest) -> None:
    """Archive and store must be configured (ADR 0004, answers 20 and 21)."""
    if request.archive_dir is None and not request.no_archive:
        raise BuildError(
            EXIT_INVALID_INPUT,
            "No archive directory: set SPOT_ARCHIVE_DIR (or pass --no-archive for a "
            "local test run)",
        )
    if request.store is None:
        raise BuildError(
            EXIT_INVALID_INPUT, "No snapshot store: pass --store or set SPOT_STORE"
        )


def _wishes(
    request: BuildRequest,
    manifest: Manifest,
    bundle_dir: Path,
    suggestion: Metric | None,
    run: _Run,
) -> Wishes | None:
    """The wishes file of the bundle, checked against the ``ANGE1`` yes answers.

    Without a file, yes answers to ``ANGE1`` are an error unless the run is a draft
    (ADR 0005 §3.17).
    """
    yes_count = suggestion.k if isinstance(suggestion, Proportion) else 0
    run.log(f"wishes: {SUGGESTION_QUESTION} yes answers={yes_count}")
    if manifest.wishes is None:
        if yes_count > 0 and not request.draft:
            raise BuildError(
                EXIT_INVALID_INPUT,
                f"{SUGGESTION_QUESTION} has {yes_count} yes answer(s) but the bundle "
                "has no wishes file; add one or run with --draft",
            )
        run.log("wishes: no file")
        return None
    path = bundle_dir / manifest.wishes.file
    if not path.is_file():
        raise BuildError(
            EXIT_INVALID_INPUT, "The wishes file named in the manifest is missing"
        )
    try:
        wishes = load_wishes(path, yes_count=yes_count)
    except WishesError as exc:
        raise BuildError(EXIT_INVALID_INPUT, str(exc)) from None
    run.log(
        f"wishes: file={path.name} categories={len(wishes.categories)} "
        f"mentions={wishes.mentions_total}"
    )
    return wishes


# --- archive, store -------------------------------------------------------------------


def _archive(
    request: BuildRequest, bundle_dir: Path, manifest: Manifest, run: _Run
) -> str | None:
    """Copy the bundle to the archive; returns the path relative to the archive root."""
    if request.no_archive or request.archive_dir is None:
        run.log("archive: skipped (--no-archive)")
        return None
    try:
        copy = archive_bundle(bundle_dir, manifest, request.archive_dir)
    except (ArchiveError, OSError) as exc:
        message = str(exc) if isinstance(exc, ArchiveError) else type(exc).__name__
        raise BuildError(
            EXIT_INVALID_INPUT, f"Cannot archive the bundle: {message}"
        ) from None
    relative = copy.relative_to(request.archive_dir).as_posix()
    run.log(f"archive: {relative}")
    return relative


def _store(
    request: BuildRequest,
    manifest: Manifest,
    questionnaire_version: str,
    archive_path: str | None,
    metrics: MetricSet,
    run: _Run,
) -> None:
    assert request.store is not None
    snapshot = Snapshot(
        school_id=manifest.school.id,
        school_name=manifest.school.name,
        wave_label=manifest.wave.label,
        fieldwork_start=manifest.wave.fieldwork_start,
        fieldwork_end=manifest.wave.fieldwork_end,
        limesurvey_id=manifest.survey.limesurvey_id,
        questionnaire_version=questionnaire_version,
        program_version=__version__,
        metrics_version=METRICS_VERSION,
        archive_path=archive_path,
        metrics=metrics,
    )
    try:
        with open_store(request.store) as store:
            store.save_snapshot(snapshot)
    except StoreError as exc:
        raise BuildError(
            EXIT_INVALID_INPUT, f"Cannot store the snapshot: {exc}"
        ) from None
    run.log(f"store: {request.store.name} snapshot saved")


# --- render ---------------------------------------------------------------------------


def _render_html(
    request: BuildRequest, definition: ReportDefinition, context: dict[str, object]
) -> str:
    environment = build_environment(request.content_dir)
    install_report_helpers(environment)
    try:
        return render_two_pass(environment, definition.template, context)
    except jinja2.TemplateError as exc:
        raise BuildError(
            EXIT_RENDER_ERROR, f"Template error ({type(exc).__name__}): {exc}"
        ) from None
    except NumberingError as exc:
        raise BuildError(EXIT_RENDER_ERROR, f"Numbering error: {exc}") from None
    except MacroError as exc:
        raise BuildError(
            EXIT_RENDER_ERROR, f"Report helper error ({type(exc).__name__}): {exc}"
        ) from None
