# Installing & Operating VaaniNIPUN in a School (`SP-13`)

This guide walks a school computer coordinator, NGO fellow, or DIET technician through installing VaaniNIPUN in three supported deployment profiles — no programming required.

---

## Profile 1: Single Device (Simplest — Zero Server Needed)

Best for small 1–3 teacher primary schools with one Windows PC or Android tablet/phone:

1. **Windows Desktop (`VaaniNIPUN.exe`):**
   - Copy the `VaaniNIPUN-win32-x64` folder to the school computer and double-click **`VaaniNIPUN.exe`**.
   - Works 100% offline with all 18 Indian language packs and Manual-Assist (`L0`) tap observation.
2. **Android Phone / Tablet (`VaaniNIPUN-v2.0.apk`):**
   - Transfer `VaaniNIPUN-v2.0.apk` to the teacher's tablet/phone and tap to install.
   - Export observation CSVs and printable Parent PTM slips periodically at the end of each cycle.

> *[Screenshot Placeholder: Single-device Desktop & Android home screen with offline badge]*

---

## Profile 2: School Wi-Fi Server (One School PC + Teacher Phones)

Best when 3–10 teachers share a local Wi-Fi router inside the school building:

1. Install **Docker Desktop** on the school office PC.
2. Copy `.env.example` to `.env` and set:
   ```ini
   APP_MODE=production
   JWT_SECRET=<paste-a-32-character-random-phrase>
   VAANI_DATA_KEY=<paste-a-second-32-character-random-phrase>
   AUDIO_RETENTION_DAYS=0
   ```
3. Start the server:
   ```bash
   docker compose up -d --build
   ```
4. **First-Run Setup:** Open `http://localhost:3000` on the school PC. Because no Head Teacher exists yet, the **One-Time School Setup Screen** opens automatically so the Head Teacher can name the school and create their login.

> *[Screenshot Placeholder: First-Run School & Head Teacher Setup Wizard]*

### Important Note on LAN Microphone Access (HTTPS Requirement)
Modern mobile browsers block microphone access on plain `http://192.168.x.x` addresses (only `https://` or `localhost` are allowed). On a school Wi-Fi LAN you have two options (note: **test on real phones** before live classroom sessions):
- **Option A (Recommended):** Install `VaaniNIPUN-v2.0.apk` on teacher Android phones and point the API URL to the school PC, or use **Manual-Assist Tap Mode (`L0`)** which needs zero microphone access!
- **Option B (Local HTTPS via Caddy):** Run Caddy with `infra/Caddyfile.local` (`caddy run --config infra/Caddyfile.local`) and install Caddy's `root.crt` under *Settings -> Security -> Install CA Certificate* on each school tablet.

---

## Profile 3: Cloud Multi-School Server (PostgreSQL 16 + RLS)

Best for a trust, DIET, or NGO supporting multiple schools over mobile data:

1. Provision an Ubuntu 24.04 VM with PostgreSQL 16 and HTTPS domain.
2. Set `APP_MODE=production`, strong `JWT_SECRET` and `VAANI_DATA_KEY`, and `DATABASE_URL=postgresql+psycopg://...`.
3. Run database migrations:
   ```bash
   PYTHONPATH="packages/engine:." alembic upgrade head
   ```
4. Apply PostgreSQL `ltree` & Row-Level Security policies (`apps/api/migrations/001_postgres_ltree_rls.sql` and `002_postgres_school_platform_rls.sql`).
5. Start with `docker compose --profile prod up -d --build`.

---

## Backups, Restore Rehearsal & Health Checks

- **Health Check:** Open `/healthz` or `/readyz` (or **Admin > System Status** in the app).
- **Encrypted Backup & Clean Restore Rehearsal:**
  ```bash
  PYTHONPATH="packages/engine:." python scripts/backup_and_restore_rehearsal.py
  ```
- **Export Everything / Delete Everything:** Available to the Head Teacher under **Admin > Operations & Backups**.
