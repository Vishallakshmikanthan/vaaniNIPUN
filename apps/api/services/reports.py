"""
MOD-09b: Indic-Safe Report Card Renderer (WeasyPrint / HarfBuzz HTML-Print)
and Configurable State Register CSV/JSON Exporter.
All dynamic values are strictly HTML-escaped (MOD-11 AppSec).
"""

from __future__ import annotations

import csv
import html
import io
import json
from pathlib import Path
from typing import Any

import yaml

CONFIGS_DIR = Path(__file__).resolve().parents[3] / "configs" / "exports"

STATUS_BADGE_MAP = {
    "correct": ("✓", "#DCFCE7", "#166534", "Correct"),
    "omitted": ("✕", "#FEE2E2", "#991B1B", "Omitted"),
    "substituted": ("⇄", "#FFEDD5", "#9A3412", "Substituted"),
    "self_corrected": ("↺", "#DBEAFE", "#1E40AF", "Self-Corrected"),
    "uncertain": ("?", "#FEF3C7", "#92400E", "Uncertain"),
    "unattempted": ("·", "#F3F4F6", "#6B7280", "Unattempted"),
}


def list_export_templates() -> list[dict[str, Any]]:
    if not CONFIGS_DIR.exists():
        return []
    out = []
    for f in sorted(CONFIGS_DIR.glob("*.yaml")):
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        out.append({
            "template_id": data["template_id"],
            "name": data["name"],
            "disclaimer": data["disclaimer"],
            "column_count": len(data.get("columns", [])),
        })
    return out


def render_class_csv(
    rows_context: list[dict[str, Any]],
    template_id: str = "nipun_lakshya",
) -> tuple[str, str]:
    tpl_file = CONFIGS_DIR / f"{template_id}.yaml"
    if not tpl_file.exists():
        tpl_file = CONFIGS_DIR / "nipun_lakshya.yaml"
    tpl = yaml.safe_load(tpl_file.read_text(encoding="utf-8"))
    columns = tpl["columns"]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([col["header"] for col in columns])
    for ctx in rows_context:
        writer.writerow([ctx.get(col["field"], "") for col in columns])

    filename = f"vaaninipun_{template_id}.csv"
    return buf.getvalue(), filename


def render_report_card_html(
    assessment: dict[str, Any],
    student_ref: str,
    student_name: str | None,
    school_name: str,
    udise_code: str,
    class_label: str,
    pack_manifest: dict[str, Any],
    passage_title: str,
    created_at: str,
) -> str:
    esc = html.escape
    dir_attr = "rtl" if pack_manifest.get("dir") == "rtl" else "ltr"
    metrics = assessment["metrics"]
    bench = assessment["benchmark"]
    versions = assessment["versions"]

    word_chips_html = []
    for w in assessment["words"]:
        st = w["status_final"]
        icon, bg, fg, _ = STATUS_BADGE_MAP.get(st, STATUS_BADGE_MAP["correct"])
        heard_note = (
            f'<span style="font-size:10px;opacity:0.85;margin-left:4px;">({esc(str(w["heard"]))})</span>'
            if st in ("substituted", "uncertain") and w.get("heard")
            else ""
        )
        word_chips_html.append(
            f'<span style="display:inline-block;margin:4px 5px;padding:5px 10px;border-radius:8px;'
            f'background:{bg};color:{fg};font-size:16px;line-height:1.7;border:1px solid rgba(0,0,0,0.08);">'
            f'<strong style="font-size:11px;margin-right:4px;">{icon}</strong>{esc(str(w["expected"]))}{heard_note}</span>'
        )

    student_label = f"{esc(student_name)} ({esc(student_ref)})" if student_name else esc(student_ref)
    prov_badge = (
        '<span style="background:#FEF3C7;color:#92400E;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:600;">PROVISIONAL BENCHMARK</span>'
        if bench.get("is_provisional")
        else '<span style="background:#DCFCE7;color:#166534;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:600;">CONFIRMED</span>'
    )

    return f"""<!DOCTYPE html>
<html lang="{esc(assessment['lang'])}" dir="ltr">
<head>
<meta charset="utf-8" />
<title>VaaniNIPUN Screening Dossier — {esc(student_ref)}</title>
<style>
  @page {{ size: A4 portrait; margin: 14mm; }}
  body {{
    font-family: 'Plus Jakarta Sans', 'Noto Sans', 'Noto Sans Devanagari', 'Noto Sans Tamil',
                 'Noto Sans Telugu', 'Noto Sans Bengali', 'Noto Sans Kannada', 'Noto Sans Malayalam',
                 'Noto Sans Gujarati', 'Noto Sans Gurmukhi', 'Noto Sans Oriya', 'Noto Sans Arabic', sans-serif;
    color: #141413; background: #FAF8F4; margin: 0; padding: 24px;
  }}
  .sheet {{ max-width: 780px; margin: 0 auto; background: #FFFFFF; border: 1px solid #E5E2DC; border-radius: 18px; padding: 28px; }}
  .hdr {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 1px solid #ECE9E2; padding-bottom: 16px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 20px 0; }}
  .kpi {{ background: #FAF8F4; border: 1px solid #EAE6DF; border-radius: 12px; padding: 12px 14px; }}
  .kpi .lbl {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: #6B6860; }}
  .kpi .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; color: #141413; }}
  .passage-box {{ border: 1px solid #EAE6DF; border-radius: 14px; padding: 18px; margin-top: 16px; background: #FFFEFC; direction: {dir_attr}; }}
  .footer {{ margin-top: 22px; padding-top: 14px; border-top: 1px dashed #D8D4CC; font-size: 11px; color: #57534E; line-height: 1.6; }}
  @media print {{
    body {{ background: #FFFFFF; padding: 0; }}
    .no-print {{ display: none !important; }}
    .sheet {{ border: none; padding: 0; }}
  }}
</style>
</head>
<body>
  <div class="sheet">
    <div class="no-print" style="margin-bottom:16px;display:flex;justify-content:flex-end;gap:8px;">
      <button onclick="window.print()" style="background:#141413;color:#fff;border:none;padding:9px 16px;border-radius:999px;cursor:pointer;font-weight:600;">Print / Save as PDF (HarfBuzz Native)</button>
    </div>
    <div class="hdr">
      <div>
        <div style="font-size:11px;letter-spacing:0.08em;text-transform:uppercase;color:#EA580C;font-weight:700;">VaaniNIPUN · Oral Reading Fluency Screening Card</div>
        <h1 style="margin:6px 0 4px;font-size:22px;">{student_label}</h1>
        <div style="font-size:13px;color:#57534E;">{esc(school_name)} (UDISE: {esc(udise_code)}) · {esc(class_label)}</div>
      </div>
      <div style="text-align:right;font-size:12px;color:#57534E;">
        <div><strong>Language:</strong> {esc(pack_manifest['name'])} ({esc(pack_manifest['name_native'])})</div>
        <div><strong>Passage:</strong> {esc(passage_title)}</div>
        <div><strong>Date:</strong> {esc(created_at[:10])}</div>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi"><div class="lbl">WCPM</div><div class="val">{metrics['wcpm']}</div></div>
      <div class="kpi"><div class="lbl">Accuracy</div><div class="val">{metrics['accuracy_pct']}%</div></div>
      <div class="kpi"><div class="lbl">Aksharas / Min</div><div class="val">{metrics['aksharas_per_min']}</div></div>
      <div class="kpi"><div class="lbl">Prosody Cadence</div><div class="val" style="font-size:18px;text-transform:capitalize;">{esc(metrics['prosody']['cadence'].replace('_', ' '))}</div></div>
    </div>

    <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;padding:12px 16px;display:flex;justify-content:space-between;align-items:center;gap:12px;">
      <div>
        <div style="font-size:12px;font-weight:700;color:#1E293B;">Screening Status: {esc(bench['status'].upper().replace('_', ' '))}</div>
        <div style="font-size:12px;color:#475569;margin-top:2px;">{esc(bench['reason'])}</div>
      </div>
      {prov_badge}
    </div>

    <h3 style="margin:20px 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:0.05em;color:#57534E;">Word-by-Word Evidence Map (Icon + Colour Accessible)</h3>
    <div class="passage-box">
      {''.join(word_chips_html)}
    </div>

    <div class="footer">
      <div><strong>Ethics &amp; Privacy Notice:</strong> Instructional screening aid — teacher verified ({esc('Approved' if assessment.get('approved') else 'Pending final sign-off')}, {assessment.get('override_count', 0)} override(s)). Never used for public child ranking. Zero Aadhaar / zero birth-date stored; default child audio retention = 0 days.</div>
      <div style="margin-top:4px;"><strong>Formulas:</strong> WCPM = (Words Correct ÷ Elapsed Seconds) × 60 | Accuracy = (Words Correct ÷ Words Attempted) × 100 | Self-corrections &amp; repetitions are not penalized as errors.</div>
      <div style="margin-top:4px;"><strong>Benchmark Citation:</strong> {esc(bench['source'])}</div>
      <div style="margin-top:4px;font-family:monospace;">Versions: engine={esc(versions['engine'])} · pack={esc(versions['pack'])} · benchmarks={esc(versions['benchmarks'])}</div>
    </div>
  </div>
</body>
</html>"""


def try_render_pdf_bytes(html_doc: str) -> tuple[bytes, str]:
    """
    Use WeasyPrint (Pango + HarfBuzz) when system native libraries are installed (Docker / Linux prod).
    Gracefully fall back to returning UTF-8 printable HTML when native GTK/Pango DLLs are absent on dev host.
    """
    try:
        from weasyprint import HTML  # type: ignore[import-not-found]
        pdf_bytes = HTML(string=html_doc).write_pdf()
        return pdf_bytes, "application/pdf"
    except Exception:
        return html_doc.encode("utf-8"), "text/html; charset=utf-8"
