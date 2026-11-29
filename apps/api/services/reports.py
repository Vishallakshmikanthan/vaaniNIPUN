"""
MOD-09: Disaggregated HPC Reading Observation Renderer (WeasyPrint / HarfBuzz HTML-Print),
Local-Language Parent PTM Slip (Abhibhavak Baithak [S3:p76]), open `reading_observation.v1` JSON,
and Honest Draft-Mapping CSV Exporter.
All dynamic values are strictly HTML-escaped (MOD-11 AppSec).
"""

from __future__ import annotations

import csv
import html
import io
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

SBA_LEVEL_LABELS = {
    "level_1": "Level I — Trying with teacher's support [S1:p137]",
    "level_2": "Level II — Achieves with teacher's support [S1:p137]",
    "level_3": "Level III — Achieves independently [S1:p137]",
    "level_4": "Level IV — Achieves & supports peers [S1:p137]",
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
    template_id: str = "vaaninipun_observation_v1",
) -> tuple[str, str]:
    tpl_file = CONFIGS_DIR / f"{template_id}.yaml"
    if not tpl_file.exists():
        tpl_file = CONFIGS_DIR / "vaaninipun_observation_v1.yaml"
    tpl = yaml.safe_load(tpl_file.read_text(encoding="utf-8"))
    columns = tpl["columns"]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([col["header"] for col in columns])
    for ctx in rows_context:
        writer.writerow([ctx.get(col["field"], "") for col in columns])

    filename = f"vaaninipun_{template_id}_draft.csv"
    return buf.getvalue(), filename


def build_reading_observation_v1(
    assessment: dict[str, Any],
    student_ref: str,
    school_udise: str,
    created_at: str,
) -> dict[str, Any]:
    """Open, versioned `reading_observation.v1` JSON payload aligned with NDEAR interoperability [S1:pp249-250]."""
    metrics = assessment["metrics"]
    bench = assessment["benchmark"]
    comp = assessment.get("comprehension")
    notes = assessment.get("notes") or {}
    stage_mode = assessment.get("stage_mode", bench.get("stage_mode", "orf_min_plus_comprehension"))
    speed_applicable = stage_mode in ("orf_band", "orf_min_plus_comprehension", "observation_only")

    return {
        "schema_version": "reading_observation.v1",
        "assessment_id": assessment["assessment_id"],
        "observed_at": created_at,
        "hpc_term": notes.get("hpc_term", "Term 1 (Baseline)"),
        "student_ref": student_ref,
        "school_udise": school_udise,
        "lang": assessment["lang"],
        "grade": assessment["grade"],
        "stage_mode": stage_mode,
        "readiness_level": assessment.get("readiness_level", "L0"),
        "capture_mode": assessment["mode"],
        "approved": bool(assessment.get("approved", False)),
        "override_count": int(assessment.get("override_count", 0)),
        "disaggregated_observation": {
            "speed": {
                "wcpm": metrics["wcpm"] if speed_applicable else None,
                "aksharas_per_min": metrics["aksharas_per_min"] if speed_applicable else None,
                "elapsed_sec": metrics["elapsed_sec"],
                "applicable_to_stage": speed_applicable,
            },
            "accuracy_observation": {
                "accuracy_pct": metrics["accuracy_pct"],
                "omissions": metrics["omissions"],
                "substitutions": metrics["substitutions"],
                "self_corrections": metrics["self_corrections"],
                "repetitions": metrics["repetitions"],
            },
            "prosody": {
                "cadence": metrics["prosody"]["cadence"],
                "quality": metrics["prosody"]["prosody_quality"],
                "pause_count": metrics["prosody"]["pause_count"],
                "long_hesitation_count": metrics["prosody"]["long_hesitation_count"],
            },
            "comprehension": (
                {
                    "asked": comp["asked"],
                    "correct": comp["correct"],
                    "teacher_marked": True,
                }
                if comp
                else None
            ),
            "sba_qualitative": {
                "sba_level": notes.get("sba_level"),
                "ecl_codes": bench.get("ecl_codes", []),
                "oral_language_remark": notes.get("oral_language_remark"),
                "teacher_note": notes.get("teacher_note"),
                "consider_specialist_referral": bool(notes.get("consider_specialist_referral", False)),
            },
        },
        "benchmark": {
            "status": bench["status"],
            "state": bench.get("state", "NATIONAL_REFERENCE"),
            "reference_status": bench.get("reference_status", "national_reference"),
            "language_specific_value": bench.get("language_specific_value", "pending"),
            "language_caveat": bench.get("language_caveat", ""),
            "source_refs": bench.get("source_refs", []),
        },
        "versions": assessment["versions"],
    }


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
    comp = assessment.get("comprehension")
    notes = assessment.get("notes") or {}
    stage_mode = assessment.get("stage_mode", bench.get("stage_mode", "orf_min_plus_comprehension"))
    readiness = assessment.get("readiness_level", pack_manifest.get("readiness_level", "L0"))
    speed_applicable = stage_mode in ("orf_band", "orf_min_plus_comprehension", "observation_only")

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
    ref_badge = (
        '<span style="background:#DCFCE7;color:#166534;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:600;">STATE SCERT CONFIRMED</span>'
        if bench.get("reference_status") == "state_scert_confirmed"
        else '<span style="background:#FEF3C7;color:#92400E;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:600;">NATIONAL REFERENCE · LANG VALUE PENDING</span>'
    )

    comp_str = (
        f"{comp['correct']} / {comp['asked']} Understood (Teacher-marked)"
        if comp
        else ("Not applicable to stage" if stage_mode in ("letter_sound_word_checklist", "sentence_reading") else "Pending understanding check")
    )
    sba_label = SBA_LEVEL_LABELS.get(notes.get("sba_level") or "", "Teacher SBA level not selected yet")
    ecl_str = ", ".join(bench.get("ecl_codes") or []) or "Catch-up observation"
    citations_str = ", ".join(
        f"[{sr['source']}:p{sr['pdf_page']}]" if sr.get("pdf_page") else f"[{sr['source']}:s{sr['slide']}]"
        for sr in (bench.get("source_refs") or [])
    )

    referral_html = ""
    if notes.get("consider_specialist_referral"):
        referral_html = (
            f'<div style="margin-top:12px;padding:10px 14px;border-radius:10px;background:#FFF7ED;border:1px solid #FDBA74;font-size:12px;color:#9A3412;">'
            f'<strong>Non-Diagnostic Support Note [S1:p24]:</strong> Consider specialist / CWSN review. '
            f'{esc(str(notes.get("referral_note") or "Teacher flagged for supportive follow-up."))}</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="{esc(assessment['lang'])}" dir="ltr">
<head>
<meta charset="utf-8" />
<title>VaaniNIPUN Reading Observation (HPC Input) — {esc(student_ref)}</title>
<style>
  @page {{ size: A4 portrait; margin: 13mm; }}
  body {{
    font-family: 'Plus Jakarta Sans', 'Noto Sans Devanagari', 'Noto Sans Tamil',
                 'Noto Sans Telugu', 'Noto Sans Bengali', 'Noto Sans Kannada', 'Noto Sans Malayalam',
                 'Noto Sans Gujarati', 'Noto Sans Gurmukhi', 'Noto Sans Oriya', 'Noto Sans Arabic', sans-serif;
    color: #141413; background: #FAF8F4; margin: 0; padding: 20px;
  }}
  .sheet {{ max-width: 790px; margin: 0 auto; background: #FFFFFF; border: 1px solid #E5E2DC; border-radius: 18px; padding: 26px; }}
  .hdr {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 1px solid #ECE9E2; padding-bottom: 14px; }}
  .obs-table {{ width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 13px; }}
  .obs-table th, .obs-table td {{ border: 1px solid #EAE6DF; padding: 10px 12px; text-align: left; vertical-align: top; }}
  .obs-table th {{ background: #FAF8F4; width: 28%; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #57534E; }}
  .passage-box {{ border: 1px solid #EAE6DF; border-radius: 14px; padding: 16px; margin-top: 12px; background: #FFFEFC; direction: {dir_attr}; }}
  .ptm-slip {{ margin-top: 18px; border: 1.5px dashed #A8A29E; border-radius: 14px; padding: 14px 16px; background: #FFFDF7; font-size: 12px; }}
  .footer {{ margin-top: 18px; padding-top: 12px; border-top: 1px solid #ECE9E2; font-size: 11px; color: #57534E; line-height: 1.6; }}
  @media print {{
    body {{ background: #FFFFFF; padding: 0; }}
    .no-print {{ display: none !important; }}
    .sheet {{ border: none; padding: 0; }}
  }}
</style>
</head>
<body>
  <div class="sheet">
    <div class="no-print" style="margin-bottom:14px;display:flex;justify-content:flex-end;gap:8px;">
      <button onclick="window.print()" style="background:#141413;color:#fff;border:none;padding:9px 16px;border-radius:999px;cursor:pointer;font-weight:600;">Print / Save HPC Observation PDF</button>
    </div>
    <div class="hdr">
      <div>
        <div style="font-size:11px;letter-spacing:0.08em;text-transform:uppercase;color:#EA580C;font-weight:700;">VaaniNIPUN · Reading Observation (Holistic Progress Card Input)</div>
        <h1 style="margin:6px 0 4px;font-size:21px;">{student_label}</h1>
        <div style="font-size:12px;color:#57534E;">{esc(school_name)} (UDISE: {esc(udise_code)}) · {esc(class_label)} · {esc(str(notes.get('hpc_term', 'Term 1 (Baseline)')))}</div>
      </div>
      <div style="text-align:right;font-size:12px;color:#57534E;">
        <div><strong>Language:</strong> {esc(pack_manifest['name'])} ({esc(pack_manifest['name_native'])}) · <strong>Readiness: {esc(readiness)}</strong></div>
        <div><strong>Stage Mode:</strong> {esc(stage_mode.replace('_', ' '))}</div>
        <div><strong>Passage:</strong> {esc(passage_title)} · <strong>Date:</strong> {esc(created_at[:10])}</div>
      </div>
    </div>

    <div style="margin-top:14px;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:12px;">
      <div>
        <div style="font-size:12px;font-weight:700;color:#1E293B;">Reference Posture (Teacher-Only): {esc(bench['status'].upper().replace('_', ' '))}</div>
        <div style="font-size:12px;color:#475569;margin-top:2px;">{esc(bench['reason'])}</div>
        <div style="font-size:11px;color:#64748B;margin-top:2px;">{esc(bench.get('language_caveat', ''))} {esc(citations_str)}</div>
      </div>
      {ref_badge}
    </div>

    <h3 style="margin:16px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:0.05em;color:#57534E;">Disaggregated Reading Observation (No Single Combined Score — AC-09 / S1:p205)</h3>
    <table class="obs-table">
      <tr>
        <th>1. Speed (Automaticity)</th>
        <td>{"<strong>" + str(metrics['wcpm']) + " WCPM</strong> · " + str(metrics['aksharas_per_min']) + " Aksharas/min (" + str(metrics['elapsed_sec']) + "s)" if speed_applicable else "Not timed for this stage (qualitative decoding &amp; sentence reading per NIPUN Lakshya [S1:p199–200])"}</td>
      </tr>
      <tr>
        <th>2. Accuracy (Observation Only)</th>
        <td><strong>{metrics['accuracy_pct']}%</strong> ({metrics['words_correct']}/{metrics['words_attempted']} attempted; Omitted: {metrics['omissions']}, Substituted: {metrics['substitutions']}, Self-Corrected: {metrics['self_corrections']} [not an error]) — <em>never gates NIPUN status (AC-05)</em></td>
      </tr>
      <tr>
        <th>3. Expression (Prosody)</th>
        <td><strong style="text-transform:capitalize;">{esc(metrics['prosody']['cadence'].replace('_', ' '))}</strong> · {metrics['prosody']['pause_count']} pauses ({metrics['prosody']['long_hesitation_count']} long hesitations) · <em>Timing quality: {esc(metrics['prosody']['prosody_quality'])}</em></td>
      </tr>
      <tr>
        <th>4. Comprehension (Understanding)</th>
        <td><strong>{esc(comp_str)}</strong></td>
      </tr>
      <tr>
        <th>5. SBA Progress &amp; ECL Tag</th>
        <td><strong>{esc(sba_label)}</strong> · Official Outcome Tag(s): <code>{esc(ecl_str)}</code></td>
      </tr>
      <tr>
        <th>6. Oral Language &amp; Teacher Note</th>
        <td>{esc(str(notes.get('oral_language_remark') or '—'))} {(' · Note: ' + esc(str(notes.get('teacher_note')))) if notes.get('teacher_note') else ''}</td>
      </tr>
    </table>

    {referral_html}

    <h3 style="margin:16px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:0.05em;color:#57534E;">Word-by-Word Observation Map (Teacher-Verified)</h3>
    <div class="passage-box">
      {''.join(word_chips_html)}
    </div>

    <div class="ptm-slip">
      <div style="font-weight:700;color:#9A3412;margin-bottom:4px;">Parent-Teacher Meeting Slip (Abhibhavak Baithak · S3:p76 / S1:p205)</div>
      <div>Dear Parent/Guardian of <strong>{esc(student_name or student_ref)}</strong> — Your child read calmly in <strong>{esc(pack_manifest['name_native'])}</strong> today ({esc(sba_label.split('—')[0].strip())}).</div>
      <div style="margin-top:4px;"><strong>2 Joyful 5-Minute Home Habits:</strong> (1) Ask your child to read shop signs, food wrappers, or bus boards aloud together [S1:p204]. (2) Listen to one short story each evening and ask &ldquo;What happened next?&rdquo; without correcting every word harshly.</div>
    </div>

    <div class="footer">
      <div><strong>Stress-Free SBA &amp; Privacy Notice:</strong> Teacher-only reading observation aid ({esc('Teacher Verified' if assessment.get('approved') else 'Pending teacher sign-off')}, {assessment.get('override_count', 0)} override(s)). Never used to rank children. Designed for child data minimisation (NDEAR-aligned open posture; DPDP legal review pending); default child audio retention = 0 days.</div>
      <div style="margin-top:4px;font-family:monospace;">Versions: schema={esc(str(versions.get('schema', 'reading_observation.v1')))} · engine={esc(versions['engine'])} · pack={esc(versions['pack'])} · benchmarks={esc(versions['benchmarks'])}</div>
    </div>
  </div>
</body>
</html>"""


def try_render_pdf_bytes(html_doc: str) -> tuple[bytes, str]:
    try:
        from weasyprint import HTML  # type: ignore[import-not-found]
        pdf_bytes = HTML(string=html_doc).write_pdf()
        return pdf_bytes, "application/pdf"
    except Exception:
        return html_doc.encode("utf-8"), "text/html; charset=utf-8"
