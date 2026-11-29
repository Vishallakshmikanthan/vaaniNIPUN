# VaaniNIPUN Synthetic Determinism & Engine Parity Check (`MOD-12`)

> **Dataset:** `pilot_synthetic_v1`  
> **Mandatory Honesty Notice:** This report checks algorithmic determinism and engine parity on scripted synthetic fixtures only. It is NOT an accuracy measurement on real child speech. Real primary-school child WER/AER and teacher inter-rater agreement must be measured during consented Phase-1 school pilots (L3 readiness).

## 1. Engine Determinism Summary (Scripted Synthetic Fixtures Only)

| Check | Value | Interpretation |
| :--- | :--- | :--- |
| **Indian Language Packs Verified** | `18` | Wave 1 (12) + Wave 2 (6) scripts (LTR & RTL) |
| **Synthetic Stopwatch Delta MAE** | `0.2 WCPM` | Deterministic WCPM formula sensitivity under ±0.65s stopwatch variance |
| **Bland-Altman 95% Spread (Synthetic)** | `-0.19 (-0.48 to 0.09) WCPM` | Scripted fixture spread only — real child-speech L3 evaluation pending |

## 2. Per-Language Coverage & Readiness Matrix

| Language | Script | Wave | Readiness | C2/C3 Passages Checked | Amber Teacher-Verify % | Synthetic Delta MAE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `bn-IN` (Bengali) | `Beng` | `wave_1` | **L1** | 6 | 2.31% | 0.12 |
| `en-IN` (English (India)) | `Latn` | `wave_1` | **L2** | 6 | 2.17% | 0.15 |
| `hi-IN` (Hindi) | `Deva` | `wave_1` | **L2** | 6 | 1.39% | 0.02 |
| `mr-IN` (Marathi) | `Deva` | `wave_1` | **L1** | 6 | 2.7% | 0.25 |
| `ta-IN` (Tamil) | `Taml` | `wave_1` | **L1** | 6 | 2.3% | 0.4 |
| `te-IN` (Telugu) | `Telu` | `wave_1` | **L1** | 6 | 2.14% | 0.27 |
| `gu-IN` (Gujarati) | `Gujr` | `wave_1` | **L0** | 4 | 3.7% | 0.2 |
| `kn-IN` (Kannada) | `Knda` | `wave_1` | **L0** | 4 | 2.45% | 0.35 |
| `ml-IN` (Malayalam) | `Mlym` | `wave_1` | **L0** | 4 | 2.13% | 0.35 |
| `or-IN` (Odia) | `Orya` | `wave_1` | **L0** | 4 | 1.71% | 0.18 |
| `pa-IN` (Punjabi) | `Guru` | `wave_1` | **L0** | 4 | 1.63% | 0.05 |
| `ur-IN` (Urdu) | `Arab` | `wave_1` | **L1** | 4 | 1.25% | 0.15 |
| `as-IN` (Assamese) | `Beng` | `wave_2` | **L0** | 2 | 1.61% | 0.15 |
| `brx-IN` (Bodo) | `Deva` | `wave_2` | **L0** | 2 | 2.86% | 0.35 |
| `doi-IN` (Dogri) | `Deva` | `wave_2` | **L0** | 2 | 1.31% | 0.0 |
| `kok-IN` (Konkani) | `Deva` | `wave_2` | **L0** | 2 | 2.65% | 0.2 |
| `mai-IN` (Maithili) | `Deva` | `wave_2` | **L0** | 2 | 1.54% | 0.2 |
| `ne-IN` (Nepali) | `Deva` | `wave_2` | **L0** | 2 | 1.69% | 0.25 |

*Reproduce with: `python -m eval.run --lang all --dataset pilot_synthetic_v1`*
