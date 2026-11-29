"""
API Integration Tests covering NIPUN v2 Alignment (AC-01..AC-13), Comprehension,
State SCERT Benchmark Overrides, Multigrade Spot-Check, `reading_observation.v1`,
RLS Tenant Isolation, k>=10 k-Anonymity, Idempotent Outbox Sync, and Audit Integrity.
"""

from __future__ import annotations

import uuid
from fastapi.testclient import TestClient

from apps.api.main import app


def test_full_api_v2_nipun_rls_scert_and_privacy_flow() -> None:
    with TestClient(app) as client:
        # 1. Zero-key health & 18 Indian language packs
        r_ready = client.get("/readyz")
        assert r_ready.status_code == 200
        assert r_ready.json()["language_packs_loaded"] == 18
        assert r_ready.json()["audio_retention_days"] == 0

        r_packs = client.get("/v1/packs")
        assert r_packs.status_code == 200
        assert r_packs.json()["count"] == 18

        r_caps = client.get("/v1/providers/capabilities")
        assert r_caps.status_code == 200
        sarvam = next(p for p in r_caps.json()["providers"] if p["id"] == "sarvam")
        assert sarvam["status"] == "key_not_set"

        # 2. Multigrade classroom & ARP random 3-student spot check
        r_cls = client.get("/v1/classes")
        assert r_cls.status_code == 200
        cls_ids = {c["id"] for c in r_cls.json()["classes"]}
        assert "cls-mg-13" in cls_ids

        r_spot = client.get("/v1/classes/cls-mg-13/spot-check?count=3")
        assert r_spot.status_code == 200
        assert len(r_spot.json()["selected"]) == 3

        # 3. RLS Isolation: Neighbor school class MUST be denied (403)
        r_cross = client.get("/v1/classes/cls-other-3a/students")
        assert r_cross.status_code == 403

        # 4. BRP k-anonymity guard: individual roster blocked (403), aggregate suppresses k < 10
        r_brp_roster = client.get("/v1/classes/cls-3a/students", headers={"X-Vaani-Role": "crp_brp"})
        assert r_brp_roster.status_code == 403

        r_agg = client.get("/v1/analytics/aggregate?org_id=blk-01", headers={"X-Vaani-Role": "crp_brp"})
        assert r_agg.status_code == 200
        agg = r_agg.json()
        assert agg["pii_exposed"] is False
        assert any(c["suppressed_k_anonymity"] is True for c in agg["cohorts"])

        # 5. Class 3 Score -> Comprehension 3/4 -> Disaggregated HPC Report + reading_observation.v1
        aid = f"asm-int-{uuid.uuid4().hex[:8]}"
        pack = client.get("/v1/packs/hi-IN").json()
        c3_pas = next(p for p in pack["passages"] if p["grade"] == 3)
        r_score = client.post(
            f"/v1/assessments/{aid}/score",
            json={
                "lang": "hi-IN",
                "passage_id": c3_pas["id"],
                "student_id": "stu-01",
                "class_id": "cls-3a",
                "grade": 3,
                "mode": "manual",
                "transcript": c3_pas["text"],
                "duration_ms": 42000,
            },
        )
        assert r_score.status_code == 200
        assert r_score.json()["benchmark"]["status"] == "incomplete"  # Missing 4 Qs!

        r_comp = client.post(
            f"/v1/assessments/{aid}/comprehension",
            json={
                "comprehension": {
                    "asked": 4,
                    "correct": 3,
                    "items": [
                        {"question_id": q["id"], "type": q["type"], "prompt": q["prompt"], "teacher_mark": "understood" if i < 3 else "needs_prompt"}
                        for i, q in enumerate(c3_pas["questions"][:4])
                    ],
                },
                "notes": {
                    "sba_level": "level_3",
                    "hpc_term": "Term 2 (Midline)",
                    "oral_language_remark": "Confident expression",
                },
            },
        )
        assert r_comp.status_code == 200
        assert r_comp.json()["benchmark"]["status"] == "within_reference"

        r_obs = client.get(f"/v1/assessments/{aid}/observation.v1.json")
        assert r_obs.status_code == 200
        obs = r_obs.json()
        assert obs["schema_version"] == "reading_observation.v1"
        assert obs["disaggregated_observation"]["comprehension"]["correct"] == 3
        assert obs["disaggregated_observation"]["sba_qualitative"]["sba_level"] == "level_3"

        r_html = client.get(f"/v1/assessments/{aid}/report.html")
        assert r_html.status_code == 200
        assert "Disaggregated Reading Observation" in r_html.text
        assert "Abhibhavak Baithak" in r_html.text

        # 6. State SCERT Benchmark Override workflow (AC-07)
        r_scert = client.post(
            "/v1/benchmarks/overrides",
            json={
                "state_code": "IN-UP",
                "lang": "hi-IN",
                "grade": 3,
                "stage_mode": "orf_min_plus_comprehension",
                "wcpm_min": 55,
                "comprehension": {"asked": 4, "min_correct": 3},
                "circular_ref": "SCERT-UP/FLN/2026/042",
                "effective_date": "2026-04-01",
                "approved_by": "Director SCERT UP (Demo)",
            },
        )
        assert r_scert.status_code == 201
        r_scert_score = client.post(
            f"/v1/assessments/asm-scert-{uuid.uuid4().hex[:6]}/score",
            json={
                "lang": "hi-IN",
                "passage_id": c3_pas["id"],
                "student_id": "stu-01",
                "class_id": "cls-3a",
                "grade": 3,
                "state": "IN-UP",
                "mode": "manual",
                "transcript": c3_pas["text"],
                "duration_ms": 48000,
            },
        )
        assert r_scert_score.status_code == 200
        assert r_scert_score.json()["benchmark"]["reference_status"] == "state_scert_confirmed"
        assert r_scert_score.json()["benchmark"]["circular_ref"] == "SCERT-UP/FLN/2026/042"

        # 7. Honest speech audio upload (zero fake GOP, RAM zero-wiped)
        r_aud = client.put(
            f"/v1/assessments/asm-aud-{uuid.uuid4().hex[:6]}/audio",
            data={"lang": "hi-IN", "passage_id": c3_pas["id"], "student_id": "stu-01", "class_id": "cls-3a", "hint_transcript": "नीम के पुराने पेड़"},
            files={"audio": ("reading.opus", b"OggS" + b"\x11" * 2000, "audio/ogg")},
        )
        assert r_aud.status_code == 202
        assert r_aud.json()["speech_pipeline"]["audio_zeroed_in_ram"] is True
        assert r_aud.json()["speech_pipeline"]["synthetic_gop_used"] is False

        # 8. Class analytics + Blackboard 10-minute Mini-Lesson Drill
        r_an = client.get("/v1/analytics/class/cls-3a")
        assert r_an.status_code == 200
        assert "blackboard_drill" in r_an.json()
        assert len(r_an.json()["blackboard_drill"]["steps"]) == 3

        # 9. Idempotent outbox sync + cascading student purge + SHA-256 chain integrity
        ev_id = str(uuid.uuid4())
        sync_payload = {"events": [{"id": ev_id, "assessment_id": aid, "event_type": "WORD_OVERRIDDEN", "payload": {"word_idx": 0}, "client_ts": "2026-11-29T08:00:00Z"}]}
        assert client.post("/v1/sync/events", json=sync_payload).json()["accepted"] == 1
        assert client.post("/v1/sync/events", json=sync_payload).json()["deduplicated"] == 1

        imp = client.post("/v1/classes/cls-3a/roster/import", json={"students": [{"roll_no": 88, "grade": 3, "display_name": "Temp Child", "preferred_lang": "hi-IN"}]}).json()
        del_r = client.delete(f"/v1/students/{imp['student_ids'][0]}/data")
        assert del_r.status_code == 200
        assert del_r.json()["purged"] is True

        audit = client.get("/v1/audit/logs?limit=50").json()
        assert audit["chain_integrity"]["valid"] is True
