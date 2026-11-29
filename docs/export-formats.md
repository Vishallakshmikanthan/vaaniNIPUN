# VaaniNIPUN Import & Export Formats Reference (`SP-04` & `SP-11`)

> **Interoperability Posture:** Every state or system CSV layout is an **open draft mapping** until an official SCERT/NCERT/state template is added to `docs/nipun_reference/templates/` with its source citation. VaaniNIPUN makes **zero live write calls** to UDISE+, state MIS, VSK, SARAL, or EMIS.

---

## 1. Inbound: School Roster Spreadsheet Template (`.csv` / `.xlsx`)

Used by `POST /v1/imports/roster/preview` and `POST /v1/imports/roster/commit`.

| Column Header | Required | Type | Validation & Privacy Rule |
| :--- | :--- | :--- | :--- |
| `roll_no` | **Yes** | Integer (`1..999`) | Unique within `(class, roll_no)`. |
| `name_or_pseudonym` | **Yes** | Text (`<=120` chars) | Child's classroom first name or pseudonym. Rejects 12-digit Aadhaar patterns. |
| `grade` | Optional | `0..5` or `Balvatika` | Defaults to target class grade (`0` = Balvatika, `1..3` = NIPUN Lakshya, `4..5` = Catch-up). |
| `section` | Optional | Text (`<=16` chars) | Defaults to target class section (e.g., `A`, `MG`). |
| `home_lang` | Optional | BCP-47 (`hi-IN`, `ta-IN`, etc.) | Must match one of the 18 bundled Indian language packs; defaults to `hi-IN`. |
| `pen` | Optional | Text (`<=32` chars) | Optional UDISE+ Permanent Education Number `[W4, W5]`. Stored **Fernet-encrypted at rest** (`pen_enc`) with an HMAC lookup digest (`pen_hash`) for duplicate detection. Never mandatory. |
| `support_note` | Optional | Free text | Non-diagnostic classroom teaching note. |

**Rejected Columns (Hard Privacy Block):** `aadhaar`, `uidai`, `dob`, `date_of_birth`, `guardian_phone`, `parent_phone`, `mobile`.

---

## 2. Inbound: 1EdTech OneRoster v1.1.1 CSV Tables (`.csv` / `.zip`)

Used by `POST /v1/imports/oneroster/preview` and `POST /v1/imports/oneroster/commit` `[W6]`.

| CSV File | Required Headers |
| :--- | :--- |
| `orgs.csv` | `sourcedId`, `name`, `type` |
| `academicSessions.csv` | `sourcedId`, `title`, `startDate`, `endDate`, `type` |
| `users.csv` | `sourcedId`, `role`, `username`, `givenName` |
| `classes.csv` | `sourcedId`, `title`, `schoolSourcedId` |
| `enrollments.csv` | `sourcedId`, `classSourcedId`, `userSourcedId`, `role` |

---

## 3. Outbound: `vaaninipun_observation_v1` CSV & Open JSON Schema

Endpoint: `GET /v1/classes/{class_id}/export.csv?template=vaaninipun_observation_v1` and `GET /v1/assessments/{id}/observation.v1.json`.

| CSV Column | Source Field | Description |
| :--- | :--- | :--- |
| `school_udise` | `school_code` | School UDISE+ code (if configured) |
| `academic_year` | `academic_year` | Academic session label (e.g. `2026-27`) |
| `cycle_id` | `cycle_id` | Observation cycle identifier |
| `hpc_term` | `hpc_term` | Cycle label (`Term 1 (Baseline)`, `Midline`, `Endline` `[S1:p250]`) |
| `grade` | `grade` | `0` (Balvatika) to `5` |
| `section` | `section` | Class section |
| `roll_no` | `roll_no` | Classroom roll number |
| `student_ref` | `student_ref` | Pseudonymous VaaniNIPUN reference ID |
| `observed_date` | `assessment_date` | ISO date (`YYYY-MM-DD`) |
| `language_bcp47` | `lang` | Reading language (`hi-IN`, `ta-IN`, etc.) |
| `content_kind` | `content_kind` | `unknown_text` or `known_text` `[S1:p200]` |
| `readiness_level` | `readiness_level` | Pack ASR readiness (`L0`–`L4`) |
| `stage_mode` | `stage_mode` | Official NIPUN stage assessment mode |
| `passage_id` | `passage_id` | Pack or school content item ID |
| `wcpm` | `wcpm` | Words Correct Per Minute (blank for Balvatika/Class 1 `[S1:pp199-200]`) |
| `aksharas_per_min` | `aksharas_per_min` | Aksharas per minute |
| `accuracy_pct_observation` | `accuracy_pct` | Disaggregated observation metric (never gates status) |
| `comprehension_correct` | `comprehension_correct` | Teacher-marked understood count |
| `comprehension_asked` | `comprehension_asked` | Total questions asked |
| `cadence_approx` | `cadence` | `fluent`, `hesitant`, or `word_by_word` |
| `sba_level` | `sba_level` | Overall teacher SBA level (`level_1`..`level_4` `[S1:p137]`) |
| `rubric_accuracy` | `rubric_accuracy` | Teacher rubric rating (`1..4`) for Accuracy `[S1:p75]` |
| `rubric_speed` | `rubric_speed` | Teacher rubric rating (`1..4`) for Speed `[S1:p75]` |
| `rubric_expression` | `rubric_expression` | Teacher rubric rating (`1..4`) for Expression `[S1:p75]` |
| `rubric_comprehension` | `rubric_comprehension` | Teacher rubric rating (`1..4`) for Comprehension `[S1:p75]` |
| `rubric_version` | `rubric_version` | Rubric version number at time of rating |
| `reading_level` | `reading_level` | Reading ladder level ID |
| `ecl_codes` | `ecl_codes` | Semicolon-separated `ECL1`/`ECL2` codes `[S1:pp273-279]` |
| `reference_status` | `benchmark_status` | `within_reference`, `above_reference`, `below_reference`, `incomplete`, or `observation_only` |
| `override_count` | `override_count` | Count of teacher word-chip overrides |
| `versions` | `version_stamp` | Engine / Pack / Benchmark stamp |

---

## 4. Outbound: Holistic Progress Card Input (`hpc_draft_v1` — Draft Mapping)

Endpoint: `GET /v1/classes/{class_id}/export/hpc-draft.csv`.  
Contains the subset of columns (`school_udise`, `academic_year`, `cycle_label`, `grade`, `section`, `roll_no`, `student_ref`, `language_bcp47`, `ecl_outcome_codes`, `overall_sba_level`, `rubric_accuracy_level`, `rubric_speed_level`, `rubric_expression_level`, `rubric_comprehension_level`, `rubric_version`, `reading_ladder_level`, `observed_date`, `versions`) formatted cleanly for Excel / HPC transcription `[S1:p250]`.
