# VaaniNIPUN: NIPUN Alignment Audit and Next-Phase Implementation Plan

Prepared 29 Nov 2026 for the Scaler x Wispr Flow "Build for Bharat" Round 2 (build submission closes Mon 30 Nov 2026, 11:59 pm; Round 2 results and finale shortlist 2 Dec; finale 13 Dec).
Audited: `vaaniNIPUN-main.zip` against the NIPUN Bharat documents uploaded with it.
Suggested location in the repo: `docs/nipun_reference/NIPUN_ALIGNMENT_AND_NEXT_PHASE_PLAN.md`, next to `lakshya.reference.json`.

---

## 0. How AI agents must use this document

1. **Cite or do not state.** Any number, threshold, grade rule or legal statement you write into code, JSON, UI text, a report or a deck must carry a source reference such as `[S1:p200]` (source ID and PDF page). If no source in section 1 supports it, write it as an *assumption* and add it to section 9.
2. **Authority order:** tier A (official Ministry documents, S1, S2, S4) beats tier B (S3 state-reported practices, S6 academic article) beats tier C (S7 vendor blog). Our own earlier planning documents and the Round 1 idea PDFs are **not evidence**.
3. **Never invent a source, circular, date or document title.** The current repo does this (finding G-02). Do not repeat it.
4. **Benchmarks are configuration, never code.** Changes need a `source_refs` entry and a human approver.
5. **Read `lakshya.reference.json` first.** It is the machine-readable version of section 2.
6. **Do not claim integration with government systems.** No provided document gives a write API or an import template for UDISE+, VSK, SARAL, TN EMIS or NIPUN Lakshya student reading records.
7. **Screening aid, teacher decides.** Assessment at this stage is meant to be stress-free and observation-based [S1:p24, S1:p136]. Never rank children or show per-child status to anyone but the teacher.
8. **When sources conflict, record the conflict** in the data (field `source_conflicts`) and in section 9. Do not silently pick one.

Page convention: for S1 and S3, printed page number = PDF page minus 2 (checked at several pages). All `p` numbers below are **PDF pages**.

---

## 1. Source register

| ID | File | What it is | Tier | Notes |
|---|---|---|---|---|
| S1 | `825047249-nipun-bharat-eng-1.pdf` (332 pp) | NIPUN BHARAT Guidelines for Implementation, Ministry of Education, 2021 | A | Text layer. Metadata in `KS29BVI6.ris` (Govt. of India, 2021, `education.gov.in` URL). Primary source. |
| S2 | `NIPUNBharat_web.pdf` (33 pp) | Ministry of Education NIPUN Bharat booklet | A | Image-only, read by OCR. Lakshya on pp.12-13, stress-free assessment p.15, Holistic Progress Cards p.16, home languages p.5. |
| S3 | `NIPUN_Bharat_Mission_Compedium.pdf` (82 pp) | Best Practices Compendium (state practices) | A for programme facts, B for state-reported results | Gujarat VSK p.56, Tamil Nadu Palli Paarvai p.51, Telangana p.54. |
| S4 | `doc20217531.pdf` (25 slides) | Ministry FLN slide deck | A | Slide 5 fluency, slide 7 vision, slide 8 objectives, slide 11 Lakshya, slide 12 assessment, slide 23 monitoring. |
| S5 | `2024060288.pdf` | Short school-level summary note | B- | Do not use as a primary citation. |
| S6 | `Primary_Education_and_NIPUN_Bharat_Scheme_Strength.pdf` | IJVRA 2026 academic article | B | Secondary. Useful for challenges (teacher workload, reporting burden). |
| S7 | `nipun-bharat-goals-implementation-impact.pdf` | iDream Education vendor blog | C | Marketing. Do not cite for rules. |
| S8 | `KS29BVI6.ris` | Citation metadata for S1 | - | Use for the bibliography entry. |
| S9 | `vaaniNIPUN-main.zip` | Our repo (audit target) | - | Section 3. |
| S10 | Round 1 idea PDFs and hackathon screenshots | Earlier AI-generated idea documents and the build rules | - | Contains unverified claims. Only the build rules are authoritative. |

---

## 2. Evidence ledger (facts you may rely on)

| ID | Fact (paraphrased; numbers exact) | Source | What it means for VaaniNIPUN |
|---|---|---|---|
| F-01 | Class 1: reads small sentences of at least 4-5 simple words in an age-appropriate unknown text. **No words-per-minute target.** | S1:p200, S4:s11 | Class 1 needs a sentence-reading mode, not a WCPM pass/fail. |
| F-02 | Class 2: reads unknown text of 8-10 sentences with simple words at appropriate speed, **approximately 45 to 60 wpm correctly**, with comprehension and clarity. | S1:p200, S2:p12-13, S4:s11 | Class 2 target is a band, described as approximate. |
| F-03 | Class 3: reads **at least 60 wpm correctly and with comprehension, depending on the language**, with correct pronunciation, from an unknown text. | S1:p201, S2:p12-13 | Class 3 floor is 60, and it is explicitly language-dependent. |
| F-04 | Class 3: answers **at least 3 out of 4 questions** on an unknown story or paragraph of 8-10 sentences. | S1:p201 | Fluency alone is not the Class 3 target. A 4-question comprehension step is required. |
| F-05 | Targets are for *unknown* (unseen) text. | S1:p200, S1:p201 | Passage bank and rotation are needed. One fixed passage per grade cannot satisfy this. |
| F-06 | NCERT will run an ORF study for Indian languages and the Lakshyas will be updated afterwards. States work with SCERT on state-specific ORF targets. | S1:p199, S1:p188, S1:p25 | Language-specific values do not exist yet nationally. Benchmarks must be overridable by state and clearly marked as national reference. |
| F-07 | 45-60 wpm is needed to understand a passage. Languages with complex spelling (English, Portuguese, Tamil, Urdu named) take longer to learn. | S1:p50 | Do not apply one number to all languages as if proven. Show language caveats. |
| F-08 | Fluency = accuracy, speed (automaticity), expression (prosody), comprehension. Many children read aksharas one by one. | S1:p75, S4:s5 | Report all four dimensions, not only speed. Prosody and comprehension are part of the definition. |
| F-09 | Comprehension is an integral part of oral reading fluency. A child should decode a sentence in about 12 seconds to comprehend it. | S1:p73, S1:p75 | Supports adding the comprehension step. |
| F-10 | Self-correction (re-reading and correcting one's own pronunciation) is a recognised reading strategy. | S1:p73 | Keeps the engine rule that self-corrections are not errors. |
| F-11 | Foundational-stage school-based assessment (SBA) should be **stress-free and largely qualitative observation**. | S1:p24, S1:p136, S2:p15, S4:s12 | UI wording, no ranking, practice mode, teacher-only results. |
| F-12 | In SBA the teacher has autonomy and is the primary facilitator. | S1:p136 | Teacher override always final. |
| F-13 | Holistic Progress Card (HPC): disaggregated (not a single score), 360-degree, multidimensional, local language, filled at least 2-3 times a year; CBSE/NCERT/SCERT design it. | S1:p24, S1:p205, S1:p250, S2:p16 | VaaniNIPUN should produce an HPC-feeding *reading observation*, not a standalone grade. |
| F-14 | Child-wise data should be aggregated to school, block, district, state and national dashboards; data capture should be digital with automated upload in a standard format. | S1:p249, S1:p250 | Supports open, versioned schemas and aggregate dashboards. |
| F-15 | NDEAR is expected to set standards for data protection, children's data privacy, data sharing and interoperable registries. | S1:p249 | Our privacy design should follow open standards. The DPDP Act text is **not** in the provided documents. |
| F-16 | Teaching and learning is preferably in the mother tongue; multilingualism is a classroom resource. | S1:p164, S1:p41, S1:p63, S2:p5, S4:s8 | Supports every-language coverage and home-language UI. |
| F-17 | Odisha's mother-tongue based programme: 70,000 children, 1,500 schools, 21 tribal languages (from 2005). | S1:p264 | Tribal-language roadmap is grounded in an existing programme. |
| F-18 | Assessment should support early identification of learning gaps, including children with special needs, with referral to specialists. | S1:p24, S4:s12 | Manual-assist mode and referral notes, non-diagnostic. |
| F-19 | Gujarat reports AI-enabled ORF assessments by 50,000 teachers. Tamil Nadu's Palli Paarvai is an offline, bilingual observation app with EMIS integration. | S3:p56, S3:p51 | Existing state tools exist. Our pitch must say how we differ (section 8). |
| F-20 | Teacher shortages, excessive non-teaching duties and over-emphasis on reporting are named challenges. | S6:p7 | Design goal: reduce teacher time per child, add no extra reporting burden. |
| F-21 | Vision: every child attains the desired competencies by the end of Grade 3, and not later than Grade 5. | S4:s7 | Grades 1-3 are the NIPUN core. Grades 4-5 are catch-up, not Lakshya. |
| F-22 | SBA and large-scale surveys (NAS, SAS) are different things. | S1:p24, S1:p204 | We are an SBA aid. We must not present results as NAS-style system data. |

---

## 3. Audit of the repo against the evidence

Severity: **Critical** = wrong or unsupported claims that can disqualify or mislead. **High** = misses a stated NIPUN requirement. **Medium** = quality or posture. Method: read the README, scoring doc, scorer, benchmark and passage files for all 12 packs, export configs, ADR-003 and the evaluation report. I did **not** run the test suite (dependencies could not be installed in my sandbox), so I make no claim about pass or fail.

| ID | Finding | Evidence | Sev. | Where |
|---|---|---|---|---|
| G-01 | **Benchmark numbers do not match the Lakshya.** Repo uses WCPM minimums of 20 (Class 1), 35 (2), 45 (3), 60 (4), 75 (5). Official: Class 1 none; Class 2 about 45-60; Class 3 at least 60. | F-01, F-02, F-03 | Critical | `packs/*/benchmarks.json`, `scorer.py::_select_benchmark`, TS engine |
| G-02 | **Unsupported source citation.** Every row cites "NIPUN Bharat FLN Assessment Guidelines (MoE / NCERT Reference Framework)" dated 2022-07-05. No such document is in the provided set, and the numbers are not in S1. | Section 1 | Critical | `packs/*/benchmarks.json` (`source`, `source_date`) |
| G-03 | **Accuracy cut-off (90% / 93%) decides status.** I searched S1 for an accuracy percentage and found none. | `not_found_in_provided_documents` | High | benchmark rows, `scorer.py` |
| G-04 | **One benchmark table for all languages.** Across 12 languages there are only 2 distinct tables. The Guidelines say speed depends on language and language-specific values are still pending. | F-03, F-06, F-07 | High | `packs/*/benchmarks.json` |
| G-05 | **Grades 4 and 5 carry benchmarks.** NIPUN Lakshya ends at Class 3. | F-21 | Medium | benchmark rows |
| G-06 | **No comprehension step.** Passages carry a single `comprehension_prompt` string (checked in `hi-IN`). Class 3 needs 4 questions and 3 correct. | F-04, F-09 | High | passage schema, UI, scorer |
| G-07 | **Passages too short and too few.** Passages are 20-56 words and 3-6 sentences; Class 2/3 target text is 8-10 sentences. Only 1-3 passages per language. Class 3 passages are missing in 6 of 12 languages (kn, ml, gu, or, pa, ur have Class 2 only). "Unknown text" cannot be met. | F-02, F-04, F-05 | High | `packs/*/passages.json` |
| G-08 | **Status wording and posture.** Per-child badges such as `provisional_met` / `not_yet` need care against stress-free, qualitative, disaggregated assessment. | F-11, F-12, F-13 | Medium | scorer status, UI badges, report |
| G-09 | **Export templates imply official formats.** `nipun_lakshya.yaml` is titled "NIPUN Bharat Lakshya Classroom Screening Sheet ... register-ready"; `udise_plus`, `maharashtra_saral`, `tamilnadu_emis` imply state formats. No provided document defines these. | `not_found_in_provided_documents` | High | `configs/exports/*.yaml`, README MOD-09 |
| G-10 | **Evaluation report reads like accuracy evidence.** Kappa 1.0 and F1 1.0 come from scripted synthetic fixtures. The report has an honesty note, but the numbers can be quoted out of context. | Report text | Medium | `docs/evaluation-report.md`, deck |
| G-11 | **Legal wording is stronger than the evidence.** README and ADR-003 say "DPDP 2023 zero-retention" and "compliant" style claims. The DPDP text is not in the provided set. | F-15 | Medium | README, ADR-003, privacy view |
| G-12 | **Grade 1 is treated like an ORF grade.** Same WCPM logic as other grades. | F-01 | High | engine, UI |
| G-13 | **Language readiness is not visible.** All packs are `beta`, self-reviewed. The UI should say what level each language has reached. | Manifest files | Medium | `PacksAndGovernanceView.tsx` |
| G-14 | **Unverified ASR language codes** (`mms`, `sarvam`, `bhashini`) in manifests. | Manifest files | Medium | `packs/*/manifest.json` |

---

## 4. Alignment contract (testable)

"Aligned with NIPUN" is defined here as passing all of the following. Each is an automated test or a reviewable artifact.

| ID | Rule | Test idea | Source |
|---|---|---|---|
| AC-01 | Every benchmark row has `source_refs` pointing to S1, S2, S4 or a state SCERT document that is stored in `docs/nipun_reference/sources/`. | JSON-schema validation in CI fails on empty or unknown refs. | Section 0 |
| AC-02 | Class 1 has no WCPM threshold and no WCPM status. | Unit test: score at Class 1 returns `mode = sentence_reading`. | F-01 |
| AC-03 | Class 2 status uses a band, lower bound 45, upper 60, labelled approximate. | Golden tests at 44, 45, 60, 61 wpm. | F-02 |
| AC-04 | Class 3 reading status needs both WCPM at least 60 and comprehension at least 3 of 4; otherwise status is `incomplete` or `below`. | Golden tests for all combinations. | F-03, F-04 |
| AC-05 | No accuracy percentage affects the NIPUN status. Accuracy is displayed as an observation. | Unit test: change accuracy only, status unchanged. | G-03 |
| AC-06 | Grades 4 and 5 show observation only, labelled "not part of NIPUN Lakshya". | Unit test. | F-21 |
| AC-07 | Benchmarks are resolved per (language, grade, state). A language with no confirmed value shows "national reference, language-specific value pending". | UI test and data test. | F-06, F-07 |
| AC-08 | Passages for scored assessments are tagged `unknown_text_eligible`, have 8-10 sentences for Class 2/3, and a student is not given a passage they have already read. | Unit test on the selector. | F-02, F-05 |
| AC-09 | Reports are disaggregated: fluency (speed), accuracy, prosody, comprehension, and teacher notes. No single combined score. | Snapshot test of the PDF text. | F-08, F-13 |
| AC-10 | Result screens and exports are teacher-only. Aggregates enforce minimum group size. | Existing RLS tests plus new tests. | F-11, F-14 |
| AC-11 | Every user-facing legal or government-integration claim is either absent or marked "pending verification". | Grep test for banned phrases (list in WP-04). | F-15 |
| AC-12 | Every language shows a readiness level L0-L4 (section 5.6). | UI test. | F-16 |

---

## 5. Target design (what to build)

### 5.1 Benchmark model v2

Replace the current rows with this shape. Values below come from `lakshya.reference.json`; do not edit without a source.

```json
{
  "lang": "hi-IN",
  "grade": 3,
  "state": "NATIONAL_REFERENCE",
  "mode": "orf_min_plus_comprehension",
  "wcpm_min": 60,
  "wcpm_band": null,
  "comprehension": { "asked": 4, "min_correct": 3 },
  "language_specific_value": "pending",
  "status": "national_reference",
  "source_refs": [
    { "source": "S1", "pdf_page": 201 },
    { "source": "S1", "pdf_page": 199 }
  ],
  "source_conflicts": [],
  "approved_by": null
}
```

- Class 2 row: `"mode": "orf_band"`, `"wcpm_band": {"lower": 45, "upper": 60, "approximate": true}`, `source_refs` to S1 p200 and S2 pp12-13, and `source_conflicts` noting the 30-35 wpm story at S1 p16.
- Class 1 row: `"mode": "sentence_reading"`, no WCPM fields, `"checklist": "reads a sentence of at least 4-5 simple words in an unknown text"`.
- Grades 4-5: `"mode": "observation_only"`, `"scope": "outside_nipun_lakshya"`.
- State override: loaded from a file uploaded by an admin with a mandatory citation of the SCERT circular and an approver. Until then the national reference is shown with the pending label.

**Status vocabulary (teacher-only, non-judgmental):** `within_reference`, `below_reference`, `above_reference`, `incomplete` (for example comprehension not done), `observation_only`. Always append "national reference; language-specific value pending" until confirmed.

### 5.2 Assessment modes by stage

| Stage | Mode | What the app does | Source |
|---|---|---|---|
| Balvatika | `letter_sound_word_checklist` | Teacher-marked checklist: letters and sounds, simple 2-3 akshara words. No speed score. Phase 1 optional. | F-01 context, S1:p199 |
| Class 1 | `sentence_reading` | Child reads 1-3 short sentences; app records and aligns; teacher confirms "reads sentences of 4-5 simple words". No WCPM status. | F-01 |
| Class 2 | `orf_band` | Timed read of an 8-10 sentence unknown passage; WCPM against the 45-60 band; short comprehension check recorded as an observation. | F-02 |
| Class 3 | `orf_min_plus_comprehension` | Timed read of an 8-10 sentence unknown passage; WCPM against 60; 4 questions, at least 3 correct. | F-03, F-04 |
| Class 4-5 | `observation_only` | Catch-up observation, no Lakshya label. | F-21 |

The timed window (the code uses 60 s) is **not specified** in the provided documents. Keep it configurable and label it an assumption (section 9).

### 5.3 Comprehension step

- New screen "Understanding" after reading. 4 questions for Class 3, 2-3 for Class 2 (the number for Class 2 is not specified; teacher-judged observation).
- Answer capture: child answers aloud; app shows the transcript as a *suggestion*; **the teacher taps correct or not yet** (teacher autonomy, F-12). Do not auto-grade.
- Question types in the passage schema: `literal`, `vocabulary`, `inference`. Include `expected_answers` (list of acceptable short answers in the language) for suggestion matching only.
- Result: `comprehension: { asked, correct }` stored in the assessment record, shown in the report as its own row.

### 5.4 Passage bank and "unknown text"

- Schema additions: `sentences` (8-10 for Class 2/3), `questions[]`, `unknown_text_eligible` (true only if not from the school's textbook), `review_status` (`draft_unreviewed`, `educator_reviewed`), `reading_level_metrics` (words, aksharas, conjunct ratio).
- Targets: finale **at least 6 passages per Class 2 and Class 3 per language** for the 12 existing languages; phase 1 **at least 12**.
- Selector: never repeat a passage for the same student; stored only on the teacher's device (no cross-student tracking).
- Authoring rule: original text written with educators. AI-drafted passages are `draft_unreviewed` until a native-speaker educator signs off. Do not copy textbook text.

### 5.5 Reporting and HPC posture

- **Name:** "Reading Observation" (report) rather than "test result".
- **Disaggregated rows:** speed (WCPM and aksharas per minute), accuracy (observation), prosody (approximate label), comprehension (x of 4), teacher notes, oral language remark (free text).
- **No single score. No ranking.** Class dashboards show distributions, not named lists, except to the teacher.
- **Cadence prompt:** suggest assessments around the HPC rhythm (2-3 times a year, F-13), plus an unscored **Practice reading** mode so a child can try without pressure (F-11).
- **Export:** `reading_observation.v1.json` and a CSV that a teacher can use when filling the HPC or a state portal. Name it as a draft mapping (section 5.9).

### 5.6 Multilingual specification (every language in India)

**Design principle: ASR-optional.** Every language works from day one at the lowest level, because the teacher can mark errors by tap while the app runs the timer, passage display and WCPM. Speech recognition then raises the level where it works well.

| Level | Meaning | Requirements |
|---|---|---|
| L0 Manual | Works with no speech recognition | Script renders correctly, passages loaded, teacher taps errors, timer and WCPM computed |
| L1 Localised | Teacher UI in the language | UI strings reviewed by a native speaker |
| L2 Assisted | Speech suggestions on | Normalization and G2P equivalences reviewed; a recogniser tested on read speech; amber uncertain band on |
| L3 Evaluated | Measured on child speech | Consented child recordings, published error rates per group |
| L4 Confirmed | Benchmark confirmed | State SCERT or NCERT value stored with citation |

The UI shows the level on the language selector and on every report (AC-12).

**Language wave plan** (22 scheduled languages plus English; the repo already has 12 packs, 11 of them scheduled languages):

| Wave | Languages | Notes |
|---|---|---|
| Existing | Hindi, English (India), Tamil, Telugu, Bengali, Marathi, Kannada, Malayalam, Gujarati, Punjabi, Odia, Urdu | Currently `beta`, self-reviewed (all L0-L1 at best). Missing Class 3 passages in 6. |
| Wave 2 (finale) | Assamese, Konkani, Maithili, Nepali, Bodo, Dogri | Scripts mostly reuse Bengali-Assamese or Devanagari support. Start at L0. |
| Wave 3 (phase 1) | Sanskrit, Sindhi, Kashmiri, Manipuri (Meitei), Santali | New scripts or script choices; start at L0 and confirm the script a state actually uses. |
| Tribal and community languages | Start with languages in existing mother-tongue programmes (for example Odisha's 21, S1:p264) | Community-authored packs; L0 by design. |

**Per-language profile (new `profile.json` in each pack):** script, direction, orthographic complexity note (S1:p50 names Tamil and Urdu), whether positional voicing applies, akshara-counting rule, ASR options tested with dates, font files, native reviewer and date, benchmark status.

**Rules:**
- Do not compare WCPM across languages. Keep `aksharas_per_min` as a secondary metric (already in the repo).
- Benchmarks are per language and state; if a language-specific value is pending, say so (F-06).
- UI language and reading language are chosen independently (already in the repo).
- Verify every ASR language code before listing it (G-14). Remove any code you cannot test.

### 5.7 Speech and engine

Keep the current engine design (isomorphic TS and Python, semi-global alignment, uncertain band, teacher override). Changes in this phase:
- Add `mode` handling (section 5.2) to the contracts and both engines, with shared golden fixtures.
- Add the comprehension result to contracts.
- Keep prosody labelled approximate until word timestamps come from forced alignment.
- Production path: passage-constrained decoding and CTC forced alignment, with a licence check for every model before any commercial use.

### 5.8 Privacy and legal position

- Evidence available: NDEAR is expected to set children's data privacy standards (F-15). The DPDP Act text is not in the provided set.
- Keep the technical controls from ADR-003 (zero audio retention by default, row-level isolation, consent log, hash-chained audit, k-anonymity).
- **Change the wording:** "designed for data minimisation, legal review pending" instead of "DPDP compliant". Remove the word "compliant" until a lawyer approves.
- Add a data-flow diagram that states plainly: browser speech recognition may send audio to the browser vendor. It is not private. Real child pilots use the local ASR tier or a contracted provider.
- Add a consent and notice text per language, reviewed by a native speaker (phase 1).

### 5.9 Interoperability and exports

- Publish an open, versioned schema: `reading_observation.v1` (JSON Schema plus OpenAPI), in line with F-14 (standard format, interoperable).
- Rename export templates to "VaaniNIPUN reading observation export (draft mapping)". Keep state templates only as "community draft, needs confirmation from the state" until a state sends its real template.
- Tag every export with engine, pack and benchmark versions.

---

## 6. Work packages

Priority: **P0** = before submission (Mon 30 Nov, 11:59 pm). **P1** = finale (13 Dec). **P2** = pilot (phase 1). Hours are rough, for one person.

### P0: truth and alignment (do these first)

**WP-00 Evidence pack (1 h, P0).** Add `docs/nipun_reference/` with this plan, `lakshya.reference.json`, and a `sources/` folder holding the S1, S2, S4 PDFs (check licensing; if not redistributable, store the bibliography entry from `KS29BVI6.ris` instead). Add a CI check that every `source_refs` ID exists (AC-01).

**WP-01 Replace the benchmarks (3 h, P0).**
- Files: `packs/*/benchmarks.json`, `packs/schema.json`, `packages/engine/vaani_engine/{contracts.py,scorer.py,validate_packs.py}`, `packages/orf-engine/src/index.ts`, `packages/contracts/{src,schemas}`, `apps/web/src/components/*` (status badges), `apps/api/services/reports.py`, `configs/exports/*.yaml`, `eval/run.py`.
- Tasks: implement section 5.1; delete `accuracy_min` from status logic (keep the metric); remove all `source` strings and dates that are not in section 1; add `mode`; Class 1 returns sentence-reading mode; Grades 4-5 observation only; update both engines and shared golden fixtures.
- Done when: AC-01 to AC-07 pass; `grep -r "2022-07-05" packs/` returns nothing.

**WP-02 Comprehension step (4 h, P0).**
- Files: passage schema, contracts, `AssessmentStudioView.tsx`, `scorer.py`, `orf-engine`, reports.
- Tasks: section 5.3. Class 3 questions: 4 per passage. Teacher marks each. Status logic per AC-04.
- Done when: AC-04 passes and the demo shows the step in at least 3 languages.

**WP-03 Passage bank for the demo languages (4 h, P0; native review continues in P1).**
- Tasks: for Hindi, English, Tamil, Telugu, Bengali, Marathi write at least 3 passages each for Class 2 and Class 3 (8-10 sentences, simple words) with 4 questions each; mark `draft_unreviewed`; add selector with no-repeat rule. For the other six languages add at least one Class 3 passage so no language lacks it.
- Done when: AC-08 passes; validator reports sentence counts; every passage lists `review_status`.
- Note: native-speaker review is the long pole. Send passages to reviewers tonight.

**WP-04 Claims and copy audit (1.5 h, P0).**
- Banned phrases until verified: "register-ready", "NIPUN Lakshya Classroom Screening Sheet", "DPDP compliant", "compliant", "integrates with UDISE+/VSK/SARAL/EMIS", "100% aligned", and any accuracy figure from the synthetic report.
- Replace with: "draft mapping", "designed for data minimisation, legal review pending", "aligned to the published Lakshya (national reference)".
- Files: `README.md`, `docs/demo-script-and-deck.md`, `docs/evaluation-report.md` (rename to "Synthetic determinism check"), `PrivacyAndAuditView.tsx`, `configs/exports/*.yaml`, deck.
- Done when: AC-11 passes (CI grep for banned phrases).

**WP-05 Posture and wording (2 h, P0).**
- Tasks: rename "result" to "reading observation"; status words per section 5.1; add the "national reference, language-specific value pending" line; add unscored Practice reading mode (simple toggle that skips scoring); report becomes disaggregated (AC-09).
- Done when: AC-09 and AC-10 pass.

**WP-06 Submission hygiene (2 h, P0).**
- Fresh-machine run of `docker compose up --build` with no `.env`, check `http://localhost:3000` shows the app, `.env.example` present, public repo, own-code line count, 3-minute demo video, pitch deck PDF with real text covering the four required points (problem and solution; users and numbers; dependencies and fallbacks; launch plan). One submission only.
- Done when: all items in section 8 are ticked.

### P1: finale (13 Dec)

**WP-07 Language readiness framework (5 h).** Section 5.6: levels L0-L4, `profile.json`, UI badges, manual-assist (tap-to-mark) mode for any language with no tested recogniser.

**WP-08 Language wave 2 (8 h plus review time).** Assamese, Konkani, Maithili, Nepali, Bodo, Dogri at L0 with 3 reviewed passages each; fonts; UI strings.

**WP-09 State override workflow (4 h).** Admin upload of a SCERT circular with citation, approver, effective date; audit entry; UI label changes from "national reference" to "state value".

**WP-10 HPC and export schema (5 h).** `reading_observation.v1` JSON Schema and OpenAPI; export rename; cadence prompts; longitudinal view per child (teacher-only).

**WP-11 ASR upgrade path (8 h).** Passage-constrained decoding in a local container profile; verification matrix of recogniser per language with test dates; licence register.

**WP-12 Inclusion and workload (4 h).** Manual-assist for children with speech differences; referral note wording ("consider referral", non-diagnostic, S1:p24); measure teacher time per child against the manual baseline (F-20).

**WP-13 Deck and demo rewrite (3 h).** Section 8.

### P2: pilot (phase 1)

**WP-14 Pilot protocol.** Consent, ethics review, counsel review of DPDP duties, data collection plan, two-annotator labelling, metrics per language and per group (gender, age band, accent region), published results including failures.
**WP-15 Language governance.** Native-review board, change control for benchmarks and packs, versioned releases, deprecation policy.
**WP-16 Security hardening.** Threat model, penetration test, dependency scanning, backup and restore drills (from the existing plan).
**WP-17 Partnerships.** SCERT, DIET and block offices for state values and real templates; NGOs for teacher reach. Ask each state for its ORF target, its HPC template and its data-entry format, and store them with citations.

---

## 7. Schedule

| When | Work |
|---|---|
| Sun 29 Nov (tonight) | WP-00, WP-01 started, WP-04, send passages to native reviewers. |
| Mon 30 Nov morning | WP-01 finished, WP-02, WP-03 (demo languages), WP-05. |
| Mon 30 Nov afternoon | WP-06: clean-machine boot, record demo, export deck PDF. **Submit by about 6 pm.** |
| 2 Dec | Round 2 results and finale shortlist (from the hackathon timeline). |
| 3-12 Dec | WP-07 to WP-13, rehearse. |
| 13 Dec | Finale on campus (24-hour build): integrate, demo, pitch. |

Cut order if time runs short: Practice mode, Class 1 sentence mode polish, extra languages' passages. **Never cut** WP-01, WP-02, WP-04: they fix wrong or unsupported claims.

---

## 8. Hackathon requirement mapping, deck and demo changes

Requirements (from the build rules screenshot): public GitHub repo; `docker-compose.yml` serving your actual app on a mapped port; main screen loads with no secret keys (a feature needing one shows "key not set"); `.env.example` with placeholders and app starts without `.env`; about 300 lines or more of your own code written during the hackathon; demo video 3 minutes or less on YouTube; pitch deck PDF with text covering problem and solution, users and numbers, dependencies and what happens if they fail or get costly, and launch plan; live link optional; one submission only.

Checklist:
- [ ] Clean-machine `docker compose up --build` works with no `.env`.
- [ ] Commit history shows the work inside the hackathon window.
- [ ] Deck text, not images, covers all four points.
- [ ] Deck states the **national reference** wording and the pending language-specific values.
- [ ] No banned phrase from WP-04 anywhere.

**Deck changes**
- Replace "benchmark met" language with "reads against the published Lakshya (Class 2 about 45-60 wpm, Class 3 at least 60 wpm with 3 of 4 comprehension answers) [S1]".
- Add one slide on *how we differ from existing state tools*: Gujarat reports ORF assessments by 50,000 teachers [S3:p56]; Tamil Nadu has an offline bilingual observation app [S3:p51]. Our angle: one open engine for every language, ASR-optional so every language works from day one, teacher-in-the-loop, offline, exportable to HPC and state systems.
- Add one slide on honest limits: language-specific values pending [S1:p199]; child speech not yet measured; benchmarks overridable by state.
- Users and numbers: use figures from S1 (for example the Guidelines' context numbers around S1:p50) with a citation, or leave them out.

**Demo changes** (3 minutes): show a Class 3 flow in two languages: read, comprehension 3 of 4, observation report with "national reference; language-specific value pending", then switch a language to show its readiness level (L0 manual-assist for a language without ASR).

---

## 9. Open questions that need a human

1. **Class 2 speed:** the Executive Summary story says about 30-35 wpm (S1:p16) but the Lakshya table says about 45-60 (S1:p200). The plan defaults to the table. Ask a state SCERT or mentor which is operative.
2. **Timed window:** no document specifies a 60-second protocol. Ask a DIET or an experienced assessor, then set it in config.
3. **Accuracy threshold:** none found in S1. Ask whether any state uses one; if so, add it as a state override with the circular.
4. **Class 2 comprehension count:** not stated. Ask.
5. **State HPC format and data-entry templates:** obtain real files before using any state name on an export.
6. **DPDP duties for school-run child data:** counsel review.
7. **ASR support per language:** test and record dates.
8. **Passage review:** native-speaker educator sign-off per language.

---

## 10. Limits of this audit

- I read the S1 sections on Lakshya, fluency, assessment, HPC, languages, data architecture, and the compendium pages on monitoring; I did not read every page of S1's 332 pages or the whole compendium.
- S2 is image-only and was read by OCR, so small wording errors are possible; the Lakshya numbers match S1 and S4.
- I did not run the repo's tests or the evaluation harness, and I did not read all 5,000 lines of UI code.
- Language counts and word counts come from a quick script over the pack files.
- Nothing here is legal advice.
