# ADR-003: DPDP 2023 Zero-Retention Audio, `ltree` RLS & Hash-Chained Audit (`MOD-07` / `MOD-11`)

- **Status:** Accepted (2026-11-28)
- **Context:** Children's voice recordings and reading scores require strict privacy safeguards under India's Digital Personal Data Protection (DPDP) Act, 2023.
- **Decision:**
  1. Default `AUDIO_RETENTION_DAYS=0`; dual-pass speech workers process audio in `tmpfs` RAM and explicitly overwrite `bytearray` memory with zeros in `finally` blocks. Local teacher word-slice replay (`±150ms`) lives only on the teacher's device in IndexedDB with a 24h auto-expiring TTL.
  2. Enforce multi-tenant hierarchy (`state.district.block.cluster.school`) via `org_path` `ltree` Row-Level Security policies and suppress aggregate cohorts with $k < 10$ students.
  3. Record every override, export, consent grant, and erasure in an append-only SHA-256 hash-chained `audit_log`.
