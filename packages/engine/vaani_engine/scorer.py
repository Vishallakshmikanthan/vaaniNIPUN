"""
MOD-03 (Part 3): Timing, Prosody, WCPM Scoring, Benchmark Lookup, and Live Teacher Overrides.
"""

from __future__ import annotations

from typing import Any

from vaani_engine.aligner import align_reading
from vaani_engine.contracts import (
    ENGINE_VERSION,
    AlignedWordResult,
    AssessmentMode,
    AssessmentScoringResult,
    BenchmarkEvaluation,
    BenchmarkStatus,
    CadenceLabel,
    FluencyMetrics,
    InsertedWordToken,
    ProsodyMetrics,
    ProsodyQuality,
    RecognizedWordInput,
    SpeechSegment,
    VersionStamp,
    WordStatus,
)
from vaani_engine.linguistics import tokenize_passage


def _assign_approximate_timings(
    words: list[AlignedWordResult],
    segments: list[SpeechSegment],
    duration_ms: int | None,
) -> ProsodyQuality:
    voiced_words = [w for w in words if w.status_final not in ("omitted", "unattempted")]
    if not voiced_words:
        return "approximate"

    has_exact = all(w.start_ms is not None and w.end_ms is not None for w in voiced_words)
    if has_exact:
        return "exact"

    segs = [s for s in segments if s.end_ms > s.start_ms]
    if not segs:
        total = duration_ms if duration_ms and duration_ms > 500 else len(voiced_words) * 480
        segs = [SpeechSegment(start_ms=200, end_ms=total)]

    total_voiced_ms = sum(s.end_ms - s.start_ms for s in segs)
    total_aksharas = sum(max(1, w.akshara_count) for w in voiced_words)
    ms_per_akshara = total_voiced_ms / max(1, total_aksharas)

    seg_idx = 0
    cursor = segs[0].start_ms
    for w in voiced_words:
        dur = max(140, int(round(max(1, w.akshara_count) * ms_per_akshara)))
        while seg_idx < len(segs) - 1 and cursor >= segs[seg_idx].end_ms - 40:
            seg_idx += 1
            cursor = segs[seg_idx].start_ms
        w.start_ms = cursor
        end_candidate = cursor + dur
        if seg_idx < len(segs):
            end_candidate = min(end_candidate, segs[seg_idx].end_ms)
            if end_candidate <= cursor:
                end_candidate = cursor + 120
        w.end_ms = end_candidate
        cursor = end_candidate + 20

    return "approximate"


def _compute_prosody(
    words: list[AlignedWordResult],
    hesitation_ms: int,
    quality: ProsodyQuality,
) -> ProsodyMetrics:
    voiced = [w for w in words if w.status_final not in ("omitted", "unattempted") and w.start_ms is not None and w.end_ms is not None]
    if len(voiced) < 2:
        return ProsodyMetrics(
            pause_count=0,
            long_hesitation_count=0,
            boundary_pause_ratio=1.0,
            off_boundary_pauses=0,
            pause_time_ratio=0.0,
            aksharas_per_sec=0.0,
            word_by_word_index=0.0,
            cadence="hesitant",
            prosody_quality=quality,
        )

    pause_threshold_ms = 280
    pause_count = 0
    hesitation_count = 0
    boundary_pauses = 0
    off_boundary_pauses = 0
    total_pause_ms = 0
    boundary_opportunities = max(1, sum(1 for w in voiced[:-1] if w.is_phrase_boundary))

    voiced[0].pause_before_ms = 0
    voiced[0].is_hesitation = False

    for idx in range(1, len(voiced)):
        prev_w = voiced[idx - 1]
        curr_w = voiced[idx]
        gap = max(0, (curr_w.start_ms or 0) - (prev_w.end_ms or 0))
        curr_w.pause_before_ms = gap
        curr_w.is_hesitation = gap >= hesitation_ms
        if gap >= pause_threshold_ms:
            pause_count += 1
            total_pause_ms += gap
            if prev_w.is_phrase_boundary:
                boundary_pauses += 1
            else:
                off_boundary_pauses += 1
        if gap >= hesitation_ms:
            hesitation_count += 1

    span_ms = max(500, (voiced[-1].end_ms or 1000) - (voiced[0].start_ms or 0))
    voiced_ms = max(300, span_ms - total_pause_ms)
    total_aks = sum(w.akshara_count for w in voiced)
    aks_per_sec = round(total_aks / (voiced_ms / 1000.0), 2)
    wbw_index = round(pause_count / max(1, len(voiced) - 1), 3)
    pause_ratio = round(min(1.0, total_pause_ms / span_ms), 3)
    b_ratio = round(min(1.0, boundary_pauses / boundary_opportunities), 3)

    cadence: CadenceLabel
    if wbw_index >= 0.52 or pause_ratio >= 0.42:
        cadence = "word_by_word"
    elif wbw_index >= 0.24 or hesitation_count >= 1 or pause_ratio >= 0.24:
        cadence = "hesitant"
    else:
        cadence = "fluent"

    return ProsodyMetrics(
        pause_count=pause_count,
        long_hesitation_count=hesitation_count,
        boundary_pause_ratio=b_ratio,
        off_boundary_pauses=off_boundary_pauses,
        pause_time_ratio=pause_ratio,
        aksharas_per_sec=aks_per_sec,
        word_by_word_index=wbw_index,
        cadence=cadence,
        prosody_quality=quality,
    )


def _select_benchmark(pack: dict[str, Any], grade: int, state: str = "NATIONAL_DEFAULT") -> dict[str, Any]:
    rows = pack["benchmarks"]
    for r in rows:
        if r["grade"] == grade and r.get("state") == state:
            return r
    for r in rows:
        if r["grade"] == grade:
            return r
    return rows[0]


def compute_metrics_and_benchmark(
    words: list[AlignedWordResult],
    insertions: list[InsertedWordToken],
    bench_row: dict[str, Any],
    prosody_quality: ProsodyQuality,
    explicit_duration_ms: int | None = None,
) -> tuple[FluencyMetrics, BenchmarkEvaluation]:
    hesitation_ms = int(bench_row.get("hesitation_ms", 3000))
    max_dur_sec = float(bench_row.get("max_duration_sec", 60))
    count_ins = bool(bench_row.get("count_insertions_as_errors", False))

    prosody = _compute_prosody(words, hesitation_ms, prosody_quality)

    attempted_words = [w for w in words if w.status_final != "unattempted"]
    words_attempted = len(attempted_words)

    omissions = sum(1 for w in attempted_words if w.status_final == "omitted")
    substitutions = sum(1 for w in attempted_words if w.status_final == "substituted")
    self_corrections = sum(1 for w in attempted_words if w.status_final == "self_corrected")
    uncertain_count = sum(1 for w in attempted_words if w.status_final == "uncertain")
    repetitions = sum(1 for w in attempted_words if w.is_repetition)
    line_skips = 1 if any(w.is_line_skip and w.status_final == "omitted" for w in attempted_words) else 0

    # Unprompted hesitations on otherwise correct words count per state convention if >= hesitation_ms
    unprompted_hesitations = sum(
        1 for w in attempted_words if w.is_hesitation and w.status_final == "correct"
    )

    ins_errors = len(insertions) if count_ins else 0

    # Pessimistic counts uncertain words as errors; optimistic counts uncertain words as correct
    errors_pessimistic = omissions + substitutions + uncertain_count + unprompted_hesitations + ins_errors
    errors_optimistic = omissions + substitutions + unprompted_hesitations + ins_errors

    # Default displayed `errors` before teacher resolves uncertain words uses optimistic-neutral (uncertain held pending)
    # Wait: per M8 spec, show optimistic & pessimistic bounds; primary wcpm uses resolved correct + half-weight or optimistic once resolved
    correct_optimistic = max(0, words_attempted - errors_optimistic)
    correct_pessimistic = max(0, words_attempted - errors_pessimistic)
    words_correct = correct_pessimistic if uncertain_count > 0 else correct_optimistic
    errors_final = errors_pessimistic if uncertain_count > 0 else errors_optimistic

    voiced_times = [w for w in attempted_words if w.start_ms is not None and w.end_ms is not None]
    if voiced_times:
        raw_sec = ((voiced_times[-1].end_ms or 1000) - (voiced_times[0].start_ms or 0)) / 1000.0
    elif explicit_duration_ms:
        raw_sec = explicit_duration_ms / 1000.0
    else:
        raw_sec = max(1.0, words_attempted * 0.8)

    elapsed_sec = round(min(max_dur_sec, max(1.0, raw_sec)), 2)

    wcpm = round((words_correct / elapsed_sec) * 60.0, 1)
    wcpm_opt = round((correct_optimistic / elapsed_sec) * 60.0, 1)
    wcpm_pes = round((correct_pessimistic / elapsed_sec) * 60.0, 1)

    correct_aksharas = sum(
        w.akshara_count for w in attempted_words if w.status_final in ("correct", "self_corrected")
    )
    aksharas_per_min = round((correct_aksharas / elapsed_sec) * 60.0, 1)
    accuracy_pct = round((words_correct / max(1, words_attempted)) * 100.0, 1) if words_attempted > 0 else 0.0

    wcpm_target = float(bench_row["wcpm_min"])
    wcpm_approaching = float(bench_row.get("wcpm_approaching", round(wcpm_target * 0.78)))
    acc_target = float(bench_row["accuracy_min"])
    is_prov = bench_row.get("status", "provisional") != "confirmed"

    if wcpm >= wcpm_target and accuracy_pct >= acc_target:
        base_status = "met"
        reason = f"Meets grade {bench_row['grade']} target ({wcpm} >= {wcpm_target} WCPM and {accuracy_pct}% >= {acc_target}% accuracy)."
    elif wcpm >= wcpm_approaching and accuracy_pct >= (acc_target - 8.0):
        base_status = "approaching"
        reason = f"Approaching grade {bench_row['grade']} target ({wcpm}/{wcpm_target} WCPM, {accuracy_pct}% accuracy)."
    else:
        base_status = "not_yet"
        reason = f"Needs foundational fluency practice ({wcpm}/{wcpm_target} WCPM, {accuracy_pct}%/{acc_target}% accuracy)."

    if uncertain_count > 0:
        reason += f" Resolve {uncertain_count} amber uncertain word(s) to lock final score ({wcpm_pes}–{wcpm_opt} WCPM)."

    status_typed: BenchmarkStatus = f"provisional_{base_status}" if is_prov else base_status  # type: ignore[assignment]

    metrics = FluencyMetrics(
        words_total=len(words),
        words_attempted=words_attempted,
        words_correct=words_correct,
        errors=errors_final,
        omissions=omissions,
        substitutions=substitutions,
        self_corrections=self_corrections,
        repetitions=repetitions,
        insertions=len(insertions),
        uncertain_count=uncertain_count,
        line_skips=line_skips,
        elapsed_sec=elapsed_sec,
        wcpm=wcpm,
        wcpm_optimistic=wcpm_opt,
        wcpm_pessimistic=wcpm_pes,
        aksharas_per_min=aksharas_per_min,
        accuracy_pct=accuracy_pct,
        prosody=prosody,
    )

    benchmark = BenchmarkEvaluation(
        status=status_typed,
        wcpm_target=wcpm_target,
        accuracy_target=acc_target,
        is_provisional=is_prov,
        source=bench_row["source"],
        reason=reason,
    )
    return metrics, benchmark


def score_assessment(
    assessment_id: str,
    student_id: str,
    passage_id: str,
    pack: dict[str, Any],
    recognized_words: list[RecognizedWordInput] | None = None,
    transcript: str | None = None,
    segments: list[SpeechSegment] | None = None,
    duration_ms: int | None = None,
    mode: AssessmentMode = "simulator",
    state: str = "NATIONAL_DEFAULT",
) -> AssessmentScoringResult:
    passage = next((p for p in pack["passages"] if p["id"] == passage_id), pack["passages"][0])
    p_tokens = tokenize_passage(passage["text"], pack)

    if recognized_words is None:
        raw_t = transcript or ""
        recognized_words = [RecognizedWordInput(text=w) for w in raw_t.split() if w.strip()]

    words, insertions = align_reading(
        passage_tokens=p_tokens,
        recognized_words=recognized_words,
        pack=pack,
        line_break_indices=passage.get("line_break_indices", []),
    )

    quality = _assign_approximate_timings(words, segments or [], duration_ms)
    bench_row = _select_benchmark(pack, int(passage["grade"]), state)
    metrics, benchmark = compute_metrics_and_benchmark(
        words=words,
        insertions=insertions,
        bench_row=bench_row,
        prosody_quality=quality,
        explicit_duration_ms=duration_ms,
    )

    manifest = pack["manifest"]
    versions = VersionStamp(
        engine=ENGINE_VERSION,
        pack=f"{manifest['code']}@{manifest['version']}",
        benchmarks=f"{bench_row['status']}-{bench_row['source_date']}",
    )

    return AssessmentScoringResult(
        assessment_id=assessment_id,
        student_id=student_id,
        passage_id=passage["id"],
        lang=manifest["code"],
        grade=int(passage["grade"]),
        mode=mode,
        approved=False,
        override_count=0,
        metrics=metrics,
        benchmark=benchmark,
        words=words,
        insertions=insertions,
        versions=versions,
    )


def apply_word_override(
    result: AssessmentScoringResult,
    pack: dict[str, Any],
    word_idx: int,
    new_status: WordStatus,
    reason: str | None = None,
    state: str = "NATIONAL_DEFAULT",
) -> AssessmentScoringResult:
    updated_words = [w.model_copy(deep=True) for w in result.words]
    if 0 <= word_idx < len(updated_words):
        target = updated_words[word_idx]
        target.status_final = new_status
        target.override_reason = reason or "teacher_override"
        if new_status == "correct":
            target.is_hesitation = False

    override_count = sum(1 for w in updated_words if w.status_final != w.status_auto)
    bench_row = _select_benchmark(pack, result.grade, state)
    metrics, benchmark = compute_metrics_and_benchmark(
        words=updated_words,
        insertions=result.insertions,
        bench_row=bench_row,
        prosody_quality=result.metrics.prosody.prosody_quality,
    )

    return result.model_copy(
        update={
            "words": updated_words,
            "override_count": override_count,
            "metrics": metrics,
            "benchmark": benchmark,
        }
    )
