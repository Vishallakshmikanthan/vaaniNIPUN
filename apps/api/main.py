"""
VaaniNIPUN School Platform FastAPI Service (v2.4.0 — MOD-01..MOD-12 + SP-01..SP-16).
- Strictly aligned with NIPUN Bharat Guidelines (S1/S2/S4, AC-01..AC-15)
- Real Argon2id accounts, teacher-class assignments & `APP_MODE=demo|production` guard (SP-01)
- Academic years, 3-cycle HPC calendar, class rollover, safe CSV/XLSX/OneRoster imports (SP-02..SP-04, SP-11)
- Private School Content Library (`known_text` syllabus vs `unknown_text` passages [S1:p200-201]) (SP-05)
- Reading Ladder, teacher-confirmed recommendations, support plans & 4-level rubrics (SP-06..SP-07)
- Cycle coverage queue, privacy-preserving dashboards, zero-phone guardian slips, offline sync & backups (SP-08..SP-15)
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import secrets
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import jwt
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.auth import (
    CallerContext,
    DEFAULT_BLOCK_ORG_PATH,
    DEFAULT_SCHOOL_ORG_PATH,
    can_caller_access_class,
    evaluate_student_ladder_and_recommendations,
    get_caller,
    get_db,
    get_jwt_secret,
    require_head_teacher,
    resolve_active_cycle,
    validate_production_startup,
)
from apps.api.db import (
    AnecdotalNoteModel,
    AssessmentEventModel,
    AssessmentModel,
    AuditLogModel,
    ClassModel,
    ConsentModel,
    ContentItemModel,
    ContentSourceModel,
    CycleModel,
    CycleStudentStatusModel,
    LevelRecommendationModel,
    OrgModel,
    RubricModel,
    RubricRatingModel,
    SYSTEM_RUBRIC_ID,
    StateBenchmarkOverrideModel,
    StudentLevelStateModel,
    StudentModel,
    SupportPlanModel,
    TeacherClassAssignmentModel,
    append_audit_log,
    apply_rls_scope,
    get_app_mode,
    init_and_seed_db,
    is_within_org_scope,
    now_iso,
    verify_audit_chain,
)
from apps.api.routers.pedagogy_and_monitoring import (
    compute_rubric_evidence_and_suggestions,
    content_item_to_passage_dict,
    router as pedagogy_router,
)
from apps.api.routers.school_admin_and_roster import (
    purge_single_student_cascade,
    router as school_admin_router,
)
from apps.api.services.content_parser import compute_content_metrics, detect_script_and_lang
from apps.api.services.reports import (
    build_reading_observation_v1,
    list_export_templates,
    render_class_csv,
    render_report_card_html,
    try_render_pdf_bytes,
)
from apps.api.services.speech import get_provider_capabilities, run_dual_pass_on_audio
from vaani_engine import (
    ENGINE_VERSION,
    apply_comprehension_and_notes,
    apply_word_override,
    list_pack_manifests,
    load_pack,
    parse_teacher_command,
    score_assessment,
)
from vaani_engine.contracts import (
    OBSERVATION_SCHEMA_VERSION,
    AlignedWordResult,
    AssessmentMode,
    AssessmentScoringResult,
    ComprehensionResult,
    ContentKind,
    RecognizedWordInput,
    SpeechSegment,
    TeacherObservationNotes,
    WordStatus,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_production_startup()
    init_and_seed_db()
    yield


app = FastAPI(
    title="VaaniNIPUN School Platform API v2",
    version=ENGINE_VERSION,
    description="Pan-India NIPUN Bharat Reading Observation Studio & School Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Vaani-Engine-Version"] = ENGINE_VERSION
    response.headers["X-Vaani-App-Mode"] = get_app_mode()
    if not request.url.path.startswith("/docs") and not request.url.path.startswith("/openapi"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; media-src 'self' blob: data:; "
            "connect-src 'self' http://localhost:* http://127.0.0.1:* https://localhost"
        )
    return response


@app.exception_handler(HTTPException)
async def problem_details_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        media_type="application/problem+json",
        content={
            "type": f"https://vaaninipun.in/problems/http-{exc.status_code}",
            "title": "Request Error",
            "status": exc.status_code,
            "detail": str(exc.detail),
            "instance": str(request.url.path),
            "versions": {"engine": ENGINE_VERSION},
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_problem_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        media_type="application/problem+json",
        content={
            "type": "https://vaaninipun.in/problems/validation-error",
            "title": "Unprocessable Entity",
            "status": 422,
            "detail": str(exc.errors()),
            "instance": str(request.url.path),
            "versions": {"engine": ENGINE_VERSION},
        },
    )


# Mount SP-01..SP-15 School Platform routers
app.include_router(school_admin_router)
app.include_router(pedagogy_router)


def _resolve_state_benchmark_override(
    db: Session,
    lang: str,
    grade: int,
    state: str,
    pack: dict[str, Any],
) -> dict[str, Any] | None:
    if not state or state == "NATIONAL_REFERENCE":
        return None
    row = db.scalar(
        select(StateBenchmarkOverrideModel)
        .where(
            StateBenchmarkOverrideModel.state_code == state,
            StateBenchmarkOverrideModel.lang == lang,
            StateBenchmarkOverrideModel.grade == grade,
        )
        .order_by(StateBenchmarkOverrideModel.created_at.desc())
    )
    if not row:
        return None
    base = next((b for b in pack["benchmarks"] if int(b["grade"]) == grade), pack["benchmarks"][0])
    merged = dict(base)
    merged.update({
        "state": row.state_code,
        "stage_mode": row.stage_mode,
        "wcpm_min": row.wcpm_min,
        "wcpm_band": json.loads(row.wcpm_band_json) if row.wcpm_band_json else None,
        "comprehension": json.loads(row.comprehension_json) if row.comprehension_json else base.get("comprehension"),
        "language_specific_value": "confirmed",
        "status": "state_scert_confirmed",
        "circular_ref": row.circular_ref,
        "effective_date": row.effective_date,
        "approved_by": row.approved_by,
        "source_refs": [
            *base.get("source_refs", []),
            {"source": f"SCERT_{row.state_code.replace('IN-', '').upper()}_2026_CIRCULAR", "note": row.circular_ref},
        ],
    })
    return merged


# ---------------- ROOT, HEALTH, NIPUN REFERENCE & SCHEMAS ----------------


@app.get("/")
def api_root():
    return {
        "service": "VaaniNIPUN Foundational Reading Studio & School Platform API",
        "app_mode": get_app_mode(),
        "engine_version": ENGINE_VERSION,
        "observation_schema": OBSERVATION_SCHEMA_VERSION,
        "docs_url": "/docs",
        "readyz_url": "/readyz",
        "routes": {
            "auth_status": "/v1/auth/status",
            "school": "/v1/school",
            "packs": "/v1/packs",
            "classes": "/v1/classes",
            "content": "/v1/content",
            "rubrics": "/v1/rubrics",
            "monitor_school": "/v1/monitor/school",
            "scert_overrides": "/v1/benchmarks/overrides",
            "nipun_reference": "/v1/nipun/reference",
            "observation_schema": "/v1/schemas/reading_observation.v1.json",
            "provider_capabilities": "/v1/providers/capabilities",
            "export_templates": "/v1/exports/templates",
            "privacy_posture": "/v1/privacy/posture",
            "audit_logs": "/v1/audit/logs",
        },
    }


@app.get("/v1/nipun/reference")
def get_nipun_reference():
    ref_path = REPO_ROOT / "docs" / "nipun_reference" / "lakshya.reference.json"
    sources_dir = REPO_ROOT / "docs" / "nipun_reference" / "sources"
    ref_data = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else {}
    pdf_files = []
    if sources_dir.exists():
        for f in sorted(sources_dir.glob("*.pdf")):
            pdf_files.append({
                "filename": f.name,
                "size_kb": round(f.stat().st_size / 1024, 1),
                "url": f"/v1/nipun/sources/{f.name}",
            })
    return {
        "reference": ref_data,
        "pdf_sources": pdf_files,
        "master_plan_path": "docs/nipun_reference/VAANINIPUN_NEXT_PHASE_MASTER_PLAN.md",
    }


@app.get("/v1/nipun/sources/{filename}")
def get_nipun_source_pdf(filename: str):
    sources_dir = (REPO_ROOT / "docs" / "nipun_reference" / "sources").resolve()
    candidate = (sources_dir / filename).resolve()
    if candidate.parent != sources_dir or not candidate.exists() or candidate.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="NIPUN source PDF not found")
    return FileResponse(path=str(candidate), media_type="application/pdf", filename=candidate.name)


@app.get("/v1/schemas/reading_observation.v1.json")
def get_observation_json_schema():
    schema_path = REPO_ROOT / "packages" / "contracts" / "schemas" / "reading_observation.v1.schema.json"
    if not schema_path.exists():
        raise HTTPException(status_code=404, detail="Schema file not found")
    return json.loads(schema_path.read_text(encoding="utf-8"))


@app.get("/healthz")
def healthz():
    return {"status": "ok", "app_mode": get_app_mode(), "engine_version": ENGINE_VERSION}


@app.get("/readyz")
def readyz(db: Session = Depends(get_db)):
    org_count = len(db.scalars(select(OrgModel.id)).all())
    packs = list_pack_manifests()
    return {
        "status": "ready",
        "app_mode": get_app_mode(),
        "database": "connected",
        "seeded_orgs": org_count,
        "language_packs_loaded": len(packs),
        "audio_retention_days": int(os.getenv("AUDIO_RETENTION_DAYS", "0") or "0"),
        "engine_version": ENGINE_VERSION,
    }


@app.get("/v1/providers/capabilities")
def providers_capabilities():
    return get_provider_capabilities()


# ---------------- DEMO-ONLY OTP AUTHENTICATION (SP-01.5) ----------------

_OTP_CHALLENGES: dict[str, str] = {}


class OtpRequestPayload(BaseModel):
    phone: str = Field(min_length=10, max_length=15)


class OtpVerifyPayload(BaseModel):
    phone: str
    otp: str
    role: str = "teacher"


@app.post("/v1/auth/otp/request")
def request_otp(payload: OtpRequestPayload):
    if get_app_mode() != "demo":
        raise HTTPException(
            status_code=403,
            detail="Demo OTP flow is disabled in APP_MODE=production. Use /v1/auth/login with school credentials.",
        )
    code = "123456"
    _OTP_CHALLENGES[payload.phone] = code
    return {
        "challenge_sent": True,
        "demo_otp_hint": "123456 (DEMO MODE ONLY — disabled in production)",
        "expires_in_sec": 300,
    }


@app.post("/v1/auth/otp/verify")
def verify_otp(payload: OtpVerifyPayload, db: Session = Depends(get_db)):
    if get_app_mode() != "demo":
        raise HTTPException(
            status_code=403,
            detail="Demo OTP flow is disabled in APP_MODE=production. Use /v1/auth/login with school credentials.",
        )
    expected = _OTP_CHALLENGES.get(payload.phone, "123456")
    if payload.otp != expected:
        raise HTTPException(status_code=401, detail="Invalid OTP code")

    org_path = (
        DEFAULT_BLOCK_ORG_PATH
        if payload.role in ("crp_brp", "diet_analyst", "state_admin")
        else DEFAULT_SCHOOL_ORG_PATH
    )
    user_id = f"usr-{hashlib.sha256(payload.phone.encode()).hexdigest()[:10]}"
    token = jwt.encode(
        {
            "sub": user_id,
            "typ": "access",
            "role": payload.role,
            "org_path": org_path,
            "jti": secrets.token_hex(8),
        },
        get_jwt_secret(),
        algorithm="HS256",
    )
    append_audit_log(db, user_id, "AUTH_DEMO_OTP_VERIFIED", "user", user_id, {"role": payload.role})
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": payload.role,
        "org_path": org_path,
        "demo_mode": True,
    }


# ---------------- LANGUAGE PACKS, PASSAGES (MERGED WITH SCHOOL LIBRARY) & SCERT ----------------


@app.get("/v1/packs")
def api_list_packs():
    manifests = list_pack_manifests()
    return {"packs": manifests, "count": len(manifests), "engine_version": ENGINE_VERSION}


@app.get("/v1/packs/{code_spec}")
def api_get_pack(code_spec: str, response: Response):
    code = code_spec.split("@")[0]
    try:
        bundle = load_pack(code)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Language pack '{code}' not found") from exc

    etag = f'W/"{code}-{bundle["manifest"]["version"]}-v2"'
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return bundle


@app.get("/v1/passages")
def api_list_passages(
    lang: str | None = Query(default=None),
    grade: int | None = Query(default=None),
    include_known_text: bool = Query(default=True),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """SP-05.6: Merges static pack passages with the caller school's approved library content."""
    manifests = list_pack_manifests()
    codes = [lang] if lang else [m["code"] for m in manifests]
    items: list[dict[str, Any]] = []
    for c in codes:
        try:
            pack = load_pack(c)
        except FileNotFoundError:
            continue
        for p in pack["passages"]:
            if grade is None or int(p["grade"]) == grade:
                items.append(p)

    # Merge private school-approved content items scoped strictly to caller's org_path
    all_school_items = db.scalars(
        select(ContentItemModel).where(ContentItemModel.review_status == "educator_signed_off")
    ).all()
    superseded = {x.supersedes_id for x in all_school_items if x.supersedes_id}
    for ci in all_school_items:
        if ci.id in superseded:
            continue
        if not is_within_org_scope(ci.org_path, caller.org_path):
            continue
        if lang and ci.lang != lang:
            continue
        if grade is not None and not (ci.grade_min <= grade <= ci.grade_max):
            continue
        if not include_known_text and ci.kind == "known_text":
            continue
        items.append(content_item_to_passage_dict(ci))

    return {"passages": items, "count": len(items)}


class StateBenchmarkOverrideIn(BaseModel):
    state_code: str = Field(min_length=2, max_length=32)
    lang: str = Field(min_length=4, max_length=16)
    grade: int = Field(ge=0, le=5)
    stage_mode: str = "orf_min_plus_comprehension"
    wcpm_min: float | None = None
    wcpm_band: dict[str, Any] | None = None
    comprehension: dict[str, Any] | None = None
    circular_ref: str = Field(min_length=4, max_length=160)
    effective_date: str = Field(min_length=8, max_length=32)
    approved_by: str = Field(min_length=3, max_length=120)


@app.get("/v1/benchmarks/overrides")
def api_list_benchmark_overrides(
    lang: str | None = Query(default=None),
    state: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = select(StateBenchmarkOverrideModel).order_by(StateBenchmarkOverrideModel.created_at.desc())
    rows = db.scalars(q).all()
    out = []
    for r in rows:
        if lang and r.lang != lang:
            continue
        if state and r.state_code != state:
            continue
        out.append({
            "id": r.id,
            "state_code": r.state_code,
            "lang": r.lang,
            "grade": r.grade,
            "stage_mode": r.stage_mode,
            "wcpm_min": r.wcpm_min,
            "wcpm_band": json.loads(r.wcpm_band_json) if r.wcpm_band_json else None,
            "comprehension": json.loads(r.comprehension_json) if r.comprehension_json else None,
            "circular_ref": r.circular_ref,
            "effective_date": r.effective_date,
            "approved_by": r.approved_by,
            "created_at": r.created_at,
        })
    return {"overrides": out, "count": len(out)}


@app.post("/v1/benchmarks/overrides", status_code=201)
def api_create_benchmark_override(
    payload: StateBenchmarkOverrideIn,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    oid = f"scert-{uuid.uuid4().hex[:10]}"
    entry = StateBenchmarkOverrideModel(
        id=oid,
        state_code=payload.state_code.upper(),
        lang=payload.lang,
        grade=payload.grade,
        stage_mode=payload.stage_mode,
        wcpm_min=payload.wcpm_min,
        wcpm_band_json=json.dumps(payload.wcpm_band) if payload.wcpm_band else None,
        comprehension_json=json.dumps(payload.comprehension) if payload.comprehension else None,
        circular_ref=payload.circular_ref.strip(),
        effective_date=payload.effective_date.strip(),
        approved_by=payload.approved_by.strip(),
        created_at=now_iso(),
    )
    db.add(entry)
    append_audit_log(
        db,
        caller.user_id,
        "SCERT_BENCHMARK_OVERRIDE_CREATED",
        "benchmark",
        f"{entry.state_code}:{entry.lang}:G{entry.grade}",
        {
            "circular_ref": entry.circular_ref,
            "approved_by": entry.approved_by,
            "effective_date": entry.effective_date,
            "wcpm_min": entry.wcpm_min,
            "wcpm_band": payload.wcpm_band,
        },
    )
    db.commit()
    return {
        "id": oid,
        "state_code": entry.state_code,
        "lang": entry.lang,
        "grade": entry.grade,
        "status": "state_scert_confirmed",
        "circular_ref": entry.circular_ref,
        "approved_by": entry.approved_by,
    }


# ---------------- CLASSES, TEACHER ASSIGNMENT ISOLATION & MULTIGRADE ROSTERS ----------------


@app.get("/v1/classes")
def api_list_classes(
    include_archived: bool = Query(default=False),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    apply_rls_scope(db, caller.org_path)
    all_classes = db.scalars(select(ClassModel)).all()
    scoped = [
        c
        for c in all_classes
        if can_caller_access_class(
            db,
            caller,
            c,
            include_archived_for_admin=include_archived and caller.role != "teacher",
        )
    ]
    schools = {o.id: o for o in db.scalars(select(OrgModel)).all()}
    out = []
    for c in scoped:
        stu_count = len(
            db.scalars(
                select(StudentModel.id).where(StudentModel.class_id == c.id, StudentModel.status == "active")
            ).all()
        )
        sch = schools.get(c.school_id)
        out.append({
            "id": c.id,
            "school_id": c.school_id,
            "school_name": sch.name if sch else "School",
            "udise_code": sch.udise_code if sch else "",
            "org_path": c.org_path,
            "grade": c.grade,
            "section": c.section,
            "label": c.label or f"Class {c.grade}-{c.section}",
            "medium_lang": c.medium_lang,
            "is_multigrade": c.is_multigrade,
            "academic_year": c.academic_year,
            "academic_year_id": c.academic_year_id,
            "rubric_id": c.rubric_id,
            "status": c.status,
            "is_demo": c.is_demo,
            "student_count": stu_count,
        })
    return {"classes": out}


@app.get("/v1/classes/{class_id}/students")
def api_list_students(
    class_id: str,
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(
            status_code=403,
            detail="Individual student roster is restricted to school teachers (k-anonymity privacy rule).",
        )
    apply_rls_scope(db, caller.org_path)
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Class access denied by org_path RLS or teacher class assignment")

    q = select(StudentModel).where(StudentModel.class_id == class_id).order_by(StudentModel.roll_no.asc())
    students = db.scalars(q).all()
    if not include_inactive:
        students = [s for s in students if s.status == "active"]

    assessments = db.scalars(
        select(AssessmentModel).where(AssessmentModel.class_id == class_id).order_by(AssessmentModel.created_at.asc())
    ).all()

    by_student: dict[str, list[AssessmentModel]] = {}
    for a in assessments:
        by_student.setdefault(a.student_id, []).append(a)

    out = []
    for s in students:
        hist = by_student.get(s.id, [])
        latest = hist[-1] if hist else None
        out.append({
            "id": s.id,
            "class_id": s.class_id,
            "grade": s.grade,
            "roll_no": s.roll_no,
            "student_ref": s.student_ref,
            "display_name": s.display_name,
            "preferred_lang": s.preferred_lang,
            "home_lang": s.home_lang,
            "status": s.status,
            "support_note": s.support_note,
            "active_consent_id": s.active_consent_id,
            "assessment_count": len(hist),
            "latest_wcpm": latest.wcpm if latest else None,
            "latest_accuracy": latest.accuracy_pct if latest else None,
            "latest_status": latest.benchmark_status if latest else None,
            "latest_stage_mode": latest.stage_mode if latest else None,
            "latest_sba_level": latest.sba_level if latest else None,
            "latest_comp": (
                f"{latest.comprehension_correct}/{latest.comprehension_asked}"
                if latest and latest.comprehension_asked
                else None
            ),
            "latest_assessment_id": latest.id if latest else None,
            "seen_passage_ids": [h.passage_id for h in hist],
            "trend": [{"cycle": h.cycle_label, "wcpm": h.wcpm, "date": h.created_at[:10]} for h in hist],
        })
    return {"class_id": class_id, "is_multigrade": cls.is_multigrade, "students": out}


@app.get("/v1/classes/{class_id}/spot-check")
def api_mentor_spot_check(
    class_id: str,
    count: int = Query(default=3, ge=1, le=5),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """Unbiased ARP / Headmaster Random 3-Student Spot-Check Mode [S3:p46, S3:p51]."""
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(
            status_code=403,
            detail="On-site classroom spot-check sampling is restricted to school/mentor classroom sessions.",
        )
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class spot-check")

    students = db.scalars(
        select(StudentModel)
        .where(StudentModel.class_id == class_id, StudentModel.status == "active")
        .order_by(StudentModel.roll_no.asc())
    ).all()
    if not students:
        return {"class_id": class_id, "selected": []}

    sample = random.sample(students, k=min(count, len(students)))
    append_audit_log(
        db,
        caller.user_id,
        "ARP_RANDOM_SPOT_CHECK_DRAWN",
        "class",
        class_id,
        {"sampled_count": len(sample), "refs": [s.student_ref for s in sample]},
    )
    db.commit()
    return {
        "class_id": class_id,
        "protocol_note": "Unbiased random sampling inspired by SHIKSHA MP & Palli Paarvai supportive mentoring [S3:pp46,51]. Never used to rank children.",
        "selected": [
            {
                "id": s.id,
                "class_id": s.class_id,
                "grade": s.grade,
                "roll_no": s.roll_no,
                "student_ref": s.student_ref,
                "display_name": s.display_name,
                "preferred_lang": s.preferred_lang,
            }
            for s in sample
        ],
    }


class RosterStudentIn(BaseModel):
    roll_no: int
    grade: int | None = None
    display_name: str | None = None
    preferred_lang: str = "hi-IN"


class RosterImportPayload(BaseModel):
    students: list[RosterStudentIn]


@app.post("/v1/classes/{class_id}/roster/import")
def api_import_roster(
    class_id: str,
    payload: RosterImportPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    apply_rls_scope(db, caller.org_path)
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Cross-school or unassigned class roster write denied")

    created = []
    for item in payload.students:
        existing = db.scalar(
            select(StudentModel).where(
                StudentModel.class_id == class_id, StudentModel.roll_no == item.roll_no
            )
        )
        if existing:
            existing.display_name = item.display_name or existing.display_name
            existing.preferred_lang = item.preferred_lang
            existing.home_lang = item.preferred_lang
            if item.grade is not None:
                existing.grade = item.grade
            created.append(existing.id)
            continue

        sid = f"stu-{uuid.uuid4().hex[:10]}"
        stu_grade = item.grade if item.grade is not None else cls.grade
        sref = f"VN-{stu_grade}{cls.section}-{item.roll_no:03d}-{uuid.uuid4().hex[:4].upper()}"
        cid = f"con-{sid}"
        now_s = now_iso()
        db.add(
            ConsentModel(
                id=cid,
                student_id=sid,
                org_path=cls.org_path,
                guardian_type="school_roster_onboarding",
                scopes_json=json.dumps(["scores_only"]),
                notice_lang=item.preferred_lang,
                informed_via="school_admission_notice",
                informed_at=now_s,
                granted_at=now_s,
            )
        )
        db.add(
            StudentModel(
                id=sid,
                class_id=class_id,
                org_path=cls.org_path,
                grade=stu_grade,
                roll_no=item.roll_no,
                student_ref=sref,
                display_name=item.display_name,
                preferred_lang=item.preferred_lang,
                home_lang=item.preferred_lang,
                status="active",
                joined_on=now_s[:10],
                active_consent_id=cid,
            )
        )
        created.append(sid)

    append_audit_log(
        db,
        caller.user_id,
        "ROSTER_IMPORTED",
        "class",
        class_id,
        {"imported_count": len(created)},
    )
    db.commit()
    return {"imported_count": len(created), "student_ids": created}


# ---------------- ASSESSMENTS, CONTENT ITEM SCORING & ACTIVE CYCLE ATTACHMENT ----------------


class ScoreRequestPayload(BaseModel):
    lang: str
    passage_id: str
    student_id: str = "stu-01"
    class_id: str = "cls-3a"
    cycle_id: str | None = None
    grade: int | None = None
    state: str = "NATIONAL_REFERENCE"
    mode: AssessmentMode = "simulator"
    transcript: str | None = None
    words: list[RecognizedWordInput] | None = None
    segments: list[SpeechSegment] = Field(default_factory=list)
    duration_ms: int | None = None
    comprehension: ComprehensionResult | None = None
    notes: TeacherObservationNotes | None = None
    is_practice: bool = False


def _resolve_passage_for_scoring(
    db: Session,
    caller: CallerContext,
    pack: dict[str, Any],
    passage_id: str,
) -> tuple[dict[str, Any], ContentKind]:
    pack_match = next((p for p in pack["passages"] if p["id"] == passage_id), None)
    if pack_match:
        ck: ContentKind = "known_text" if pack_match.get("unknown_text_eligible") is False else "unknown_text"
        return pack_match, ck

    cnt_item = db.get(ContentItemModel, passage_id)
    if cnt_item:
        if not is_within_org_scope(cnt_item.org_path, caller.org_path):
            raise HTTPException(status_code=403, detail="Cross-school content access denied")
        pas_dict = content_item_to_passage_dict(cnt_item)
        ck = "known_text" if cnt_item.kind == "known_text" else "unknown_text"
        return pas_dict, ck

    return pack["passages"][0], "unknown_text"


def _persist_scoring_result(
    db: Session,
    res: AssessmentScoringResult,
    class_id: str,
    org_path: str,
    explicit_cycle_id: str | None = None,
) -> None:
    if res.is_practice:
        return  # SP-02.3 & SP-08.2: Practice sessions get no cycle and stay unscored/separate from formal HPC!

    cls = db.get(ClassModel, class_id)
    active_cyc = (
        db.get(CycleModel, explicit_cycle_id)
        if explicit_cycle_id
        else (resolve_active_cycle(db, cls.school_id) if cls else None)
    )
    eff_cycle_id = active_cyc.id if active_cyc else explicit_cycle_id

    existing = db.get(AssessmentModel, res.assessment_id)
    term = (
        res.notes.hpc_term
        if res.notes and res.notes.hpc_term
        else (active_cyc.label if active_cyc else "Term 1 (Baseline)")
    )
    comp_asked = res.comprehension.asked if res.comprehension else None
    comp_correct = res.comprehension.correct if res.comprehension else None
    sba_lvl = res.notes.sba_level if res.notes else None
    payload_str = res.model_dump_json(by_alias=True)

    if existing:
        existing.wcpm = res.metrics.wcpm
        existing.aksharas_per_min = res.metrics.aksharas_per_min
        existing.accuracy_pct = res.metrics.accuracy_pct
        existing.cadence = res.metrics.prosody.cadence
        existing.stage_mode = res.stage_mode
        existing.content_kind = res.content_kind
        existing.benchmark_status = res.benchmark.status
        existing.comprehension_asked = comp_asked
        existing.comprehension_correct = comp_correct
        existing.sba_level = sba_lvl
        existing.cycle_label = term
        if eff_cycle_id:
            existing.cycle_id = eff_cycle_id
        existing.uncertain_count = res.metrics.uncertain_count
        existing.override_count = res.override_count
        existing.approved = res.approved
        existing.mode = res.mode
        existing.result_json = payload_str
    else:
        db.add(
            AssessmentModel(
                id=res.assessment_id,
                student_id=res.student_id,
                class_id=class_id,
                org_path=org_path,
                passage_id=res.passage_id,
                cycle_id=eff_cycle_id,
                cycle_label=term,
                content_kind=res.content_kind,
                lang=res.lang,
                grade=res.grade,
                stage_mode=res.stage_mode,
                mode=res.mode,
                wcpm=res.metrics.wcpm,
                aksharas_per_min=res.metrics.aksharas_per_min,
                accuracy_pct=res.metrics.accuracy_pct,
                cadence=res.metrics.prosody.cadence,
                benchmark_status=res.benchmark.status,
                comprehension_asked=comp_asked,
                comprehension_correct=comp_correct,
                sba_level=sba_lvl,
                uncertain_count=res.metrics.uncertain_count,
                override_count=res.override_count,
                approved=res.approved,
                result_json=payload_str,
                engine_ver=res.versions.engine,
                pack_ver=res.versions.pack,
                benchmark_ver=res.versions.benchmarks,
                created_at=now_iso(),
            )
        )
    db.flush()
    stu = db.get(StudentModel, res.student_id)
    if stu and sba_lvl:
        evaluate_student_ladder_and_recommendations(db, stu)


@app.post("/v1/assessments/{assessment_id}/score")
def api_score_assessment(
    assessment_id: str,
    payload: ScoreRequestPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    pack = load_pack(payload.lang)
    pas, content_kind = _resolve_passage_for_scoring(db, caller, pack, payload.passage_id)
    eff_grade = payload.grade if payload.grade is not None else int(pas["grade"])
    override_row = _resolve_state_benchmark_override(db, payload.lang, eff_grade, payload.state, pack)

    res = score_assessment(
        assessment_id=assessment_id,
        student_id=payload.student_id,
        passage_id=pas["id"],
        pack=pack,
        recognized_words=payload.words,
        transcript=payload.transcript,
        segments=payload.segments,
        duration_ms=payload.duration_ms,
        mode=payload.mode,
        state=payload.state,
        grade_override=eff_grade,
        comprehension=payload.comprehension,
        notes=payload.notes,
        is_practice=payload.is_practice,
        override_bench_row=override_row,
        custom_passage=pas,
        content_kind=content_kind,
    )
    _persist_scoring_result(db, res, payload.class_id, caller.org_path, explicit_cycle_id=payload.cycle_id)
    db.commit()
    out = res.model_dump(by_alias=True)
    persisted = db.get(AssessmentModel, assessment_id)
    out["cycle_id"] = None if payload.is_practice else (persisted.cycle_id if persisted else None)
    return out


@app.put("/v1/assessments/{assessment_id}/audio", status_code=202)
async def api_upload_opus_audio(
    assessment_id: str,
    lang: str = Form("hi-IN"),
    passage_id: str = Form(...),
    student_id: str = Form("stu-01"),
    class_id: str = Form("cls-3a"),
    grade: int | None = Form(default=None),
    state: str = Form("NATIONAL_REFERENCE"),
    hint_transcript: str | None = Form(default=None),
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    raw_bytes = await audio.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio payload exceeds 5 MB classroom safety cap")

    pack = load_pack(lang)
    pas, _ = _resolve_passage_for_scoring(db, caller, pack, passage_id)
    eff_grade = grade if grade is not None else int(pas["grade"])
    override_row = _resolve_state_benchmark_override(db, lang, eff_grade, state, pack)

    scored, speech_meta = await run_dual_pass_on_audio(
        assessment_id=assessment_id,
        student_id=student_id,
        lang=lang,
        passage_id=passage_id,
        raw_audio_bytes=raw_bytes,
        hint_transcript=hint_transcript,
        grade_override=eff_grade,
        override_bench_row=override_row,
    )
    _persist_scoring_result(db, scored, class_id, caller.org_path)
    append_audit_log(
        db,
        caller.user_id,
        "DUAL_PASS_SPEECH_PROCESSED",
        "assessment",
        assessment_id,
        speech_meta,
    )
    db.commit()
    return {
        "status": "completed",
        "speech_pipeline": speech_meta,
        "result": scored.model_dump(by_alias=True),
    }


@app.get("/v1/assessments/{assessment_id}/result")
def api_get_assessment_result(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Observation not found")
    if not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Access denied by org_path RLS")
    return json.loads(row.result_json)


class WordOverridePayload(BaseModel):
    word_idx: int
    new_status: WordStatus
    reason: str = "teacher_tap_override"
    state: str = "NATIONAL_REFERENCE"


@app.post("/v1/assessments/{assessment_id}/overrides")
def api_override_word(
    assessment_id: str,
    payload: WordOverridePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")

    current = AssessmentScoringResult.model_validate_json(row.result_json)
    old_status = (
        current.words[payload.word_idx].status_final
        if 0 <= payload.word_idx < len(current.words)
        else "unknown"
    )
    pack = load_pack(current.lang)
    override_row = _resolve_state_benchmark_override(db, current.lang, current.grade, payload.state, pack)
    updated = apply_word_override(
        result=current,
        pack=pack,
        word_idx=payload.word_idx,
        new_status=payload.new_status,
        reason=payload.reason,
        state=payload.state,
        override_bench_row=override_row,
    )
    _persist_scoring_result(db, updated, row.class_id, row.org_path, explicit_cycle_id=row.cycle_id)
    append_audit_log(
        db,
        caller.user_id,
        "WORD_OVERRIDDEN",
        "assessment",
        assessment_id,
        {
            "word_idx": payload.word_idx,
            "old_status": old_status,
            "new_status": payload.new_status,
            "reason": payload.reason,
            "new_wcpm": updated.metrics.wcpm,
        },
    )
    db.commit()
    return updated.model_dump(by_alias=True)


class ComprehensionAndNotesPayload(BaseModel):
    comprehension: ComprehensionResult | None = None
    notes: TeacherObservationNotes | None = None
    state: str = "NATIONAL_REFERENCE"


@app.post("/v1/assessments/{assessment_id}/comprehension")
def api_update_comprehension_and_notes(
    assessment_id: str,
    payload: ComprehensionAndNotesPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")

    current = AssessmentScoringResult.model_validate_json(row.result_json)
    pack = load_pack(current.lang)
    override_row = _resolve_state_benchmark_override(db, current.lang, current.grade, payload.state, pack)
    updated = apply_comprehension_and_notes(
        result=current,
        pack=pack,
        comprehension=payload.comprehension,
        notes=payload.notes,
        state=payload.state,
        override_bench_row=override_row,
    )
    _persist_scoring_result(db, updated, row.class_id, row.org_path, explicit_cycle_id=row.cycle_id)
    append_audit_log(
        db,
        caller.user_id,
        "COMPREHENSION_AND_NOTES_UPDATED",
        "assessment",
        assessment_id,
        {
            "comprehension": (
                f"{updated.comprehension.correct}/{updated.comprehension.asked}"
                if updated.comprehension
                else None
            ),
            "sba_level": updated.notes.sba_level if updated.notes else None,
            "reference_status": updated.benchmark.status,
        },
    )
    db.commit()
    return updated.model_dump(by_alias=True)


@app.post("/v1/assessments/{assessment_id}/approve")
def api_approve_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")

    current = AssessmentScoringResult.model_validate_json(row.result_json)
    current.approved = True
    _persist_scoring_result(db, current, row.class_id, row.org_path, explicit_cycle_id=row.cycle_id)
    append_audit_log(
        db,
        caller.user_id,
        "OBSERVATION_TEACHER_VERIFIED",
        "assessment",
        assessment_id,
        {
            "wcpm": current.metrics.wcpm,
            "stage_mode": current.stage_mode,
            "reference_status": current.benchmark.status,
            "sba_level": current.notes.sba_level if current.notes else None,
        },
    )
    db.commit()
    return current.model_dump(by_alias=True)


# ---------------- VOICE COMMAND PARSER (MOD-06) ----------------


class CommandParsePayload(BaseModel):
    text: str
    lang: str = "hi-IN"
    active_words: list[AlignedWordResult] | None = None


@app.post("/v1/commands/parse")
def api_parse_command(payload: CommandParsePayload):
    pack = load_pack(payload.lang)
    return parse_teacher_command(payload.text, pack, payload.active_words)


# ---------------- IDEMPOTENT OFFLINE OUTBOX SYNC (MOD-07 + SP-12) ----------------


class SyncEventIn(BaseModel):
    id: str
    assessment_id: str = "entity-sync"
    event_type: str
    payload: dict[str, Any]
    client_ts: str


class SyncBatchPayload(BaseModel):
    events: list[SyncEventIn]


def _apply_offline_entity_event(db: Session, caller: CallerContext, ev: SyncEventIn) -> None:
    """SP-12: Apply offline-queued School Platform writes with idempotency & conflict rules."""
    et = ev.event_type
    p = ev.payload

    if (
        et in ("AUTO_SCORED", "COMPREHENSION_RECORDED", "OBSERVATION_UPDATED", "ASSESSMENT_APPROVED")
        and "result" in p
    ):
        res = AssessmentScoringResult.model_validate(p["result"])
        _persist_scoring_result(db, res, p.get("class_id", "cls-3a"), caller.org_path)
        return

    if et == "CLASS_CREATED":
        cid = str(p.get("id") or f"cls-{uuid.uuid4().hex[:8]}")
        if not db.get(ClassModel, cid):
            cls = ClassModel(
                id=cid,
                school_id=caller.org_id,
                org_path=caller.org_path,
                grade=int(p.get("grade", 3)),
                section=str(p.get("section", "A"))[:16],
                label=str(p.get("label") or f"Class {p.get('grade', 3)}-{p.get('section', 'A')}")[:120],
                medium_lang=str(p.get("medium_lang", "hi-IN")),
                is_multigrade=bool(p.get("is_multigrade", False)),
                academic_year=str(p.get("academic_year", "2026-27")),
                rubric_id=SYSTEM_RUBRIC_ID,
                status="active",
                is_demo=False,
            )
            db.add(cls)
            if caller.role == "teacher":
                db.add(
                    TeacherClassAssignmentModel(
                        id=f"tca-{uuid.uuid4().hex[:8]}",
                        user_id=caller.user_id,
                        class_id=cid,
                        org_path=caller.org_path,
                        role="class_teacher",
                        created_at=now_iso(),
                    )
                )
        return

    if et == "CLASS_EDITED":
        cls = db.get(ClassModel, str(p.get("id", "")))
        if cls and is_within_org_scope(cls.org_path, caller.org_path):
            if "label" in p:
                cls.label = str(p["label"])[:120]
            if "medium_lang" in p:
                cls.medium_lang = str(p["medium_lang"])
            if "status" in p and p["status"] in ("active", "archived"):
                cls.status = str(p["status"])
        return

    if et == "STUDENT_ADDED":
        sid = str(p.get("id") or f"stu-{uuid.uuid4().hex[:10]}")
        cls = db.get(ClassModel, str(p.get("class_id", "cls-3a")))
        opath = cls.org_path if cls and is_within_org_scope(cls.org_path, caller.org_path) else caller.org_path
        if not db.get(StudentModel, sid):
            roll = int(p.get("roll_no", 1))
            grade = int(p.get("grade", cls.grade if cls else 3))
            lang = str(p.get("home_lang") or p.get("preferred_lang") or "hi-IN")
            cid = f"con-{sid}"
            db.add(
                ConsentModel(
                    id=cid,
                    student_id=sid,
                    org_path=opath,
                    guardian_type="offline_sync_onboarding",
                    scopes_json=json.dumps(["scores_only"]),
                    notice_lang=lang,
                    granted_at=ev.client_ts or now_iso(),
                )
            )
            db.add(
                StudentModel(
                    id=sid,
                    class_id=cls.id if cls else str(p.get("class_id", "cls-3a")),
                    org_path=opath,
                    grade=grade,
                    roll_no=roll,
                    student_ref=str(p.get("student_ref") or f"VN-{grade}A-{roll:03d}-{sid[-4:].upper()}"),
                    display_name=str(p.get("display_name") or f"Student {roll}")[:120],
                    preferred_lang=lang,
                    home_lang=lang,
                    status="active",
                    support_note=p.get("support_note"),
                    meta_version=int(p.get("meta_version", 1)),
                    active_consent_id=cid,
                )
            )
        return

    if et == "STUDENT_EDITED":
        # SP-12 Conflict Rule: Student metadata last-writer-wins using meta_version!
        stu = db.get(StudentModel, str(p.get("id", "")))
        if stu and is_within_org_scope(stu.org_path, caller.org_path):
            cur_ver = stu.meta_version or 1
            inc_ver = int(p.get("meta_version", 0))
            if inc_ver >= cur_ver:
                if "display_name" in p and p["display_name"]:
                    stu.display_name = str(p["display_name"])[:120]
                if "home_lang" in p and p["home_lang"]:
                    stu.home_lang = str(p["home_lang"])
                    stu.preferred_lang = stu.home_lang
                if "grade" in p and p["grade"] is not None:
                    stu.grade = int(p["grade"])
                if "support_note" in p:
                    stu.support_note = str(p["support_note"] or "") or None
                stu.meta_version = inc_ver if inc_ver > cur_ver else cur_ver + 1
        return

    if et == "CONTENT_META_CREATED":
        cid = str(p.get("id") or f"cnt-{uuid.uuid4().hex[:10]}")
        if not db.get(ContentItemModel, cid) and p.get("text"):
            src_id = f"csrc-{uuid.uuid4().hex[:8]}"
            db.add(
                ContentSourceModel(
                    id=src_id,
                    school_id=caller.org_id,
                    org_path=caller.org_path,
                    kind="curriculum" if p.get("kind") == "known_text" else "assessment_bank",
                    title=str(p.get("title", "Offline Draft"))[:200],
                    rights_attested=True,
                    uploaded_by=caller.user_id,
                    created_at=ev.client_ts or now_iso(),
                )
            )
            txt = str(p["text"])
            scr, sug_lang = detect_script_and_lang(txt)
            lang = str(p.get("lang") or sug_lang)
            kind = "unknown_text" if p.get("kind") == "unknown_text" else "known_text"
            sents, mets, warns = compute_content_metrics(txt, lang, kind, int(p.get("grade", 3)), int(p.get("grade", 3)), p.get("questions", []))
            db.add(
                ContentItemModel(
                    id=cid,
                    source_id=src_id,
                    school_id=caller.org_id,
                    org_path=caller.org_path,
                    lang=lang,
                    script=scr,
                    lang_confirmed=True,
                    grade_min=int(p.get("grade", 3)),
                    grade_max=int(p.get("grade", 3)),
                    kind=kind,
                    title=str(p.get("title", "Offline Unit"))[:200],
                    text=txt,
                    sentences_json=json.dumps(sents, ensure_ascii=False),
                    metrics_json=json.dumps(mets),
                    questions_json=json.dumps(p.get("questions", []), ensure_ascii=False),
                    warnings_json=json.dumps(warns, ensure_ascii=False),
                    review_status="draft",
                    created_by=caller.user_id,
                    created_at=ev.client_ts or now_iso(),
                )
            )
        return

    if et == "RUBRIC_RATED":
        # SP-12: Ratings are append-only!
        rr_id = f"rrat-{ev.id[:12]}"
        if not db.get(RubricRatingModel, rr_id):
            asm_id = str(p.get("assessment_id") or ev.assessment_id)
            stu_id = str(p.get("student_id", ""))
            rub_id = str(p.get("rubric_id") or SYSTEM_RUBRIC_ID)
            rub = db.get(RubricModel, rub_id)
            db.add(
                RubricRatingModel(
                    id=rr_id,
                    assessment_id=asm_id,
                    student_id=stu_id,
                    org_path=caller.org_path,
                    rubric_id=rub_id,
                    rubric_version=rub.version if rub else 1,
                    ratings_json=json.dumps(p.get("ratings", {})),
                    rated_by=caller.user_id,
                    rated_at=ev.client_ts or now_iso(),
                    source="offline_teacher_confirmed",
                )
            )
        return

    if et == "SUPPORT_PLAN_SAVED":
        pid = str(p.get("id") or f"sp-{ev.id[:10]}")
        if not db.get(SupportPlanModel, pid) and p.get("student_id"):
            db.add(
                SupportPlanModel(
                    id=pid,
                    student_id=str(p["student_id"]),
                    org_path=caller.org_path,
                    focus=str(p.get("focus", "Reading support"))[:200],
                    activities_json=json.dumps(p.get("activities", [])),
                    review_date=str(p.get("review_date", "2026-12-15")),
                    status="active",
                    created_by=caller.user_id,
                    created_at=ev.client_ts or now_iso(),
                    updated_at=now_iso(),
                )
            )
        return

    if et == "RECOMMENDATION_DECIDED":
        rec = db.get(LevelRecommendationModel, str(p.get("recommendation_id", "")))
        if rec and is_within_org_scope(rec.org_path, caller.org_path):
            rec.status = "accepted" if p.get("decision") == "accept" else "declined"
            rec.decision_reason = p.get("reason")
            rec.decided_by = caller.user_id
            rec.decided_at = ev.client_ts or now_iso()
        return

    if et == "ANECDOTAL_NOTE_ADDED":
        nid = str(p.get("id") or f"note-{ev.id[:10]}")
        if not db.get(AnecdotalNoteModel, nid) and p.get("student_id") and p.get("text"):
            db.add(
                AnecdotalNoteModel(
                    id=nid,
                    student_id=str(p["student_id"]),
                    org_path=caller.org_path,
                    text=str(p["text"])[:600],
                    tag=str(p.get("tag", "reading_habit")),
                    by_user=caller.user_id,
                    ts=ev.client_ts or now_iso(),
                )
            )
        return

    if et == "STUDENT_MARKED_ABSENT":
        cid = str(p.get("cycle_id") or "cyc-default")
        cls_id = str(p.get("class_id") or "cls-3a")
        stu_id = str(p.get("student_id") or "")
        if stu_id:
            st_val = "absent" if p.get("status", "absent") == "absent" else "pending"
            existing_st = db.scalar(
                select(CycleStudentStatusModel).where(
                    CycleStudentStatusModel.class_id == cls_id,
                    CycleStudentStatusModel.cycle_id == cid,
                    CycleStudentStatusModel.student_id == stu_id,
                )
            )
            if existing_st:
                existing_st.status = st_val
                existing_st.marked_absent_at = ev.client_ts if st_val == "absent" else None
                existing_st.updated_at = now_iso()
            else:
                db.add(
                    CycleStudentStatusModel(
                        id=f"css-{ev.id[:10]}",
                        cycle_id=cid,
                        class_id=cls_id,
                        student_id=stu_id,
                        org_path=caller.org_path,
                        status=st_val,
                        marked_absent_at=ev.client_ts if st_val == "absent" else None,
                        updated_at=now_iso(),
                    )
                )


@app.post("/v1/sync/events")
def api_sync_events(
    batch: SyncBatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    accepted = 0
    deduplicated = 0
    for ev in batch.events:
        exists = db.get(AssessmentEventModel, ev.id)
        if exists:
            deduplicated += 1
            continue
        db.add(
            AssessmentEventModel(
                id=ev.id,
                assessment_id=ev.assessment_id,
                org_path=caller.org_path,
                event_type=ev.event_type,
                payload_json=json.dumps(ev.payload, ensure_ascii=False),
                actor_id=caller.user_id,
                client_ts=ev.client_ts,
                server_ts=now_iso(),
            )
        )
        _apply_offline_entity_event(db, caller, ev)
        db.flush()
        accepted += 1

    if accepted:
        append_audit_log(
            db,
            caller.user_id,
            "OUTBOX_EVENTS_SYNCED",
            "sync_batch",
            f"batch-{accepted}",
            {"accepted": accepted, "deduplicated": deduplicated},
        )
    db.commit()
    return {
        "accepted": accepted,
        "deduplicated": deduplicated,
        "server_ts": now_iso(),
    }


# ---------------- REPORTS & OPEN `reading_observation.v1` EXPORTS (MOD-09 + SP-07 + SP-11) ----------------


def _build_report_html_for_id(assessment_id: str, db: Session, caller: CallerContext) -> str:
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")

    stu = db.get(StudentModel, row.student_id)
    cls = db.get(ClassModel, row.class_id)
    sch = db.get(OrgModel, cls.school_id) if cls else None
    pack = load_pack(row.lang)
    pas = next((p for p in pack["passages"] if p["id"] == row.passage_id), None)
    cnt = db.get(ContentItemModel, row.passage_id) if not pas else None
    pas_title = pas["title"] if pas else (cnt.title if cnt else row.passage_id)
    assessment_dict = json.loads(row.result_json)
    grade_lbl = "Balvatika" if row.grade == 0 else f"Class {row.grade}"

    rr = db.scalar(select(RubricRatingModel).where(RubricRatingModel.assessment_id == row.id))
    rr_dict = (
        {"rubric_id": rr.rubric_id, "rubric_version": rr.rubric_version, "ratings": json.loads(rr.ratings_json)}
        if rr
        else None
    )

    return render_report_card_html(
        assessment=assessment_dict,
        student_ref=stu.student_ref if stu else row.student_id,
        student_name=stu.display_name if stu else None,
        school_name=sch.name if sch else "Government Primary School",
        udise_code=sch.udise_code if sch and sch.udise_code else "09140200102",
        class_label=f"{grade_lbl} ({cls.label or cls.section})" if cls else grade_lbl,
        pack_manifest=pack["manifest"],
        passage_title=pas_title,
        created_at=row.created_at,
        rubric_rating=rr_dict,
    )


@app.get("/v1/assessments/{assessment_id}/report.html", response_class=HTMLResponse)
def api_report_html(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    return HTMLResponse(_build_report_html_for_id(assessment_id, db, caller))


@app.get("/v1/assessments/{assessment_id}/report.pdf")
def api_report_pdf(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    html_doc = _build_report_html_for_id(assessment_id, db, caller)
    body, media_type = try_render_pdf_bytes(html_doc)
    headers = {}
    if media_type == "application/pdf":
        headers["Content-Disposition"] = f'inline; filename="vaaninipun_observation_{assessment_id}.pdf"'
    return Response(content=body, media_type=media_type, headers=headers)


@app.get("/v1/assessments/{assessment_id}/observation.v1.json")
def api_export_reading_observation_v1(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")
    stu = db.get(StudentModel, row.student_id)
    cls = db.get(ClassModel, row.class_id)
    sch = db.get(OrgModel, cls.school_id) if cls else None
    rr = db.scalar(select(RubricRatingModel).where(RubricRatingModel.assessment_id == row.id))
    rr_dict = (
        {"rubric_id": rr.rubric_id, "rubric_version": rr.rubric_version, "ratings": json.loads(rr.ratings_json)}
        if rr
        else None
    )
    sls = db.scalar(select(StudentLevelStateModel).where(StudentLevelStateModel.student_id == row.student_id))
    lvl_dict = {"level_id": sls.level_id, "tier": sls.tier} if sls else None

    return build_reading_observation_v1(
        assessment=json.loads(row.result_json),
        student_ref=stu.student_ref if stu else row.student_id,
        school_udise=sch.udise_code if sch and sch.udise_code else "09140200102",
        created_at=row.created_at,
        cycle_id=row.cycle_id,
        rubric_rating=rr_dict,
        reading_level=lvl_dict,
    )


@app.get("/v1/assessments/{assessment_id}/export.json")
def api_export_assessment_json(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")
    return json.loads(row.result_json)


@app.get("/v1/exports/templates")
def api_export_templates():
    return {"templates": list_export_templates()}


@app.get("/v1/classes/{class_id}/export.csv")
def api_export_class_csv(
    class_id: str,
    template: str = Query(default="vaaninipun_observation_v1"),
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class export")

    sch = db.get(OrgModel, cls.school_id)
    students = {
        s.id: s
        for s in db.scalars(select(StudentModel).where(StudentModel.class_id == class_id)).all()
    }
    ratings_by_asm = {
        r.assessment_id: r
        for r in db.scalars(select(RubricRatingModel).where(RubricRatingModel.org_path == cls.org_path)).all()
    }
    levels_by_stu = {
        l.student_id: l.level_id
        for l in db.scalars(select(StudentLevelStateModel).where(StudentLevelStateModel.org_path == cls.org_path)).all()
    }
    assessments = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == class_id)
        .order_by(AssessmentModel.created_at.desc())
    ).all()
    if cycle:
        assessments = [a for a in assessments if a.cycle_id == cycle or a.cycle_label == cycle]

    rows_ctx: list[dict[str, Any]] = []
    for a in assessments:
        stu = students.get(a.student_id)
        res = json.loads(a.result_json)
        m = res["metrics"]
        bench = res.get("benchmark", {})
        rr = ratings_by_asm.get(a.id)
        rmap = json.loads(rr.ratings_json) if rr else {}
        rows_ctx.append({
            "school_code": sch.udise_code if sch else "09140200102",
            "academic_year": cls.academic_year,
            "cycle_id": a.cycle_id or "",
            "hpc_term": a.cycle_label,
            "grade": a.grade,
            "section": cls.section,
            "roll_no": stu.roll_no if stu else 0,
            "student_ref": stu.student_ref if stu else a.student_id,
            "assessment_id": a.id,
            "assessment_date": a.created_at[:10],
            "lang": a.lang,
            "content_kind": a.content_kind,
            "readiness_level": res.get("readiness_level", "L0"),
            "stage_mode": a.stage_mode,
            "passage_id": a.passage_id,
            "mode": a.mode,
            "words_attempted": m["words_attempted"],
            "words_correct": m["words_correct"],
            "wcpm": a.wcpm if a.stage_mode not in ("letter_sound_word_checklist", "sentence_reading") else "",
            "aksharas_per_min": a.aksharas_per_min if a.stage_mode not in ("letter_sound_word_checklist", "sentence_reading") else "",
            "accuracy_pct": a.accuracy_pct,
            "comprehension_correct": a.comprehension_correct if a.comprehension_correct is not None else "",
            "comprehension_asked": a.comprehension_asked if a.comprehension_asked is not None else "",
            "sba_level": a.sba_level or "",
            "rubric_accuracy": rmap.get("accuracy", ""),
            "rubric_speed": rmap.get("speed", ""),
            "rubric_expression": rmap.get("expression", ""),
            "rubric_comprehension": rmap.get("comprehension", ""),
            "rubric_version": rr.rubric_version if rr else "",
            "reading_level": levels_by_stu.get(a.student_id, ""),
            "ecl_codes": ";".join(bench.get("ecl_codes", [])),
            "omissions": m["omissions"],
            "substitutions": m["substitutions"],
            "insertions": m["insertions"],
            "self_corrections": m["self_corrections"],
            "repetitions": m["repetitions"],
            "pause_count": m["prosody"]["pause_count"],
            "cadence": a.cadence,
            "prosody_quality": m["prosody"]["prosody_quality"],
            "benchmark_status": a.benchmark_status,
            "override_count": a.override_count,
            "engine_ver": a.engine_ver,
            "pack_ver": a.pack_ver,
            "benchmark_ver": a.benchmark_ver,
            "version_stamp": f"{a.engine_ver}/{a.pack_ver}/{a.benchmark_ver}",
        })

    csv_text, filename = render_class_csv(rows_ctx, template)
    if not caller.is_api_token:
        append_audit_log(
            db,
            caller.user_id,
            "OBSERVATION_CSV_EXPORTED",
            "class",
            class_id,
            {"template": template, "row_count": len(rows_ctx)},
        )
        db.commit()
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------- ANALYTICS, BLACKBOARD MINI-LESSON & K-ANONYMITY (MOD-10) ----------------


@app.get("/v1/analytics/class/{class_id}")
def api_class_analytics(
    class_id: str,
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Teacher-level class analytics restricted to school staff")

    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Cross-school or unassigned class access denied")

    assessments = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == class_id)
        .order_by(AssessmentModel.created_at.asc())
    ).all()
    if cycle:
        assessments = [a for a in assessments if a.cycle_id == cycle or a.cycle_label == cycle]

    latest_by_student: dict[str, AssessmentModel] = {}
    for a in assessments:
        latest_by_student[a.student_id] = a

    ref_dist = {
        "within_reference": 0,
        "above_reference": 0,
        "below_reference": 0,
        "incomplete": 0,
        "observation_only": 0,
    }
    sba_dist = {"level_1": 0, "level_2": 0, "level_3": 0, "level_4": 0}
    akshara_counter: Counter[str] = Counter()
    word_counter: Counter[str] = Counter()

    for a in latest_by_student.values():
        ref_dist[a.benchmark_status if a.benchmark_status in ref_dist else "incomplete"] += 1
        if a.sba_level in sba_dist:
            sba_dist[a.sba_level] += 1
        res = json.loads(a.result_json)
        for w in res["words"]:
            if w["status_final"] in ("omitted", "substituted", "uncertain"):
                word_counter[w["expected"]] += 1
                for ak in w.get("aksharas", []):
                    if len(ak) >= 2:
                        akshara_counter[ak] += 1

    top_aksharas = [{"akshara": k, "error_count": v} for k, v in akshara_counter.most_common(6)]
    top_words = [{"word": k, "error_count": v} for k, v in word_counter.most_common(6)]
    drill_aks = [x["akshara"] for x in top_aksharas[:3]]
    drill_words = [x["word"] for x in top_words[:4]]

    blackboard_drill = {
        "duration_min": 10,
        "title": "Next-Period 10-Minute Blackboard Blending Drill",
        "target_aksharas": drill_aks,
        "target_words": drill_words,
        "steps": [
            f"Minutes 0–3 (Sound-Symbol Warmup): Write {', '.join(drill_aks) if drill_aks else 'today’s matra blends'} large on the blackboard and clap each akshara aloud together.",
            f"Minutes 3–7 (Word Decoding): Break {', '.join(drill_words) if drill_words else 'sight words'} into akshara chunks, then blend them smoothly without rushing.",
            "Minutes 7–10 (Peer Buddy Read — SBA Level IV): Pair Level III/IV readers with Level I/II peers for joyful 2-sentence partner reading [S1:p137].",
        ],
    }

    return {
        "class_id": class_id,
        "students_assessed": len(latest_by_student),
        "reference_distribution": ref_dist,
        "sba_distribution": sba_dist,
        "avg_wcpm": round(
            sum(a.wcpm for a in latest_by_student.values()) / max(1, len(latest_by_student)), 1
        ),
        "avg_accuracy": round(
            sum(a.accuracy_pct for a in latest_by_student.values()) / max(1, len(latest_by_student)), 1
        ),
        "akshara_bottlenecks": top_aksharas,
        "missed_words": top_words,
        "blackboard_drill": blackboard_drill,
        "practice_recommendation": (
            "10-minute joyful choral reading & peer-buddy practice focusing on the top missed akshara clusters above."
        ),
    }


@app.get("/v1/analytics/aggregate")
def api_aggregate_analytics(
    org_id: str = Query(default="blk-01"),
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    org = db.get(OrgModel, org_id)
    target_path = org.org_path if org else DEFAULT_BLOCK_ORG_PATH

    all_assessments = db.scalars(select(AssessmentModel)).all()
    scoped = [
        a for a in all_assessments
        if is_within_org_scope(a.org_path, target_path)
        and (cycle is None or a.cycle_id == cycle or a.cycle_label == cycle)
    ]

    by_lang: dict[str, list[AssessmentModel]] = {}
    for a in scoped:
        by_lang.setdefault(a.lang, []).append(a)

    cohorts = []
    unique_students_total = len({a.student_id for a in scoped})
    if unique_students_total >= 10:
        within_cnt = sum(1 for a in scoped if a.benchmark_status in ("within_reference", "above_reference"))
        cohorts.append({
            "cohort": "All Block Languages Combined (Non-Comparable WCPM Summary)",
            "student_count": unique_students_total,
            "suppressed_k_anonymity": False,
            "avg_wcpm": round(sum(a.wcpm for a in scoped) / len(scoped), 1),
            "avg_accuracy_pct": round(sum(a.accuracy_pct for a in scoped) / len(scoped), 1),
            "pct_within_reference": round((within_cnt / len(scoped)) * 100, 1),
            "override_rate_pct": round(
                (sum(a.override_count for a in scoped) / max(1, len(scoped) * 40)) * 100, 2
            ),
        })

    for lang_code, items in sorted(by_lang.items()):
        stu_n = len({x.student_id for x in items})
        if stu_n < 10:
            cohorts.append({
                "cohort": lang_code,
                "student_count": None,
                "suppressed_k_anonymity": True,
                "reason": "Cohort suppressed (n < 10 students) to protect child privacy under k-anonymity minimisation policy.",
            })
        else:
            cohorts.append({
                "cohort": lang_code,
                "student_count": stu_n,
                "suppressed_k_anonymity": False,
                "avg_wcpm": round(sum(x.wcpm for x in items) / len(items), 1),
                "avg_accuracy_pct": round(sum(x.accuracy_pct for x in items) / len(items), 1),
            })

    return {
        "org_id": org_id,
        "org_name": org.name if org else "Block Aggregate",
        "k_anonymity_threshold": 10,
        "pii_exposed": False,
        "sba_caveat": "School-based observations (SBA) for teacher/block academic support — distinct from sample-based NAS/SAS surveys [S1:p24,p204].",
        "cohorts": cohorts,
    }


# ---------------- CHILD PRIVACY, CONSENT & AUDIT LEDGER (MOD-11 + SP-10 + SP-14) ----------------


class ConsentCreatePayload(BaseModel):
    student_id: str
    guardian_type: str = "parent_or_guardian"
    scopes: list[str] = Field(default_factory=lambda: ["scores_only"])
    notice_lang: str = "hi-IN"
    informed_via: str = "ptm_in_person"


@app.post("/v1/consents")
def api_record_consent(
    payload: ConsentCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cid = f"con-{uuid.uuid4().hex[:10]}"
    now_s = now_iso()
    entry = ConsentModel(
        id=cid,
        student_id=payload.student_id,
        org_path=caller.org_path,
        guardian_type=payload.guardian_type,
        scopes_json=json.dumps(payload.scopes),
        notice_lang=payload.notice_lang,
        informed_via=payload.informed_via,
        informed_at=now_s,
        granted_at=now_s,
    )
    db.add(entry)
    stu = db.get(StudentModel, payload.student_id)
    if stu and is_within_org_scope(stu.org_path, caller.org_path):
        stu.active_consent_id = cid
    append_audit_log(
        db,
        caller.user_id,
        "CONSENT_RECORDED",
        "student",
        payload.student_id,
        {"consent_id": cid, "scopes": payload.scopes, "lang": payload.notice_lang, "informed_via": payload.informed_via},
    )
    db.commit()
    return {"consent_id": cid, "scopes": payload.scopes, "informed_via": payload.informed_via}


@app.delete("/v1/students/{student_id}/data")
def api_delete_student_data(
    student_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found in authorized school scope")

    res = purge_single_student_cascade(db, stu, caller.user_id, reason="direct_purge_request")
    db.commit()
    return res


@app.get("/v1/audit/logs")
def api_list_audit_logs(
    limit: int = Query(default=25, le=100),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.is_authenticated and caller.role not in ("head_teacher", "state_admin"):
        raise HTTPException(status_code=403, detail="Audit log viewer is restricted to the Head Teacher")

    rows = db.scalars(select(AuditLogModel).order_by(AuditLogModel.seq.desc()).limit(limit)).all()
    verification = verify_audit_chain(db)
    return {
        "chain_integrity": verification,
        "logs": [
            {
                "seq": r.seq,
                "actor_id": r.actor_id,
                "action": r.action,
                "target_type": r.target_type,
                "target_id": r.target_id,
                "diff": json.loads(r.diff_json),
                "prev_hash": r.prev_hash[:16] + "…",
                "row_hash": r.row_hash[:16] + "…",
                "ts": r.ts,
            }
            for r in rows
        ],
    }
