# VaaniNIPUN Reproducible Evaluation Report (`MOD-12`)

> **Dataset:** `pilot_synthetic_v1`  
> **Honesty Note:** Evaluated on scripted synthetic classroom fixtures with known miscues and stopwatch variance. Real consented primary-school child speech will have higher recognizer error and must be measured in Phase-1 school pilots before making accuracy claims.

## 1. Aggregate Psychometric & Alignment Agreement

| Metric | Value | Notes |
| :--- | :--- | :--- |
| **Languages Evaluated** | `12` | Tier-A + Tier-B Indian scripts (LTR & RTL) |
| **WCPM Mean Absolute Error (Pre-Override)** | `0.78 WCPM` | Prior to teacher resolving amber uncertain words |
| **Bland-Altman 95% Limits of Agreement** | `-0.18 (-2.4 to 2.03) WCPM` | System vs. reference stopwatch calculation |
| **Benchmark Agreement (Cohen's $\kappa$)** | `1.0` | Provisional NIPUN threshold status agreement |
| **Omission F1** | `1.0` | P=1.0, R=1.0 |
| **Substitution F1** | `1.0` | P=1.0, R=1.0 |
| **Self-Correction F1** | `1.0` | P=1.0, R=1.0 |

## 2. Per-Language Breakdown

| Language | Script | Passages | Pre-Review Amber/Diff % | Akshara Diff % | WCPM MAE |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `bn-IN` (Bengali) | `Beng` | 2 | 0.0% | 0.0% | 0.5 |
| `en-IN` (English (India)) | `Latn` | 3 | 0.74% | 0.44% | 0.5 |
| `hi-IN` (Hindi) | `Deva` | 3 | 0.83% | 0.38% | 1.47 |
| `mr-IN` (Marathi) | `Deva` | 2 | 1.72% | 0.63% | 0.5 |
| `ta-IN` (Tamil) | `Taml` | 2 | 0.0% | 0.0% | 0.9 |
| `te-IN` (Telugu) | `Telu` | 2 | 0.0% | 0.0% | 0.7 |
| `gu-IN` (Gujarati) | `Gujr` | 1 | 0.0% | 0.0% | 0.3 |
| `kn-IN` (Kannada) | `Knda` | 1 | 0.0% | 0.0% | 1.0 |
| `ml-IN` (Malayalam) | `Mlym` | 1 | 0.0% | 0.0% | 2.1 |
| `or-IN` (Odia) | `Orya` | 1 | 4.0% | 1.45% | 0.4 |
| `pa-IN` (Punjabi) | `Guru` | 1 | 3.57% | 1.61% | 0.1 |
| `ur-IN` (Urdu) | `Arab` | 1 | 3.03% | 1.65% | 0.7 |

*Reproduce with: `python -m eval.run --lang all --dataset pilot_synthetic_v1`*
