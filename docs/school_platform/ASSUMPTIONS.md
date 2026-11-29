# VaaniNIPUN School Platform — Explicit Design Assumptions Registry

Every rule, threshold, or heuristic below is **not** prescribed in the published MoE NIPUN Bharat PDFs (`S1`, `S2`, `S3`, `S4`) and is therefore recorded explicitly as an editable **design assumption** per Master Prompt Rule 2:

1. **Reading Ladder Next-Tier & Support-Plan Suggestions (`apps/api/auth.py` lines 338–437, `apps/api/db.py` lines 252–335):**
   - *Assumption:* Two consecutive teacher-verified observations rated `Level III` or `Level IV` on unknown text trigger a non-binding suggestion to try the next passage tier; a `Level I` rating triggers a non-binding suggestion to create a classroom support plan.
   - *Guardrail:* Stored in `orgs.settings_json` (`ladder_advance_consecutive_count = 2`); the teacher always decides (`Accept` / `Decline`), and every decision is audit-logged (`[S1:p136]`).

2. **Intra-Stage Passage Difficulty Tier Heuristic (`apps/api/services/content_parser.py` lines 103–113):**
   - *Assumption:* Within a NIPUN grade stage, `conjunct_ratio >= 0.16` or `avg_sentence_length >= 8.5` words classifies an uploaded passage as `Tier 2` vs `Tier 1`.
   - *Guardrail:* Displayed as an editable metadata tag for teachers; never alters NIPUN reference benchmarks.

3. **Rubric Speed Sub-Band Suggestion Mapping (`apps/api/routers/pedagogy_and_monitoring.py` lines 813–856):**
   - *Assumption:* While NIPUN `S1:pp200–201` defines the Class 2 approximate band (`45–60` WCPM) and Class 3 floor (`>= 60` WCPM + `3/4` comprehension), mapping sub-band speed ratios (`>= 0.65 * floor` -> Level 2 vs `< 0.65 * floor` -> Level 1, and `>= 1.25 * floor` -> Level 4 for Class 3) is an explicit UI suggestion heuristic.
   - *Guardrail:* System suggestions are strictly disabled (`None`) for `accuracy` and `expression`; `speed` and `comprehension` suggestions always cite `[S1:p200]` / `[S1:p201]` and require explicit teacher confirmation.

4. **Account Lockout Threshold (`apps/api/routers/school_admin_and_roster.py` lines 346–367):**
   - *Assumption:* 5 consecutive failed password attempts lock the account for 15 minutes (`AUTH_LOCKOUT_ATTEMPTS=5`, `AUTH_LOCKOUT_MINUTES=15`, configurable per school in `orgs.settings_json`).

5. **24-Hour Year Rollover Undo Window (`apps/api/routers/school_admin_and_roster.py` lines 1277–1335):**
   - *Assumption:* `RolloverBatchModel` stores a pre-rollover snapshot redeemable for 24 hours via `undo_token`.

6. **90-Day Sync Event Log Retention (`apps/api/db.py` lines 186–198 & `docs/legal/RETENTION_TABLE.md` lines 1–18):**
   - *Assumption:* Default technical sync-outbox retention is 90 days (`log_retention_days = 90`), while child voice audio retention is `0 days` (`AUDIO_RETENTION_DAYS=0`).
