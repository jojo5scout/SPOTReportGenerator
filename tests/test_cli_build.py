"""``spot-report build`` end to end: outputs, exit codes, archive and store (R28).

Every run renders the demo content pack (``examples/content-demo``) from a synthetic
2026.2 fixture. Nothing is filtered out of the WeasyPrint messages: a run must have
``warnings == 0`` in its ``result.json``.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml
from pypdf import PdfReader

from spot_report import __version__
from spot_report.build import EXIT_RENDER_ERROR
from spot_report.cli import main
from spot_report.render.pdf import PdfRenderError
from spot_report.store import open_store
from tests.conftest import BundleWriter

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures"
DEMO_PACK = REPO_ROOT / "examples" / "content-demo"
DEMO_WISHES = DEMO_PACK / "wishes.yaml"
LARGE = FIXTURES / "synthetic_2026_2_600.csv"  # 174 yes answers to ANGE1
SMALL = FIXTURES / "synthetic_2026_2_small.csv"  # 63 responses, 17 yes answers
REPORT_DATE = "2026-12-06"
CHAPTER_8_TITLE = "Platzhalter-Kapitel Wünsche"
SAMPLE_LABEL = "Platzhalter-Beispielbericht"
SAMPLE_NOTICE = "Platzhalter-Beispielbericht: Alle Angaben sind erfunden."


class Run:
    """One call of ``main(["build", ...])`` and where it wrote."""

    def __init__(self, tmp_path: Path) -> None:
        self.out = tmp_path / "out"
        self.store = tmp_path / "store.sqlite"
        self.dir = self.out / "demo" / "2026"
        self.exit_code = -1
        self.stdout = ""
        self.stderr = ""

    def build(
        self,
        capsys: pytest.CaptureFixture[str],
        *extra: str,
        responses: Path = LARGE,
        school: str = "demo",
        wave: str = "2026",
        version: str = "2026.2",
        store: bool = True,
        no_archive: bool = True,
        content: Path | None = DEMO_PACK,
        env: dict[str, str] | None = None,
        report_date: bool = True,
    ) -> int:
        argv = [
            "build",
            "--responses",
            str(responses),
            "--school",
            school,
            "--wave",
            wave,
            "--fieldwork-end",
            "2026-05-15",
            "--questionnaire-version",
            version,
            "--out",
            str(self.out),
        ]
        if content is not None:
            argv += ["--content-dir", str(content)]
        if store:
            argv += ["--store", str(self.store)]
        if no_archive:
            argv.append("--no-archive")
        if report_date:
            argv += ["--report-date", REPORT_DATE]
        argv += extra
        self.exit_code = main(argv, env=env if env is not None else {})
        captured = capsys.readouterr()
        self.stdout, self.stderr = captured.out, captured.err
        return self.exit_code

    @property
    def result(self) -> dict[str, object]:
        return json.loads((self.dir / "result.json").read_text(encoding="utf-8"))

    @property
    def pdf(self) -> Path:
        return self.dir / "report.pdf"

    def pdf_pages(self) -> list[str]:
        return [page.extract_text() for page in PdfReader(self.pdf).pages]

    def wishes_page(self) -> tuple[int, str]:
        """Page number and text of chapter 8 (the first page after the table of
        contents that has its heading)."""
        for number, text in enumerate(self.pdf_pages(), start=1):
            if number > 2 and CHAPTER_8_TITLE in text:
                return number, text
        raise AssertionError("chapter 8 is not in the PDF")

    def written_text(self) -> str:
        """Everything the run wrote as text: console, run log, result and HTML."""
        parts = [self.stdout, self.stderr]
        for name in ("run.log", "result.json", "report.html"):
            path = self.dir / name
            if path.exists():
                parts.append(path.read_text(encoding="utf-8"))
        return "\n".join(parts)


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


def demo_pack_copy(tmp_path: Path) -> Path:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    return pack


def fixture_rows(tmp_path: Path, source: Path, rows: int) -> Path:
    path = tmp_path / f"first_{rows}.csv"
    frame = pd.read_csv(source, dtype=str, keep_default_na=False)
    frame.head(rows).to_csv(path, index=False, lineterminator="\n")
    return path


def test_help_lists_build(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0
    assert "build" in capsys.readouterr().out


# --- the report -----------------------------------------------------------------------


def test_final_report_renders_without_warnings(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--wishes", str(DEMO_WISHES)) == 0
    assert run.result == {
        "status": "ok",
        "exit_code": 0,
        "report_type": "initial",
        "report": "report.pdf",
        "warnings": 0,
        "message": "",
    }
    assert sorted(p.name for p in run.dir.iterdir()) == [
        "report.html",
        "report.pdf",
        "result.json",
        "run.log",
    ]
    cover, toc = run.pdf_pages()[:2]
    _, chapter = run.wishes_page()
    assert "Platzhalter-Berichtstitel" in cover
    assert "Entwurf" not in cover
    assert "6. Dezember 2026" in cover  # the fixed report date
    assert "15. Mai 2026" in cover
    assert "Platzhalter-Kapitel" in toc
    assert "Platzhalter Thema A" in chapter
    assert "Platzhalter-Beispiel A1" in chapter
    assert "Entwurf" not in chapter
    assert f"Report written: {run.pdf}" in run.stdout


def test_draft_has_marker_and_placeholder_instead_of_the_wishes_chapter(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    assert run.result["warnings"] == 0
    cover = run.pdf_pages()[0]
    _, chapter = run.wishes_page()
    assert "Entwurf" in cover
    assert "Dieses Kapitel erscheint erst im endgültigen Bericht" in chapter
    assert "Platzhalter Thema A" not in chapter


def test_draft_with_a_wishes_file_still_shows_the_placeholder(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft", "--wishes", str(DEMO_WISHES)) == 0
    assert "Platzhalter Thema A" not in run.wishes_page()[1]


def squeeze(text: str) -> str:
    """``text`` without white space (the PDF text breaks lines differently)."""
    return "".join(text.split())


@pytest.mark.parametrize("variant", ["A", "B"])
def test_sample_marks_every_page_and_moves_nothing(
    variant: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = DEMO_PACK if variant == "A" else demo_pack_with_photo(tmp_path)
    plain, sample = Run(tmp_path / "plain"), Run(tmp_path / "sample")
    for one, options in ((plain, ()), (sample, ("--sample",))):
        one.out.parent.mkdir(parents=True)
        wishes = ("--wishes", str(DEMO_WISHES))
        assert one.build(capsys, *wishes, *options, content=pack) == 0
        assert one.result["warnings"] == 0
    html = (sample.dir / "report.html").read_text(encoding="utf-8")
    assert f'class="cover cover-{variant.lower()}"' in html
    before = [squeeze(text) for text in plain.pdf_pages()]
    after = [squeeze(text) for text in sample.pdf_pages()]
    assert not any(squeeze(SAMPLE_LABEL) in text for text in before)
    # Without the added words every page is the same: no page break has moved.
    assert after[0].count(squeeze(SAMPLE_NOTICE)) == 1
    assert after[0].replace(squeeze(SAMPLE_NOTICE), "") == before[0]
    marker = squeeze(f"{SAMPLE_LABEL} ·")
    assert all(text.count(marker) == 1 for text in after[1:])
    assert [text.replace(marker, "") for text in after[1:]] == before[1:]


def test_the_words_of_a_sample_report_are_required_only_with_the_option(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    labels = pack / "labels.yaml"
    data = yaml.safe_load(labels.read_text(encoding="utf-8"))
    del data["REPORT"]["sample_label"], data["REPORT"]["sample_notice"]
    labels.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert run.build(capsys, "--draft", content=pack) == 0
    assert run.build(capsys, "--draft", "--sample", content=pack) == 3
    assert "REPORT.sample_notice" in str(run.result["message"])


def test_the_table_of_contents_has_page_numbers(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--wishes", str(DEMO_WISHES)) == 0
    toc = run.pdf_pages()[1]
    number, _ = run.wishes_page()
    assert re.search(rf"{CHAPTER_8_TITLE}\s+{number}\b", toc)


def test_footer_and_header_words_come_from_the_content_pack(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--wishes", str(DEMO_WISHES)) == 0
    pages = run.pdf_pages()
    cover, toc = pages[:2]
    assert "Seite" not in cover  # no header or footer on the cover
    assert f"Seite 2 von {len(pages)}" in toc
    assert "Platzhalter-Berichtstitel" in toc


def test_the_same_inputs_give_the_same_pdf(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first, second = Run(tmp_path / "a"), Run(tmp_path / "b")
    for one in (first, second):
        one.out.parent.mkdir(parents=True)
        assert one.build(capsys, "--draft", responses=SMALL) == 0
    assert first.pdf.read_bytes() == second.pdf.read_bytes()


def test_report_date_changes_the_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first, second = Run(tmp_path / "a"), Run(tmp_path / "b")
    for one, date_text in ((first, "2026-12-06"), (second, "2027-01-02")):
        one.out.parent.mkdir(parents=True)
        assert one.build(capsys, "--draft", "--report-date", date_text) == 0
    assert "2. Januar 2027" in second.pdf_pages()[0]
    assert "6. Dezember 2026" in first.pdf_pages()[0]


def demo_pack_with_photo(tmp_path: Path) -> Path:
    from PIL import Image

    pack = demo_pack_copy(tmp_path)
    (pack / "schools" / "demo").mkdir()
    Image.new("RGB", (40, 20), (120, 140, 120)).save(
        pack / "schools" / "demo" / "cover.png"
    )
    school_file = pack / "schools" / "demo.yaml"
    school_file.write_text(
        school_file.read_text(encoding="utf-8") + '\ncover_photo: "cover.png"\n',
        encoding="utf-8",
    )
    return pack


def test_cover_variant_b_with_a_school_photo(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_with_photo(tmp_path)
    assert run.build(capsys, "--draft", content=pack) == 0
    assert 'class="cover cover-b"' in (run.dir / "report.html").read_text("utf-8")
    assert run.result["warnings"] == 0


def test_demo_pack_without_photo_uses_variant_a(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    assert 'class="cover cover-a"' in (run.dir / "report.html").read_text("utf-8")


def test_report_html_finds_its_stylesheets_on_its_own(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    html = (run.dir / "report.html").read_text(encoding="utf-8")
    assert 'href="file://' in html
    assert "css/report.css" in html


def test_content_dir_comes_from_the_environment(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"SPOT_CONTENT_DIR": str(DEMO_PACK)}
    assert run.build(capsys, "--draft", content=None, env=env) == 0


def test_a_missing_content_pack_is_invalid_input(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft", content=tmp_path / "nowhere") == 3
    assert run.result["status"] == "error"


def test_a_pack_without_the_report_section_is_invalid_input(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    labels = pack / "labels.yaml"
    data = yaml.safe_load(labels.read_text(encoding="utf-8"))
    del data["REPORT"]
    labels.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert run.build(capsys, "--draft", content=pack) == 3
    assert "REPORT" in str(run.result["message"])


def test_a_template_using_a_missing_reference_value_is_invalid_input(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    references = pack / "references.yaml"
    data = yaml.safe_load(references.read_text(encoding="utf-8"))
    del data["ref"]["demo_study_d"]["mean_age"]
    references.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert run.build(capsys, "--draft", content=pack) == 3
    message = str(run.result["message"])
    assert "reports/initial/resilience.html: reference value demo_study_d.mean_age" in (
        message
    )


def test_a_pack_without_figure_labels_is_invalid_input(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    labels = pack / "labels.yaml"
    data = yaml.safe_load(labels.read_text(encoding="utf-8"))
    del data["FIGURES"]["absences"]
    labels.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert run.build(capsys, "--draft", content=pack) == 3
    assert "FIGURES.absences" in str(run.result["message"])


# --- the bundle form ------------------------------------------------------------------


def write_bundle(tmp_path: Path, *, wishes: bool, school: str = "demo") -> Path:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    shutil.copyfile(LARGE, bundle / "responses.csv")
    manifest: dict[str, object] = {
        "schema_version": 1,
        "school": {"id": school, "name": "Platzhalter-Gymnasium"},
        "wave": {"label": "2026", "fieldwork_end": "2026-05-15"},
        "survey": {"questionnaire_version": "2026.2", "limesurvey_id": 1234},
        "responses": {"file": "responses.csv", "format": "csv"},
    }
    if wishes:
        shutil.copyfile(DEMO_WISHES, bundle / "wishes.yaml")
        manifest["wishes"] = {"file": "wishes.yaml"}
    (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return bundle


def build_bundle(
    run: Run, capsys: pytest.CaptureFixture[str], bundle: Path, *extra: str
) -> int:
    argv = [
        "build",
        str(bundle),
        "--out",
        str(run.out),
        "--store",
        str(run.store),
        "--content-dir",
        str(DEMO_PACK),
        "--report-date",
        REPORT_DATE,
        *extra,
    ]
    run.exit_code = main(argv, env={})
    captured = capsys.readouterr()
    run.stdout, run.stderr = captured.out, captured.err
    return run.exit_code


def test_bundle_form_with_wishes_file(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = write_bundle(tmp_path, wishes=True)
    assert build_bundle(run, capsys, bundle, "--no-archive") == 0
    assert "Platzhalter-Gymnasium" in run.pdf_pages()[0]  # the manifest's school name
    assert "Platzhalter Thema B" in run.wishes_page()[1]


def test_bundle_form_without_wishes_file_is_a_draft_only(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = write_bundle(tmp_path, wishes=False)
    assert build_bundle(run, capsys, bundle, "--no-archive") == 3
    assert build_bundle(run, capsys, bundle, "--no-archive", "--draft") == 0


def test_a_wishes_file_named_in_the_manifest_but_missing_is_invalid_input(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = write_bundle(tmp_path, wishes=True)
    (bundle / "wishes.yaml").unlink()
    assert build_bundle(run, capsys, bundle, "--no-archive") == 3
    assert "wishes file" in run.result["message"]  # type: ignore[operator]


def test_an_invalid_manifest_is_invalid_input_and_writes_nothing(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = write_bundle(tmp_path, wishes=False)
    (bundle / "manifest.json").write_text("{}", encoding="utf-8")
    assert build_bundle(run, capsys, bundle, "--no-archive") == 3
    assert "manifest" in run.stderr
    assert not run.out.exists()  # school and wave are not known


def test_an_unsafe_school_id_is_rejected_before_anything_is_written(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = write_bundle(tmp_path, wishes=False, school="../escape")
    assert build_bundle(run, capsys, bundle, "--no-archive", "--draft") == 3
    assert not run.out.exists()
    assert not (tmp_path / "escape").exists()


def test_the_fieldwork_start_is_optional(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    assert "4. Mai 2026" not in run.pdf_pages()[0]
    assert run.build(capsys, "--draft", "--fieldwork-start", "2026-05-04") == 0
    assert "4. Mai 2026" in run.pdf_pages()[0]
    with open_store(run.store) as store:
        snapshot = store.load_snapshot("demo", "2026")
    assert str(snapshot.fieldwork_start) == "2026-05-04"


def test_a_fieldwork_start_after_the_end_is_invalid_input(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft", "--fieldwork-start", "2026-05-16") == 3
    assert "wave.fieldwork_start is after wave.fieldwork_end" in run.stderr


def test_bundle_and_single_file_options_do_not_mix(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = write_bundle(tmp_path, wishes=False)
    with pytest.raises(SystemExit) as excinfo:
        main(["build", str(bundle), "--responses", str(LARGE)], env={})
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit) as excinfo:
        main(["build", str(bundle), "--wishes", str(DEMO_WISHES)], env={})
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit) as excinfo:
        main(["build", "--responses", str(LARGE), "--school", "demo"], env={})
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit) as excinfo:
        main(["build"], env={})
    assert excinfo.value.code == 2
    capsys.readouterr()


# --- exit code 3: invalid input -------------------------------------------------------


def test_final_report_without_wishes_file_is_invalid_input(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys) == 3
    message = str(run.result["message"])
    assert "ANGE1" in message
    assert "174" in message  # a count, not a value
    assert run.result["status"] == "error"
    assert run.result["report"] is None
    assert not run.pdf.exists()
    assert not (run.dir / "report.html").exists()
    assert not run.store.exists()  # nothing is stored for a rejected run
    assert "error:" in run.stderr


def test_wishes_file_with_more_persons_than_yes_answers_is_invalid_input(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    # The demo file says 20 persons wrote a text, the small fixture has 17 yes answers.
    assert run.build(capsys, "--wishes", str(DEMO_WISHES), responses=SMALL) == 3
    assert "persons_with_text" in str(run.result["message"])


def test_a_malformed_wishes_file_is_invalid_input(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = tmp_path / "broken.yaml"
    broken.write_text("schema_version: 1\n", encoding="utf-8")
    assert run.build(capsys, "--wishes", str(broken)) == 3


def test_a_wish_category_without_a_label_is_invalid_input(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    wishes = tmp_path / "wishes.yaml"
    wishes.write_text(
        "schema_version: 1\npersons_with_text: 6\nmentions_total: 6\n"
        "categories:\n  - {key: unknown_key, mentions: 6, examples: []}\n",
        encoding="utf-8",
    )
    assert run.build(capsys, "--wishes", str(wishes)) == 3
    message = str(run.result["message"])
    assert "WISH_CATEGORIES" in message
    assert "categories[0].key" in message
    assert "unknown_key" not in run.written_text()


def test_an_unknown_wish_category_is_invalid_input_also_in_a_draft(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    wishes = tmp_path / "wishes.yaml"
    wishes.write_text(
        "schema_version: 1\npersons_with_text: 6\nmentions_total: 6\n"
        "categories:\n  - {key: unknown_key, mentions: 6, examples: []}\n",
        encoding="utf-8",
    )
    assert run.build(capsys, "--draft", "--wishes", str(wishes)) == 3
    assert "WISH_CATEGORIES" in str(run.result["message"])


def test_questionnaire_2026_1_is_refused(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run.build(capsys, responses=FIXTURES / "synthetic_300.csv", version="2026.1")
    assert code == 3
    assert "2026.2" in str(run.result["message"])
    assert not run.pdf.exists()
    assert not run.store.exists()


def test_validate_still_works_for_2026_1(
    raw_fixture: pd.DataFrame,
    write_bundle: BundleWriter,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # `build` refuses 2026.1, `validate` and snapshots keep working (ADR 0005 §3.8).
    assert main(["validate", str(write_bundle(raw_fixture))]) == 0
    assert capsys.readouterr().out.strip() == "No findings"


def test_unknown_questionnaire_version_is_invalid_input(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, version="2030.9") == 3


def test_missing_school_configuration_is_invalid_input(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    run.dir = run.out / "other" / "2026"
    assert run.build(capsys, "--draft", school="other") == 3
    assert "school configuration" in str(run.result["message"])


def test_missing_wave_entry_is_invalid_input(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    run.dir = run.out / "demo" / "2031"
    assert run.build(capsys, "--draft", wave="2031") == 3
    assert "waves" in str(run.result["message"])


def test_validation_errors_are_invalid_input_and_never_quote_values(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    frame = pd.read_csv(SMALL, dtype=str, keep_default_na=False)
    frame.loc[:4, "DQSEX"] = "SECRETVALUE"
    path = tmp_path / "bad.csv"
    frame.to_csv(path, index=False, lineterminator="\n")
    assert run.build(capsys, "--draft", responses=path) == 3
    message = str(run.result["message"])
    assert "invalid_code" in message
    assert "DQSEX" in message
    assert "count=5" in message
    assert "SECRETVALUE" not in run.written_text()
    assert not run.pdf.exists()


def test_an_unreadable_responses_file_is_invalid_input(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("", encoding="utf-8")
    assert run.build(capsys, "--draft", responses=path) == 3


def test_a_missing_responses_file_is_invalid_input(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft", responses=tmp_path / "none.csv") == 3
    assert not run.out.exists()


def test_archive_directory_is_required_unless_no_archive(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft", no_archive=False) == 3
    assert "SPOT_ARCHIVE_DIR" in str(run.result["message"])
    assert not run.pdf.exists()


def test_store_is_required(run: Run, capsys: pytest.CaptureFixture[str]) -> None:
    assert run.build(capsys, "--draft", store=False) == 3
    assert "SPOT_STORE" in str(run.result["message"])


def test_store_comes_from_the_environment(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"SPOT_STORE": str(tmp_path / "env-store.sqlite")}
    assert run.build(capsys, "--draft", store=False, env=env) == 0
    assert (tmp_path / "env-store.sqlite").is_file()


def test_an_unusable_store_is_invalid_input(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    run.store = tmp_path / "no-such-directory" / "store.sqlite"
    assert run.build(capsys, "--draft") == 3
    assert "store" in str(run.result["message"]).lower()


def test_a_failed_run_removes_the_report_of_an_earlier_run(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    assert run.pdf.exists()
    assert run.build(capsys) == 3  # final without wishes
    assert not run.pdf.exists()
    assert not (run.dir / "report.html").exists()
    assert run.result["status"] == "error"


# --- exit code 4: too few answers -----------------------------------------------------


def test_a_school_below_ten_respondents_gets_no_report(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    path = fixture_rows(tmp_path, SMALL, 9)
    assert run.build(capsys, "--draft", responses=path) == 4
    assert run.result["exit_code"] == 4
    assert run.result["status"] == "error"
    assert run.result["message"] == (
        "Too few respondents for a report: 9 valid, at least 10 required"
    )
    assert not run.pdf.exists()
    assert not run.store.exists()


def test_the_minimum_group_size_comes_from_the_content_pack(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    config = pack / "pack.yaml"
    text = config.read_text(encoding="utf-8")
    config.write_text(
        text.replace("min_group_size: 10", "min_group_size: 12"), encoding="utf-8"
    )
    path = fixture_rows(tmp_path, SMALL, 11)
    assert run.build(capsys, "--draft", responses=path, content=pack) == 4
    assert run.result["message"] == (
        "Too few respondents for a report: 11 valid, at least 12 required"
    )
    assert (
        "settings: min_group_size=12 decimal_separator=. "
        "thousands_separator='\\u202f'" in run.written_text()
    )


def test_the_decimal_separator_comes_from_the_content_pack(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    config = pack / "pack.yaml"
    text = config.read_text(encoding="utf-8")
    config.write_text(
        text.replace('decimal_separator: "."', 'decimal_separator: ","'),
        encoding="utf-8",
    )
    assert run.build(capsys, "--draft", content=pack) == 0
    assert "decimal_separator=," in run.written_text()


def test_a_school_with_exactly_ten_respondents_gets_a_report(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    path = fixture_rows(tmp_path, SMALL, 10)
    assert run.build(capsys, "--draft", responses=path) == 0


# --- exit code 5: rendering error -----------------------------------------------------


def test_a_template_error_is_a_rendering_error(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    chapter = pack / "reports" / "initial" / "wishes.html"
    chapter.write_text("{{ no_such_variable.x }}", encoding="utf-8")
    assert run.build(capsys, "--wishes", str(DEMO_WISHES), content=pack) == 5
    assert run.result["status"] == "error"
    assert "no_such_variable" in str(run.result["message"])
    assert not run.pdf.exists()


def test_a_missing_chapter_template_is_a_rendering_error(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    (pack / "reports" / "initial" / "wishes.html").unlink()
    assert run.build(capsys, "--wishes", str(DEMO_WISHES), content=pack) == 5


def test_a_weasyprint_failure_is_a_rendering_error(
    run: Run, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(html: str) -> None:
        raise PdfRenderError("WeasyPrint could not render the report (ValueError)")

    monkeypatch.setattr("spot_report.build.render_pdf", fail)
    assert run.build(capsys, "--draft") == EXIT_RENDER_ERROR
    assert "ValueError" in str(run.result["message"])
    assert (run.dir / "report.html").exists()  # kept for debugging
    assert not run.pdf.exists()


def test_the_archive_and_snapshot_of_a_good_run_survive_a_rendering_error(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = demo_pack_copy(tmp_path)
    (pack / "reports" / "initial" / "wishes.html").write_text("{{ nope.x }}")
    archive = tmp_path / "archive"
    env = {"SPOT_ARCHIVE_DIR": str(archive)}
    code = run.build(
        capsys, "--wishes", str(DEMO_WISHES), content=pack, no_archive=False, env=env
    )
    assert code == 5
    assert (archive / "demo" / "2026" / "001" / "responses.csv").is_file()
    with open_store(run.store, create=False) as store:
        assert store.load_snapshot("demo", "2026").archive_path == "demo/2026/001"


# --- exit code 1: unexpected ----------------------------------------------------------


def test_an_unexpected_error_is_exit_code_1_and_does_not_leak_the_message(
    run: Run, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("SECRETVALUE")

    monkeypatch.setattr("spot_report.build.compute_metrics", explode)
    assert run.build(capsys, "--draft") == 1
    assert run.result["exit_code"] == 1
    assert "RuntimeError" in str(run.result["message"])
    log = (run.dir / "run.log").read_text(encoding="utf-8")
    assert "compute_metrics" in log or "_pipeline" in log  # the frames are logged
    assert "SECRETVALUE" not in run.written_text()


# --- archive and store ----------------------------------------------------------------


def test_archive_and_store(
    tmp_path: Path, run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    archive = tmp_path / "archive"
    env = {"SPOT_ARCHIVE_DIR": str(archive)}
    args = ("--wishes", str(DEMO_WISHES))
    assert run.build(capsys, *args, no_archive=False, env=env) == 0
    first = archive / "demo" / "2026" / "001"
    assert sorted(p.name for p in first.iterdir()) == [
        "manifest.json",
        "responses.csv",
        "wishes.yaml",
    ]
    manifest = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["wishes"] == {"file": "wishes.yaml"}
    assert (first / "responses.csv").read_bytes() == LARGE.read_bytes()
    assert (first / "wishes.yaml").read_bytes() == DEMO_WISHES.read_bytes()

    with open_store(run.store, create=False) as store:
        snapshot = store.load_snapshot("demo", "2026")
    assert snapshot.archive_path == "demo/2026/001"
    assert snapshot.questionnaire_version == "2026.2"
    assert snapshot.program_version == __version__
    assert len(snapshot.metrics) == 314

    # A second run for the same wave gets the next number; the snapshot points to it.
    assert run.build(capsys, *args, no_archive=False, env=env) == 0
    assert (archive / "demo" / "2026" / "002").is_dir()
    assert (archive / "demo" / "2026" / "001").is_dir()
    with open_store(run.store, create=False) as store:
        assert store.load_snapshot("demo", "2026").archive_path == "demo/2026/002"


def test_no_archive_leaves_the_archive_path_empty(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    with open_store(run.store, create=False) as store:
        assert store.load_snapshot("demo", "2026").archive_path is None


def test_school_name_option_and_default(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--draft") == 0
    assert "demo" in run.pdf_pages()[0]
    assert run.build(capsys, "--draft", "--school-name", "Platzhalter Schule X") == 0
    assert "Platzhalter Schule X" in run.pdf_pages()[0]


def test_run_log_has_counts_and_names_only(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.build(capsys, "--wishes", str(DEMO_WISHES)) == 0
    log = (run.dir / "run.log").read_text(encoding="utf-8")
    assert "rows=600" in log
    assert "ANGE1 yes answers=174" in log
    assert "file=wishes.yaml" in log
    assert str(run.out) not in log  # no local paths
    assert "Platzhalter-Beispiel" not in log  # no example text of the wishes file
