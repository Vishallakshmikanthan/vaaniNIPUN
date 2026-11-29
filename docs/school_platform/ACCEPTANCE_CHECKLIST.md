# VaaniNIPUN School Platform Acceptance Gate Checklist (`SP-16`)

> **Honesty Rule:** Software automated tests verify scenarios 1–10 below in CI; items marked `[ ] Human / Real-Device Gate` require physical rehearsal and legal/educator sign-off before handing to a live school.

## Automated Software Acceptance Gate
- [x] **SP-01 Identity, Accounts & Roles:** Argon2id login, 5-attempt lockout, forced password change, teacher class assignment isolation, `APP_MODE=production` startup secret refusal.
- [x] **SP-02 School Setup & Cycles:** School profile, academic years, 3 default HPC cycles `[S1:p250]`, cycle overlap rejection, active cycle auto-attachment, `cycle_label` backfill.
- [x] **SP-03 Class Management & Rollover:** Create/edit/archive classes, year rollover preview == commit, 24h undo token, `is_demo` one-click removal.
- [x] **SP-04 Student Management & Roster Import:** 40-student spreadsheet import with deliberate row errors caught in preview, duplicate skip/merge, encrypted optional PEN, guardian-requested transfer export, cascading delete.
- [x] **SP-05 Content Library:** Upload `.txt`/`.csv`/`.docx`/`.pdf` (scanned PDF flagged for OCR), script detection, akshara/conjunct metrics, 8–10 sentence & 4-question validation, `known_text` never produces NIPUN reference status `[S1:p200, S1:p201]`.
- [x] **SP-06 Reading Ladder & Support Plans:** Evidence-backed next-tier & support-plan recommendations (`Accept`/`Decline` logged), non-diagnostic support plans.
- [x] **SP-07 Four-Level Rubrics:** 4 dimensions x 4 levels `[S1:p75, S1:p138]`, suggestions restricted to speed & comprehension, versioned class rubrics preserving historical ratings, exported in report & CSV.
- [x] **SP-08 & SP-09 Coverage & Monitoring:** Pending/observed/absent coverage queue, *Next Child* flow, anonymized school summary, named support list restricted to the child's own teacher.
- [x] **SP-10 Parent Reports & Consent:** 1-page family report in home language, `wa.me` teacher-phone link with zero phone numbers stored, consent withdrawal removing child from future reports.
- [x] **SP-11 Interoperability:** Roster CSV/XLSX, OneRoster v1.1.1 CSV import, `reading_observation.v1` JSON/CSV, `hpc_draft_v1` CSV, bulk class PDF, scoped revocable read-only IT API token.
- [x] **SP-12 Offline Sync:** Airplane-mode add student + 5 observations + anecdotal note + reconnect with zero duplicates; `meta_version` conflict resolution.
- [x] **SP-13 Operations:** Alembic SQLite/PostgreSQL migrations, encrypted backup + clean-DB restore rehearsal, `/healthz`, retention runner, desktop `.exe` & Android `.apk` builds.
- [x] **SP-14 Privacy & Governance:** `docs/legal/*` templates, live privacy posture endpoint, guardian access/correction/deletion rights workflow, banned-phrase CI gate.
- [x] **SP-15 Onboarding & Help:** Head Teacher 6-step setup checklist, removable demo data, 1-page printable quick-start guide, zero-PII feedback endpoint.

## Human & Real-Device Pre-Pilot Gate (Pending Human Sign-Off)
- [ ] **Legal Counsel Sign-Off:** Qualified Indian legal counsel review of `docs/legal/DPA_TEMPLATE.md` and `docs/legal/CONSENT_NOTICE_TEMPLATES.md`.
- [ ] **Native-Speaker Educator Review:** Educator sign-off on new rubric & parent-report strings for the 16 non-Hindi/non-English packs listed in `docs/school_platform/NEEDS_NATIVE_REVIEW.md`.
- [ ] **Physical Classroom Phone Rehearsal:** Rehearse Android `.apk` and Caddy LAN HTTPS certificate trust on real budget classroom phones in noisy ambient conditions.
