# VaaniNIPUN School Platform: Module-Wise Plan

Prepared 29 Nov 2026. Audited: `vaaniNIPUN-main__1_.zip` (the updated repo). Goal: take the app from a hackathon demo to something a real school can run, without growing beyond the original scope.

Companion file: `AGENT_PROMPT_SCHOOL_PLATFORM.md` (copy-paste prompts for an AI coding agent).
Citation IDs: `S1`, `S2`, `S4`, `S6` are the NIPUN documents from the earlier plan (`docs/nipun_reference/`). `W1` to `W6` are web sources listed in section 11. Pages are PDF pages.

---

## 1. Scope guard (read this first)

**In scope: everything needed to run oral reading observation for foundational classes in a school.**
School and class setup, teachers and students, reading content (syllabus text and assessment passages), reading levels, rubrics, observation cycles, classroom monitoring, parent reports, imports and exports, offline use, privacy, deployment, training.

**Out of scope (say no, even if a school asks):** attendance, fees, timetable, transport, general gradebook for other subjects, numeracy assessment, video classes, chat or social features, behaviour tracking, any "teacher performance ranking". This is not a school ERP. The product is a reading observation tool that *connects* to the school's existing systems.

**Why the "no behaviour tracking" line matters:** India's DPDP Rules restrict tracking and behavioural monitoring of children, with a limited exemption for educational institutions' educational activities and safety [W2, W3]. Keep monitoring about *reading progress*, not about children's behaviour.

---

## 2. Where the repo stands today (verified in the code)

| Area | What exists | What is missing for a real school |
|---|---|---|
| Login | `/v1/auth/otp/*` | **Demo only.** The OTP is always `123456`, no user record is created, and the JWT secret has a default value in code (`main.py`). Not safe to hand to a school. |
| Users | `UserModel` table | Not used by login. No account creation, roles management, teacher-to-class assignment. |
| Classes | `GET /v1/classes`; 4 classes seeded in `db.py` | **No create, edit, archive or year rollover.** |
| Students | roster import into an existing class; delete data | No add, edit, transfer, archive; no duplicate handling beyond roll number. |
| Content | Passages loaded from static `packs/*/passages.json` | **No upload.** Schools cannot add their own syllabus text or assessment passages. |
| Levels | `sba_level` on observations, ladder by grade | No reading ladder, no "next level" recommendation, no support plan. |
| Rubrics | SBA Level I-IV tag on observations | No rubric templates, no per-dimension ratings, no class rubric. |
| Monitoring | Class analytics, ARP spot check, k-anonymous block view | No coverage tracking per cycle, no support list, no trends. |
| Parents | Consent records | No parent report flow or sharing. |
| Integration | Class CSV export, `reading_observation.v1` JSON | No roster templates or OneRoster-style import; no SSO. |
| Operations | Docker compose, Electron and Capacitor wrappers | No backups, migrations framework, install guide, admin tools. |

---

## 3. Product shape (information architecture)

Navigation for a teacher, in this order:

1. **Today:** classes I teach, observations pending this cycle, students who need support.
2. **Classes:** class list, create and edit, roster, teachers assigned.
3. **Students:** profile, reading history, level, rubric, notes, support plan.
4. **Library:** *Syllabus* (textbook texts) and *Assessment passages* (unseen texts), upload, review.
5. **Observe:** the existing assessment studio (reading, comprehension, review).
6. **Rubrics:** templates and class rubric.
7. **Monitor:** class dashboard and cycle coverage.
8. **Reports:** child report, parent report, exports.
9. **Settings and Admin** (head teacher only): school profile, teachers, academic year and cycles, imports, backups, privacy.
10. **Help:** onboarding checklist and training videos.

Head teacher also sees school-wide class summaries. Block and district roles see aggregates only (existing k-anonymity rule).

---

## 4. Design rules that follow from the NIPUN documents

1. **Textbook text is known text.** The targets are for age-appropriate *unknown* text [S1:p200, S1:p201]. Uploaded syllabus content is therefore tagged `known_text` and is used for practice and observation, but never to produce the NIPUN reference status. Only passages tagged `unknown_text` can.
2. **Four-level rubric.** The Guidelines describe progress in four levels: needs a lot of support, can do with support, age-appropriate, more than expected [S1:p137, S1:p138]. Rubrics use this structure.
3. **Fluency has four dimensions:** accuracy, speed, expression, comprehension [S1:p75]. Rubric dimensions follow this.
4. **Teacher decides.** The teacher has autonomy in school-based assessment [S1:p136]. Anything the app suggests (level, rubric rating, next passage) needs a teacher click.
5. **Tools named in the Guidelines:** anecdotal records, checklists, portfolio, and interaction [S1:p24, S1:p137]. We provide notes and checklists; audio portfolios stay off by default.
6. **Parents are informed at predetermined intervals** [S1:p137]. The parent report is cycle-based.
7. **Some children need support** (the Guidelines mention 5-15% and say teachers should plan intervention) [S1:p137]. The support list and support plan serve this, without labels or ranking.
8. **HPC cadence:** at least two or three times a year [S1:p250]. Observation cycles are set up that way.
9. **Reduce workload.** Excessive non-teaching duties and reporting are named as problems [S6:p7]. Every module must cut teacher time or add nothing.

---

## 5. Modules

Effort is in person-days for one developer; ranges include testing. Phase: **A** = before the finale (13 Dec, if shortlisted), **B** = school pilot readiness, **C** = scale.

### SP-01 Identity, accounts and roles (Phase A, 4-6 d)
- **Purpose:** replace the demo login with real accounts. This is the first blocker for any school.
- **Design:** head teacher creates teacher accounts (name, username, temporary password). Passwords hashed with argon2id. Forced change at first login. Lockout after repeated failures. Admin password reset. Optional OTP (SMS) behind a feature flag because it needs a paid gateway and DLT registration; default is username plus password or a short PIN on shared devices. Roles: `head_teacher`, `teacher`, `crp_brp`, `diet_analyst`, `state_admin` (existing). Teacher-to-class assignment table.
- **Data:** extend `users` (username, password_hash, must_change, locked_until, language); new `teacher_class_assignments`.
- **API:** `POST /v1/users`, `PATCH /v1/users/{id}`, `POST /v1/users/{id}/reset-password`, `POST /v1/auth/login`, `POST /v1/auth/logout`, `POST /v1/auth/change-password`.
- **Rules:** server refuses to start in production mode with the default `JWT_SECRET`. Remove `123456` path unless `DEMO_MODE=true`. RLS scope derives from the user record, not from a request field.
- **Done when:** a teacher can log in only with their own credentials; a teacher cannot see classes they are not assigned to; tests for lockout, reset, and role checks pass; demo mode is clearly labelled.

### SP-02 School setup, academic year and cycles (Phase A, 2-3 d)
- **Purpose:** the school's calendar for observation.
- **Design:** school profile (name, UDISE code if available, medium languages, state). Academic year. Observation **cycles** (for example Baseline, Midline, Endline), default three per year to match the HPC rhythm [S1:p250]; editable.
- **Data:** `academic_years`, `cycles`; extend `orgs` with `medium_langs` and `settings_json`.
- **API:** `GET/PUT /v1/school`, `POST /v1/academic-years`, `POST /v1/cycles`.
- **Done when:** observations carry a `cycle_id`; the dashboard filters by cycle; a new year can be opened without losing the old one.

### SP-03 Class management (Phase A, 3-4 d)
- **Purpose:** classes are created by the school, not seeded.
- **Design:** create, edit and archive a class: grade (Balvatika to 5), section, medium language, multigrade flag (existing concept), class teacher, rubric. **Year rollover:** promote a whole class to the next grade in one action with a preview and undo window; students can be held back individually.
- **API:** `POST /v1/classes`, `PATCH /v1/classes/{id}`, `POST /v1/classes/{id}/archive`, `POST /v1/year-rollover/preview`, `POST /v1/year-rollover/commit`.
- **Done when:** the 4 seeded classes become "demo data" that can be removed; rollover preview matches the result; tests cover permissions.

### SP-04 Student management (Phase A, 4-5 d)
- **Purpose:** add, edit, move and remove students safely.
- **Design:** add one student (roll number, name or pseudonym, home language, optional PEN, optional support note). Bulk import from CSV or Excel with a **preview and error report** before committing. Duplicate detection by (class, roll number) and by PEN when present. Statuses: `active`, `transferred`, `archived`. **Transfer out:** export a portable record (JSON plus PDF) for the next school, only with a recorded guardian request. Deletion on request already exists and stays.
- **Data minimisation:** PEN optional and stored encrypted; no Aadhaar; no precise birth date (age band or birth year only); guardian phone number not stored by default (see SP-10).
- **Context:** UDISE+ gives each student a PEN, and schools enter students in the UDISE+ student module (bulk Excel upload exists there) [W4]. APAAR is generated by the school with parental consent and NCERT has clarified it is not mandatory for admission [W5]. We therefore treat PEN as an *optional link*, never required.
- **API:** `POST /v1/students`, `PATCH /v1/students/{id}`, `POST /v1/students/{id}/transfer`, `POST /v1/imports/roster/preview`, `POST /v1/imports/roster/commit`, `GET /v1/imports/{id}`.
- **Done when:** a head teacher can onboard a 40-student class from a spreadsheet in under 10 minutes with a clear error list; import is idempotent.

### SP-05 Content library: syllabus upload and assessment passages (Phase A basic, B full; 8-12 d)
- **Purpose:** the "hardcoded" passages become a library schools can extend.
- **Two shelves:**
  - **Syllabus (known text):** textbook units a teacher uploads. Used for practice and for observing reading of taught text. **Never** produces the NIPUN reference status (rule 1).
  - **Assessment passages (unknown text):** fresh passages, 8-10 sentences for Class 2 and 3 [S1:p200, S1:p201], with 4 comprehension questions for Class 3 [S1:p201].
- **Upload formats:** plain text, CSV template, DOCX, and text-based PDF. Scanned PDFs need OCR and are Phase C. Teacher picks language and class; the app suggests language from the script and asks for confirmation.
- **Processing:** split into units by headings and blank lines; sentence splitting per script (danda, question mark, Urdu full stop); compute metrics with the existing normalizer (words, aksharas, conjunct ratio, average sentence length); flag units with fewer than 8 sentences when tagged as an assessment passage.
- **Review workflow:** `draft` -> `teacher_reviewed` -> `educator_signed_off`. Visibility `school` or `class`. Versioning with `supersedes_id`. The selector (existing `selectNextUnseenPassage`) reads packs plus the school's approved passages.
- **Rights:** the uploader ticks that the school may use the text. Content is private to the school and is not shared across schools unless an admin marks it open-licensed.
- **Data:** `content_sources`, `content_items` (fields in section 6).
- **API:** `POST /v1/content/upload`, `GET /v1/content?lang=&grade=&kind=`, `PATCH /v1/content/{id}`, `POST /v1/content/{id}/approve`, `GET /v1/passages` extended to merge pack and school content.
- **Done when:** a teacher uploads a 10-unit Tamil text, sees units with metrics, tags 3 as assessment passages with questions, and those appear in the Observe screen; known-text units show the "practice only, not NIPUN reference" label.

### SP-06 Reading ladder and next levels (Phase A basic, B full; 5-7 d)
- **Purpose:** show where each child is and what to give next.
- **Ladder:** follows the stages in the Guidelines: Balvatika checklist, Class 1 sentence reading, Class 2 passages, Class 3 passages with comprehension, then catch-up [S1:p199 to p201]. Inside a stage, difficulty tiers come from passage metrics (SP-05).
- **Next-level recommendation:** when the teacher records Level III or IV on two consecutive observations at a tier, suggest the next tier. When Level I, suggest a support plan. This rule is **our design assumption**, stored in config and marked "confirm with mentors". The teacher accepts or declines; both are logged.
- **Support plan:** focus (for example decoding conjunct aksharas), 2-3 activities from a small library the school can edit, a review date, status. No labels, no diagnosis.
- **Data:** `reading_levels`, `student_level_state`, `level_recommendations`, `support_plans`.
- **API:** `GET /v1/students/{id}/level`, `GET /v1/students/{id}/recommendations`, `POST /v1/recommendations/{id}/decision`, `POST /v1/support-plans`.
- **Done when:** the Observe screen proposes the next passage tier; every recommendation shows its evidence; declining is one tap.

### SP-07 Rubrics (Phase A, 6-8 d)
- **Purpose:** structured teacher judgement, matching the school-based assessment tools in the Guidelines [S1:p24, S1:p136 to p138].
- **System rubric (default):** dimensions **accuracy, speed, expression, comprehension** [S1:p75]. Each has four level descriptors: needs a lot of support / can do with support / age-appropriate / more than expected [S1:p138]. Descriptors are written in plain language per language pack; wording reviewed by a native-speaker educator.
- **Evidence beside each dimension:** WCPM and band position, error counts, pause pattern, comprehension x of 4. The system may *suggest* a level for **speed** (within the national reference band maps to "age-appropriate") and **comprehension** (3 of 4 maps to "age-appropriate"), labelled as a suggestion with its source. Accuracy and expression are teacher-only, because no accuracy cut-off exists in the documents and prosody labels are approximate.
- **Class rubric:** a head teacher or teacher copies the system rubric, edits descriptors, and assigns it to a class. Rules: four levels fixed, dimension names fixed to the four, descriptors editable, versioned, old ratings keep their version.
- **Rating flow:** in the review step, a compact panel with four rows and four buttons each. Takes under 20 seconds.
- **Data:** `rubrics`, `class_rubric_assignments`, `rubric_ratings`; observation keeps its `sba_level` as the teacher's overall level.
- **API:** `GET /v1/rubrics`, `POST /v1/rubrics`, `POST /v1/rubrics/{id}/clone`, `PUT /v1/classes/{id}/rubric`, `POST /v1/assessments/{id}/rubric-rating`.
- **Done when:** ratings appear in the report and CSV; changing a rubric does not alter old ratings; a class summary shows level distribution per dimension.

### SP-08 Observation cycles and planning (Phase B, 3-4 d)
- **Purpose:** make sure every child is observed in each cycle without extra paperwork.
- **Design:** per class and cycle, a coverage list (observed, pending, absent). A one-tap "next child". Soft in-app reminders (no push by default). Unscored **Practice reading** (existing flag) kept separate from cycle observations. Absent children can be marked and come back in the pending list.
- **Done when:** a teacher finishes a 40-child cycle with the pending list guiding them; coverage numbers match the database.

### SP-09 Classroom monitoring (Phase A basic, B full; 6-8 d)
- **Purpose:** the dashboards a head teacher and teacher need.
- **Teacher view:** cycle coverage; level distribution (Level I-IV) per class; children who may need support, shown only to the teacher; trend across cycles; most-missed words and aksharas in the class (existing heatmap); content coverage (which passages have been used).
- **Head teacher view:** class-wise coverage and distribution, no named lists across classes.
- **Block and district view:** aggregates with the existing minimum group size.
- **Context line, not a target:** show that the Guidelines mention that some children, 5-15%, need support [S1:p137]. Never display it as a quota.
- **No ranking.** No teacher scorecards. No individual child comparisons across students.
- **API:** `GET /v1/monitor/class/{id}?cycle=`, `GET /v1/monitor/school?cycle=`, `GET /v1/monitor/support-list?class=`.
- **Done when:** numbers reconcile with exports; privacy tests prove the head teacher cannot pull named lists for classes they do not teach unless policy allows.

### SP-10 Parent communication and consent (Phase B, 4-5 d)
- **Purpose:** inform guardians at set intervals [S1:p137] and record consent.
- **Parent report:** one page in the family's language: what the child read, level in plain words (using the four-level language), one thing to practise at home, no ranking, no comparison with other children.
- **Sharing:** PDF download, print, and a WhatsApp share link opened from the *teacher's own phone*. The platform does **not** store guardian phone numbers and does not use the WhatsApp Business API.
- **Consent:** notice text per language, consent log (existing), withdrawal path, record of how the school informed the family.
- **Data:** `guardian_reports`, extend `consents`.
- **Done when:** a teacher generates and shares all reports for a class in under 5 minutes; withdrawal removes the child from future reports and cascades deletion as already built.

### SP-11 Interoperability and exports (Phase A basic, B full; 5-7 d)
- **Inbound:**
  - **Roster CSV/Excel template** with optional PEN column.
  - **OneRoster-compatible CSV import** (orgs, users, classes, enrollments, academic sessions). OneRoster is the 1EdTech standard for exchanging roster data; Microsoft School Data Sync and many learning platforms consume it [W6]. It helps private and aided schools whose ERP can export it.
- **Outbound:**
  - `reading_observation.v1` JSON and CSV (existing), now including cycle, rubric ratings, level.
  - **HPC-ready draft CSV**, named as a draft mapping.
  - Bulk PDF reports per class.
  - Optional read-only API token for the school's IT person.
- **What we do not claim:** no write integration with UDISE+, state MIS or VSK. No document we have, and nothing I found, shows a public write interface for student reading records. State templates stay "draft mapping" until a state sends its real format.
- **Phase C:** Google Workspace or Microsoft sign-in and roster read for schools that use them.
- **Done when:** a school that exports from its register or ERP can load the class without hand typing; export columns are documented in `docs/export-formats.md`.

### SP-12 Sync, offline and multi-device (Phase B, 6-8 d)
- **Purpose:** classrooms have bad networks and shared phones.
- **Design:** all new write operations (create class, add student, upload content, ratings) go through the existing append-only event log with idempotency keys. Conflict rules: student metadata last-writer-wins with a version number; observations and ratings are append-only. Visible sync status. Local encrypted cache (existing PIN vault) covers the teacher's classes only.
- **Done when:** airplane-mode test: add a student and observe 5 children offline; reconnect; everything appears once.

### SP-13 Deployment and operations for a school (Phase B, 6-8 d)
- **Three profiles:**
  1. **Cloud:** one small server with PostgreSQL for an NGO or trust running several schools.
  2. **School server:** one school PC or mini server on the school Wi-Fi.
  3. **Single device:** the Electron or Android app with local storage and periodic export.
- **Important constraint:** the browser microphone needs HTTPS (or `localhost`). On a school LAN you need either local HTTPS with a certificate the devices trust, or the Android app. Test this on real phones before promising LAN mode.
- **Operations:** Alembic migrations (current code creates tables directly), nightly encrypted backups with a tested restore, log rotation, health page, update procedure, data retention job, admin "export everything" and "delete everything" actions.
- **Done when:** a non-developer follows `docs/install-school.md` and has a working server; a restore from backup is rehearsed; an upgrade from v1 to v2 keeps data.

### SP-14 Privacy, compliance and governance (Phase B, 4-5 d plus legal review)
- **Facts to design around** (from web sources, not from primary law text; get counsel to confirm):
  - DPDP Rules were notified in November 2025, and most obligations, including verifiable parental consent, come into force after 18 months [W1, W2].
  - Children's data processing needs verifiable parental consent, with a limited exemption for educational institutions when tracking or monitoring is restricted to educational activities and children's safety [W3].
- **Role split:** the school is the data fiduciary; VaaniNIPUN is a processor acting on the school's instructions. Provide a **data processing agreement** template and a plain-language data-flow page.
- **Controls to ship:** consent notice per language, retention defaults (no audio, short log retention), rights requests (access, correction, deletion) through admin screens, breach response runbook, audit log (exists), minimum group size for aggregates (exists), encryption at rest for optional fields, no third-party scripts.
- **Wording:** "designed for data minimisation, legal review pending" until counsel signs off.
- **Browser speech caveat:** browser recognition may send audio to the browser vendor. For a real school, set the default provider to Manual-Assist or a local recogniser and say so in the notice.

### SP-15 Onboarding, training and support (Phase B, 3-4 d)
- **Design:** first-run checklist for the head teacher (school profile, add teachers, create classes, import students, load content, run a practice observation). A demo school the school can delete. 3-5 minute training videos per language. One-page printable quick-start. In-app feedback form that records the app version and language.
- **Done when:** a new teacher completes their first observation without help in a pilot visit.

### SP-16 Quality, pilot and acceptance (Phase B, ongoing)
- **Automated:** API and RLS tests for every new endpoint; migration tests; end-to-end tests of the head teacher journey (create class, import, upload, observe, report); accessibility checks; load test for 5 schools x 10 teachers.
- **Pilot:** one school, two or three teachers, Class 2 and Class 3, 6-8 weeks. Measure time per child against the manual method, completion of each cycle, override rate, teacher feedback, and data-quality issues. Publish results including failures.
- **Acceptance gate for "give it to a school":** SP-01, SP-03, SP-04, SP-05 (basic), SP-07, SP-09 (basic), SP-12, SP-13, SP-14 (DPA and notice) all done and rehearsed on real devices.

---

## 6. Data model additions (summary)

```text
users            + username, password_hash, must_change, failed_attempts, locked_until, language
teacher_class_assignments(user_id, class_id, role)
academic_years(id, school_id, label, start, end, status)
cycles(id, school_id, academic_year_id, label, start, end, kind)
classes          + medium_lang, academic_year_id, rubric_id, status
students         + status, pen_enc(optional), home_lang, support_note, joined_on, left_on
content_sources(id, school_id, kind[curriculum|assessment_bank], title, rights_attested, uploaded_by, created_at)
content_items(id, source_id, school_id, lang, script, grade_min, grade_max,
              kind[known_text|unknown_text], title, text, sentences_json, metrics_json,
              questions_json, ecl_codes, review_status, visibility, version, supersedes_id)
reading_levels(id, lang, stage_mode, ordinal, descriptor, rule_json, source_refs)
student_level_state(student_id, lang, level_id, since, evidence_ids)
level_recommendations(id, student_id, from_level, to_level, reason, status, decided_by, decided_at)
support_plans(id, student_id, focus, activities_json, review_date, status, created_by)
rubrics(id, school_id, name, version, dimensions_json, status, parent_id)
class_rubric_assignments(class_id, rubric_id, from_cycle)
rubric_ratings(id, assessment_id, student_id, rubric_id, ratings_json, rated_by, rated_at, source)
anecdotal_notes(id, student_id, text, tag, by, ts)
guardian_reports(id, student_id, cycle_id, language, generated_at, shared_via, shared_at)
import_jobs(id, school_id, kind, format, status, summary_json, errors_json, created_by)
assessments      + cycle_id
```

Every new table carries `org_path` and is covered by the existing row-level isolation. Every write is an audit-log entry.

---

## 7. Phasing and effort

| Phase | Modules | Effort (1 dev) | Outcome |
|---|---|---|---|
| A: before finale (about 2 weeks) | SP-01, SP-02, SP-03, SP-04, SP-05 basic, SP-06 basic, SP-07, SP-09 basic, SP-11 basic | about 35-45 days of work across 3 people, so plan 12-15 days | A head teacher can create classes, add students, upload text, rate with a rubric, and see a class dashboard |
| B: pilot readiness (6-8 weeks) | SP-05 full, SP-06 full, SP-08, SP-09 full, SP-10, SP-11 full, SP-12, SP-13, SP-14, SP-15, SP-16 | about 50-65 days | Ready for one school |
| C: scale | OCR for scanned books, Google or Microsoft sign-in, OneRoster results export, multi-school admin, more languages | later | Several schools |

Honest note: Phase A is tight for two weeks. If time is short, cut in this order: SP-06 recommendations, SP-11 OneRoster, SP-09 trends. Never cut SP-01, SP-03, SP-04, SP-05, SP-07.

---

## 8. Acceptance tests that prove "it works for a school"

1. Fresh install, no seed data except an optional demo school.
2. Head teacher creates 2 teachers, 2 classes, imports 40 students from a spreadsheet with 3 deliberate errors; sees the error list; fixes; commits.
3. Teacher A cannot read Teacher B's class.
4. Teacher uploads a Tamil syllabus file; 3 units are tagged as assessment passages with questions; they appear in Observe; syllabus units show the practice-only label.
5. Teacher observes 5 children offline; reconnects; no duplicates.
6. Rubric ratings are recorded; changing the class rubric keeps old ratings valid.
7. Dashboard counts match the CSV export.
8. Parent report is generated in the family's language and shared from the teacher's phone.
9. Backup is restored on a clean machine and all data is present.
10. A deletion request removes a child's data everywhere, including exports not yet generated.

---

## 9. Risks

| Risk | Mitigation |
|---|---|
| Scope creep into a school ERP | Section 1 list; reject out-of-scope requests in writing |
| Schools do not trust or cannot use new accounts | Head teacher-created accounts, simple PIN option, training videos |
| LAN mode blocked by HTTPS rules for the mic | Test early; offer the Android app or cloud profile |
| Poor text extraction from PDFs | Support text and DOCX first; scanned PDFs later with OCR |
| Language quality of rubrics and passages | Native-speaker educator sign-off; `draft` labels until reviewed |
| Legal duties for school data | Counsel review; DPA; school as fiduciary; minimisation |
| No state template for exports | Keep "draft mapping" names; request real templates from SCERT or DIET |
| Teacher workload increases | Measure time per child; cut features that add steps |

---

## 10. What I did not verify

- I read the updated code's data model, auth, class, roster, passage and scoring paths, and the NIPUN pages on assessment levels. I did not run the app or its tests, and did not read all 6,700 lines of UI code.
- The legal points come from secondary web sources and need a lawyer.
- I did not confirm whether a given state accepts any particular import or export format.
- Effort numbers are rough estimates, not measurements.

---

## 11. Sources

NIPUN documents (see `docs/nipun_reference/`): S1 Guidelines for Implementation (p24 school-based assessment tools and HPC; p75 fluency definition; p136 teacher autonomy; p137 four-level continuum, parents informed at intervals, 5-15% needing support; p138 level descriptors; p199-p201 Lakshya and unknown text; p250 HPC cadence and child-wise data), S4 FLN slide deck, S6 IJVRA article (p7 workload).

Web sources (secondary; accessed during this audit):
- W1: EY India, "DPDP Act 2023 and Rules 2025" (final Rules notified Nov 2025). https://www.ey.com/content/dam/ey-unified-site/ey-com/en-in/pdf/2025/11/ey-india-dpdp-act-2023-and-rules-2025-pov.pdf
- W2: ORF, "DPDP Rules and the future of child data safety", 20 Nov 2025 (obligations incl. verifiable parental consent phase in after 18 months). https://www.orfonline.org/expert-speak/dpdp-rules-and-the-future-of-child-data-safety
- W3: Chambers, "Schools, coaching centres, platforms processing children's data: are you compliant" (limited educational-institution exemption). https://chambers.com/articles/schools-coaching-centres-platforms-processing-children-s-data-are-you-compliant
- W4: UDISE+ student module FAQs (PEN, bulk Excel upload). https://educationforallinindia.com/comprehensive-faqs-for-udise-2025-26-data-entry
- W5: APAAR portal (PEN mandatory for APAAR, school-generated with parental consent) https://apaar.education.gov.in/ and NCERT clarification that APAAR is not mandatory for admission (reported 19 Apr 2026) https://educationforallinindia.com/?p=17502
- W6: 1EdTech OneRoster CSV tables v1.1.1. https://www.imsglobal.org/node/151096
