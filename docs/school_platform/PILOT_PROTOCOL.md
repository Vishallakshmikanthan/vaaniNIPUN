# VaaniNIPUN 6–8 Week Single-School Pilot Protocol (`SP-16`)

> **Governance Gate:** Do not commence a live classroom pilot until (1) legal counsel reviews `docs/legal/*` and guardian notice wording, (2) School Head Teacher signs the DPA (`docs/legal/DPA_TEMPLATE.md`), and (3) all physical devices are rehearsed against `docs/school_platform/ACCEPTANCE_CHECKLIST.md`.

## 1. Pilot Cohort Scope
- **Schools:** 1 primary school (government, aided, or trust-operated).
- **Teachers:** 2–3 foundational stage teachers + 1 Head Teacher.
- **Classes:** Class 2 (`orf_band`, ~45–60 WCPM `[S1:p200]`) and Class 3 (`orf_min_plus_comprehension`, >=60 WCPM + 3/4 comprehension `[S1:p201]`), approximately 30–40 students per class.
- **Duration:** 6–8 weeks spanning one full observation cycle + targeted support-plan follow-up.
- **Default Capture Mode:** Offline Manual-Assist Tap Mode (`L0`) or locally verified audio mode (`AUDIO_RETENTION_DAYS=0`).

## 2. Quantitative & Qualitative Measures
1. **Teacher Time per Child:** Median wall-clock minutes from tapping *Next Child* to saving the 4-level rubric vs. the teacher's existing paper running-record method (target: <= 2.5 minutes/child, reducing non-teaching workload `[S6:p7]`).
2. **Cycle Coverage Completion:** Percentage of enrolled active children observed during the cycle window using the pending/absent coverage queue (`SP-08`).
3. **Word & Rubric Override Rate:** Frequency with which teachers override auto-aligned words or system speed/comprehension rubric suggestions (healthy indicator of teacher autonomy `[S1:p136]`).
4. **Offline Reliability:** Sync success rate, zero duplicate observations, and conflict behaviour on shared tablets (`SP-12`).
5. **Teacher & Guardian Feedback:** Structured weekly teacher check-in (`POST /v1/feedback` — zero child PII) and PTM guardian clarity check on the 1-page family report (`SP-10`).
6. **Data-Quality & Failure Log:** Every import error, passage metric false-positive, UI confusion, or hardware/LAN issue must be published transparently alongside positive outcomes.
