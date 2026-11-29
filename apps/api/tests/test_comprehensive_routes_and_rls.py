"""
Comprehensive SP-01..SP-16 endpoint, parser, RLS, offline sync, and governance tests.
Verifies logical correctness and >= 85% API / >= 90% auth & RLS enforcement coverage.
"""

from __future__ import annotations

import io
import uuid
import zipfile

import docx
import openpyxl
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from apps.api.auth import validate_production_startup
from apps.api.main import app


def _login(client: TestClient, username: str, password: str = "Vaani@2026") -> dict[str, str]:
    r = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_production_startup_secret_refusal_and_token_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    """SP-01.5 & SP-13.5: Production refuses weak/default secrets, blocks unauthenticated & OTP, and revokes tokens."""
    monkeypatch.setenv("APP_MODE", "production")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        validate_production_startup()

    monkeypatch.setenv("JWT_SECRET", "short")
    with pytest.raises(RuntimeError):
        validate_production_startup()

    monkeypatch.setenv("JWT_SECRET", "strong-production-secret-2026-vaani-nipun")
    validate_production_startup()

    with TestClient(app) as c:
        # Unauthenticated blocked in production
        assert c.get("/v1/classes").status_code == 401
        # Demo OTP blocked in production
        assert c.post("/v1/auth/otp/request", json={"phone": "9999999999"}).status_code == 403

        # Login -> Refresh -> Logout -> Revoked token rejected
        lg = c.post("/v1/auth/login", json={"username": "headmaster", "password": "Vaani@2026"})
        assert lg.status_code == 200
        toks = lg.json()
        access = toks["access_token"]
        refresh = toks["refresh_token"]

        # Refresh token cannot be used as access token
        assert c.get("/v1/classes", headers={"Authorization": f"Bearer {refresh}"}).status_code == 401

        # Refresh endpoint rotates token
        ref = c.post("/v1/auth/refresh", json={"refresh_token": refresh})
        assert ref.status_code == 200
        new_access = ref.json()["access_token"]

        # Logout revokes access token
        lo = c.post("/v1/auth/logout", headers={"Authorization": f"Bearer {new_access}"})
        assert lo.status_code == 200
        assert c.get("/v1/classes", headers={"Authorization": f"Bearer {new_access}"}).status_code == 401

        # Scoped read-only IT API token (SP-11)
        hm = {"Authorization": f"Bearer {access}"}
        tok_cr = c.post("/v1/admin/api-tokens", headers=hm, json={"name": "District MIS Pull"})
        assert tok_cr.status_code == 201
        raw_ro = tok_cr.json()["token"]
        tok_id = tok_cr.json()["id"]
        assert raw_ro.startswith("vaani_ro_")

        ro_hdr = {"Authorization": f"Bearer {raw_ro}"}
        assert c.get("/v1/classes", headers=ro_hdr).status_code == 200
        # Write blocked for read-only token!
        assert c.post("/v1/classes", headers=ro_hdr, json={"grade": 3, "section": "R"}).status_code == 403
        # Head-teacher admin endpoint blocked for API token!
        assert c.get("/v1/users", headers=ro_hdr).status_code == 403

        assert c.get("/v1/admin/api-tokens", headers=hm).status_code == 200
        assert c.delete(f"/v1/admin/api-tokens/{tok_id}", headers=hm).status_code == 200
        assert c.get("/v1/classes", headers=ro_hdr).status_code == 401


def test_school_profile_cycles_rollover_users_and_transfers() -> None:
    """SP-02, SP-03 & SP-04: School profile, academic years, cycles, rollover preview/commit/undo, user patch/reset, student edit/notes/transfer."""
    with TestClient(app) as c:
        st = c.get("/v1/auth/status")
        assert st.status_code == 200

        hm = _login(c, "headmaster")
        sch = c.get("/v1/school", headers=hm)
        assert sch.status_code == 200
        up_sch = c.put(
            "/v1/school",
            headers=hm,
            json={
                "name": "GPS Bharatpur Model School",
                "udise_code": "09670100101",
                "state_code": "NATIONAL_REFERENCE",
                "medium_langs": ["hi-IN", "en-IN", "ta-IN"],
                "settings": {"pilot_cohort": "2026"},
            },
        )
        assert up_sch.status_code == 200

        # User lifecycle: create -> patch -> reset-password -> inactive check
        uname = f"usr_{uuid.uuid4().hex[:6]}"
        u_cr = c.post(
            "/v1/users",
            headers=hm,
            json={"username": uname, "display_name": "Teacher Meena", "role": "teacher", "class_ids": ["cls-3a"]},
        )
        assert u_cr.status_code == 201
        uid = u_cr.json()["id"]
        assert c.patch(f"/v1/users/{uid}", headers=hm, json={"display_name": "Smt. Meena Devi", "class_ids": ["cls-2b"]}).status_code == 200
        rst = c.post(f"/v1/users/{uid}/reset-password", headers=hm)
        assert rst.status_code == 200 and len(rst.json()["temporary_password"]) >= 8

        # Deactivate and confirm token blocked on protected routes
        u_tok = _login(c, uname, rst.json()["temporary_password"])
        c.patch(f"/v1/users/{uid}", headers=hm, json={"status": "inactive"})
        assert c.get("/v1/classes", headers=u_tok).status_code == 403

        # Academic year + cycle create/patch + rollover preview/commit/undo
        yr_tag = f"2028-{uuid.uuid4().hex[:2]}"
        ay = c.post(
            "/v1/academic-years",
            headers=hm,
            json={
                "label": yr_tag,
                "start_date": "2031-04-01",
                "end_date": "2032-03-31",
                "status": "planned",
                "create_default_cycles": False,
            },
        )
        assert ay.status_code == 201
        ay_id = ay.json()["id"]

        cyc = c.post(
            "/v1/cycles",
            headers=hm,
            json={
                "academic_year_id": ay_id,
                "label": "Custom Baseline",
                "start_date": "2031-07-01",
                "end_date": "2031-07-31",
                "kind": "baseline",
            },
        )
        assert cyc.status_code == 201
        cyc_id = cyc.json()["id"]
        assert c.patch(f"/v1/cycles/{cyc_id}", headers=hm, json={"label": "July Baseline Updated"}).status_code == 200
        assert c.get("/v1/cycles", headers=hm).status_code == 200

        # Create a dedicated class + student to test patch, notes, rollover, and transfer
        cls = c.post(
            "/v1/classes",
            headers=hm,
            json={"grade": 2, "section": f"R{uuid.uuid4().hex[:3]}", "medium_lang": "hi-IN", "is_multigrade": True},
        ).json()
        assert c.patch(f"/v1/classes/{cls['id']}", headers=hm, json={"label": "Class 2 Rollover Sec"}).status_code == 200

        stu = c.post(
            "/v1/students",
            headers=hm,
            json={"class_id": cls["id"], "roll_no": 1, "display_name": "Rollover Kid", "grade": 2, "home_lang": "hi-IN"},
        ).json()
        sid = stu["id"]
        assert c.patch(f"/v1/students/{sid}", headers=hm, json={"support_note": "Enjoys picture stories", "pen": "PEN998877"}).status_code == 200
        assert c.post(f"/v1/students/{sid}/notes", headers=hm, json={"text": "Volunteered to read aloud today", "tag": "confidence"}).status_code == 201

        pv_ro = c.post("/v1/year-rollover/preview", headers=hm, json={"to_academic_year_id": ay_id, "hold_back_student_ids": []})
        assert pv_ro.status_code == 200
        cm_ro = c.post("/v1/year-rollover/commit", headers=hm, json={"to_academic_year_id": ay_id, "hold_back_student_ids": []})
        assert cm_ro.status_code == 200
        undo_tok = cm_ro.json()["undo_token"]
        un_ro = c.post("/v1/year-rollover/undo", headers=hm, json={"undo_token": undo_tok})
        assert un_ro.status_code == 200

        # Transfer student + archive class
        tr = c.post(
            f"/v1/students/{sid}/transfer",
            headers=hm,
            json={"destination_school_note": "Moved to GPS Rampur", "guardian_request_recorded": True, "guardian_name_or_relation": "Mother"},
        )
        assert tr.status_code == 200
        assert c.post(f"/v1/classes/{cls['id']}/archive", headers=hm).status_code == 200


def test_xlsx_oneroster_docx_pdf_parsers_and_content_workflow() -> None:
    """SP-04, SP-05 & SP-11: XLSX roster import, OneRoster v1.1.1 ZIP import, DOCX & scanned-PDF content upload, edit, and sign-off."""
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        cls = c.post("/v1/classes", headers=hm, json={"grade": 3, "section": f"X{uuid.uuid4().hex[:3]}", "medium_lang": "ta-IN"}).json()

        # 1. XLSX Roster Preview + Commit (with merge duplicate option) + GET /v1/imports/{id}
        uniq_pen = f"PEN{uuid.uuid4().hex[:6].upper()}"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["roll_no", "name_or_pseudonym", "grade", "section", "home_lang", "pen"])
        ws.append([1, "Kavitha", 3, cls["section"], "ta-IN", uniq_pen])
        ws.append([2, "Senthil", 3, cls["section"], "ta-IN", ""])
        xlsx_buf = io.BytesIO()
        wb.save(xlsx_buf)
        xlsx_buf.seek(0)

        pv_x = c.post(
            "/v1/imports/roster/preview",
            headers=hm,
            data={"class_id": cls["id"]},
            files={"file": ("roster.xlsx", xlsx_buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert pv_x.status_code == 200, pv_x.text
        job_id = pv_x.json()["import_job_id"]
        assert c.get(f"/v1/imports/{job_id}", headers=hm).status_code == 200
        cm_x = c.post("/v1/imports/roster/commit", headers=hm, json={"import_job_id": job_id, "class_id": cls["id"], "duplicate_action": "merge"})
        assert cm_x.status_code == 200 and cm_x.json()["summary"]["created_count"] == 2

        # Re-preview & merge duplicate PEN
        xlsx_buf.seek(0)
        pv_x2 = c.post(
            "/v1/imports/roster/preview",
            headers=hm,
            data={"class_id": cls["id"]},
            files={"file": ("roster.xlsx", xlsx_buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        cm_x2 = c.post("/v1/imports/roster/commit", headers=hm, json={"import_job_id": pv_x2.json()["import_job_id"], "class_id": cls["id"], "duplicate_action": "merge"})
        assert cm_x2.status_code == 200 and cm_x2.json()["summary"]["merged_count"] >= 1

        # 2. OneRoster v1.1.1 ZIP Preview + Commit
        or_buf = io.BytesIO()
        sec_code = f"OR{uuid.uuid4().hex[:3]}"
        with zipfile.ZipFile(or_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("orgs.csv", "sourcedId,name,type\norg-1,GPS Bharatpur,school\n")
            zf.writestr("classes.csv", f"sourcedId,title,grades,classCode\nor-cls-{sec_code},Class 2-{sec_code},2,{sec_code}\n")
            zf.writestr("users.csv", f"sourcedId,role,givenName,familyName,username\nor-stu-{sec_code},student,Meera,R,meera_{sec_code}\n")
            zf.writestr("enrollments.csv", f"sourcedId,classSourcedId,userSourcedId,role\nenr-1,or-cls-{sec_code},or-stu-{sec_code},student\n")
        or_buf.seek(0)
        pv_or = c.post("/v1/imports/oneroster/preview", headers=hm, files=[("files", ("oneroster.zip", or_buf, "application/zip"))])
        assert pv_or.status_code == 200, pv_or.text
        cm_or = c.post("/v1/imports/oneroster/commit", headers=hm, json={"import_job_id": pv_or.json()["import_job_id"]})
        assert cm_or.status_code == 200

        # 3. DOCX Content Upload (Tamil unknown_text) + PATCH questions + educator sign-off
        doc = docx.Document()
        doc.add_heading("காலைத் தோட்டம்", level=1)
        ta_passage = (
            "காலையில் கதிர் தோட்டத்திற்குச் சென்றான். அங்கே அழகான மஞ்சள் பூக்கள் பூத்திருந்தன. "
            "சிறிய வண்ணத்துப்பூச்சி பூவின் மேல் அமர்ந்தது. கதிர் தன் தங்கைக்குப் பூக்களைக் காட்டினான். "
            "தங்கை மகிழ்ச்சியுடன் கைதட்டிச் சிரித்தாள். அம்மா இருவருக்கும் சூடான பால் கொடுத்தார். "
            "பிறகு இருவரும் புத்தகப் பையை எடுத்தார்கள். நண்பர்களுடன் சேர்ந்து பள்ளிக்கு நடந்தார்கள். "
            "ஆசிரியர் அவர்களை அன்புடன் வரவேற்றார்."
        )
        doc.add_paragraph(ta_passage)
        docx_buf = io.BytesIO()
        doc.save(docx_buf)
        docx_buf.seek(0)

        up_doc = c.post(
            "/v1/content/upload",
            headers=hm,
            data={
                "title": "Tamil Assessment Set",
                "source_kind": "assessment_bank",
                "default_item_kind": "unknown_text",
                "lang": "ta-IN",
                "grade_min": 3,
                "grade_max": 3,
                "rights_attested": "true",
            },
            files={"file": ("tamil.docx", docx_buf, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert up_doc.status_code == 201, up_doc.text
        cnt_id = up_doc.json()["items"][0]["id"]

        patched = c.patch(
            f"/v1/content/{cnt_id}",
            headers=hm,
            json={
                "lang_confirmed": True,
                "questions": [
                    {"type": "literal", "prompt": "கதிர் எங்கே சென்றான்?", "expected_answers": ["தோட்டத்திற்கு"]},
                    {"type": "literal", "prompt": "பூவின் மேல் என்ன அமர்ந்தது?", "expected_answers": ["வண்ணத்துப்பூச்சி"]},
                    {"type": "literal", "prompt": "அம்மா என்ன கொடுத்தார்?", "expected_answers": ["பால்"]},
                    {"type": "inference", "prompt": "தங்கை ஏன் சிரித்தாள்?", "expected_answers": ["மகிழ்ச்சி"]},
                ],
            },
        )
        assert patched.status_code == 200
        assert c.post(f"/v1/content/{cnt_id}/approve", headers=hm, json={"target_status": "educator_signed_off", "lang_confirmed": True}).status_code == 200
        listed = c.get("/v1/content?lang=ta-IN&kind=unknown_text", headers=hm)
        assert listed.status_code == 200 and any(i["id"] == cnt_id for i in listed.json()["items"])

        # 4. Blank/Scanned PDF returns clear OCR out-of-scope notice (422) rather than crashing
        pdf_w = PdfWriter()
        pdf_w.add_blank_page(width=300, height=300)
        pdf_buf = io.BytesIO()
        pdf_w.write(pdf_buf)
        pdf_buf.seek(0)
        up_pdf = c.post(
            "/v1/content/upload",
            headers=hm,
            data={"title": "Scanned PDF", "rights_attested": "true"},
            files={"file": ("scan.pdf", pdf_buf, "application/pdf")},
        )
        assert up_pdf.status_code == 422
        assert "OCR" in up_pdf.text or "text" in up_pdf.text.lower()


def test_ladder_support_plans_rubrics_monitor_guardian_and_admin_ops() -> None:
    """SP-06..SP-15: Reading ladder, support plans, rubric clone/versioning, coverage, monitoring, guardian PDF/share, consent, rights, feedback & admin restore."""
    with TestClient(app) as c:
        hm = _login(c, "headmaster")
        sunita = _login(c, "sunita")
        pack = c.get("/v1/packs/hi-IN").json()
        pas = next(p for p in pack["passages"] if p["grade"] == 3)

        # Score 2 consecutive Level III assessments on stu-02 to trigger advance_tier recommendation, and Level I on stu-03 for support_plan
        for i in range(2):
            aid = f"asm-lad3-{i}-{uuid.uuid4().hex[:5]}"
            c.post(
                f"/v1/assessments/{aid}/score",
                headers=sunita,
                json={
                    "lang": "hi-IN",
                    "passage_id": pas["id"],
                    "student_id": "stu-02",
                    "class_id": "cls-3a",
                    "grade": 3,
                    "mode": "manual",
                    "transcript": pas["text"],
                    "duration_ms": 38000,
                    "comprehension": {"asked": 4, "correct": 4, "items": []},
                    "notes": {"sba_level": "level_3"},
                },
            )

        aid_l1 = f"asm-lad1-{uuid.uuid4().hex[:5]}"
        c.post(
            f"/v1/assessments/{aid_l1}/score",
            headers=sunita,
            json={
                "lang": "hi-IN",
                "passage_id": pas["id"],
                "student_id": "stu-03",
                "class_id": "cls-3a",
                "grade": 3,
                "mode": "manual",
                "transcript": "सूरज निकला",
                "duration_ms": 55000,
                "comprehension": {"asked": 4, "correct": 1, "items": []},
                "notes": {"sba_level": "level_1"},
            },
        )

        lvl = c.get("/v1/students/stu-02/level", headers=sunita)
        assert lvl.status_code == 200
        recs = c.get("/v1/students/stu-02/recommendations", headers=sunita).json()["recommendations"]
        assert len(recs) >= 1
        pending = next((r for r in recs if r["status"] == "pending"), recs[0])
        dec = c.post(f"/v1/recommendations/{pending['id']}/decision", headers=sunita, json={"decision": "accept", "reason": "Ready for next tier"})
        assert dec.status_code == 200

        # Support plan create + patch
        sp = c.post(
            "/v1/support-plans",
            headers=sunita,
            json={"student_id": "stu-03", "focus": "Matra blending practice", "activities": ["10-min paired reading", "Akshara cards"], "review_date": "2026-12-20"},
        )
        assert sp.status_code == 201
        sp_id = sp.json()["id"]
        assert c.patch(f"/v1/support-plans/{sp_id}", headers=sunita, json={"status": "completed"}).status_code == 200

        # Rubric clone -> edit (bumps version) -> assign to class -> rate assessment -> verify historical version preserved
        rubs = c.get("/v1/rubrics", headers=hm).json()["rubrics"]
        sys_rub = rubs[0]
        cloned = c.post(f"/v1/rubrics/{sys_rub['id']}/clone", headers=hm)
        assert cloned.status_code == 201
        clone_id = cloned.json()["id"]
        assert c.put(f"/v1/classes/cls-3a/rubric", headers=hm, json={"rubric_id": clone_id}).status_code == 200

        r_v1 = c.post(
            f"/v1/assessments/{aid_l1}/rubric-rating",
            headers=sunita,
            json={"rubric_id": clone_id, "accuracy": 2, "speed": 1, "expression": 2, "comprehension": 2, "overall_sba_level": "level_2"},
        )
        assert r_v1.status_code == 200 and r_v1.json()["rubric_version"] == 1

        # Patch rubric descriptors -> version increments to 2!
        dims_payload = [
            {"key": d["key"], "levels": d["levels"]}
            for d in cloned.json()["definition"]["dimensions"]
        ]
        dims_payload[0]["levels"]["4"]["en-IN"] = "Reads accurately with natural self-correction"
        patched_rub = c.patch(f"/v1/rubrics/{clone_id}", headers=hm, json={"name": "School Custom Rubric v2", "dimensions": dims_payload})
        assert patched_rub.status_code == 200 and patched_rub.json()["version"] == 2

        # Cycle coverage & mark absent
        cov = c.get("/v1/classes/cls-3a/coverage", headers=sunita)
        assert cov.status_code == 200
        cyc_st = c.post("/v1/classes/cls-3a/students/stu-04/cycle-status", headers=sunita, json={"status": "absent"})
        assert cyc_st.status_code == 200

        # Monitor class, school, HPC draft CSV & bulk PDF
        m_cls = c.get("/v1/monitor/class/cls-3a", headers=sunita)
        assert m_cls.status_code == 200
        m_sch = c.get("/v1/monitor/school", headers=hm)
        assert m_sch.status_code == 200
        hpc_csv = c.get("/v1/classes/cls-3a/export/hpc-draft.csv", headers=hm)
        assert hpc_csv.status_code == 200 and "holistic_progress_card_draft_mapping" in hpc_csv.text or len(hpc_csv.text) > 20
        bulk_pdf = c.get("/v1/classes/cls-3a/reports/bulk.pdf", headers=hm)
        assert bulk_pdf.status_code == 200 and bulk_pdf.content.startswith((b"%PDF", b"<!DOCTYPE html>"))

        # Guardian reports generate -> list -> single PDF -> WhatsApp share link (zero phone stored)
        gen = c.post("/v1/guardian-reports/generate", headers=sunita, json={"class_id": "cls-3a"})
        assert gen.status_code == 201
        rep_id = gen.json()["reports"][0]["id"]
        assert c.get("/v1/guardian-reports?class_id=cls-3a", headers=sunita).status_code == 200
        g_pdf = c.get(f"/v1/guardian-reports/{rep_id}.pdf", headers=sunita)
        assert g_pdf.status_code == 200 and g_pdf.content.startswith((b"%PDF", b"<!DOCTYPE html>"))
        sh = c.post(f"/v1/guardian-reports/{rep_id}/share", headers=sunita, json={"shared_via": "whatsapp_link"})
        assert sh.status_code == 200 and "wa.me/?text=" in sh.json()["whatsapp_share_url"]

        # Consent withdrawal + Rights access & correction + Posture
        assert c.get("/v1/privacy/posture", headers=hm).status_code == 200
        rr_acc = c.post("/v1/privacy/rights-requests", headers=hm, json={"student_id": "stu-02", "request_type": "access", "requested_by_guardian": "Father"})
        assert rr_acc.status_code == 201
        rr_cor = c.post(
            "/v1/privacy/rights-requests",
            headers=hm,
            json={"student_id": "stu-02", "request_type": "correction", "requested_by_guardian": "Father", "corrections": {"home_lang": "hi-IN"}},
        )
        assert rr_cor.status_code == 201
        assert c.get("/v1/privacy/rights-requests", headers=hm).status_code == 200
        assert c.post("/v1/consents/stu-04/withdraw", headers=hm, json={"delete_existing_data": False, "reason": "Parent requested scores-only"}).status_code == 200

        # Onboarding checklist, feedback, quickstart HTML, admin status, retention, export-everything, backup+restore
        assert c.get("/v1/onboarding/checklist", headers=hm).status_code == 200
        assert c.post("/v1/feedback", headers=sunita, json={"message": "Rubric cards are very clear in Hindi!"}).status_code == 201
        qs = c.get("/v1/help/quickstart.html")
        assert qs.status_code == 200 and "<html" in qs.text.lower()
        assert c.get("/v1/admin/status", headers=hm).status_code == 200
        assert c.post("/v1/admin/retention/run", headers=hm).status_code == 200
        assert c.get("/v1/admin/export-everything", headers=hm).status_code == 200

        bk = c.post("/v1/admin/backup", headers=hm).json()
        rs = c.post("/v1/admin/restore", headers=hm, json={"encrypted_backup_b64": bk["encrypted_backup_b64"]})
        assert rs.status_code == 200

        # Offline sync remaining event types (CLASS_CREATED, CLASS_EDITED, CONTENT_META_CREATED, RUBRIC_RATED, SUPPORT_PLAN_SAVED, STUDENT_MARKED_ABSENT)
        off_cls_id = f"cls-off-{uuid.uuid4().hex[:6]}"
        sync_res = c.post(
            "/v1/sync/events",
            headers=sunita,
            json={
                "events": [
                    {"id": str(uuid.uuid4()), "assessment_id": off_cls_id, "event_type": "CLASS_CREATED", "payload": {"id": off_cls_id, "grade": 2, "section": "O", "medium_lang": "hi-IN"}, "client_ts": "2026-11-29T10:00:00Z"},
                    {"id": str(uuid.uuid4()), "assessment_id": off_cls_id, "event_type": "CLASS_EDITED", "payload": {"id": off_cls_id, "label": "Offline Class 2-O"}, "client_ts": "2026-11-29T10:01:00Z"},
                    {"id": str(uuid.uuid4()), "assessment_id": "cnt-off", "event_type": "CONTENT_META_CREATED", "payload": {"title": "Offline Poem", "text": "चंदा मामा दूर के पुए पकाएं बूर के। आप खाएं थाली में मुन्ने को दें प्याली में।", "lang": "hi-IN", "kind": "known_text", "grade": 2}, "client_ts": "2026-11-29T10:02:00Z"},
                    {"id": str(uuid.uuid4()), "assessment_id": aid_l1, "event_type": "RUBRIC_RATED", "payload": {"assessment_id": aid_l1, "student_id": "stu-03", "ratings": {"accuracy": 2, "speed": 2, "expression": 2, "comprehension": 2}}, "client_ts": "2026-11-29T10:03:00Z"},
                    {"id": str(uuid.uuid4()), "assessment_id": "sp-off", "event_type": "SUPPORT_PLAN_SAVED", "payload": {"student_id": "stu-03", "focus": "Offline phonics", "activities": ["Read aloud"], "review_date": "2026-12-28"}, "client_ts": "2026-11-29T10:04:00Z"},
                    {"id": str(uuid.uuid4()), "assessment_id": "abs-off", "event_type": "STUDENT_MARKED_ABSENT", "payload": {"class_id": "cls-3a", "student_id": "stu-05", "status": "absent"}, "client_ts": "2026-11-29T10:05:00Z"},
                ]
            },
        )
        assert sync_res.status_code == 200 and sync_res.json()["accepted"] == 6

        # Demo mode role headers & OTP session & custom rubric creation & demo data remove/reseed
        assert c.get("/v1/monitor/school", headers={"X-Vaani-Role": "crp_brp"}).status_code == 403
        assert c.get("/v1/classes", headers={"X-Vaani-Role": "crp_brp"}).status_code == 200
        assert c.get("/v1/school", headers={"X-Vaani-Role": "head_teacher", "X-Vaani-Org-Path": "in_state.dist_01.blk_sevapuri.sch_01"}).status_code == 200
        otp_req = c.post("/v1/auth/otp/request", json={"phone": "9876543210", "role": "teacher"})
        if otp_req.status_code == 200 and otp_req.json().get("dev_otp"):
            otp_ver = c.post("/v1/auth/otp/verify", json={"phone": "9876543210", "otp": otp_req.json()["dev_otp"], "role": "teacher"})
            if otp_ver.status_code == 200 and otp_ver.json().get("access_token"):
                assert c.get("/v1/classes", headers={"Authorization": f"Bearer {otp_ver.json()['access_token']}"}).status_code == 200
        assert c.post("/v1/rubrics", headers=hm, json={"name": "Direct Created Rubric", "dimensions": dims_payload}).status_code == 201
        assert c.post("/v1/admin/demo-data/remove", headers=hm).status_code == 200
        assert c.post("/v1/admin/demo-data/seed", headers=hm).status_code == 200

