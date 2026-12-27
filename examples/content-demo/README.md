# Demo content pack

A public content pack with **placeholders only**: a fictitious school (`demo`), invented
services, artificial reference numbers and no cover photo. It is used by tests, CI and
anyone trying the project. Real texts, labels, reference values and photos live in the
private content pack and never in this repository.

| File | Loader | Content |
|---|---|---|
| `pack.yaml` | `contentpack.load_pack_config` | SPOT contact, logo file in `assets/`, pack version, `settings` (`min_group_size`, `decimal_separator`, `thousands_separator`) |
| `labels.yaml` | `contentpack.load_labels` | answer, item and group labels, wishes categories, share bands (the keys of rule D); the section `REPORT` (read by `present.context.load_report_text`) holds the words of the cover, the layout (running header and footer, table of contents), the draft marker and the titles of chapters, subsections and appendices; the other sections (`MONTHS`, `NUMBER_WORDS`, `JOIN`, `SENTENCES`, ... listed in `present/macro_context.py`) are read by the report macros |
| `references.yaml` | `contentpack.load_references` | reference numbers, rows of table A1, bibliography |
| `reports/initial/<key>.html`, `reports/initial/appendix_<key>.html` | | one placeholder template per chapter (1 to 9) and appendix (A to F) of `reports/initial.py`; headings come from `templates/macros/headings.html`, a few macros are called to exercise the wiring |
| `schools/demo.yaml` | `contentpack.load_school_config` | school configuration with the wave `2026` |
| `cantons/demo-canton.yaml` | `contentpack.load_canton_config` | printed name (optional) and specialist services of the canton |
| `wishes.yaml` | `ingest.load_wishes` | wishes file; in a real run it is part of the input bundle and named in the manifest (`"wishes": {"file": "wishes.yaml"}`) |
| `assets/logo.svg` | | placeholder logo |

The schema of each file is described in the docstring of its loader module in
`src/spot_report/contentpack/` (the wishes file in `src/spot_report/ingest/wishes.py`).
Notes for writing the files:

- YAML reads unquoted `yes`, `no`, `on`, `off` and numbers as non-strings. Quote codes and
  wave labels that look like them (`"0"`, `"2026"`, `"2026.2"`).
- `schools/<school_id>.yaml` is found by the school id of the manifest. Its `waves` has one
  entry per wave label with `enrolment` for `Gym1` to `Gym4` and `fieldwork_description`.
- The school's `specialist_services` is optional. It has a `mode`: `replace` shows only the
  school's services, `extend` shows the canton's services followed by the school's. Without
  it the canton's list is used.
- `cover_photo` is optional and names a file in `schools/<school_id>/`. Without it, or when
  the file is missing, the report uses cover variant A (no photo).
- A missing school file or wave entry stops `build` with exit code 3.
- The wishes file never contains original answers, only paraphrased examples.
