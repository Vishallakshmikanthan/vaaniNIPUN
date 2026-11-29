# Security & Personal Data Breach Response Runbook

> **STATUS: DRAFT, LEGAL REVIEW PENDING.**

## 1. Immediate Containment (0–2 Hours)
1. Rotate `JWT_SECRET` and `VAANI_DATA_KEY` in `.env` and restart the API container (`docker compose restart api`).
2. Revoke any active school IT read-only API tokens under **Admin > Integrations** (`DELETE /v1/admin/api-tokens/{id}`).
3. If a shared classroom tablet is lost, lock/reset the teacher's account password via **Admin > Teachers > Reset Password** (`POST /v1/users/{id}/reset-password`) — local cached data is scoped to assigned classes and protected by the 4-digit WebCrypto AES-GCM PIN vault.

## 2. Investigation & Evidence Preservation (2–12 Hours)
1. Export and verify the tamper-evident SHA-256 hash-chained audit trail (`GET /v1/audit/logs?limit=100`).
2. Identify affected `school_id`, `org_path`, classes, and record types (note: zero Aadhaar, zero exact DOB, zero guardian phones, and zero voice audio are stored by default).

## 3. Notification (Within Statutory Timelines — Confirm with Legal Counsel)
1. Notify the School Head Teacher / Managing Committee (Data Fiduciary) immediately with exact scope, timestamp window, and remediation taken.
2. Assist the School Data Fiduciary in notifying affected guardians and statutory authorities as required under applicable Indian law (`[W1, W2]`).
