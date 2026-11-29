"""
SP-05: School Content Library Parser & NIPUN Passage Validator.
- Supports .txt, .csv, .docx, and text-based .pdf uploads (max 5 MB).
- Detects scanned/image-only PDFs and returns a clear "needs OCR (not supported yet)" error.
- Splits text into units by headings/blank lines and splits sentences across Indic/Latin/Perso-Arabic scripts.
- Suggests language from Unicode script (teacher must confirm).
- Computes exact word, akshara, conjunct ratio & sentence length metrics via `vaani_engine.linguistics`.
- Flags assessment passages (`unknown_text`) with <8 or >10 sentences [S1:p200, S1:p201] or <4 Class 3 questions [S1:p201].
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from typing import Any

from vaani_engine import load_pack
from vaani_engine.linguistics import tokenize_passage

MAX_CONTENT_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_CONTENT_EXTENSIONS = {".txt", ".csv", ".docx", ".pdf"}

SENTENCE_SPLIT_RE = re.compile(r"(?<=[।॥.?!۔؟])\s+|\n+")
HEADING_RE = re.compile(r"^(?:#{1,4}\s+|(?:unit|lesson|chapter|पाठ|अध्याय|பாடம்|പാഠം|పాఠం)\s*[\d०-९]+[:.\-–]?\s*)(.+)$", re.IGNORECASE)

SCRIPT_TO_LANG: list[tuple[int, int, str, str]] = [
    (0x0900, 0x097F, "Deva", "hi-IN"),
    (0x0980, 0x09FF, "Beng", "bn-IN"),
    (0x0A00, 0x0A7F, "Guru", "pa-IN"),
    (0x0A80, 0x0AFF, "Gujr", "gu-IN"),
    (0x0B00, 0x0B7F, "Orya", "or-IN"),
    (0x0B80, 0x0BFF, "Taml", "ta-IN"),
    (0x0C00, 0x0C7F, "Telu", "te-IN"),
    (0x0C80, 0x0CFF, "Knda", "kn-IN"),
    (0x0D00, 0x0D7F, "Mlym", "ml-IN"),
    (0x0600, 0x06FF, "Arab", "ur-IN"),
]


class ContentUploadError(ValueError):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def detect_script_and_lang(text: str) -> tuple[str, str]:
    counts: dict[tuple[str, str], int] = {}
    latin_count = 0
    for ch in text:
        cp = ord(ch)
        if ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
            latin_count += 1
            continue
        for lo, hi, script_code, lang_code in SCRIPT_TO_LANG:
            if lo <= cp <= hi:
                counts[(script_code, lang_code)] = counts.get((script_code, lang_code), 0) + 1
                break
    if counts:
        best = max(counts.items(), key=lambda kv: kv[1])[0]
        return best[0], best[1]
    if latin_count > 0:
        return "Latn", "en-IN"
    return "Deva", "hi-IN"


def split_sentences_for_script(text: str) -> list[str]:
    norm = unicodedata.normalize("NFC", text).strip()
    if not norm:
        return []
    parts = [p.strip() for p in SENTENCE_SPLIT_RE.split(norm) if p and p.strip()]
    return parts


def compute_content_metrics(
    text: str,
    lang: str,
    kind: str,
    grade_min: int,
    grade_max: int,
    questions: list[dict[str, Any]] | None = None,
) -> tuple[list[str], dict[str, Any], list[str]]:
    try:
        pack = load_pack(lang)
    except FileNotFoundError:
        pack = load_pack("hi-IN")

    viramas = set(pack["orthography"].get("virama_chars", [])) | {
        "\u094d", "\u09cd", "\u0a4d", "\u0acd", "\u0b4d", "\u0bcd", "\u0c4d", "\u0ccd", "\u0d4d",
    }
    sentences = split_sentences_for_script(text)
    tokens = tokenize_passage(text, pack)
    word_count = len(tokens)
    akshara_count = sum(len(t.aksharas) for t in tokens)
    conjunct_words = sum(
        1 for t in tokens if any(any(v in ak for v in viramas) for ak in t.aksharas)
    )
    conjunct_ratio = round(conjunct_words / max(1, word_count), 3)
    sentence_count = len(sentences)
    avg_sentence_length = round(word_count / max(1, sentence_count), 2)

    # Determine difficulty tier inside stage (design assumption documented in ASSUMPTIONS.md)
    tier = 2 if (conjunct_ratio >= 0.16 or avg_sentence_length >= 8.5) else 1

    metrics = {
        "word_count": word_count,
        "akshara_count": akshara_count,
        "conjunct_ratio": conjunct_ratio,
        "sentence_count": sentence_count,
        "avg_sentence_length": avg_sentence_length,
        "suggested_tier": tier,
    }

    warnings: list[str] = []
    if kind == "known_text":
        warnings.append(
            "Known syllabus text: eligible for practice and classroom observation only; never produces NIPUN reference status [S1:p200, S1:p201]."
        )
    elif kind == "unknown_text":
        if grade_min in (2, 3) or grade_max in (2, 3):
            if sentence_count < 8:
                warnings.append(
                    f"Short passage warning: {sentence_count} sentence(s) detected; NIPUN Class 2/3 unknown-text passages require 8–10 sentences [S1:p200, S1:p201]."
                )
            elif sentence_count > 10:
                warnings.append(
                    f"Long passage warning: {sentence_count} sentences detected; NIPUN Class 2/3 reference passages use 8–10 sentences [S1:p200, S1:p201]."
                )
        q_count = len(questions or [])
        if (grade_min <= 3 <= grade_max) and q_count < 4:
            warnings.append(
                f"Class 3 comprehension warning: {q_count} question(s) attached; Class 3 unknown-text observation requires 4 comprehension questions (min 3 correct) [S1:p201]."
            )

    return sentences, metrics, warnings


def split_raw_text_into_units(raw_text: str, default_title_prefix: str = "Unit") -> list[dict[str, Any]]:
    norm = unicodedata.normalize("NFC", raw_text).replace("\r\n", "\n").replace("\r", "\n").strip()
    if not norm:
        return []

    lines = norm.split("\n")
    units: list[dict[str, Any]] = []
    curr_title: str | None = None
    curr_lines: list[str] = []

    def flush_unit() -> None:
        nonlocal curr_title, curr_lines
        body = "\n".join(curr_lines).strip()
        if body:
            title = curr_title or f"{default_title_prefix} {len(units) + 1}"
            units.append({"title": title[:180], "text": body})
        curr_title = None
        curr_lines = []

    blank_streak = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            blank_streak += 1
            if blank_streak >= 1 and curr_lines and curr_title is None:
                # Paragraph/blank-line unit boundary when no explicit headings are used
                flush_unit()
            continue

        m = HEADING_RE.match(stripped)
        if m:
            if curr_lines:
                flush_unit()
            curr_title = m.group(1).strip() or stripped.lstrip("#").strip()
            blank_streak = 0
            continue

        if blank_streak >= 2 and curr_lines:
            flush_unit()
        blank_streak = 0
        curr_lines.append(stripped)

    flush_unit()
    return units


def extract_units_from_upload(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    if len(raw_bytes) > MAX_CONTENT_UPLOAD_BYTES:
        raise ContentUploadError("Uploaded file exceeds 5 MB limit.", status_code=413)
    if len(raw_bytes) == 0:
        raise ContentUploadError("Uploaded file is empty.", status_code=422)

    lower_name = (filename or "upload.txt").lower()
    ext = "." + lower_name.rsplit(".", 1)[-1] if "." in lower_name else ""
    if ext not in ALLOWED_CONTENT_EXTENSIONS:
        raise ContentUploadError(
            f"Unsupported file format '{ext or 'unknown'}'. Allowed formats: .txt, .csv, .docx, .pdf",
            status_code=415,
        )

    if ext == ".txt":
        try:
            txt = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ContentUploadError("Text file must be UTF-8 encoded.", status_code=422) from exc
        units = split_raw_text_into_units(txt)
        if not units:
            raise ContentUploadError("No readable text units found in .txt file.", status_code=422)
        return units

    if ext == ".csv":
        try:
            txt = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ContentUploadError("CSV file must be UTF-8 encoded.", status_code=422) from exc
        reader = csv.DictReader(io.StringIO(txt))
        out_units: list[dict[str, Any]] = []
        for idx, row in enumerate(reader, start=1):
            norm_row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            body = norm_row.get("text") or norm_row.get("passage") or norm_row.get("content") or ""
            if not body:
                continue
            title = norm_row.get("title") or f"CSV Unit {idx}"
            kind = norm_row.get("kind") if norm_row.get("kind") in ("known_text", "unknown_text") else None
            grade_str = norm_row.get("grade") or ""
            grade = int(grade_str) if grade_str.isdigit() else None
            questions: list[dict[str, Any]] = []
            for q_idx in range(1, 5):
                qp = norm_row.get(f"q{q_idx}") or norm_row.get(f"question_{q_idx}")
                if qp:
                    ans = norm_row.get(f"a{q_idx}") or norm_row.get(f"answer_{q_idx}") or ""
                    qtype = norm_row.get(f"q{q_idx}_type") or ("inference" if q_idx == 4 else "literal")
                    questions.append({
                        "id": f"q{q_idx}",
                        "type": qtype if qtype in ("literal", "vocabulary", "inference") else "literal",
                        "prompt": qp,
                        "prompt_en": qp,
                        "expected_answers": [a.strip() for a in ans.split("|") if a.strip()],
                    })
            out_units.append({
                "title": title,
                "text": unicodedata.normalize("NFC", body),
                "kind": kind,
                "grade": grade,
                "questions": questions,
            })
        if not out_units:
            raise ContentUploadError("CSV must contain a 'text' (or 'passage') column with at least one row.", status_code=422)
        return out_units

    if ext == ".docx":
        try:
            import docx  # type: ignore[import-not-found]
            doc = docx.Document(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ContentUploadError(f"Invalid .docx file: {exc}", status_code=422) from exc

        units_docx: list[dict[str, Any]] = []
        curr_h: str | None = None
        curr_p: list[str] = []
        for para in doc.paragraphs:
            t = unicodedata.normalize("NFC", (para.text or "").strip())
            style_name = (para.style.name if para.style else "").lower()
            if not t:
                if curr_p and curr_h is None:
                    units_docx.append({"title": f"Unit {len(units_docx) + 1}", "text": "\n".join(curr_p)})
                    curr_p = []
                continue
            if "heading" in style_name or HEADING_RE.match(t):
                if curr_p:
                    units_docx.append({"title": curr_h or f"Unit {len(units_docx) + 1}", "text": "\n".join(curr_p)})
                    curr_p = []
                curr_h = HEADING_RE.sub(r"\1", t).strip()
            else:
                curr_p.append(t)
        if curr_p:
            units_docx.append({"title": curr_h or f"Unit {len(units_docx) + 1}", "text": "\n".join(curr_p)})
        if not units_docx:
            raise ContentUploadError("No text paragraphs found in .docx document.", status_code=422)
        return units_docx

    if ext == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore[import-not-found]
            reader_pdf = PdfReader(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ContentUploadError(f"Could not read PDF file: {exc}", status_code=422) from exc

        if len(reader_pdf.pages) == 0:
            raise ContentUploadError("PDF contains 0 pages.", status_code=422)
        pages_text = []
        for page in reader_pdf.pages:
            extracted = (page.extract_text() or "").strip()
            if extracted:
                pages_text.append(extracted)
        combined = "\n\n".join(pages_text).strip()
        if len(combined) < 20:
            raise ContentUploadError(
                "Scanned PDF detected — needs OCR (not supported yet). Please upload a text-based PDF, .docx, .csv, or .txt file.",
                status_code=422,
            )
        return split_raw_text_into_units(combined, default_title_prefix="PDF Unit")

    raise ContentUploadError("Unsupported upload format.", status_code=415)
