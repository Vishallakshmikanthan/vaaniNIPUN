# VaaniNIPUN: A Voice-First, Akshara-Aware Oral Reading Fluency & Foundational Literacy Observation Platform for Multilingual Indian Classrooms

<div align="center">

**Team VibeSync** · *Build for Bharat — Inclusive Education Track (Voice-First Prototype & Full Classroom Stack)*  
**Starts in Zero Keys (`docker compose up` or `npm run dev:web`) · 18 Indian Languages · Cloud (`vaaninipun.vercel.app`) + Windows `.exe` + Android `.apk`**

[![Live Deployment](https://img.shields.io/badge/Live_Web_App-vaaninipun.vercel.app-000000.svg?logo=vercel)](https://vaaninipun.vercel.app)
[![Database](https://img.shields.io/badge/Cloud_Database-Neon_Serverless_PostgreSQL-00E599.svg?logo=postgresql)](https://neon.tech)
[![License: MIT](https://img.shields.io/badge/License-MIT-0B6BCB.svg)](LICENSE)
[![Engine](https://img.shields.io/badge/Isomorphic_Engine-Python_3.12_%2B_TypeScript_5-FF4F1F.svg)](packages/engine/vaani_engine/scorer.py)
[![Languages](https://img.shields.io/badge/Indian_Language_Packs-18_Scheduled_%2B_Tribal_MLE-15803D.svg)](packs/)
[![Privacy](https://img.shields.io/badge/Audio_Retention-0_Days_%28RAM_Zero--Wipe%29-141413.svg)](docs/legal/DATA_FLOW.md)

</div>

---

## Abstract

In Indian primary classrooms (Balvatika through Class 3), **Oral Reading Fluency (ORF)**—reading aloud with accuracy, age-appropriate speed, prosodic expression, and comprehension—is the single strongest early predictor of lifelong educational attainment under the Ministry of Education's **NIPUN Bharat Mission** `[S1, S2]`. Yet today, conducting individual 1-on-1 reading observations across 35–50 children in multilingual or multigrade government classrooms requires teachers to juggle paper passages, mechanical stopwatches, manual error tallies, and repetitive post-class register entry—consuming **5 to 7 minutes per child** and inducing severe administrative fatigue `[S6]`. Furthermore, standard global Automatic Speech Recognition (ASR) models fail on Indian **abugida scripts** because they tokenize Latin words rather than orthographic **aksharas** (grapheme clusters with *virama/halant* conjuncts), penalize natural regional pronunciations, and misclassify unattempted trailing words as omissions.

**VaaniNIPUN** replaces typing, dropdown navigation, stopwatch timing, and paper tally forms with a **dual-stream, voice-first classroom workflow**:
1. **Child Voice Stream (Spoken Reading Observation):** The child simply reads an unseen 8–10 sentence story aloud into a calm, distraction-free reading sheet in any of **18 Indian languages**. An on-device `16 kHz` `AudioWorklet` Voice Activity Detector (VAD) with `-28 dBFS` pre-flight acoustic SNR gating, `16 kbps` Opus VoIP framing (`~120 KB` per 60-second reading), and an **isomorphic Python/TypeScript akshara-aware semi-global Needleman–Wunsch phonetic aligner** automatically aligns spoken words against expected orthography, separates dialectal phonetic proximity from true decoding miscues, measures **Words Correct Per Minute (WCPM)** alongside **Aksharas Per Minute (APM)**, estimates prosodic cadence, and enables `±150 ms` word-slice audio verification—before **zero-wiping raw child audio in RAM (`AUDIO_RETENTION_DAYS=0`)**.
2. **Teacher Voice Stream (Hands-Free Multilingual & Code-Mixed Control):** Instead of typing student names, picking dropdowns, or filling forms, the teacher speaks natural commands in Hindi, Tamil, Telugu, Bengali, Marathi, English, or **code-mixed Hinglish** (e.g., *"Class 3 section B roll 14 Aarav"*, *"कक्षा तीन ब रोल नंबर चौदह आरव"*, *"सूरज सही है"*, or *"अगला बच्चा"*). A pack-driven phonetic slot parser resolves numeral words, section scripts, student rosters, and phonetic word-chip overrides in `< 5 ms` offline.

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [Origin & Ideation: How We Chose This Problem](#2-origin--ideation-how-we-chose-this-problem)
3. [Why Voice-First: Dual-Stream Voice Architecture](#3-why-voice-first-dual-stream-voice-architecture)
4. [Integration of Research Papers, Psychometrics & Policy Foundations](#4-integration-of-research-papers-psychometrics--policy-foundations)
5. [System Architecture & Isomorphic Engine](#5-system-architecture--isomorphic-engine)
6. [End-to-End Classroom Process & Data Flow](#6-end-to-end-classroom-process--data-flow)
7. [Technology Stack](#7-technology-stack)
8. [Product Walkthrough & Screenshots](#8-product-walkthrough--screenshots)
9. [Privacy, Child Data Minimisation & Honest Governance](#9-privacy-child-data-minimisation--honest-governance)
10. [Zero-Key Quick Start & Multi-Platform Builds (`.exe` & `.apk`)](#10-zero-key-quick-start--multi-platform-builds-exe--apk)
11. [Evaluation, Reproducibility & Verification Suite](#11-evaluation-reproducibility--verification-suite)
12. [Team VibeSync & Author Contributions](#12-team-vibesync--author-contributions)
13. [References & Bibliography](#13-references--bibliography)
14. [License](#14-license)

---

## 1. Problem Statement

India's **National Education Policy (NEP) 2020** and the **NIPUN Bharat Mission (2021)** identify Foundational Literacy and Numeracy (FLN) by the end of Grade 3 as an urgent national mission `[S1:p14, S2:p4]`. If a child cannot transition from *"learning to read"* to *"reading to learn"* by age 8–9, the curriculum accelerates past them permanently.

Despite clear pedagogical guidelines, classroom-level foundational reading observation faces four structural bottlenecks across Indian primary schools:

1. **Manual Form-Filling & Stopwatch Overload (`[S6]`):** Assessing one child's Oral Reading Fluency traditionally requires a teacher to hold a printed passage, run a 60-second timer, manually cross out omitted/substituted words on a tally sheet, ask 4 oral comprehension questions, compute `WCPM` by hand, and transcribe scores into Holistic Progress Card (HPC) registers. Across a 40-student classroom, this takes **3.5 to 5 hours of 1-on-1 teacher attention**, leading to severe reporting fatigue `[S6]`.
2. **Multigrade & Single-Teacher Classroom Reality (`[S3:pp28–29, S6]`):** Over a third of rural primary schools operate multigrade rooms where one teacher simultaneously manages Balvatika, Class 1, Class 2, and Class 3 learners. Any tool that forces a teacher to type into forms or stare at complex admin tables breaks classroom flow.
3. **Linguistic & Orthographic Mismatch in Generic Speech Tools (`[S1:p50]`):**
   - Indian Brahmic scripts (Devanagari, Tamil, Telugu, Bengali, Kannada, Malayalam, Gujarati, Gurmukhi, Odia) are **akshara-based abugidas** where consonant clusters joined by *virama/halant* (`्`, `்`, `्`) form single orthographic syllables. Raw word-per-minute comparisons across English, Hindi, and agglutinative Dravidian languages like Tamil or Malayalam are psychometrically invalid without tracking **aksharas per minute** `[S1:p50]`.
   - Off-the-shelf ASR transcripts treat word-final schwa deletion (`कमल` → `/kəməl/`), nasal *anusvara* vs homorganic nasal (`हिंदी` ≡ `हिन्दी`), and regional retroflex/dental variations as "errors", unfairly penalizing young children.
4. **Connectivity, Privacy & Exam-Anxiety Risks (`[S1:p24, S1:p136]`):** Rural classrooms experience intermittent 2G/offline connectivity, budget Android hardware, and high ambient noise (` ceiling fans, corridors, adjacent classes `). Meanwhile, streaming children's voices to unvetted cloud servers or ranking 6-year-olds on red/green leaderboards violates both child data-minimisation principles and NIPUN's mandate for **stress-free, non-ranking School-Based Assessment (SBA)** `[S1:p24, S1:p136]`.

---

## 2. Origin & Ideation: How We Chose This Problem

When framing our submission for **Build for Bharat (Inclusive Education)**—whose core brief challenges builders to *"find something people in India do today by typing, tapping, or filling forms, and make it work end-to-end by speaking"*—we examined where typing and form-filling cause the highest human cost in Indian public education.

Most EdTech tools digitize *multiple-choice tests*, turning paper forms into screen taps. Yet **foundational reading is inherently an oral, spoken act**:
- A 7-year-old child in Class 2 **cannot prove reading fluency by tapping checkboxes**—they prove it by **speaking a story aloud** with rhythm and meaning.
- A government primary teacher managing 40 children across two grades **cannot afford to type roll numbers, filter dropdowns, and fill 16-cell rubric forms** after every child reads.

Studying the **NIPUN Bharat Implementation Guidelines (`S1`)** alongside state field compendiums from Madhya Pradesh (*SHIKSHA MP*), Tamil Nadu (*Palli Paarvai*), Gujarat, Bihar, and Odisha's 21-language Tribal Multilingual Education (MLE) programme (`S3`, `[S1:p264]`), we realized two critical truths that shaped VaaniNIPUN's design:
1. **Voice must power both sides of the desk:** Voice is simultaneously *the pedagogical medium being observed* (the child's oral reading) **and** *the fastest hands-free UI modality for the teacher* (spoken roster selection, spoken phonetic word overrides, and oral comprehension prompts).
2. **Algorithmic honesty over black-box AI hype:** NIPUN guidelines explicitly specify stage-differentiated expectations—**no WCPM pass/fail for Balvatika or Class 1** (`[S1:pp199–200]`), an **approximate 45–60 WCPM band for Class 2** (`[S1:p200]`), **≥ 60 WCPM + 3/4 comprehension on unseen 8–10 sentence texts for Class 3** (`[S1:p201]`), and **never gating status on an arbitrary accuracy percentage**. Instead of wrapping a generic cloud LLM prompt, we engineered a deterministic, citation-locked linguistic engine where **the AI assists, and the teacher always decides** `[S1:p136]`.

---

## 3. Why Voice-First: Dual-Stream Voice Architecture

VaaniNIPUN is **not** a traditional CRUD web app with a microphone bolted onto a text box. Speaking is the primary interaction loop from start to finish:

```mermaid
flowchart LR
    subgraph TeacherVoice["🎙️ Stream B: Teacher Hands-Free Voice Control"]
        TV1["Spoken Utterance (Indic / Hinglish)\n'कक्षा 3 ब रोल 14 आरव' or 'सूरज सही है'"]
        TV2["Pack Numeral & Script Normalizer\nचौदह → 14 · ब → Section B"]
        TV3["Intent & Phonetic Slot Parser\nSET_STUDENT · APPROVE_WORD · NEXT_STUDENT"]
    end

    subgraph ChildVoice["🗣️ Stream A: Child Oral Reading Stream"]
        CV1["Child Reads Unseen 8–10 Sentence Story\n(Calm Paper-Warm Sheet, Zero Red Marks)"]
        CV2["16 kHz AudioWorklet VAD + SNR Precheck\n16 kbps VoIP Opus (~120 KB / 60s)"]
        CV3["Multi-Tier Speech Adapter + Akshara G2P\nSemi-Global Needleman–Wunsch Aligner"]
        CV4["Disaggregated Fluency & Prosody Evidence\nWCPM · Aksharas/min · Cadence · ±150ms Replay"]
    end

    TV1 --> TV2 --> TV3 -->|"Selects Student & Unseen Passage"| CV1
    CV1 --> CV2 --> CV3 --> CV4
    TV3 -->|"Voice Override on Amber Words"| CV4
    CV4 -->|"RAM Buffer Zero-Wiped (0-Day Audio)"| HPC["4x4 NIPUN Rubric · HPC Slip · 10-Min Class Drill"]
```

### 3.1 Stream A — How Voice Solves Child Reading Observation
1. **Pre-Flight Classroom Acoustic Check (`audioPipeline.ts`):** Before recording, a `1.2 s` time-domain RMS analyzer (`512`-sample FFT window at `16 kHz`) measures median ambient noise in `dBFS` and detects ADC clipping (`|x[n]| >= 0.944`, `-0.5 dBFS`). If ceiling-fan or corridor noise exceeds `-28.0 dBFS`, the teacher gets immediate actionable guidance before a child's reading is compromised.
2. **Real-Time `AudioWorklet` VAD & 2G-Resilient Opus Encoding:** Audio is processed off the main UI thread via `classroom-vad-processor` (`public/vad-worklet.js`) with echo cancellation, noise suppression, and auto-gain **explicitly disabled** so child hesitations, whispers, and self-corrections are not distorted by browser DSP filters. Simultaneously, `MediaRecorder` encodes `16 kbps` VoIP Opus (`~120 KB` for a full 60-second reading), enabling sub-second local handling even on ₹6,000 classroom phones.
3. **Stress-Free Child View (`[S1:p24, S1:p136]`):** While the child speaks, the screen displays **only** large, high-contrast Indic typography (bundled Noto Sans scripts) with generous line spacing—zero countdown clocks, zero flashing red error badges, and zero buzzer sounds.
4. **Instant Word-Slice Audio Verification (`±150 ms` Replay):** On the teacher review screen, uncertain words (`0.22 < d_phon <= 0.48`) are highlighted in warm amber. Tapping any word plays back **only that exact `start_ms - 150 ms` to `end_ms + 150 ms` audio slice** from ephemeral IndexedDB TTL memory before automatic zero-retention purge.

### 3.2 Stream B — How Voice Replaces Typing & Form-Filling for Teachers
Implemented isomorphically in [`packages/engine/vaani_engine/commands.py`](packages/engine/vaani_engine/commands.py) and [`packages/orf-engine/src/index.ts`](packages/orf-engine/src/index.ts) and surfaced via [`FloatingVoiceDock.tsx`](apps/web/src/components/FloatingVoiceDock.tsx):

| Traditional Manual UI Action | Voice-First Utterance (Examples Supported Out-of-the-Box) | Deterministic Engine Resolution (`< 5 ms` Offline) |
| :--- | :--- | :--- |
| Dropdown → Select Grade → Select Section → Scroll 40-row table → Click Roll #14 | *"Class 3 section B roll 14 Aarav"* or *"कक्षा तीन ब रोल नंबर चौदह आरव"* or *"வகுப்பு மூன்று பிரிவு ஆ எண் பதினான்கு"* | Normalizes spoken number words (`चौदह` → `14`, `तीन` → `3`), maps Indic section scripts (`ब` → `B`), emits `SET_STUDENT {grade: 3, section: "B", roll_no: 14, student_name: "Aarav"}`. |
| Locate word #19 in table → Open override popover → Click "Correct" | *"सूरज सही है"* or *"mark suraj correct"* | Strips trigger tokens, computes articulatory phonetic distance $d_{\text{phon}}$ against active passage words, emits `APPROVE_WORD` (or surfaces 1-tap disambiguation chips if `"सूरज"` occurs multiple times). |
| Flag skipped word during review | *"बगीचा छूट गया"* or *"mark bagicha omitted"* | Matches token phonetically and emits `MARK_OMITTED` with live `WCPM` & optimistic/pessimistic interval recalculation. |
| Click Back / Undo / Next Student | *"वापस"* (`UNDO`), *"फिर से"* (`REDO`), *"अगला बच्चा"* (`NEXT_STUDENT`) | Advances the active observation cycle coverage queue hands-free to the next pending child. |

---

## 4. Integration of Research Papers, Psychometrics & Policy Foundations

Every scoring rule, linguistic transform, and classroom workflow in VaaniNIPUN translates peer-reviewed speech/reading research and primary Ministry of Education policy documents into deterministic code.

### 4.1 Akshara Segmentation & Abugida Psychometrics (`[S1:p50]`, UAX #29)
In Brahmic scripts, perceived reading units correspond to orthographic **aksharas** ($C^* V M^*$), where consonant clusters bound by *virama/halant* ($\mathcal{V}$) and dependent vowel *matras* / *anusvara* / *chandrabindu* (Unicode category `Mn`/`Mc`) attach to a syllabic nucleus. As documented in `S1:p50`, comparing raw space-delimited WCPM between analytic scripts and agglutinative scripts (e.g., Tamil or Malayalam, where a single space-delimited word often contains 5–8 aksharas) distorts fluency measurement.

[`linguistics.py`](packages/engine/vaani_engine/linguistics.py) segments every token into canonical NFC akshara clusters without any hardcoded `if lang == ...` branches, computing both **WCPM** and **Aksharas Per Minute (APM)** on every reading:

$$\text{WCPM} = \frac{W_{\text{correct}}}{\min(T_{\text{elapsed}}, 60)} \times 60, \qquad \text{APM} = \frac{\sum_{w \in \mathcal{W}_{\text{correct}}} |\text{aksharas}(w)|}{\min(T_{\text{elapsed}}, 60)} \times 60$$

### 4.2 Rule-Based G2P & Articulatory Phonetic Feature Distance (Mortensen et al., 2016)
Children learning to read in multilingual Indian classrooms frequently exhibit dialectal allophony (e.g., `/ʃ/` vs `/s/` in Bhojpuri/Maithili-influenced Hindi, word-final schwa deletion, or retroflex/dental assimilation). Standard Levenshtein character edit distance treats `शहर` vs `सहर` identically to an unrelated guess (`कलम`).

Inspired by articulatory feature-weighted phoneme edit distance (PanPhon; Mortensen et al., 2016), each language pack (`packs/<bcp47>/phonemes.json`) defines longest-match grapheme-to-phoneme (`G2P`) rules and articulatory feature vectors $\mathbf{f}(p) = (\text{type}, \text{place}, \text{manner}, \text{voiced}, \text{aspirated})$. The substitution cost between expected phoneme $p_1$ and recognized phoneme $p_2$ is:

$$c_{\text{sub}}(p_1, p_2) = \min\!\Big(1.0,\; 0.35\,|\Delta\text{place}| + 0.35\,|\Delta\text{manner}| + w_{\text{voice}}\,\mathbb{I}[\text{voiced}_1 \neq \text{voiced}_2] + 0.12\,\mathbb{I}[\text{asp}_1 \neq \text{asp}_2]\Big)$$

Dynamic programming over phoneme sequences $\mathbf{P}(w_{\text{exp}})$ and $\mathbf{P}(w_{\text{hyp}})$ yields normalized phonetic distance $d_{\text{phon}} \in [0, 1]$, partitioned into three pedagogically meaningful bands:
- **$d_{\text{phon}} \le 0.22$ (`correct`):** Exact or near-homorganic regional pronunciation accepted without penalizing the child.
- **$0.22 < d_{\text{phon}} \le 0.48$ (`uncertain` — Amber Band):** Flagged for teacher 1-tap audio-slice verification; engine simultaneously reports the `[WCPM_pessimistic, WCPM_optimistic]` confidence interval.
- **$d_{\text{phon}} > 0.48$ (`substituted`):** Distinct lexical/decoding miscue.

### 4.3 Semi-Global Sequence Alignment with Free Trailing Gaps (Needleman & Wunsch, 1970; Gotoh, 1982)
In timed 60-second ORF assessments, a child who reads 38 words accurately and stops when the 60-second window ends has **not** "omitted" words 39–65 of the passage—those words are **unattempted** (Hasbrouck & Tindal, 2017). Global sequence alignment erroneously marks all unread trailing passage words as omissions.

[`aligner.py`](packages/engine/vaani_engine/aligner.py) implements **semi-global dynamic programming** over $N$ expected passage tokens and $M$ filler-stripped spoken tokens with deletion/insertion penalty $\gamma = 0.88$ and piece-wise substitution cost:

$$D(i, j) = \min \begin{cases} D(i-1, j-1) + \phi\big(d_{\text{phon}}(w_i, h_j)\big) \\ D(i-1, j) + \gamma \\ D(i, j-1) + \gamma \end{cases}, \qquad i^* = \arg\min_{1 \le i \le N} D(i, M)$$

Backtracking starts from $(i^*, M)$ rather than $(N, M)$, automatically labeling all trailing tokens $i \in \{i^* + 1, \dots, N\}$ as `unattempted` with **zero penalty**, followed by post-alignment detectors for **self-corrections** (miscue immediately followed by self-repair), **repetitions**, and **contiguous full-line skips** (a classic early visual-tracking signal in young readers).

### 4.4 Prosodic Cadence & Expressive Reading (`[S1:p75]`, Kuhn et al., 2010)
Fluency is not speed-reading; NIPUN `S1:p75` defines fluency across four dimensions: **Accuracy, Speed, Expression (Prosody), and Comprehension**. Using inter-word gap timings $\Delta t_k = t_{\text{start}}(w_k) - t_{\text{end}}(w_{k-1})$, VaaniNIPUN separates natural syntactic pauses at `।` / `.` / `,` phrase boundaries from unprompted mid-phrase hesitations ($\Delta t_k \ge 3000\text{ ms}$) and computes a normalized `word_by_word_index` to classify cadence (`expressive`, `phrased`, `word_by_word`, `staccato`) while honestly stamping `prosody_quality = "exact" | "approximate" | "unavailable"` based on timestamp provenance.

### 4.5 Strict Stage-Wise NIPUN Bharat Lakshya Matrix (`[S1:pp199–201]`, `[S2:pp12–13]`, `[S4:s7]`)
All benchmark logic in [`lakshya.reference.json`](docs/nipun_reference/lakshya.reference.json) and `packs/*/benchmarks.json` is citation-locked to primary MoE documents:

| Stage | Engine `stage_mode` | Published National Reference & Pedagogical Rule | Primary Citation |
| :--- | :--- | :--- | :--- |
| **Balvatika** (Age 5–6) | `letter_sound_word_checklist` | Recognizes letters & corresponding sounds; reads simple words of 2–3 aksharas. **No WCPM score.** | `[S1:p199]`, `[S2:p12]` |
| **Class 1** (Age 6–7) | `sentence_reading` | Reads small sentences of 4–5 simple words in an **unknown text**. **No WCPM pass/fail.** | `[S1:p200]`, `[S2:p12]` |
| **Class 2** (Age 7–8) | `orf_band` | Reads **unknown text** of 8–10 sentences at **approx. 45–60 WCPM** (explicitly logs `S1:p16` summary vs `S1:p200` Lakshya nuance) + observational comprehension. | `[S1:p200]`, `[S2:p12]` |
| **Class 3** (Age 8–9) | `orf_min_plus_comprehension` | Reads **unknown text** of 8–10 sentences at **≥ 60 WCPM** (language-dependent) **AND ≥ 3 of 4 comprehension questions**. | `[S1:p201]`, `[S2:p13]` |
| **Classes 4–5** | `observation_only` | Catch-up foundational track — explicitly labeled **outside published NIPUN Lakshya**. | `[S4:s7]` |
| **Syllabus (`known_text`)** | `observation_only` | Textbook/syllabus passages **never** produce a NIPUN reference status (`observation_only`), because NIPUN Lakshyas require unseen (`unknown_text`) passages. | `[S1:p200, S1:p201]` |

---

## 5. System Architecture & Isomorphic Engine

VaaniNIPUN uses a **Data-Only Language Pack + Isomorphic Dual-Runtime Architecture** ([ADR-001](docs/adr/001-isomorphic-orf-engine.md), [ADR-002](docs/adr/002-language-packs-as-data.md), [ADR-003](docs/adr/003-dpdp-zero-retention-and-rls.md)) so the exact same linguistic normalization, akshara segmentation, alignment, voice-command parsing, and NIPUN scoring execute identically in **TypeScript inside offline browsers/Android APKs (`< 5 ms`)** and in **Python on the FastAPI school/district server**:

```mermaid
graph TB
    subgraph Client["📱 Client Tier: Offline PWA · Windows .exe (Electron) · Android .apk (Capacitor)"]
        UI["5-Stage Classroom Studio + School Platform Views\n(React 19 · Tailwind v4 · 12 Bundled Noto Indic Fonts)"]
        Audio["16 kHz AudioWorklet VAD + Pre-Flight SNR Gate\n16 kbps Opus Encoder + ±150ms Word-Slice Replay"]
        VoiceDock["Floating Multilingual Voice Command Dock\n(Indic + Hinglish Roster Slots & Phonetic Overrides)"]
        TSEngine["@vaani/orf-engine (TypeScript Isomorphic Core)\nAkshara Segmenter · G2P · Semi-Global Aligner · NIPUN Scorer"]
        Dexie["Dexie.js IndexedDB v4 + WebCrypto AES-GCM PIN Vault\nUnseen Passage Rotation · Offline Event-Sourcing Outbox"]
    end

    subgraph Packs["📚 18 Validated Indian Language Packs + Tribal MLE Template"]
        PackData["manifest · profile (L0–L4) · orthography · phonemes\ncommands · 8–10s passages & 4 Qs · cited benchmarks · ui"]
    end

    subgraph Server["🖥️ School / Block Server Tier (FastAPI · SQLite WAL or PostgreSQL 16 ltree RLS)"]
        Auth["Argon2id Auth · Lockout · JWT Revocation\nTeacher-to-Class Isolation & Scoped Read-Only IT Tokens"]
        Routers["School Platform Routers (SP-01..SP-15)\nCycles · Rollover · CSV/XLSX/OneRoster · Content Library · 4x4 Rubrics"]
        PyEngine["vaani_engine (Python 3.12+ Isomorphic Core)\nBit-Identical Parity with @vaani/orf-engine"]
        Speech["Honest Multi-Tier Speech Adapter (MOD-05)\nL0 Tap · WebSpeech · Local Whisper CTC · Sarvam / Bhashini + RAM Zero-Wipe"]
        Reports["Disaggregated HPC PDF · Zero-Phone Family PTM Slip\nreading_observation.v1 JSON/CSV · Tamper-Evident SHA-256 Audit Chain"]
    end

    UI --> Audio
    UI --> VoiceDock
    Audio --> TSEngine
    VoiceDock --> TSEngine
    PackData --> TSEngine
    PackData --> PyEngine
    TSEngine --> Dexie
    Dexie <-->|"Idempotent /v1/sync/events\n(Deduplicated by UUID + meta_version)"| Routers
    Auth --> Routers
    Routers --> PyEngine
    Audio -.->|"Optional Dual-Pass Opus (~120 KB)"| Speech
    Speech --> PyEngine
    Routers --> Reports
```

### Repository Monorepo Layout

```text
vaaniNIPUN/
├── apps/
│   ├── api/                    # FastAPI backend, Argon2id auth, Alembic migrations, PostgreSQL RLS, PDF/CSV reports
│   ├── web/                    # React 19 + Vite Offline-First Classroom Studio & School Platform UI
│   ├── desktop/                # Standalone Windows .exe wrapper (Electron + embedded local HTTP shell)
│   └── mobile/                 # Standalone Android .apk project (Capacitor 7 + Gradle Android SDK)
├── packages/
│   ├── contracts/              # Shared TypeScript interfaces & Open JSON Schema (reading_observation.v1)
│   ├── engine/                 # Python isomorphic engine (vaani_engine) + 18-pack validator + pytest suite
│   └── orf-engine/             # TypeScript isomorphic engine (@vaani/orf-engine) + golden parity tests
├── packs/                      # 18 Indian language packs (as-IN..ur-IN) + _community_tribal_template
├── configs/exports/            # Open CSV export mappings (vaaninipun_observation_v1, hpc_draft_v1)
├── docs/                       # NIPUN bibliography, ADRs, legal/privacy templates, install guide, screenshots
├── eval/                       # Deterministic synthetic parity & alignment benchmark runner
└── scripts/                    # Pack builder, banned-phrase hygiene gate, backup rehearsal, Playwright E2E suites
```

---

## 6. End-to-End Classroom Process & Data Flow

### 6.1 Five-Stage Teacher-in-the-Loop Observation Process (`< 90 Seconds` per Child)

```mermaid
sequenceDiagram
    autonumber
    actor T as Teacher (Voice / 1-Tap)
    actor C as Child Reader
    participant UI as Classroom Studio (Offline-Capable)
    participant Eng as Isomorphic ORF Engine (TS / Py)
    participant DB as Local Outbox & School Server

    T->>UI: Speaks "Class 3 B roll 14 Aarav" (or taps Next Child in Cycle Queue)
    UI->>UI: Selects student + unseen 8–10 sentence passage in child's language (AC-08 rotation)
    UI->>C: Opens Calm Paper-Warm Child Sheet (large Indic script, zero timers/red marks)
    C->>UI: Reads story aloud (up to 60s) into 16 kHz AudioWorklet VAD + Opus stream
    UI->>Eng: Passes speech transcript/timings (or L0 live tap marks) + pack rules
    Eng-->>UI: Semi-global alignment, WCPM, Aksharas/min, Prosody & Amber Uncertain chips
    Note over UI: Raw child audio buffer zero-wiped when AUDIO_RETENTION_DAYS = 0
    T->>C: Asks 4 oral comprehension questions aloud (Literal, Vocabulary, Inference [S1:p201])
    C->>T: Answers orally in own words / home language
    T->>UI: Marks Understanding + verifies Amber words (±150ms slice or voice override) + confirms 4x4 Rubric & SBA Level I–IV
    UI->>DB: Commits signed observation + queues idempotent sync event -> Generates HPC Card, Parent wa.me Slip & 10-Min Class Drill
```

### 6.2 End-to-End Data Governance & Sync Flow (`SP-12` & `SP-14`)
1. **Zero-PII Classroom Onboarding (`SP-04`):** Schools import rosters via `.csv`, `.xlsx`, or 1EdTech OneRoster v1.1.1 `.zip`. The importer **hard-rejects** columns containing Aadhaar numbers, exact dates of birth, or guardian phone numbers (`422`), encrypting optional UDISE+ PEN identifiers at rest via Fernet (`AES-128-CBC + HMAC-SHA256`) alongside a deterministic HMAC `pen_hash` for duplicate detection.
2. **Private School Content Separation (`SP-05`):** Teachers upload `.txt`, `.csv`, `.docx`, or text `.pdf` books into two strictly separated shelves—**Syllabus Units (`known_text`, practice-only)** and **Assessment Passages (`unknown_text`, educator-signed-off)**. Content never leaks across schools (`org_path` row-level isolation).
3. **Offline Event-Sourcing Outbox (`SP-12`):** Every classroom write (`CLASS_CREATED`, `STUDENT_ADDED`, `STUDENT_EDITED`, `AUTO_SCORED`, `OBSERVATION_UPDATED`, `RUBRIC_RATED`, `SUPPORT_PLAN_SAVED`, `ANECDOTAL_NOTE_ADDED`, `STUDENT_MARKED_ABSENT`) writes first to IndexedDB and queues an immutable UUID event in `outbox_events`. Reconnecting after days offline flushes batches to `/v1/sync/events` with **zero duplicates**; concurrent student edits resolve via monotonic `meta_version`.
4. **Stateless Parent Communication (`SP-10`):** Cycle-end 1-page family slips are generated in the child's `home_lang` with plain-language celebration, one 5-minute home reading game (`[S1:p204]`), and a stateless `https://wa.me/?text=...` link opened on the teacher's own phone—**zero parent phone numbers ever touch VaaniNIPUN**.

---

## 7. Technology Stack

| Layer | Technologies Used | Purpose in VaaniNIPUN |
| :--- | :--- | :--- |
| **Frontend & Offline PWA** | React 19, TypeScript 5.7, Vite 5, Tailwind CSS v4, React Router v7, Lucide Icons | Responsive low-cognitive-load Classroom Studio, Multigrade Hub, Rubrics, Monitor & Admin views |
| **Indic Typography** | Self-hosted `@fontsource` Noto Sans Devanagari, Tamil, Telugu, Bengali, Kannada, Malayalam, Gujarati, Gurmukhi, Oriya, Nastaliq Urdu + Plus Jakarta Sans | 100% offline zero-CDN crisp rendering of conjunct aksharas and RTL Urdu (`dir="rtl"`) |
| **Voice & Audio DSP** | Web Audio API (`AudioWorklet`, `AnalyserNode`), `MediaRecorder` (`16 kbps` Opus), Web Speech API, Tier-1 Whisper CTC / Sarvam / Bhashini circuit-breaker adapters | `-28 dBFS` ambient noise precheck, real-time VAD segmentation, `±150 ms` word-slice replay, multilingual voice commands |
| **Local Offline Storage** | Dexie.js v4 (IndexedDB), WebCrypto API (`PBKDF2` + `AES-GCM-256`) | Offline rosters, unseen passage history (`AC-08`), event-sourcing sync outbox, shared-tablet 4-digit PIN vault |
| **Isomorphic ORF Engine** | `@vaani/orf-engine` (TypeScript) + `vaani_engine` (Python 3.12+ / Pydantic v2) | Bit-identical akshara segmentation, G2P, articulatory phonetic distance, semi-global DP alignment, 5-stage NIPUN scorer |
| **Backend & Security** | FastAPI, SQLAlchemy 2.0, Alembic, Argon2id (`argon2-cffi`), PyJWT, `cryptography` (Fernet), `openpyxl`, `python-docx`, `pypdf` | Role/class isolation, PostgreSQL 16 `ltree` RLS policies (`SQLite WAL` single-box default), encrypted backups, SHA-256 hash-chained audit trail |
| **Desktop & Mobile Packaging** | Electron 35 (`@electron/packager`), Capacitor 7 Android + Gradle (`JDK 21`) | Standalone zero-install Windows `.exe` (`VaaniNIPUN.exe`) and Android `.apk` (`VaaniNIPUN-v2.0.apk`) |
| **Quality & Verification** | Pytest, Hypothesis, Coverage.py, Node native test runner, Playwright Core | 24 backend/migration/load suites (`85%` coverage), TS parity tests, 18-pack validator, 10-scenario E2E browser suite |

---

## 8. Product Walkthrough & Screenshots

### 8.1 Classroom Brief, Cycle Coverage Queue & Focused Route Hub
Teachers land directly on their assigned classroom's live observation cycle queue (*Pending / Observed / Absent*), 1-Click Sample Demo, Dual UI + Child Reading Language pickers (18 languages), and Offline Outbox indicator.

![Classroom Brief & Route Hub](docs/screenshots/01_route_home_brief.png)

### 8.2 Voice-First Ready Studio & Floating Multilingual Voice Command Dock
Teachers speak student slots in their own language or Hinglish (*"Class 3 B roll 14 Aarav"* / *"कक्षा तीन ब रोल नंबर चौदह आरव"*), run the 1.2s Classroom Noise Precheck, or switch to L0 Offline Tap Mode with one tap.

![Voice-First Ready Studio & Floating Voice Dock](docs/screenshots/voice_01_ready_and_voice_dock.png)

### 8.3 Calm, Stress-Free Child Oral Reading Sheet (`[S1:p24, S1:p136]`)
When handed to the child, all administrative chrome disappears—leaving warm paper contrast, large Indic akshara typography, and live `16 kHz` `AudioWorklet` voice capture with zero anxiety-inducing timers or red marks.

![Calm Child Oral Reading Sheet](docs/screenshots/voice_02_calm_child_reading_sheet.png)

### 8.4 Oral Reading Comprehension Check (`[S1:p201]`)
For Class 2/3 unseen passages, the teacher asks 4 structured oral questions aloud (literal, vocabulary, inference) and records whether the child understood in their own words.

![Oral Understanding Check](docs/screenshots/voice_03_oral_understanding_check.png)

### 8.5 Word-Evidence Review, `±150 ms` Audio Slice Replay, Voice Override & 4×4 Rubric
Every aligned word chip is color-coded with phonetic evidence; teachers verify amber uncertain words, speak phonetic overrides (*"सूरज सही है"*), and confirm the 4-dimension NIPUN rubric (`Accuracy`, `Speed`, `Expression`, `Comprehension`) + SBA Level (`I`–`IV`).

![Word Evidence, Voice Override & Rubric Review](docs/screenshots/voice_04_word_evidence_and_voice_override.png)

### 8.6 Safe Spreadsheet Roster Onboarding (`.csv` / `.xlsx` / OneRoster)
Preview-before-commit catches malformed rows and forbidden PII columns (Aadhaar/DOB/phone) before writing a single record.

![Roster Import Preview & Validation](docs/screenshots/sp_02_roster_import.png)

### 8.7 Private School Content Library (Syllabus `known_text` vs Unseen `unknown_text`) & Tamil Observation
Educators upload `.txt`/`.csv`/`.docx`/`.pdf` texts, attach 4 comprehension questions, verify automatic akshara/conjunct metrics, and sign off unseen passages—while syllabus units carry a permanent `KNOWN TEXT · PRACTICE ONLY` safeguard.

![Tamil Unseen Passage Observation](docs/screenshots/sp_04_tamil_passage_observe.png)

### 8.8 Versioned 4×4 Reading Fluency Rubrics (`[S1:p75, S1:p138]`)
Schools can clone the cited NIPUN rubric and refine local-language descriptors; saving edits increments `version` (`v2`) so historical child ratings remain immutable (`v1`).

![Versioned 4x4 Reading Rubrics](docs/screenshots/sp_06_rubrics_v2.png)

### 8.9 Jargon-Free Parent Reports & Stateless `wa.me` Sharing (Zero Stored Phone Numbers)
Generates 1-page family reading slips in each child's home language with joyful 5-minute home practice activities (`[S1:p204]`) and stateless WhatsApp sharing on the teacher's phone.

![Parent Reports & Exports](docs/screenshots/sp_08_parent_reports.png)

### 8.10 Guardian Rights Execution & Tamper-Evident `SHA-256` Audit Chain
Head Teachers manage encrypted backups, read-only IT tokens, and parent access/correction/deletion requests backed by a cryptographically hash-chained audit log.

![Privacy Posture, Cascading Purge & SHA-256 Audit Chain](docs/screenshots/sp_10_privacy_purge_verified.png)

---

## 9. Privacy, Child Data Minimisation & Honest Governance

VaaniNIPUN enforces an automated CI hygiene gate ([`scripts/check_alignment_hygiene.py`](scripts/check_alignment_hygiene.py) + [`docs/legal/BANNED_PHRASES.md`](docs/legal/BANNED_PHRASES.md)) so the codebase and documentation never overclaim legal or government integration status:

1. **Zero Child Audio Retention by Default (`AUDIO_RETENTION_DAYS=0`):** Raw audio buffers in [`apps/api/services/speech.py`](apps/api/services/speech.py) are explicitly overwritten byte-by-byte in RAM (`_zero_buffer`) immediately after alignment.
2. **Strict Data Minimisation:** Zero Aadhaar numbers, zero exact birth dates, and zero guardian phone numbers are collected or stored anywhere in the schema ([`docs/legal/DATA_FLOW.md`](docs/legal/DATA_FLOW.md)).
3. **Legal Posture Disclosure:** Designed for data minimisation, legal review pending (aligned with NDEAR privacy-by-design principles `[S1:p249]`; templates provided in [`docs/legal/`](docs/legal/DPA_TEMPLATE.md) for school/trust counsel review). Browser WebSpeech transmits audio to browser vendor servers and is explicitly disclosed and disabled by default in production mode in favor of `L0` Manual-Assist or local Tier-1 ASR.
4. **Interoperability Honesty:** CSV/JSON exports follow the open [`reading_observation.v1`](packages/contracts/schemas/reading_observation.v1.schema.json) schema and **Community Draft Mappings** ([`docs/export-formats.md`](docs/export-formats.md))—no uncontracted live write API into UDISE+, SARAL, or state VSK portals is claimed.
5. **Cross-Linguistic Psychometric Caution (`[S1:p50]`):** Raw WCPM is never compared across scripts; every benchmark carries `language_specific_value: "pending"` until a State SCERT uploads an official cited circular override.

---

## 10. Zero-Key Quick Start & Multi-Platform Builds (`.exe` & `.apk`)

VaaniNIPUN starts immediately **with zero secret API keys and no `.env` file required**.

### Option 0 — Instant Live Cloud Production (`https://vaaninipun.vercel.app`)

| Component | Provider / Platform | Production URL & Status |
| :--- | :--- | :--- |
| **Frontend Web App** | **Vercel** (Edge CDN + React 18 PWA) | [**https://vaaninipun.vercel.app**](https://vaaninipun.vercel.app) (`200 OK`) |
| **Backend API** | **Vercel** (FastAPI Serverless Python 3.12) | [**https://vaaninipun.vercel.app/readyz**](https://vaaninipun.vercel.app/readyz) (`ready`) |
| **Cloud Database** | **Neon Serverless PostgreSQL** | `ep-cold-shadow-biwbucnj` (`aws-ap-southeast-1`, 18 packs & 21 students seeded) |

- **Instant Demo Sign-In Accounts (`APP_MODE=demo`):**
  - **Head Teacher:** `headmaster` · Password: **`Vaani@2026`**
  - **Class 3-A Teacher:** `sunita` · Password: **`Vaani@2026`**
  - **Class 2-B Teacher:** `ravi` · Password: **`Vaani@2026`**
  - **Block Resource Person (BRP):** `brp_mishra` · Password: **`Vaani@2026`**

### Option A — One-Command Docker Stack (`http://localhost:3000`)

> **Zero-Key Docker Contract:** The app must start with `docker compose up` and show its main screen even without a `.env` file or real keys. A feature that needs a key can simply show *"key not set"*.

```bash
docker compose up --build
```
- Starts the FastAPI API service (`http://localhost:8000`) and the React + Vite Web Studio (`http://localhost:3000`) simultaneously.
- Defaults automatically to local SQLite in `/data/app.db` with seeded demo schools and classes. Any optional speech provider lacking cloud credentials honestly displays **`Key not set`** in the ASR Governance panel.
- *(For production PostgreSQL 16 `ltree` RLS + Redis worker profile: `docker compose --profile prod up --build` with `APP_MODE=production` and a strong `JWT_SECRET`.)*

### Option B — Local Native Development (Python + Node.js)
```bash
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000)
pip install -r apps/api/requirements.txt
PYTHONPATH="packages/engine:." uvicorn apps.api.main:app --port 8000

# Terminal 2 — React + Vite Offline PWA Studio (http://localhost:3000)
npm install
npm run dev:web
```
- **Demo Sign-In Accounts (`APP_MODE=demo`):** `headmaster` (Head Teacher), `sunita` (Class 3-A Teacher), or `ravi` (Class 2-B Teacher) — password: **`Vaani@2026`**.

### Option C — Build Standalone Windows `.exe` & Android `.apk`
```bash
# Build Standalone Windows x64 Desktop App -> apps/desktop/release/VaaniNIPUN-win32-x64/VaaniNIPUN.exe
npm run desktop:build

# Build Standalone Android Mobile APK -> apps/mobile/release/VaaniNIPUN-v2.0.apk
npm run mobile:apk
```

---

## 11. Evaluation, Reproducibility & Verification Suite

Run the complete verification pipeline locally with zero external cloud dependencies:

```bash
# 1. Validate all 18 Indian language packs (NFC, schema, NIPUN citations, 8–10 sentence rules)
PYTHONPATH="packages/engine;." python -m vaani_engine.validate_packs

# 2. Enforce banned-phrase, citation, and public pack-mirror hygiene gate
python scripts/check_alignment_hygiene.py

# 3. Run all 24 Python engine, API, Alembic migration, and 50-teacher RLS load test suites (85% coverage)
PYTHONPATH="packages/engine;." python -m pytest apps/api/tests packages/engine/tests --cov=apps/api --cov=packages/engine/vaani_engine

# 4. Run TypeScript isomorphic engine golden tests & strict monorepo typecheck
npm run test:ts
npm run typecheck

# 5. Run Encrypted Backup & Clean-Database Restore Rehearsal
PYTHONPATH="packages/engine;." python scripts/backup_and_restore_rehearsal.py

# 6. Run Full Headless Playwright End-to-End Classroom & School Platform Acceptance Suites
npm run test:e2e:school
```

---

## 12. Team VibeSync & Author Contributions

Built by **Team VibeSync** for **Build for Bharat (Scaler × Wispr Flow)**:

| Team Member | Role | Contributions |
| :--- | :--- | :--- |
| **Vishal Lakshmikanthan** | **Lead Systems Architect, Core Speech/NLP Engine & Full-Stack / Cross-Platform Engineer** | End-to-end system architecture, research synthesis, and complete engineering implementation: isomorphic Python (`vaani_engine`) & TypeScript (`@vaani/orf-engine`) Oral Reading Fluency engines; Indic akshara segmenter, rule-based G2P & articulatory phonetic feature-distance aligner; semi-global Needleman–Wunsch DP sequence alignment; `16 kHz` `AudioWorklet` VAD, SNR precheck & `16 kbps` Opus audio pipeline; multilingual & Hinglish voice command slot parser (`MOD-06`); all 18 Indian language packs + Tribal MLE template; FastAPI backend, Argon2id auth, Alembic migrations, PostgreSQL `ltree` RLS & Fernet encryption; Dexie IndexedDB v4 offline event-sourcing sync; React 19 Classroom Studio & School Platform (`SP-01`–`SP-16`); HPC/PTM report generators; Pytest & Playwright E2E test suites; and standalone Windows `.exe` + Android `.apk` builds. |
| **Sneha C** | **Ideation Contributor** | Participated solely in initial problem-identification discussions and early brainstorming around classroom reading challenges during the ideation phase. |

---

## 13. References & Bibliography

### Primary Policy & Field Implementation Sources (`docs/nipun_reference/sources/BIBLIOGRAPHY.md`)
- **`[S1]` Ministry of Education, Government of India (2021).** *NIPUN BHARAT: National Initiative for Proficiency in Reading with Understanding and Numeracy — Guidelines for Implementation.* Department of School Education & Literacy, New Delhi (332 pp.). Official URL: https://www.education.gov.in/sites/upload_files/mhrd/files/nipun_bharat_eng1.pdf *(RIS citation record in [`KS29BVI6.ris`](KS29BVI6.ris); Lakshya targets pp. 199–201, 4-dimension fluency p. 75, SBA 4-level rubric pp. 136–138, cross-script akshara caution p. 50, HPC cadence p. 250, Tribal MLE p. 264).*
- **`[S2]` Ministry of Education, Government of India (2021).** *NIPUN Bharat Booklet (`NIPUNBharat_web.pdf`, 33 pp.).* National Mission on Foundational Literacy and Numeracy, New Delhi *(Lakshya summary pp. 12–13, stress-free SBA p. 15, HPC p. 16).*
- **`[S3]` Central Square Foundation & State FLN PMUs (July 2025).** *NIPUN Bharat Mission: Best Practices Compendium (82 pp.).* Documenting state classroom patterns including *SHIKSHA MP* spot checks (pp. 46–47), MP Multigrade pedagogy (pp. 28–29), Tamil Nadu *Palli Paarvai* (pp. 51–52), and Bihar Parent-Teacher Meeting slips (pp. 76–77).
- **`[S4]` Ministry of Education, Government of India (2021).** *Foundational Literacy and Numeracy: NIPUN Bharat Official Presentation Deck (`doc20217531.pdf`, 25 slides).* *(Slide 5 reading fluency, Slide 7 vision & scope, Slide 11 Lakshyas, Slide 23 NDEAR).*
- **`[S6]` Yadav, S. K. (March 2026).** *"Primary Education and NIPUN Bharat Scheme: Strengthening Foundational Literacy and Numeracy for Sustainable Learning Outcomes in India."* *International Journal of Multidisciplinary Research & Reviews (IJVRA)*, Vol. 4, Issue 3, pp. 717–724, ISSN 2984-8903 (CC BY 4.0, ID: `IJVRA2603611`).

### Algorithmic, Linguistic & Psychometric Research Literature
- **Needleman, S. B., & Wunsch, C. D. (1970).** *"A general method applicable to the search for similarities in the amino acid sequence of two proteins."* *Journal of Molecular Biology*, 48(3), 443–453. *(Foundation for VaaniNIPUN's semi-global sequence alignment with free trailing unattempted gaps).*
- **Gotoh, O. (1982).** *"An improved algorithm for matching biological sequences."* *Journal of Molecular Biology*, 162(3), 705–708. *(Gap-penalty dynamic programming formulation).*
- **Mortensen, D. R., Littell, P., Bharadwaj, A., Goyal, K., Dyer, C., & Levin, L. (2016).** *"PanPhon: A Resource for Mapping IPA Segments to Articulatory Feature Vectors."* *Proceedings of COLING 2016*, pp. 3475–3484. *(Foundation for feature-weighted place/manner/voicing/aspiration phonetic substitution distance in `linguistics.py`).*
- **Hasbrouck, J., & Tindal, G. (2017).** *"An update to compiled ORF norms (Technical Report No. 1702)."* Behavioral Research and Teaching, University of Oregon. *(Standardized 60-second Oral Reading Fluency WCPM & unattempted trailing-token conventions).*
- **Kuhn, M. R., Schwanenflugel, P. J., & Meisinger, E. B. (2010).** *"Aligning theory and assessment of reading fluency: Automaticity, prosody, and definitions of fluency."* *Reading Research Quarterly*, 45(2), 230–251. *(Theoretical basis for disaggregating automaticity/speed from prosodic phrasing and syntactic pause structure).*
- **Nag, S., & Snowling, M. J. (2012).** *"Reading in an alphasyllabary: Implications for a model of reading acquisition."* *Scientific Studies of Reading*, 16(5), 404–423. *(Psychometric justification for tracking orthographic akshara mastery and conjunct ratios across Indian alphasyllabaries/abugidas).*
- **Unicode Consortium (2024).** *Unicode Standard Annex #29 (UAX #29): Unicode Text Segmentation.* *(Extended grapheme & Brahmic *virama* akshara cluster segmentation).*

---

## 14. License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for full license text.  
Copyright © 2026 **Vishal Lakshmikanthan**.
