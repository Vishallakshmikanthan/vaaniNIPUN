# VaaniNIPUN v2 — Full Module-Wise Production & Pan-India NIPUN Bharat Implementation Plan

> **Prepared:** 29 Nov 2026 | **Target:** Complete Production-Grade Delivery for Scaler x Wispr Flow "Build for Bharat" (All-India NIPUN Bharat FLN Alignment)
> **Canonical Evidence Location:** `docs/nipun_reference/` (all 7 official/secondary source PDFs preserved in `docs/nipun_reference/sources/`, indexed in `sources/BIBLIOGRAPHY.md`, machine-readable Lakshya rules in `lakshya.reference.json`).

---

## 1. Product Philosophy & Evidence Foundation

### 1.1 Why Teachers Will Actually Use VaaniNIPUN (Zero "Old Method Was Better" Friction)
Grounded directly in MoE's behavioral sustainability framework (`[S1:pp252–253]`), state monitoring lessons (`[S3:pp28–29, 46–56, 76–77]`), and the 2026 IJVRA field-challenges analysis (`[S6:pp6–7]`):
- **Faster than paper & stopwatch (>50% time saved, matching Haryana FLN Stack `[S3:p50]`):** 1-tap Fast-Lane launches straight from the class or multigrade queue with student grade, language, stage mode, and next unseen passage pre-selected, plus a `<1s` **"Verify & Next Student →"** baton.
- **Works in Multigrade Rural Classrooms (`[S3:p28]`):** One teacher room can hold Balvatika, Class 1, Class 2, and Class 3 students simultaneously; tapping any child automatically switches the assessment mode to match their exact NIPUN stage.
- **100% Honest & Resilient Offline (`L0` Manual-Assist):** Never fakes speech transcripts or byte-entropy confidence when offline or in an ASR-unverified language. An upgraded tactile 3-state running-record tapper (`✕ Omitted` / `⇄ Substituted` / `↺ Self-Corrected` + `Mark Last Word Read`) beats paper even with zero mic and zero internet.
- **Immediate Classroom Payback (Not Just Upward Reporting `[S6:p7]`):** Every assessment cycle generates a **10-Minute Next-Period Blackboard Mini-Lesson** from the class Akshara Bottleneck Heatmap and **1-Tap Local-Language Parent PTM Slips (`Abhibhavak Baithak`, `[S3:p76]`)**.
- **Joyful, Stress-Free Pedagogy (`[S1:p24, p136, S2:p15]`):** Includes an unscored **Practice Reading Mode** (no timer, no stored score), calm alabaster child reading sheets with zero red marks, constructive **MoE 4-Level SBA Progress Continuum (`Level I–IV`, `[S1:p137]`)**, and zero child ranking.

### 1.2 Verified 7-PDF Source Register (`docs/nipun_reference/sources/`)
| Source ID | File in `docs/nipun_reference/sources/` | Authority Tier | Key Verified Facts Used |
| :--- | :--- | :---: | :--- |
| **`S1`** | `825047249-nipun-bharat-eng-1.pdf` (332 pp.) | **A** | Balvatika–Class 3 Lakshyas (`pp.199–201`), Fluency 4-dimensions & 12s decoding rule (`pp.73–75`), Orthographic complexity Tamil/Urdu/English (`p.50`), NCERT ORF study & SCERT state targets (`pp.25, 188, 199`), 4-Level SBA Continuum (`p.137`), Teacher autonomy (`p.136`), CWSN non-diagnostic referral (`p.24`), HPC disaggregated 2–3x/yr (`pp.205, 250`), NDEAR data standards (`p.249`), Odisha 21-language Tribal MLE (`p.264`), Official `ECL1`/`ECL2` outcome codes (`pp.273–279`), Behavioral sustainability (`pp.252–253`). |
| **`S2`** | `NIPUNBharat_web.pdf` (33 pp.) | **A** | Lakshyas (`pp.12–13`), stress-free assessment (`p.15`), Holistic Progress Cards (`p.16`), mother-tongue learning (`p.5`). |
| **`S3`** | `NIPUN Bharat Mission Compedium.pdf` (82 pp.) | **A / B** | MP Multigrade Teacher Guide (`pp.28–29`), MP `SHIKSHA MP` random 3-student spot checks (`pp.46–47`), Haryana FLN Stack 50% time reduction (`pp.49–50`), Tamil Nadu `Palli Paarvai` offline bilingual observation (`pp.51–52`), Gujarat `VSK` AI ORF (`pp.55–56`), Telangana FLN progression (`pp.12–13, 53–54`), Bihar Monthly PTM `Abhibhavak Baithak` (`pp.76–77`). |
| **`S4`** | `doc20217531.pdf` (25 slides) | **A** | Fluency definition (`s5`), Grade 3 vision / not later than Grade 5 catch-up (`s7`), Objectives (`s8`), Lakshyas (`s11`), Assessment (`s12`), NDEAR monitoring (`s23`). |
| **`S5`** | `2024060288.pdf` (2 pp.) | **B-** | Secondary school note (never used as primary benchmark rule). |
| **`S6`** | `Primary_Education_and_NIPUN_Bharat_Scheme_Strength.pdf` (8 pp., IJVRA 2026) | **B** | Teacher shortages, high PTR, multigrade classrooms, digital divide, reporting fatigue (`pp.3, 6–7`). |
| **`S7`** | `nipun-bharat-goals-implementation-impact.pdf` (4 pp.) | **C** | Vendor blog (never cited for policy or benchmarks). |

---

## 2. Testable NIPUN Alignment Contract (`AC-01` – `AC-15`)

| Rule ID | Mandatory Engineering Invariant | Verification Gate |
| :--- | :--- | :--- |
| **`AC-01`** | Every benchmark row cites registered `source_refs` (`S1`, `S2`, `S4`, or registered `SCERT_*` circular). Zero `"2022-07-05"` dates anywhere. | `vaani_engine.validate_packs` + `check_alignment_hygiene.py` |
| **`AC-02`** | Balvatika (`grade=0`) uses `letter_sound_word_checklist` and Class 1 (`grade=1`) uses `sentence_reading` — neither computes WCPM pass/fail. | Python & TS parity tests |
| **`AC-03`** | Class 2 (`grade=2`) uses `orf_band` (`45–60`, `approximate: true`) with `source_conflicts` logging `S1:p16` (30–35 wpm) vs `S1:p200` (45–60 wpm). | Boundary golden tests (`44.9, 45.0, 60.0, 60.1`) |
| **`AC-04`** | Class 3 (`grade=3`) uses `orf_min_plus_comprehension` requiring `WCPM >= 60` **AND** `comprehension >= 3 of 4`; missing comprehension returns `incomplete`. | 2×3 truth-table golden tests |
| **`AC-05`** | Accuracy `%` NEVER gates benchmark status; displayed strictly as a disaggregated observation. | Accuracy invariance unit test |
| **`AC-06`** | Grades 4–5 return `stage_mode="observation_only"`, `scope="outside_nipun_lakshya"`. | Grade 4–5 unit tests |
| **`AC-07`** | Benchmarks resolve by `(lang, grade, state)`; unconfirmed languages show `"National reference; language-specific SCERT/NCERT value pending"`; SCERT overrides require circular citation + approver. | Engine lookup + API override integration tests |
| **`AC-08`** | Class 2 & 3 passages are `unknown_text_eligible: true`, contain **8–10 sentences**, list `review_status` and structured `questions[]` (4 for Class 3, 3 for Class 2), and local device history avoids repeating passages per student. | Pack validator + Dexie selector test |
| **`AC-09`** | Reading Observation reports are strictly disaggregated (Speed, Accuracy, Prosody `[Approximate]`, Comprehension `x/4`, SBA `Level I–IV`, `ECL1`/`ECL2` tag, Teacher Note, Non-Diagnostic Referral). Zero composite score or ranking. | Report HTML assertion test |
| **`AC-10`** | Per-child observations are teacher/head-teacher only; Block/District/State dashboards enforce strict `k >= 10` suppression. | FastAPI RLS + k-anonymity tests |
| **`AC-11`** | Zero banned/overstated claims (`"register-ready"`, `"NIPUN Lakshya Classroom Screening Sheet"`, `"DPDP compliant"`, `"integrates with UDISE+"`, `"100% aligned"`, unqualified synthetic F1/Kappa accuracy claims). | `scripts/check_alignment_hygiene.py` |
| **`AC-12`** | Every language pack has a validated `profile.json` exposing Readiness Level `L0–L4`, orthographic complexity caveat (`[S1:p50]`), and verified ASR matrix (no unverified ASR guesses). | Pack validator + UI render |
| **`AC-13`** | Live mic recording NEVER silently injects simulator words on empty transcript; server speech worker NEVER generates fake byte-entropy GOP scores. | Speech adapter + UI fallback tests |
| **`AC-14`** | All 12 core scripts (covering all 18 Wave 1 + Wave 2 languages) have locally bundled `@fontsource` fonts and `packs/` mirrors `apps/web/public/packs/` byte-for-byte. | Build + hygiene mirror test |
| **`AC-15`** | Clean-machine `docker compose up --build` runs with zero `.env`, serves `http://localhost:3000`, and labels unconfigured cloud ASR `"Key Not Set"`. | Docker clean-boot verification |

---

## 3. Complete Module-Wise Engineering Plan (`MOD-01` – `MOD-14`)

### `MOD-01`: Canonical Shared Contracts v2 & `reading_observation.v1` JSON Schema
- **Files:** `packages/contracts/src/index.ts`, `packages/engine/vaani_engine/contracts.py`, `packages/contracts/schemas/reading_observation.v1.schema.json`.
- **Changes:**
  - Bump `ENGINE_VERSION = "2.0.0"`, `CONTRACT_VERSION = "2.0.0"`.
  - Add `StageAssessmentMode`, `BenchmarkReferenceStatus` (`within_reference`, `above_reference`, `below_reference`, `incomplete`, `observation_only`), `SbaProgressLevel` (`level_1`–`level_4`), `LanguageReadinessLevel` (`L0`–`L4`), `ComprehensionQuestion`, `ComprehensionResponseItem`, `ComprehensionResult`, `TeacherObservationNotes`, `BenchmarkRowV2`, `LanguageProfile`.
  - Publish open, versioned `reading_observation.v1.schema.json` aligned with NDEAR interoperability principles (`[S1:p249–250]`).

### `MOD-02`: Pan-India 18-Language Data Packs v2 + Community Tribal MLE Pack Template
- **Files:** `packs/schema.json`, `packs/<18 languages>/{manifest,profile,orthography,phonemes,commands,passages,benchmarks,ui}.json`, `packs/_community_tribal_template/`, `scripts/build_language_packs.py`.
- **Pan-India Coverage Delivered Today (18 Languages + Tribal Template):**
  - **Wave 1 — Core 12 Scheduled + English:** `hi-IN` (Hindi), `en-IN` (English India), `ta-IN` (Tamil), `te-IN` (Telugu), `bn-IN` (Bengali), `mr-IN` (Marathi), `kn-IN` (Kannada), `ml-IN` (Malayalam), `gu-IN` (Gujarati), `pa-IN` (Punjabi), `or-IN` (Odia), `ur-IN` (Urdu RTL).
  - **Wave 2 — +6 Scheduled Indian Languages (Live Today at L0/L1!):** `as-IN` (Assamese — Bengali-Assamese script), `kok-IN` (Konkani — Devanagari), `mai-IN` (Maithili — Devanagari), `ne-IN` (Nepali — Devanagari), `brx-IN` (Bodo — Devanagari), `doi-IN` (Dogri — Devanagari).
  - **Wave 3 Roadmap (Post-Finale):** `sa-IN` (Sanskrit), `sd-IN` (Sindhi), `ks-IN` (Kashmiri), `mni-IN` (Manipuri/Meitei Mayek), `sat-IN` (Santali/Ol Chiki) + **Community Tribal MLE Template** (`packs/_community_tribal_template/README.md` + starter JSONs grounded in Odisha's 21-language MLE programme `[S1:p264]`).
- **Content Standards:**
  - Cited `benchmarks.json` v2 across Grades `0` (Balvatika) through `5` (zero `accuracy_min`, zero `"2022-07-05"`).
  - Every pack has `profile.json` (`readiness_level`, orthographic complexity caveat `[S1:p50]`, verified ASR matrix).
  - Every language has Balvatika word/letter cards, Class 1 sentence sets (4–5 words), and 8–10 sentence unseen Class 2 (3 questions) & Class 3 (4 questions) passages (3 each for 6 Tier-A languages; 1–2 each for all other 12 languages), tagged `unknown_text_eligible: true`, `review_status: "draft_unreviewed"`.
  - Automated mirror from `packs/` → `apps/web/public/packs/` with zero drift.

### `MOD-03`: Isomorphic Stage-Aware ORF Engine v2 (Python + TypeScript Parity)
- **Files:** `packages/engine/vaani_engine/{scorer.py,packs.py,validate_packs.py}`, `packages/orf-engine/src/index.ts`, `packages/engine/tests/test_engine_parity.py`, `packages/orf-engine/test/engine.test.ts`.
- **Changes:**
  - Implement identical 5-stage NIPUN evaluation (`letter_sound_word_checklist`, `sentence_reading`, `orf_band`, `orf_min_plus_comprehension`, `observation_only`) in Python & TS.
  - Remove accuracy gating (`AC-05`); retain accuracy as a disaggregated observation metric.
  - Keep self-corrections & repetitions non-penalized (`[S1:p73]`).
  - Add `apply_comprehension_and_notes()` for `<5ms` live updates when teacher marks comprehension questions, checklists, or SBA `Level I–IV`.
  - Support dynamic state benchmark overrides `(lang, grade, state)`.

### `MOD-04`: Classroom Audio, Upgraded L0 Manual-Assist Running Record & Honest Fallback
- **Files:** `apps/web/src/lib/audioPipeline.ts`, `apps/web/src/components/AssessmentStudioView.tsx`.
- **Changes:**
  - Upgrade **L0 Live Teacher Tap** to a full tactile running-record: `1 tap = Omitted (✕)`, `2 taps = Substituted (⇄)`, `3 taps = Self-Corrected (↺)`, `4 taps = Reset (✓)` + **"Mark Last Word Read"** 60s cutoff button.
  - Remove silent simulator word injection when live mic returns empty (`AC-13`); gracefully transition to L0 Tap Review with an honest banner.

### `MOD-05`: Honest Multi-Tier Speech Service Adapter (Zero-Key + Optional Sovereign Cloud)
- **Files:** `apps/api/services/speech.py`, `apps/speech-worker/worker.py`.
- **Changes:**
  - Remove synthetic byte-entropy GOP generation (`gop_score = None` unless returned by an actual forced aligner; `prosody_quality = "approximate"`).
  - Wire optional circuit-breaker HTTP adapters for `WHISPER_URL`, `SARVAM_API_KEY`, and `BHASHINI_API_KEY`, with explicit `AUDIO_RETENTION_DAYS=0` RAM buffer zeroing and honest `"Key Not Set"` status badges.

### `MOD-06`: Multilingual Teacher Voice Command Parser
- **Files:** `packages/engine/vaani_engine/commands.py`, `packages/orf-engine/src/index.ts`, `apps/web/src/components/FloatingVoiceDock.tsx`.
- **Changes:**
  - Support Grade `0` (`Balvatika` / `बालवाटिका`) + Grades `1–5` voice slot parsing across all 18 packs, plus phonetic word-chip override disambiguation.

### `MOD-07`: Offline-First Dexie Store, No-Repeat Passage History & Multi-Tenant DB v2
- **Files:** `apps/web/src/lib/localStore.ts`, `apps/web/src/lib/apiClient.ts`, `apps/api/db.py`, `apps/api/main.py`.
- **Changes:**
  - Dexie v2 table `passage_history` enforces per-student unseen-passage rotation locally on teacher device (`AC-08`).
  - Add `StudentModel.grade` (enabling **Multigrade Classrooms**, `[S3:p28]`), `StateBenchmarkOverrideModel` (SCERT overrides with mandatory circular citation + approver + audit log), and comprehension/SBA fields on `AssessmentModel`.
  - Seed a realistic **Multigrade Rural Room (`cls-mg-13`: Balvatika + Class 1–3)** alongside `cls-3a` and `cls-2b`.

### `MOD-08`: Joyful 5-Stage Two-Persona Classroom Studio & Bundled 12-Script Typography
- **Files:** `apps/web/package.json`, `apps/web/src/styles.css`, `apps/web/src/components/{TopStudioBar,ClassroomBriefView,AssessmentStudioView}.tsx`.
- **Changes:**
  - Bundle all 5 previously missing Indic font families (`kannada`, `malayalam`, `gujarati`, `gurmukhi`, `oriya`) locally via `@fontsource` so all 18 languages render cleanly offline (`AC-14`).
  - Fast-Lane `<60s` 5-stage stepper (`01 READY` → `02 READING` → `03 UNDERSTANDING` → `04 OBSERVATION REVIEW` → `05 HPC & PTM SLIP`) with **"Verify & Next Student →"** baton.
  - Stage-adaptive Child Sheet (Balvatika letter/word cards, Class 1 short sentences, Class 2–3 8–10 sentence calm alabaster sheet) + **Unscored Practice Reading Mode** (`[S1:p24, p136]`).
  - Teacher-controlled **Stage 3 Understanding** (4 questions for C3, 3 for C2, optional spoken hint, teacher taps `Understood ✓` / `Needs Prompt ◐` / `Not Yet ✕`).
  - **Official NIPUN SBA Panel** (`Level I–IV`, `ECL1`/`ECL2` outcome codes, HPC Term 1/2/3, anecdotal note, non-diagnostic CWSN referral toggle).

### `MOD-09`: Disaggregated HPC Observation Reports, Local-Language PTM Slips & Open `reading_observation.v1` Exports
- **Files:** `apps/api/services/reports.py`, `configs/exports/*.yaml`, `apps/api/main.py`.
- **Changes:**
  - Disaggregated A4 HarfBuzz **Reading Observation** card (Speed, Accuracy observation-only, Prosody approximate, Comprehension `x/4`, SBA `Level I–IV`, `ECL1`/`ECL2`, Teacher Note, Non-Diagnostic Referral, Readiness Level `L0–L4`, Citations). Zero composite score.
  - **1-Tap Local-Language Parent PTM Slip (`Abhibhavak Baithak`)** — printable or WhatsApp-copyable positive summary + 2 home reading habits (`[S3:p76, S1:p204–205]`).
  - Open `GET /v1/assessments/{id}/observation.v1.json` endpoint + honest `"Draft Mapping (pending state confirmation)"` labels on all CSV export configs (`AC-11`).

### `MOD-10`: Instructional Blackboard Mini-Lesson, Multigrade Roster, ARP Spot-Check & `k >= 10` Block Analytics
- **Files:** `apps/web/src/components/RosterAndAnalyticsView.tsx`, `apps/api/main.py`.
- **Changes:**
  - **10-Minute Next-Period Blackboard Mini-Lesson Card** auto-generated from the class Akshara Bottleneck Heatmap.
  - **ARP / Mentor Random 3-Student Spot-Check Mode** (`[S3:p46, p51]`) drawing 3 unbiased students for supportive coaching.
  - Non-judgmental class distribution (Reference bands + SBA `Level I–IV`), while preserving strict `k >= 10` k-anonymity on BRP/DIET Block views (`AC-10`).

### `MOD-11`: Transparent Privacy Posture, Data-Flow Disclosure & State SCERT Governance
- **Files:** `apps/web/src/components/{PacksAndGovernanceView,PrivacyAndAuditView}.tsx`, `docs/adr/003-dpdp-zero-retention-and-rls.md`.
- **Changes:**
  - Replace `"DPDP compliant"` with `"Designed for child data minimisation (NDEAR-aligned open posture; DPDP legal review pending)"` (`AC-11`).
  - Add plain-language **Audio Data-Flow Transparency Matrix** clearly distinguishing Browser WebSpeech (vendor cloud) vs. Self-Hosted Local ASR vs. L0 Offline Manual-Assist.
  - Add interactive **State SCERT Benchmark Override Workflow** in Language Packs & Governance tab with mandatory circular citation, effective date, approver, and SHA-256 audit logging.

### `MOD-12`: Honest Synthetic Determinism Check & CI Alignment Hygiene Gate
- **Files:** `eval/run.py`, `docs/evaluation-report.md`, `scripts/check_alignment_hygiene.py`, `.github/workflows/ci.yml`.
- **Changes:**
  - Rename `docs/evaluation-report.md` to **"Synthetic Determinism & Engine Parity Check (`MOD-12`)"** and evaluate all 18 language packs across Benchmark v2 modes without misquoting synthetic numbers as child-speech accuracy.
  - Add `scripts/check_alignment_hygiene.py` into GitHub Actions CI enforcing `AC-01`, `AC-11`, and `AC-14`.

### `MOD-13` & `MOD-14`: Hackathon Pitch Deck, 3-Minute Demo Script & Zero-Key Docker Packaging
- **Files:** `README.md`, `docs/demo-script-and-deck.md`, `docs/scoring.md`, `docker-compose.yml`, `scripts/e2e_playwright_verify.mjs`.
- **Changes:**
  - Update all docs to reflect 18 live languages + Tribal MLE template, honest citations, state-tool differentiation (Gujarat VSK `[S3:p56]`, TN Palli Paarvai `[S3:p51]`, Haryana FLN `[S3:p49]`), honest limits slide, and `<3 min` live demo flow.
  - Verify clean zero-key boot (`docker compose up --build` with no `.env`) and full Playwright E2E pass.
