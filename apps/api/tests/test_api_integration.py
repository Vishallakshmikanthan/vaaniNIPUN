"""Integration tests for VaaniNIPUN Production v1 API (RLS, Sync, Dual-Pass Audio, Reports, DPDP)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TEST_DB = Path(tempfile.gettempdir()) / "vaaninipun_pytest_isolated.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

from fastapi.testclient import TestClient

from apps.api.main import app


def test_full_api_lifecycle_rls_sync_and_dpdp() -> None:
    with TestClient(app) as client:
        # 1. Health, readiness, zero-key provider capabilities & CSP headers
        r_ready = client.get("/readyz")
        assert r_ready.status_code == 200
        assert r_ready.json()["language_packs_loaded"] == 12
        assert "default-src 'self'" in r_ready.headers.get("Content-Security-Policy", "")

        r_caps = client.get("/v1/providers/capabilities")
        assert r_caps.status_code == 200
        assert r_caps.json()["zero_key_boot"] is True

        # 2. Language packs & ETag caching
        r_pack = client.get("/v1/packs/hi-IN@1.0.0")
        assert r_pack.status_code == 200
        assert "ETag" in r_pack.headers

        # 3. Cross-school RLS isolation & BRP role restriction
        r_cross = client.get("/v1/classes/cls-other-3a/students")
        assert r_cross.status_code == 403
        assert r_cross.headers["content-type"].startswith("application/problem+json")

        r_brp_roster = client.get("/v1/classes/cls-3a/students", headers={"X-Vaani-Role": "crp_brp"})
        assert r_brp_roster.status_code == 403

        # 4. Assessment -> Score -> Override -> Approve -> Report HTML/PDF -> State CSV
        en_pack = client.get("/v1/packs/en-IN").json()
        pas = en_pack["passages"][0]
        r_create = client.post(
            "/v1/assessments",
            json={
                "class_id": "cls-3a",
                "roll_no": 2,
                "lang": "en-IN",
                "passage_id": pas["id"],
                "mode": "simulator",
            },
        )
        assert r_create.status_code == 200
        aid = r_create.json()["assessment_id"]

        r_score = client.post(
            f"/v1/assessments/{aid}/score",
            json={
                "lang": "en-IN",
                "passage_id": pas["id"],
                "student_id": "stu-02",
                "class_id": "cls-3a",
                "mode": "simulator",
                "words": pas["simulator"]["words"],
                "segments": pas["simulator"]["segments"],
                "duration_ms": pas["simulator"]["duration_ms"],
            },
        )
        assert r_score.status_code == 200
        scored = r_score.json()
        assert scored["metrics"]["wcpm"] > 10

        r_ovr = client.post(
            f"/v1/assessments/{aid}/overrides",
            json={"word_idx": 21, "new_status": "correct", "reason": "voice_override"},
        )
        assert r_ovr.status_code == 200
        assert r_ovr.json()["override_count"] >= 1

        r_app = client.post(f"/v1/assessments/{aid}/approve")
        assert r_app.status_code == 200
        assert r_app.json()["approved"] is True

        r_rep = client.get(f"/v1/assessments/{aid}/report.html")
        assert r_rep.status_code == 200
        assert "VaaniNIPUN" in r_rep.text

        r_csv = client.get("/v1/classes/cls-3a/export.csv?template=udise_plus")
        assert r_csv.status_code == 200
        assert "UDISE_School_Code" in r_csv.text

        # 5. Idempotent offline outbox sync (duplicate batch deduplicated)
        ev_payload = {
            "events": [
                {
                    "id": "evt-idempotent-001",
                    "assessment_id": aid,
                    "event_type": "WORD_OVERRIDDEN",
                    "payload": {"word_idx": 21, "new_status": "correct"},
                    "client_ts": "2026-11-28T10:00:00Z",
                }
            ]
        }
        s1 = client.post("/v1/sync/events", json=ev_payload).json()
        s2 = client.post("/v1/sync/events", json=ev_payload).json()
        assert s1["accepted"] == 1 or s1["deduplicated"] == 1
        assert s2["deduplicated"] == 1

        # 6. Dual-pass audio upload with zero-retention RAM wipe
        r_aud = client.put(
            f"/v1/assessments/{aid}/audio",
            data={"lang": "en-IN", "passage_id": pas["id"], "student_id": "stu-02", "class_id": "cls-3a"},
            files={"audio": ("reading.opus", b"\x4f\x67\x67\x53" + b"\x9a" * 8000, "audio/ogg")},
        )
        assert r_aud.status_code == 202
        assert r_aud.json()["speech_pipeline"]["audio_zeroed_in_ram"] is True

        # 7. Analytics: Teacher Akshara Heatmap & BRP k>=10 k-anonymity suppression
        r_cls_ana = client.get("/v1/analytics/class/cls-3a")
        assert r_cls_ana.status_code == 200
        assert r_cls_ana.json()["students_assessed"] >= 10

        r_agg = client.get("/v1/analytics/aggregate?org_id=blk-01", headers={"X-Vaani-Role": "crp_brp"})
        assert r_agg.status_code == 200
        cohorts = r_agg.json()["cohorts"]
        assert any(c["suppressed_k_anonymity"] is False for c in cohorts)
        assert any(c["suppressed_k_anonymity"] is True for c in cohorts)

        # 8. DPDP student data purge + tamper-evident hash-chained audit verification
        r_imp = client.post(
            "/v1/classes/cls-2b/roster/import",
            json={"students": [{"roll_no": 77, "display_name": "TempStudent", "preferred_lang": "hi-IN"}]},
        )
        temp_sid = r_imp.json()["student_ids"][0]
        r_del = client.delete(f"/v1/students/{temp_sid}/data")
        assert r_del.status_code == 200
        assert r_del.json()["purged"] is True

        r_audit = client.get("/v1/audit/logs")
        assert r_audit.status_code == 200
        assert r_audit.json()["chain_integrity"]["valid"] is True
