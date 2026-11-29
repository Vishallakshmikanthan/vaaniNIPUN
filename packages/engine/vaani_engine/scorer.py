"""
MOD-03 (Part 3): Timing, Prosody, WCPM Scoring, NIPUN Benchmark Model v2 (5 Stages),
Comprehension Evaluation, State SCERT Overrides, and Live Teacher Overrides.
"""

from __future__ import annotations

from typing import Any

from vaani_engine.aligner import align_reading
from vaani_engine.contracts import (
    ENGINE_VERSION,
    OBSERVATION_SCHEMA_VERSION,
    AlignedWordResult,
    AssessmentMode,
    AssessmentScoringResult,
    BenchmarkEvaluation,
    BenchmarkStatus,
    CadenceLabel,
    ComprehensionResult,
    ComprehensionTarget,
    ContentKind,
    FluencyMetrics,
    InsertedWordToken,
    ProsodyMetrics,
    ProsodyQuality,
    RecognizedWordInput,
    SourceConflict,
    SourceRef,
    SpeechSegment,
    StageAssessmentMode,
    TeacherObservationNotes,
    VersionStamp,
    WcpmBand,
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
    voiced = [
        w
        for w in words
        if w.status_final not in ("omitted", "unattempted")
        and w.start_ms is not None
        and w.end_ms is not None
    ]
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


def _select_benchmark(
    pack: dict[str, Any],
    grade: int,
    state: str = "NATIONAL_REFERENCE",
    override_bench_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if override_bench_row is not None:
        return override_bench_row
    rows = pack["benchmarks"]
    for r in rows:
        if int(r["grade"]) == int(grade) and r.get("state") == state:
            return r
    for r in rows:
        if int(r["grade"]) == int(grade):
            return r
    return rows[0]


def compute_metrics_and_benchmark(
    words: list[AlignedWordResult],
    insertions: list[InsertedWordToken],
    bench_row: dict[str, Any],
    prosody_quality: ProsodyQuality,
    explicit_duration_ms: int | None = None,
    comprehension: ComprehensionResult | None = None,
    notes: TeacherObservationNotes | None = None,
    is_practice: bool = False,
    content_kind: ContentKind = "unknown_text",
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

    unprompted_hesitations = sum(
        1 for w in attempted_words if w.is_hesitation and w.status_final == "correct"
    )
    ins_errors = len(insertions) if count_ins else 0

    errors_pessimistic = omissions + substitutions + uncertain_count + unprompted_hesitations + ins_errors
    errors_optimistic = omissions + substitutions + unprompted_hesitations + ins_errors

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
    accuracy_denom = words_attempted + len(insertions)
    accuracy_pct = (
        round((words_correct / max(1, accuracy_denom)) * 100.0, 1) if accuracy_denom > 0 else 0.0
    )

    stage_mode: StageAssessmentMode = bench_row["stage_mode"]
    scope = bench_row.get("scope", "nipun_lakshya")
    wcpm_min = float(bench_row["wcpm_min"]) if bench_row.get("wcpm_min") is not None else None
    wcpm_band_raw = bench_row.get("wcpm_band")
    wcpm_band = WcpmBand(**wcpm_band_raw) if wcpm_band_raw else None
    comp_raw = bench_row.get("comprehension")
    comp_target = ComprehensionTarget(**comp_raw) if comp_raw else None

    lang_val = bench_row.get("language_specific_value", "pending")
    ref_status = bench_row.get("status", "national_reference")
    circular_ref = bench_row.get("circular_ref")
    approved_by = bench_row.get("approved_by")
    state_code = bench_row.get("state", "NATIONAL_REFERENCE")

    if ref_status == "state_scert_confirmed" and lang_val == "confirmed":
        caveat = f"State SCERT confirmed value ({state_code}, circular: {circular_ref or 'recorded'})."
    else:
        caveat = "National reference; language-specific SCERT/NCERT value pending [S1:p199]."

    # Strict NIPUN Benchmark Model v2 (AC-02..AC-06: NO accuracy_min gating!)
    status_typed: BenchmarkStatus
    reason: str

    if is_practice:
        status_typed = "observation_only"
        reason = "Practice reading session — unscored and stress-free [S1:p24, S1:p136]."
    elif content_kind == "known_text":
        status_typed = "observation_only"
        reason = "Known syllabus text observation — not eligible for NIPUN reference status (targets require unknown text [S1:p200, S1:p201])."
    elif stage_mode == "letter_sound_word_checklist":
        chk = notes.balvatika_checklist if notes else None
        if chk is None:
            status_typed = "incomplete"
            reason = "Balvatika checklist pending teacher observation (letters/sounds & 2-3 akshara words; no WCPM target) [S1:p199]."
        elif chk.letters_and_sounds and chk.two_three_akshara_words:
            status_typed = "within_reference"
            reason = "Balvatika observation within reference: recognises letters/sounds and reads simple 2-3 akshara words [S1:p199]."
        else:
            status_typed = "below_reference"
            reason = "Balvatika observation: building letter-sound recognition and 2-3 akshara word decoding with teacher support [S1:p199]."
    elif stage_mode == "sentence_reading":
        confirmed = notes.class1_sentence_confirmed if notes else None
        if confirmed is None:
            status_typed = "incomplete"
            reason = "Class 1 sentence reading observation pending teacher confirmation (4-5 simple words; no WCPM pass/fail) [S1:p200]."
        elif confirmed:
            status_typed = "within_reference"
            reason = "Class 1 sentence reading within reference: reads short sentences of 4-5 simple words in unknown text (no WCPM target) [S1:p200]."
        else:
            status_typed = "below_reference"
            reason = "Class 1 sentence reading: building confidence decoding short 4-5 word sentences with teacher support [S1:p200]."
    elif stage_mode == "orf_band" and wcpm_band is not None:
        if wcpm > wcpm_band.upper:
            status_typed = "above_reference"
            reason = f"Observed speed ({wcpm} WCPM) is above the Class 2 approximate national reference band ({wcpm_band.lower:.0f}–{wcpm_band.upper:.0f} WCPM) [S1:p200]."
        elif wcpm >= wcpm_band.lower:
            status_typed = "within_reference"
            reason = f"Observed speed ({wcpm} WCPM) is within the Class 2 approximate national reference band ({wcpm_band.lower:.0f}–{wcpm_band.upper:.0f} WCPM) [S1:p200]."
        else:
            status_typed = "below_reference"
            reason = f"Observed speed ({wcpm} WCPM) is below the Class 2 approximate national reference band ({wcpm_band.lower:.0f}–{wcpm_band.upper:.0f} WCPM) [S1:p200]."
    elif stage_mode == "orf_min_plus_comprehension" and wcpm_min is not None and comp_target is not None:
        req_asked = comp_target.asked
        req_correct = comp_target.min_correct or 3
        if comprehension is None or comprehension.asked < req_asked:
            status_typed = "incomplete"
            reason = (
                f"Observed speed is {wcpm} WCPM (Class 3 reference floor: >= {wcpm_min:.0f} WCPM), "
                f"but all {req_asked} comprehension questions are required before completing Class 3 observation [S1:p201]."
            )
        elif wcpm >= wcpm_min and comprehension.correct >= req_correct:
            status_typed = "within_reference"
            reason = (
                f"Class 3 observation within reference: {wcpm} WCPM (>= {wcpm_min:.0f}) and "
                f"{comprehension.correct}/{comprehension.asked} comprehension answers (>= {req_correct}/{req_asked}) [S1:p201]."
            )
        else:
            status_typed = "below_reference"
            reason = (
                f"Class 3 observation below reference: {wcpm} WCPM (reference >= {wcpm_min:.0f}) and "
                f"{comprehension.correct}/{comprehension.asked} comprehension (reference >= {req_correct}/{req_asked}) [S1:p201]."
            )
    else:
        status_typed = "observation_only"
        reason = f"Grade {bench_row['grade']} catch-up observation ({wcpm} WCPM) — outside published NIPUN Lakshya (Balvatika–Class 3) [S4:s7]."

    if uncertain_count > 0 and stage_mode in ("orf_band", "orf_min_plus_comprehension") and not is_practice:
        reason += f" Resolve {uncertain_count} amber uncertain word(s) to confirm speed range ({wcpm_pes}–{wcpm_opt} WCPM)."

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
        stage_mode=stage_mode,
        scope=scope,
        status=status_typed,
        state=state_code,
        wcpm_min=wcpm_min,
        wcpm_band=wcpm_band,
        comprehension_target=comp_target,
        language_specific_value=lang_val,
        reference_status=ref_status,
        language_caveat=caveat,
        source_refs=[SourceRef(**sr) for sr in bench_row.get("source_refs", [])],
        source_conflicts=[SourceConflict(**sc) for sc in bench_row.get("source_conflicts", [])],
        ecl_codes=list(bench_row.get("ecl_codes", [])),
        circular_ref=circular_ref,
        approved_by=approved_by,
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
    state: str = "NATIONAL_REFERENCE",
    grade_override: int | None = None,
    comprehension: ComprehensionResult | dict[str, Any] | None = None,
    notes: TeacherObservationNotes | dict[str, Any] | None = None,
    is_practice: bool = False,
    override_bench_row: dict[str, Any] | None = None,
    custom_passage: dict[str, Any] | None = None,
    content_kind: ContentKind | None = None,
) -> AssessmentScoringResult:
    passage = custom_passage or next((p for p in pack["passages"] if p["id"] == passage_id), pack["passages"][0])
    eff_kind: ContentKind = (
        content_kind
        if content_kind in ("known_text", "unknown_text")
        else ("known_text" if passage.get("unknown_text_eligible") is False or passage.get("content_kind") == "known_text" else "unknown_text")
    )
    p_tokens = tokenize_passage(passage["text"], pack)
    grade = int(grade_override) if grade_override is not None else int(passage["grade"])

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
    bench_row = _select_benchmark(pack, grade, state, override_bench_row)
    comp_obj = (
        ComprehensionResult.model_validate(comprehension)
        if isinstance(comprehension, dict)
        else comprehension
    )
    obs_notes = (
        TeacherObservationNotes.model_validate(notes)
        if isinstance(notes, dict)
        else (notes or TeacherObservationNotes())
    )
    metrics, benchmark = compute_metrics_and_benchmark(
        words=words,
        insertions=insertions,
        bench_row=bench_row,
        prosody_quality=quality,
        explicit_duration_ms=duration_ms,
        comprehension=comp_obj,
        notes=obs_notes,
        is_practice=is_practice,
        content_kind=eff_kind,
    )

    manifest = pack["manifest"]
    readiness = pack.get("profile", {}).get("readiness_level", manifest.get("readiness_level", "L0"))
    bench_stamp = f"{bench_row['state']}:{bench_row['status']}"
    versions = VersionStamp(
        schema=OBSERVATION_SCHEMA_VERSION,
        engine=ENGINE_VERSION,
        pack=f"{manifest['code']}@{manifest['version']}",
        benchmarks=bench_stamp,
    )

    return AssessmentScoringResult(
        assessment_id=assessment_id,
        student_id=student_id,
        passage_id=passage["id"],
        lang=manifest["code"],
        grade=grade,
        stage_mode=benchmark.stage_mode,
        mode=mode,
        readiness_level=readiness,
        content_kind=eff_kind,
        is_practice=is_practice,
        approved=False,
        override_count=0,
        metrics=metrics,
        comprehension=comp_obj,
        notes=obs_notes,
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
    state: str = "NATIONAL_REFERENCE",
    override_bench_row: dict[str, Any] | None = None,
) -> AssessmentScoringResult:
    updated_words = [w.model_copy(deep=True) for w in result.words]
    if 0 <= word_idx < len(updated_words):
        target = updated_words[word_idx]
        target.status_final = new_status
        target.override_reason = reason or "teacher_override"
        if new_status == "correct":
            target.is_hesitation = False

    override_count = sum(1 for w in updated_words if w.status_final != w.status_auto)
    bench_row = _select_benchmark(pack, result.grade, state, override_bench_row)
    metrics, benchmark = compute_metrics_and_benchmark(
        words=updated_words,
        insertions=result.insertions,
        bench_row=bench_row,
        prosody_quality=result.metrics.prosody.prosody_quality,
        explicit_duration_ms=int(result.metrics.elapsed_sec * 1000),
        comprehension=result.comprehension,
        notes=result.notes,
        is_practice=result.is_practice,
        content_kind=result.content_kind,
    )

    return result.model_copy(
        update={
            "words": updated_words,
            "override_count": override_count,
            "metrics": metrics,
            "benchmark": benchmark,
        }
    )


def apply_comprehension_and_notes(
    result: AssessmentScoringResult,
    pack: dict[str, Any],
    comprehension: ComprehensionResult | dict[str, Any] | None = None,
    notes: TeacherObservationNotes | dict[str, Any] | None = None,
    state: str = "NATIONAL_REFERENCE",
    override_bench_row: dict[str, Any] | None = None,
) -> AssessmentScoringResult:
    comp_in = ComprehensionResult.model_validate(comprehension) if isinstance(comprehension, dict) else comprehension
    notes_in = TeacherObservationNotes.model_validate(notes) if isinstance(notes, dict) else notes
    new_comp = comp_in if comp_in is not None else result.comprehension
    new_notes = notes_in if notes_in is not None else result.notes
    bench_row = _select_benchmark(pack, result.grade, state, override_bench_row)
    metrics, benchmark = compute_metrics_and_benchmark(
        words=result.words,
        insertions=result.insertions,
        bench_row=bench_row,
        prosody_quality=result.metrics.prosody.prosody_quality,
        explicit_duration_ms=int(result.metrics.elapsed_sec * 1000),
        comprehension=new_comp,
        notes=new_notes,
        is_practice=result.is_practice,
        content_kind=result.content_kind,
    )
    return result.model_copy(
        update={
            "comprehension": new_comp,
            "notes": new_notes,
            "metrics": metrics,
            "benchmark": benchmark,
        }
    )
