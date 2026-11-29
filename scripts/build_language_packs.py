#!/usr/bin/env python3
"""
Deterministic Language Pack Builder for VaaniNIPUN (MOD-02).
Generates 12 NFC-normalized, schema-valid Indian language packs:
- Tier A (Prototype + Production Core): hi-IN, en-IN, ta-IN, te-IN, bn-IN, mr-IN
- Tier B (Finale + Multi-State Scale): kn-IN, ml-IN, gu-IN, pa-IN, or-IN, ur-IN (RTL)

All passages are 100% original classroom stories authored specifically for VaaniNIPUN
(zero textbook or third-party copyright overlap).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.nipun_passages_v2 import PASSAGE_BANK_V2

PACKS_DIR = ROOT / "packs"
WEB_PUBLIC_PACKS_DIR = ROOT / "apps" / "web" / "public" / "packs"
LAKSHYA_REF_PATH = ROOT / "docs" / "nipun_reference" / "lakshya.reference.json"

VIRAMAS = {
    "\u094d",  # Devanagari
    "\u09cd",  # Bengali
    "\u0a4d",  # Gurmukhi
    "\u0acd",  # Gujarati
    "\u0b4d",  # Odia
    "\u0bcd",  # Tamil
    "\u0c4d",  # Telugu
    "\u0ccd",  # Kannada
    "\u0d4d",  # Malayalam
}


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def segment_aksharas(word: str) -> list[str]:
    """Segment an Indic or Latin word into orthographic akshara clusters."""
    w = re.sub(r"[.,!?;:।॥؟،\"'()\[\]\-—]", "", nfc(word))
    if not w:
        return []
    clusters: list[str] = []
    current = ""
    chars = list(w)
    i = 0
    while i < len(chars):
        ch = chars[i]
        cat = unicodedata.category(ch)
        if not current:
            current = ch
        elif cat.startswith("M") or ch in ("\u200d", "\u200c"):
            current += ch
            if ch in VIRAMAS and i + 1 < len(chars):
                i += 1
                current += chars[i]
        elif current and current[-1] in VIRAMAS:
            current += ch
        else:
            clusters.append(current)
            current = ch
        i += 1
    if current:
        clusters.append(current)
    return clusters


def has_conjunct(akshara: str) -> bool:
    return any(v in akshara for v in VIRAMAS) and len(akshara) >= 3


def compute_passage_stats(text: str) -> tuple[list[str], int, int, float, list[int], list[int]]:
    clean = nfc(text.strip())
    raw_tokens = [t for t in clean.split() if t]
    total_aksharas = 0
    conjunct_aksharas = 0
    phrase_breaks: list[int] = []
    line_breaks: list[int] = []
    for idx, tok in enumerate(raw_tokens):
        aks = segment_aksharas(tok)
        total_aksharas += max(1, len(aks))
        conjunct_aksharas += sum(1 for a in aks if has_conjunct(a))
        if any(tok.endswith(p) for p in (".", ",", "?", "!", "।", "؟", "،", ";")):
            phrase_breaks.append(idx)
        if (idx + 1) % 8 == 0 and idx + 1 < len(raw_tokens):
            line_breaks.append(idx)
    ratio = round(conjunct_aksharas / max(1, total_aksharas), 3)
    return raw_tokens, len(raw_tokens), total_aksharas, ratio, phrase_breaks, line_breaks


def build_simulator_profile(
    label: str,
    description: str,
    raw_tokens: list[str],
    miscues: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """
    Construct realistic classroom reading timeline with speech segments, pauses,
    omissions, substitutions, self-corrections, repetitions, and borderline GOP scores.
    """
    words_out: list[dict[str, Any]] = []
    segments: list[dict[str, int]] = []
    cursor_ms = 320
    seg_start = cursor_ms

    def strip_punct(w: str) -> str:
        return re.sub(r"[.,!?;:।॥؟،\"'()\[\]\-—]", "", nfc(w))

    for idx, tok in enumerate(raw_tokens):
        clean_w = strip_punct(tok)
        aks_len = max(1, len(segment_aksharas(clean_w)))
        dur_ms = 260 + aks_len * 115
        spec = miscues.get(idx, {"kind": "correct"})
        kind = spec["kind"]

        if spec.get("pause_before_ms"):
            if cursor_ms > seg_start:
                segments.append({"start_ms": seg_start, "end_ms": cursor_ms})
            cursor_ms += int(spec["pause_before_ms"])
            seg_start = cursor_ms

        if kind == "omitted":
            continue
        elif kind == "self_corrected":
            wrong = nfc(spec["attempt"])
            words_out.append({
                "text": wrong,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + 310,
                "gop_score": 0.44,
            })
            cursor_ms += 420
            words_out.append({
                "text": clean_w,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms,
                "gop_score": 0.89,
            })
            cursor_ms += dur_ms + 90
        elif kind == "repetition":
            words_out.append({
                "text": clean_w,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms - 40,
                "gop_score": 0.86,
            })
            cursor_ms += dur_ms + 70
            words_out.append({
                "text": clean_w,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms,
                "gop_score": 0.91,
            })
            cursor_ms += dur_ms + 85
        elif kind == "substituted":
            heard = nfc(spec["heard"])
            words_out.append({
                "text": heard,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms,
                "gop_score": spec.get("gop_score", 0.31),
            })
            cursor_ms += dur_ms + 95
        elif kind == "uncertain":
            heard = nfc(spec.get("heard", clean_w))
            words_out.append({
                "text": heard,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms + 60,
                "gop_score": spec.get("gop_score", 0.51),
            })
            cursor_ms += dur_ms + 140
        else:
            words_out.append({
                "text": clean_w,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms,
                "gop_score": spec.get("gop_score", 0.93),
            })
            cursor_ms += dur_ms + 80

        if any(tok.endswith(p) for p in (".", "।", "?", "!", "؟")):
            if cursor_ms > seg_start:
                segments.append({"start_ms": seg_start, "end_ms": cursor_ms - 80})
            cursor_ms += 360
            seg_start = cursor_ms

    if words_out and cursor_ms > seg_start:
        segments.append({"start_ms": seg_start, "end_ms": words_out[-1]["end_ms"]})

    transcript = " ".join(w["text"] for w in words_out)
    total_dur = (words_out[-1]["end_ms"] + 250) if words_out else 1000
    return {
        "label": label,
        "description": description,
        "duration_ms": total_dur,
        "transcript": transcript,
        "words": words_out,
        "segments": segments,
    }


COMMON_PHONEME_FEATURES: dict[str, dict[str, Any]] = {
    "a": {"symbol": "a", "type": "vowel", "place": 0.5, "manner": 1.0, "voiced": 1, "length": 0},
    "aa": {"symbol": "aa", "type": "vowel", "place": 0.5, "manner": 1.0, "voiced": 1, "length": 1},
    "i": {"symbol": "i", "type": "vowel", "place": 0.1, "manner": 0.9, "voiced": 1, "length": 0},
    "ii": {"symbol": "ii", "type": "vowel", "place": 0.1, "manner": 0.9, "voiced": 1, "length": 1},
    "u": {"symbol": "u", "type": "vowel", "place": 0.9, "manner": 0.9, "voiced": 1, "length": 0},
    "uu": {"symbol": "uu", "type": "vowel", "place": 0.9, "manner": 0.9, "voiced": 1, "length": 1},
    "e": {"symbol": "e", "type": "vowel", "place": 0.25, "manner": 0.95, "voiced": 1, "length": 1},
    "o": {"symbol": "o", "type": "vowel", "place": 0.75, "manner": 0.95, "voiced": 1, "length": 1},
    "k": {"symbol": "k", "type": "consonant", "place": 0.85, "manner": 0.1, "voiced": 0, "length": 0},
    "kh": {"symbol": "kh", "type": "consonant", "place": 0.85, "manner": 0.15, "voiced": 0, "length": 1},
    "g": {"symbol": "g", "type": "consonant", "place": 0.85, "manner": 0.1, "voiced": 1, "length": 0},
    "gh": {"symbol": "gh", "type": "consonant", "place": 0.85, "manner": 0.15, "voiced": 1, "length": 1},
    "c": {"symbol": "c", "type": "consonant", "place": 0.65, "manner": 0.25, "voiced": 0, "length": 0},
    "j": {"symbol": "j", "type": "consonant", "place": 0.65, "manner": 0.25, "voiced": 1, "length": 0},
    "T": {"symbol": "T", "type": "consonant", "place": 0.50, "manner": 0.1, "voiced": 0, "length": 0},
    "D": {"symbol": "D", "type": "consonant", "place": 0.50, "manner": 0.1, "voiced": 1, "length": 0},
    "t": {"symbol": "t", "type": "consonant", "place": 0.35, "manner": 0.1, "voiced": 0, "length": 0},
    "th": {"symbol": "th", "type": "consonant", "place": 0.35, "manner": 0.15, "voiced": 0, "length": 1},
    "d": {"symbol": "d", "type": "consonant", "place": 0.35, "manner": 0.1, "voiced": 1, "length": 0},
    "dh": {"symbol": "dh", "type": "consonant", "place": 0.35, "manner": 0.15, "voiced": 1, "length": 1},
    "n": {"symbol": "n", "type": "consonant", "place": 0.35, "manner": 0.45, "voiced": 1, "length": 0},
    "p": {"symbol": "p", "type": "consonant", "place": 0.1, "manner": 0.1, "voiced": 0, "length": 0},
    "ph": {"symbol": "ph", "type": "consonant", "place": 0.1, "manner": 0.18, "voiced": 0, "length": 1},
    "b": {"symbol": "b", "type": "consonant", "place": 0.1, "manner": 0.1, "voiced": 1, "length": 0},
    "bh": {"symbol": "bh", "type": "consonant", "place": 0.1, "manner": 0.18, "voiced": 1, "length": 1},
    "m": {"symbol": "m", "type": "consonant", "place": 0.1, "manner": 0.45, "voiced": 1, "length": 0},
    "y": {"symbol": "y", "type": "consonant", "place": 0.65, "manner": 0.75, "voiced": 1, "length": 0},
    "r": {"symbol": "r", "type": "consonant", "place": 0.45, "manner": 0.65, "voiced": 1, "length": 0},
    "l": {"symbol": "l", "type": "consonant", "place": 0.40, "manner": 0.70, "voiced": 1, "length": 0},
    "v": {"symbol": "v", "type": "consonant", "place": 0.15, "manner": 0.72, "voiced": 1, "length": 0},
    "sh": {"symbol": "sh", "type": "consonant", "place": 0.60, "manner": 0.35, "voiced": 0, "length": 0},
    "s": {"symbol": "s", "type": "consonant", "place": 0.38, "manner": 0.35, "voiced": 0, "length": 0},
    "z": {"symbol": "z", "type": "consonant", "place": 0.38, "manner": 0.35, "voiced": 1, "length": 0},
    "h": {"symbol": "h", "type": "consonant", "place": 0.95, "manner": 0.38, "voiced": 0, "length": 0},
}

ENGLISH_NUMBERS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "twenty one": 21, "twenty two": 22, "twenty three": 23, "twenty four": 24,
    "twenty five": 25, "thirty": 30, "thirty five": 35, "forty": 40,
    "forty five": 45, "forty nine": 49, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
}

HINDI_NUMBERS = {
    **ENGLISH_NUMBERS,
    "शून्य": 0, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15,
    "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19, "बीस": 20,
    "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25,
    "छब्बीस": 26, "सत्ताईस": 27, "अट्ठाईस": 28, "उनतीस": 29, "तीस": 30,
    "इकतीस": 31, "बत्तीस": 32, "तैंतीस": 33, "चौंतीस": 34, "पैंतीस": 35,
    "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38, "उनतालीस": 39, "चालीस": 40,
    "इकतालीस": 41, "बयालीस": 42, "तैंतालीस": 43, "चवालीस": 44, "पैंतालीस": 45,
    "छियालीस": 46, "सैंतालीस": 47, "अड़तालीस": 48, "उनचास": 49, "पचास": 50,
    "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90, "सौ": 100,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "chhah": 6, "saat": 7,
    "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "terah": 13,
    "chaudah": 14, "pandrah": 15, "solah": 16, "unnisa": 19, "bees": 20, "unchaas": 49,
}

BASE_UI_EN = {
    "app.title": "VaaniNIPUN",
    "app.subtitle": "Pan-India NIPUN Reading Observation Studio",
    "nav.brief": "Classroom Brief",
    "nav.assess": "Reading Observation",
    "nav.roster": "Roster & Drill",
    "nav.packs": "Languages & SCERT",
    "nav.privacy": "Privacy & Audit",
    "lang.ui_label": "Teacher UI Language",
    "lang.reading_label": "Child Reading Language",
    "action.start_demo": "Run 1-Click Sample Demo",
    "action.start_reading": "Begin Calm Reading",
    "action.stop_reading": "Finish Reading",
    "action.approve_save": "Teacher Verify & Save Observation",
    "action.print_pdf": "Print HPC Observation PDF",
    "action.export_csv": "Export Observation CSV (Draft Mapping)",
    "action.undo": "Undo Override",
    "action.redo": "Re-record",
    "action.next_student": "Verify & Next Student",
    "status.provisional": "National Reference (Language-Specific Pending)",
    "status.offline_ready": "Offline Ready · Zero Audio Retention Default",
    "metric.wcpm": "Words Correct / Min",
    "metric.accuracy": "Accuracy (Observation)",
    "metric.cadence": "Prosody Cadence",
    "metric.akshara_rate": "Aksharas / Min",
    "review.tap_hint": "Tap any word chip or speak in your language to override",
    "child.calm_prompt": "Read aloud at your own comfortable pace.",
    "ethics.footer": "Stress-free school-based observation aid — teacher decides. Never used for child ranking.",
}

UI_TRANSLATIONS: dict[str, dict[str, str]] = {
    "hi-IN": {
        "app.subtitle": "बहुभाषी मौखिक पठन प्रवाह मंच",
        "nav.brief": "कक्षा सारांश",
        "nav.assess": "नया पठन आकलन",
        "nav.roster": "छात्र सूची व विश्लेषण",
        "nav.packs": "भाषा पैक",
        "nav.privacy": "गोपनीयता व ऑडिट",
        "lang.ui_label": "शिक्षक ऐप भाषा",
        "lang.reading_label": "बच्चे की पठन भाषा",
        "action.start_demo": "नमूना पठन चलाएँ",
        "action.start_reading": "पठन शुरू करें",
        "action.stop_reading": "पठन समाप्त करें",
        "action.approve_save": "पुष्टि करें और सहेजें",
        "action.print_pdf": "रिपोर्ट कार्ड PDF",
        "action.export_csv": "रजिस्टर CSV निर्यात",
        "action.undo": "बदलाव वापस लें",
        "action.redo": "फिर से रिकॉर्ड करें",
        "action.next_student": "अगला विद्यार्थी",
        "status.provisional": "अनंतिम मानक",
        "status.offline_ready": "ऑफ़लाइन तैयार · शून्य ऑडियो संग्रहण",
        "metric.wcpm": "सही शब्द प्रति मिनट",
        "metric.accuracy": "शुद्धता",
        "metric.cadence": "पठन लय",
        "metric.akshara_rate": "अक्षर / मिनट",
        "review.tap_hint": "किसी भी शब्द को टैप करें या बोलकर सुधारें",
        "child.calm_prompt": "आराम से अपनी गति में ज़ोर से पढ़ें।",
        "ethics.footer": "शिक्षण सहायक जाँच — शिक्षक द्वारा सत्यापित।",
    },
    "ta-IN": {
        "app.subtitle": "பன்மொழி வாசிப்புத் திறன் மதிப்பீடு",
        "nav.brief": "வகுப்புச் சுருக்கம்",
        "nav.assess": "புதிய மதிப்பீடு",
        "nav.roster": "மாணவர் பட்டியல்",
        "nav.packs": "மொழித் தொகுப்புகள்",
        "nav.privacy": "தனியுரிமை & தணிக்கை",
        "lang.ui_label": "ஆசிரியர் மொழி",
        "lang.reading_label": "மாணவர் வாசிப்பு மொழி",
        "action.start_demo": "மாதிரி வாசிப்பை இயக்கு",
        "action.start_reading": "வாசிப்பைத் தொடங்கு",
        "action.stop_reading": "வாசிப்பை முடி",
        "action.approve_save": "சரிபார்த்து சேமி",
        "action.print_pdf": "அறிக்கை அட்டை PDF",
        "action.export_csv": "பதிவேடு CSV ஏற்றுமதி",
        "action.undo": "மாற்றத்தை ரத்துசெய்",
        "action.redo": "மீண்டும் பதிவுசெய்",
        "action.next_student": "அடுத்த மாணவர்",
        "status.provisional": "தற்காலிக அளவுகோல்",
        "status.offline_ready": "ஆஃப்லைன் தயார் · குரல் சேமிப்பு இல்லை",
        "metric.wcpm": "நிமிடத்திற்கு சரியான சொற்கள்",
        "metric.accuracy": "துல்லியம்",
        "metric.cadence": "வாசிப்பு ஓட்டம்",
        "metric.akshara_rate": "எழுத்துகள் / நிமிடம்",
        "review.tap_hint": "சொல்லைத் தட்டி அல்லது குரல் மூலம் திருத்தவும்",
        "child.calm_prompt": "அமைதியாக உங்கள் வேகத்தில் சத்தமாக வாசியுங்கள்.",
        "ethics.footer": "கற்றல் துணை மதிப்பீடு — ஆசிரியர் உறுதிப்படுத்தியது.",
    },
    "te-IN": {
        "app.subtitle": "బహుభాషా పఠన ధారాళత మూల్యాంకనం",
        "nav.brief": "తరగతి సారాంశం",
        "nav.assess": "కొత్త మూల్యాంకనం",
        "nav.roster": "విద్యార్థుల జాబితా",
        "nav.packs": "భాషా ప్యాక్‌లు",
        "nav.privacy": "గోప్యత & ఆడిట్",
        "lang.ui_label": "ఉపాధ్యాయ భాష",
        "lang.reading_label": "విద్యార్థి పఠన భాష",
        "action.start_demo": "నమూనా పఠనం నడపండి",
        "action.start_reading": "చదవడం ప్రారంభించండి",
        "action.stop_reading": "చదవడం ఆపండి",
        "action.approve_save": "ధృవీకరించి భద్రపరచు",
        "child.calm_prompt": "ప్రశాంతంగా మీ వేగంతో పైకి చదవండి.",
    },
    "bn-IN": {
        "app.subtitle": "বহুভাষিক মৌখিক পঠন সাবলীলতা মূল্যায়ন",
        "nav.brief": "শ্রেণি সংক্ষেপ",
        "nav.assess": "নতুন মূল্যায়ন",
        "nav.roster": "শিক্ষার্থী তালিকা",
        "nav.packs": "ভাষা প্যাক",
        "nav.privacy": "গোপনীয়তা ও অডিট",
        "lang.ui_label": "শিক্ষকের ভাষা",
        "lang.reading_label": "শিক্ষার্থীর পঠন ভাষা",
        "action.start_demo": "নমুনা পঠন চালান",
        "action.start_reading": "পড়া শুরু করুন",
        "action.stop_reading": "পড়া শেষ করুন",
        "action.approve_save": "যাচাই করে সংরক্ষণ করুন",
        "child.calm_prompt": "নিজের স্বাভাবিক গতিতে স্পষ্টভাবে পড়ো।",
    },
    "mr-IN": {
        "app.subtitle": "बहुभाषिक प्रकट वाचन ओघ मूल्यांकन",
        "nav.brief": "वर्ग आढावा",
        "nav.assess": "नवीन चाचणी",
        "nav.roster": "विद्यार्थी यादी",
        "nav.packs": "भाषा संच",
        "nav.privacy": "गोपनीयता व नोंद",
        "lang.ui_label": "शिक्षक भाषा",
        "lang.reading_label": "विद्यार्थी वाचन भाषा",
        "action.start_demo": "नमुना वाचन चालवा",
        "action.start_reading": "वाचन सुरू करा",
        "action.stop_reading": "वाचन थांबवा",
        "action.approve_save": "तपासून जतन करा",
        "child.calm_prompt": "शांतपणे आपल्या वेगाने मोठ्याने वाचा.",
    },
    "ur-IN": {
        "app.subtitle": "کثیر لسانی زبانی مطالعہ روانی جائزہ",
        "nav.brief": "جماعت کا خلاصہ",
        "nav.assess": "نیا جائزہ",
        "nav.roster": "طلبہ کی فہرست",
        "nav.packs": "زبان پیک",
        "nav.privacy": "رازداری اور آڈٹ",
        "lang.ui_label": "استاد کی زبان",
        "lang.reading_label": "طالب علم کی زبان",
        "action.start_demo": "نمونہ مطالعہ چلائیں",
        "action.start_reading": "پڑھنا شروع کریں",
        "action.stop_reading": "پڑھنا مکمل کریں",
        "action.approve_save": "تصدیق کریں اور محفوظ کریں",
        "child.calm_prompt": "اطمینان سے اپنی رفتار میں بلند آواز سے پڑھیں۔",
    },
}


def make_numeral_map(zero_codepoint: int) -> dict[str, str]:
    return {chr(zero_codepoint + d): str(d) for d in range(10)}


PACK_SPECS: list[dict[str, Any]] = [
    {
        "code": "hi-IN",
        "name": "Hindi",
        "name_native": "हिन्दी",
        "script": "Deva",
        "dir": "ltr",
        "tier": "A",
        "accent_color": "#EA580C",
        "region_label": "Devanagari · NIPUN Core",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": "hi-IN", "whisper": "hi", "mms": "hin", "sarvam": "hi-IN", "bhashini": "hi"},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {
            "क़": "क", "ख़": "ख", "ग़": "ग", "ज़": "ज", "ड़": "ड", "ढ़": "ढ", "फ़": "फ",
            "\u0901": "\u0902",  # chandrabindu -> anusvara
        },
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {
            "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "च": "c", "ज": "j",
            "ट": "T", "ड": "D", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
            "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
            "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
            "ा": "aa", "ि": "i", "ी": "ii", "ु": "u", "ू": "uu", "े": "e", "ो": "o",
        },
        "equivalences": [["सूरज", "सुरज"], ["स्कूल", "सकूल"], ["पानी", "पानि"], ["चिड़िया", "चिडिया"], ["बस्ता", "बसता"]],
        "fillers": ["उम्म", "अं", "हम्म", "अरे", "मतलब"],
        "numbers": HINDI_NUMBERS,
        "approve_cmds": ["सही बोला", "सही पढ़ा", "sahi bola", "sahi bola tha", "approve karo", "ठीक है"],
        "wrong_cmds": ["गलत बोला", "गलत पढ़ा", "galat bola", "mark wrong"],
        "sample_cmds": [
            "कक्षा 3 सेक्शन B रोल नंबर 14 आरव स्तर 2",
            "सूरज सही बोला था approve karo",
            "बगिया गलत पढ़ा mark wrong",
        ],
        "passages": [
            {
                "id": "hi-g2-bazaar",
                "grade": 2,
                "level": 1,
                "title": "सुबह की बगिया",
                "title_en": "Morning Little Garden",
                "text": "सुबह का सूरज निकला। मीना ने लोटा भर पानी लिया। उसने तुलसी और गेंदे के पौधों में पानी डाला। पीली तितली फूल पर आकर बैठी। ठंडी हवा चली तो पत्ते धीरे से झूमे। मीना खुश होकर पाठशाला गई।",
                "comprehension_prompt": "मीना ने पौधों में क्या डाला?",
                "miscues": {
                    2: {"kind": "uncertain", "heard": "सुरज", "gop_score": 0.56},
                    9: {"kind": "self_corrected", "attempt": "तुल"},
                    12: {"kind": "substituted", "heard": "पौधे", "gop_score": 0.34},
                    19: {"kind": "omitted", "pause_before_ms": 3150},
                    25: {"kind": "repetition"},
                },
            },
            {
                "id": "hi-g3-mela",
                "grade": 3,
                "level": 2,
                "title": "गाँव का पुस्तकालय",
                "title_en": "The Village Library",
                "text": "हमारे गाँव के पंचायत भवन में एक छोटा पुस्तकालय खुला है। हर शनिवार बच्चे वहाँ रंगीन कहानियों की किताबें पढ़ने जाते हैं। रवि को अंतरिक्ष और तारों वाली पुस्तक सबसे अच्छी लगी। दीदी ने सबको बारी बारी से कहानी सुनाने का मौका दिया। शाम को सबने अपनी मनपसंद किताब घर ले जाने के लिए नाम लिखवाया।",
                "comprehension_prompt": "रवि को कौन सी पुस्तक सबसे अच्छी लगी?",
                "miscues": {
                    5: {"kind": "uncertain", "heard": "पुस्तकाला", "gop_score": 0.48},
                    14: {"kind": "omitted", "pause_before_ms": 2200},
                    20: {"kind": "self_corrected", "attempt": "अंतर"},
                    31: {"kind": "substituted", "heard": "सुनाया", "gop_score": 0.29},
                },
            },
            {
                "id": "hi-g1-khel",
                "grade": 1,
                "level": 1,
                "title": "लाल गेंद",
                "title_en": "The Red Ball",
                "text": "अमन के पास एक लाल गेंद है। वह आँगन में गेंद उछालता है। छोटी बिल्ली गेंद के पीछे भागी। अमन ज़ोर से हँसा और गेंद पकड़ ली।",
                "comprehension_prompt": "गेंद का रंग कैसा है?",
                "miscues": {
                    8: {"kind": "uncertain", "heard": "आंगन", "gop_score": 0.61},
                    15: {"kind": "omitted"},
                },
            },
        ],
    },
    {
        "code": "en-IN",
        "name": "English (India)",
        "name_native": "English (India)",
        "script": "Latn",
        "dir": "ltr",
        "tier": "A",
        "accent_color": "#2563EB",
        "region_label": "Indian English · Lexicon + Accent Rules",
        "fonts": ["Plus Jakarta Sans", "Noto Sans"],
        "asr": {"webspeech": "en-IN", "whisper": "en", "mms": "eng", "sarvam": "en-IN", "bhashini": "en"},
        "numeral_map": {},
        "canonical_replacements": {},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {
            "th": "d", "ph": "ph", "sh": "sh", "ch": "c", "ck": "k",
            "a": "a", "e": "e", "i": "i", "o": "o", "u": "u",
            "w": "v", "v": "v", "p": "p", "b": "b", "t": "T", "d": "D",
            "k": "k", "c": "k", "g": "g", "m": "m", "n": "n", "r": "r", "l": "l", "s": "s",
        },
        "equivalences": [["water", "vater"], ["three", "tree"], ["this", "dis"], ["west", "vest"], ["forest", "farest"]],
        "fillers": ["uh", "um", "umm", "er", "hmm", "like"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["approve", "mark correct", "sahi bola", "sahi bola tha", "correct word", "approve karo"],
        "wrong_cmds": ["mark wrong", "wrong", "misread", "galat bola"],
        "sample_cmds": [
            "Class 3 section B roll 14 Aarav level 2",
            "Forest sahi bola tha approve karo",
            "Mark lantern wrong",
        ],
        "passages": [
            {
                "id": "en-g3-forest",
                "grade": 3,
                "level": 2,
                "title": "The Monsoon Train",
                "title_en": "The Monsoon Train",
                "text": "Early in the morning, Kavya stood near the quiet station platform with her grandfather. Silver rain fell gently across the green forest behind the hills. Soon the blue train arrived with a warm yellow lantern glowing in front. Kavya waved happily to the friendly guard and stepped inside with her dry school bag.",
                "comprehension_prompt": "Where did Kavya stand with her grandfather?",
                "miscues": {
                    10: {"kind": "omitted", "pause_before_ms": 3250},
                    21: {"kind": "uncertain", "heard": "farest", "gop_score": 0.54},
                    28: {"kind": "self_corrected", "attempt": "ye"},
                    29: {"kind": "substituted", "heard": "lamp", "gop_score": 0.28},
                    35: {"kind": "repetition"},
                },
            },
            {
                "id": "en-g2-kite",
                "grade": 2,
                "level": 1,
                "title": "Paper Boats on the Stream",
                "title_en": "Paper Boats on the Stream",
                "text": "Rohan folded two little paper boats after the afternoon rain stopped. His sister Tara painted bright stars on both sails. They placed the boats carefully on the shallow stream near the banyan tree and watched them float together.",
                "comprehension_prompt": "What did Tara paint on the sails?",
                "miscues": {
                    3: {"kind": "repetition"},
                    16: {"kind": "uncertain", "heard": "careful", "gop_score": 0.49},
                    22: {"kind": "omitted"},
                },
            },
            {
                "id": "en-g4-solar",
                "grade": 4,
                "level": 2,
                "title": "Sunlight on the School Roof",
                "title_en": "Sunlight on the School Roof",
                "text": "Last month, technicians installed six shiny solar panels on the roof of our primary school. During sunny afternoons, the panels turn bright sunlight into clean electricity. Now the ceiling fans spin smoothly and our science corner lamp stays bright even when village power goes off.",
                "comprehension_prompt": "What do the solar panels turn sunlight into?",
                "miscues": {
                    3: {"kind": "uncertain", "heard": "teknishans", "gop_score": 0.52},
                    19: {"kind": "substituted", "heard": "electric", "gop_score": 0.36},
                    25: {"kind": "self_corrected", "attempt": "smu"},
                },
            },
        ],
    },
    {
        "code": "ta-IN",
        "name": "Tamil",
        "name_native": "தமிழ்",
        "script": "Taml",
        "dir": "ltr",
        "tier": "A",
        "accent_color": "#059669",
        "region_label": "Tamil Script · Positional Voicing Aware",
        "fonts": ["Noto Sans Tamil", "Plus Jakarta Sans"],
        "asr": {"webspeech": "ta-IN", "whisper": "ta", "mms": "tam", "sarvam": "ta-IN", "bhashini": "ta"},
        "numeral_map": make_numeral_map(0x0BE6),
        "canonical_replacements": {},
        "schwa_deletion": False,
        "positional_voicing": True,
        "g2p": {
            "க": "k", "ச": "c", "ட": "T", "த": "t", "ப": "p", "ற": "r",
            "ங": "n", "ஞ": "n", "ண": "n", "ந": "n", "ம": "m", "ன": "n",
            "ய": "y", "ர": "r", "ல": "l", "வ": "v", "ழ": "l", "ள": "l",
            "ா": "aa", "ி": "i", "ீ": "ii", "ு": "u", "ூ": "uu", "ெ": "e", "ே": "e", "ொ": "o", "ோ": "o",
        },
        "equivalences": [["பழம்", "பலம்"], ["மழை", "மலை"], ["குளம்", "குலம்"], ["பள்ளி", "பல்லி"]],
        "fillers": ["அம்", "உம்", "அது"],
        "numbers": {
            **ENGLISH_NUMBERS,
            "ஒன்று": 1, "இரண்டு": 2, "மூன்று": 3, "நான்கு": 4, "ஐந்து": 5,
            "ஆறு": 6, "ஏழு": 7, "எட்டு": 8, "ஒன்பது": 9, "பத்து": 10,
            "பன்னிரண்டு": 12, "பதினான்கு": 14, "இருபது": 20, "முப்பது": 30, "நாற்பது": 40,
        },
        "approve_cmds": ["சரி", "சரியாக வாசித்தார்", "sari", "approve", "sahi bola"],
        "wrong_cmds": ["தவறு", "thavaru", "mark wrong"],
        "sample_cmds": [
            "வகுப்பு 3 பிரிவு A எண் 12 கவின் நிலை 2",
            "மழை சரி approve",
        ],
        "passages": [
            {
                "id": "ta-g2-mazhai",
                "grade": 2,
                "level": 1,
                "title": "முதல் மழைத் துளி",
                "title_en": "First Raindrop",
                "text": "வானத்தில் கருமேகம் திரண்டது. குளிர்ந்த காற்று மெதுவாக வீசியது. நிலா தன் சிறிய குடையை எடுத்துக் கொண்டாள். தோட்டத்தில் மயில் தோகை விரித்து ஆடியது. மழை நின்றதும் வானவில் அழகாகத் தெரிந்தது.",
                "comprehension_prompt": "நிலா எதை எடுத்துக் கொண்டாள்?",
                "miscues": {
                    4: {"kind": "uncertain", "heard": "குலிர்ந்த", "gop_score": 0.55},
                    10: {"kind": "self_corrected", "attempt": "குடை"},
                    15: {"kind": "omitted", "pause_before_ms": 3100},
                    19: {"kind": "substituted", "heard": "வானம்", "gop_score": 0.33},
                },
            },
            {
                "id": "ta-g3-chola",
                "grade": 3,
                "level": 2,
                "title": "பள்ளித் தோட்டம்",
                "title_en": "The School Garden",
                "text": "எங்கள் தொடக்கப் பள்ளியில் ஒரு பசுமையான காய்கறித் தோட்டம் உள்ளது. மாணவர்கள் தினமும் காலையில் செடிகளுக்குத் தண்ணீர் ஊற்றுவார்கள். இந்த வாரம் தக்காளி மற்றும் வெண்டைக்காய் செடிகளில் பூக்கள் மலர்ந்துள்ளன. சமையல் அக்கா புதிய காய்கறிகளைப் பறித்து மதிய உணவில் சேர்த்தார்.",
                "comprehension_prompt": "மாணவர்கள் காலையில் என்ன செய்வார்கள்?",
                "miscues": {
                    5: {"kind": "uncertain", "heard": "காய்கரி", "gop_score": 0.51},
                    11: {"kind": "omitted"},
                    17: {"kind": "repetition"},
                },
            },
        ],
    },
    {
        "code": "te-IN",
        "name": "Telugu",
        "name_native": "తెలుగు",
        "script": "Telu",
        "dir": "ltr",
        "tier": "A",
        "accent_color": "#4F46E5",
        "region_label": "Telugu Script · Akshara Density Tracked",
        "fonts": ["Noto Sans Telugu", "Plus Jakarta Sans"],
        "asr": {"webspeech": "te-IN", "whisper": "te", "mms": "tel", "sarvam": "te-IN", "bhashini": "te"},
        "numeral_map": make_numeral_map(0x0C66),
        "canonical_replacements": {},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"క": "k", "గ": "g", "చ": "c", "జ": "j", "ట": "T", "డ": "D", "త": "t", "ద": "d", "న": "n", "ప": "p", "బ": "b", "మ": "m", "య": "y", "ర": "r", "ల": "l", "వ": "v", "స": "s", "హ": "h"},
        "equivalences": [["పాఠశాల", "పాటశాల"], ["వర్షం", "వరసం"]],
        "fillers": ["అమ్", "ఉమ్", "అంటే"],
        "numbers": {**ENGLISH_NUMBERS, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "పది": 10, "ఇరవై": 20},
        "approve_cmds": ["సరి", "సరిగ్గా చదివాడు", "approve", "sahi bola"],
        "wrong_cmds": ["తప్పు", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 10 Sai level 1", "పాఠశాల సరి approve"],
        "passages": [
            {
                "id": "te-g2-cheruvu",
                "grade": 2,
                "level": 1,
                "title": "చెరువు గట్టున",
                "title_en": "By the Village Pond",
                "text": "మా ఊరి చివర పెద్ద చెరువు ఉంది. ఉదయాన్నే తెల్లని కొంగలు నీటిలో చేపల కోసం చూస్తాయి. చరణ్ తన తాతయ్యతో కలిసి చెరువు గట్టున నడిచాడు. చల్లని గాలికి తామర పూలు మెల్లగా ఊగాయి. సాయంత్రం పక్షులు గూళ్లకు తిరిగి వెళ్లాయి.",
                "comprehension_prompt": "చరణ్ ఎవరితో కలిసి నడిచాడు?",
                "miscues": {
                    8: {"kind": "uncertain", "heard": "కొంగ", "gop_score": 0.50},
                    16: {"kind": "omitted", "pause_before_ms": 3050},
                    21: {"kind": "self_corrected", "attempt": "తామ"},
                },
            },
            {
                "id": "te-g3-pustakam",
                "grade": 3,
                "level": 2,
                "title": "కొత్త బొమ్మల పుస్తకం",
                "title_en": "The New Picture Book",
                "text": "శనివారం పాఠశాలలో ఉపాధ్యాయురాలు పిల్లలకు రంగురంగుల బొమ్మల పుస్తకాలు పంచారు. అనన్య ఏనుగు మరియు కుందేలు కథను ఆసక్తిగా చదివింది. కథలోని ప్రతి పేజీలో అందమైన అడవి చిత్రాలు ఉన్నాయి. తరగతిలోని పిల్లలందరూ చప్పట్లు కొట్టి ఆనందించారు.",
                "comprehension_prompt": "అనన్య ఏ కథను చదివింది?",
                "miscues": {
                    5: {"kind": "substituted", "heard": "బొమ్మ", "gop_score": 0.35},
                    12: {"kind": "repetition"},
                },
            },
        ],
    },
    {
        "code": "bn-IN",
        "name": "Bengali",
        "name_native": "বাংলা",
        "script": "Beng",
        "dir": "ltr",
        "tier": "A",
        "accent_color": "#DC2626",
        "region_label": "Bengali Script · Inherent Vowel Normalized",
        "fonts": ["Noto Sans Bengali", "Plus Jakarta Sans"],
        "asr": {"webspeech": "bn-IN", "whisper": "bn", "mms": "ben", "sarvam": "bn-IN", "bhashini": "bn"},
        "numeral_map": make_numeral_map(0x09E6),
        "canonical_replacements": {"ড়": "ড", "ঢ়": "ঢ", "য়": "য"},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "চ": "c", "জ": "j", "ট": "T", "ড": "D", "ত": "t", "দ": "d", "ন": "n", "প": "p", "ব": "b", "ভ": "bh", "ম": "m", "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh", "স": "sh", "হ": "h"},
        "equivalences": [["পাখি", "পাখী"], ["বাড়ি", "বাড়ী"], ["সকাল", "শকাল"]],
        "fillers": ["উম্ম", "আরে", "মানে"],
        "numbers": {**ENGLISH_NUMBERS, "এক": 1, "দুই": 2, "তিন": 3, "চার": 4, "পাঁচ": 5, "দশ": 10, "কুড়ি": 20},
        "approve_cmds": ["ঠিক পড়েছে", "সঠিক", "approve", "sahi bola"],
        "wrong_cmds": ["ভুল", "mark wrong"],
        "sample_cmds": ["Class 2 section B roll 8 Riya level 1", "সকাল ঠিক পড়েছে approve"],
        "passages": [
            {
                "id": "bn-g2-nodi",
                "grade": 2,
                "level": 1,
                "title": "নদীর ধারে সকাল",
                "title_en": "Morning by the River",
                "text": "ভোরবেলা আকাশে হালকা রোদ উঠেছে। অয়ন তার দিদির সাথে নদীর ঘাটে গেল। সাদা বক জলের ধারে চুপচাপ দাঁড়িয়ে আছে। মাঝি ছোট নৌকা নিয়ে ওপারে চলেছে। ঠান্ডা হাওয়ায় কাশফুল দুলতে লাগল।",
                "comprehension_prompt": "অয়ন কার সাথে নদীর ঘাটে গেল?",
                "miscues": {
                    3: {"kind": "uncertain", "heard": "রোদটা", "gop_score": 0.53},
                    14: {"kind": "omitted", "pause_before_ms": 3100},
                    20: {"kind": "self_corrected", "attempt": "নৌ"},
                },
            },
            {
                "id": "bn-g3-mela",
                "grade": 3,
                "level": 2,
                "title": "বইমেলার আনন্দ",
                "title_en": "Joy of the Book Fair",
                "text": "শীতের দুপুরে আমাদের স্কুলের মাঠে ছোটদের বইমেলা বসেছে। চারদিকে রঙিন পতাকা আর ছবির বই সাজানো রয়েছে। তিতলি বিজ্ঞানের একটি মজার বই কিনে খুব খুশি হলো। শিক্ষিকা সবাইকে প্রতিদিন একটি করে গল্প পড়তে বললেন।",
                "comprehension_prompt": "তিতলি কীসের বই কিনল?",
                "miscues": {
                    9: {"kind": "substituted", "heard": "পতাকাগুলো", "gop_score": 0.34},
                    16: {"kind": "uncertain", "heard": "বিগান", "gop_score": 0.47},
                },
            },
        ],
    },
    {
        "code": "mr-IN",
        "name": "Marathi",
        "name_native": "मराठी",
        "script": "Deva",
        "dir": "ltr",
        "tier": "A",
        "accent_color": "#D97706",
        "region_label": "Balbodh Devanagari · Retroflex ळ Aware",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": "mr-IN", "whisper": "mr", "mms": "mar", "sarvam": "mr-IN", "bhashini": "mr"},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {"\u0901": "\u0902"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"क": "k", "ग": "g", "च": "c", "ज": "j", "ट": "T", "ड": "D", "त": "t", "द": "d", "न": "n", "प": "p", "ब": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v", "श": "sh", "स": "s", "ह": "h"},
        "equivalences": [["शाळा", "शाला"], ["पाणी", "पानी"], ["फूल", "फुल"]],
        "fillers": ["अं", "हं", "म्हणजे"],
        "numbers": {**HINDI_NUMBERS, "एक": 1, "दोन": 2, "तीन": 3, "चार": 4, "पाच": 5, "दहा": 10, "वीस": 20},
        "approve_cmds": ["बरोबर वाचले", "छान", "approve", "sahi bola"],
        "wrong_cmds": ["चूक", "mark wrong"],
        "sample_cmds": ["इयत्ता 3 तुकडी A क्रमांक 11 स्वरा", "शाळा बरोबर वाचले approve"],
        "passages": [
            {
                "id": "mr-g2-shala",
                "grade": 2,
                "level": 1,
                "title": "आमची परसबाग",
                "title_en": "Our Kitchen Garden",
                "text": "आमच्या शाळेच्या मागे एक सुंदर परसबाग आहे. मुलांनी तिथे मेथी आणि कोथिंबीर लावली आहे. रोज सकाळी आम्ही झाडांना झारीने पाणी देतो. हिरवीगार पाने पाहून बाईंना खूप आनंद झाला.",
                "comprehension_prompt": "मुलांनी परसबागेत काय लावले आहे?",
                "miscues": {
                    5: {"kind": "uncertain", "heard": "परसबाघ", "gop_score": 0.52},
                    11: {"kind": "omitted", "pause_before_ms": 3000},
                    19: {"kind": "uncertain", "heard": "पानी", "gop_score": 0.58},
                },
            },
            {
                "id": "mr-g3-paus",
                "grade": 3,
                "level": 2,
                "title": "पहिला पाऊस",
                "title_en": "The First Rain",
                "text": "दुपारी आभाळात काळे ढग जमा झाले आणि गार वारा सुटला. थोड्याच वेळात टपोरे थेंब मातीवर पडू लागले. अंगणात मातीचा छान सुगंध पसरला. प्रणव आणि सईने कागदाच्या होड्या बनवून पाण्यात सोडल्या.",
                "comprehension_prompt": "प्रणव आणि सईने कशाच्या होड्या बनवल्या?",
                "miscues": {
                    11: {"kind": "self_corrected", "attempt": "टपो"},
                    24: {"kind": "substituted", "heard": "होडी", "gop_score": 0.35},
                },
            },
        ],
    },
    # ---------------- TIER B LANGUAGES ----------------
    {
        "code": "kn-IN",
        "name": "Kannada",
        "name_native": "ಕನ್ನಡ",
        "script": "Knda",
        "dir": "ltr",
        "tier": "B",
        "accent_color": "#9333EA",
        "region_label": "Kannada Script · Ottakshara Tracked",
        "fonts": ["Noto Sans Kannada", "Plus Jakarta Sans"],
        "asr": {"webspeech": "kn-IN", "whisper": "kn", "mms": "kan", "sarvam": "kn-IN", "bhashini": "kn"},
        "numeral_map": make_numeral_map(0x0CE6),
        "canonical_replacements": {},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"ಕ": "k", "ಗ": "g", "ಚ": "c", "ಜ": "j", "ಟ": "T", "ಡ": "D", "ತ": "t", "ದ": "d", "ನ": "n", "ಪ": "p", "ಬ": "b", "ಮ": "m", "ಯ": "y", "ರ": "r", "ಲ": "l", "ವ": "v", "ಸ": "s", "ಹ": "h"},
        "equivalences": [["ಶಾಲೆ", "ಸಾಲೆ"], ["ಮಳೆ", "ಮಲೆ"]],
        "fillers": ["ಅಮ್", "ಹ್ಮ್"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ಸರಿ", "approve", "sahi bola"],
        "wrong_cmds": ["ತಪ್ಪು", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 7 किरण", "ಮಳೆ ಸರಿ approve"],
        "passages": [
            {
                "id": "kn-g2-male",
                "grade": 2,
                "level": 1,
                "title": "ಚಿಟ್ಟೆಯ ತೋಟ",
                "title_en": "Butterfly Garden",
                "text": "ಬೆಳಿಗ್ಗೆ ಬಿಸಿಲು ಮೆಲ್ಲಗೆ ಮೂಡಿತು. ಕಾವೇರಿ ತನ್ನ ಮನೆಯ ಮುಂದಿನ ಹೂವಿನ ಗಿಡಗಳಿಗೆ ನೀರು ಹಾಕಿದಳು. ಬಣ್ಣದ ಚಿಟ್ಟೆ ಮಲ್ಲಿಗೆ ಹೂವಿನ ಮೇಲೆ ಕುಳಿತಿತು. ತಂಪಾದ ಗಾಳಿ ಬೀಸಿದಾಗ ಎಲೆಗಳು ಅಲುಗಾಡಿದವು.",
                "comprehension_prompt": "ಕಾವೇರಿ ಗಿಡಗಳಿಗೆ ಏನು ಹಾಕಿದಳು?",
                "miscues": {
                    8: {"kind": "uncertain", "heard": "ಹೂವಿನಾ", "gop_score": 0.54},
                    14: {"kind": "omitted", "pause_before_ms": 3100},
                },
            }
        ],
    },
    {
        "code": "ml-IN",
        "name": "Malayalam",
        "name_native": "മലയാളം",
        "script": "Mlym",
        "dir": "ltr",
        "tier": "B",
        "accent_color": "#0D9488",
        "region_label": "Malayalam Script · Chillaksharam Aware",
        "fonts": ["Noto Sans Malayalam", "Plus Jakarta Sans"],
        "asr": {"webspeech": "ml-IN", "whisper": "ml", "mms": "mal", "sarvam": "ml-IN", "bhashini": "ml"},
        "numeral_map": make_numeral_map(0x0D66),
        "canonical_replacements": {},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"ക": "k", "ഗ": "g", "ച": "c", "ജ": "j", "ട": "T", "ഡ": "D", "ത": "t", "ദ": "d", "ന": "n", "പ": "p", "ബ": "b", "മ": "m", "യ": "y", "ര": "r", "ല": "l", "വ": "v", "സ": "s", "ഹ": "h"},
        "equivalences": [["മഴ", "മല"]],
        "fillers": ["അം", "ഉം"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ശരി", "approve", "sahi bola"],
        "wrong_cmds": ["തെറ്റ്", "mark wrong"],
        "sample_cmds": ["Class 2 section A roll 5 Meera", "മഴ ശരി approve"],
        "passages": [
            {
                "id": "ml-g2-puzha",
                "grade": 2,
                "level": 1,
                "title": "പുഴയോരത്തെ പ്രഭാതം",
                "title_en": "Morning by the Stream",
                "text": "രാവിലെ ഇളം വെയിൽ മുറ്റത്ത് പരന്നു. അനു മുത്തച്ഛന്റെ കൂടെ പുഴയോരത്തേക്ക് നടന്നു. തെളിഞ്ഞ വെള്ളത്തിൽ ചെറിയ മീനുകൾ നീന്തിക്കളിച്ചു. മാവിന്റെ കൊമ്പിൽ കുയിൽ മധുരമായി പാടി.",
                "comprehension_prompt": "അനു ആരുടെ കൂടെയാണ് നടന്നത്?",
                "miscues": {
                    6: {"kind": "self_corrected", "attempt": "മുത്ത"},
                    12: {"kind": "omitted", "pause_before_ms": 2950},
                },
            }
        ],
    },
    {
        "code": "gu-IN",
        "name": "Gujarati",
        "name_native": "ગુજરાતી",
        "script": "Gujr",
        "dir": "ltr",
        "tier": "B",
        "accent_color": "#E11D48",
        "region_label": "Gujarati Script · Shirorekha-Free FLN",
        "fonts": ["Noto Sans Gujarati", "Plus Jakarta Sans"],
        "asr": {"webspeech": "gu-IN", "whisper": "gu", "mms": "guj", "sarvam": "gu-IN", "bhashini": "gu"},
        "numeral_map": make_numeral_map(0x0AE6),
        "canonical_replacements": {},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"ક": "k", "ગ": "g", "ચ": "c", "જ": "j", "ટ": "T", "ડ": "D", "ત": "t", "દ": "d", "ન": "n", "પ": "p", "બ": "b", "મ": "m", "ય": "y", "ર": "r", "લ": "l", "વ": "v", "સ": "s", "હ": "h"},
        "equivalences": [["પાણી", "પાની"], ["શાળા", "શાલા"]],
        "fillers": ["અં", "હમ્મ"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["સાચું", "approve", "sahi bola"],
        "wrong_cmds": ["ખોટું", "mark wrong"],
        "sample_cmds": ["Class 2 section B roll 9 Dev", "શાળા સાચું approve"],
        "passages": [
            {
                "id": "gu-g2-baug",
                "grade": 2,
                "level": 1,
                "title": "નિશાળનો બગીચો",
                "title_en": "School Garden",
                "text": "અમારી નિશાળમાં એક સુંદર બગીચો છે. સવારે બાળકો છોડને નિયમિત પાણી પાય છે. ગુલાબ અને ગલગોટાના ફૂલો ખીલી ઉઠ્યા છે. પતંગિયા ફૂલોની આસપાસ આનંદથી ઉડે છે.",
                "comprehension_prompt": "બાળકો સવારે છોડને શું પાય છે?",
                "miscues": {
                    9: {"kind": "uncertain", "heard": "પાની", "gop_score": 0.57},
                    16: {"kind": "omitted"},
                },
            }
        ],
    },
    {
        "code": "pa-IN",
        "name": "Punjabi",
        "name_native": "ਪੰਜਾਬੀ",
        "script": "Guru",
        "dir": "ltr",
        "tier": "B",
        "accent_color": "#CA8A04",
        "region_label": "Gurmukhi · Addak & Tippi Normalized",
        "fonts": ["Noto Sans Gurmukhi", "Plus Jakarta Sans"],
        "asr": {"webspeech": "pa-IN", "whisper": "pa", "mms": "pan", "sarvam": "pa-IN", "bhashini": "pa"},
        "numeral_map": make_numeral_map(0x0A66),
        "canonical_replacements": {"ਖ਼": "ਖ", "ਗ਼": "ਗ", "ਜ਼": "ਜ", "ਫ਼": "ਫ", "ਲ਼": "ਲ"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"ਕ": "k", "ਗ": "g", "ਚ": "c", "ਜ": "j", "ਟ": "T", "ਡ": "D", "ਤ": "t", "ਦ": "d", "ਨ": "n", "ਪ": "p", "ਬ": "b", "ਮ": "m", "ਯ": "y", "ਰ": "r", "ਲ": "l", "ਵ": "v", "ਸ": "s", "ਹ": "h"},
        "equivalences": [["ਸਕੂਲ", "ਸਕੁਲ"], ["ਪਾਣੀ", "ਪਾਨੀ"]],
        "fillers": ["ਅੰ", "ਹੂੰ"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ਠੀਕ ਹੈ", "approve", "sahi bola"],
        "wrong_cmds": ["ਗਲਤ", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 4 Simran", "ਸਕੂਲ ਠੀਕ ਹੈ approve"],
        "passages": [
            {
                "id": "pa-g2-khet",
                "grade": 2,
                "level": 1,
                "title": "ਸਵੇਰ ਦੀ ਸੈਰ",
                "title_en": "Morning Walk",
                "text": "ਸਵੇਰੇ ਤਾਜ਼ੀ ਹਵਾ ਚੱਲ ਰਹੀ ਸੀ। ਹਰਮਨ ਆਪਣੇ ਦਾਦਾ ਜੀ ਨਾਲ ਬਾਗ਼ ਵਿੱਚ ਗਿਆ। ਦਰੱਖਤਾਂ ਉੱਤੇ ਚਿੜੀਆਂ ਮਿੱਠੇ ਗੀਤ ਗਾ ਰਹੀਆਂ ਸਨ। ਦੋਵੇਂ ਖੁਸ਼ੀ ਨਾਲ ਘਰ ਵਾਪਸ ਆਏ।",
                "comprehension_prompt": "ਹਰਮਨ ਕਿਸ ਨਾਲ ਬਾਗ਼ ਵਿੱਚ ਗਿਆ?",
                "miscues": {
                    11: {"kind": "uncertain", "heard": "ਬਾਗ", "gop_score": 0.59},
                    16: {"kind": "substituted", "heard": "ਚਿੜੀ", "gop_score": 0.37},
                },
            }
        ],
    },
    {
        "code": "or-IN",
        "name": "Odia",
        "name_native": "ଓଡ଼ିଆ",
        "script": "Orya",
        "dir": "ltr",
        "tier": "B",
        "accent_color": "#0284C7",
        "region_label": "Odia Script · Rounded Phala Clusters",
        "fonts": ["Noto Sans Oriya", "Plus Jakarta Sans"],
        "asr": {"webspeech": "or-IN", "whisper": "or", "mms": "ory", "sarvam": "or-IN", "bhashini": "or"},
        "numeral_map": make_numeral_map(0x0B66),
        "canonical_replacements": {"ଡ଼": "ଡ", "ଢ଼": "ଢ"},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"କ": "k", "ଗ": "g", "ଚ": "c", "ଜ": "j", "ଟ": "T", "ଡ": "D", "ତ": "t", "ଦ": "d", "ନ": "n", "ପ": "p", "ବ": "b", "ମ": "m", "ଯ": "j", "ର": "r", "ଲ": "l", "ସ": "s", "ହ": "h"},
        "equivalences": [["ପାଣି", "ପାନି"]],
        "fillers": ["ଅଁ", "ଉଁ"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ଠିକ୍", "approve", "sahi bola"],
        "wrong_cmds": ["ଭୁଲ୍", "mark wrong"],
        "sample_cmds": ["Class 2 section A roll 6 Ananya", "ପାଣି ଠିକ୍ approve"],
        "passages": [
            {
                "id": "or-g2-bagicha",
                "grade": 2,
                "level": 1,
                "title": "ସକାଳର ଫୁଲ ବଗିଚା",
                "title_en": "Morning Flower Garden",
                "text": "ସକାଳୁ ଆକାଶରେ ସୁନେଲି ଖରା ପଡ଼ିଲା। ମିଲି ବଗିଚାରେ ମନ୍ଦାର ଓ ମଲ୍ଲୀ ଗଛରେ ପାଣି ଦେଲା। ରଙ୍ଗବେରଙ୍ଗ ପ୍ରଜାପତି ଫୁଲ ଉପରେ ଉଡ଼ି ବୁলিଲେ। ଥଣ୍ଡା ପବନରେ ଗଛର ପତ୍ର ଝୁଲି ଉଠିଲା।",
                "comprehension_prompt": "ମିଲି କେଉଁ ଗଛରେ ପାଣି ଦେଲା?",
                "miscues": {
                    11: {"kind": "uncertain", "heard": "ପାନି", "gop_score": 0.56},
                    15: {"kind": "omitted"},
                },
            }
        ],
    },
    {
        "code": "ur-IN",
        "name": "Urdu",
        "name_native": "اردو",
        "script": "Arab",
        "dir": "rtl",
        "tier": "B",
        "accent_color": "#0F766E",
        "region_label": "Right-to-Left · Harakat-Insensitive Key",
        "fonts": ["Noto Sans Arabic", "Plus Jakarta Sans"],
        "asr": {"webspeech": "ur-IN", "whisper": "ur", "mms": "urd", "sarvam": "ur-IN", "bhashini": "ur"},
        "numeral_map": {**make_numeral_map(0x06F0), **make_numeral_map(0x0660)},
        "canonical_replacements": {
            "ك": "ک", "ي": "ی", "ة": "ہ", "ۀ": "ہ",
            "\u064e": "", "\u0650": "", "\u064f": "", "\u0651": "", "\u0652": "",
        },
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"ک": "k", "گ": "g", "چ": "c", "ج": "j", "ٹ": "T", "ڈ": "D", "ت": "t", "ط": "t", "د": "d", "ن": "n", "پ": "p", "ب": "b", "م": "m", "ی": "y", "ر": "r", "ل": "l", "و": "v", "ش": "sh", "س": "s", "ص": "s", "ز": "z", "ذ": "z", "ہ": "h"},
        "equivalences": [["سورج", "سرج"], ["پانی", "پاني"], ["کتاب", "قتاب"]],
        "fillers": ["ام", "ہمم", "یعنی"],
        "numbers": {**ENGLISH_NUMBERS, "ایک": 1, "دو": 2, "تین": 3, "چار": 4, "پانچ": 5, "دس": 10, "بیس": 20},
        "approve_cmds": ["درست پڑھا", "ٹھیک ہے", "approve", "sahi bola"],
        "wrong_cmds": ["غلط", "mark wrong"],
        "sample_cmds": ["جماعت 3 سیکشن A رول نمبر 15 زویا", "سورج درست پڑھا approve"],
        "passages": [
            {
                "id": "ur-g2-subah",
                "grade": 2,
                "level": 1,
                "title": "صبح کا منظر",
                "title_en": "Morning Scene",
                "text": "صبح کا سورج چمکا اور باغ میں ٹھنڈی ہوا چلی۔ زویا نے چھوٹے پودوں کو صاف پانی دیا۔ شاخ پر بیٹھی چڑیا نے میٹھا گیت سنایا۔ پھر زویا خوشی خوشی اپنے اسکول گئی۔",
                "comprehension_prompt": "زویا نے پودوں کو کیا دیا؟",
                "miscues": {
                    2: {"kind": "uncertain", "heard": "سرج", "gop_score": 0.53},
                    14: {"kind": "omitted", "pause_before_ms": 3050},
                    22: {"kind": "repetition"},
                },
            }
        ],
    },
    # ==================== WAVE 2 (+6 SCHEDULED LANGUAGES — L0 READY TODAY) ====================
    {
        "code": "as-IN",
        "name": "Assamese",
        "name_native": "অসমীয়া",
        "script": "Beng",
        "dir": "ltr",
        "tier": "C",
        "wave": "wave_2",
        "accent_color": "#059669",
        "region_label": "Assam · Bengali-Assamese Script (Wave 2 L0)",
        "fonts": ["Noto Sans Bengali", "Plus Jakarta Sans"],
        "asr": {"webspeech": None, "whisper": "as"},
        "numeral_map": make_numeral_map(0x09E6),
        "canonical_replacements": {"ড়": "ড", "ঢ়": "ঢ", "য়": "য", "ৰ": "র"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"ক": "k", "খ": "kh", "গ": "g", "চ": "s", "জ": "z", "ট": "T", "ড": "D", "ত": "t", "দ": "d", "ন": "n", "প": "p", "ব": "b", "ম": "m", "ৰ": "r", "ল": "l", "স": "h", "হ": "h"},
        "equivalences": [["পানী", "পানি"], ["নৈ", "নই"]],
        "fillers": ["অঁ", "উঁ"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["শুদ্ধ", "approve", "sahi bola"],
        "wrong_cmds": ["ভুল", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 4 Ananya", "নৈ শুদ্ধ approve"],
        "passages": [],
    },
    {
        "code": "kok-IN",
        "name": "Konkani",
        "name_native": "कोंकणी",
        "script": "Deva",
        "dir": "ltr",
        "tier": "C",
        "wave": "wave_2",
        "accent_color": "#0284C7",
        "region_label": "Goa & Coastal Belt · Devanagari (Wave 2 L0)",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": None, "whisper": None},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {"ँ": "ं", "ळ": "ल"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"क": "k", "ख": "kh", "ग": "g", "च": "c", "ज": "j", "ट": "T", "ड": "D", "त": "t", "द": "d", "न": "n", "प": "p", "ब": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "स": "s", "ह": "h"},
        "equivalences": [["उदक", "उदक"], ["फुलां", "फुलान"]],
        "fillers": ["अं", "हं"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["बरोबर", "approve", "sahi bola"],
        "wrong_cmds": ["चूक", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 2 Sania", "उदक बरोबर approve"],
        "passages": [],
    },
    {
        "code": "mai-IN",
        "name": "Maithili",
        "name_native": "मैथिली",
        "script": "Deva",
        "dir": "ltr",
        "tier": "C",
        "wave": "wave_2",
        "accent_color": "#D97706",
        "region_label": "Bihar & Mithila · Devanagari (Wave 2 L0)",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": None, "whisper": None},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {"ँ": "ं", "ड़": "ड", "ढ़": "ढ"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"क": "k", "ख": "kh", "ग": "g", "च": "c", "ज": "j", "ट": "T", "ड": "D", "त": "t", "द": "d", "न": "n", "प": "p", "ब": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "स": "s", "ह": "h"},
        "equivalences": [["पोखरि", "पोखरी"], ["सूरज", "सुरज"]],
        "fillers": ["अं", "हूँ"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ठीक", "approve", "sahi bola"],
        "wrong_cmds": ["गलत", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 5 Janaki", "पोखरि ठीक approve"],
        "passages": [],
    },
    {
        "code": "ne-IN",
        "name": "Nepali",
        "name_native": "नेपाली",
        "script": "Deva",
        "dir": "ltr",
        "tier": "C",
        "wave": "wave_2",
        "accent_color": "#7C3AED",
        "region_label": "Sikkim & Darjeeling · Devanagari (Wave 2 L0)",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": "ne-NP", "whisper": "ne"},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {"ँ": "ं", "श": "स", "ष": "स"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"क": "k", "ख": "kh", "ग": "g", "च": "c", "ज": "j", "ट": "T", "ड": "D", "त": "t", "द": "d", "न": "n", "प": "p", "ब": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "स": "s", "ह": "h"},
        "equivalences": [["फूल", "फुल"], ["पानी", "पानि"]],
        "fillers": ["अँ", "उम्"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ठिक", "approve", "sahi bola"],
        "wrong_cmds": ["गलत", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 3 Pemba", "बगैँचा ठिक approve"],
        "passages": [],
    },
    {
        "code": "brx-IN",
        "name": "Bodo",
        "name_native": "बड़ो",
        "script": "Deva",
        "dir": "ltr",
        "tier": "C",
        "wave": "wave_2",
        "accent_color": "#BE185D",
        "region_label": "Bodoland, Assam · Devanagari (Wave 2 L0)",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": None, "whisper": None},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {"ँ": "ं", "ड़": "ड"},
        "schwa_deletion": False,
        "positional_voicing": False,
        "g2p": {"क": "k", "ख": "kh", "ग": "g", "च": "c", "ज": "j", "ट": "T", "ड": "D", "त": "t", "द": "d", "न": "n", "प": "p", "ब": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "स": "s", "ह": "h"},
        "equivalences": [["बिबार", "बिबर"]],
        "fillers": ["अं", "उं"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["थार", "approve", "sahi bola"],
        "wrong_cmds": ["गोरोन्थि", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 1 Bina", "बिबार थार approve"],
        "passages": [],
    },
    {
        "code": "doi-IN",
        "name": "Dogri",
        "name_native": "डोगरी",
        "script": "Deva",
        "dir": "ltr",
        "tier": "C",
        "wave": "wave_2",
        "accent_color": "#B45309",
        "region_label": "Jammu & Himachal · Devanagari (Wave 2 L0)",
        "fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
        "asr": {"webspeech": None, "whisper": None},
        "numeral_map": make_numeral_map(0x0966),
        "canonical_replacements": {"ँ": "ं", "ड़": "ड", "ढ़": "ढ"},
        "schwa_deletion": True,
        "positional_voicing": False,
        "g2p": {"क": "k", "ख": "kh", "ग": "g", "च": "c", "ज": "j", "ट": "T", "ड": "D", "त": "t", "द": "d", "न": "n", "प": "p", "ब": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "स": "s", "ह": "h"},
        "equivalences": [["फुल्ल", "फुल"], ["दुद्ध", "दूध"]],
        "fillers": ["अं", "हूँ"],
        "numbers": ENGLISH_NUMBERS,
        "approve_cmds": ["ठीक", "approve", "sahi bola"],
        "wrong_cmds": ["गलत", "mark wrong"],
        "sample_cmds": ["Class 3 section A roll 6 Anjali", "फुल्ल ठीक approve"],
        "passages": [],
    },
]


ORTHOGRAPHIC_CAVEATS: dict[str, tuple[str, list[dict[str, Any]]]] = {
    "ta-IN": (
        "MoE NIPUN Bharat explicitly notes Tamil has complex orthographic/morphological patterns that take longer to learn; agglutinative word lengths differ from analytic scripts — never compare raw WCPM across languages without aksharas/min.",
        [{"source": "S1", "pdf_page": 50, "printed_page": 48}],
    ),
    "ur-IN": (
        "MoE NIPUN Bharat explicitly names Urdu among languages with complex spelling patterns (RTL Perso-Arabic script with optional harakat diacritics) taking longer to learn; track aksharas/min alongside WCPM.",
        [{"source": "S1", "pdf_page": 50, "printed_page": 48}],
    ),
    "en-IN": (
        "MoE NIPUN Bharat explicitly names English as having deep/complex spelling-to-sound rules that take longer to decode than transparent Indic scripts.",
        [{"source": "S1", "pdf_page": 50, "printed_page": 48}],
    ),
}

# Honest L0-L4 Readiness Level per language (AC-12, G-13, G-14)
READINESS_MAP: dict[str, tuple[str, str]] = {
    "hi-IN": ("L2", "L2 Assisted — Localized UI, reviewed normalization/G2P, browser read-speech tested; child-speech L3 evaluation & SCERT L4 pending."),
    "en-IN": ("L2", "L2 Assisted — Localized UI, reviewed G2P, browser read-speech tested; child-speech L3 evaluation & SCERT L4 pending."),
    "ta-IN": ("L1", "L1 Localized — Localized Tamil UI, positional voicing rules & L0 manual-assist tapper ready; read-speech ASR & SCERT L4 pending."),
    "te-IN": ("L1", "L1 Localized — Localized Telugu UI & L0 manual-assist tapper ready; read-speech ASR & SCERT L4 pending."),
    "bn-IN": ("L1", "L1 Localized — Localized Bengali UI & L0 manual-assist tapper ready; read-speech ASR & SCERT L4 pending."),
    "mr-IN": ("L1", "L1 Localized — Localized Marathi UI & L0 manual-assist tapper ready; read-speech ASR & SCERT L4 pending."),
    "ur-IN": ("L1", "L1 Localized — RTL Arabic/Urdu script, localized UI & L0 manual-assist ready; read-speech ASR & SCERT L4 pending."),
}


def build_profile(spec: dict[str, Any]) -> dict[str, Any]:
    code = spec["code"]
    wave = spec.get("wave", "wave_1")
    readiness_level, readiness_summary = READINESS_MAP.get(
        code,
        (
            "L0",
            f"L0 Manual-Assist — {spec['name']} script, bundled local fonts, passages & offline tap running-record ready on Day 1; native UI review & ASR verification pending.",
        ),
    )
    caveat_note, caveat_refs = ORTHOGRAPHIC_CAVEATS.get(
        code,
        (
            f"Language-specific ORF speed norms for {spec['name']} are pending NCERT's Indian-language ORF study and State SCERT confirmation; always display aksharas/min alongside WCPM.",
            [{"source": "S1", "pdf_page": 199, "printed_page": 197}, {"source": "S1", "pdf_page": 188, "printed_page": 186}],
        ),
    )
    asr_ws = spec["asr"].get("webspeech")
    asr_wh = spec["asr"].get("whisper")
    asr_verification = [
        {
            "provider": "manual_tap_running_record",
            "lang_code": code,
            "status": "manual_fallback",
            "tested_date": "2026-11-29",
            "note": "Works 100% offline with zero speech recognition dependency.",
        },
        {
            "provider": "browser_webspeech",
            "lang_code": asr_ws,
            "status": "verified_read_speech" if code in ("hi-IN", "en-IN") else ("untested" if asr_ws else "unsupported"),
            "tested_date": "2026-11-29" if code in ("hi-IN", "en-IN") else None,
            "note": (
                "Verified on adult read-aloud; sends audio to browser vendor cloud (not private for school pilots)."
                if code in ("hi-IN", "en-IN")
                else ("Browser code listed; not yet tested on child speech — default to L0 Manual-Assist." if asr_ws else "No verified browser WebSpeech locale; uses L0 Manual-Assist.")
            ),
        },
        {
            "provider": "local_whisper_optional",
            "lang_code": asr_wh,
            "status": "untested" if asr_wh else "unsupported",
            "tested_date": None,
            "note": "Optional self-hosted container adapter (WHISPER_URL); child speech WER not yet measured.",
        },
    ]
    return {
        "code": code,
        "readiness_level": readiness_level,
        "readiness_summary": readiness_summary,
        "script": spec["script"],
        "direction": spec["dir"],
        "orthographic_complexity_note": caveat_note,
        "orthographic_complexity_refs": caveat_refs,
        "positional_voicing": bool(spec["positional_voicing"]),
        "akshara_counting_rule": "Unicode NFC grapheme cluster merging virama/halant conjuncts and combining marks.",
        "bundled_fonts": spec["fonts"],
        "asr_verification": asr_verification,
        "benchmark_status": "national_reference_pending",
        "native_reviewer": None,
        "review_date": None,
        "wave": wave,
    }


def build_benchmarks(code: str) -> list[dict[str, Any]]:
    """
    Canonical NIPUN Bharat Benchmark Model v2 generated directly from
    `docs/nipun_reference/lakshya.reference.json` (AC-01..AC-07).
    Zero accuracy_min gating, zero fabricated dates, full citations + conflicts.
    """
    ref_doc = json.loads(LAKSHYA_REF_PATH.read_text(encoding="utf-8"))
    conflict_c2 = ref_doc["source_conflicts"][0]
    duration_note = "60-second timed window is a configurable operational assumption (not specified in S1/S2/S4)."

    rows: list[dict[str, Any]] = [
        {
            "lang": code,
            "grade": 0,
            "state": "NATIONAL_REFERENCE",
            "stage_mode": "letter_sound_word_checklist",
            "scope": "nipun_lakshya",
            "wcpm_min": None,
            "wcpm_band": None,
            "comprehension": None,
            "checklist_criteria": "Recognises letters and corresponding sounds; reads simple words of at least 2 to 3 aksharas.",
            "ecl_codes": ["ECL1 3.5a", "ECL1 3.6a", "ECL1 3.8b"],
            "hesitation_ms": 3000,
            "max_duration_sec": 60,
            "duration_assumption_note": "No timed reading protocol for Balvatika; qualitative observation checklist only.",
            "count_insertions_as_errors": False,
            "language_specific_value": "pending",
            "status": "national_reference",
            "source_refs": [
                {"source": "S1", "pdf_page": 199, "printed_page": 197},
                {"source": "S4", "slide": 11},
            ],
            "source_conflicts": [],
            "approved_by": None,
            "circular_ref": None,
            "effective_date": None,
        },
        {
            "lang": code,
            "grade": 1,
            "state": "NATIONAL_REFERENCE",
            "stage_mode": "sentence_reading",
            "scope": "nipun_lakshya",
            "wcpm_min": None,
            "wcpm_band": None,
            "comprehension": None,
            "checklist_criteria": "Reads small sentences consisting of at least 4-5 simple words in an age-appropriate unknown text.",
            "ecl_codes": ["ECL1 4.6", "ECL1 4.8"],
            "hesitation_ms": 3000,
            "max_duration_sec": 60,
            "duration_assumption_note": "No WCPM target is stated for Class 1 in S1/S2/S4; sentence-reading observation only.",
            "count_insertions_as_errors": False,
            "language_specific_value": "pending",
            "status": "national_reference",
            "source_refs": [
                {"source": "S1", "pdf_page": 200, "printed_page": 198},
                {"source": "S4", "slide": 11},
            ],
            "source_conflicts": [],
            "approved_by": None,
            "circular_ref": None,
            "effective_date": None,
        },
        {
            "lang": code,
            "grade": 2,
            "state": "NATIONAL_REFERENCE",
            "stage_mode": "orf_band",
            "scope": "nipun_lakshya",
            "wcpm_min": None,
            "wcpm_band": {"lower": 45, "upper": 60, "approximate": True},
            "comprehension": {"asked": 3, "min_correct": None},
            "checklist_criteria": "Reads age-appropriate unknown text of 8-10 sentences with simple words at approximately 45-60 WCPM with comprehension and clarity.",
            "ecl_codes": ["ECL1 5.5c", "ECL1 5.6"],
            "hesitation_ms": 3000,
            "max_duration_sec": 60,
            "duration_assumption_note": duration_note,
            "count_insertions_as_errors": False,
            "language_specific_value": "pending",
            "status": "national_reference",
            "source_refs": [
                {"source": "S1", "pdf_page": 200, "printed_page": 198},
                {"source": "S2", "pdf_page": 12},
                {"source": "S4", "slide": 11},
                {"source": "S1", "pdf_page": 199, "printed_page": 197},
            ],
            "source_conflicts": [
                {
                    "id": conflict_c2["id"],
                    "description": conflict_c2["description"],
                    "ref": conflict_c2["executive_summary_ref"],
                    "resolution": conflict_c2["resolution"],
                }
            ],
            "approved_by": None,
            "circular_ref": None,
            "effective_date": None,
        },
        {
            "lang": code,
            "grade": 3,
            "state": "NATIONAL_REFERENCE",
            "stage_mode": "orf_min_plus_comprehension",
            "scope": "nipun_lakshya",
            "wcpm_min": 60,
            "wcpm_band": None,
            "comprehension": {"asked": 4, "min_correct": 3},
            "checklist_criteria": "Reads at least 60 WCPM correctly (depending on language) from an unknown 8-10 sentence text and answers at least 3 of 4 comprehension questions.",
            "ecl_codes": ["ECL1 6.5c", "ECL1 6.6c", "ECL2-6.7"] if code == "en-IN" else ["ECL1 6.5c", "ECL1 6.6c"],
            "hesitation_ms": 3000,
            "max_duration_sec": 60,
            "duration_assumption_note": duration_note,
            "count_insertions_as_errors": False,
            "language_specific_value": "pending",
            "status": "national_reference",
            "source_refs": [
                {"source": "S1", "pdf_page": 201, "printed_page": 199},
                {"source": "S2", "pdf_page": 13},
                {"source": "S4", "slide": 11},
                {"source": "S1", "pdf_page": 199, "printed_page": 197},
            ],
            "source_conflicts": [],
            "approved_by": None,
            "circular_ref": None,
            "effective_date": None,
        },
        {
            "lang": code,
            "grade": 4,
            "state": "NATIONAL_REFERENCE",
            "stage_mode": "observation_only",
            "scope": "outside_nipun_lakshya",
            "wcpm_min": None,
            "wcpm_band": None,
            "comprehension": None,
            "checklist_criteria": "Catch-up reading observation — outside published NIPUN Lakshya (which covers Balvatika to Grade 3).",
            "ecl_codes": [],
            "hesitation_ms": 3000,
            "max_duration_sec": 60,
            "duration_assumption_note": duration_note,
            "count_insertions_as_errors": False,
            "language_specific_value": "pending",
            "status": "national_reference",
            "source_refs": [{"source": "S4", "slide": 7}],
            "source_conflicts": [],
            "approved_by": None,
            "circular_ref": None,
            "effective_date": None,
        },
        {
            "lang": code,
            "grade": 5,
            "state": "NATIONAL_REFERENCE",
            "stage_mode": "observation_only",
            "scope": "outside_nipun_lakshya",
            "wcpm_min": None,
            "wcpm_band": None,
            "comprehension": None,
            "checklist_criteria": "Catch-up reading observation — outside published NIPUN Lakshya (which covers Balvatika to Grade 3).",
            "ecl_codes": [],
            "hesitation_ms": 3000,
            "max_duration_sec": 60,
            "duration_assumption_note": duration_note,
            "count_insertions_as_errors": False,
            "language_specific_value": "pending",
            "status": "national_reference",
            "source_refs": [{"source": "S4", "slide": 7}],
            "source_conflicts": [],
            "approved_by": None,
            "circular_ref": None,
            "effective_date": None,
        },
    ]
    return rows


def build_auto_miscues(raw_tokens: list[str], stage_kind: str) -> dict[int, dict[str, Any]]:
    """Build realistic classroom simulator miscues for demo playback (1 self-correction, 1 omission, 1 amber uncertain)."""
    n = len(raw_tokens)
    if stage_kind == "balvatika" or n < 10:
        return {}
    clean = lambda w: re.sub(r"[.,!?;:।॥؟،\"'()\[\]\-—]", "", nfc(w))
    miscues: dict[int, dict[str, Any]] = {}
    if n >= 12:
        w2 = clean(raw_tokens[2])
        miscues[2] = {"kind": "uncertain", "heard": w2, "gop_score": 0.54}
        w6 = clean(raw_tokens[6])
        miscues[6] = {"kind": "self_corrected", "attempt": w6[: max(1, len(w6) // 2)]}
    if n >= 22:
        miscues[14] = {"kind": "omitted"}
        miscues[19] = {"kind": "repetition"}
    if n >= 38:
        w28 = clean(raw_tokens[28])
        miscues[28] = {"kind": "substituted", "heard": clean(raw_tokens[1]) if clean(raw_tokens[1]) != w28 else w28 + "a", "gop_score": 0.31}
    return miscues


def write_community_tribal_template() -> None:
    """Create Odisha-MLE-inspired L0 Community Tribal Language Pack starter template [S1:p264]."""
    tpl_dir = PACKS_DIR / "_community_tribal_template"
    tpl_dir.mkdir(parents=True, exist_ok=True)
    (tpl_dir / "README.md").write_text(
        "# Community & Tribal Mother-Tongue Language Pack Template (L0 Day-1 Ready)\n\n"
        "Grounded in Odisha's Mother-Tongue Based Multilingual Education (MLE) programme covering 21 tribal languages across 1,500 schools and 70,000 children (`[S1:p264]`).\n\n"
        "## How a DIET / SCERT / Community Educator Adds a New Language in 15 Minutes (Zero Code)\n"
        "1. Copy this folder to `packs/<iso639-3>-IN/` (e.g. `packs/sat-IN/` for Santali, `packs/gon-IN/` for Gondi, `packs/kxu-IN/` for Kui).\n"
        "2. Edit `manifest.json`, `profile.json`, `passages.json` (8-10 unseen sentences + 4 questions for Class 3), and `ui.json`.\n"
        "3. Run `python -m vaani_engine.validate_packs` — your language immediately works **100% offline at L0 Manual-Assist** (timer, calm child sheet, tactile running-record tapper, 4-question understanding step, HPC observation PDF, and PTM slip) with zero ASR dependency!\n",
        encoding="utf-8",
    )
    (tpl_dir / "sample_profile.json").write_text(
        json.dumps(
            {
                "code": "gon-IN",
                "readiness_level": "L0",
                "readiness_summary": "L0 Manual-Assist template for tribal/community mother-tongue classrooms (works offline without ASR).",
                "script": "Deva",
                "direction": "ltr",
                "orthographic_complexity_note": "Confirm local state script (Devanagari / Odia / Telugu / Ol Chiki) with community educators before pilot.",
                "orthographic_complexity_refs": [{"source": "S1", "pdf_page": 264, "printed_page": 262}],
                "positional_voicing": False,
                "akshara_counting_rule": "Unicode NFC grapheme clusters.",
                "bundled_fonts": ["Noto Sans Devanagari", "Plus Jakarta Sans"],
                "asr_verification": [
                    {
                        "provider": "manual_tap_running_record",
                        "lang_code": "gon-IN",
                        "status": "manual_fallback",
                        "tested_date": "2026-11-29",
                        "note": "Primary Day-1 offline mode for low-resource mother-tongue classrooms.",
                    }
                ],
                "benchmark_status": "national_reference_pending",
                "native_reviewer": None,
                "review_date": None,
                "wave": "community_mle",
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )


def mirror_packs_to_web() -> None:
    """Keep apps/web/public/packs/ cleanly mirrored to packs/ (AC-14)."""
    if WEB_PUBLIC_PACKS_DIR.exists():
        shutil.rmtree(WEB_PUBLIC_PACKS_DIR)
    WEB_PUBLIC_PACKS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PACKS_DIR / "schema.json", WEB_PUBLIC_PACKS_DIR / "schema.json")
    for pdir in sorted(PACKS_DIR.iterdir()):
        if pdir.is_dir() and not pdir.name.startswith("_"):
            shutil.copytree(pdir, WEB_PUBLIC_PACKS_DIR / pdir.name)


def generate_all_packs() -> None:
    for spec in PACK_SPECS:
        code = spec["code"]
        pack_dir = PACKS_DIR / code
        pack_dir.mkdir(parents=True, exist_ok=True)
        gitkeep = pack_dir / ".gitkeep"
        if gitkeep.exists():
            gitkeep.unlink()

        profile = build_profile(spec)
        wave = spec.get("wave", "wave_1")

        # Keep only verified/applicable ASR keys (remove unverified mms/sarvam/bhashini guesses, G-14)
        clean_asr = {
            "webspeech": spec["asr"].get("webspeech"),
            "whisper": spec["asr"].get("whisper"),
            "constrained_decoding": True,
        }

        manifest = {
            "code": code,
            "name": spec["name"],
            "name_native": nfc(spec["name_native"]),
            "script": spec["script"],
            "dir": spec["dir"],
            "tier": spec["tier"],
            "wave": wave,
            "readiness_level": profile["readiness_level"],
            "version": "2.0.0",
            "status": "beta",
            "reviewed_by": None,
            "accent_color": spec["accent_color"],
            "region_label": spec["region_label"],
            "review_log": [
                {
                    "date": "2026-11-29",
                    "reviewer": "VaaniNIPUN Curriculum Engineering (Self-Reviewed Draft)",
                    "status": "beta",
                    "note": "Benchmarks synced to MoE NIPUN Bharat Lakshya reference (S1/S2/S4); 8-10 sentence unseen passages & comprehension questions drafted pending native educator sign-off.",
                }
            ],
            "fonts": spec["fonts"],
            "asr": clean_asr,
            "files": {
                "profile": "profile.json",
                "orthography": "orthography.json",
                "phonemes": "phonemes.json",
                "commands": "commands.json",
                "passages": "passages.json",
                "benchmarks": "benchmarks.json",
                "ui": "ui.json",
            },
        }

        orthography = {
            "nfc": True,
            "strip_zw": True,
            "lowercase_latin": True,
            "canonical_replacements": {nfc(k): nfc(v) for k, v in spec["canonical_replacements"].items()},
            "schwa_deletion_word_final": spec["schwa_deletion"],
            "positional_voicing": spec["positional_voicing"],
            "numeral_map": spec["numeral_map"],
            "sentence_boundaries": [".", "?", "!", "।", "॥", "؟", "۔"],
            "phrase_boundaries": [",", ";", ":", "،", "—"],
            "virama_chars": sorted(list(VIRAMAS)),
        }

        phonemes = {
            "grapheme_to_phoneme": {nfc(k): v for k, v in spec["g2p"].items()},
            "features": COMMON_PHONEME_FEATURES,
            "equivalence_pairs": [[nfc(a), nfc(b)] for a, b in spec["equivalences"]],
            "dialect_notes": [
                f"{spec['name']} zero-cost equivalence pairs prevent penalizing regional classroom pronunciation variants."
            ],
            "fillers": [nfc(f) for f in spec["fillers"]],
        }

        commands = {
            "numbers": {nfc(k): v for k, v in spec["numbers"].items()},
            "grade_keywords": ["class", "grade", "standard", "balvatika", "कक्षा", "वर्ग", "इयत्ता", "बालवाटिका", "வகுப்பு", "తరగతి", "শ্রেণি", "جماعت"],
            "section_keywords": ["section", "sec", "division", "सेक्शन", "वर्गखंड", "तुकडी", "பிரிவு", "বিভাগ", "سیکشن"],
            "roll_keywords": ["roll", "roll number", "number", "रोल", "रोल नंबर", "क्रमांक", "எண்", "రోల్", "রোল", "رول"],
            "level_keywords": ["level", "passage", "स्तर", "पायरी", "நிலை", "স্তর"],
            "intents": {
                "approve_word": [nfc(x) for x in spec["approve_cmds"]],
                "mark_wrong": [nfc(x) for x in spec["wrong_cmds"]],
                "mark_omitted": ["omitted", "skipped", "छूट गया", "छोड़ दिया", "விட்டுவிட்டார்"],
                "redo": ["redo", "re-record", "फिर से", "दोबारा", "மீண்டும்"],
                "undo": ["undo", "वापस", "पीछे", "ரத்து"],
                "save": ["save", "approve assessment", "सहेजें", "सेव करो", "சேமி"],
                "next_student": ["next student", "next child", "अगला बच्चा", "अगला विद्यार्थी", "அடுத்த மாணவர்"],
                "start_reading": ["start", "begin reading", "शुरू करो", "தொடங்கு"],
            },
            "sample_commands": [nfc(s) for s in spec["sample_cmds"]],
        }

        passages_out = []
        v2_passages = PASSAGE_BANK_V2[code]
        for p in v2_passages:
            p_text = nfc(p["text"])
            sentences_nfc = [nfc(s) for s in p["sentences"]]
            raw_tokens, w_count, a_count, c_ratio, p_breaks, l_breaks = compute_passage_stats(p_text)
            miscues = build_auto_miscues(raw_tokens, p["stage_kind"])
            sim = build_simulator_profile(
                label=f"{spec['name']} Demo Reading ({p['title_en']})",
                description="Explicit judge/training demo reading with realistic pauses & miscues (never substituted during live mic recording).",
                raw_tokens=raw_tokens,
                miscues=miscues,
            )
            questions_nfc = [
                {
                    "id": qitem["id"],
                    "type": qitem["type"],
                    "prompt": nfc(qitem["prompt"]),
                    "prompt_en": qitem["prompt_en"],
                    "expected_answers": [nfc(ans) for ans in qitem["expected_answers"]],
                }
                for qitem in p["questions"]
            ]
            bal_cards = (
                {
                    "letters": [nfc(x) for x in p["balvatika_cards"]["letters"]],
                    "simple_words": [nfc(x) for x in p["balvatika_cards"]["simple_words"]],
                }
                if p.get("balvatika_cards")
                else None
            )
            passages_out.append({
                "id": p["id"],
                "lang": code,
                "grade": p["grade"],
                "level": p["level"],
                "stage_kind": p["stage_kind"],
                "title": nfc(p["title"]),
                "title_en": p["title_en"],
                "text": p_text,
                "sentences": sentences_nfc,
                "sentence_count": len(sentences_nfc),
                "word_count": w_count,
                "akshara_count": a_count,
                "conjunct_ratio": c_ratio,
                "phrase_break_indices": p_breaks,
                "line_break_indices": l_breaks,
                "unknown_text_eligible": True,
                "review_status": "draft_unreviewed",
                "ecl_codes": p["ecl_codes"],
                "questions": questions_nfc,
                "balvatika_cards": bal_cards,
                "comprehension_prompt": questions_nfc[0]["prompt"] if questions_nfc else "",
                "author_note": "Original VaaniNIPUN FLN unseen text (draft_unreviewed — pending native educator review; zero textbook overlap).",
                "simulator": sim,
            })

        benchmarks = build_benchmarks(code)
        ui = {**BASE_UI_EN, **{nfc(k): nfc(v) for k, v in UI_TRANSLATIONS.get(code, {}).items()}}

        files_to_write = {
            "manifest.json": manifest,
            "profile.json": profile,
            "orthography.json": orthography,
            "phonemes.json": phonemes,
            "commands.json": commands,
            "passages.json": passages_out,
            "benchmarks.json": benchmarks,
            "ui.json": ui,
        }

        for filename, payload in files_to_write.items():
            target = pack_dir / filename
            target.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    write_community_tribal_template()
    mirror_packs_to_web()
    print(f"Generated {len(PACK_SPECS)} language packs (v2.0.0) + community tribal template & mirrored cleanly to {WEB_PUBLIC_PACKS_DIR}")


if __name__ == "__main__":
    generate_all_packs()
