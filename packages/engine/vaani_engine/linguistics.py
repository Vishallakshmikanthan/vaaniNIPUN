"""
MOD-03 (Part 1): Language-Agnostic Indic & Latin Tokenizer, Orthographic Normalizer,
Akshara Segmenter, Rule-Based G2P, and Feature-Weighted Phonetic Distance.
Zero language-specific `if lang == ...` branches — all behavior driven by pack JSON data.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

PUNCT_STRIP_RE = re.compile(r"[.,!?;:।॥؟،\"'“”‘’()\[\]{}\-—…/\\]+")


@dataclass(frozen=True)
class PassageToken:
    idx: int
    display: str
    norm_key: str
    aksharas: list[str]
    phonemes: list[str]
    is_phrase_boundary: bool


def segment_aksharas(word: str, virama_chars: set[str] | None = None) -> list[str]:
    viramas = virama_chars or {
        "\u094d", "\u09cd", "\u0a4d", "\u0acd", "\u0b4d",
        "\u0bcd", "\u0c4d", "\u0ccd", "\u0d4d",
    }
    clean = PUNCT_STRIP_RE.sub("", unicodedata.normalize("NFC", word)).strip()
    if not clean:
        return []
    clusters: list[str] = []
    current = ""
    chars = list(clean)
    i = 0
    while i < len(chars):
        ch = chars[i]
        cat = unicodedata.category(ch)
        if not current:
            current = ch
        elif cat.startswith("M") or ch in ("\u200d", "\u200c"):
            current += ch
            if ch in viramas and i + 1 < len(chars):
                i += 1
                current += chars[i]
        elif current and current[-1] in viramas:
            current += ch
        else:
            clusters.append(current)
            current = ch
        i += 1
    if current:
        clusters.append(current)
    return clusters


def normalize_token(token: str, pack: dict[str, Any]) -> str:
    ortho = pack["orthography"]
    s = unicodedata.normalize("NFC", token) if ortho.get("nfc", True) else token
    if ortho.get("strip_zw", True):
        s = s.replace("\u200d", "").replace("\u200c", "")
    s = PUNCT_STRIP_RE.sub("", s).strip()
    if ortho.get("lowercase_latin", True):
        s = s.lower()
    for src, dst in ortho.get("numeral_map", {}).items():
        s = s.replace(src, dst)
    for src, dst in ortho.get("canonical_replacements", {}).items():
        s = s.replace(src, dst)
    return unicodedata.normalize("NFC", s)


def g2p(norm_word: str, pack: dict[str, Any]) -> list[str]:
    phon_cfg = pack["phonemes"]
    ortho = pack["orthography"]
    table: dict[str, str] = phon_cfg.get("grapheme_to_phoneme", {})
    viramas = set(ortho.get("virama_chars", []))

    # Sort multi-character graphemes longest-first (e.g. 'th', 'sh', 'kh')
    keys_sorted = sorted(table.keys(), key=len, reverse=True)
    phonemes: list[str] = []
    i = 0
    n = len(norm_word)
    while i < n:
        if norm_word[i] in viramas:
            i += 1
            continue
        matched = False
        for k in keys_sorted:
            if k and norm_word.startswith(k, i):
                phonemes.append(table[k])
                i += len(k)
                matched = True
                break
        if not matched:
            ch = norm_word[i]
            if not unicodedata.category(ch).startswith("M"):
                phonemes.append(ch)
            i += 1

    if ortho.get("schwa_deletion_word_final", False) and len(phonemes) > 2 and phonemes[-1] == "a":
        phonemes = phonemes[:-1]

    return phonemes


def _feature_sub_cost(p1: str, p2: str, features: dict[str, dict[str, Any]], positional_voicing: bool) -> float:
    if p1 == p2:
        return 0.0
    f1 = features.get(p1)
    f2 = features.get(p2)
    if not f1 or not f2:
        return 0.75
    if f1["type"] != f2["type"]:
        return 0.95

    place_diff = abs(float(f1["place"]) - float(f2["place"]))
    manner_diff = abs(float(f1["manner"]) - float(f2["manner"]))
    voice_diff = 0.0 if positional_voicing else abs(float(f1["voiced"]) - float(f2["voiced"]))
    len_diff = abs(float(f1["length"]) - float(f2["length"]))

    if f1["type"] == "vowel":
        # Short/long vowel confusion (e.g. ि vs ी, ु vs ू) is very common in ASR & dialectal speech
        raw = 0.35 * place_diff + 0.25 * manner_diff + 0.18 * len_diff
    else:
        raw = 0.42 * place_diff + 0.30 * manner_diff + 0.18 * voice_diff + 0.10 * len_diff
    return min(0.95, max(0.08, round(raw, 4)))


def phon_distance(word_a: str, word_b: str, pack: dict[str, Any]) -> float:
    """
    Returns [0.0, 1.0]:
    - 0.0 for exact normalized match or pack-defined dialect equivalence pair
    - ~0.12..0.45 for near-phonetic substitutions
    - -> 1.0 for unrelated words
    """
    na = normalize_token(word_a, pack)
    nb = normalize_token(word_b, pack)
    if not na and not nb:
        return 0.0
    if not na or not nb:
        return 1.0
    if na == nb:
        return 0.0

    # Zero-cost regional/dialect equivalence table from pack
    for pair in pack["phonemes"].get("equivalence_pairs", []):
        if len(pair) == 2:
            pa = normalize_token(pair[0], pack)
            pb = normalize_token(pair[1], pack)
            if (na == pa and nb == pb) or (na == pb and nb == pa):
                return 0.0

    seq_a = g2p(na, pack)
    seq_b = g2p(nb, pack)
    if not seq_a or not seq_b:
        return 1.0
    if seq_a == seq_b:
        return 0.05

    features = pack["phonemes"].get("features", {})
    pos_voicing = bool(pack["orthography"].get("positional_voicing", False))

    m, n = len(seq_a), len(seq_b)
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        dp[i][0] = i * 0.70
    for j in range(1, n + 1):
        dp[0][j] = j * 0.70

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            sub = _feature_sub_cost(seq_a[i - 1], seq_b[j - 1], features, pos_voicing)
            dp[i][j] = min(
                dp[i - 1][j - 1] + sub,
                dp[i - 1][j] + 0.65,
                dp[i][j - 1] + 0.65,
            )

    norm_denom = max(m, n) * 0.85
    return round(min(1.0, dp[m][n] / max(0.85, norm_denom)), 4)


def tokenize_passage(text: str, pack: dict[str, Any]) -> list[PassageToken]:
    ortho = pack["orthography"]
    boundaries = set(ortho.get("sentence_boundaries", []) + ortho.get("phrase_boundaries", []))
    viramas = set(ortho.get("virama_chars", []))

    raw_words = [w for w in unicodedata.normalize("NFC", text).strip().split() if w]
    tokens: list[PassageToken] = []
    for idx, disp in enumerate(raw_words):
        nkey = normalize_token(disp, pack)
        if not nkey:
            continue
        aks = segment_aksharas(disp, viramas)
        phons = g2p(nkey, pack)
        is_bound = any(disp.endswith(b) for b in boundaries)
        tokens.append(
            PassageToken(
                idx=len(tokens),
                display=disp,
                norm_key=nkey,
                aksharas=aks if aks else [nkey],
                phonemes=phons,
                is_phrase_boundary=is_bound,
            )
        )
    return tokens
