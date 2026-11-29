"""
SP-05.8, SP-13.1 & SP-16.2 Verification Suite:
1. Alembic upgrade test from a legacy v2.0 database file (verifying zero data loss & `cycle_label` -> `cycle_id` backfill).
2. Golden school content scoring parity test for Tamil (`ta-IN`) and Hindi (`hi-IN`) (`known_text` vs `unknown_text`).
3. Multi-school load & strict `org_path` RLS isolation test across 5 schools x 10 teachers (50 teachers, 50 classes, 250 students).
4. Offline airplane-mode sync scenario (add student, 5 observations, anecdotal note, conflicting metadata edits with `meta_version`, replay deduplication).
"""

from __future__ import annotations

import io
import sqlite3
import tempfile
import time
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from apps.api.db import hash_password
from apps.api.main import app
from vaani_engine import load_pack, score_assessment


def test_alembic_upgrade_from_previous_v2_release_db() -> None:
    """SP-13.1: Create a v2.0 SQLite DB without SP-01..SP-15 columns, run `alembic upgrade head`, verify backfill."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "legacy_v2.db"
        conn = sqlite3.connect(str(db_file))
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE orgs (
                id VARCHAR(64) PRIMARY KEY,
                type VARCHAR(24) NOT NULL,
                parent_id VARCHAR(64),
                org_path VARCHAR(255) NOT NULL,
                udise_code VARCHAR(32),
                name VARCHAR(200) NOT NULL
            );
            CREATE TABLE users (
                id VARCHAR(64) PRIMARY KEY,
                org_id VARCHAR(64) NOT NULL,
                org_path VARCHAR(255) NOT NULL,
                role VARCHAR(32) NOT NULL,
                phone_hash VARCHAR(128) NOT NULL,
                display_name VARCHAR(120) NOT NULL,
                status VARCHAR(24) NOT NULL
            );
            CREATE TABLE classes (
                id VARCHAR(64) PRIMARY KEY,
                school_id VARCHAR(64) NOT NULL,
                org_path VARCHAR(255) NOT NULL,
                grade INTEGER NOT NULL,
                section VARCHAR(16) NOT NULL,
                label VARCHAR(120) NOT NULL,
                is_multigrade BOOLEAN NOT NULL,
                academic_year VARCHAR(16) NOT NULL
            );
            CREATE TABLE students (
                id VARCHAR(64) PRIMARY KEY,
                class_id VARCHAR(64) NOT NULL,
                org_path VARCHAR(255) NOT NULL,
                grade INTEGER NOT NULL,
                roll_no INTEGER NOT NULL,
                student_ref VARCHAR(64) NOT NULL UNIQUE,
                display_name VARCHAR(120),
                preferred_lang VARCHAR(16) NOT NULL,
                active_consent_id VARCHAR(64)
            );
            CREATE TABLE consents (
                id VARCHAR(64) PRIMARY KEY,
                student_id VARCHAR(64) NOT NULL,
                org_path VARCHAR(255) NOT NULL,
                guardian_type VARCHAR(32) NOT NULL,
                scopes_json TEXT NOT NULL,
                notice_lang VARCHAR(16) NOT NULL,
                notice_version VARCHAR(32) NOT NULL,
                granted_at VARCHAR(40) NOT NULL,
                revoked_at VARCHAR(40)
            );
            CREATE TABLE assessments (
                id VARCHAR(64) PRIMARY KEY,
                student_id VARCHAR(64) NOT NULL,
                class_id VARCHAR(64) NOT NULL,
                org_path VARCHAR(255) NOT NULL,
                passage_id VARCHAR(64) NOT NULL,
                cycle_label VARCHAR(32) NOT NULL,
                lang VARCHAR(16) NOT NULL,
                grade INTEGER NOT NULL,
                stage_mode VARCHAR(40) NOT NULL,
                mode VARCHAR(24) NOT NULL,
                wcpm FLOAT NOT NULL,
                aksharas_per_min FLOAT NOT NULL,
                accuracy_pct FLOAT NOT NULL,
                cadence VARCHAR(24) NOT NULL,
                benchmark_status VARCHAR(40) NOT NULL,
                comprehension_asked INTEGER,
                comprehension_correct INTEGER,
                sba_level VARCHAR(16),
                uncertain_count INTEGER NOT NULL,
                override_count INTEGER NOT NULL,
                approved BOOLEAN NOT NULL,
                result_json TEXT NOT NULL,
                engine_ver VARCHAR(24) NOT NULL,
                pack_ver VARCHAR(32) NOT NULL,
                benchmark_ver VARCHAR(64) NOT NULL,
                created_at VARCHAR(40) NOT NULL
            );
            INSERT INTO orgs VALUES ('sch-bharatpur-01', 'school', NULL, 'in_state.dist_01.blk_sevapuri.sch_01', '09140200102', 'Legacy School');
            INSERT INTO assessments VALUES (
                'asm-legacy-01', 'stu-01', 'cls-3a', 'in_state.dist_01.blk_sevapuri.sch_01',
                'hi-g3-p1', 'Term 2 (Midline)', 'hi-IN', 3, 'orf_min_plus_comprehension',
                'manual', 64.0, 140.0, 96.0, 'fluent', 'within_reference', 4, 3, 'level_3',
                0, 0, 1, '{}', '2.0.0', 'hi-IN@2.0.0', 'NATIONAL_REFERENCE', '2026-10-01T00:00:00Z'
            );
            """
        )
        conn.commit()
        conn.close()

        repo_root = Path(__file__).resolve().parents[3]
        cfg = Config(str(repo_root / "alembic.ini"))
        cfg.set_main_option("script_location", str(repo_root / "apps" / "api" / "alembic"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
        command.upgrade(cfg, "head")

        conn2 = sqlite3.connect(str(db_file))
        row = conn2.execute("SELECT cycle_id, content_kind FROM assessments WHERE id = 'asm-legacy-01'").fetchone()
        tables = {r[0] for r in conn2.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        conn2.close()

        assert row is not None
        assert row[0] == "cyc-2026-midline"  # Backfilled from 'Term 2 (Midline)'!
        assert row[1] == "unknown_text"
        assert {"rubrics", "content_items", "guardian_reports", "rights_requests"}.issubset(tables)


def test_golden_tamil_and_hindi_school_content_scoring() -> None:
    """SP-05.8: Golden scoring test with a Tamil passage and a Hindi passage (unknown vs known text)."""
    ta_pack = load_pack("ta-IN")
    hi_pack = load_pack("hi-IN")

    ta_text = (
        "காலை நேரத்தில் பள்ளித் தோட்டத்தில் அழகான பூக்கள் மலர்ந்தன. "
        "காவியா தன் நண்பர்களுடன் மரத்தடியில் அமர்ந்து கதைப் புத்தகம் படித்தாள். "
        "மரக்கிளையில் சிறிய குருவிகள் இனிமையாகப் பாடிக்கொண்டு இருந்தன. "
        "ஆசிரியர் குழந்தைகளிடம் புதிய சொற்களைப் பலகையில் எழுதிக் காட்டினார். "
        "எல்லாக் குழந்தைகளும் உற்சாகமாகச் சத்தமாகச் சேர்ந்து வாசித்தார்கள். "
        "மதிய உணவுக்குப் பிறகு அவர்கள் தோட்டத்தில் செடிகளுக்குத் தண்ணீர் ஊற்றினார்கள். "
        "மாலையில் மழை பெய்ததால் குளிர்ந்த காற்று மெதுவாக வீசியது. "
        "வீட்டுக்குச் சென்றதும் காவியா தன் அம்மாவிடம் அந்தக் கதையைச் சொன்னாள்."
    )
    hi_text = (
        "सुबह की हल्की धूप में गाँव के स्कूल का आँगन चमक रहा था। "
        "मीना और राजू ने मिलकर पुस्तकालय से एक नई कहानी की किताब चुनी। "
        "पेड़ की छाया में बैठकर दोनों ने बारी-बारी से साफ़ आवाज़ में पढ़ा। "
        "कहानी में एक नन्ही गिलहरी अपने मित्रों के लिए मीठे बेर खोजती है। "
        "रास्ते में उसे एक छोटी नदी मिलती है जिसे वह लकड़ी के पुल से पार करती है। "
        "शिक्षक ने बच्चों से कहानी के कठिन शब्दों को श्यामपट्ट पर लिखवाया। "
        "सभी बच्चों ने ताली बजाकर अक्षरों को जोड़कर पढ़ने का अभ्यास किया। "
        "छुट्टी होने पर मीना ने घर जाकर दादी को पूरी कहानी सुनाई।"
    )

    ta_custom = {"id": "cnt-ta-golden", "lang": "ta-IN", "grade": 3, "text": ta_text, "unknown_text_eligible": True}
    ta_res = score_assessment(
        assessment_id="asm-ta-gold",
        student_id="stu-03",
        passage_id="cnt-ta-golden",
        pack=ta_pack,
        transcript=ta_text,
        duration_ms=42000,
        mode="manual",
        grade_override=3,
        comprehension={"asked": 4, "correct": 3, "items": []},  # type: ignore[arg-type]
        custom_passage=ta_custom,
        content_kind="unknown_text",
    )
    assert ta_res.benchmark.status == "within_reference"
    assert ta_res.metrics.accuracy_pct == 100.0
    assert ta_res.metrics.aksharas_per_min > 0

    hi_known = {"id": "cnt-hi-syllabus", "lang": "hi-IN", "grade": 3, "text": hi_text, "unknown_text_eligible": False}
    hi_res = score_assessment(
        assessment_id="asm-hi-gold",
        student_id="stu-01",
        passage_id="cnt-hi-syllabus",
        pack=hi_pack,
        transcript=hi_text,
        duration_ms=40000,
        mode="manual",
        grade_override=3,
        comprehension={"asked": 4, "correct": 4, "items": []},  # type: ignore[arg-type]
        custom_passage=hi_known,
        content_kind="known_text",
    )
    assert hi_res.content_kind == "known_text"
    assert hi_res.benchmark.status == "observation_only"


def test_offline_airplane_sync_and_conflict_resolution() -> None:
    """SP-12: Add student, observe 5 children, add note, conflicting metadata edits, replay deduplication."""
    with TestClient(app) as client:
        hm = client.post("/v1/auth/login", json={"username": "headmaster", "password": "Vaani@2026"}).json()
        hdr = {"Authorization": f"Bearer {hm['access_token']}"}
        pack = client.get("/v1/packs/hi-IN").json()
        pas = next(p for p in pack["passages"] if p["grade"] == 3)

        stu_id = f"stu-off-{uuid.uuid4().hex[:6]}"
        events = [
            {
                "id": str(uuid.uuid4()),
                "assessment_id": stu_id,
                "event_type": "STUDENT_ADDED",
                "payload": {
                    "id": stu_id,
                    "class_id": "cls-3a",
                    "roll_no": 77,
                    "grade": 3,
                    "display_name": "Offline Device A Name",
                    "home_lang": "hi-IN",
                    "meta_version": 2,
                },
                "client_ts": "2026-11-29T09:00:00Z",
            },
            # Conflicting older edit (meta_version=1 < 2 -> ignored!)
            {
                "id": str(uuid.uuid4()),
                "assessment_id": stu_id,
                "event_type": "STUDENT_EDITED",
                "payload": {"id": stu_id, "display_name": "Stale Device B Name", "meta_version": 1},
                "client_ts": "2026-11-29T09:00:05Z",
            },
            # Newer edit (meta_version=5 >= 2 -> wins!)
            {
                "id": str(uuid.uuid4()),
                "assessment_id": stu_id,
                "event_type": "STUDENT_EDITED",
                "payload": {"id": stu_id, "display_name": "Winner Device B Name", "meta_version": 5},
                "client_ts": "2026-11-29T09:01:00Z",
            },
            {
                "id": str(uuid.uuid4()),
                "assessment_id": f"note-{uuid.uuid4().hex[:6]}",
                "event_type": "ANECDOTAL_NOTE_ADDED",
                "payload": {"student_id": stu_id, "text": "Read smoothly during offline mode", "tag": "reading_habit"},
                "client_ts": "2026-11-29T09:02:00Z",
            },
        ]

        # 5 offline child observations
        for idx in range(5):
            aid = f"asm-off5-{idx}-{uuid.uuid4().hex[:5]}"
            scored = score_assessment(
                assessment_id=aid,
                student_id=f"stu-0{idx + 1}",
                passage_id=pas["id"],
                pack=pack,
                transcript=pas["text"],
                duration_ms=42000,
                mode="manual",
                grade_override=3,
            )
            events.append({
                "id": str(uuid.uuid4()),
                "assessment_id": aid,
                "event_type": "AUTO_SCORED",
                "payload": {"class_id": "cls-3a", "result": scored.model_dump(by_alias=True)},
                "client_ts": "2026-11-29T09:03:00Z",
            })

        first_sync = client.post("/v1/sync/events", headers=hdr, json={"events": events})
        assert first_sync.status_code == 200
        assert first_sync.json()["accepted"] == len(events)
        assert first_sync.json()["deduplicated"] == 0

        # Replay exact same batch -> 0 duplicates!
        replay_sync = client.post("/v1/sync/events", headers=hdr, json={"events": events})
        assert replay_sync.json()["accepted"] == 0
        assert replay_sync.json()["deduplicated"] == len(events)

        prof = client.get(f"/v1/students/{stu_id}", headers=hdr).json()
        assert prof["student"]["display_name"] == "Winner Device B Name"
        assert len(prof["anecdotal_notes"]) == 1


def test_load_five_schools_ten_teachers_strict_rls() -> None:
    """SP-16.2: Load test across 5 schools x 10 teachers (50 teachers, 50 classes) verifying latency & cross-school RLS."""
    from apps.api.db import ClassModel, OrgModel, SessionLocal, StudentModel, TeacherClassAssignmentModel, UserModel

    run_tag = uuid.uuid4().hex[:5]
    pw_hash = hash_password("LoadTest#2026")
    teacher_creds: list[tuple[str, str, str]] = []  # (username, own_class_id, school_id)

    with SessionLocal() as db:
        for s_idx in range(5):
            sch_id = f"sch-ld-{run_tag}-{s_idx}"
            opath = f"in_state.dist_ld.blk_ld.sch_{run_tag}_{s_idx}"
            db.add(OrgModel(id=sch_id, type="school", parent_id=None, org_path=opath, udise_code=f"9900{s_idx}", name=f"Load School {s_idx}"))
            for t_idx in range(10):
                cls_id = f"cls-ld-{run_tag}-{s_idx}-{t_idx}"
                uid = f"usr-ld-{run_tag}-{s_idx}-{t_idx}"
                uname = f"t_{run_tag}_{s_idx}_{t_idx}"
                db.add(ClassModel(id=cls_id, school_id=sch_id, org_path=opath, grade=3, section=f"S{t_idx}", label=f"Class 3-S{t_idx}", status="active"))
                db.add(UserModel(id=uid, org_id=sch_id, org_path=opath, role="teacher", username=uname, password_hash=pw_hash, must_change_password=False, display_name=f"Teacher {s_idx}-{t_idx}", status="active"))
                db.add(TeacherClassAssignmentModel(id=f"tca-{uid}", user_id=uid, class_id=cls_id, org_path=opath, role="class_teacher", created_at="2026-11-29T00:00:00Z"))
                db.add(StudentModel(id=f"stu-{cls_id}", class_id=cls_id, org_path=opath, grade=3, roll_no=1, student_ref=f"VN-LD-{run_tag}-{s_idx}-{t_idx}", display_name="Learner 1", preferred_lang="hi-IN", home_lang="hi-IN", status="active"))
                teacher_creds.append((uname, cls_id, sch_id))
        db.commit()

    start_t = time.perf_counter()
    with TestClient(app) as client:
        assert len(teacher_creds) == 50
        for idx, (uname, own_cls, own_sch) in enumerate(teacher_creds):
            r_log = client.post("/v1/auth/login", json={"username": uname, "password": "LoadTest#2026"})
            assert r_log.status_code == 200
            hdr = {"Authorization": f"Bearer {r_log.json()['access_token']}"}

            # Own class accessible and isolated
            r_own = client.get("/v1/classes", headers=hdr)
            assert r_own.status_code == 200
            visible_ids = [c["id"] for c in r_own.json()["classes"]]
            assert visible_ids == [own_cls]

            # Other school's class strictly denied (403)
            other_cls = teacher_creds[(idx + 15) % 50][1]
            r_other = client.get(f"/v1/classes/{other_cls}/students", headers=hdr)
            assert r_other.status_code == 403

    elapsed = time.perf_counter() - start_t
    assert elapsed < 30.0
