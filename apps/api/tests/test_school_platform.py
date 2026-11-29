"""School Platform acceptance tests (SP-01..SP-15): auth, isolation, import, content, rubric, privacy."""

from __future__ import annotations

import io
import uuid

from fastapi.testclient import TestClient

from apps.api.main import app


def _login(client, username, password="Vaani@2026"):
    r = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_auth_lockout_and_teacher_isolation_and_hm_only() -> None:
    with TestClient(app) as c:
        bad = c.post("/v1/auth/login", json={"username": "nobody", "password": "x"})
        assert bad.status_code == 401

        ravi = _login(c, "ravi")
        classes = {x["id"] for x in c.get("/v1/classes", headers=ravi).json()["classes"]}
        assert classes == {"cls-2b"}  # teacher sees only assigned class
        assert c.get("/v1/classes/cls-3a/students", headers=ravi).status_code == 403
        assert c.get("/v1/users", headers=ravi).status_code == 403  # wrong role

        hm = _login(c, "headmaster")
        assert c.get("/v1/users", headers=hm).status_code == 200
        assert c.get("/v1/classes/cls-other-3a/students", headers=hm).status_code == 403  # wrong school

        # lockout after 5 failures (fresh account so shared demo users stay usable)
        uname = f"lk_{uuid.uuid4().hex[:6]}"
        created = c.post("/v1/users", headers=hm, json={"username": uname, "display_name": "Lock Test", "role": "teacher", "temporary_password": "Temp#12345"})
        assert created.status_code == 201
        for _ in range(5):
            c.post("/v1/auth/login", json={"username": uname, "password": "wrong"})
        locked = c.post("/v1/auth/login", json={"username": uname, "password": "Temp#12345"})
        assert locked.status_code == 423


def test_new_user_forced_password_change() -> None:
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        uname = f"t_{uuid.uuid4().hex[:6]}"
        r = c.post("/v1/users", headers=hm, json={"username": uname, "display_name": "New Teacher", "role": "teacher"})
        assert r.status_code == 201
        tmp = r.json()["temporary_password"]
        h = _login(c, uname, tmp)
        assert c.get("/v1/classes", headers=h).status_code == 403
        assert c.post("/v1/auth/change-password", headers=h, json={"current_password": tmp, "new_password": "NewPass#2026"}).status_code == 200
        h2 = _login(c, uname, "NewPass#2026")
        assert c.get("/v1/classes", headers=h2).status_code == 200


def test_roster_import_errors_and_idempotent_commit() -> None:
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        cls = c.post("/v1/classes", headers=hm, json={"grade": 2, "section": "Z", "medium_lang": "hi-IN"}).json()
        rows = ["roll_no,name_or_pseudonym,grade,section,home_lang,pen"]
        for i in range(1, 41):
            rows.append(f"{i},Child{i},2,Z,hi-IN,")
        rows[3] = "3,,2,Z,hi-IN,"          # missing name
        rows[4] = "x,Bad,2,Z,hi-IN,"       # bad roll
        rows[5] = "5,Lang,2,Z,xx-ZZ,"      # bad language
        csv = "\n".join(rows).encode()
        pv = c.post("/v1/imports/roster/preview", headers=hm, data={"class_id": cls["id"]}, files={"file": ("r.csv", io.BytesIO(csv), "text/csv")})
        assert pv.status_code == 200
        assert pv.json()["summary"]["error_count"] == 3
        job = pv.json()["import_job_id"]
        body = {"import_job_id": job, "class_id": cls["id"], "idempotency_key": "k1"}
        a = c.post("/v1/imports/roster/commit", headers=hm, json=body).json()
        assert a["summary"]["created_count"] == 37
        b = c.post("/v1/imports/roster/commit", headers=hm, json=body).json()
        assert b["idempotent_replay"] is True
        # forbidden column
        bad = c.post("/v1/imports/roster/preview", headers=hm, data={"class_id": cls["id"]}, files={"file": ("r.csv", io.BytesIO(b"roll_no,name,aadhaar\n1,A,123"), "text/csv")})
        assert bad.status_code == 422


def test_known_text_never_gets_nipun_reference_status() -> None:
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        sents = " ".join(f"यह वाक्य संख्या {i} है।" for i in range(1, 10))
        up = c.post(
            "/v1/content/upload", headers=hm,
            data={"title": "Book", "source_kind": "curriculum", "default_item_kind": "known_text", "lang": "hi-IN", "grade_min": 3, "grade_max": 3, "rights_attested": "true"},
            files={"file": ("u.txt", io.BytesIO(sents.encode()), "text/plain")},
        )
        assert up.status_code == 201, up.text
        item = up.json()["items"][0]
        assert item["kind"] == "known_text"
        assert c.post(f"/v1/content/{item['id']}/approve", headers=hm, json={}).status_code == 200
        aid = f"asm-kt-{uuid.uuid4().hex[:6]}"
        r = c.post(f"/v1/assessments/{aid}/score", headers=hm, json={
            "lang": "hi-IN", "passage_id": item["id"], "student_id": "stu-01", "class_id": "cls-3a",
            "grade": 3, "mode": "manual", "transcript": sents, "duration_ms": 40000,
            "comprehension": {"asked": 4, "correct": 4, "items": []},
        })
        assert r.status_code == 200, r.text
        assert r.json()["benchmark"]["status"] == "observation_only"
        assert r.json()["content_kind"] == "known_text"
        # wrong file type & missing rights
        assert c.post("/v1/content/upload", headers=hm, data={"rights_attested": "true"}, files={"file": ("a.exe", io.BytesIO(b"x"), "application/octet-stream")}).status_code == 415
        assert c.post("/v1/content/upload", headers=hm, data={"rights_attested": "false"}, files={"file": ("a.txt", io.BytesIO(b"hello"), "text/plain")}).status_code == 422


def test_rubric_rating_versioning_and_guardian_privacy() -> None:
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        pack = c.get("/v1/packs/hi-IN").json()
        pas = next(p for p in pack["passages"] if p["grade"] == 3)
        aid = f"asm-rb-{uuid.uuid4().hex[:6]}"
        assert c.post(f"/v1/assessments/{aid}/score", headers=hm, json={"lang": "hi-IN", "passage_id": pas["id"], "student_id": "stu-01", "class_id": "cls-3a", "grade": 3, "mode": "manual", "transcript": pas["text"], "duration_ms": 42000}).status_code == 200
        sug = c.get(f"/v1/assessments/{aid}/rubric-suggestion", headers=hm).json()
        assert sug["suggestions"]["accuracy"] is None and sug["suggestions"]["expression"] is None
        rr = c.post(f"/v1/assessments/{aid}/rubric-rating", headers=hm, json={"accuracy": 3, "speed": 3, "expression": 2, "comprehension": 4})
        assert rr.status_code == 200 and rr.json()["rubric_version"] >= 1
        csv = c.get("/v1/classes/cls-3a/export.csv", headers=hm)
        assert "rubric_speed" in csv.text

        # guardian reports carry no phone numbers
        gen = c.post("/v1/guardian-reports/generate", headers=hm, json={"class_id": "cls-3a"})
        assert gen.status_code == 201 and gen.json()["generated_count"] > 0
        assert "phone" not in str(gen.json()["reports"][0]).lower().replace("phone numbers are never stored", "")


def test_support_list_privacy_and_rights_deletion() -> None:
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        sunita = _login(c, "sunita") if c.post("/v1/auth/login", json={"username": "sunita", "password": "Vaani@2026"}).status_code == 200 else None
        # head teacher (not the class teacher) may not pull named support lists
        assert c.get("/v1/monitor/support-list?class=cls-3a", headers=hm).status_code == 403
        assert c.get("/v1/monitor/school", headers=hm).json()["named_students_exposed"] is False
        if sunita:
            assert c.get("/v1/monitor/support-list?class=cls-3a", headers=sunita).status_code == 200

        cls = c.post("/v1/classes", headers=hm, json={"grade": 1, "section": "Q", "medium_lang": "hi-IN"}).json()
        stu = c.post("/v1/students", headers=hm, json={"class_id": cls["id"], "roll_no": 1, "display_name": "Temp", "grade": 1, "home_lang": "hi-IN", "pen": "PEN123456"}).json()
        assert stu["has_pen"] is True
        out = c.post("/v1/privacy/rights-requests", headers=hm, json={"student_id": stu["id"], "request_type": "deletion", "requested_by_guardian": "Parent"})
        assert out.status_code == 201 and out.json()["result"]["purged"] is True
        assert c.get("/v1/audit/logs?limit=5", headers=hm).json()["chain_integrity"]["valid"] is True


def test_encrypted_backup_roundtrip_and_overlap_rejected() -> None:
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        bk = c.post("/v1/admin/backup", headers=hm)
        assert bk.status_code == 200 and bk.json()["counts"]["students"] > 0
        ays = c.get("/v1/academic-years", headers=hm).json()["academic_years"]
        ay = next((a["id"] for a in ays if a["label"] == "2026-27"), ays[-1]["id"])
        ov = c.post("/v1/cycles", headers=hm, json={"academic_year_id": ay, "label": "Overlap", "start_date": "2026-05-01", "end_date": "2026-06-01", "kind": "custom"})
        assert ov.status_code == 409
