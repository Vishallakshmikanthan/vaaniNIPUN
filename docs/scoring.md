# VaaniNIPUN Scoring, Alignment & Prosody Specification (`MOD-03` / `M8`)

Every formula below is implemented identically in Python (`packages/engine/vaani_engine/`) and zero-dependency TypeScript (`packages/orf-engine/src/index.ts`), and is stamped in the footer of every student screening report card.

## 1. Orthographic & Phonetic Normalization

For every passage token $w$, two forms are maintained:
- **Display form:** Exact NFC Unicode string shown to the child (`सूरज।`).
- **Comparison key (`norm_key`):** Unicode NFC $\rightarrow$ strip `ZWJ`/`ZWNJ` $\rightarrow$ strip punctuation $\rightarrow$ map Indic numerals to ASCII `0-9` $\rightarrow$ apply pack `canonical_replacements` (e.g., Devanagari nukta & chandrabindu/anusvara equivalence; Urdu optional harakat stripping).

**Feature-Weighted Phonetic Distance $d(w_p, w_h) \in [0, 1]$:**
- $d = 0.0$ if `norm_key` matches or $(w_p, w_h)$ appears in the language pack's regional dialect `equivalence_pairs`.
- Otherwise, rule-based G2P maps each word to phoneme symbols with articulatory vectors $(\text{place}, \text{manner}, \text{voiced}, \text{length})$ (with Tamil positional voicing invariance when `positional_voicing = true`), and normalized weighted Levenshtein distance yields near-phonetic distances ($0.15\text{–}0.45$) vs. unrelated words ($\approx 1.0$).

## 2. Semi-Global Sequence Alignment & Miscue Rules

Given $n$ passage tokens and $m$ non-filler hypothesis tokens, dynamic programming minimizes edit cost with **free trailing deletions on the passage** ($\min_{1 \le i \le n} DP[i][m]$) so unread words after the child stops or hits the 60s timer cap are marked `unattempted` rather than `omitted`.

- **Attempted words (`words_attempted`):** Passage tokens from index $0$ through the last attempted token (`status_final != "unattempted"`).
- **Self-corrections (`self_corrected`):** Partial/misread token immediately followed by the expected passage word $\rightarrow$ **not counted as an error**.
- **Repetitions (`is_repetition`):** Repeated adjacent passage word $\rightarrow$ **not counted as an error** (tracked for prosody).
- **Uncertain Band (`uncertain`, Amber `?`):** Triggered when $0.18 < d \le 0.46$ or acoustic GOP confidence $\in [0.35, 0.65]$.

## 3. Core Fluency Formulas

$$\text{errors} = \text{omissions} + \text{substitutions} + \text{unprompted\_hesitations}_{\ge \theta} + (\text{insertions if enabled})$$

$$\text{words\_correct} = \max(0,\; \text{words\_attempted} - \text{errors})$$

$$\text{WCPM} = \frac{\text{words\_correct}}{\text{elapsed\_sec}} \times 60$$

$$\text{Accuracy (\%)} = \frac{\text{words\_correct}}{\max(1, \text{words\_attempted})} \times 100$$

$$\text{Aksharas Per Minute} = \frac{\sum_{w \in \{\text{correct}, \text{self\_corrected}\}} |\text{aksharas}(w)|}{\text{elapsed\_sec}} \times 60$$

While $u > 0$ amber `uncertain` words remain unresolved, VaaniNIPUN displays both bounds:
- `wcpm_pessimistic`: uncertain words counted as errors
- `wcpm_optimistic`: uncertain words counted as correct

Once the teacher resolves uncertain words and taps **Teacher Verify**, the final score locks and records an immutable SHA-256 hash-chained audit entry.
