"""Report generation — HTML + PDF export of the current project's
ISA data + analysis results.

R counterpart: `modules/prepare_report_module.R` + `functions/report_generation.R`
which use rmarkdown to render `.Rmd` templates. We use Jinja2 + WeasyPrint
which fills the same niche: a parametrised template gets rendered against
project data, then the HTML is either downloaded directly or converted
to PDF.

Why not Quarto? It works for Python, but spinning up a Quarto subprocess
for every download is heavier than rendering a template in-process.
Jinja2 + WeasyPrint runs synchronously in the worker thread.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from dataclasses import fields, is_dataclass
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jinja2 import BaseLoader, Environment, select_autoescape

from . import food_web as food_web_mod
from . import network as net_analysis
from .data_structure import Project
from .kb_report import CATEGORY_LABELS, HEADINGS, RegionalContext, build_regional_context

if TYPE_CHECKING:
    from .r_kb import Snapshot

_log = logging.getLogger(__name__)

_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{{ project.metadata.name }} — SES Report</title>
  <style>
    @page { size: A4; margin: 18mm 16mm 18mm 16mm; }
    :root {
      --ocean-deep: #0f2744; --ocean-mid: #1a3a5c; --ocean-shallow: #2d5a7b;
      --ocean-surface: #4a90b8; --bio-cyan: #00d4aa; --kelp-green: #52b788;
      --foam: #f8fbfd; --mist: #e8f1f8; --slate: #3d5a73;
      --text: #0a1628; --muted: #506a80;
    }
    body {
      font-family: 'Source Serif 4', Georgia, serif;
      font-size: 11pt; line-height: 1.5; color: var(--text);
      margin: 0; background: white;
    }
    h1, h2, h3 { font-family: 'DM Sans', system-ui, sans-serif;
                 color: var(--ocean-deep); font-weight: 600;
                 letter-spacing: -0.01em; }
    h1 { font-size: 24pt; margin-bottom: 4pt; }
    h2 { font-size: 16pt; margin-top: 24pt;
         border-bottom: 1px solid var(--mist); padding-bottom: 4pt; }
    h3 { font-size: 13pt; margin-top: 16pt; color: var(--ocean-shallow); }
    h4 { font-size: 11.5pt; margin-top: 12pt; color: var(--ocean-shallow); }
    h5 { font-size: 10.5pt; margin-top: 10pt; color: var(--slate); }
    .meta { color: var(--muted); font-size: 10pt; margin-bottom: 16pt; }
    .summary {
      display: flex; gap: 12pt; margin: 12pt 0 18pt 0;
    }
    .stat {
      background: var(--mist); padding: 8pt 14pt; border-radius: 6pt;
      flex: 1;
    }
    .stat .num {
      display: block; font-family: 'DM Sans'; font-size: 18pt;
      font-weight: 600; color: var(--ocean-deep);
    }
    .stat .label {
      font-size: 9pt; color: var(--muted); text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    table {
      width: 100%; border-collapse: collapse;
      font-size: 10pt; margin: 8pt 0;
    }
    th {
      background: linear-gradient(135deg, var(--ocean-mid), var(--ocean-shallow));
      color: white; text-align: left; padding: 6pt 8pt;
      font-family: 'DM Sans', system-ui, sans-serif;
    }
    td { padding: 4pt 8pt; border-bottom: 1px solid var(--mist); }
    tr:nth-child(even) td { background: rgba(232, 241, 248, 0.4); }
    .pill {
      display: inline-block; padding: 1pt 8pt; border-radius: 12pt;
      font-size: 9pt; font-weight: 600; color: white;
    }
    .pill-reinforcing { background: var(--ocean-surface); }
    .pill-balancing { background: #dc131e; }
    footer {
      margin-top: 32pt; padding-top: 8pt;
      border-top: 1px solid var(--mist);
      font-size: 9pt; color: var(--muted); text-align: center;
    }
  </style>
</head>
<body>

<h1>{{ project.metadata.name }}</h1>
<p class="meta">
  SES Toolbox Report &nbsp;·&nbsp;
  Generated {{ generated_at }}
  {% if project.metadata.modified_at %}
    &nbsp;·&nbsp; Last modified {{ project.metadata.modified_at }}
  {% endif %}
</p>
{%- if regional %}

<h2>{{ regional.headings[0] }}</h2>
{% if regional.rc.site_description is not none %}
<h3>{{ regional.headings[1] }}</h3>
<p>{{ regional.rc.site_description }}</p>
{% endif %}
{% if regional.rc.top_elements %}
<h4>{{ regional.headings[2] }}</h4>
{% for cat, items in regional.rc.top_elements %}
<p><strong>{{ regional.labels.get(cat, cat) }}</strong></p>
<ul>
  {% for item in items %}<li>{{ item }}</li>
  {% endfor %}
</ul>
{% endfor %}
{% endif %}
{% if regional.rc.evidence %}
<h4>{{ regional.headings[3] }}</h4>
<table>
  <thead><tr><th>Connection</th><th>Rationale</th><th>References</th>
    <th>Temporal Lag</th><th>Reversibility</th></tr></thead>
  <tbody>
  {% for r in regional.rc.evidence %}
    <tr><td>{{ r.connection }}</td><td>{{ r.rationale }}</td><td>{{ r.references }}</td>
        <td>{{ r.temporal_lag }}</td><td>{{ r.reversibility }}</td></tr>
  {% endfor %}
  </tbody>
</table>
{% endif %}
{% if regional.rc.frameworks %}
<h4>{{ regional.headings[4] }}</h4>
<ul>
  {% for f in regional.rc.frameworks %}<li>{{ f }}</li>
  {% endfor %}
</ul>
{% endif %}
{% if regional.rc.country_groups %}
<h5>{{ regional.headings[5] }}</h5>
<ul>
  {% for code, grp in regional.rc.country_groups %}<li><strong>{{ code }}</strong>: {{ grp }}</li>
  {% endfor %}
</ul>
{% endif %}
{%- endif %}

<h2>Summary</h2>
<div class="summary">
  <div class="stat"><span class="num">{{ summary.elements }}</span>
    <span class="label">Elements</span></div>
  <div class="stat"><span class="num">{{ summary.connections }}</span>
    <span class="label">Connections</span></div>
  <div class="stat"><span class="num">{{ summary.loops }}</span>
    <span class="label">Feedback loops</span></div>
  <div class="stat"><span class="num">{{ summary.density }}</span>
    <span class="label">Density</span></div>
</div>

<h3>Element types</h3>
<table>
  <thead><tr><th>DAPSIWRM type</th><th style="text-align:right">Count</th></tr></thead>
  <tbody>
  {% for type, count in summary.types_by_count %}
    <tr><td>{{ type }}</td><td style="text-align:right">{{ count }}</td></tr>
  {% endfor %}
  </tbody>
</table>

{% if loops %}
<h2>Feedback loops</h2>
<p class="meta">{{ summary.reinforcing }} reinforcing, {{ summary.balancing }} balancing.</p>
<table>
  <thead><tr><th>ID</th><th>Type</th><th>Length</th><th>Path</th></tr></thead>
  <tbody>
  {% for cycle in loops[:20] %}
    <tr>
      <td>{{ cycle.id }}</td>
      <td><span class="pill pill-{{ cycle.type|lower }}">{{ cycle.type }}</span></td>
      <td>{{ cycle.length }}</td>
      <td style="font-size: 9pt;">{{ cycle.path }}</td>
    </tr>
  {% endfor %}
  </tbody>
</table>
{% if loops|length > 20 %}
<p class="meta">… and {{ loops|length - 20 }} more (truncated for the report).</p>
{% endif %}
{% endif %}

<h2>Top centrality</h2>
{% for metric, rows in top_centrality.items() %}
<h3>{{ metric|capitalize }}</h3>
<table>
  <thead><tr><th>Rank</th><th>Element</th><th>Type</th>
    <th style="text-align:right">Score</th></tr></thead>
  <tbody>
  {% for r in rows %}
    <tr><td>{{ r.rank }}</td><td>{{ r.label }}</td><td>{{ r.type }}</td>
        <td style="text-align:right">{{ '%.4f'|format(r.value) }}</td></tr>
  {% endfor %}
  </tbody>
</table>
{% endfor %}

<h2>Leverage points</h2>
<p class="meta">Composite score = standardised betweenness + eigenvector + PageRank.</p>
<table>
  <thead><tr><th>Rank</th><th>Element</th><th>Type</th>
    <th style="text-align:right">Score</th></tr></thead>
  <tbody>
  {% for r in leverage[:10] %}
    <tr><td>{{ r.rank }}</td><td>{{ r.label }}</td><td>{{ r.type }}</td>
        <td style="text-align:right">{{ '%.3f'|format(r.score) }}</td></tr>
  {% endfor %}
  </tbody>
</table>
{%- if food_web %}

<h2>Food web</h2>
<p class="meta">{{ food_web.definition }}</p>
{% if food_web.meaning %}<p class="meta">{{ food_web.meaning }}</p>
{% endif -%}
<table>
  <thead><tr>
  {% for h in food_web.headers %}
    <th{% if not loop.first and loop.index != 3 %} style="text-align:right"{% endif %}>{{ h }}</th>
  {% endfor %}
  </tr></thead>
  <tbody>
  {% for r in food_web.rows %}
    <tr><td>{{ r[0] }}</td><td style="text-align:right">{{ r[1] }}</td><td>{{ r[2] }}</td>
    {% for c in r[3:] %}<td style="text-align:right">{{ c }}</td>{% endfor %}</tr>
  {% endfor %}
  </tbody>
</table>
{% for n in food_web.notes %}<p class="meta">{{ n }}</p>{% endfor %}
{%- endif %}

<footer>
  MarineSABRES SES Toolbox &nbsp;·&nbsp; Horizon Europe Project
</footer>

</body>
</html>
"""


FOOD_WEB_DEFINITION = (
    "Trophic level: 1 for basal species, otherwise 1 + the strength-weighted mean "
    "level of their prey. K: Jordán's keystone index (bottom-up + top-down). "
    "Impact: expected number of other members reached by signed propagation."
)
FOOD_WEB_NON_LIVING_NOTE = " Non-living members are not counted."
FOOD_WEB_KS_MEANING = (
    "Keystoneness ranks members within this model only: its values are not comparable "
    "with Ecopath keystoneness, and the ranking mostly follows Impact, with biomass "
    "demoting the groups that hold most of the biomass."
)
_FW_COLS = ("food_web.col_element", "food_web.col_level", "food_web.col_role",
            "food_web.col_k", "food_web.col_k_bu", "food_web.col_k_td", "food_web.col_ti",
            "food_web.col_impact", "food_web.col_negative")
_FW_BIOMASS_COLS = ("food_web.col_biomass", "food_web.col_share", "food_web.col_ks")


@lru_cache(maxsize=1)
def _core_translations() -> dict[str, Any]:
    path = Path(__file__).parent / "translations" / "core.json"
    return json.loads(path.read_text(encoding="utf-8"))["translation"]


def _en(key: str) -> str:
    """English text of a translation key (the report has no translator)."""
    return _core_translations()[key]["en"]


def _fmt_biomass(b: float) -> str:
    """Plain positional notation, trailing zeros trimmed, for 1e-4 <= b < 1e15."""
    if b == 0:
        return "0"
    if not 1e-4 <= abs(b) < 1e15:
        return f"{b:g}"
    text = format(Decimal(repr(float(b))), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _food_web_context(isa) -> dict[str, Any] | None:
    summary = food_web_mod.food_web_summary(isa)
    if not summary["has_web"]:
        return None

    def num(v):
        return f"{v:.2f}"

    show_biomass = summary["show_biomass"]
    any_non_living = any(r["non_living"] for r in summary["rows"])

    def biomass_cells(r):
        b, p, ks = r["biomass"], r["biomass_share"], r["keystoneness"]
        return (
            "—" if b is None else _fmt_biomass(b),
            "—" if p is None else f"{p:.1%}",
            "—" if ks is None else num(ks),
        )

    rows = [
        (
            r["label"],
            "—" if r["trophic_level"] is None else num(r["trophic_level"]),
            _en(f"food_web.role_{r['role']}"),
            num(r["K"]), num(r["K_bu"]), num(r["K_td"]), num(r["TI3"]),
            num(r["impact"]), f"{r['negative_share'] * 100:.0f}%",
            *(biomass_cells(r) if show_biomass else ()),
        )
        for r in summary["rows"]
    ]
    return {
        "definition": FOOD_WEB_DEFINITION + (FOOD_WEB_NON_LIVING_NOTE if any_non_living else ""),
        "meaning": FOOD_WEB_KS_MEANING if show_biomass else None,
        "headers": [_en(k) for k in _FW_COLS + (_FW_BIOMASS_COLS if show_biomass else ())],
        "rows": rows,
        "notes": [_en(key).format(**params) for key, params in summary["notes"]],
    }


def _build_context(project: Project) -> dict[str, Any]:
    isa = project.isa_data

    # Summary stats
    elements_by_type: dict[str, int] = {}
    for el in isa.elements:
        elements_by_type[el.type] = elements_by_type.get(el.type, 0) + 1

    metrics = net_analysis.basic_metrics(isa)
    cycles = net_analysis.feedback_loops(isa)
    loops = net_analysis.classify_loops(cycles, isa)
    reinforcing = sum(1 for r in loops if r["type"] == "Reinforcing")
    balancing = len(loops) - reinforcing

    # Top centrality per metric (top-5)
    top_centrality = {
        m: net_analysis.top_n_by_metric(isa, m, n=5)
        for m in net_analysis.CENTRALITY_METRICS
    }

    # Leverage ranking
    lev_scores = net_analysis.leverage_scores(isa)
    by_id = {el.id: el for el in isa.elements}
    leverage_rows = sorted(lev_scores.items(), key=lambda kv: kv[1], reverse=True)
    leverage = [
        {
            "rank": rank,
            "id": nid,
            "label": (by_id[nid].label if nid in by_id else nid),
            "type":  (by_id[nid].type  if nid in by_id else ""),
            "score": value,
        }
        for rank, (nid, value) in enumerate(leverage_rows, start=1)
    ]

    return {
        "project": project,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "summary": {
            "elements": metrics["nodes"],
            "connections": metrics["edges"],
            "loops": len(loops),
            "density": f"{metrics['density']:.4f}",
            "types_by_count": sorted(elements_by_type.items(),
                                     key=lambda kv: kv[1], reverse=True),
            "reinforcing": reinforcing,
            "balancing": balancing,
        },
        "loops": loops,
        "top_centrality": top_centrality,
        "leverage": leverage,
        "food_web": _food_web_context(isa),
    }


def regional_context_for(project: Project, snapshot: Snapshot | None) -> RegionalContext | None:
    """The report's Regional Context, or None when there is nothing to print.

    The one gate for the section (renderers and ``report_export`` both call it):
    None without a snapshot (only a snapshot carries provenance; unlike the
    wizard there is no fallback to the vendored data), without a regional sea
    and ecosystem type, or when the content is empty. A failure while building
    it logs a warning and omits the section rather than failing the report.
    """
    if snapshot is None:
        return None
    md = project.metadata
    if not md.regional_sea or not md.ecosystem_type:
        return None
    try:
        labels = {el.id: el.label for el in project.isa_data.elements}
        edges = [(labels.get(c.source, c.source), labels.get(c.target, c.target))
                 for c in project.isa_data.connections]
        return build_regional_context(snapshot.kb(), snapshot.governance(),
                                      md.regional_sea, md.ecosystem_type, edges)
    except Exception:
        _log.warning("Regional Context could not be generated; omitting it", exc_info=True)
        return None


def render_html(project: Project, *, snapshot: Snapshot | None = None,
                include_regional_context: bool = False) -> str:
    """Render the report as a self-contained HTML string."""
    env = Environment(loader=BaseLoader(), autoescape=select_autoescape(["html"]))
    template = env.from_string(_TEMPLATE)
    ctx = _build_context(project)
    rc = regional_context_for(project, snapshot) if include_regional_context else None
    ctx["regional"] = (
        {"rc": rc, "headings": HEADINGS, "labels": CATEGORY_LABELS} if rc is not None else None
    )
    return template.render(**ctx)


def render_pdf(project: Project, *, snapshot: Snapshot | None = None,
               include_regional_context: bool = False) -> bytes:
    """Render the report as PDF bytes (WeasyPrint underneath).

    PDF export is optional: WeasyPrint pulls native system libraries
    (cairo, pango, gdk-pixbuf), so it ships in the ``pdf`` extra rather
    than the core dependencies. HTML and Word export work without it.
    """
    try:
        from weasyprint import HTML
    except (ImportError, OSError) as e:
        raise RuntimeError(
            "PDF export requires WeasyPrint and its native libraries (Cairo, Pango). "
            "Install it with: pip install sespy[pdf]. "
            "HTML and Word export work without it."
        ) from e

    html = render_html(project, snapshot=snapshot,
                       include_regional_context=include_regional_context)
    return HTML(string=html).write_pdf()


# Everything outside XML 1.0's Char production; lxml refuses such text.
_XML_INVALID = re.compile("[^\\t\\n\\r\\x20-\\ud7ff\\ue000-\\ufffd\\U00010000-\\U0010ffff]")


def _xml_safe(value: Any) -> Any:
    """`value` with XML-invalid characters in its strings replaced by a space,
    through dataclasses, lists, tuples and dict values. The input is left as
    it is."""
    if isinstance(value, str):
        return _XML_INVALID.sub(" ", value)
    if isinstance(value, list):
        return [_xml_safe(v) for v in value]
    if type(value) is tuple:
        return tuple(_xml_safe(v) for v in value)
    if isinstance(value, dict):
        return {k: _xml_safe(v) for k, v in value.items()}
    if is_dataclass(value) and not isinstance(value, type):
        out = copy.copy(value)
        for f in fields(value):         # object.__setattr__: some are frozen
            object.__setattr__(out, f.name, _xml_safe(getattr(value, f.name)))
        return out
    return value


def _docx_regional_context(doc, rc: RegionalContext) -> None:
    """R's levels 1-4 shifted to Word Heading 2-5, like the HTML section."""
    h = HEADINGS
    doc.add_heading(h[0], level=2)
    if rc.site_description is not None:
        doc.add_heading(h[1], level=3)
        doc.add_paragraph(rc.site_description)
    if rc.top_elements:
        doc.add_heading(h[2], level=4)
        for cat, items in rc.top_elements:
            doc.add_paragraph().add_run(CATEGORY_LABELS.get(cat, cat)).bold = True
            for item in items:
                doc.add_paragraph(item, style="List Bullet")
    if rc.evidence:
        doc.add_heading(h[3], level=4)
        table = doc.add_table(rows=1, cols=5)
        table.style = "Light Grid Accent 1"
        for cell, text in zip(table.rows[0].cells, (
                "Connection", "Rationale", "References", "Temporal Lag", "Reversibility")):
            cell.text = text
        for r in rc.evidence:
            cells = table.add_row().cells
            for cell, text in zip(cells, (r.connection, r.rationale, r.references,
                                          r.temporal_lag, r.reversibility)):
                cell.text = text
    if rc.frameworks:
        doc.add_heading(h[4], level=4)
        for f in rc.frameworks:
            doc.add_paragraph(f, style="List Bullet")
    if rc.country_groups:
        doc.add_heading(h[5], level=5)
        for code, grp in rc.country_groups:
            para = doc.add_paragraph(style="List Bullet")
            para.add_run(code).bold = True
            para.add_run(f": {grp}")


def render_docx(project: Project, *, snapshot: Snapshot | None = None,
                include_regional_context: bool = False) -> bytes:
    """Render the report as a Word .docx, returned as bytes ready for
    `@render.download` to stream. Uses `python-docx` — same content as
    the HTML/PDF, restructured into native Word elements (heading styles,
    tables) so the file edits cleanly in Word.

    R counterpart: the `officer` + `flextable` pipeline used in
    `functions/export_functions.R`. python-docx covers ~90% of officer's
    surface; the remaining 10% (advanced styling) we don't currently need.
    """
    from io import BytesIO

    from docx import Document
    from docx.shared import Pt, RGBColor

    # Analysis first, on the stored ids; only the text shown is cleaned.
    ctx = _xml_safe(_build_context(project))
    rc = regional_context_for(project, snapshot) if include_regional_context else None
    project = _xml_safe(project)
    summary = ctx["summary"]
    doc = Document()

    # ---- Title + meta -----------------------------------------------------
    title = doc.add_heading(project.metadata.name, level=0)
    title.style.font.size = Pt(22)
    meta = doc.add_paragraph()
    meta.add_run(
        f"SES Toolbox Report  ·  Generated {ctx['generated_at']}"
    ).italic = True
    if project.metadata.modified_at:
        meta.add_run(f"  ·  Last modified {project.metadata.modified_at}").italic = True

    # ---- Regional Context (K1) -------------------------------------------
    if rc is not None:
        _docx_regional_context(doc, _xml_safe(rc))

    # ---- Summary ----------------------------------------------------------
    doc.add_heading("Summary", level=1)
    bullet_lines = [
        f"Elements:    {summary['elements']}",
        f"Connections: {summary['connections']}",
        f"Feedback loops: {summary['loops']}  "
        f"({summary['reinforcing']} reinforcing, {summary['balancing']} balancing)",
        f"Density:     {summary['density']}",
    ]
    for line in bullet_lines:
        doc.add_paragraph(line, style="List Bullet")

    # ---- Element types breakdown -----------------------------------------
    doc.add_heading("Element types", level=2)
    type_table = doc.add_table(rows=1, cols=2)
    type_table.style = "Light Grid Accent 1"
    hdr = type_table.rows[0].cells
    hdr[0].text, hdr[1].text = "DAPSIWRM type", "Count"
    for type_name, count in summary["types_by_count"]:
        row = type_table.add_row().cells
        row[0].text = type_name
        row[1].text = str(count)

    # ---- Feedback loops ---------------------------------------------------
    if ctx["loops"]:
        doc.add_heading("Feedback loops", level=1)
        loops_table = doc.add_table(rows=1, cols=4)
        loops_table.style = "Light Grid Accent 1"
        hdr = loops_table.rows[0].cells
        hdr[0].text, hdr[1].text = "ID", "Type"
        hdr[2].text, hdr[3].text = "Length", "Path"
        for cycle in ctx["loops"][:20]:
            row = loops_table.add_row().cells
            row[0].text = cycle["id"]
            row[1].text = cycle["type"]
            row[2].text = str(cycle["length"])
            row[3].text = cycle["path"]
        if len(ctx["loops"]) > 20:
            doc.add_paragraph().add_run(
                f"… and {len(ctx['loops']) - 20} more (truncated)."
            ).italic = True

    # ---- Top centrality ---------------------------------------------------
    doc.add_heading("Top centrality", level=1)
    for metric, rows in ctx["top_centrality"].items():
        doc.add_heading(metric.title(), level=2)
        ct = doc.add_table(rows=1, cols=4)
        ct.style = "Light Grid Accent 1"
        hdr = ct.rows[0].cells
        hdr[0].text, hdr[1].text = "Rank", "Element"
        hdr[2].text, hdr[3].text = "Type", "Score"
        for r in rows:
            row = ct.add_row().cells
            row[0].text = str(r["rank"])
            row[1].text = r["label"]
            row[2].text = r["type"]
            row[3].text = f"{r['value']:.4f}"

    # ---- Leverage ---------------------------------------------------------
    doc.add_heading("Leverage points", level=1)
    doc.add_paragraph().add_run(
        "Composite score = standardised betweenness + eigenvector + PageRank."
    ).italic = True
    lev_table = doc.add_table(rows=1, cols=4)
    lev_table.style = "Light Grid Accent 1"
    hdr = lev_table.rows[0].cells
    hdr[0].text, hdr[1].text = "Rank", "Element"
    hdr[2].text, hdr[3].text = "Type", "Score"
    for r in ctx["leverage"][:10]:
        row = lev_table.add_row().cells
        row[0].text = str(r["rank"])
        row[1].text = r["label"]
        row[2].text = r["type"]
        row[3].text = f"{r['score']:.3f}"

    # ---- Food web ---------------------------------------------------------
    fw = ctx["food_web"]
    if fw is not None:
        doc.add_heading("Food web", level=1)
        doc.add_paragraph().add_run(fw["definition"]).italic = True
        if fw["meaning"]:
            doc.add_paragraph().add_run(fw["meaning"]).italic = True
        fw_table = doc.add_table(rows=1, cols=len(fw["headers"]))
        fw_table.style = "Light Grid Accent 1"
        for cell, text in zip(fw_table.rows[0].cells, fw["headers"]):
            cell.text = text
        for r in fw["rows"]:
            for cell, text in zip(fw_table.add_row().cells, r):
                cell.text = text
        for note in fw["notes"]:
            doc.add_paragraph(note)

    # ---- Footer-ish line --------------------------------------------------
    doc.add_paragraph()
    footer = doc.add_paragraph(
        "MarineSABRES SES Toolbox  ·  Horizon Europe Project"
    )
    footer.runs[0].italic = True
    footer.runs[0].font.color.rgb = RGBColor(0x80, 0x80, 0x80)

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
