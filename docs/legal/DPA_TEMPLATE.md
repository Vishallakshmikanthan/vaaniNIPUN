# Data Processing Addendum (DPA) Template — School & VaaniNIPUN Operator

> **STATUS: DRAFT, LEGAL REVIEW PENDING.**  
> This template outlines operational responsibilities before a live school pilot. Must be reviewed and signed off by qualified Indian data-protection counsel before school onboarding.

## 1. Parties and Role Split
- **Data Fiduciary:** `[Name of School / School Management Committee / Trust / Directorate]` ("School"), which determines the educational purpose and classroom scope of foundational reading observation.
- **Data Processor:** `[Operator / Self-Hosted School IT Administrator running VaaniNIPUN]` ("Processor"), acting strictly on documented instructions from the School.

## 2. Permitted Educational Scope
1. Processing is limited strictly to **foundational oral reading fluency and comprehension observation** aligned with NIPUN Bharat School-Based Assessment (`[S1:p24, S1:p136-138]`).
2. **Prohibited Processing:** No behavioural tracking, no advertising or profiling, no child ranking, no teacher scorecards, and no sale or sharing of child records with third parties (`[W2, W3]`).

## 3. Data Minimisation Commitments
- **Collected:** Roll number, classroom name or pseudonym, grade, section, home/reading language, observation metrics, teacher rubric ratings, and optional Fernet-encrypted UDISE+ PEN.
- **Never Collected:** Aadhaar numbers, exact date of birth, or guardian phone numbers.
- **Voice Audio:** Default `AUDIO_RETENTION_DAYS=0` (processed in memory and zero-wiped immediately). Browser speech recognition is off by default in production in favour of offline Manual-Assist (`L0`) or local recognition.

## 4. Security, Isolation & Audit
- Row-level tenant isolation (`org_path`) separates every school's records.
- Passwords hashed with `argon2id`; optional PEN encrypted at rest; SHA-256 hash-chained audit trail records all administrative and rights actions.

## 5. Guardian Rights Assistance
The School Head Teacher has built-in screens (`Admin > Privacy & Rights`) to fulfil guardian requests for:
1. **Access:** Printable/JSON summary of everything stored about the child.
2. **Correction:** Immediate update of name, roll number, or language.
3. **Deletion & Consent Withdrawal:** One-click cascading deletion of observations, rubric ratings, support plans, and student rows.
