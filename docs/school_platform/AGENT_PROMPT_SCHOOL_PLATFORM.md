# Agent Prompts: VaaniNIPUN School Platform

How to use:
1. Open a fresh agent session in the repo root (Claude Code, Cursor or similar).
2. Paste the **Master Prompt** once.
3. Then paste **one module prompt at a time**, in order, and let the agent finish, test and commit before the next.
4. Read the diff yourself after every module. Do not merge what you do not understand.

Companion plan: `SCHOOL_PLATFORM_PLAN.md` (put both files in `docs/school_platform/`).

---

## MASTER PROMPT (paste first)

```text
You are a senior full-stack engineer working in the VaaniNIPUN repo. VaaniNIPUN is a voice-first,
offline-first, multilingual oral reading observation tool for Indian primary classrooms (NIPUN Bharat).
We are turning the hackathon app into something a real school can run.

READ FIRST (in this order, before writing code):
1. docs/school_platform/SCHOOL_PLATFORM_PLAN.md
2. docs/nipun_reference/NIPUN_ALIGNMENT_AND_NEXT_PHASE_PLAN.md and docs/nipun_reference/lakshya.reference.json
3. README.md, docs/scoring.md, docs/adr/*
4. apps/api/db.py (models, seed data, RLS helpers, audit log) and apps/api/main.py (endpoints, auth, scoring)
5. apps/web/src/lib/apiClient.ts and apps/web/src/lib/localStore.ts (offline-safe patterns)

REPO MAP
- apps/api: FastAPI. main.py (routes), db.py (SQLAlchemy models, seed, apply_rls_scope, is_within_org_scope,
  append_audit_log), services/reports.py, services/speech.py, migrations/, tests/.
- packages/engine (Python) and packages/orf-engine (TypeScript): the scoring engine. Keep both in parity.
- packages/contracts: shared TS types and JSON schemas. Update when API shapes change.
- apps/web: React PWA. components/*, lib/*. apps/desktop (Electron), apps/mobile (Capacitor).
- packs/<bcp47>/: language packs (passages, benchmarks, ui strings, commands). Static data, never edit logic here.

SCOPE GUARD (non-negotiable)
In scope: school and class setup, teachers, students, reading content (syllabus text and assessment passages),
reading levels, rubrics, observation cycles, classroom monitoring, parent reports, imports/exports, offline use,
privacy, deployment, training.
Out of scope: attendance, fees, timetable, transport, general gradebook, numeracy, video classes, chat,
behaviour tracking, teacher or child ranking. If a task seems to need any of these, stop and ask.

RULES
1. Additive changes. Do not break existing endpoints, packs or the zero-key demo boot
   (`docker compose up --build` with no .env must still show a working app). Introduce APP_MODE=demo|production.
   Demo mode keeps seed data and the demo login; production mode refuses to start with default secrets.
2. Citations. Any number, rule or threshold you add must have a source reference like [S1:p137] in code
   comments, JSON `source_refs`, or docs. If no source supports it, mark it "design assumption" in config and
   in docs/school_platform/ASSUMPTIONS.md. Never invent a document, circular or date.
3. NIPUN rules you must respect:
   - Targets are for UNKNOWN text [S1:p200, S1:p201]. Uploaded syllabus text is `known_text`. It may be used for
     practice and observation but NEVER to produce the NIPUN reference status. Only `unknown_text` passages can.
   - Class 1 has no WCPM target. Class 2 is a band (about 45-60). Class 3 is at least 60 plus 3 of 4
     comprehension answers. No accuracy percentage affects status.
   - Four-level continuum: needs a lot of support / can do with support / age-appropriate / more than expected
     [S1:p137, S1:p138]. Fluency dimensions: accuracy, speed, expression, comprehension [S1:p75].
   - The teacher decides. System output is a suggestion with evidence; the teacher confirms. Log both.
   - Assessment is stress-free and observation-based [S1:p24, S1:p136]. No ranking, no per-child comparison across
     children, no teacher scorecards.
4. Privacy. Minimise data. No Aadhaar. No precise birth date. PEN optional and encrypted. Guardian phone numbers
   are NOT stored. Audio is not retained by default. Every new table has org_path and is covered by the existing
   row-level isolation (apply_rls_scope / is_within_org_scope). Every state-changing action writes an audit log entry.
   Do not add third-party scripts or network calls that send child data off the server.
5. Security. Never hard-code secrets. Validate all input with Pydantic. Limit upload size and types. Sanitise any
   text that goes into HTML or PDF. Use argon2id for passwords.
6. Offline. New write operations must work offline through the existing event log (idempotency keys). Follow the
   pattern of importRosterStudentsOfflineSafe in apps/web/src/lib/apiClient.ts.
7. Tests. For every new endpoint add API tests (success, validation error, wrong role, wrong school). Add
   migration tests. Keep CI green. Run the full test suite before you say a task is done.
8. Languages. Every new user-facing string goes in the language pack ui.json files via the existing i18n path.
   Add English and Hindi yourself; mark other languages "needs native review" in a TODO list file, do not machine
   translate silently.
9. Migrations. Introduce Alembic. Every schema change is a migration that works on SQLite and PostgreSQL.
10. Small commits with clear messages. Update docs (README section, docs/school_platform/CHANGELOG.md).

PROCESS FOR EVERY MODULE
a) Restate the module goal and list the files you will touch.
b) Write or update tests first where practical.
c) Implement backend, then contracts, then UI.
d) Run lint, type-check, tests. Fix failures.
e) Produce a short report: what changed, how to test by hand (exact steps), what is not done, what needs a human
   decision. Do not claim anything works unless you ran it.

STOP AND ASK THE HUMAN WHEN
- A requirement conflicts with a NIPUN source or with another rule above.
- You need a real state template, circular, or legal text that is not in the repo.
- A change would store new personal data.
- You are about to delete data or change seed data used by the demo.

Acknowledge by summarising these rules in 6 bullets and listing the first three files you will read.
Then wait for the first module prompt.
```

---

## MODULE PROMPTS

### SP-01 Identity, accounts and roles

```text
MODULE SP-01: Real authentication and user management.

GOAL
Replace the demo OTP login (always 123456, no user records, default JWT secret) with real accounts, while keeping
a labelled demo mode.

READ: apps/api/main.py (auth section, get_caller, JWT_SECRET), apps/api/db.py (UserModel, org scope helpers).

BUILD
1. Alembic setup (if not present) and a migration extending `users`: username (unique per school), password_hash
   (argon2id), must_change_password, failed_attempts, locked_until, language, last_login_at. New table
   `teacher_class_assignments(user_id, class_id, role)`.
2. Endpoints: POST /v1/auth/login (username+password), POST /v1/auth/logout, POST /v1/auth/change-password,
   POST /v1/users (head_teacher only), PATCH /v1/users/{id}, POST /v1/users/{id}/reset-password (returns a one-time
   temporary password shown once), GET /v1/users (head_teacher: own school only).
3. Roles: head_teacher, teacher, crp_brp, diet_analyst, state_admin. Teachers only see classes they are assigned to.
   Head teacher sees all classes in their school.
4. get_caller must load org_path and role from the user record, never from request input.
5. APP_MODE=production: refuse to start if JWT_SECRET is the default value or empty. APP_MODE=demo: keep the old OTP
   flow behind /v1/auth/otp/* and show a visible "DEMO MODE" banner in the UI.
6. Lockout after 5 failed attempts for 15 minutes (configurable). Token expiry and refresh.
7. UI: login screen, change-password screen, Admin > Teachers (list, add, reset password, assign classes).
8. First-run: if no head_teacher exists in production mode, show a one-time setup screen that creates the school
   and the first head_teacher.

TESTS: login success/failure, lockout, forced password change, role checks, cross-school denial, production refusal
to start with default secret, teacher sees only assigned classes.

DONE WHEN: all tests pass, demo mode still works with zero keys, production mode cannot use the old OTP.
DO NOT: store plaintext passwords, log passwords or tokens, send SMS (OTP via SMS is a later optional flag).
```

### SP-02 School setup, academic year and cycles

```text
MODULE SP-02: School profile, academic year and observation cycles.

GOAL
Give each school its own profile and calendar. Observation cycles default to three per year (baseline, midline,
endline) because the Holistic Progress Card is meant to be filled at least two or three times a year [S1:p250].
Cycles are editable.

BUILD
1. Migration: extend orgs for schools with medium_langs (list), state_code, settings_json. New tables
   academic_years(id, school_id, label, start, end, status) and cycles(id, school_id, academic_year_id, label,
   start, end, kind). Add cycle_id to assessments (nullable for old rows and for practice).
2. Endpoints: GET/PUT /v1/school, POST/GET /v1/academic-years, POST/GET/PATCH /v1/cycles.
3. When an assessment is created, attach the active cycle automatically; practice sessions get no cycle.
4. UI: Admin > School (profile, languages), Admin > Calendar (year and cycles).
5. Backfill: existing assessments with cycle_label text keep working; add a mapping step in the migration.

TESTS: overlapping cycles rejected, active-cycle selection, practice has no cycle, permissions (head_teacher only).
DONE WHEN: dashboards can filter by cycle and old data still loads.
```

### SP-03 Class management

```text
MODULE SP-03: Create, edit, archive classes and roll over the academic year.

GOAL
Classes are created by the school, not seeded. Seeded classes become removable demo data.

BUILD
1. Migration: classes add medium_lang, academic_year_id, rubric_id (nullable), status (active|archived).
2. Endpoints: POST /v1/classes, PATCH /v1/classes/{id}, POST /v1/classes/{id}/archive,
   POST /v1/year-rollover/preview (returns what would move and who stays), POST /v1/year-rollover/commit
   (transactional, with an undo token valid for 24 hours).
3. Rollover rules: promote each class to the next grade, per-student hold-back option, Class 3 and above move to the
   catch-up track (observation only, labelled outside NIPUN Lakshya [S4:s7]). Keep history linked by student id.
4. Multigrade rooms: keep the existing is_multigrade behaviour; allow students of different grades in one class.
5. UI: Classes page (list, create, edit, archive), rollover wizard with a preview step.
6. Demo data: add a "Remove demo data" admin action that deletes only records tagged is_demo.

TESTS: create/edit/archive permissions, rollover preview equals commit result, undo works, archived classes hidden
from teachers, multigrade supported.
DONE WHEN: a head teacher can set up a fresh school with no seed data.
```

### SP-04 Student management and import

```text
MODULE SP-04: Add, edit, move students and import rosters safely.

GOAL
A head teacher can onboard a 40-student class from a spreadsheet in under 10 minutes with clear errors.

BUILD
1. Migration: students add status (active|transferred|archived), pen_enc (optional, encrypted at rest),
   home_lang, support_note (free text, no diagnosis), joined_on, left_on. No Aadhaar, no precise date of birth.
2. Endpoints: POST /v1/students, PATCH /v1/students/{id}, POST /v1/students/{id}/transfer (records a transfer and
   offers a portable JSON+PDF export only when a guardian request is recorded),
   POST /v1/imports/roster/preview (parse CSV/XLSX, return rows, errors, duplicates, nothing saved),
   POST /v1/imports/roster/commit (idempotent), GET /v1/imports/{id}.
3. Roster template (CSV and XLSX): roll_no, name_or_pseudonym, grade, section, home_lang, pen (optional). Document it
   in docs/export-formats.md.
4. Duplicate rules: same class + roll_no, or same PEN. Show a merge or skip choice in the preview.
5. UI: Students tab with add/edit, import wizard (upload, preview with row-level errors, commit), student profile page.
6. Keep deletion on request working (existing purge endpoint) and make sure it also removes content, ratings and
   support plans linked to the student.

TESTS: import with 3 deliberate errors, idempotent re-import, duplicate handling, transfer permissions, purge cascade.
NOTES: UDISE+ issues PEN, and APAAR is created by the school with parental consent and is not mandatory for admission;
treat PEN as an optional link only.
DONE WHEN: the 40-student spreadsheet test passes end to end.
```

### SP-05 Content library: syllabus upload and assessment passages

```text
MODULE SP-05: Let schools add their own reading content.

GOAL
Replace "hardcoded passages only" with a library: Syllabus (known text) and Assessment passages (unknown text).

RULES THAT MATTER
- Syllabus units are `known_text`. They may be used for practice and for observation labelled "known text, not NIPUN
  reference". They never produce the NIPUN reference status [S1:p200, S1:p201].
- Assessment passages must be `unknown_text`, 8-10 sentences for Class 2 and 3, with 4 questions for Class 3
  [S1:p200, S1:p201]. The validator flags short passages instead of silently accepting them.

BUILD
1. Migration: content_sources and content_items (see SCHOOL_PLATFORM_PLAN.md section 6).
2. Upload endpoint POST /v1/content/upload: accept .txt, .csv (template), .docx, text-based .pdf. Max size and
   type checks. Scanned PDFs return a clear "needs OCR (not supported yet)" message.
3. Parser: split into units by headings and blank lines; sentence splitting per script (danda, ?, !, Urdu full stop);
   language suggestion from Unicode script, teacher must confirm; compute metrics using the existing normalizer:
   word count, akshara count, conjunct ratio, average sentence length.
4. Review states draft -> teacher_reviewed -> educator_signed_off. Visibility school|class. Versioning with
   supersedes_id. The uploader ticks "my school may use this text". Content is private to the school.
5. Questions editor for assessment passages: type (literal|vocabulary|inference), question, accepted short answers
   (used only to suggest a match, the teacher marks correct or not).
6. Extend GET /v1/passages to merge pack passages and the school's approved content. Extend the unseen-passage selector
   so a student never gets a passage they already read.
7. UI: Library page with two tabs, upload wizard (file -> detected units -> edit/merge/split -> tag kind and class),
   a preview showing metrics and warnings, and an Observe screen that lists both pack and school passages.
8. Scoring path: make sure scoring accepts a content_item id and uses the same normalization as pack passages.
   Add a golden test with a Tamil passage and a Hindi passage.

TESTS: upload each format, wrong file type, oversize file, unit splitting, metrics, known_text never yields a NIPUN
reference status, unseen selector, permissions, cross-school isolation.
DONE WHEN: a teacher uploads a 10-unit text, tags 3 units as assessment passages with questions, and observes a child
using one of them.
DO NOT: share content across schools, fetch text from the internet, or copy textbook text into the repo.
```

### SP-06 Reading ladder and next levels

```text
MODULE SP-06: Reading ladder, next-level suggestions, and support plans.

GOAL
Show where each child is and suggest what to give next, with the teacher always deciding.

DESIGN
- Stages follow the Guidelines: Balvatika checklist, Class 1 sentence reading, Class 2 passages, Class 3 passages with
  comprehension, then catch-up [S1:p199-p201]. Inside a stage, tiers come from passage metrics (SP-05).
- Suggestion rule (DESIGN ASSUMPTION, put it in config and ASSUMPTIONS.md): two consecutive observations at
  teacher-rated Level III or IV at a tier -> suggest the next tier; Level I -> suggest a support plan.
- Support plans: focus, 2-3 activities from an editable school activity list, review date, status. No labels or
  diagnoses.

BUILD
1. Migration: reading_levels, student_level_state, level_recommendations, support_plans.
2. Endpoints: GET /v1/students/{id}/level, GET /v1/students/{id}/recommendations,
   POST /v1/recommendations/{id}/decision (accept|decline, reason optional), POST/PATCH /v1/support-plans.
3. Every recommendation stores its evidence (assessment ids, ratings). Every decision is audit-logged.
4. UI: student profile shows current stage and tier, a timeline of observations, the suggestion card with
   Accept / Not now, and a support plan editor. The Observe screen proposes the next passage.

TESTS: rule firing and non-firing, accept/decline logging, no recommendation without evidence, permissions.
DONE WHEN: suggestions appear with their evidence and declining is one tap.
```

### SP-07 Rubrics

```text
MODULE SP-07: Four-level reading rubrics and class rubrics.

GOAL
Structured teacher judgement that matches the school-based assessment tools in the Guidelines [S1:p24, S1:p136-p138].

DESIGN
- System rubric, dimensions: accuracy, speed, expression, comprehension [S1:p75]. Levels: 1 needs a lot of support,
  2 can do with support, 3 age-appropriate, 4 more than expected [S1:p138].
- Evidence is shown beside each dimension (WCPM and band position, errors, pauses, comprehension x of 4).
- The system may SUGGEST a level only for speed (within the national reference band -> level 3) and comprehension
  (3 of 4 -> level 3), labelled as a suggestion with its source. Accuracy and expression are teacher-only
  (no accuracy cut-off exists in the sources; prosody is approximate).
- Class rubric: copy the system rubric, edit descriptors, assign to a class. Four levels and four dimension names
  are fixed. Versioned. Old ratings keep their version.

BUILD
1. Migration: rubrics, class_rubric_assignments, rubric_ratings.
2. Seed the system rubric with descriptors in English and Hindi; list other languages in the needs-native-review file.
3. Endpoints: GET /v1/rubrics, POST /v1/rubrics, POST /v1/rubrics/{id}/clone, PUT /v1/classes/{id}/rubric,
   POST /v1/assessments/{id}/rubric-rating.
4. UI: compact rating panel in the review step (4 rows x 4 buttons, under 20 seconds), rubric editor (head teacher or
   class teacher), class summary of level distribution per dimension (no names).
5. Report and CSV include rubric ratings and the rubric version. Keep the existing sba_level as the teacher's overall level.

TESTS: versioning, old ratings unchanged after rubric edit, suggestion only for speed/comprehension, permissions, report output.
DONE WHEN: a teacher rates a child in under 20 seconds and the rating appears in the report and CSV.
```

### SP-08 Observation cycles and planning

```text
MODULE SP-08: Cycle coverage and the "next child" flow.

BUILD
1. Endpoint GET /v1/classes/{id}/coverage?cycle= returning per student: observed, pending, absent.
2. UI: a coverage list on the Today and Class pages; one-tap "Next child"; mark absent; practice sessions stay separate
   and unscored.
3. Soft in-app reminders only (no push notifications, no external services).
TESTS: coverage counts equal the database; absent children return to pending.
DONE WHEN: a teacher finishes a 40-child cycle guided by the pending list.
```

### SP-09 Classroom monitoring

```text
MODULE SP-09: Dashboards for teacher, head teacher and block roles.

RULES: No ranking, no teacher scorecards, no behaviour tracking. Named lists only for the child's own teacher.
Aggregates keep the existing minimum group size. Show the "5-15% of children may need support" statement from
[S1:p137] only as context text, never as a quota or target.

BUILD
1. Endpoints: GET /v1/monitor/class/{id}?cycle=, GET /v1/monitor/school?cycle=, GET /v1/monitor/support-list?class=.
2. Teacher view: coverage, Level I-IV distribution per rubric dimension, children who may need support (teacher only),
   trend across cycles, most-missed words and aksharas (reuse the existing heatmap), content coverage.
3. Head teacher view: class-wise coverage and distribution, no named lists for other teachers' classes.
4. Block and district views: reuse the existing aggregate endpoint with the minimum group size.
5. UI: charts that are readable on a phone, with text equivalents for accessibility.
TESTS: numbers equal exports, privacy tests for named-list access, minimum group size, cycle filter.
DONE WHEN: a head teacher can see every class's progress without seeing another teacher's child names.
```

### SP-10 Parent communication and consent

```text
MODULE SP-10: Parent reports and consent flow.

GOAL
Inform guardians at pre-determined intervals [S1:p137] without storing their phone numbers.

BUILD
1. Parent report (one page, family's language): what the child read, level in plain words from the four-level
   language, one practice suggestion, no ranking, no comparison to others. Generated per cycle.
2. Sharing: PDF download, print, and a WhatsApp share link (wa.me with prefilled text) opened from the teacher's own
   phone. Do not store phone numbers. Do not use the WhatsApp Business API.
3. Consent: notice text per language, the existing consent log extended with how the family was informed and
   when; withdrawal path that triggers the existing cascade.
4. Endpoints: POST /v1/guardian-reports/generate (class, cycle), GET /v1/guardian-reports/{id}.pdf.
5. All text for the report comes from language pack strings; list languages needing native review.
TESTS: report content snapshot, no phone numbers in any table or log, withdrawal removes future reports.
DONE WHEN: a teacher generates and shares all reports for a class in under 5 minutes.
NOTE: legal review of the notice wording is required before a pilot; leave a clear "legal review pending" marker.
```

### SP-11 Interoperability and exports

```text
MODULE SP-11: Imports and exports for the school's existing systems.

BUILD
1. Inbound: roster CSV/XLSX template (SP-04) and OneRoster-compatible CSV import (orgs, users, classes, enrollments,
   academicSessions) following the 1EdTech OneRoster CSV tables. Validate headers, report errors, preview first.
2. Outbound: reading_observation.v1 JSON and CSV including cycle, rubric ratings, level, versions; an "HPC-ready draft
   CSV"; bulk PDF reports per class; an optional read-only API token for the school IT person (scoped, revocable).
3. Naming: every state or system template is called "draft mapping" until a real template from that state is added to
   docs/nipun_reference/templates/ with its source.
4. Document every column in docs/export-formats.md.
DO NOT: claim integration with UDISE+, state MIS, VSK, SARAL or EMIS. Do not add write calls to any external system.
TESTS: round-trip import/export, malformed files, token scope, no personal data beyond the documented columns.
DONE WHEN: a spreadsheet exported from a school register loads without retyping, and exports open cleanly in Excel.
```

### SP-12 Sync, offline and multi-device

```text
MODULE SP-12: Make every new write operation offline-safe.

BUILD
1. Extend the event log types for: class created/edited, student added/edited, content uploaded (metadata only; large
   files upload when online), rubric ratings, support plans, recommendation decisions.
2. Idempotency keys on every event. Conflict rules: student metadata last-writer-wins with a version number;
   observations and ratings append-only.
3. Local encrypted cache scoped to the teacher's assigned classes. Visible sync status and a manual "sync now".
4. Test with the simulateOffline path already in the UI.
TESTS: airplane-mode scenario (add student, observe 5 children, create a note, reconnect, no duplicates), conflicting
edits from two devices, replayed events.
DONE WHEN: the scenario passes in an automated end-to-end test.
```

### SP-13 Deployment and operations

```text
MODULE SP-13: Make it installable and operable by a school.

BUILD
1. Alembic migrations for all schema changes; an upgrade test from the previous release's database.
2. Three documented profiles: cloud (PostgreSQL), school server, single device (Electron/Android).
   Write docs/install-school.md for a non-developer, with screenshots placeholders.
3. Nightly encrypted backup and a restore command; a restore rehearsal script; log rotation; /healthz and a simple
   admin status page; retention job (log retention, no audio); admin actions "export everything" and "delete everything".
4. LAN note: microphone access needs HTTPS or localhost. Provide a Caddy-based local HTTPS option and document
   installing the trusted certificate on devices, and document the Android app path. Mark it "test on real phones".
5. Environment: .env.example updated; production mode checks for required settings.
TESTS: backup then restore on a clean container, upgrade test, production startup checks.
DONE WHEN: a non-developer follows the install guide and reaches a working login screen.
```

### SP-14 Privacy, compliance and governance

```text
MODULE SP-14: Privacy controls and documents.

BUILD
1. Documents in docs/legal/: data processing agreement template (school = data fiduciary, VaaniNIPUN = processor),
   plain-language data flow page, consent notice templates, breach response runbook, retention table.
   Mark every document "draft, legal review pending".
2. In-app: privacy page generated from real settings (what is stored, for how long), rights-request screens for
   access, correction and deletion, and an audit log viewer for the head teacher.
3. Settings: default ASR provider for production is Manual-Assist or a local recogniser, with a clear notice that
   browser speech recognition may send audio to the browser vendor.
4. Replace any "compliant" wording in README, UI and docs with "designed for data minimisation, legal review pending".
5. Add a CI check that fails on banned phrases listed in docs/legal/BANNED_PHRASES.md.
TESTS: rights-request flows, audit viewer permissions, banned phrase check.
DONE WHEN: a head teacher can show a parent exactly what is stored about their child and delete it.
```

### SP-15 Onboarding, training and support

```text
MODULE SP-15: First-run experience and training material.

BUILD
1. Head teacher checklist: school profile, add teachers, create classes, import students, load content, run a
   practice observation. Each step links to the right screen and shows done/not done.
2. A demo school option that can be deleted in one click (uses is_demo).
3. Help page with 3-5 minute video links per language (placeholders allowed), a one-page printable quick-start PDF,
   and a feedback form that records app version, language and device type (no child data).
DONE WHEN: a new teacher completes a first observation without help during a pilot visit.
```

### SP-16 Quality, pilot and acceptance

```text
MODULE SP-16: Prove it.

BUILD
1. End-to-end tests (Playwright) for the acceptance scenarios 1-10 in SCHOOL_PLATFORM_PLAN.md section 8.
2. API and RLS test coverage report; migration tests; accessibility checks; a load test for 5 schools x 10 teachers.
3. docs/school_platform/PILOT_PROTOCOL.md: one school, two or three teachers, Class 2 and 3, 6-8 weeks; measures:
   time per child vs the manual method, cycle completion, override rate, teacher feedback, data-quality issues.
4. docs/school_platform/ACCEPTANCE_CHECKLIST.md mirroring the gate: SP-01, SP-03, SP-04, SP-05 (basic), SP-07,
   SP-09 (basic), SP-12, SP-13, SP-14 (DPA and notice) rehearsed on real devices.
DONE WHEN: every acceptance scenario passes automatically and the checklist is complete.
```

---

## Final instruction to give the agent after all modules

```text
Produce a final report: (1) what each module delivered, (2) tests run and their results, (3) every design assumption
you introduced (with file and line), (4) every place a human decision or native-speaker review is still needed,
(5) a list of things you deliberately did not build because they are out of scope. Do not claim the platform is
"ready for a school" unless the acceptance checklist is fully ticked.
```
