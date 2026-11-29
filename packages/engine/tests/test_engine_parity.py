"""Unit, NIPUN Alignment Contract (AC-01..AC-08, AC-12), and cross-language golden tests for `vaani_engine`."""

from __future__ import annotations

from vaani_engine import (
    apply_comprehension_and_notes,
    apply_word_override,
    load_pack,
    normalize_token,
    parse_teacher_command,
    phon_distance,
    score_assessment,
    segment_aksharas,
    validate_all_packs,
)
from vaani_engine.contracts import (
    BalvatikaChecklist,
    ComprehensionResponseItem,
    ComprehensionResult,
    RecognizedWordInput,
    SpeechSegment,
    TeacherObservationNotes,
)


def test_all_18_packs_valid_ac01_ac08_ac12() -> None:
    ok, errors, summaries = validate_all_packs()
    assert ok, f"Pack validation failed: {errors}"
    assert len(summaries) == 18
    codes = {s["code"] for s in summaries}
    # Wave 1 (12) + Wave 2 (6)
    for req in ("hi-IN", "en-IN", "ta-IN", "ur-IN", "as-IN", "kok-IN", "mai-IN", "ne-IN", "brx-IN", "doi-IN"):
        assert req in codes


def test_normalization_idempotent_and_equivalences() -> None:
    hi = load_pack("hi-IN")
    ta = load_pack("ta-IN")
    ur = load_pack("ur-IN")

    for sample in ["सूरज।", "चिड़िया!", "स्कूल?", "४९"]:
        once = normalize_token(sample, hi)
        twice = normalize_token(once, hi)
        assert once == twice

    assert normalize_token("४९", hi) == "49"
    assert phon_distance("सूरज", "सुरज", hi) == 0.0
    assert phon_distance("चिड़िया", "चिडिया", hi) == 0.0
    assert phon_distance("பழம்", "பலம்", ta) == 0.0
    assert phon_distance("سورج", "سرج", ur) == 0.0
    assert len(segment_aksharas("पुस्तकालय")) == 5


def test_ac02_balvatika_and_class1_no_wcpm_pass_fail() -> None:
    hi = load_pack("hi-IN")
    bal_pas = next(p for p in hi["passages"] if p["grade"] == 0)
    res_bal = score_assessment(
        assessment_id="a-bal",
        student_id="s-0",
        passage_id=bal_pas["id"],
        pack=hi,
        recognized_words=[],
        mode="manual",
    )
    assert res_bal.stage_mode == "letter_sound_word_checklist"
    assert res_bal.benchmark.status == "incomplete"

    res_bal_done = apply_comprehension_and_notes(
        res_bal,
        hi,
        notes=TeacherObservationNotes(
            balvatika_checklist=BalvatikaChecklist(letters_and_sounds=True, two_three_akshara_words=True)
        ),
    )
    assert res_bal_done.benchmark.status == "within_reference"

    c1_pas = next(p for p in hi["passages"] if p["grade"] == 1)
    res_c1 = score_assessment(
        assessment_id="a-c1",
        student_id="s-1",
        passage_id=c1_pas["id"],
        pack=hi,
        transcript=c1_pas["text"],
        duration_ms=40000,
        mode="manual",
    )
    assert res_c1.stage_mode == "sentence_reading"
    assert res_c1.benchmark.wcpm_min is None
    assert res_c1.benchmark.status == "incomplete"

    res_c1_ok = apply_comprehension_and_notes(
        res_c1,
        hi,
        notes=TeacherObservationNotes(class1_sentence_confirmed=True),
    )
    assert res_c1_ok.benchmark.status == "within_reference"


def test_ac03_class2_approximate_band_boundaries_and_conflict() -> None:
    en = load_pack("en-IN")
    c2_pas = next(p for p in en["passages"] if p["grade"] == 2)
    words_all = c2_pas["text"].split()

    def run_for_wcpm(target_wcpm: float) -> str:
        # 45 words in 60s = 45 WCPM; solve duration for exact WCPM
        n = min(40, len(words_all))
        dur_ms = int(round((n / target_wcpm) * 60000))
        rec = [RecognizedWordInput(text=w) for w in words_all[:n]]
        res = score_assessment(
            assessment_id=f"c2-{target_wcpm}",
            student_id="s-2",
            passage_id=c2_pas["id"],
            pack=en,
            recognized_words=rec,
            duration_ms=dur_ms,
            mode="manual",
        )
        assert res.stage_mode == "orf_band"
        assert res.benchmark.wcpm_band is not None
        assert res.benchmark.wcpm_band.approximate is True
        assert len(res.benchmark.source_conflicts) == 1
        return res.benchmark.status

    assert run_for_wcpm(44.0) == "below_reference"
    assert run_for_wcpm(45.5) == "within_reference"
    assert run_for_wcpm(59.5) == "within_reference"
    assert run_for_wcpm(62.0) == "above_reference"


def test_ac04_ac05_class3_wcpm_plus_comprehension_and_no_accuracy_gate() -> None:
    en = load_pack("en-IN")
    c3_pas = next(p for p in en["passages"] if p["grade"] == 3)
    tokens = c3_pas["text"].split()

    # 35 correct words in 32s -> ~65.6 WCPM (>= 60), even with 10 omitted (~78% accuracy -> AC-05 no accuracy gate!)
    spoken = [RecognizedWordInput(text=w) for i, w in enumerate(tokens[:45]) if i >= 10]
    res_no_comp = score_assessment(
        assessment_id="c3-truth",
        student_id="s-3",
        passage_id=c3_pas["id"],
        pack=en,
        recognized_words=spoken,
        duration_ms=32000,
        mode="manual",
    )
    assert res_no_comp.stage_mode == "orf_min_plus_comprehension"
    assert res_no_comp.metrics.wcpm >= 60.0
    assert res_no_comp.metrics.accuracy_pct < 85.0  # Proves low accuracy does NOT fail when WCPM >= 60
    assert res_no_comp.benchmark.status == "incomplete"  # Comprehension not done yet

    def make_comp(correct_n: int) -> ComprehensionResult:
        items = [
            ComprehensionResponseItem(
                question_id=f"q{i+1}",
                type="literal",
                prompt=f"Q{i+1}",
                teacher_mark="understood" if i < correct_n else "not_yet",
            )
            for i in range(4)
        ]
        return ComprehensionResult(asked=4, correct=correct_n, items=items)

    # 2/4 comprehension -> below_reference even with >= 60 WCPM
    res_2of4 = apply_comprehension_and_notes(res_no_comp, en, comprehension=make_comp(2))
    assert res_2of4.benchmark.status == "below_reference"

    # 3/4 comprehension -> within_reference despite <85% accuracy (AC-04 + AC-05!)
    res_3of4 = apply_comprehension_and_notes(res_no_comp, en, comprehension=make_comp(3))
    assert res_3of4.benchmark.status == "within_reference"
    assert "pending" in res_3of4.benchmark.language_caveat.lower()


def test_ac06_grades_4_5_observation_only() -> None:
    hi = load_pack("hi-IN")
    c3_pas = next(p for p in hi["passages"] if p["grade"] == 3)
    res_g4 = score_assessment(
        assessment_id="g4-obs",
        student_id="s-4",
        passage_id=c3_pas["id"],
        pack=hi,
        transcript=c3_pas["text"],
        duration_ms=40000,
        grade_override=4,
        mode="manual",
    )
    assert res_g4.stage_mode == "observation_only"
    assert res_g4.benchmark.scope == "outside_nipun_lakshya"
    assert res_g4.benchmark.status == "observation_only"


def test_semi_global_alignment_simulator_and_override() -> None:
    en = load_pack("en-IN")
    c3_pas = next(p for p in en["passages"] if p["grade"] == 3)
    sim = c3_pas["simulator"]
    rec = [RecognizedWordInput(**w) for w in sim["words"]]
    segs = [SpeechSegment(**s) for s in sim["segments"]]

    res = score_assessment(
        assessment_id="a-sim",
        student_id="s-2",
        passage_id=c3_pas["id"],
        pack=en,
        recognized_words=rec,
        segments=segs,
        duration_ms=sim["duration_ms"],
        mode="simulator",
    )
    assert res.metrics.wcpm > 10
    assert res.metrics.self_corrections >= 1
    assert res.metrics.omissions >= 1
    assert res.metrics.uncertain_count >= 1
    assert res.metrics.wcpm_optimistic >= res.metrics.wcpm_pessimistic

    flagged = next(w for w in res.words if w.status_final == "uncertain")
    updated = apply_word_override(res, en, flagged.idx, "correct", "teacher_override")
    assert updated.override_count == 1
    assert updated.metrics.uncertain_count == res.metrics.uncertain_count - 1


def test_multilingual_student_slot_parsing() -> None:
    hi = load_pack("hi-IN")
    parsed = parse_teacher_command("कक्षा तीन सेक्शन B रोल नंबर उनचास आरव स्तर 2", hi)
    assert parsed.intent == "SET_STUDENT"
    assert parsed.slots.grade == 3
    assert parsed.slots.section == "B"
    assert parsed.slots.roll_no == 49
    assert parsed.slots.passage_level == 2


def test_random_and_empty_speech_never_produce_100_pct_accuracy() -> None:
    cases = [
        ("en-IN", "pizza burger rocket laptop batman"),
        ("hi-IN", "मोटरसाइकिल कंप्यूटर अंतरिक्ष टेलीविजन क्रिकेट"),
        ("ta-IN", "கணினி விண்வெளி தொலைக்காட்சி கிரிக்கெட் விமானம்"),
        ("bn-IN", "কম্পিউটার মহাকাশ টেলিভিশন ক্রিকেট মোটরসাইকেল"),
    ]
    for code, random_speech in cases:
        pack = load_pack(code)
        c3_pas = next(p for p in pack["passages"] if p["grade"] == 3)

        res_random = score_assessment(
            assessment_id=f"rand-{code}",
            student_id="s-rand",
            passage_id=c3_pas["id"],
            pack=pack,
            transcript=random_speech,
            duration_ms=10000,
            mode="webspeech",
        )
        assert res_random.metrics.words_correct == 0, f"{code} random speech matched words!"
        assert res_random.metrics.accuracy_pct == 0.0, f"{code} random speech gave {res_random.metrics.accuracy_pct}%"
        assert res_random.metrics.wcpm == 0.0

        res_empty = score_assessment(
            assessment_id=f"empty-{code}",
            student_id="s-empty",
            passage_id=c3_pas["id"],
            pack=pack,
            recognized_words=[],
            duration_ms=10000,
            mode="webspeech",
        )
        assert res_empty.metrics.words_correct == 0
        assert res_empty.metrics.accuracy_pct == 0.0
        assert res_empty.metrics.wcpm == 0.0

    en = load_pack("en-IN")
    en_c3 = next(p for p in en["passages"] if p["grade"] == 3)
    first_word = en_c3["text"].split()[0]
    res_mixed = score_assessment(
        assessment_id="mixed-en",
        student_id="s-mix",
        passage_id=en_c3["id"],
        pack=en,
        transcript=f"{first_word} pizza burger rocket laptop",
        duration_ms=10000,
        mode="webspeech",
    )
    assert res_mixed.metrics.words_correct == 1
    assert res_mixed.metrics.accuracy_pct == 20.0

