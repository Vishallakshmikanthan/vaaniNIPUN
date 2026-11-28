# VaaniNIPUN: Full Implementation and Production Plan

*Voice-first, multilingual oral reading fluency assessment for Indian classrooms. Prepared 28 Nov 2026. Round 2 build submission closes Mon 30 Nov 2026, 11:59 pm (Scaler x Wispr Flow, Build for Bharat).*

## 1. The idea in short

**Problem.** Under India's foundational literacy and numeracy push (NIPUN Bharat, under Samagra Shiksha), primary teachers assess each child's reading by hand: a printed passage, a stopwatch, a tally of mistakes, mental arithmetic for words per minute, and then data entry into state registers or apps. Our research notes put this at 6 to 8 minutes per child, which is over four hours for a 40-child class. Validate that figure with two or three teachers before it goes in the deck.

**Solution.** The teacher taps once and says the child's details in her own language. The child reads a short, grade-appropriate passage in their language. VaaniNIPUN records the reading, compares it to the known passage, and shows a colour-coded word map (correct, skipped, substituted, self-corrected), words correct per minute (WCPM), accuracy, pausing and phrasing, and whether the child meets the configured benchmark. The teacher fixes anything wrong by tapping or speaking ("Forest sahi bola tha, approve karo"). The app then produces a report card PDF and a register-ready CSV/JSON. It works offline.

**Why it can work where generic voice AI fails.** The passage is known in advance. That turns open-ended speech recognition into a constrained comparison problem. It is more reliable, it still works when the recogniser is imperfect, and it is language-agnostic: the engine is the same for every language, and only the *language pack* (script rules, passages, benchmarks, number words, fonts) changes.

**Why multilingual from day one.** Children learn to read best in a language they speak, and NEP 2020 pushes mother-tongue instruction in the early years. A Hindi-only tool leaves most of India out. The design rule is *one engine, many language packs*.

**Design principles**

1. Teacher in the loop. The app suggests, the teacher decides, and every override is logged.
2. Explainable. Every flag shows what was expected, what was heard, and how sure the system was.
3. Language-agnostic engine, language-specific data.
4. Offline-first and low-end-phone-first.
5. Privacy by default. Child audio is not stored unless the school opts in.
6. Zero-key boot. Cloud services are optional upgrades, never requirements.

## 2. Scope tiers and honesty notes

| Tier | When | What ships |
| --- | --- | --- |
| **P: Round 2 prototype** | by 30 Nov | One-command Docker boot. Six beta language packs: Hindi, English (India), Tamil, Telugu, Bengali, Marathi. Browser speech recognition plus a demo simulator. Server-side alignment and scoring. Word-chip review with override. PDF and CSV/JSON export. Offline-capable app shell. At least 600 lines of own code. |
| **F: Finale** | 13 Dec (24 h) | Add Kannada, Malayalam, Gujarati, Punjabi, Odia, Urdu. Optional local ASR container with passage-constrained decoding. Class dashboard, roster import, sync queue, polished demo. |
| **1: Pilot-ready** | about 3 months | Forced alignment with word timestamps. Accounts and roles. PostgreSQL. DPDP-aligned consent flows. Evaluation on real child speech with consent. Native-speaker-reviewed packs. Pilot in 3 to 5 schools. |
| **2: State scale** | 6 to 12 months | All scheduled languages. Block and district dashboards. State-specific benchmarks and export templates. Partnerships. High-availability infrastructure. |

**Honesty notes (keep these in the README and deck)**

- **No integration claims.** We know of no public write API for UDISE+, VSK, NIPUN Lakshya or Saral. The product outputs register-ready exports. Say "ready to enter", not "integrated".
- **No accuracy claims until measured.** Adult read-speech corpora are only a baseline. Child speech is a different domain and will score worse.
- **Benchmarks are config, not code.** WCPM thresholds and accuracy cut-offs live in a config file with a mandatory `source` field. Fill them from the official NIPUN Bharat guidelines or state SCERT documents, never from memory. Show "provisional" in the UI until each value is confirmed.
- **Citations need re-checking.** Papers and patents named in our Round 1 research PDF (including the IIT Bombay oral reading fluency work) must be re-read before you cite them.
- **Language quality is tiered.** A pack stays "beta" until a native-speaker educator signs it off.

## 3. Requirements

### 3.1 Personas

- **Teacher** (Class 1 to 5, government or low-fee school). Low-end Android phone, patchy network, limited time.
- **Head teacher.** Wants a class and school summary.
- **Cluster and block resource persons (CRP/BRP).** Want anonymised aggregates and the schools that need support.
- **DIET and SCERT analysts.** Want language-wise trends and data quality checks.
- **Content curator.** A language educator who writes and reviews passages and signs off a language pack.
- **Parent** (phase 2). A simple, read-aloud progress note in their language.

### 3.2 Functional requirements

| ID | Requirement |
| --- | --- |
| FR-01 | Choose app language (UI) independently of the child's reading language. |
| FR-02 | Enter student details by voice or tap: class, section, roll number, optional name or pseudonym, reading language, passage level. |
| FR-03 | Passage library by language and grade, large readable text, optional karaoke-style highlight. |
| FR-04 | Record reading up to a configurable maximum (default 60 s) with live level meter, start, stop and re-record. |
| FR-05 | Always-visible mic state, permission handling, and a no-mic fallback (demo simulator). |
| FR-06 | Compute WCPM, accuracy, miscue map (omission, substitution, insertion, self-correction), pauses, cadence, and benchmark status. |
| FR-07 | Word-chip review. Override any word by tap or voice, with live recalculation. |
| FR-08 | Replay audio for any word when audio is retained. |
| FR-09 | Explainability: each flag shows expected word, heard word, and confidence. |
| FR-10 | Report card PDF per child in the teacher's chosen language(s). |
| FR-11 | Class-level CSV and JSON export in configurable templates. |
| FR-12 | Offline operation with a queued sync. |
| FR-13 | Teacher login, school and class roster import by CSV. |
| FR-14 | Class dashboard: distribution against benchmark and children who may need support, visible only to the teacher. |
| FR-15 | Block and district aggregate dashboard, anonymised (phase 1). |
| FR-16 | Language pack management, versioning, and native-speaker review workflow. |
| FR-17 | Consent capture, data export, and deletion. |
| FR-18 | Audit log for every override and every config change. |
| FR-19 | Mastery-gated practice suggestions (phase 1). |
| FR-20 | Admin screen for benchmark config per state, language and grade, with source citation. |

### 3.3 Non-functional requirements

| Area | Target (design goals, to be measured) |
| --- | --- |
| Device | Android 8+, 2 GB RAM, current Chrome. Desktop Chrome and Edge for the demo. |
| Network | Fully usable offline after first load. Works on 2G/3G for sync. |
| Performance | Initial JS under 300 KB gzipped. Scoring result within 5 s p95 after recording stops (server path). |
| Accessibility | WCAG 2.2 AA. Large touch targets, screen-reader labels, high contrast, no colour-only signals (use icons plus colour). |
| i18n | Every UI string externalised. Correct rendering of all supported scripts. |
| Security | TLS, RBAC, row-level isolation by school, encrypted secrets, audit logs. |
| Privacy | No child audio retained by default. No Aadhaar. Pseudonymous student IDs. |
| Availability | 99.5% for the production API (phase 1 target). |
| Cost | Marginal cost per assessment near zero in offline mode. Cloud ASR optional and capped. |

## 4. Multilingual strategy

### 4.1 Languages and tiers

- **Tier A (prototype, beta):** Hindi (Devanagari), English-India (Latin), Tamil, Telugu, Bengali, Marathi.
- **Tier B (finale and phase 1):** Kannada, Malayalam, Gujarati, Punjabi (Gurmukhi), Odia, Urdu (right-to-left), Assamese.
- **Tier C (phase 2):** the remaining scheduled languages (for example Sanskrit, Nepali, Konkani, Maithili, Dogri, Santali, Kashmiri, Sindhi, Manipuri, Bodo) and community-contributed tribal-language packs.

Adding a language must be a **data task, not a code task**. If it needs engine code, the engine is not language-agnostic enough.

### 4.2 Language pack structure

Each pack is a versioned folder validated by a JSON schema in CI:

```json
{
  "code": "ta-IN",
  "name": "Tamil",
  "script": "Taml",
  "dir": "ltr",
  "status": "beta",
  "reviewed_by": null,
  "fonts": ["NotoSansTamil"],
  "asr": { "webspeech": "ta-IN", "whisper": "ta", "constrained_decoding": true },
  "normalization": { "nfc": true, "strip_zw": true, "equivalence_sets": "phonetic_ta.json" },
  "prosody": { "boundary_chars": [".", ",", "?", "!", "।"] },
  "numbers": "numbers_ta.json",
  "passages": "passages_ta.json",
  "benchmarks": "benchmarks_ta.json",
  "ui_strings": "ui_ta.json"
}
```

The pack contains: manifest, UI strings, passages with metadata, benchmark config, phonetic equivalence sets, number-word lexicon, punctuation and phrase-boundary rules, font references, and a review log with reviewer name and date.

### 4.3 Script and phonetic normalization

Two representations of each word are kept: a **display form** (exact Unicode, for showing the child's passage) and a **comparison key** (normalized, for matching).

Comparison-key rules applied to every language:

- Unicode NFC, then remove zero-width joiners and non-joiners from the key only.
- Strip punctuation, collapse whitespace, case-fold Latin.
- Convert numerals in any Indic script to ASCII digits for matching.

Script-specific handling (in the pack, not the engine):

- **Devanagari (Hindi, Marathi):** treat nukta forms as equivalent to their base letters in the key. Treat anusvara and chandrabindu as interchangeable where ASR commonly confuses them. Apply schwa-deletion-aware phoneme conversion for Hindi.
- **Tamil:** the script has few consonant letters, and voicing is positional (one letter covers k and g). The equivalence sets must reflect that, or correct reading will be marked wrong.
- **Telugu, Kannada, Malayalam:** long agglutinated words. Count words by whitespace tokens but also keep an akshara count, so WCPM comparisons across languages can be interpreted.
- **Bengali and Assamese:** inherent vowel behaviour and, for Assamese, distinct letters and sounds. Needs native review.
- **Urdu:** right-to-left, diacritics usually omitted. Hindi and Urdu share spoken forms but not script.
- **English (India):** accent-aware equivalences (v/w, th/d and t, retroflex t and d, vowel mergers). English-language passages use a pronunciation lexicon with a rule-based fallback.

**Phonetic key.** Indic scripts are largely phonemic, so a rule-based grapheme-to-phoneme step per script is feasible. Both the passage word and the heard word are converted to a compact internal phoneme-class string. Substitution cost comes from phonetic feature distance (place and manner of articulation, vowel height and length). It is zero for pack-defined equivalents, small for near sounds, and one for unrelated sounds.

### 4.4 Speech recognition by language and tier

The app never depends on one recogniser. A provider interface (section 5.4) lets each language use the best available option.

| Tier | Provider | Use | Needs |
| --- | --- | --- | --- |
| 0 | Browser Web Speech API | Prototype default for Hindi, English-India, Tamil, Telugu, Bengali, Marathi and several others. Verify each language code in your target Chrome and Android versions. | No key, but browser sends audio to a cloud service. |
| 0b | Demo simulator | Bundled transcripts with timing profiles for judges without a mic. | Nothing. |
| 1 | Local ASR container (optional compose profile) | Open models such as Whisper variants and AI4Bharat Indic models. Constrained decoding or prompt biasing with the known passage. | CPU or GPU, model files baked into the image. |
| 2 | Cloud Indic ASR | Government or commercial APIs (Bhashini, Sarvam and similar) for hard dialects. | API key, optional and capped. |
| 3 | Forced alignment | CTC aligner against the known passage for word timestamps and pronunciation confidence. | Model licence check required. |

Check every model's licence before production use. Some research models carry non-commercial terms.

### 4.5 Teacher voice commands and number words

Teachers speak student details and corrections in their own language, which may differ from the child's reading language. The command parser needs:

- Number words 0 to 100 per language. Hindi in particular has irregular forms for 1 to 99. Digits spoken or transcribed as digits must also work.
- A small command grammar per language: *approve, mark correct, mark wrong, redo, next student, save*. Each has several spoken variants and a code-mixed English fallback.
- Student-detail slots: class, section, roll number, name, passage level.
- Language detection is limited to a short candidate list chosen at setup (for example Hindi, Tamil, English) to keep it accurate.

### 4.6 UI localisation, fonts and direction

- ICU message format for all strings, with plural and number rules per language.
- Bundle Noto fonts locally for every supported script. Do not load fonts from the network (the app must work offline and under a strict content-security policy).
- Right-to-left layout for Urdu. Test mixed-direction text (Urdu passage with Latin digits).
- Native numerals optional per language, ASCII digits as default in exports.
- Voice prompts (text-to-speech) use the browser voice for the language when available, with a visual fallback if no voice is installed.

### 4.7 Content creation and benchmark governance

- **Passages are original.** Write them in-house with educators, grade-leveled, to avoid copyright issues with textbook text.
- **Leveling metrics per language:** word count, average akshara per word, proportion of conjuncts, sentence length, vocabulary frequency band.
- **Review workflow:** draft, native-speaker review, educator sign-off, pack version bump, release.
- **Benchmark governance:** each benchmark row has `language`, `grade`, `wcpm_min`, `accuracy_min`, `source`, `source_date`, `status` (provisional or confirmed), and `approved_by`.

### 4.8 Comparability caveat

Words per minute is not equal across languages. Agglutinative languages have longer words, and scripts differ in akshara density. Never compare WCPM across languages directly. Report each child against the benchmark for their own language and grade, and keep akshara-per-minute as a secondary metric for research use.

## 5. Architecture

### 5.1 Components

| Layer | Component | Responsibility |
| --- | --- | --- |
| Client | PWA shell | UI, i18n, routing, service worker, offline cache |
| Client | Audio module | Mic capture, level meter, voice activity detection, timing events |
| Client | ASR adapter | Calls browser speech, local ASR, or cloud ASR through one interface |
| Client | Local store | IndexedDB for rosters, queued assessments, settings |
| API | FastAPI service | Sessions, scoring, reports, exports, sync |
| API | Engine library | Normalization, alignment, prosody, scoring, benchmarks |
| API | Report generator | PDF, CSV, JSON |
| API | Database | SQLite in the prototype, PostgreSQL in production |
| Optional | ASR service | Local or cloud recognition and forced alignment |
| Optional | Dashboard | Class, block and district analytics |

### 5.2 Prototype data flow (Tier P)

1. Teacher opens the app and picks the UI language and the child's reading language.
2. Teacher speaks or taps student details. The command parser fills the fields.
3. The passage appears. The child reads. The audio module records and computes a short-time energy envelope and speech segments.
4. The browser speech recogniser returns a transcript. The client sends transcript, speech segments and passage ID to the API. Audio is not uploaded unless the teacher enabled review audio.
5. The engine normalizes, aligns the transcript to the passage, estimates word timing from the speech segments, computes metrics, and returns word-level results.
6. The UI paints word chips. The teacher overrides words by tap or voice. The engine recomputes live.
7. The teacher approves. The API stores the record and generates the PDF, CSV and JSON.

**Timing with browser speech.** The Web Speech API gives no reliable word timestamps. The prototype estimates them by distributing recognised words across detected speech segments in proportion to their akshara counts, then reading pauses from the gaps. This is a documented approximation, and it is the main reason production uses forced alignment (Tier 1 onward).

### 5.3 Production data flow (Tier 1+)

1. The client records audio and streams or uploads it to the ASR service.
2. The ASR service runs recognition biased to the passage, plus CTC forced alignment against the passage text for per-word start, end and confidence.
3. The engine merges both results: forced alignment for timing and pronunciation confidence, free recognition for insertions and substitutions.
4. Results return to the client. The record is stored with an append-only event log.
5. Audio is deleted on a configured schedule unless consent allows retention.

### 5.4 ASR provider interface

Every provider implements the same contract:

- `transcribe(audio_or_stream, language, passage_hint) -> { words: [{text, start?, end?, confidence?}], raw_text, provider, latency_ms }`
- `align(audio, passage_text, language) -> { words: [{text, start, end, score}] }` (optional)
- `capabilities() -> { word_timestamps, streaming, languages, offline }`

The engine reads `capabilities()` and degrades gracefully when timestamps are missing.

### 5.5 Architecture decisions

- **ADR-1: Engine in Python on the server for the prototype.** Fastest to build and test. A TypeScript port runs in the browser in phase 1 for true offline scoring, verified against the same golden test vectors (shared JSON fixtures).
- **ADR-2: Rules and alignment before models.** Deterministic scoring is explainable and cheap. Models only supply transcripts and timing.
- **ADR-3: Language packs as data.** No language-specific `if` statements in engine code.
- **ADR-4: Append-only assessment events.** Overrides are new events, never edits, which gives a clean audit trail and simple sync.
- **ADR-5: WeasyPrint-class PDF rendering for Indic scripts.** Complex-script shaping must be tested before choosing a PDF library (see module M11).
- **ADR-6: Child audio is not retained by default.**

### 5.6 Technology stack

| Concern | Choice | Note |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind | Pinned versions at build time |
| PWA | Workbox service worker, Dexie over IndexedDB | Offline shell and queue |
| Audio | Web Audio API with AudioWorklet | 16 kHz mono PCM, energy-based voice activity detection, optional ONNX VAD later |
| Backend | Python, FastAPI, Pydantic | Typed contracts |
| Engine | Pure Python module, no network calls | Property-tested |
| Database | SQLite (prototype), PostgreSQL (production) | SQLAlchemy and Alembic migrations |
| PDF | WeasyPrint or headless-browser print | Verify Indic shaping |
| Packaging | Docker, docker-compose | Port 3000 exposed |
| CI | GitHub Actions | Lint, type-check, tests, security scans, image build |

## 6. Module-wise build plan

Each module lists its purpose, design, tasks, a "done when" test, and effort for the Round 2 prototype. Tags: **P** = needed for the 30 Nov prototype, **F** = finale, **1** = pilot-ready. Suggested split for three people: **Person A** audio, ASR adapters and capture UI (M3, M4). **Person B** the engine and parser (M5 to M9) and evaluation. **Person C** content, review UI, reports and packaging (M1, M2, M10, M11, M17, M18). M0 is shared.

### M0. Repository, tooling and CI (P, about 3 h)

- **Purpose:** a clean repo that builds and runs from a fresh clone.
- **Layout:** `apps/web`, `apps/api`, `packages/engine`, `packs/` (one folder per language), `eval/`, `infra/`, `docs/`, `docker-compose.yml`, `.env.example`.
- **Tasks:** public GitHub repo, licence, README skeleton, CONTRIBUTING, ADR folder. Pre-commit hooks (ruff, eslint, prettier). Type checks (mypy, tsc). GitHub Actions for tests, image build, dependency and image scans.
- **Done when:** a fresh clone runs `docker compose up` and shows the main screen on port 3000 with no `.env`, and CI is green.

### M1. Language packs and content (P, 6 to 8 h; native review is the long pole)

- **Purpose:** all language-specific data in one validated format.
- **Design:** the pack structure from section 4.2, validated by a JSON schema.
- **Tasks:** write the schema and a validator CLI. Build six beta packs. For the prototype write at least two original passages per language for the demo grade (about 40 to 60 words each, with marked phrase breaks), plus provisional benchmark rows, number words, filler words, phonetic equivalence sets and UI strings. Add a passage-stats script (words, aksharas, conjunct share, sentence length) and a Unicode check that flags non-NFC text.
- **Done when:** the validator passes in CI for all packs, every pack has a review log entry (even if only "self-reviewed, native review pending"), and no passage is copied from a textbook or website.
- **Start now:** message one native speaker or teacher per language today. That review cannot be rushed on Monday.

### M2. Web app shell, i18n and accessibility (P, about 8 h)

- **Purpose:** the app the teacher actually touches.
- **Screens:** language select, class home, student setup, reading screen, review screen, report, settings, privacy and about.
- **Flow state machine:** `IDLE -> SETUP -> READY -> RECORDING -> PROCESSING -> REVIEW -> APPROVED`, with explicit error states (no mic, no speech detected, provider failed, offline).
- **Design:** ICU-based i18n, locally bundled Noto fonts, large touch targets (48 px minimum), high-contrast theme, ARIA live regions for state changes, keyboard shortcut for record (space).
- **Done when:** switching language changes UI text and fonts instantly. Layout works at 360 px width. Automated accessibility checks pass. No string is hard-coded.

### M3. Audio capture, level meter and voice activity detection (P, about 8 h)

- **Purpose:** capture the reading and measure when the child is speaking.
- **Design:** AudioWorklet producing 16 kHz mono frames. Short-time energy every 20 ms. Adaptive noise floor from a running low percentile. Voice activity detection with hysteresis (separate on and off thresholds), minimum speech length of about 120 ms, hangover of about 200 ms, and merging of gaps shorter than about 100 ms. Clipping detection and a "too noisy" warning.
- **Output:** `{ segments: [{start_ms, end_ms}], duration_ms, noise_floor_db, clipped }`. All thresholds come from config.
- **Tasks:** permission and error handling, visible level meter, max-duration stop, optional WAV export for review audio (off by default).
- **Done when:** unit tests on synthetic signals pass (known speech and silence layouts recovered within tolerance), and recordings on three real phones in a noisy room produce sensible segments.

### M4. ASR adapter layer (P, about 8 h)

- **Purpose:** one interface over many recognisers.
- **Providers:** `WebSpeechProvider` (continuous mode, interim results, restart when the browser ends the session while still recording, handling of no-speech and network errors). `SimulatorProvider` (bundled fixtures). `LocalAsrProvider` (optional compose profile; a Whisper-family server with the passage text as a prompt and word timestamps on). `CloudProvider` stubs that return a clean "key not set" state when no key is configured.
- **Selection:** user setting, then capability detection, then a fallback chain with timeouts.
- **Done when:** switching provider needs no engine change, the missing-key state shows a friendly message, and the simulator reproduces the full demo with no mic and no network.

### M5. Text normalization and phonetic engine (P, about 10 h)

- **API:** `tokenize(text, lang)`, `normalize(token, lang) -> {display, key, phon}`, `g2p(word, lang)`, `phon_distance(a, b, lang)`.
- **Design:** NFC, zero-width handling, script-aware tokenization (danda, Urdu punctuation, hyphens, numerals). Rule-based grapheme-to-phoneme per script from pack tables. Distance from a feature matrix (place, manner, voicing, vowel height and length), with pack-defined equivalence sets at zero cost. English uses a pronunciation lexicon plus rules.
- **Tests:** property tests (normalizing twice equals normalizing once). Golden pairs per language: at least 50 equivalent pairs that must match and 50 non-equivalent pairs that must not.
- **Done when:** golden sets pass and a native speaker has reviewed the equivalence sets for each prototype language.

### M6. Alignment engine (P, about 8 h)

- **Input:** passage tokens (n), hypothesis tokens (m) from the recogniser.
- **Algorithm:** semi-global Needleman-Wunsch with free leading and trailing gaps on the passage side, so a child who stops early or starts mid-passage is not penalised for the unread part (that part is reported separately). Costs: match 0; equivalent form 0; near substitution equals phonetic distance (capped below 1); hard substitution 1; deletion 1; insertion 1.
- **Post-processing:** label each passage word `correct`, `omitted`, `substituted` (with the heard word), or `uncertain`. Label extra heard tokens `inserted`. Detect **self-corrections**: a wrong or partial attempt followed within a few tokens by the correct passage word. Detect **repetitions** and block skips (a skipped line shows as one omitted run). Remove filler words from the pack's filler list before alignment.
- **Uncertain band:** if the phonetic distance sits in a borderline range, or recogniser confidence is low, mark the word amber so the teacher decides rather than silently penalising the child.
- **Complexity:** O(n x m), trivial for passages under about 150 words.
- **Done when:** property tests pass (identical input gives all correct; removing k words gives k omissions; shuffled filler changes nothing), scripted readings per language match hand-labelled results, and alignment runs in under 10 ms.

### M7. Timing and prosody engine (P approximate, 1 exact; about 8 h)

- **Inputs:** aligned words, speech segments, and optional provider word timestamps.
- **Timing (prototype):** if timestamps are missing, distribute recognised words over the speech segments in proportion to their akshara counts, breaking at segment boundaries. Pauses are the gaps between segments, assigned to the nearest word boundary. Mark all prosody output as **approximate**.
- **Timing (production):** use forced-alignment word times and scores.
- **Metrics:** pause count above a configurable threshold; long hesitations (the teacher-prompt convention is about 3 seconds, configurable); boundary pause ratio (pauses at punctuation or marked phrase breaks divided by such boundaries); off-boundary pauses; pause ratio (pause time over total time); speech rate in aksharas per second over voiced time; word-by-word index (share of word gaps with a pause).
- **Cadence label:** `word_by_word`, `hesitant`, or `fluent`, from rule thresholds in config. Thresholds are provisional until calibrated against teacher ratings on pilot data (report agreement as Cohen's kappa).
- **Done when:** synthetic audio with known pause placement is recovered within a documented error bound, and the UI labels prototype prosody as approximate.

### M8. Scoring and benchmark engine (P, about 6 h)

- **Definitions** (configurable, verify against official NIPUN Bharat assessment guidance before the pilot):
  - `words_attempted`: passage words from the first word read to the last word read, or to the time cap.
  - `errors`: omissions, substitutions or mispronunciations, and unprompted hesitations beyond the threshold. Self-corrections and repetitions are not errors. Insertions are reported but not counted as errors, which is a common reading-fluency convention and is a config switch.
  - `words_correct = words_attempted - errors`.
  - `elapsed_sec`: first word start to last word end, capped at the maximum. If the child finishes the passage early, use actual time (do not pad to 60 s).
  - `WCPM = words_correct / elapsed_sec x 60`.
  - `accuracy_pct = words_correct / words_attempted x 100`.
- **Benchmark lookup:** by language, grade and state. Result is `met`, `not_yet`, or `provisional_met` or `provisional_not_yet`, with a human-readable reason.
- **Uncertain words:** compute an optimistic score (uncertain counted correct) and a pessimistic score (counted wrong). Show the range until the teacher resolves every amber word. The final score exists only after review.
- **Tests:** three hand-computed examples per language, exact-threshold boundary tests, and config-change tests.
- **Done when:** every formula is written in `docs/scoring.md` and printed in the report footer.

### M9. Teacher voice command and slot parser (P, about 8 h)

- **Intents:** `SET_STUDENT` (class, section, roll, name, level), `APPROVE_WORD`, `MARK_WRONG`, `REDO`, `NEXT_STUDENT`, `SAVE`, `UNDO`.
- **Pipeline:** normalize, narrow language by script and ASR language, convert number words to digits (per-language lexicon with compound forms), match grammar patterns, fill slots, ask a one-slot confirmation when unsure.
- **Word targeting:** for "Forest sahi bola tha", match the spoken word to the nearest flagged passage word by phonetic distance. If two flagged words are equally close, show both as tappable options.
- **Tests:** at least 30 utterances per language including code-mixed forms.
- **Done when:** the slot-accuracy target (aim for 90% or better on your own test set) is measured and the failures are written down honestly.

### M10. Review and override UI (P, about 8 h)

- **Design:** passage shown as word chips. Green correct, red omitted, amber uncertain or substituted (shows the heard word), blue self-corrected. Every state also has an icon or pattern so colour-blind users are not excluded.
- **Interaction:** tap a word to open a sheet with expected word, heard word, confidence, replay (if audio is retained), mark correct, and mark wrong. Voice override uses M9. Live recalculation. Undo stack. Summary bar with WCPM, accuracy, cadence and benchmark status (with a "provisional" badge when applicable). A spoken explanation in the teacher's language.
- **Audit:** every override creates an event with word index, old state, new state, actor and time.
- **Done when:** three teachers or teacher proxies complete a review in under 30 seconds on a phone without help.

### M11. Report generation (P, about 8 h)

- **PDF report card:** school and class, date, reading language, the passage with the colour word map, metrics, benchmark status with provisional note, short explanations, teacher-confirmed stamp, and a footer stating this is a screening aid and listing formulas and the engine, pack and benchmark versions. No Aadhaar and no precise birth date.
- **Complex-script rendering:** do not assume a PDF library shapes Indic conjuncts and matras correctly. ReportLab has historically lacked full complex-script shaping, so test your version. Prefer a HarfBuzz-based path (WeasyPrint through Pango, or headless-browser printing) with Noto fonts installed in the image. Add a CI golden-image test that renders a sample line in every supported script.
- **CSV:** `school_code, class, section, roll_no, student_ref, assessment_date, language, passage_id, wcpm, accuracy_pct, omissions, substitutions, insertions, self_corrections, pause_count, cadence, benchmark_status, override_count, engine_version, pack_version`. Column mapping per state lives in a YAML template.
- **JSON:** full word-level results.
- **Done when:** PDFs open and print correctly on Android and A4, and every supported script renders correctly by visual check.

### M12. Persistence and offline sync (P basic, 1 full; about 6 h for basic)

- **Server:** SQLAlchemy models, Alembic migrations, SQLite now, PostgreSQL later.
- **Client:** Dexie over IndexedDB for roster, queued assessment events and cached packs. Service worker precaches the shell, packs and fonts. Background sync when online, idempotency keys, exponential backoff, and a visible sync status.
- **Conflicts:** assessment events are append-only. Student metadata uses last-writer-wins with a version number.
- **Prototype note:** the scoring engine runs on the local Docker server, so the app works with no internet but still needs that server. True offline scoring on the phone needs the TypeScript engine port (phase 1, ADR-1).
- **Done when:** five assessments recorded while the network is off appear exactly once after reconnecting.

### M13. Authentication, roles and tenancy (1; the prototype uses a single demo school)

- **Hierarchy:** state, district, block, cluster, school, class, student.
- **Roles:** teacher, head teacher, CRP/BRP, DIET analyst, state admin, content curator, auditor.
- **Design:** OIDC (for example Keycloak) or phone-number OTP. PostgreSQL row-level security by school and block. Short-lived tokens. Session timeout for shared phones. Device registration.
- **Done when:** automated tests prove a teacher cannot read another school's data.

### M14. Dashboards and analytics (F basic, 1 full)

- **Teacher view:** class distribution against benchmark, per-child trend, children who may need support (private), and the most commonly missed words in the class, which is directly useful for teaching.
- **Head teacher view:** school summary.
- **BRP and DIET view:** anonymised aggregates with a minimum group size (hide groups under about 10 children), language-wise trends, and data-quality signals such as override rate and recogniser confidence.
- **Done when:** the prototype shows a class summary table, and no dashboard can identify a child to anyone but their teacher.

### M15. Privacy, security and compliance implementation (P basics, 1 full)

- **Tasks:** consent screen text per language, consent log, retention scheduler, deletion and export endpoints, PII minimisation, encryption at rest, secret management, content-security policy, dependency and image scanning, threat model, security checklist. Details are in section 9.
- **Done when:** the app runs with audio retention off by default and a documented deletion path.

### M16. Observability and evaluation harness (P small, 1 full)

- **Runtime:** structured logs with no personal data, metrics (latency, provider errors, override rate), tracing.
- **Evaluation:** a command such as `python -m eval.run --lang ta-IN --set pilot_v1` that computes the metrics in section 10 and writes a report. Scripted fixtures for the prototype; real consented child recordings from the pilot.
- **Done when:** a single command reproduces the accuracy table in the README.

### M17. Packaging and deployment (P, about 5 h)

- **Compose services:** `web` (serves the built app and proxies `/api`, exposes `3000:3000`), `api` (FastAPI with a health check), optional profiles `asr` and `postgres`.
- **`.env.example` placeholders:** `ASR_PROVIDER=webspeech`, `WHISPER_URL=`, `BHASHINI_API_KEY=`, `SARVAM_API_KEY=`, `DATABASE_URL=sqlite:////data/app.db`, `AUDIO_RETENTION_DAYS=0`. The app must start with none of them set.
- **Image rules:** multi-stage builds, pinned base images, non-root user, fonts baked in, no network needed at runtime.
- **Browser gotcha:** the microphone only works on HTTPS or on `localhost`. A judge opening the app by LAN IP over plain HTTP will not get mic permission, so keep the simulator one click away and put "open http://localhost:3000" in the README.
- **Done when:** a clean machine boots the stack in under a minute and the main screen shows with no keys.

### M18. Demo simulator and documentation (P, about 6 h)

- **Simulator:** scripted readings per language with transcripts, timing and speech segments, including deliberate errors (two omissions, one substitution, one self-correction, two long pauses). A "play sample reading" button animates the words live. Seeded demo roster.
- **Docs:** README, architecture, scoring spec, language pack guide, OpenAPI reference, privacy note, evaluation report, demo script, deck.
- **Done when:** a judge with no mic can run the full flow in a browser in 90 seconds.

## 7. Data model and API

### 7.1 Tables

| Table | Key fields |
| --- | --- |
| `orgs` | id, type (state, district, block, cluster, school), parent\_id, code, name |
| `users` | id, org\_id, role, phone\_hash, display\_name, status |
| `classes` | id, school\_id, grade, section, year |
| `students` | id (random UUID), class\_id, roll\_no, display\_name (optional), consent\_id. No Aadhaar, no precise birth date. |
| `passages` | id, lang, grade, level, text, tokens, stats, pack\_version, status |
| `benchmarks` | id, lang, grade, state, wcpm\_min, accuracy\_min, source, source\_date, status, approved\_by |
| `assessments` | id, student\_id, passage\_id, started\_at, duration\_ms, provider, engine\_version, pack\_version, benchmark\_version, status |
| `assessment_words` | assessment\_id, idx, expected, heard, status\_auto, status\_final, confidence, start\_ms, end\_ms |
| `events` | id, assessment\_id, type, payload, actor, ts (append-only) |
| `consents` | id, student\_id, guardian\_type, scope, language, granted\_at, withdrawn\_at |
| `exports` | id, class\_id, template, created\_by, created\_at |
| `audit_log` | id, actor, action, target, ts, diff |

### 7.2 API (version 1)

- `GET /v1/packs`, `GET /v1/packs/{code}`
- `GET /v1/passages?lang=&grade=`
- `POST /v1/classes/{id}/roster/import`, `GET /v1/classes/{id}/students`
- `POST /v1/assessments` creates a session
- `POST /v1/assessments/{id}/score` with transcript or word list, speech segments, provider and language, returns word-level results
- `POST /v1/assessments/{id}/overrides` with word index, new status and optional reason
- `POST /v1/assessments/{id}/approve`
- `GET /v1/assessments/{id}/report.pdf`
- `GET /v1/classes/{id}/export.csv?template=`
- `POST /v1/commands/parse` with text and candidate languages
- `POST /v1/sync/events` for idempotent batched events
- `GET /healthz`, `GET /readyz`
- Errors follow RFC 7807 problem details. Every response includes the engine, pack and benchmark versions.

### 7.3 Example scoring result

```json
{
  "assessment_id": "a1",
  "lang": "hi-IN",
  "metrics": { "wcpm": 48.2, "accuracy_pct": 93.1, "errors": 4, "self_corrections": 1, "cadence": "hesitant", "prosody_quality": "approximate" },
  "benchmark": { "status": "provisional_met", "reason": "WCPM and accuracy at or above provisional thresholds" },
  "words": [
    { "idx": 0, "expected": "example", "heard": "example", "status": "correct", "confidence": 0.92 },
    { "idx": 1, "expected": "example", "heard": null, "status": "omitted", "confidence": null }
  ],
  "versions": { "engine": "0.1.0", "pack": "hi-IN@0.1.0", "benchmarks": "provisional-1" }
}
```

## 8. UX and accessibility specification

### 8.1 Principles

- **The child sees only the passage.** Scores, colours and benchmark status are shown to the teacher only, never to the child or to other children.
- **Mic state is always unambiguous.** Four states (Listening, Processing, Speaking, Needs confirmation), each with an icon, a text label in the teacher's language, and a short sound. Never colour alone.
- **One primary action per screen,** with a large button (48 px minimum, larger for Record).
- **Calm failure.** No blame wording. Every error says what happened and the one thing to do next.
- **Voice and touch are equal.** Anything done by voice can be done by tap, and the reverse.

### 8.2 Screen specification

| Screen | Content | Key behaviour |
| --- | --- | --- |
| Language select | UI language and reading language, set separately | Remembered per device. Language names shown in their own script. |
| Class home | Class list, student list, sync status | Works offline. Shows queued items. |
| Student setup | Class, section, roll number, optional name, passage level | Fill by voice or tap. One-slot confirmation. |
| Reading screen | Large passage, timer ring, level meter, Record and Stop | Optional word highlighting. Auto-stop at the maximum time. |
| Processing | Short progress state | Never longer than a few seconds. Shows a retry if the provider fails. |
| Review | Word chips, summary bar, override sheet | Tap or voice override, live recalculation, undo. |
| Report | Child report card preview, PDF, export | Provisional badge visible when benchmarks are unconfirmed. |
| Settings | Providers, retention, language packs, about | Audio retention off by default. Pack versions and review status visible. |
| Privacy | Plain-language notice in each language | Consent record and deletion request. |

### 8.3 Error catalogue (examples)

- **No microphone or permission denied:** explain how to allow it, offer the demo simulator in demo mode only.
- **No speech detected:** ask the child to read louder or move closer, then retry.
- **Too noisy:** show the noise warning before recording, suggest a quieter spot.
- **Recogniser unavailable:** switch provider automatically along the fallback chain and say so.
- **Offline:** save locally, show a sync badge, never block the assessment.

### 8.4 Usability test plan

Five teachers (or close proxies), a phone each, tasks: set up a student, record a reading, review and fix one word, export the report. Success: review in under 30 seconds, no help needed for the main path, and at least four of five complete all tasks. Record the time per child and compare it with the manual baseline you measure first.

## 9. Privacy, security, compliance and ethics

### 9.1 Data classification

- **High sensitivity:** child audio and transcripts.
- **Child data:** reading scores and roster entries (pseudonymous).
- **Personal data:** teacher identity and phone number.

### 9.2 Legal and policy position (get legal review before any pilot)

- As we understand India's Digital Personal Data Protection Act, 2023, people under 18 are children. Processing needs verifiable consent from a parent or guardian, and tracking, behavioural monitoring or targeted advertising directed at children is prohibited, with some exemptions that may cover educational institutions. The rules and their timelines need checking against current official text. Do not rely on this summary.
- Design assumption until a lawyer says otherwise: collect the minimum, get school-level and guardian consent where required, never use the data for advertising or behavioural profiling.

### 9.3 Controls

- **Minimisation:** pseudonymous student ID, no Aadhaar, no precise birth date, class and grade instead.
- **Audio retention:** default zero days. If a school opts in for review audio, keep it for a short, configurable period (for example seven days) and then delete it automatically.
- **Consent:** notice in the family's language, consent log with scope and time, withdrawal path that deletes derived data on request.
- **Honest note about Tier 0:** the browser's built-in speech recognition may send audio to the browser vendor's cloud service. It is not private and not offline. For real child data in a pilot, use the local ASR tier (Tier 1) or a contracted in-country provider, and say so in the notice.
- **Cloud ASR:** only with a data-processing agreement, data-residency review, and no training on the data.
- **Encryption:** TLS everywhere, encryption at rest, encrypted backups, secrets in a secret manager, never in the repo.

### 9.4 Security checklist

- Authentication, RBAC and PostgreSQL row-level security by school (M13).
- Strict content-security policy, no third-party scripts, locally bundled fonts and assets.
- Input limits: maximum audio size, transcript length, upload types. Rate limiting.
- Sanitise every value that enters a PDF template (names and notes) to prevent injection.
- Logs contain no personal data. Audit log for overrides, exports and config changes.
- Dependency scanning (pip-audit, npm audit), container scanning (Trivy), a software bill of materials, and pinned versions.
- Threat model using STRIDE, and a penetration test before the pilot.
- Incident response plan with a notification path.

### 9.5 Ethics and fairness

- **Screening aid, not a verdict.** The app never labels a child publicly, never ranks children, and never makes a high-stakes decision. The teacher confirms every result.
- **Recogniser bias.** Speech models often do worse on some accents, dialects, ages and voices. Mitigations: passage-constrained matching, an uncertain band, teacher override, pack equivalence sets built with community input, and **reporting error rates per group** in every evaluation.
- **Children with speech or hearing differences.** Provide a manual-assist mode where the teacher marks words by tap with no recogniser involved.
- **Dialect is not a mistake.** Regional pronunciation variants belong in the equivalence sets.
- **Licences and provenance.** Record the licence and source of every model, dataset and font. Check non-commercial terms before any production use.

## 10. Testing and evaluation plan

### 10.1 Test layers

- **Unit and property tests** for normalization, alignment, scoring and parsing.
- **Golden tests** per language and per script (matching pairs, scoring examples, PDF render images).
- **Integration tests** for the API with seeded data.
- **End-to-end tests** (Playwright) running the simulator flow in each language.
- **Accessibility tests** (axe plus manual screen-reader pass).
- **Performance tests:** bundle size, time to interactive on a mid-range phone profile, scoring latency under load.
- **Security tests:** scanners in CI, plus the pre-pilot penetration test.
- **CI gates:** lint, types, tests, pack validator, golden render, image build, scans.

### 10.2 Evaluation metrics

| Metric | How it is measured |
| --- | --- |
| Recogniser error | Word and character error rate on the passages, per language and per provider |
| Miscue detection | Precision, recall and F1 per class (omission, substitution, insertion, self-correction) against human labels |
| Fluency score error | Mean absolute error of WCPM against a human stopwatch score, with Bland-Altman agreement limits |
| Benchmark agreement | Cohen's kappa between system status and teacher judgement |
| Cadence agreement | Cohen's kappa against teacher ratings |
| Latency | p50 and p95 from recording stop to results |
| Override rate | Share of words the teacher changes, per language and provider (a data-quality signal) |
| Fairness | All of the above split by language, gender, age band and accent region |
| Usability | Time per child versus the measured manual baseline |

Set numeric targets only after measuring a baseline. Do not publish a target as an achievement.

### 10.3 Datasets and annotation

- **Prototype:** scripted fixtures with known errors.
- **Baseline:** adult read-speech corpora for Indian languages (for example from AI4Bharat) to compare recognisers. Check each dataset's licence. Child speech will be harder, so this is a baseline only.
- **Pilot:** consented child recordings with a written protocol. Two annotators label miscues independently, disagreements are resolved, and inter-annotator agreement is reported. Choose the sample size from the confidence-interval width you need, per language and grade.

### 10.4 Pilot design

Three to five schools, about two weeks. Teachers use the app and the manual method side by side on a sample of children. Measure agreement, time saved, override rate, and teacher feedback in their own language. Publish the results, including the failures.

## 11. Deployment, operations and cost

### 11.1 Environments

- **Local and prototype:** Docker Compose on one machine.
- **Pilot:** one virtual machine (CPU is enough unless you host local ASR), managed PostgreSQL, daily encrypted backups with a tested restore, TLS through a reverse proxy, uptime and error alerts.
- **Scale:** containers on Kubernetes or a managed container service, autoscaled ASR workers behind a queue, object storage, a CDN for packs and fonts, hosted in India, with a documented disaster-recovery plan.

### 11.2 Release process

Engine, language packs and benchmarks are versioned separately, and every result records all three versions. Use feature flags, database migrations with rollback, a changelog, and a staging check before each release. A pack or benchmark update never silently changes old results.

### 11.3 Cost model

`cost per assessment = (ASR seconds x ASR rate) + compute + storage + support`. The levers: the offline and local tiers cost near zero at the margin, cloud ASR is optional and capped, results are cached, and re-scoring runs in batches. Measure real unit cost during the pilot before quoting any figure in the deck.

### 11.4 Support and training

In-app feedback in the teacher's language, a short training video per language, a support channel for pilot schools, and a monthly review of override and error data with curators.

## 12. Hackathon execution plan (Round 2)

### 12.1 Submission checklist (from the build requirements)

- Public GitHub repository.
- `docker-compose.yml` that serves your real app on a mapped port (for example `3000:3000`), not a default server page.
- The main screen loads with **no secret keys**. A feature that needs one shows a "key not set" message.
- `.env.example` with placeholder values, and the app starts without a `.env`.
- About 300 lines or more of your own code written during the hackathon. A starter template with small changes will not pass, so keep commits dated inside the window.
- Demo video on YouTube, public or unlisted, three minutes or less, showing the product working.
- Pitch deck as a PDF with real text (they read the words, not the pictures) covering the four points below.
- Live link is optional and only a small bonus.
- **One submission only, by 30 Nov, 11:59 pm.** Test everything before pressing submit.

### 12.2 Schedule (today is Sat 28 Nov)

| When | Work |
| --- | --- |
| Sat evening | M0 repo and CI. M1 schema and first two packs, and message native reviewers. M3 audio and VAD. M5 tokenizer skeleton. M17 compose skeleton. |
| Sun morning | M6 alignment, M8 scoring, M4 providers and simulator. |
| Sun afternoon | M2 and M10 UI with the review screen, M7 timing and pauses. |
| Sun evening | M11 reports, end-to-end flow for Hindi, English and Tamil, first clean-machine Docker test. |
| Mon morning | Add the other three packs (data only), M9 basic voice commands, fix bugs, second clean-machine test. |
| Mon midday | Record the demo video. |
| Mon afternoon | Write the deck as text, export the PDF, final clean-machine test, then submit by about 6 pm to keep a buffer. |

**Cut list if time runs short, in this order:** voice override (keep tap override), Bengali and Marathi packs, prosody labels (keep a simple pause count), dashboard, offline sync polish. Never cut the Docker boot, the simulator, or the three-language demo.

### 12.3 Demo script (three minutes)

| Time | Show |
| --- | --- |
| 0:00 to 0:20 | The problem: stopwatch, paper tally, four hours for a class. |
| 0:20 to 0:45 | Switch the app to Tamil, UI and passage both change. Teacher says the child's details. |
| 0:45 to 1:30 | The child reads. Words turn green, red and amber live. |
| 1:30 to 2:00 | Score card with WCPM, accuracy and the benchmark badge (labelled provisional). Tap a flagged word to show the evidence. |
| 2:00 to 2:20 | Voice override and live score update. |
| 2:20 to 2:40 | PDF report card and CSV export. |
| 2:40 to 3:00 | Quick switch through three more languages, then one sentence on offline mode and the no-key fallback. |

### 12.4 Pitch deck outline (real text, no text-in-images)

1. **Problem and solution:** who has the problem and how the product solves it.
2. **Who it is for and how many:** teachers, children, schools. Use official figures and cite them.
3. **What it depends on:** speech recognisers, models, fonts and hosting; what happens if they get costly or stop working (the ASR tiers, the local fallback, the manual-assist mode).
4. **Launch plan:** the first users and how you grow.
5. Supporting slides: architecture, evaluation results, language roadmap, privacy approach, team.

### 12.5 Finale plan (13 Dec, 24 hours)

Priorities in order: second and third language groups, local ASR tier with passage-constrained decoding, class dashboard, roster import and sync queue, then demo polish and a rehearsed five-minute pitch. Prepare the pack data and test fixtures for the extra languages before the day, so the 24 hours go to integration.

## 13. Roadmap, launch, risks and open items

### 13.1 Roadmap and exit criteria

| Phase | Deliverables | Exit criteria |
| --- | --- | --- |
| Prototype | Section 2, Tier P | Submitted and booting from a clean clone |
| Finale | Tier F | Demo works in 12 languages' data, local ASR profile runs |
| Pilot-ready | Forced alignment, TypeScript engine port, auth, PostgreSQL, consent flows, evaluation on consented child speech | Evaluation report published, security review passed, legal review done |
| State scale | All scheduled languages, dashboards, state templates, partnerships | Signed pilot with a state body, reviewed packs for each launched language |

### 13.2 Launch and growth

- **First users:** teachers reached through education NGOs that already run reading assessments, block resource centres, DIET teacher-training sessions and teacher WhatsApp groups.
- **Distribution:** a free progressive web app link, a short training video per language, and a one-page printable guide.
- **Funding and sustainability:** free for government schools. Support through grants, CSR partners and state licensing, to be confirmed with partners.
- **Trust:** publish the evaluation, the scoring formulas and the language-pack review status openly.

### 13.3 Risk register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Recogniser accuracy on children's speech is poor | Wrong scores | Passage-constrained matching, uncertain band, teacher override, local ASR tier, measure before claiming |
| No word timestamps in browser speech | Weak prosody | Label prosody approximate, use forced alignment in production |
| Noisy classrooms | Missed words | Noise warning, push-to-record, one child at a time, manual-assist mode |
| Language pack quality | Unfair marking | Native review, beta labels, equivalence sets from community input |
| Wrong benchmarks | Wrong status | Config with source and status, provisional badge, official-source fill |
| Indic PDF rendering bugs | Unusable reports | Shaping-capable renderer and golden-image tests |
| Privacy or legal non-compliance | Pilot blocked | Minimise data, consent flows, legal review, local ASR for real pilots |
| Model licence limits | Cannot ship commercially | Licence register, check before production |
| Mic blocked on plain HTTP | Demo fails | Use localhost or HTTPS, keep simulator one click away |
| Weak devices | Slow app | Performance budgets, lazy loading, tested on a low-end phone |
| Teacher adoption | No usage | Co-design with teachers, short training, measure time saved |
| Two days only | Incomplete prototype | Cut list in 12.2, data-only language additions |

### 13.4 Verify before you rely on it

- Official NIPUN Bharat benchmarks and assessment conventions (WCPM thresholds, accuracy cut-off, hesitation rule).
- Which language codes your target Chrome and Android versions support for browser speech recognition.
- Current DPDP Act rules and exemptions relevant to schools, with a lawyer.
- Licences for every model, dataset and font.
- Whether your PDF library shapes each script correctly.
- Number-word library coverage per language, or build your own lexicon.
- Papers and patents named in your Round 1 research PDF, and any statistics in the deck (children, schools, teachers).
- Export formats that state portals actually accept, from a real teacher or block office.

### 13.5 Glossary

- **NIPUN Bharat:** the national foundational literacy and numeracy mission under Samagra Shiksha.
- **FLN:** foundational literacy and numeracy.
- **ORF and WCPM:** oral reading fluency, and words correct per minute.
- **Miscue:** a deviation from the printed text while reading aloud (omission, substitution, insertion).
- **Self-correction:** the child fixes their own mistake, usually not counted as an error.
- **VAD:** voice activity detection.
- **CTC forced alignment:** matching known text to audio to get word timings and confidence.
- **PWA:** progressive web app, installable and offline-capable.
- **SCERT, DIET, BRC, CRC:** state, district, block and cluster education bodies.
- **UDISE+ and VSK:** government school data and monitoring systems.
- **DPDP:** India's Digital Personal Data Protection Act, 2023.
