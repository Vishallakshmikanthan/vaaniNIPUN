# VaaniNIPUN v2 — Pan-India NIPUN Bharat Reading Observation Studio

> **Stress-free, offline-first, ASR-optional Reading Observation platform for Indian primary & multigrade classrooms (Balvatika through Class 3 + Class 4–5 catch-up).**  
> Built on **one open isomorphic engine, 18 data-only Indian language packs + Community Tribal MLE template**, strict MoE NIPUN Bharat Lakshya citations (`[S1]`/`[S2]`/`[S4]`), teacher-in-the-loop autonomy, and child data minimisation.

---

## Quick Start (Zero-Key Boot — No `.env` Required)

### Option A: One-Command Docker Stack (`http://localhost:3000`)
No `.env` file or secret API keys are needed. Boots immediately with all **18 Indian language packs**, locally bundled Indic fonts, seeded single-grade & multigrade classrooms, L0 offline tap running-record, and explicit 1-click Sample Demo:

```bash
docker compose up --build
```

Open **`http://localhost:3000`**. Unconfigured optional cloud adapters (`SARVAM_API_KEY`, `BHASHINI_API_KEY`, `WHISPER_URL`) honestly show **`key_not_set`** while L0 Manual-Assist, Browser Speech + VAD, and the Sample Demo work out of the box.

Optional production profiles (`PostgreSQL 16 ltree RLS` + `Redis + Speech Worker`):
```bash
docker compose --profile prod up --build
```

### Option B: Local Native Dev (Python + Node)
```bash
# Terminal 1: FastAPI Service (port 8000)
pip install -r apps/api/requirements.txt
PYTHONPATH="packages/engine:." uvicorn apps.api.main:app --port 8000

# Terminal 2: React + Vite Offline PWA Studio (port 3000)
npm install
npm run dev:web
```

---

## NIPUN Bharat Alignment (Evidence-Backed — `docs/nipun_reference/`)

All official MoE documents and state compendiums are preserved in [`docs/nipun_reference/sources/`](docs/nipun_reference/sources/BIBLIOGRAPHY.md), codified in [`docs/nipun_reference/lakshya.reference.json`](docs/nipun_reference/lakshya.reference.json), and detailed module-by-module in [`docs/nipun_reference/VAANINIPUN_NEXT_PHASE_MASTER_PLAN.md`](docs/nipun_reference/VAANINIPUN_NEXT_PHASE_MASTER_PLAN.md):

| NIPUN Stage | Assessment Mode | Published National Reference (`[S1]` / `[S2]` / `[S4]`) |
| :--- | :--- | :--- |
| **Balvatika (Age 5–6)** | `letter_sound_word_checklist` | Letters & sounds + simple 2–3 akshara words. **No WCPM score** `[S1:p199]`. |
| **Class 1 (Age 6–7)** | `sentence_reading` | Reads small unseen sentences of 4–5 simple words. **No WCPM pass/fail** `[S1:p200]`. |
| **Class 2 (Age 7–8)** | `orf_band` | Unknown 8–10 sentence text at **approx. 45–60 WCPM** (`source_conflicts` logs `S1:p16` vs `S1:p200`) + observational comprehension `[S1:p200, S2:p12]`. |
| **Class 3 (Age 8–9)** | `orf_min_plus_comprehension` | Unknown 8–10 sentence text at **≥ 60 WCPM** (language-dependent) **AND ≥ 3 of 4 teacher-marked comprehension answers** `[S1:p201, S2:p13]`. |
| **Grades 4–5** | `observation_only` | Catch-up observation — explicitly labelled **outside NIPUN Lakshya** `[S4:s7]`. |

- **No Accuracy Cut-Off Gating (`AC-05`):** Accuracy `%` is displayed purely as a disaggregated observation metric; it never gates NIPUN status.
- **Official MoE 4-Level SBA Continuum (`[S1:p137]`):** Every observation supports `Level I`–`Level IV` placement plus official `ECL1`/`ECL2` outcome tags (`[S1:pp273–279]`) feeding Holistic Progress Cards (HPC) without child ranking.
- **Language-Specific Values Pending (`[S1:p199]`):** Benchmarks are labelled *"National reference; language-specific SCERT/NCERT value pending"* until a State SCERT uploads a cited override circular.

---

## Pan-India Language Coverage (`18 Live Packs` + Tribal MLE Template)

- **Wave 1 (12 Core Packs):** Hindi (`hi-IN`, L2), English India (`en-IN`, L2), Tamil (`ta-IN`, L1), Telugu (`te-IN`, L1), Bengali (`bn-IN`, L1), Marathi (`mr-IN`, L1), Urdu RTL (`ur-IN`, L1), Kannada (`kn-IN`, L0), Malayalam (`ml-IN`, L0), Gujarati (`gu-IN`, L0), Punjabi (`pa-IN`, L0), Odia (`or-IN`, L0).
- **Wave 2 (+6 Scheduled Languages Live Today at L0):** Assamese (`as-IN`), Konkani (`kok-IN`), Maithili (`mai-IN`), Nepali (`ne-IN`), Bodo (`brx-IN`), Dogri (`doi-IN`).
- **Community Tribal MLE Template (`packs/_community_tribal_template/`):** Grounded in Odisha's 21-language tribal MLE programme (`[S1:p264]`) so any DIET/NGO can launch Santali, Gondi, Kui, or Mundari offline at **L0 Manual-Assist** with zero code changes.

---

## Architecture & Module Map (`MOD-01` – `MOD-12`)

| Module | Path | Highlights |
| :--- | :--- | :--- |
| **`MOD-01` Contracts v2 & Open Schema** | `packages/contracts/` | Synchronized TS & Pydantic v2 contracts + `reading_observation.v1.schema.json` |
| **`MOD-02` 18 Indian Packs + Profiles** | `packs/<bcp47>/` | Cited NIPUN v2 benchmarks, `profile.json` (`L0–L4`), 8–10 sentence unseen passages & 4 Qs |
| **`MOD-03` Isomorphic 5-Stage Engine** | `packages/orf-engine/` & `packages/engine/` | Identical TS (`<5ms` offline) & Python akshara aligner, G2P distance, 5-stage NIPUN scorer |
| **`MOD-04` L0 Tapper & Classroom Audio** | `apps/web/src/lib/audioPipeline.ts` | Upgraded 3-state offline tap running-record + 60s cutoff + `AudioWorklet` VAD + `±150ms` replay |
| **`MOD-05` Honest Speech Adapters** | `apps/api/services/speech.py` | Zero fake byte-entropy GOP; circuit-breaker Whisper/Sarvam/Bhashini adapters + RAM zero-wipe |
| **`MOD-06` Multilingual Voice Commands** | `commands.py` & `FloatingVoiceDock.tsx` | Multilingual/Hinglish student slot & phonetic word-chip override parser |
| **`MOD-07` Offline Sync, Multigrade & RLS** | `localStore.ts` & `apps/api/db.py` | Dexie unseen-passage rotation (`AC-08`), outbox sync, WebCrypto PIN vault, Multigrade rooms, SCERT overrides |
| **`MOD-08` 5-Stage Classroom Studio** | `apps/web/src/components/` | `READY → READING → UNDERSTANDING → OBSERVATION → HPC & PTM` + Practice Mode + 12 bundled Indic fonts |
| **`MOD-09` HPC PDF, PTM Slip & Draft CSVs** | `reports.py` & `configs/exports/*.yaml` | Disaggregated HarfBuzz HPC PDF, WhatsApp/Print Parent PTM Slip (`[S3:p76]`), `reading_observation.v1` JSON |
| **`MOD-10` Blackboard Drill, Spot Check & `k≥10`** | `RosterAndAnalyticsView.tsx` | 10-Min Next-Period Blackboard Drill, ARP Random 3-Student Spot Check (`[S3:pp46,51]`), `k >= 10` Block view |
| **`MOD-11` Data Minimisation & Audit** | `PrivacyAndAuditView.tsx` | Audio Data-Flow Disclosure, consent ledger, 1-click purge, SHA-256 hash-chained audit trail |
| **`MOD-12` Synthetic Determinism & Hygiene** | `eval/run.py` & `scripts/check_alignment_hygiene.py` | Deterministic parity report + CI banned-phrase, citation, and pack-mirror gates |

---

## Mandatory Honesty & Governance Disclosures

1. **No Government Write APIs Claimed:** Exports use the open `reading_observation.v1` JSON Schema and clearly labelled **Community Draft Mappings** (pending official state SCERT/EMIS template confirmation).
2. **Privacy & Legal Posture:** Designed for child data minimisation following NDEAR open principles (`[S1:p249]`); formal DPDP legal counsel review is pending prior to live school pilots. Browser WebSpeech sends audio to browser vendor servers and is explicitly disclosed as non-private.
3. **Child Speech Evaluation:** `docs/evaluation-report.md` verifies synthetic algorithmic determinism only; real child-speech error rates (`L3`) require consented classroom recordings in Phase-1 pilots.
4. **Cross-Linguistic Caution (`[S1:p50]`):** Never compare raw WCPM across scripts (especially agglutinative Dravidian scripts or complex orthographies like Tamil, Urdu, and English); `aksharas_per_min` is always tracked alongside WCPM.

---

## Verification Commands

```bash
# 1. Rebuild & mirror all 18 packs + run strict NIPUN pack validator (AC-01..AC-12)
python scripts/build_language_packs.py
PYTHONPATH="packages/engine:." python -m vaani_engine.validate_packs

# 2. Run Alignment Hygiene Gate (banned phrases, citations, pack mirror — AC-01, AC-11, AC-14)
python scripts/check_alignment_hygiene.py

# 3. Run Python Engine Parity + FastAPI v2 Integration Suite (SCERT, Comprehension, Spot-Check, RLS, k>=10)
PYTHONPATH="packages/engine:." python -m pytest packages/engine/tests/test_engine_parity.py apps/api/tests/test_api_integration.py -v

# 4. Run TypeScript Engine Golden Tests, Typecheck & Production Build
npm run test:ts
npm run typecheck
npm run build

# 5. Regenerate Synthetic Determinism & Parity Check Report
PYTHONPATH="packages/engine:." python -m eval.run --lang all --dataset pilot_synthetic_v1
```
