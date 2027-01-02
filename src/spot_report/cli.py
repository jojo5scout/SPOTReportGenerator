"""Command-line entry point `spot-report`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from spot_report import __version__, config
from spot_report.build import (
    EXIT_INVALID_INPUT,
    EXIT_OK,
    BuildRequest,
    format_finding,
    run_build,
)
from spot_report.ingest import Severity, has_errors, validate_bundle
from spot_report.store import StoreError, WaveInfo, open_store


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="spot-report",
        description=(
            "Turn the survey responses of one school and one survey wave "
            "into a PDF report."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", metavar="<command>")
    validate = commands.add_parser(
        "validate",
        help="check an input bundle against the questionnaire spec",
        description=(
            "Structural checks of an input bundle (manifest and responses file). "
            "Prints one line per finding; exit code 3 if there are errors."
        ),
    )
    validate.add_argument("bundle", help="directory with manifest.json and responses")
    _add_build_command(commands)
    _add_snapshot_commands(commands)
    return parser


def _iso_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "must be a date in the form YYYY-MM-DD"
        ) from None


def _add_build_command(commands: argparse._SubParsersAction) -> None:
    build = commands.add_parser(
        "build",
        help="render the PDF report of one school and wave",
        description=(
            "Read an input bundle (or a single responses file), compute the metrics, "
            "archive the bundle, store the snapshot and render the report to "
            "<out>/<school>/<wave>/ (report.pdf, report.html, run.log, result.json). "
            "Exit codes: 0 success, 3 invalid input, 4 too few answers, 5 rendering "
            "error, 1 unexpected error."
        ),
    )
    build.add_argument(
        "bundle",
        nargs="?",
        help="directory with manifest.json, the responses and optionally a wishes file",
    )
    single = build.add_argument_group(
        "single-file form (local development; instead of a bundle)"
    )
    single.add_argument(
        "--responses", metavar="FILE", help="responses file (csv, xlsx)"
    )
    single.add_argument("--school", metavar="ID", help="school id")
    single.add_argument(
        "--school-name", metavar="NAME", help="school name (default: the school id)"
    )
    single.add_argument("--wave", metavar="LABEL", help="wave label")
    single.add_argument(
        "--fieldwork-start",
        metavar="DATE",
        type=_iso_date,
        help="YYYY-MM-DD (optional; without it the report names only the end)",
    )
    single.add_argument(
        "--fieldwork-end", metavar="DATE", type=_iso_date, help="YYYY-MM-DD"
    )
    single.add_argument(
        "--questionnaire-version",
        metavar="V",
        help="questionnaire version, e.g. 2026.2",
    )
    single.add_argument(
        "--wishes",
        metavar="FILE",
        help="wishes file (a bundle names it in its manifest)",
    )
    build.add_argument(
        "--out", metavar="DIR", default="out", help="output directory (default: out)"
    )
    _add_store_option(build, created=True)
    build.add_argument(
        "--content-dir",
        metavar="DIR",
        help=f"content pack, overrides {config.CONTENT_DIR_VAR} (default: ./content)",
    )
    build.add_argument(
        "--no-archive",
        action="store_true",
        help=(
            f"do not archive the bundle (otherwise {config.ARCHIVE_DIR_VAR} is "
            "required); for local test runs"
        ),
    )
    build.add_argument(
        "--report-date",
        metavar="DATE",
        type=_iso_date,
        help="date printed in the report, YYYY-MM-DD (default: today)",
    )
    build.add_argument(
        "--draft",
        action="store_true",
        help=(
            "draft report: marker on the cover, placeholder instead of the chapter "
            "with the wishes; needed when ANGE1 has yes answers and there is no wishes "
            "file"
        ),
    )
    build.add_argument(
        "--sample",
        action="store_true",
        help=(
            "sample report with invented data, e.g. for the website: notice on the "
            "cover and a marker in the header of every page (words from the content "
            "pack); only for synthetic responses"
        ),
    )


def _add_snapshot_commands(commands: argparse._SubParsersAction) -> None:
    snapshot = commands.add_parser(
        "snapshot",
        help="inspect the snapshot store",
        description=(
            "Read-only commands on a snapshot store, given by --store or the "
            f"environment variable {config.STORE_VAR}. Exit code 3 if neither is "
            "given, the store cannot be read or the school or wave is not in it."
        ),
    )
    snapshot.set_defaults(snapshot_help=snapshot.print_help)
    actions = snapshot.add_subparsers(dest="snapshot_command", metavar="<action>")
    listing = actions.add_parser(
        "list",
        help="list the stored waves, ordered by fieldwork end",
        description=(
            "Print one line per stored wave: school, wave label, fieldwork "
            "dates, questionnaire version, metrics version and save time."
        ),
    )
    _add_store_option(listing)
    listing.add_argument("--school", metavar="ID", help="only the waves of this school")
    export = actions.add_parser(
        "export",
        help="write one snapshot as JSON to standard output",
        description=(
            "Write the metadata and the metrics of one snapshot as indented UTF-8 "
            "JSON to standard output (redirect it to save it)."
        ),
    )
    _add_store_option(export)
    export.add_argument("--school", metavar="ID", required=True, help="school id")
    export.add_argument("--wave", metavar="LABEL", required=True, help="wave label")


def _add_store_option(
    parser: argparse.ArgumentParser, *, created: bool = False
) -> None:
    note = (
        "it is created if missing" if created else "it is never created by this command"
    )
    parser.add_argument(
        "--store",
        metavar="PATH",
        help=f"snapshot store (SQLite file), overrides {config.STORE_VAR}; {note}",
    )


def main(
    argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None
) -> int:
    """Run the command line and return the process exit code.

    ``env`` is the environment for settings (default ``os.environ``).
    """
    env = os.environ if env is None else env
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.bundle)
    if args.command == "build":
        return _build(parser, args, env)
    if args.command == "snapshot":
        if args.snapshot_command is None:
            args.snapshot_help()
            return EXIT_OK
        try:
            store = _store(args.store, env)
            if args.snapshot_command == "list":
                return _snapshot_list(store, args.school)
            return _snapshot_export(store, args.school, args.wave)
        except StoreError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_INVALID_INPUT
    parser.print_help()
    return EXIT_OK


def _validate(bundle: str) -> int:
    findings = validate_bundle(bundle)
    for finding in findings:
        print(format_finding(finding))
    errors = sum(f.severity is Severity.ERROR for f in findings)
    warnings = sum(f.severity is Severity.WARNING for f in findings)
    if findings:
        print(f"{errors} error(s), {warnings} warning(s) in {len(findings)} finding(s)")
    else:
        print("No findings")
    return EXIT_INVALID_INPUT if has_errors(findings) else EXIT_OK


def _build(
    parser: argparse.ArgumentParser, args: argparse.Namespace, env: Mapping[str, str]
) -> int:
    """Check the form of the arguments, run the build and report the outcome."""
    single = (
        "school",
        "school_name",
        "wave",
        "fieldwork_start",
        "fieldwork_end",
        "questionnaire_version",
    )
    if args.bundle is not None and args.responses is not None:
        parser.error("build takes a bundle or --responses, not both")
    if args.bundle is None and args.responses is None:
        parser.error("build needs a bundle or --responses")
    if args.bundle is not None:
        given = [name for name in (*single, "wishes") if getattr(args, name)]
        if given:
            parser.error("--school, --wave, --wishes etc. go with --responses only")
    else:
        required = ("school", "wave", "fieldwork_end", "questionnaire_version")
        missing = [
            f"--{name.replace('_', '-')}"
            for name in required
            if not getattr(args, name)
        ]
        if missing:
            parser.error(f"--responses also needs {', '.join(missing)}")
    request = BuildRequest(
        out=Path(args.out),
        content_dir=Path(args.content_dir)
        if args.content_dir
        else config.content_dir(env),
        report_date=args.report_date or date.today(),
        draft=args.draft,
        sample=args.sample,
        store=Path(args.store) if args.store else config.store_path(env),
        archive_dir=config.archive_dir(env),
        no_archive=args.no_archive,
        bundle=Path(args.bundle) if args.bundle else None,
        responses=Path(args.responses) if args.responses else None,
        school=args.school,
        school_name=args.school_name,
        wave=args.wave,
        fieldwork_start=args.fieldwork_start,
        fieldwork_end=args.fieldwork_end,
        questionnaire_version=args.questionnaire_version,
        wishes=Path(args.wishes) if args.wishes else None,
    )
    outcome = run_build(request)
    if outcome.exit_code == EXIT_OK:
        print(f"Report written: {outcome.report} (warnings: {outcome.warnings})")
    else:
        print(f"error: {outcome.message}", file=sys.stderr)
    return outcome.exit_code


def _store(option: str | None, env: Mapping[str, str]) -> Path:
    """``--store`` if given, else ``SPOT_STORE``; no default location (ADR 0004)."""
    if option is not None:
        return Path(option)
    path = config.store_path(env)
    if path is None:
        raise StoreError(f"No snapshot store: pass --store or set {config.STORE_VAR}")
    return path


def _snapshot_list(store_path: Path, school: str | None) -> int:
    """One line per wave; messages carry ids and dates, never metric values."""
    with open_store(store_path, create=False) as store:
        schools = store.list_schools()
        if school is not None:
            if school not in {info.id for info in schools}:
                raise StoreError(f"No snapshots for school {school!r}")
            schools = tuple(info for info in schools if info.id == school)
        lines = [
            _format_wave(info.id, info.name, wave)
            for info in schools
            for wave in store.list_waves(info.id)
        ]
    print("\n".join(lines) if lines else "No snapshots")
    return EXIT_OK


def _format_wave(school_id: str, school_name: str, wave: WaveInfo) -> str:
    start = wave.fieldwork_start.isoformat() if wave.fieldwork_start else "?"
    return "  ".join(
        (
            f"school={school_id}",
            f"wave={wave.label}",
            f"fieldwork={start}..{wave.fieldwork_end.isoformat()}",
            f"questionnaire={wave.questionnaire_version}",
            f"metrics_version={wave.metrics_version}",
            f"saved={wave.created_at.isoformat()}",
            f"name={school_name}",
        )
    )


def _snapshot_export(store_path: Path, school: str, wave: str) -> int:
    """Write the snapshot as JSON; nothing else goes to standard output."""
    with open_store(store_path, create=False) as store:
        snapshot = store.load_snapshot(school, wave)
    text = json.dumps(snapshot.to_dict(), indent=2, ensure_ascii=False, allow_nan=False)
    _write_stdout_utf8(text + "\n")
    return EXIT_OK


def _write_stdout_utf8(text: str) -> None:
    """Write UTF-8 regardless of the locale of the terminal or pipe."""
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:
        sys.stdout.write(text)
        return
    sys.stdout.flush()
    buffer.write(text.encode("utf-8"))
    buffer.flush()
