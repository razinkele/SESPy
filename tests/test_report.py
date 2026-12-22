"""Unit tests for the HTML/PDF report renderer."""
from __future__ import annotations

from pathlib import Path

import pytest

from sespy import data_structure as ds
from sespy.report import render_html, render_pdf

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_ses.json"


@pytest.fixture(scope="module")
def project() -> ds.Project:
    return ds.Project.from_isa(ds.load_sample(SAMPLE), name="Sample SES")


def test_render_html_returns_full_document(project):
    html = render_html(project)
    assert html.startswith("<!DOCTYPE html>")
    assert html.rstrip().endswith("</html>")
    # Project name + a known sample element show up in the report
    assert "Sample SES" in html
    assert "Tourism demand" in html


def test_render_html_includes_summary_counts(project):
    html = render_html(project)
    assert ">17<" in html  # element count
    assert ">20<" in html  # connection count


def test_render_html_includes_loop_classifications(project):
    html = render_html(project)
    # Pills carry the type as their text content; HTML-encoded
    assert "Reinforcing" in html or "reinforcing" in html


def test_render_html_includes_centrality_metrics(project):
    html = render_html(project)
    # Each of the 7 metrics gets its own h3 section
    for metric in ("Degree", "Betweenness", "Closeness", "Eigenvector", "Pagerank"):
        assert metric in html


def test_render_html_includes_leverage_section(project):
    html = render_html(project)
    assert "Leverage points" in html
    assert "Composite score" in html


def test_render_pdf_returns_pdf_bytes(project):
    """PDF round-trip — slow, but cheap insurance against template
    breaking weasyprint's CSS parser. PDF export is an optional feature
    (the `pdf` extra / WeasyPrint + native libs), so skip when it's
    absent rather than fail a core-only install."""
    pytest.importorskip("weasyprint")
    pdf = render_pdf(project)
    assert isinstance(pdf, bytes)
    assert len(pdf) > 5000  # a non-empty PDF is at least a few KB
    assert pdf.startswith(b"%PDF-")


def test_render_docx_returns_valid_docx(project):
    """Word .docx files are zip archives with PK header. Round-trip
    through python-docx to confirm the saved bytes are openable."""
    from io import BytesIO

    from docx import Document  # type: ignore

    from sespy.report import render_docx

    payload = render_docx(project)
    assert isinstance(payload, bytes)
    assert len(payload) > 5000
    # PK is the zip-file magic — .docx files are zip-packaged XML
    assert payload[:2] == b"PK"

    # Round-trip: reopen the bytes and check we can read text from it
    doc = Document(BytesIO(payload))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "SES Toolbox Report" in text
    # Sample element label should appear somewhere (in a table cell)
    full_text = text + "\n".join(
        cell.text
        for table in doc.tables
        for row in table.rows
        for cell in row.cells
    )
    assert "Tourism demand" in full_text


# ---- Food web section ------------------------------------------------------
FIXTURES = Path(__file__).resolve().parent / "fixtures"
FW_DEF = (
    "Trophic level: 1 for basal species, otherwise 1 + the strength-weighted mean "
    "level of their prey. K: Jordán's keystone index (bottom-up + top-down). "
    "Impact: expected number of other members reached by signed propagation."
)


def _pin_clock(monkeypatch):
    from datetime import datetime

    import sespy.report as rep

    class _FD:
        @staticmethod
        def now():
            return datetime(2026, 1, 2, 3, 4)

    monkeypatch.setattr(rep, "datetime", _FD)
    # cycle enumeration starts each loop at a hash-order-dependent node: canonicalise
    orig = rep.net_analysis.feedback_loops

    def canon(isa, *a, **k):
        out = []
        for c in orig(isa, *a, **k):
            i = c.index(min(c))
            out.append(c[i:] + c[:i])
        return sorted(out)

    monkeypatch.setattr(rep.net_analysis, "feedback_loops", canon)


def _web_project():
    from sespy.data_structure import Connection, Element, IsaData
    from sespy.food_web import MPF

    ids = ["P", "Z", "F", "S"]
    elements = [Element(id=i, label=f"Lbl{i}", type=MPF, food_web=True) for i in ids]
    conns = [Connection(source=p, target=q, strength="medium", feeding="target_eats_source")
             for p, q in [("P", "Z"), ("Z", "F"), ("P", "F"), ("F", "S")]]
    return ds.Project.from_isa(IsaData(elements=elements, connections=conns), name="Web")


def test_food_web_section_in_html():
    html = render_html(_web_project())
    assert "<h2>Food web</h2>" in html
    import html as htmllib

    assert FW_DEF in htmllib.unescape(html)
    for i in ["P", "Z", "F", "S"]:
        assert f"<td>Lbl{i}</td>" in html
    assert "Keystone index K" in html
    assert "Basal (no prey marked)" in html
    assert html.index("Leverage points") < html.index("<h2>Food web</h2>")


def test_food_web_section_in_docx():
    from io import BytesIO

    from docx import Document  # type: ignore

    from sespy.report import render_docx

    doc = Document(BytesIO(render_docx(_web_project())))
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    assert "Food web" in heads
    cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
    assert "LblS" in cells
    assert "3.50" in cells
    definition = next(p for p in doc.paragraphs if p.text == FW_DEF)
    assert definition.runs[0].italic is True

    from sespy.data_structure import Connection
    from sespy.report import _en

    pr = _web_project()
    pr.isa_data.connections.append(
        Connection(source="S", target="P", strength="medium", feeding="target_eats_source"))
    cyc = Document(BytesIO(render_docx(pr)))
    note = _en("food_web.note_cycles").format(n=1)
    assert note in [p.text for p in cyc.paragraphs]


def test_no_section_without_marks(project, monkeypatch):
    _pin_clock(monkeypatch)
    pr = ds.Project.from_isa(ds.load_sample(SAMPLE), name="Sample SES")
    pr.metadata.modified_at = "2026-11-13T21:25:45+00:00"
    html = render_html(pr)
    golden = (FIXTURES / "report_unmarked_1_21_1.html").read_bytes()
    # autocrlf checkouts rewrite the fixture's line endings; the content is what is pinned
    assert html.encode("utf-8") == golden.replace(b"\r\n", b"\n")
    assert "Food web" not in html


def test_food_web_report_without_biomass_is_byte_identical_to_1_23_1(monkeypatch):
    """Golden rendered by the 1.23.1 code (59ebf09) for the same model."""
    _pin_clock(monkeypatch)
    pr = _web_project()
    pr.metadata.modified_at = "2026-11-13T21:25:45+00:00"
    pr.metadata.created_at = "2026-11-13T21:25:45+00:00"
    golden = (FIXTURES / "report_food_web_1_23_1.html").read_bytes()
    assert render_html(pr).encode("utf-8") == golden.replace(b"\r\n", b"\n")


def test_biomass_cell_format():
    from sespy.report import _fmt_biomass

    cases = {1234567: "1234567", 1500000.0: "1500000", 0.25: "0.25", 10.0: "10", 0.0: "0",
             0.0001: "0.0001", 123456789012345.0: "123456789012345", 0.1234567: "0.1234567"}
    for b, want in cases.items():
        assert _fmt_biomass(b) == want
    assert "e" in _fmt_biomass(1e15) and "e" in _fmt_biomass(1e-5)


def test_definition_notes_non_living_only_when_marked():
    import html as htmllib

    note = " Non-living members are not counted."
    assert note not in htmllib.unescape(render_html(_web_project()))
    pr = _web_project()
    pr.isa_data.elements[0].non_living = True
    assert FW_DEF + note in htmllib.unescape(render_html(pr))


def _fw_unbiased_context():
    from sespy.report import _food_web_context

    return _food_web_context(_web_project().isa_data)


def test_report_food_web_without_biomass_unchanged():
    from sespy.report import _FW_COLS, _en

    ctx = _fw_unbiased_context()
    assert ctx["headers"] == [_en(k) for k in _FW_COLS]
    assert len(ctx["headers"]) == 9
    assert ctx["meaning"] is None
    assert all(len(r) == 9 for r in ctx["rows"])
    from sespy.report import FOOD_WEB_KS_MEANING

    assert FOOD_WEB_KS_MEANING not in render_html(_web_project())


def _biomass_project():
    pr = _web_project()
    for el, b in zip(pr.isa_data.elements, [10.0, 5.0, 1.0, None]):
        el.biomass = b
    return pr


def test_report_food_web_biomass_columns_and_notes():
    import html as htmllib
    from io import BytesIO

    from docx import Document  # type: ignore

    from sespy.food_web import food_web_summary
    from sespy.report import FOOD_WEB_KS_MEANING, _en, _food_web_context, render_docx

    pr = _biomass_project()
    ctx = _food_web_context(pr.isa_data)
    assert len(ctx["headers"]) == 12
    assert ctx["headers"][-3:] == [_en("food_web.col_biomass"), _en("food_web.col_share"),
                                   _en("food_web.col_ks")]
    assert ctx["meaning"] == FOOD_WEB_KS_MEANING
    summ = {r["label"]: r for r in food_web_summary(pr.isa_data)["rows"]}
    for row in ctx["rows"]:
        s = summ[row[0]]
        b, p, ks = s["biomass"], s["biomass_share"], s["keystoneness"]
        assert row[9:] == ("—" if b is None else f"{b:g}",
                           "—" if p is None else f"{p:.1%}",
                           "—" if ks is None else f"{ks:.2f}")
    assert ctx["rows"][0][9:][0] == "10"
    assert ctx["rows"][-1][9:] == ("—", "—", "—")
    assert _en("food_web.note_ks_definition") in ctx["notes"]
    assert any("No biomass for: LblS" in n for n in ctx["notes"])
    assert FOOD_WEB_KS_MEANING in htmllib.unescape(render_html(pr))

    doc = Document(BytesIO(render_docx(pr)))
    table = next(t for t in doc.tables if len(t.columns) == 12)
    assert table.rows[0].cells[-1].text == _en("food_web.col_ks")
    para = next(p for p in doc.paragraphs if p.text == FOOD_WEB_KS_MEANING)
    assert para.runs[0].italic is True


def test_render_docx_notes_are_italic(project):
    from io import BytesIO

    from docx import Document

    from sespy.report import render_docx

    doc = Document(BytesIO(render_docx(project)))
    note = next(p for p in doc.paragraphs if p.text.startswith("Composite score"))
    assert [r.italic for r in note.runs] == [True]


def test_render_docx_survives_control_characters(project):
    """Text pasted from Excel or Word can carry characters XML 1.0 forbids
    (a vertical tab, for one); they must not cost the user the report."""
    import copy
    from io import BytesIO

    from docx import Document

    from sespy.report import render_docx

    dirty = copy.deepcopy(project)
    dirty.metadata.name = "Name\x0bone\x00"
    for el in dirty.isa_data.elements:
        el.label = f"{el.label}\x0bpasted\ufffe"
    before = copy.deepcopy(dirty)
    doc = Document(BytesIO(render_docx(dirty)))
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    assert any("pasted" in c for c in cells)
    assert dirty == before            # the caller's project is not touched


def test_render_docx_keeps_ids_that_differ_only_by_a_control_character():
    """Cleaning happens after the analysis, so such ids stay two elements."""
    from io import BytesIO

    from docx import Document

    from sespy.report import render_docx

    web = ds.Project(metadata=ds.ProjectMetadata(name="p"), isa_data=ds.IsaData(elements=[
        ds.Element("A\x0b", "first", "Drivers"), ds.Element("A ", "second", "Drivers")], connections=[]))
    doc = Document(BytesIO(render_docx(web)))
    assert "Elements:    2" in [p.text for p in doc.paragraphs]
    cells = {c.text for t in doc.tables for row in t.rows for c in row.cells}
    assert {"first", "second"} <= cells
