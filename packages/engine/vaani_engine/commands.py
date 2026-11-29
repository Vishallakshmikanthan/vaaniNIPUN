"""
MOD-06: Multilingual Teacher Voice Command & Slot Parser.
Supports Indic + English code-mixed student slot entry (`SET_STUDENT`)
and phonetic word-chip overrides (`APPROVE_WORD`, `MARK_WRONG`, `MARK_OMITTED`, `UNDO`, `REDO`, `SAVE`, `NEXT_STUDENT`).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from vaani_engine.contracts import (
    AlignedWordResult,
    AmbiguousCandidate,
    CommandParseResult,
    ParsedCommandSlots,
    TeacherCommandIntent,
)
from vaani_engine.linguistics import normalize_token, phon_distance


def _replace_number_words(text: str, pack: dict[str, Any]) -> str:
    s = unicodedata.normalize("NFC", text)
    for src, dst in pack["orthography"].get("numeral_map", {}).items():
        s = s.replace(src, dst)

    numbers: dict[str, int] = pack["commands"].get("numbers", {})
    # Replace multi-word numbers first (e.g. "twenty one"), then single words
    for word, val in sorted(numbers.items(), key=lambda kv: len(kv[0]), reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", flags=re.IGNORECASE)
        s = pattern.sub(str(val), s)
    return s


def _match_phrase(norm_text: str, phrases: list[str]) -> bool:
    lower_t = norm_text.lower()
    return any(p.lower() in lower_t for p in phrases if p)


def parse_teacher_command(
    raw_text: str,
    pack: dict[str, Any],
    active_words: list[AlignedWordResult] | None = None,
) -> CommandParseResult:
    cmd_cfg = pack["commands"]
    lang_code = pack["manifest"]["code"]
    norm = _replace_number_words(raw_text.strip(), pack)
    lower = norm.lower()

    intents_cfg = cmd_cfg.get("intents", {})
    slots = ParsedCommandSlots()

    # 1. Check simple navigation/control intents first when short
    if _match_phrase(lower, intents_cfg.get("undo", [])):
        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent="UNDO",
            confidence=0.96,
            slots=slots,
        )
    if _match_phrase(lower, intents_cfg.get("redo", [])):
        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent="REDO",
            confidence=0.95,
            slots=slots,
        )
    if _match_phrase(lower, intents_cfg.get("next_student", [])):
        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent="NEXT_STUDENT",
            confidence=0.95,
            slots=slots,
        )

    # 2. Check SET_STUDENT slot phrases (class / grade / roll / section)
    grade_kws = "|".join(re.escape(k) for k in sorted(cmd_cfg.get("grade_keywords", []), key=len, reverse=True))
    sec_kws = "|".join(re.escape(k) for k in sorted(cmd_cfg.get("section_keywords", []), key=len, reverse=True))
    roll_kws = "|".join(re.escape(k) for k in sorted(cmd_cfg.get("roll_keywords", []), key=len, reverse=True))
    lvl_kws = "|".join(re.escape(k) for k in sorted(cmd_cfg.get("level_keywords", []), key=len, reverse=True))

    grade_match = re.search(rf"(?:{grade_kws})\s*[:\-]?\s*(\d{{1,2}})", lower, flags=re.IGNORECASE)
    sec_match = re.search(rf"(?:{sec_kws})\s*[:\-]?\s*([a-dA-Dअ-द])", norm, flags=re.IGNORECASE)
    roll_match = re.search(rf"(?:{roll_kws})\s*[:\-]?\s*(\d{{1,3}})", lower, flags=re.IGNORECASE)
    lvl_match = re.search(rf"(?:{lvl_kws})\s*[:\-]?\s*(\d{{1}})", lower, flags=re.IGNORECASE)

    if grade_match or roll_match:
        if grade_match:
            g = int(grade_match.group(1))
            if 1 <= g <= 8:
                slots.grade = g
        if sec_match:
            sec_map = {"अ": "A", "ब": "B", "क": "C", "द": "D"}
            sec_raw = sec_match.group(1).upper()
            slots.section = sec_map.get(sec_raw, sec_raw)
        elif grade_match:
            # Handle compact form "Class 3 B"
            after_grade = norm[grade_match.end() :].strip()
            m_compact = re.match(r"^([A-Da-d])\b", after_grade)
            if m_compact:
                slots.section = m_compact.group(1).upper()
        if roll_match:
            slots.roll_no = int(roll_match.group(1))
        if lvl_match:
            slots.passage_level = int(lvl_match.group(1))

        # Extract candidate student name from remaining non-keyword tokens
        stop_words = set(
            [w.lower() for w in cmd_cfg.get("grade_keywords", [])]
            + [w.lower() for w in cmd_cfg.get("section_keywords", [])]
            + [w.lower() for w in cmd_cfg.get("roll_keywords", [])]
            + [w.lower() for w in cmd_cfg.get("level_keywords", [])]
            + ["number", "नंबर", "का", "की", "नाम", "name"]
        )
        name_tokens = []
        for tok in norm.split():
            clean_t = re.sub(r"[^a-zA-Z\u0900-\u0d7f\u0600-\u06ff]", "", tok)
            if (
                clean_t
                and not clean_t.isdigit()
                and len(clean_t) > 1
                and clean_t.lower() not in stop_words
            ):
                name_tokens.append(clean_t)
        if name_tokens:
            slots.student_name = name_tokens[-1].title() if name_tokens[-1].isascii() else name_tokens[-1]

        missing_core = slots.grade is None or slots.roll_no is None
        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent="SET_STUDENT",
            confidence=0.82 if missing_core else 0.94,
            needs_confirmation=missing_core,
            confirmation_prompt="Confirm class and roll number?" if missing_core else None,
            slots=slots,
        )

    # 3. Check word-override intents (`APPROVE_WORD`, `MARK_WRONG`, `MARK_OMITTED`)
    override_intent: TeacherCommandIntent | None = None
    matched_trigger_words: set[str] = set()
    for intent_key, intent_enum in (
        ("approve_word", "APPROVE_WORD"),
        ("mark_wrong", "MARK_WRONG"),
        ("mark_omitted", "MARK_OMITTED"),
    ):
        phrases = intents_cfg.get(intent_key, [])
        for p in phrases:
            if p.lower() in lower:
                override_intent = intent_enum  # type: ignore[assignment]
                matched_trigger_words.update(p.lower().split())

    if override_intent:
        filler_cmd_words = matched_trigger_words | {
            "word", "tha", "thi", "the", "karo", "please", "ko", "शब्द", "था", "बोला", "पढ़ा", "mark",
        }
        query_candidates = [
            t for t in norm.split() if normalize_token(t, pack) and t.lower() not in filler_cmd_words
        ]
        target_query = query_candidates[0] if query_candidates else ""
        slots.target_word_query = target_query

        if active_words and target_query:
            # Prefer non-correct words when approving, or all words when marking wrong
            all_attempted = [w for w in active_words if w.status_final != "unattempted"]
            pool = (
                [w for w in all_attempted if w.status_final != "correct"]
                if override_intent == "APPROVE_WORD"
                else all_attempted
            )
            if not pool:
                pool = all_attempted

            scored = sorted(
                [(phon_distance(target_query, w.expected, pack), w) for w in pool],
                key=lambda pair: pair[0],
            )
            if (not scored or scored[0][0] > 0.45) and len(pool) < len(all_attempted):
                scored = sorted(
                    [(phon_distance(target_query, w.expected, pack), w) for w in all_attempted],
                    key=lambda pair: pair[0],
                )
            if scored and scored[0][0] <= 0.60:
                best_d, best_w = scored[0]
                if len(scored) >= 2 and (scored[1][0] - best_d) < 0.20 and scored[1][0] <= 0.55:
                    slots.ambiguous_candidates = [
                        AmbiguousCandidate(idx=scored[0][1].idx, expected=scored[0][1].expected, distance=best_d),
                        AmbiguousCandidate(idx=scored[1][1].idx, expected=scored[1][1].expected, distance=scored[1][0]),
                    ]
                    return CommandParseResult(
                        raw_text=raw_text,
                        normalized_text=norm,
                        detected_lang=lang_code,
                        intent=override_intent,
                        confidence=0.72,
                        needs_confirmation=True,
                        confirmation_prompt=f"Did you mean '{scored[0][1].expected}' or '{scored[1][1].expected}'?",
                        slots=slots,
                    )
                slots.matched_word_indices = [best_w.idx]
                return CommandParseResult(
                    raw_text=raw_text,
                    normalized_text=norm,
                    detected_lang=lang_code,
                    intent=override_intent,
                    confidence=round(max(0.78, 1.0 - best_d * 0.4), 2),
                    needs_confirmation=False,
                    slots=slots,
                )

        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent=override_intent,
            confidence=0.68,
            needs_confirmation=True,
            confirmation_prompt="Tap the word chip you want to update.",
            slots=slots,
        )

    if _match_phrase(lower, intents_cfg.get("save", [])):
        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent="SAVE",
            confidence=0.93,
            slots=slots,
        )

    if _match_phrase(lower, intents_cfg.get("start_reading", [])):
        return CommandParseResult(
            raw_text=raw_text,
            normalized_text=norm,
            detected_lang=lang_code,
            intent="START_READING",
            confidence=0.92,
            slots=slots,
        )

    return CommandParseResult(
        raw_text=raw_text,
        normalized_text=norm,
        detected_lang=lang_code,
        intent="UNKNOWN",
        confidence=0.25,
        needs_confirmation=True,
        confirmation_prompt="Try saying student class & roll, or '<word> sahi bola approve'.",
        slots=slots,
    )
