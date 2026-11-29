# VaaniNIPUN — Production Module-Wise Engineering Plan

> **Goal:** A functionally feasible, classroom-resilient, DPDP-compliant multilingual Oral Reading Fluency (ORF) product for Indian primary schools (NIPUN Bharat / FLN) — built for ₹6,000 Android phones, noisy classrooms, and zero/2G connectivity, with zero throwaway prototype hacks.

---

## Table of Contents

1. [Prototype Shortcuts vs. Production Engineering Solutions](#1-prototype-shortcuts-vs-production-engineering-solutions)
2. [Production System Architecture](#2-production-system-architecture)
3. [Module Index (`MOD-01` to `MOD-12`)](#3-module-index-mod-01-to-mod-12)
4. [Detailed Module Specifications](#4-detailed-module-specifications)
   - [MOD-01 — Monorepo, Shared Contracts & CI Gatekeeper](#mod-01--monorepo-shared-contracts--ci-gatekeeper)
   - [MOD-02 — Language Pack Engine & Linguistic Governance](#mod-02--language-pack-engine--linguistic-governance)
   - [MOD-03 — Isomorphic Indic Text, Phonetic & ORF Scoring Engine](#mod-03--isomorphic-indic-text-phonetic--orf-scoring-engine)
   - [MOD-04 — Classroom Audio Capture, Neural VAD & Opus Pipeline](#mod-04--classroom-audio-capture-neural-vad--opus-pipeline)
   - [MOD-05 — Dual-Pass Speech Intelligence Service (CTC Alignment + ASR)](#mod-05--dual-pass-speech-intelligence-service-ctc-alignment--asr)
   - [MOD-06 — Multilingual Teacher Voice Command & Slot Parser](#mod-06--multilingual-teacher-voice-command--slot-parser)
   - [MOD-07 — Local-First Storage, Outbox Sync & Classroom Auth](#mod-07--local-first-storage-outbox-sync--classroom-auth)
   - [MOD-08 — Two-Persona Classroom UI (PWA + TWA Android APK)](#mod-08--two-persona-classroom-ui-pwa--twa-android-apk)
   - [MOD-09 — Indic-Safe Report Cards & State Register Exports](#mod-09--indic-safe-report-cards--state-register-exports)
   - [MOD-10 — Roster Management & Multi-Level Analytics](#mod-10--roster-management--multi-level-analytics)
   - [MOD-11 — DPDP 2023 Compliance, Consent & Security Hardening](#mod-11--dpdp-2023-compliance-consent--security-hardening)
   - [MOD-12 — Real-Speech Evaluation Harness & Production Operations](#mod-12--real-speech-evaluation-harness--production-operations)
5. [Core Database & API Reference](#5-core-database--api-reference)
   - [5.1 PostgreSQL Schema (with RLS on `org_path`)](#51-postgresql-schema-with-rls-on-org_path)
   - [5.2 Production v1 API Endpoints](#52-production-v1-api-endpoints)
6. [Phased Execution Roadmap (Zero Throwaway Code)](#6-phased-execution-roadmap-zero-throwaway-code)

---

## 1. Prototype Shortcuts vs. Production Engineering Solutions

| Area | Hackathon Prototype Shortcut | Why It Breaks in Real Schools | Production Engineering Solution |
| :--- | :--- | :--- | :--- |
| **Speech Recognition** | Browser `webkitSpeechRecognition` | Auto-corrects child stutters/miscues into fluent text, cuts off on 3s hesitations, gives zero word timestamps, fails offline, sends child audio to Google. | **Dual-Pass Speech Pipeline (`MOD-05`):** Pass 1 CTC Forced Alignment (exact ms timestamps + GOP pronunciation score) + Pass 2 Disfluency-Preserving ASR + Offline Manual/ONNX fallback. |
| **Voice Activity (VAD)** | Simple dB energy threshold | Ceiling fans, corridor chatter, and traffic trigger false speech segments continuously. | **Silero VAD v5 (`onnxruntime-web` WASM, ~1.8 MB)** running in `AudioWorklet` (`MOD-04`), immune to steady fan hum. |
| **Scoring & Overrides** | Python-only engine on FastAPI | Zero offline scoring; teacher cannot even tap-override words or use manual mode without server signal. | **Isomorphic TypeScript Engine (`MOD-03`)** running identically in Browser Web Worker (`<5 ms` offline) and Backend. |
| **Audio Bandwidth** | Raw 16 kHz PCM WAV (~1.9 MB/min) | Fails to upload over rural 2G/EDGE; bloats device storage. | **16 kbps VoIP Opus encoding (`MOD-04`)** → **~120 KB per 60s reading** + local IndexedDB word-slice replay. |
| **Indic PDF Reports** | Python `ReportLab` / server-only PDF | Breaks Devanagari `ि` matras, conjuncts, and RTL Urdu; fails offline. | **Offline Client `@media print` (Android Skia/HarfBuzz)** + **Server WeasyPrint (Pango/HarfBuzz)** with bundled `Noto Sans` fonts (`MOD-09`). |

---

## 2. Production System Architecture

### 2.1 Component Topology

```text
[Low-End Android Chrome PWA / TWA APK] (100% Offline Capable)
 ├── MOD-08: Classroom UI (Distraction-Free Child View | Teacher Review | Live Manual Mode)
 ├── MOD-04: AudioWorklet -> Silero VAD (WASM) -> 16kbps Opus (~120KB/min) + SNR Pre-check
 ├── MOD-03: Isomorphic ORF Engine (TS) -> Normalization, G2P, Alignment, Prosody, WCPM
 ├── MOD-06: Multilingual Voice Command & Slot Parser (Indic numbers + phonetic target match)
 ├── MOD-09a: Offline Native Print-to-PDF (Skia/HarfBuzz + cached subsetted Noto fonts)
 └── MOD-07a: Dexie IndexedDB (Rosters, Packs, Append-Only Event Outbox, TTL Local Audio)
        │
        ▼ (Idempotent Event Outbox Sync + Resumable 120KB Opus Upload on 2G/4G)
[Production Backend & Speech Infrastructure]
 ├── MOD-07b: FastAPI + PostgreSQL 16 (ltree Row-Level Security) + Phone OTP / Local PIN Auth
 ├── MOD-11: DPDP Consent Ledger, Tamper-Evident Audit Log & Zero-Retention Audio Purge
 ├── MOD-05: Redis Queue -> GPU/CPU Speech Worker:
 │     ├─ Pass 1: CTC Forced Aligner (MMS-300M / IndicWav2Vec2) -> [start_ms, end_ms] + GOP
 │     ├─ Pass 2: Constrained ASR (faster-whisper / IndicConformer / Sarvam) -> miscues
 │     └─ Fusion -> Invokes MOD-03 Scoring Engine
 ├── MOD-09b: Batch PDF/CSV Exporter (WeasyPrint + Pango/HarfBuzz + State YAML Templates)
 └── MOD-10: Analytics (Teacher Akshara Bottlenecks + k>=10 Anonymized Block/District Views)
```

### 2.2 End-to-End Data Flow

```mermaid
flowchart TD
    subgraph Client["Low-End Android PWA / TWA (100% Offline Capable)"]
        UI["MOD-08: Classroom UI (Child & Teacher Views)"]
        Audio["MOD-04: AudioWorklet + Silero VAD + 16kbps Opus"]
        VoiceCmd["MOD-06: Multilingual Voice Command Parser"]
        EngineClient["MOD-03: Isomorphic ORF Engine (Web Worker)"]
        LocalDB["MOD-07a: Dexie IndexedDB + Outbox + Audio Ring"]
        ClientPDF["MOD-09a: Native Print-to-PDF (Skia/HarfBuzz)"]
    end

    subgraph Server["Production Backend & Speech Infrastructure"]
        API["MOD-07b: FastAPI + Postgres 16 (ltree RLS)"]
        DPDP["MOD-11: Consent Ledger + Hash-Chained Audit + Purge"]
        Queue["MOD-05: Redis Queue + Speech Worker (tmpfs RAM)"]
        Aligner["Pass 1: CTC Forced Aligner (MMS-300M / IndicWav2Vec2)"]
        ASR["Pass 2: Disfluency-Preserving ASR (faster-whisper / IndicConformer)"]
        EngineServer["MOD-03: Isomorphic ORF Engine"]
        ServerExport["MOD-09b: Batch PDF (WeasyPrint) & State CSV"]
        Analytics["MOD-10: Class Heatmaps & k>=10 District Views"]
    end

    UI --> Audio
    UI --> VoiceCmd
    VoiceCmd --> EngineClient
    Audio --> LocalDB
    EngineClient --> LocalDB
    LocalDB --> ClientPDF

    LocalDB -- "2G/4G Idempotent Outbox + Resumable 120KB Opus" --> API
    API --> DPDP
    API --> Queue
    Queue --> Aligner
    Queue --> ASR
    Aligner --> EngineServer
    ASR --> EngineServer
    EngineServer --> API
    API --> ServerExport
    API --> Analytics
```

---

## 3. Module Index (`MOD-01` to `MOD-12`)

| Module ID | Module Name | Layer | Primary Responsibility |
| :--- | :--- | :--- | :--- |
| **`MOD-01`** | Monorepo, Shared Contracts & CI Gatekeeper | Foundation | JSON Schemas → Zod/Pydantic, repo layout, strict CI gates & bundle budgets |
| **`MOD-02`** | Language Pack Engine & Linguistic Governance | Data / Packs | Zero-code language packs (orthography, G2P, passages, benchmarks, subset fonts) |
| **`MOD-03`** | Isomorphic Indic Text, Phonetic & ORF Scoring Engine | Shared Core | Akshara segmentation, phonetic distance, semi-global alignment, prosody & WCPM |
| **`MOD-04`** | Classroom Audio Capture, Neural VAD & Opus Pipeline | Client Audio | Noise gate, Silero VAD v5 WASM, 16 kbps Opus (~120 KB/min), local audio slices |
| **`MOD-05`** | Dual-Pass Speech Intelligence Service | Speech AI | Pass 1 CTC Forced Alignment + Pass 2 verbatim ASR + 3-tier offline resilience |
| **`MOD-06`** | Multilingual Teacher Voice Command & Slot Parser | Client UX | Code-mixed Hinglish/Tanglish student slot parsing & phonetic word overrides |
| **`MOD-07`** | Local-First Storage, Outbox Sync & Classroom Auth | Storage & Sync | Dexie IndexedDB outbox, 2G resumable sync, OTP + 4-digit PIN, Postgres `ltree` RLS |
| **`MOD-08`** | Two-Persona Classroom UI (PWA + TWA Android APK) | Frontend | Calm child reading screen + `<25s` teacher review loop + `<5 MB` TWA APK |
| **`MOD-09`** | Indic-Safe Report Cards & State Register Exports | Reporting | HarfBuzz-accurate offline/server PDFs + YAML-configured state CSV exports |
| **`MOD-10`** | Roster Management & Multi-Level Analytics | Analytics | Akshara bottleneck heatmaps for teachers + `k >= 10` anonymized block/DIET views |
| **`MOD-11`** | DPDP 2023 Compliance, Consent & Security Hardening | Security & Legal | Consent ledger, `AUDIO_RETENTION_DAYS=0` (`tmpfs`), hash-chained audit logs, CSP |
| **`MOD-12`** | Real-Speech Evaluation Harness & Production Ops | Eval & Infra | WER/AER, Bland-Altman, Cohen's $\kappa$ CLI + ₹4k–₹6k/mo pilot VM & autoscaled prod |

---

## 4. Detailed Module Specifications

### `MOD-01` — Monorepo, Shared Contracts & CI Gatekeeper

- **Purpose:** Enforce identical data contracts across the PWA, isomorphic scoring engine, FastAPI backend, and Python speech workers.
- **Repository Structure:**
  - `packages/contracts/` — Canonical JSON Schemas → generated TypeScript (`zod`) and Python (`pydantic` v2) models.
  - `packages/orf-engine/` — Zero-dependency TypeScript linguistic, alignment, prosody, and WCPM engine.
  - `packs/` — Versioned language packs (`hi-IN`, `en-IN`, `ta-IN`, `te-IN`, `bn-IN`, `mr-IN`, etc.).
  - `apps/pwa/` — React 19 + TypeScript + Vite + Tailwind + Workbox PWA.
  - `apps/api/` — FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16.
  - `apps/speech-worker/` — Python async worker (Redis consumer + ONNX/PyTorch inference).
  - `packages/eval/` — Ground-truth benchmark CLI.
- **CI Gates:**
  - Typecheck: `tsc --noEmit`, `mypy --strict`
  - Lint: `biome` / `eslint`, `ruff`
  - Pack validator (`MOD-02`)
  - Cross-runtime golden fixture parity tests
  - Bundle budget check (`<220 KB` initial JS gzipped)
  - Container vulnerability scan (`Trivy`)
- **Done When:** `docker compose up` boots clean with zero `.env` keys required, and TS/Python contract parity tests pass in CI.

---

### `MOD-02` — Language Pack Engine & Linguistic Governance

- **Purpose:** Keep all language rules, scripts, equivalences, passages, and NIPUN benchmarks strictly as versioned data — zero language `if/else` branches in engine code.
- **Directory Per Language (`packs/<bcp47>/`):**
  - `manifest.json`: `code`, `name_native`, `script` (ISO 15924), `dir` (`ltr` | `rtl`), `version`, `status` (`draft` | `beta` | `educator_verified`), `reviewed_by`.
  - `orthography.json`: NFC flag, zero-width stripping rules, Devanagari nukta/anusvara/chandrabindu canonicalization, Tamil positional voicing rules, Hindi schwa-deletion contexts, Indic-to-ASCII numeral map, sentence/phrase boundary punctuation (`।`, `.`, `؟`).
  - `phonemes.json`: Rule-based grapheme-to-phoneme (G2P) table, phoneme articulatory feature vectors (place, manner, voicing, vowel height/length), and zero-cost regional dialect equivalence pairs.
  - `commands.json`: Number words `0–100` (including irregular compound forms) + code-mixed teacher command patterns (`SET_STUDENT`, `APPROVE_WORD`, `MARK_WRONG`, `UNDO`, `NEXT_STUDENT`).
  - `passages.json`: Original copyright-clean grade-leveled passages with precomputed `word_count`, `akshara_count`, `conjunct_ratio`, and `phrase_break_indices`.
  - `benchmarks.json`: Per-grade, per-state thresholds (`wcpm_min`, `accuracy_min`, `hesitation_ms`, `source`, `source_date`, `status`: `provisional` | `confirmed`).
  - `ui.json`: ICU MessageFormat strings + locally subsetted `.woff2` `Noto Sans <Script>` fonts.
- **Validator CLI (`pnpm packs:validate`):**
  - Rejects non-NFC strings, missing UI keys, unverified glyph coverage in bundled `.woff2` fonts, or benchmark rows missing `source`.
- **Done When:** Adding a new scheduled Indian language requires only adding a `packs/<code>/` folder and passing `pnpm packs:validate` with zero code edits.

---

### `MOD-03` — Isomorphic Indic Text, Phonetic & ORF Scoring Engine

- **Purpose:** Deterministic tokenization, phonetic distance, sequence alignment, prosody calculation, and WCPM scoring that runs identically offline in the browser and on the backend.
- **Core Algorithms:**
  1. **Akshara & Word Tokenizer:**
     - Uses `Intl.Segmenter(lang, { granularity: 'grapheme' })` combined with Indic halant/virama cluster rules.
     - Produces `{ idx, display, normKey, aksharas[], phonemes[], isPhraseBoundary }` per passage token.
  2. **Feature-Weighted Phonetic Distance (`phonDistance(a, b)`):**
     - Returns `0.0` for exact normalized match or pack-defined dialect equivalence.
     - Computes weighted Levenshtein over articulatory feature vectors in `(0.0, 1.0)` so near-sound substitutions score `0.15–0.45` and unrelated words score `1.0`.
  3. **Semi-Global Needleman-Wunsch Aligner:**
     - Aligns `n` passage tokens against `m` ASR tokens with **free trailing deletions on the passage** (unattempted tail words when timer stops at 60s are excluded from `words_attempted`, never marked as omissions).
     - Strips pack-defined spoken fillers (`उम्म`, `अं`, `uh`) prior to alignment.
     - **Post-Alignment Miscue Detectors:**
       - `self_corrected`: Substituted/partial token followed within `<= 2` tokens by a match of the expected word (`error = false`).
       - `repetition`: Consecutive duplicate matches collapsed (`error = false`, logged for fluency cadence).
       - `line_skip`: Contiguous omission span matching a rendered visual line → flagged as a single `line_skip` teacher prompt instead of `8` separate omissions.
       - `uncertain` (Amber): Triggered when acoustic GOP score is in `[0.35, 0.65]` OR phonetic distance is in `[0.25, 0.45]`.
  4. **Prosody & Scoring Engine:**
     - `words_attempted` = passage index `0` to `last_read_word_idx`.
     - `errors` = `omissions + substitutions + unprompted_hesitations_over_threshold` (configurable per state benchmark).
     - `words_correct = max(0, words_attempted - errors)`.
     - `WCPM = (words_correct / elapsed_sec) * 60` (`elapsed_sec` = first voiced word onset to last voiced word offset, capped at max duration).
     - `aksharas_per_min` = secondary cross-linguistic research metric.
     - Computes `[pessimistic_wcpm, optimistic_wcpm]` bounds while any `uncertain` words remain unresolved; locks final `wcpm` once teacher approves.
- **Done When:** Executes in `<5 ms` on mid/low-tier Android Chrome, satisfies idempotency/property tests (`fast-check`), and matches 100% of hand-scored golden test suites per language.

---

### `MOD-04` — Classroom Audio Capture, Neural VAD & Opus Pipeline

- **Purpose:** Reliably detect child speech boundaries in noisy classrooms, keep local word-level audio slices for instant review, and compress audio 15x for 2G sync.
- **Technical Pipeline:**
  1. **Raw Mic Stream:**
     - `getUserMedia({ audio: { channelCount: 1, sampleRate: 16000, echoCancellation: false, noiseSuppression: false, autoGainControl: false } })` (disables browser AGC pumping on ceiling-fan noise).
  2. **1.5s Pre-Flight Noise & Clipping Gate:**
     - Measures RMS ambient floor before unlocking `Start`; alerts teacher if room noise exceeds `-28 dBFS` or input clips (`>= -0.5 dBFS`).
  3. **Silero VAD v5 (`AudioWorklet` + `onnxruntime-web` WASM):**
     - Processes 512-sample (`32 ms`) frames @ 16 kHz.
     - Hysteresis state machine: `onset >= 0.55`, `offset <= 0.35`, `min_speech_ms = 120`, `hangover_ms = 180`, `merge_gap_ms = 100`.
     - Emits real-time speech segments `[{ start_ms, end_ms }]` and live UI meter values.
  4. **16 kbps Opus Encoding:**
     - Encodes 16 kHz mono stream into `.opus` (`~2 KB/sec` → `~120 KB` for 60s).
  5. **Local IndexedDB Audio Ring:**
     - Saves Opus blob locally in IndexedDB (`audio_blobs` store) with local device TTL (default `24h`) so the teacher can tap any word chip on the review screen to replay `[start_ms - 150, end_ms + 150]` offline without uploading child audio to the cloud.
- **Done When:** Recovers speech/pause boundaries within `±80 ms` under `60 dB` simulated classroom fan/chatter noise and outputs `<150 KB` valid `.opus` per 60s recording.

---

### `MOD-05` — Dual-Pass Speech Intelligence Service (CTC Alignment + ASR)

- **Purpose:** Deliver accurate miscue detection and exact word timestamps on child speech without relying on browser speech APIs.
- **Async Worker Architecture (`apps/speech-worker`):**
  - API enqueues `{ assessment_id, lang, passage_id, opus_bytes }` into Redis (`BullMQ` / `arq`); worker processes in `tmpfs` RAM:
  - **Pass 1 — CTC Forced Aligner (Timing + Pronunciation Confidence):**
    - Acoustic Model: Commercially permissive **MMS-300M** or **AI4Bharat IndicWav2Vec2** (quantized ONNX INT8 for CPU pilot nodes; FP16 for GPU nodes).
    - Force-aligns frame posteriors against target passage phoneme/character graph → yields exact `[start_ms, end_ms]` and **GOP (Goodness of Pronunciation)** confidence score per passage word.
  - **Pass 2 — Disfluency-Preserving ASR (Substitutions, Insertions, Self-Corrections):**
    - Primary Self-Hosted: **`faster-whisper` (`large-v3-turbo` INT8)** or **IndicConformer** with verbatim token retention (no disfluency stripping) and passage vocabulary prompt biasing.
    - Optional Sovereign Cloud Adapter: **Sarvam AI / Bhashini** behind circuit-breaker timeouts when explicitly configured and covered by DPDP consent.
  - **Pass 3 — Fusion Adapter:**
    - Combines Pass 1 `[start_ms, end_ms, gop_score]` with Pass 2 recognized token sequence and runs `MOD-03` alignment + scoring.
- **3-Tier Operational Resilience (Never Blocks the Teacher):**
  1. **Online / Edge Server:** Full Dual-Pass result in `<3.5s` (GPU) or `<8s` (CPU INT8).
  2. **Offline Store-and-Forward:** Teacher records 120 KB Opus assessments offline all day; queue auto-uploads and scores when phone catches signal.
  3. **Offline Instant Manual / On-Device Mode:** Teacher uses Live Tap Running-Record (powered by `MOD-04` VAD timer + `MOD-03` scorer) OR downloads optional `~45 MB` quantized `sherpa-onnx` pack over Wi-Fi.
- **Done When:** Word timestamp MAE `<60 ms`, worker handles concurrent jobs without memory leaks, and temporary audio buffers are zeroed/unlinked immediately when `retention = 0`.

---

### `MOD-06` — Multilingual Teacher Voice Command & Slot Parser

- **Purpose:** Enable rapid hands-free student setup and word-override corrections in the teacher's preferred language or code-mixed Hinglish/Tanglish.
- **Pipeline (Runs Locally via `MOD-03`):**
  1. **Script & Number Normalizer:**
     - Maps Indic/English number words (`0–100`) and spoken roll/class tokens (`कक्षा तीन सेक्शन बी रोल नंबर उनचास`, `Class 3 B roll 49`) into typed slots.
  2. **Intent Matcher:**
     - Deterministic pattern + edit-distance matcher for `SET_STUDENT`, `APPROVE_WORD`, `MARK_WRONG`, `REDO`, `UNDO`, `SAVE`, `NEXT_STUDENT`.
  3. **Phonetic Word Targeting:**
     - For `"Forest sahi bola tha"`, computes `MOD-03` phonetic distance against all non-correct words in the active passage:
       - **Single clear match (`margin >= 0.20`):** Flips chip state, pushes to Undo stack, recalculates WCPM in `<5 ms`.
       - **Ambiguous match:** Pops 2 large tappable candidate chips for 1-tap confirmation.
- **Done When:** Achieves `>= 92%` slot + word-target accuracy across a 50-utterance test suite per supported language (including code-mixed utterances).

---

### `MOD-07` — Local-First Storage, Outbox Sync & Classroom Auth

- **Purpose:** Guarantee zero lost assessments across power/network outages while enforcing strict multi-tenant school isolation.
- **Client Store (`Dexie.js` / IndexedDB):**
  - Calls `navigator.storage.persist()` at login.
  - Stores `students`, `assessments`, `assessment_events` (append-only), `audio_blobs` (TTL), `packs`, and `sync_outbox`.
- **Append-Only Event Sync (`POST /v1/sync/events`):**
  - Client pushes batched, UUID-idempotent events (`ASSESSMENT_CREATED`, `AUTO_SCORED`, `WORD_OVERRIDDEN`, `ASSESSMENT_APPROVED`).
  - Resumable upload for queued `.opus` blobs (`PUT /v1/assessments/{id}/audio`) with exponential backoff + jitter on 2G drops.
- **Classroom-Friendly Auth & Tenancy:**
  - **Login:** Teacher mobile OTP → issues 30-day device-bound token + sets a **4-digit local PIN** (WebCrypto AES-GCM key wrapper) for instant offline unlock on shared phones.
  - **PostgreSQL 16 Row-Level Security (RLS):** Every tenant table carries `school_id` and `org_path` (`ltree`: `state.district.block.cluster.school`). DB session variables enforce isolation so cross-school reads/writes are impossible even on API bugs.
- **Done When:** 25 offline assessments + overrides survive browser kill/reboot, sync cleanly over simulated `50 kbps` packet-loss network with zero duplicates, and cross-school RLS penetration tests fail closed.

---

### `MOD-08` — Two-Persona Classroom UI (PWA + TWA Android APK)

- **Purpose:** Deliver a calm reading experience for the child and a `<25 second` review loop for the teacher on `360px` low-RAM phones.
- **State Machine:** `SETUP -> PRECHECK -> READING -> PROCESSING -> REVIEW -> REPORT`
- **Key Screens & UX Safeguards:**
  - **Separated Languages:** Teacher UI language (`ui_lang`) is independent of Child Reading Passage language (`reading_lang`).
  - **Child Reading View:** Full-screen passage only (`26–32px` locally bundled `Noto Sans` font, `1.8` line-height so stacked Indic matras/conjuncts never clip), subtle progress ring, zero scary error colours visible to the child.
  - **Teacher Review View:**
    - Accessible word chips using **colour + shape/icon**:
      - `✓` Green — Correct
      - `✕` Red — Omitted
      - `⇄` Coral — Substituted (with heard-word pill)
      - `↺` Blue — Self-corrected
      - `?` Amber — Uncertain
    - Bottom sheet per word: Expected, Heard, GOP confidence, **1-tap local audio slice replay**, Mark Correct, Mark Omitted/Substituted.
    - Sticky live metric bar: `WCPM`, `Accuracy %`, `Cadence`, `Benchmark Badge` (explicitly badged `Provisional` until official state threshold is signed off), and `Undo`.
  - **Distribution:** Installable offline PWA + **Bubblewrap Trusted Web Activity (TWA)** signed `.apk` (`<5 MB`) for state MDM / WhatsApp / Play Store distribution.
- **Done When:** Passes WCAG 2.2 AA (`axe-core` + TalkBack check), touch targets `>= 48x48 px`, initial load `<220 KB` gzipped, and 5 teachers complete student setup → reading → override → approve without assistance.

---

### `MOD-09` — Indic-Safe Report Cards & State Register Exports

- **Purpose:** Generate complex-script-accurate PDFs offline and online, plus CSV/JSON files formatted for state portals (UDISE+ / VSK / Saral / NIPUN registers).
- **Dual PDF Architecture:**
  1. **Offline Client PDF (`MOD-09a`):** Print stylesheet (`@media print`) invoking Android/Desktop Chromium's native Skia + HarfBuzz text shaper with cached `Noto Sans` fonts → saves A4 / mobile-shareable PDF completely offline.
  2. **Server Batch PDF (`MOD-09b`):** `WeasyPrint` backed by `Pango + HarfBuzz + local Noto fonts` for bulk class/school report generation.
  - **Mandatory Report Footer:** States *"Instructional screening aid — teacher verified"*, prints exact WCPM/accuracy formulas, and stamps `engine_version`, `pack_version`, and `benchmark_version`. Zero Aadhaar or exact DOB.
- **Configurable CSV/JSON Exporter:**
  - Driven by state YAML column-mapping templates (`configs/exports/<state>.yaml`) so teachers get register-ready spreadsheets (`ready for data entry`, never claiming fake API write-back).
- **Done When:** Automated CI golden-image tests verify unbroken ligature/matra shaping across all supported LTR Indic scripts and mixed-direction RTL Urdu + ASCII numerals.

---

### `MOD-10` — Roster Management & Multi-Level Analytics

- **Purpose:** Give teachers immediate instructional value while giving Headmasters, CRPs, BRPs, and DIETs privacy-preserving aggregate insights.
- **Capabilities:**
  - **Fast Roster Onboarding:** CSV upload, 1-click roll-number generator (`Class 2-A, Roll 1..40`), or voice-dictated student creation using pseudonymous `student_ref` UUIDs.
  - **Teacher Instructional View (School-Restricted):**
    - Class distribution (`Benchmark Met`, `Approaching`, `Needs Foundational Support`).
    - **Akshara & Word Error Heatmap:** Surfaces the top 5 conjuncts, matras, or sight words missed across the class so the teacher knows exactly what to teach next period.
    - Per-student longitudinal fluency trend (`Baseline -> Midline -> Endline`).
  - **Headmaster / CRP / BRP / DIET Views:**
    - Pre-aggregated PostgreSQL materialized views with strict **`k >= 10` k-anonymity suppression** (cohorts `<10` students hidden).
    - **Data Quality Telemetry:** Tracks override rate and amber uncertainty rate by language pack and block to detect dialect mismatch or noisy microphones early.
- **Done When:** Role-permission matrix tests confirm non-teacher roles can never query individual child rows or sub-10 cohorts.

---

### `MOD-11` — DPDP 2023 Compliance, Consent & Security Hardening

- **Purpose:** Built-in legal, ethical, and security safeguards for minor student data in India.
- **Controls:**
  - **Multilingual Consent Ledger:** Captures school/guardian consent in native language with granular scope (`scores_only`, `7d_teacher_review_audio`, `eval_corpus_opt_in`) and 1-click withdrawal (`DELETE /v1/students/{id}/data`) cascading across DB, backups manifest, and object storage.
  - **Zero-Retention Audio Default:** `AUDIO_RETENTION_DAYS=0` by default; server speech worker decodes and deletes audio in RAM (`tmpfs`). Opt-in review audio stored encrypted in MinIO/S3 with strict lifecycle auto-expiry (`<= 7 days`).
  - **Hash-Chained Audit Log:** Every teacher word override, benchmark edit, consent change, and CSV export appends `prev_hash + payload_hash` to `audit_log`.
  - **AppSec:** Strict CSP (`default-src 'self'; connect-src 'self'`), zero third-party trackers/CDNs, rate limiting on auth/upload routes, HTML-escaped report templates.
- **Done When:** Automated security suite (`pip-audit`, `pnpm audit`, `Trivy`, OWASP ZAP baseline, `tmpfs` zero-residue check) passes in CI.

---

### `MOD-12` — Real-Speech Evaluation Harness & Production Operations

- **Purpose:** Quantify real-world child-speech accuracy honestly and operate reliably at near-zero marginal cost.
- **Evaluation CLI (`pnpm eval:run --lang hi-IN --dataset pilot_v1`):**
  - Computes and outputs a reproducible Markdown/JSON report containing:
    - ASR Word Error Rate (WER) & Akshara Error Rate (AER).
    - Per-miscue Precision, Recall, and F1 (`omission`, `substitution`, `self_correction`).
    - **WCPM Mean Absolute Error (MAE)** and **Bland-Altman 95% limits of agreement** against dual human annotators.
    - **Cohen's Kappa ($\kappa$)** on benchmark status and cadence labels, sliced by language, grade, gender, and classroom SNR.
- **Production Deployment Stack:**
  - **Pilot Stack (1 VM, ~₹4,000–₹6,000/mo):** Caddy (TLS) + FastAPI + PostgreSQL 16 (encrypted daily `pgBackRest` backups) + Redis + MinIO + 2x quantized ONNX CPU speech workers.
  - **State Scale Stack:** Managed Postgres + autoscaled GPU/CPU `MOD-05` worker pool + CDN for immutable `.woff2` fonts and language packs (`<₹0.08` compute per 60s reading).
- **Done When:** Single CLI command reproduces full evaluation tables, load test sustains 100 concurrent syncs (`p95 < 300 ms`), and backup-restore drill completes cleanly.

---

## 5. Core Database & API Reference

### 5.1 PostgreSQL Schema (with RLS on `org_path`)

| Table | Primary Columns |
| :--- | :--- |
| `orgs` | `id`, `type` (`state\|district\|block\|cluster\|school`), `parent_id`, `org_path` (`ltree`), `udise_code`, `name` |
| `users` | `id`, `org_id`, `role`, `phone_hash`, `display_name`, `device_pubkeys`, `status` |
| `classes` | `id`, `school_id`, `org_path`, `grade`, `section`, `academic_year` |
| `students` | `id` (UUIDv7), `class_id`, `org_path`, `roll_no`, `student_ref`, `display_name` (nullable), `active_consent_id` |
| `consents` | `id`, `student_id`, `guardian_type`, `scopes[]`, `notice_lang`, `notice_version`, `granted_at`, `revoked_at` |
| `assessments` | `id` (UUIDv7), `student_id`, `org_path`, `passage_id`, `lang`, `mode` (`ai\|manual`), `wcpm`, `aksharas_per_min`, `accuracy_pct`, `cadence`, `benchmark_status`, `engine_ver`, `pack_ver`, `benchmark_ver`, `status`, `created_at` |
| `assessment_words` | `assessment_id`, `idx`, `expected`, `heard`, `status_auto`, `status_final`, `gop_score`, `phon_dist`, `start_ms`, `end_ms` |
| `assessment_events` | `id` (idempotency UUID), `assessment_id`, `event_type`, `payload` (JSONB), `actor_id`, `client_ts`, `server_ts` |
| `audit_log` | `seq`, `actor_id`, `action`, `target_type`, `target_id`, `diff` (JSONB), `prev_hash`, `row_hash`, `ts` |

### 5.2 Production v1 API Endpoints

| Domain | Method & Endpoint | Description |
| :--- | :--- | :--- |
| **Authentication** | `POST /v1/auth/otp/request` | Request teacher mobile OTP |
| **Authentication** | `POST /v1/auth/otp/verify` | Issue device-bound JWT + refresh token |
| **Language Packs** | `GET /v1/packs` | List available language pack manifests |
| **Language Packs** | `GET /v1/packs/{code}@version` | Fetch immutable ETag-cached language pack bundle |
| **Rosters** | `POST /v1/classes/{id}/roster/import` | Bulk import pseudonymous class roster |
| **Rosters** | `GET /v1/classes/{id}/students` | Fetch pseudonymous student list for class |
| **Offline Sync** | `POST /v1/sync/events` | Idempotent batch ingestion of offline `assessment_events` |
| **Speech AI** | `PUT /v1/assessments/{id}/audio` | Resumable `.opus` upload → triggers `MOD-05` async speech job (`202 Accepted`) |
| **Speech AI** | `GET /v1/assessments/{id}/result` | Polls / SSE pushes `MOD-05` alignment + scoring output |
| **Reports & Exports** | `GET /v1/assessments/{id}/report.pdf` | Server HarfBuzz/WeasyPrint PDF report card |
| **Reports & Exports** | `GET /v1/classes/{id}/export.csv?template=` | State YAML-mapped CSV register export |
| **Analytics** | `GET /v1/analytics/class/{id}` | Teacher instructional view & akshara bottleneck heatmap |
| **Analytics** | `GET /v1/analytics/aggregate?org_id=` | Role-scoped, `k >= 10` anonymized block/district insights |
| **DPDP Privacy** | `DELETE /v1/students/{id}/data` | Guardian consent revocation & cascading data purge |
| **Operations** | `GET /healthz` & `GET /readyz` | Liveness, PostgreSQL, Redis, and speech-worker queue probes |

---

## 6. Phased Execution Roadmap (Zero Throwaway Code)

| Phase | Duration | Modules | Functional Deliverable |
| :--- | :--- | :--- | :--- |
| **Milestone 1: Offline Deterministic Core** | Weeks 1–2 | `MOD-01`, `MOD-02` (`hi-IN`, `en-IN`, `ta-IN`), `MOD-03`, `MOD-04` (Silero VAD + Opus), `MOD-08` (UI), `MOD-09a` (Client PDF/CSV) | **Classroom-usable offline product:** Neural VAD captures exact reading duration & pauses, teacher marks/reviews words locally, instant WCPM + benchmark + unbroken Indic PDF & CSV export. |
| **Milestone 2: Dual-Pass Speech AI & Voice UX** | Weeks 3–4 | `MOD-05` (CTC Forced Aligner + `faster-whisper`/IndicConformer worker), `MOD-06` (Voice slot & override parser) | **Automated AI ORF:** 120 KB Opus recording auto-produces word-level miscue chips, millisecond local word-audio replay, amber uncertainty band, and hands-free voice overrides. |
| **Milestone 3: Sync, Multi-Tenancy & DPDP** | Weeks 5–6 | `MOD-07` (Dexie Outbox + Postgres RLS + OTP/PIN Auth), `MOD-09b` (Batch WeasyPrint), `MOD-11` (Consent & Audit) | **Multi-school pilot ready:** Survives days without internet, syncs cleanly over 2G, isolates schools via RLS, enforces guardian consent, and runs with zero-day audio retention. |
| **Milestone 4: Scale, 12+ Languages & Validation** | Weeks 7–8 | `MOD-10` (Teacher + BRP/DIET Dashboards), `MOD-02` (+9 Tier-B packs), `MOD-12` (Eval CLI + TWA APK + Prod Infra) | **State/District deployable:** Educator-verified packs, class akshara bottleneck heatmaps, k-anonymized district analytics, signed Android APK, and published Bland-Altman / Kappa accuracy report. |
