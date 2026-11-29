# Data Retention Schedule

> **STATUS: DRAFT, LEGAL REVIEW PENDING.**  
> Posture: Designed for data minimisation, legal review pending.

| Record Category | Default Retention | Deletion Mechanism |
| :--- | :--- | :--- |
| **Child Voice Audio** | **0 days** (processed in RAM & zero-wiped; local review slice TTL <= 24h) | Automatic RAM wipe + `purgeExpiredLocalAudio()` |
| **Student Roster & Optional Encrypted PEN** | Active enrolment in school | Immediate on `DELETE /v1/students/{id}/data` or Guardian Deletion Request |
| **Reading Observations, Rubric Ratings & Support Plans** | Active school years for HPC longitudinal view `[S1:p250]` | Cascading delete on student purge or `POST /v1/admin/delete-everything` |
| **Idempotent Sync Event Queue (`assessment_events`)** | **90 days** (configurable via `settings_json.log_retention_days`) | `POST /v1/admin/retention/run` |
| **Revoked JWT Session JTI Entries** | Until token expiry timestamp (`<= 7 days`) | `POST /v1/admin/retention/run` |
| **Encrypted Backups** | Rolling 30 days on school storage | Encrypted with Fernet key derived from `VAANI_DATA_KEY` |
