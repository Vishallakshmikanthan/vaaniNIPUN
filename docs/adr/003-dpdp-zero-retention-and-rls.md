# ADR-003: Child Data Minimisation, Zero-Retention Audio, `ltree` RLS & Hash-Chained Audit (`MOD-07` / `MOD-11`)

- **Status:** Accepted (Updated 2026-11-29 — Legal Review Pending)
- **Context:** Foundational-stage school assessments involve young children (ages 3–9). NDEAR calls for open standards covering data protection, children's data privacy, and interoperable registries (`[S1:p249]`). Because the statutory text of India's DPDP Act and rules is not part of the Ministry FLN document bundle, VaaniNIPUN states its posture honestly as **designed for child data minimisation (legal counsel review pending)** rather than claiming formal statutory certification.
- **Decision:**
  1. **Zero-Retention Server Audio Default (`AUDIO_RETENTION_DAYS=0`):** Dual-pass speech services process audio in `tmpfs` RAM and explicitly overwrite `bytearray` memory with zeros in `finally` blocks. Local teacher word-slice replay (`±150ms`) lives only on the teacher's device in IndexedDB with a 24-hour auto-expiring TTL.
  2. **Honest Browser WebSpeech Disclosure:** Browser WebSpeech routes audio to browser vendor servers and is disclosed clearly as non-private; live school pilots must use self-hosted local ASR, contracted providers, or **L0 Offline Manual-Assist** (zero audio leaves device).
  3. **Multi-Tenant Isolation & `k >= 10` Suppression:** Enforce `state.district.block.cluster.school` isolation via `org_path` `ltree` Row-Level Security and suppress upward aggregate cohorts with fewer than 10 unique learners.
  4. **Tamper-Evident Audit Chain:** Record every teacher override, SCERT benchmark override, export, consent grant, and cascading student erasure in an append-only SHA-256 hash-chained `audit_log`.
