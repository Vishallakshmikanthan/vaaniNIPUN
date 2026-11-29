# VaaniNIPUN — Multilingual Oral Reading Fluency Studio

> **Voice-first, offline-capable Oral Reading Fluency (ORF) screening platform for Indian primary classrooms (NIPUN Bharat / FLN).**  
> Built on the principle of **one language-agnostic engine, 12+ data-only Indian script packs**, teacher-in-the-loop explainability, and DPDP 2023 zero-retention child privacy.

---

## Quick Start (Zero-Key Boot)

### Option A: One-Command Docker Stack (`http://localhost:3000`)
No `.env` file or API keys are required. The stack boots out-of-the-box with all 12 Indian language packs, seeded classroom roster, Classroom Simulator, Browser Speech + VAD, and Dual-Pass in-RAM alignment:

```bash
docker compose up --build
```

Open **`http://localhost:3000`** (note: browser microphone permissions require `localhost` or `HTTPS`; a 1-click **Classroom Simulator** is built right into the header so judges without a mic can test the entire flow in 60 seconds).

Optional production profiles (`PostgreSQL 16 ltree RLS` + `Redis + Speech Worker`):
```bash
docker compose --profile prod up --build
```

### Option B: Local Native Dev (Python + Node)
```bash
# Terminal 1: FastAPI Service (port 8000)
pip install -r apps/api/requirements.txt
PYTHONPATH="packages/engine:." uvicorn apps.api.main:app --port 8000

# Terminal 2: React + Vite PWA Studio (port 3000)
npm install
npm run dev:web
```

---

## Architecture & Module Map (`MOD-01` to `MOD-12`)

| Module | Path | Highlights |
| :--- | :--- | :--- |
| **`MOD-01` Shared Contracts** | `packages/contracts/` | Canonical TypeScript & Pydantic v2 contracts across PWA, Engine & API |
| **`MOD-02` 12 Language Packs** | `packs/<bcp47>/` | `hi-IN`, `en-IN`, `ta-IN`, `te-IN`, `bn-IN`, `mr-IN`, `kn-IN`, `ml-IN`, `gu-IN`, `pa-IN`, `or-IN`, `ur-IN` (RTL) |
| **`MOD-03` Isomorphic ORF Engine** | `packages/orf-engine/` & `packages/engine/` | Identical TS (`<5 ms` offline) & Python akshara segmenter, G2P phonetic distance, semi-global Needleman-Wunsch aligner & WCPM scorer |
| **`MOD-04` Classroom Audio & VAD** | `apps/web/public/vad-worklet.js` & `audioPipeline.ts` | 16 kHz mono `AudioWorklet` hysteresis VAD, 1.5s SNR noise gate, 16 kbps Opus (`~120 KB/min`), `±150 ms` local word-slice replay |
| **`MOD-05` Dual-Pass Speech Service** | `apps/api/services/speech.py` & `apps/speech-worker/` | Pass-1 CTC forced alignment + Pass-2 disfluency ASR + zero-retention RAM buffer wipe (`AUDIO_RETENTION_DAYS=0`) |
| **`MOD-06` Voice Command Parser** | `commands.py` & `FloatingVoiceDock.tsx` | Multilingual/Hinglish/Tanglish student slot builder & phonetic word-chip overrides (`"Forest sahi bola tha approve karo"`) |
| **`MOD-07` Offline Sync & RLS** | `localStore.ts` & `apps/api/db.py` | Dexie IndexedDB outbox, idempotent `/v1/sync/events`, WebCrypto AES-GCM 4-digit PIN vault, PostgreSQL `ltree` RLS |
| **`MOD-08` Two-Persona Classroom UI** | `apps/web/src/components/` | Calm alabaster Child Reading sheet (zero error colours) + `<25s` Teacher Review dossier + Bubblewrap TWA APK manifest |
| **`MOD-09` Indic Reports & Exports** | `reports.py` & `configs/exports/*.yaml` | Offline Skia/HarfBuzz `@media print` PDF + Server WeasyPrint PDF + YAML-mapped `UDISE+`, `NIPUN Lakshya`, `SARAL`, `TN EMIS` CSVs |
| **`MOD-10` Analytics & k-Anonymity** | `RosterAndAnalyticsView.tsx` | Teacher Akshara/Conjunct Bottleneck Heatmap + `k >= 10` k-anonymized BRP/DIET block views |
| **`MOD-11` DPDP 2023 & AppSec** | `PrivacyAndAuditView.tsx` | Consent ledger, 1-click cascading student purge, strict local-font CSP, SHA-256 hash-chained audit trail |
| **`MOD-12` Evaluation Harness** | `eval/run.py` | CLI computing WER/AER, miscue F1, WCPM MAE, Bland-Altman 95% LoA, and Cohen's $\kappa$ |

---

## Mandatory Honesty & Governance Notes

1. **No Fake Government API Claims:** Public write APIs do not exist for UDISE+, VSK, NIPUN Lakshya, or SARAL. VaaniNIPUN outputs **register-ready CSV/JSON exports** formatted via `configs/exports/*.yaml` for frictionless entry.
2. **Benchmarks Are Config, Not Code:** All WCPM and accuracy cut-offs live in `packs/<code>/benchmarks.json` with a mandatory `source` citation and display a **`PROVISIONAL BENCHMARK`** badge until state SCERT circulars are formally signed off.
3. **Cross-Linguistic Comparability:** Agglutinative Dravidian scripts (`ta-IN`, `te-IN`, `kn-IN`, `ml-IN`) have longer multi-morpheme words than analytic scripts. Never compare raw WCPM across languages; `aksharas_per_min` is tracked alongside WCPM.
4. **Child Speech Domain Gap:** Scripted synthetic fixtures (`eval/run.py`) verify algorithmic determinism; real classroom accuracy must be measured on consented primary-school child speech during Phase-1 pilots.
5. **Screening Aid Only:** Every result requires teacher confirmation and is never used to publicly rank children.

---

## Verification Commands

```bash
# 1. Validate all 12 Indic Language Packs (NFC, JSON Schema, UI keys, benchmark sources)
PYTHONPATH="packages/engine:." python -m vaani_engine.validate_packs

# 2. Run Python Engine Parity + FastAPI RLS / Sync / DPDP Integration Suite
PYTHONPATH="packages/engine:." python -m pytest packages/engine/tests/test_engine_parity.py apps/api/tests/test_api_integration.py -v

# 3. Run Isomorphic TypeScript Engine Golden Tests & Full Production Build
npm run test:ts
npm run typecheck
npm run build

# 4. Generate Reproducible Evaluation Report (docs/evaluation-report.md)
PYTHONPATH="packages/engine:." python -m eval.run --lang all --dataset pilot_synthetic_v1
```
