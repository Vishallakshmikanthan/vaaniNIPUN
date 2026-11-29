# VaaniNIPUN v2 Scoring, Alignment & NIPUN Reference Specification (`MOD-03`)

Every formula and stage rule below is implemented identically in Python (`packages/engine/vaani_engine/`) and zero-dependency TypeScript (`packages/orf-engine/src/index.ts`), grounded in `docs/nipun_reference/lakshya.reference.json`.

## 1. Orthographic & Phonetic Normalization

For every passage token $w$, two forms are maintained:
- **Display form:** Exact NFC Unicode string shown on the calm child sheet.
- **Comparison key (`norm_key`):** Unicode NFC → strip `ZWJ`/`ZWNJ` → strip punctuation → map Indic numerals to ASCII `0-9` → apply pack `canonical_replacements` (Devanagari nukta/chandrabindu, Urdu optional harakat stripping, Assamese `ৰ`/`র`, etc.).

**Feature-Weighted Phonetic Distance $d(w_p, w_h) \in [0, 1]$:**
- $d = 0.0$ if `norm_key` matches or $(w_p, w_h)$ appears in the language pack's regional dialect `equivalence_pairs`.
- Otherwise, rule-based G2P maps each word to articulatory vectors $(\text{place}, \text{manner}, \text{voiced}, \text{length})$ (with Tamil positional voicing invariance when enabled).

## 2. Semi-Global Sequence Alignment & Miscue Rules

Dynamic programming aligns $n$ passage tokens against $m$ hypothesis tokens with **free trailing deletions on the passage** so words after a child stops or hits the configurable reading window (`60s` operational assumption) are marked `unattempted` rather than `omitted`.

- **Self-corrections (`self_corrected`):** Recognised as a positive reading strategy (`[S1:p73]`) → **never counted as an error**.
- **Repetitions (`is_repetition`):** Tracked for prosody → **not counted as an error**.
- **Amber Uncertain Band (`uncertain`):** Triggered when $0.18 < d \le 0.46$ or acoustic GOP $\in [0.35, 0.65]$ (when real forced-alignment GOP is present).

## 3. Disaggregated Observation Formulas

$$\text{errors} = \text{omissions} + \text{substitutions} + \text{unprompted\_hesitations}_{\ge \theta} + (\text{insertions if enabled})$$

$$\text{words\_correct} = \max(0,\; \text{words\_attempted} - \text{errors})$$

$$\text{WCPM} = \frac{\text{words\_correct}}{\text{elapsed\_sec}} \times 60 \qquad \text{Aksharas/Min} = \frac{\sum_{w \in \{\text{correct}, \text{self\_corrected}\}} |\text{aksharas}(w)|}{\text{elapsed\_sec}} \times 60$$

$$\text{Accuracy (\% — Observation Only)} = \frac{\text{words\_correct}}{\max(1, \text{words\_attempted})} \times 100$$

> **AC-05 Invariant:** Accuracy `%` is displayed purely as a disaggregated observation and **never** determines NIPUN reference status (no accuracy cut-off exists in `S1`, `S2`, or `S4`).

## 4. Five-Stage NIPUN Bharat Evaluation Rules (`AC-02`–`AC-07`)

- **Balvatika (`grade = 0`, `letter_sound_word_checklist`):** Teacher checklist for letter-sound recognition & simple 2–3 akshara words. **No WCPM** (`[S1:p199]`).
- **Class 1 (`grade = 1`, `sentence_reading`):** Unseen short sentences of 4–5 simple words; teacher qualitative confirmation. **No WCPM pass/fail** (`[S1:p200]`).
- **Class 2 (`grade = 2`, `orf_band`):** Approximate **45–60 WCPM** band on an 8–10 sentence unseen passage (`below_reference` / `within_reference` / `above_reference`), recording the `S1:p16` (30–35 wpm) vs `S1:p200` (45–60 wpm) source conflict transparently.
- **Class 3 (`grade = 3`, `orf_min_plus_comprehension`):** Requires **both** `WCPM >= 60` (language-dependent) **and** teacher-marked comprehension `>= 3 of 4` questions on an 8–10 sentence unseen text (`incomplete` if comprehension not finished) (`[S1:p201]`).
- **Grades 4–5 (`observation_only`):** Catch-up observation explicitly tagged `outside_nipun_lakshya` (`[S4:s7]`).
- Every evaluation appends `"National reference; language-specific SCERT/NCERT value pending [S1:p199]"` unless a State SCERT override circular is active.
