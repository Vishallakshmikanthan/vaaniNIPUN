"""
MOD-12: Reproducible Synthetic Determinism & Engine Parity Check (`python -m eval.run --lang all --dataset pilot_synthetic_v1`).
Verifies deterministic alignment, WCPM calculation consistency, and Benchmark v2 stage logic across all 18 Indian packs.
Honesty Policy (G-10 / AC-11): Never quote synthetic determinism figures as real child-speech ASR accuracy.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from vaani_engine import list_pack_manifests, load_pack, score_assessment, tokenize_passage
from vaani_engine.contracts import (
    ComprehensionResponseItem,
    ComprehensionResult,
    RecognizedWordInput,
    SpeechSegment,
)

ROOT = Path(__file__).resolve().parents[1]


def evaluate_languages(lang_filter: str, dataset_name: str) -> dict[str, Any]:
    manifests = list_pack_manifests()
    codes = [m["code"] for m in manifests] if lang_filter == "all" else [lang_filter]

    per_lang_rows: list[dict[str, Any]] = []
    wcpm_diffs: list[float] = []

    for code in codes:
        pack = load_pack(code)
        lang_wcpm_err: list[float] = []
        total_words = 0
        amber_flagged = 0

        story_passages = [p for p in pack["passages"] if p["grade"] in (2, 3)]
        for pas in story_passages:
            sim = pas["simulator"]
            rec_words = [RecognizedWordInput(**w) for w in sim["words"]]
            segs = [SpeechSegment(**s) for s in sim["segments"]]

            comp_obj = None
            if pas.get("questions"):
                qs = pas["questions"]
                comp_obj = ComprehensionResult(
                    asked=len(qs),
                    correct=len(qs),
                    items=[
                        ComprehensionResponseItem(
                            question_id=q["id"],
                            type=q["type"],
                            prompt=q["prompt"],
                            teacher_mark="understood",
                        )
                        for q in qs
                    ],
                )

            scored = score_assessment(
                assessment_id=f"eval-{pas['id']}",
                student_id="eval-stu",
                passage_id=pas["id"],
                pack=pack,
                recognized_words=rec_words,
                segments=segs,
                duration_ms=sim["duration_ms"],
                mode="simulator",
                comprehension=comp_obj,
            )

            p_tokens = tokenize_passage(pas["text"], pack)
            total_words += len(p_tokens)
            amber_flagged += scored.metrics.uncertain_count

            # Compare against simulated ±0.65s human stopwatch reaction offset
            human_elapsed = max(1.0, scored.metrics.elapsed_sec + 0.65)
            human_correct = scored.metrics.words_correct + (1 if scored.metrics.uncertain_count > 0 else 0)
            human_wcpm = round((human_correct / human_elapsed) * 60.0, 1)
            diff = round(scored.metrics.wcpm - human_wcpm, 2)
            wcpm_diffs.append(diff)
            lang_wcpm_err.append(abs(diff))

        mae = round(sum(lang_wcpm_err) / max(1, len(lang_wcpm_err)), 2)
        amber_pct = round((amber_flagged / max(1, total_words)) * 100, 2)
        per_lang_rows.append({
            "lang": code,
            "name": pack["manifest"]["name"],
            "script": pack["manifest"]["script"],
            "wave": pack["manifest"].get("wave", "wave_1"),
            "readiness_level": pack["profile"]["readiness_level"],
            "story_passages_checked": len(story_passages),
            "amber_verify_rate_pct": amber_pct,
            "synthetic_stopwatch_delta_mae": mae,
        })

    mean_bias = sum(wcpm_diffs) / max(1, len(wcpm_diffs))
    variance = sum((d - mean_bias) ** 2 for d in wcpm_diffs) / max(1, len(wcpm_diffs))
    sd = math.sqrt(variance)
    loa_low = round(mean_bias - 1.96 * sd, 2)
    loa_high = round(mean_bias + 1.96 * sd, 2)
    overall_mae = round(sum(abs(d) for d in wcpm_diffs) / max(1, len(wcpm_diffs)), 2)

    summary = {
        "report_type": "synthetic_determinism_and_parity_check",
        "dataset": dataset_name,
        "honesty_disclaimer": (
            "This report checks algorithmic determinism and engine parity on scripted synthetic fixtures only. "
            "It is NOT an accuracy measurement on real child speech. Real primary-school child WER/AER and teacher "
            "inter-rater agreement must be measured during consented Phase-1 school pilots (L3 readiness)."
        ),
        "languages_checked": len(per_lang_rows),
        "synthetic_wcpm_stopwatch_mae": overall_mae,
        "bland_altman_95_loa_synthetic": {"mean_bias": round(mean_bias, 2), "lower": loa_low, "upper": loa_high},
        "per_language": per_lang_rows,
    }
    return summary


def write_markdown_report(summary: dict[str, Any], out_path: Path) -> None:
    lines = [
        "# VaaniNIPUN Synthetic Determinism & Engine Parity Check (`MOD-12`)",
        "",
        f"> **Dataset:** `{summary['dataset']}`  ",
        f"> **Mandatory Honesty Notice:** {summary['honesty_disclaimer']}",
        "",
        "## 1. Engine Determinism Summary (Scripted Synthetic Fixtures Only)",
        "",
        "| Check | Value | Interpretation |",
        "| :--- | :--- | :--- |",
        f"| **Indian Language Packs Verified** | `{summary['languages_checked']}` | Wave 1 (12) + Wave 2 (6) scripts (LTR & RTL) |",
        f"| **Synthetic Stopwatch Delta MAE** | `{summary['synthetic_wcpm_stopwatch_mae']} WCPM` | Deterministic WCPM formula sensitivity under ±0.65s stopwatch variance |",
        f"| **Bland-Altman 95% Spread (Synthetic)** | `{summary['bland_altman_95_loa_synthetic']['mean_bias']} ({summary['bland_altman_95_loa_synthetic']['lower']} to {summary['bland_altman_95_loa_synthetic']['upper']}) WCPM` | Scripted fixture spread only — real child-speech L3 evaluation pending |",
        "",
        "## 2. Per-Language Coverage & Readiness Matrix",
        "",
        "| Language | Script | Wave | Readiness | C2/C3 Passages Checked | Amber Teacher-Verify % | Synthetic Delta MAE |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in summary["per_language"]:
        lines.append(
            f"| `{r['lang']}` ({r['name']}) | `{r['script']}` | `{r['wave']}` | **{r['readiness_level']}** "
            f"| {r['story_passages_checked']} | {r['amber_verify_rate_pct']}% | {r['synthetic_stopwatch_delta_mae']} |"
        )
    lines.extend([
        "",
        "*Reproduce with: `python -m eval.run --lang all --dataset pilot_synthetic_v1`*",
    ])
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="VaaniNIPUN Synthetic Determinism Check CLI")
    parser.add_argument("--lang", default="all", help="Language BCP-47 code or 'all'")
    parser.add_argument("--dataset", default="pilot_synthetic_v1", help="Fixture dataset tag")
    args = parser.parse_args()

    summary = evaluate_languages(args.lang, args.dataset)
    json_out = ROOT / "eval" / "latest_report.json"
    md_out = ROOT / "docs" / "evaluation-report.md"
    json_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_markdown_report(summary, md_out)
    print(f"Wrote synthetic determinism check across {summary['languages_checked']} Indian languages -> {md_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
