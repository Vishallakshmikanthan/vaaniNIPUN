# VaaniNIPUN — 3-Minute Demo Script & Real-Text Pitch Deck (`M18`)

## Part A: 3-Minute Demo Video Script

- **0:00 – 0:20 | The Classroom Reality:** Show how primary teachers currently assess NIPUN Bharat Oral Reading Fluency manually — printed sheet, stopwatch, paper tally, mental WCPM math, and state portal re-entry (~6–8 min/child, >4 hours per class of 40).
- **0:20 – 0:45 | Independent Multilingual Setup:** Open VaaniNIPUN at `http://localhost:3000` (zero API keys). Switch Teacher UI language to Hindi (`हिन्दी`) or Tamil (`தமிழ்`) while picking a reading sleeve from the 12-language deck. Speak into the Floating Obsidian Voice Dock: *"कक्षा तीन सेक्शन B रोल नंबर उनचास आरव"*. Slots fill automatically.
- **0:45 – 1:25 | Calm Child Reading Sheet:** Open the distraction-free alabaster Child Reading sheet — monumental unclipped Indic script, gentle line guide, zero red error colours visible to the child. Run live reading (or 1-Click Classroom Simulator).
- **1:25 – 2:05 | Explainable Teacher Review & `<5ms` Voice Override:** Inspect the colour + icon word-chip map (`✓` Correct, `✕` Omitted, `⇄` Substituted, `↺` Self-Corrected, `?` Amber Uncertain) and WCPM optimistic/pessimistic range. Tap an amber word to inspect phonetic distance, GOP score, and replay the `±150ms` local Opus audio slice. Speak *"Forest sahi bola tha approve karo"* — chip flips green and WCPM updates in `<5ms`.
- **2:05 – 2:40 | Indic-Safe Report Card & State Register CSV:** Click **Teacher Verify**, print/save the HarfBuzz-accurate A4 Screening Report Card (with formulas, provisional citation, and version stamps), and export a `UDISE+` / `NIPUN Lakshya` register-ready CSV.
- **2:40 – 3:00 | Offline Outbox, Akshara Heatmap & DPDP Privacy:** Toggle **OFFLINE** in the header to show queued IndexedDB sync, view the Teacher Akshara Bottleneck Heatmap & `k >= 10` anonymized Block view, and show the verified SHA-256 hash-chained DPDP audit trail.

---

## Part B: Pitch Deck Slides (Real Text — Copy/Export Ready)

### Slide 1 — Problem & Solution
- **Who faces the problem:** Government and low-fee primary school teachers (Grades 1–5) conducting foundational literacy (FLN) oral reading assessments under NIPUN Bharat (Samagra Shiksha).
- **Why manual assessment bottlenecks instruction:** Assessing 40 students one-by-one with a stopwatch, paper miscue tallies, manual WCPM calculation, and register transcription takes hours of teaching time and yields no phoneme/akshara-level diagnostic feedback.
- **How VaaniNIPUN solves it:** Because the target passage is known in advance, VaaniNIPUN turns open-ended speech recognition into **passage-constrained sequence alignment** — delivering colour + icon miscue maps, prosody cadence, `<5ms` offline teacher tap/voice overrides, Indic-safe PDF report cards, and register-ready CSV exports across 12 Indian languages.

### Slide 2 — Who It Serves & Scale Context
- **Primary users:** Primary school teachers (Grades 1–5), Headmasters, Cluster/Block Resource Persons (CRPs/BRPs), and DIET/SCERT curriculum teams.
- **Scale context:** India's UDISE+ 2023–24 report (Ministry of Education) records **14.72 lakh schools**, **98 lakh+ teachers**, and **~12+ crore primary/upper-primary learners** across diverse mother-tongue media mandated by NEP 2020.
- **Instructional loop:** Beyond screening, VaaniNIPUN aggregates class miscues into an **Akshara & Conjunct Bottleneck Heatmap** so teachers know exactly which matras and sight words to teach in the very next period.

### Slide 3 — Technical Dependencies & Zero-Failure Fallbacks
- **Speech & Audio Tiers:**
  - *Tier 0 (Zero-Key Prototype):* Browser Speech + `AudioWorklet` VAD + Simulator.
  - *Tier 1 (Self-Hosted Pilot):* 16 kbps Opus (`~120 KB/min` on 2G) $\rightarrow$ Dual-Pass CTC Forced Alignment (`MMS-300M` / `IndicWav2Vec2`) + `faster-whisper` in zero-retention `tmpfs` RAM (`<₹0.08` compute/reading).
  - *Tier 2 (Optional Cloud):* Sarvam AI / Bhashini behind strict circuit-breaker caps.
  - *Zero-AI / Offline Fallback:* **Live Teacher Tap Running-Record** + isomorphic `@vaani/orf-engine` in the browser (`<5ms`) works 100% offline with zero cloud cost and zero AI bias.
- **Complex-Script Rendering & Fonts:** Locally bundled `Noto Sans` `.woff2` scripts + Chromium Skia/HarfBuzz (`@media print`) and server WeasyPrint/Pango guarantee unbroken Indic conjuncts and RTL Urdu offline and online.

### Slide 4 — Pilot Launch, Governance & Trust
- **Phase-1 Pilot (Weeks 1–8):** Partner with 3–5 classrooms via FLN NGOs and DIET teacher-training cohorts; run side-by-side validation against dual human annotators and publish WER/AER, Bland-Altman agreement limits, and Cohen's $\kappa$ openly.
- **Linguistic Governance:** Every language pack carries educator sign-off logs and mandatory official benchmark source citations (badged `Provisional` until SCERT-confirmed).
- **DPDP 2023 Privacy by Design:** Pseudonymous student IDs (no Aadhaar, no DOB), `AUDIO_RETENTION_DAYS=0` default, PostgreSQL `ltree` school isolation, `k >= 10` block k-anonymity, and 1-click guardian consent withdrawal & cascading purge.
