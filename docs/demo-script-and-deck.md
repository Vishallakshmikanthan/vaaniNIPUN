# VaaniNIPUN v2 — 3-Minute Demo Script & Real-Text Pitch Deck

## Part A: 3-Minute Live Demo Video Script

- **0:00 – 0:25 | The Classroom Reality (`[S6:p7, S3:p28]`):** Indian primary teachers — often managing **multigrade classrooms** (Balvatika + Classes 1–3 together) — lose hours to manual stopwatch tallies, paper WCPM math, and compliance forms that give them zero help for tomorrow's lesson.
- **0:25 – 0:55 | Pan-India Multigrade Fast-Lane (`http://localhost:3000`, Zero API Keys):** Show the **18-language script deck** with honest **`L0`/`L1`/`L2`** readiness badges (including Wave-2 Assamese, Konkani, Maithili, Nepali, Bodo, Dogri + Community Tribal MLE template). Switch into **Multigrade Room**, toggle **Practice Reading Mode** briefly to show stress-free warm-up (`[S1:p136]`), then launch a **Class 3 Hindi** unseen 8–10 sentence passage (`Unseen ✓`).
- **0:55 – 1:45 | Reading → 4-Question Understanding → `<5ms` Teacher Override:** Run reading on the calm alabaster Child Sheet (zero red marks). Advance into **Stage 3: Understanding** (`[S1:p201]`) where the teacher taps `Understood ✓` on 3 of 4 questions (never auto-graded!). In **Stage 4: Observation Review**, tap an amber uncertain word, replay the `±150ms` local audio slice, override in `<5ms`, select **MoE SBA Level III** (`[S1:p137]`), and verify the honest **"National reference; language-specific SCERT/NCERT value pending [S1:p199]"** banner.
- **1:45 – 2:20 | Disaggregated HPC PDF, Parent PTM Slip & L0 Offline Language Switch:** Show the printable disaggregated **Reading Observation** (`AC-09`, zero single score) + 1-tap **WhatsApp Parent PTM Slip (`Abhibhavak Baithak` `[S3:p76]`)**. Then toggle **OFFLINE**, switch to **Assamese (`as-IN`, `L0`)** or **Tamil (`ta-IN`, `L1`)**, and tap words in **L0 Offline Running-Record Mode** (`✕ / ⇄ / ↺` + Last Word cutoff) to prove **every Indian language works on Day 1 without internet or ASR!**
- **2:20 – 3:00 | Blackboard Mini-Lesson, State SCERT Override & `k >= 10` Privacy:** Open **Roster & Drill** to show the auto-generated **10-Minute Next-Period Blackboard Mini-Lesson** and **ARP Random 3-Student Spot Check** (`[S3:pp46,51]`), show **State SCERT Circular Override**, switch to **BRP Block (`k >= 10`)**, and show the **Audio Data-Flow Disclosure** & verified SHA-256 audit chain.

---

## Part B: Pitch Deck Slides (Real Text — Ready for PDF Export)

### Slide 1 — Problem & Solution
- **The Field Problem:** Across India's ~250 million school children and 9.4 million teachers (`[S1:p50]`), NIPUN Bharat aims for universal Foundational Literacy by Grade 3 (`[S4:s7]`). Yet teacher shortages, multigrade classrooms (`[S3:p28]`), high pupil-teacher ratios, and heavy reporting duties (`[S6:pp6–7]`) make one-on-one oral reading assessments exhausting — causing teachers to revert to rote paper tallies.
- **Our Solution (VaaniNIPUN v2):** An offline-first, **ASR-optional** Reading Observation studio aligned to the published NIPUN Lakshya: Balvatika checklists (`[S1:p199]`), Class 1 sentences without WCPM pass/fail (`[S1:p200]`), Class 2 approximate 45–60 WCPM band (`[S1:p200]`), and Class 3 ≥ 60 WCPM + 3-of-4 teacher-marked comprehension (`[S1:p201]`), giving teachers immediate payback via **Next-Period Blackboard Drills** and **Parent PTM Slips**.

### Slide 2 — Users, Scale & How We Differ from Existing State Tools
- **Primary Users:** Primary & multigrade teachers, Headmasters, ARP/CRP/BRP mentors, and DIET/SCERT academic teams.
- **How We Differ from Existing State Tools (`[S3:pp49–56]`):**
  - *Gujarat VSK* reports AI-enabled ORF assessments by 50,000 teachers (`[S3:p56]`); *Tamil Nadu Palli Paarvai* provides offline bilingual classroom observation (`[S3:p51]`); *Haryana's FLN Stack* cut assessment time by ~50% across 8,600+ schools (`[S3:p50]`).
  - **VaaniNIPUN's Pan-India Angle:** One **open, data-only engine** for *every* Indian language (18 Scheduled + English packs live + Community Tribal MLE template `[S1:p264]`), **ASR-optional (`L0` tap mode works Day 1 offline)**, teacher-in-the-loop explainability (`<5ms` overrides), disaggregated HPC + PTM outputs, and open `reading_observation.v1` JSON ready for state/NDEAR ecosystems (`[S1:p249]`).

### Slide 3 — Technical Dependencies, Costs & Zero-Failure Fallbacks
- **Zero-Failure L0 Offline Tier (`₹0` cloud cost):** Tactile 3-state teacher tap running-record + isomorphic TypeScript `@vaani/orf-engine` (`<5ms`) + locally bundled Noto Sans fonts across all 12 Indic script families + Dexie IndexedDB outbox. Works with zero internet and zero API keys.
- **Speech Tiers & Privacy Controls:**
  - *Tier 0 Demo:* Browser Speech + `AudioWorklet` VAD (explicitly disclosed as browser-vendor cloud; never used in private school pilots).
  - *Tier 1 Pilot (Self-Hosted):* 16 kbps Opus (`~120 KB/min` on 2G) → local containerized Whisper/CTC forced aligner in `tmpfs` RAM with `AUDIO_RETENTION_DAYS=0` explicit buffer zero-wipe.
  - *Tier 2 Optional Cloud:* Sarvam AI / Bhashini behind strict timeouts & circuit-breakers (`key_not_set` on zero-key boot).
- **Fallback Guarantee:** If any cloud ASR fails, gets costly, or hits an unsupported tribal language, classrooms drop seamlessly to **L0 Offline Tap Mode** with zero downtime.

### Slide 4 — Honest Limits, Governance & Launch Plan
- **Honest Limits Stated Openly:**
  - Language-specific Indian ORF speed norms are still pending NCERT's national ORF study & State SCERT circulars (`[S1:p199, S1:p50]`) — every screen displays *"National reference; language-specific SCERT/NCERT value pending"* until a SCERT override circular is uploaded.
  - Current evaluation (`docs/evaluation-report.md`) verifies synthetic determinism only; real child-speech error rates (`L3`) require consented classroom pilots.
  - Privacy controls are designed for child data minimisation (`[S1:p249]`) with formal DPDP legal counsel review scheduled before pilot rollout; state CSV templates are clearly marked *Draft Mappings*.
- **Launch Plan:**
  - *Phase 1 (Weeks 1–8):* Partner with 3–5 DIET/NGO primary classrooms (including multigrade rooms); native educator sign-off on unseen passages; measure real child-speech WER/AER & teacher time-saved vs. paper; publish all metrics openly.
  - *Phase 2 (Months 3–6):* Co-design confirmed State SCERT ORF overrides (`L4`) & official state portal templates; expand Wave 3 (Sanskrit, Sindhi, Kashmiri, Manipuri, Santali) + Odisha-style community tribal MLE packs (`[S1:p264]`).
