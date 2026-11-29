"""Unit, property, and cross-language golden tests for `vaani_engine`."""

from __future__ import annotations

from vaani_engine import (
    apply_word_override,
    load_pack,
    normalize_token,
    parse_teacher_command,
    phon_distance,
    score_assessment,
    segment_aksharas,
    validate_all_packs,
)
from vaani_engine.contracts import RecognizedWordInput, SpeechSegment


def test_all_packs_valid() -> None:
    ok, errors, summaries = validate_all_packs()
    assert ok, f"Pack validation failed: {errors}"
    assert len(summaries) == 12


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


def test_semi_global_alignment_free_trailing_unattempted() -> None:
    en = load_pack("en-IN")
    passage = en["passages"][0]
    first_ten = passage["text"].split()[:10]
    rec = [RecognizedWordInput(text=w, start_ms=i * 450, end_ms=i * 450 + 380, gop_score=0.92) for i, w in enumerate(first_ten)]
    res = score_assessment(
        assessment_id="a-early-stop",
        student_id="s-1",
        passage_id=passage["id"],
        pack=en,
        recognized_words=rec,
        mode="dual_pass",
    )
    assert res.metrics.words_attempted == 10
    assert res.metrics.omissions == 0
    assert res.metrics.accuracy_pct == 100.0
    unattempted = [w for w in res.words if w.status_final == "unattempted"]
    assert len(unattempted) == len(passage["text"].split()) - 10


def test_simulator_scoring_and_override_recalculation() -> None:
    en = load_pack("en-IN")
    pas = en["passages"][0]
    sim = pas["simulator"]
    rec = [RecognizedWordInput(**w) for w in sim["words"]]
    segs = [SpeechSegment(**s) for s in sim["segments"]]

    res = score_assessment(
        assessment_id="a-sim",
        student_id="s-2",
        passage_id=pas["id"],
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

    cmd = parse_teacher_command("Forest sahi bola tha approve karo", en, res.words)
    assert cmd.intent == "APPROVE_WORD"
    assert len(cmd.slots.matched_word_indices) == 1

    updated = apply_word_override(res, en, cmd.slots.matched_word_indices[0], "correct", "voice_override")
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
