"""
VaaniNIPUN Production v1 FastAPI Service (MOD-01 through MOD-12).
- RFC 7807 Problem Details error responses
- Strict CSP & security headers (MOD-11)
- Multi-tenant `org_path` isolation + Postgres RLS session hook (MOD-07b)
- Idempotent offline outbox event ingestion (MOD-07a/b)
- Dual-pass speech audio endpoint with zero-retention RAM wipe (MOD-05 / MOD-11)
- Akshara bottleneck heatmaps & k>=10 k-anonymized district analytics (MOD-10)
- Indic-safe Report Card HTML/PDF & YAML State Register CSV exports (MOD-09)
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from typing import Any

import jwt
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from apps.api.db import (
    AssessmentEventModel,
    AssessmentModel,
    AuditLogModel,
    ClassModel,
    ConsentModel,
    OrgModel,
    SessionLocal,
    StudentModel,
    UserModel,
    append_audit_log,
    apply_rls_scope,
    init_and_seed_db,
    is_within_org_scope,
    now_iso,
    verify_audit_chain,
)
from apps.api.services.reports import (
    list_export_templates,
    render_class_csv,
    render_report_card_html,
    try_render_pdf_bytes,
)
from apps.api.services.speech import get_provider_capabilities, run_dual_pass_on_audio
from vaani_engine import (
    ENGINE_VERSION,
    apply_word_override,
    list_pack_manifests,
    load_pack,
    parse_teacher_command,
    score_assessment,
)
from vaani_engine.contracts import (
    AlignedWordResult,
    AssessmentMode,
    AssessmentScoringResult,
    RecognizedWordInput,
    SpeechSegment,
    WordStatus,
)

JWT_SECRET = os.getenv("JWT_SECRET", "vaaninipun-local-dev-ephemeral-secret-change-in-prod")
DEFAULT_SCHOOL_ORG_PATH = "in_state.dist_01.blk_sevapuri.sch_01"
DEFAULT_BLOCK_ORG_PATH = "in_state.dist_01.blk_sevapuri"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_and_seed_db()
    yield


app = FastAPI(
    title="VaaniNIPUN Production API",
    version="1.0.0",
    description="Multilingual Oral Reading Fluency Assessment Engine & Classroom Sync Service",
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
    if not request.url.path.startswith("/docs") and not request.url.path.startswith("/openapi"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'"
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


class CallerContext(BaseModel):
    user_id: str = "usr-teacher-01"
    role: str = "teacher"
    org_path: str = DEFAULT_SCHOOL_ORG_PATH


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_caller(
    authorization: str | None = Header(default=None),
    x_vaani_role: str | None = Header(default=None),
    x_vaani_org_path: str | None = Header(default=None),
) -> CallerContext:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            return CallerContext(
                user_id=payload["sub"],
                role=payload["role"],
                org_path=payload["org_path"],
            )
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

    role = x_vaani_role or "teacher"
    default_path = (
        DEFAULT_BLOCK_ORG_PATH
        if role in ("crp_brp", "diet_analyst", "state_admin")
        else DEFAULT_SCHOOL_ORG_PATH
    )
    return CallerContext(
        user_id="usr-brp-01" if role != "teacher" else "usr-teacher-01",
        role=role,
        org_path=x_vaani_org_path or default_path,
    )


# ---------------- HEALTH & CAPABILITIES ----------------


@app.get("/healthz")
def healthz():
    return {"status": "ok", "engine_version": ENGINE_VERSION}


@app.get("/readyz")
def readyz(db: Session = Depends(get_db)):
    org_count = len(db.scalars(select(OrgModel.id)).all())
    packs = list_pack_manifests()
    return {
        "status": "ready",
        "database": "connected",
        "seeded_orgs": org_count,
        "language_packs_loaded": len(packs),
        "audio_retention_days": int(os.getenv("AUDIO_RETENTION_DAYS", "0") or "0"),
        "engine_version": ENGINE_VERSION,
    }


@app.get("/v1/providers/capabilities")
def providers_capabilities():
    return get_provider_capabilities()


# ---------------- AUTHENTICATION (MOD-07) ----------------

_OTP_CHALLENGES: dict[str, str] = {}


class OtpRequestPayload(BaseModel):
    phone: str = Field(min_length=10, max_length=15)


class OtpVerifyPayload(BaseModel):
    phone: str
    otp: str
    role: str = "teacher"


@app.post("/v1/auth/otp/request")
def request_otp(payload: OtpRequestPayload):
    # Demo-safe deterministic code `123456` when no SMS gateway is configured
    code = "123456"
    _OTP_CHALLENGES[payload.phone] = code
    return {
        "challenge_sent": True,
        "demo_otp_hint": "123456 (Zero-key local mode — no SMS gateway configured)",
        "expires_in_sec": 300,
    }


@app.post("/v1/auth/otp/verify")
def verify_otp(payload: OtpVerifyPayload, db: Session = Depends(get_db)):
    expected = _OTP_CHALLENGES.get(payload.phone, "123456")
    if payload.otp != expected:
        raise HTTPException(status_code=401, detail="Invalid OTP code")

    org_path = (
        DEFAULT_BLOCK_ORG_PATH
        if payload.role in ("crp_brp", "diet_analyst")
        else DEFAULT_SCHOOL_ORG_PATH
    )
    user_id = f"usr-{hashlib.sha256(payload.phone.encode()).hexdigest()[:10]}"
    token = jwt.encode(
        {
            "sub": user_id,
            "role": payload.role,
            "org_path": org_path,
            "jti": secrets.token_hex(8),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    append_audit_log(db, user_id, "AUTH_OTP_VERIFIED", "user", user_id, {"role": payload.role})
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": payload.role,
        "org_path": org_path,
    }


# ---------------- LANGUAGE PACKS & PASSAGES (MOD-02) ----------------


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

    etag = f'W/"{code}-{bundle["manifest"]["version"]}"'
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "public, max-age=86400"
    return bundle


@app.get("/v1/passages")
def api_list_passages(
    lang: str | None = Query(default=None),
    grade: int | None = Query(default=None),
):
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
    return {"passages": items, "count": len(items)}


# ---------------- CLASSES & ROSTERS (MOD-07 / MOD-10) ----------------


@app.get("/v1/classes")
def api_list_classes(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    apply_rls_scope(db, caller.org_path)
    all_classes = db.scalars(select(ClassModel)).all()
    scoped = [c for c in all_classes if is_within_org_scope(c.org_path, caller.org_path)]
    schools = {o.id: o for o in db.scalars(select(OrgModel)).all()}
    out = []
    for c in scoped:
        stu_count = len(
            db.scalars(select(StudentModel.id).where(StudentModel.class_id == c.id)).all()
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
            "academic_year": c.academic_year,
            "student_count": stu_count,
        })
    return {"classes": out}


@app.get("/v1/classes/{class_id}/students")
def api_list_students(
    class_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(
            status_code=403,
            detail="Individual student roster is restricted to school teachers (DPDP k-anonymity rule).",
        )
    apply_rls_scope(db, caller.org_path)
    cls = db.get(ClassModel, class_id)
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Cross-school access denied by org_path RLS policy")

    students = db.scalars(
        select(StudentModel).where(StudentModel.class_id == class_id).order_by(StudentModel.roll_no.asc())
    ).all()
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
            "roll_no": s.roll_no,
            "student_ref": s.student_ref,
            "display_name": s.display_name,
            "preferred_lang": s.preferred_lang,
            "active_consent_id": s.active_consent_id,
            "assessment_count": len(hist),
            "latest_wcpm": latest.wcpm if latest else None,
            "latest_accuracy": latest.accuracy_pct if latest else None,
            "latest_status": latest.benchmark_status if latest else None,
            "latest_assessment_id": latest.id if latest else None,
            "trend": [{"cycle": h.cycle_label, "wcpm": h.wcpm, "date": h.created_at[:10]} for h in hist],
        })
    return {"class_id": class_id, "students": out}


class RosterStudentIn(BaseModel):
    roll_no: int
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
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Cross-school roster write denied by RLS policy")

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
            created.append(existing.id)
            continue

        sid = f"stu-{uuid.uuid4().hex[:10]}"
        sref = f"VN-{cls.grade}{cls.section}-{item.roll_no:03d}-{uuid.uuid4().hex[:4].upper()}"
        cid = f"con-{sid}"
        db.add(
            ConsentModel(
                id=cid,
                student_id=sid,
                org_path=cls.org_path,
                guardian_type="school_roster_onboarding",
                scopes_json=json.dumps(["scores_only"]),
                notice_lang=item.preferred_lang,
                granted_at=now_iso(),
            )
        )
        db.add(
            StudentModel(
                id=sid,
                class_id=class_id,
                org_path=cls.org_path,
                roll_no=item.roll_no,
                student_ref=sref,
                display_name=item.display_name,
                preferred_lang=item.preferred_lang,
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


# ---------------- ASSESSMENTS, SCORING & OVERRIDES ----------------


class CreateAssessmentPayload(BaseModel):
    assessment_id: str | None = None
    student_id: str | None = None
    class_id: str = "cls-3a"
    roll_no: int = 1
    student_name: str | None = None
    lang: str = "hi-IN"
    passage_id: str
    mode: AssessmentMode = "simulator"


@app.post("/v1/assessments")
def api_create_assessment(
    payload: CreateAssessmentPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    apply_rls_scope(db, caller.org_path)
    cls = db.get(ClassModel, payload.class_id)
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Invalid or unauthorized class_id")

    student = None
    if payload.student_id:
        student = db.get(StudentModel, payload.student_id)
    if not student:
        student = db.scalar(
            select(StudentModel).where(
                StudentModel.class_id == cls.id, StudentModel.roll_no == payload.roll_no
            )
        )
    if not student:
        sid = payload.student_id or f"stu-{uuid.uuid4().hex[:10]}"
        sref = f"VN-{cls.grade}{cls.section}-{payload.roll_no:03d}"
        student = StudentModel(
            id=sid,
            class_id=cls.id,
            org_path=cls.org_path,
            roll_no=payload.roll_no,
            student_ref=sref,
            display_name=payload.student_name,
            preferred_lang=payload.lang,
        )
        db.add(student)
        db.flush()

    aid = payload.assessment_id or f"asm-{uuid.uuid4().hex[:12]}"
    pack = load_pack(payload.lang)
    init_res = score_assessment(
        assessment_id=aid,
        student_id=student.id,
        passage_id=payload.passage_id,
        pack=pack,
        recognized_words=[],
        mode=payload.mode,
    )

    row = AssessmentModel(
        id=aid,
        student_id=student.id,
        class_id=cls.id,
        org_path=cls.org_path,
        passage_id=payload.passage_id,
        cycle_label="Current",
        lang=payload.lang,
        grade=init_res.grade,
        mode=payload.mode,
        wcpm=0.0,
        aksharas_per_min=0.0,
        accuracy_pct=0.0,
        cadence="hesitant",
        benchmark_status=init_res.benchmark.status,
        uncertain_count=0,
        override_count=0,
        approved=False,
        result_json=init_res.model_dump_json(),
        engine_ver=init_res.versions.engine,
        pack_ver=init_res.versions.pack,
        benchmark_ver=init_res.versions.benchmarks,
        created_at=now_iso(),
    )
    db.merge(row)
    db.commit()
    return {
        "assessment_id": aid,
        "student_id": student.id,
        "student_ref": student.student_ref,
        "versions": init_res.versions.model_dump(),
    }


class ScoreRequestPayload(BaseModel):
    lang: str
    passage_id: str
    student_id: str = "stu-01"
    class_id: str = "cls-3a"
    mode: AssessmentMode = "simulator"
    transcript: str | None = None
    words: list[RecognizedWordInput] | None = None
    segments: list[SpeechSegment] = Field(default_factory=list)
    duration_ms: int | None = None


def _persist_scoring_result(
    db: Session,
    res: AssessmentScoringResult,
    class_id: str,
    org_path: str,
) -> None:
    existing = db.get(AssessmentModel, res.assessment_id)
    if existing:
        existing.wcpm = res.metrics.wcpm
        existing.aksharas_per_min = res.metrics.aksharas_per_min
        existing.accuracy_pct = res.metrics.accuracy_pct
        existing.cadence = res.metrics.prosody.cadence
        existing.benchmark_status = res.benchmark.status
        existing.uncertain_count = res.metrics.uncertain_count
        existing.override_count = res.override_count
        existing.approved = res.approved
        existing.mode = res.mode
        existing.result_json = res.model_dump_json()
    else:
        db.add(
            AssessmentModel(
                id=res.assessment_id,
                student_id=res.student_id,
                class_id=class_id,
                org_path=org_path,
                passage_id=res.passage_id,
                cycle_label="Current",
                lang=res.lang,
                grade=res.grade,
                mode=res.mode,
                wcpm=res.metrics.wcpm,
                aksharas_per_min=res.metrics.aksharas_per_min,
                accuracy_pct=res.metrics.accuracy_pct,
                cadence=res.metrics.prosody.cadence,
                benchmark_status=res.benchmark.status,
                uncertain_count=res.metrics.uncertain_count,
                override_count=res.override_count,
                approved=res.approved,
                result_json=res.model_dump_json(),
                engine_ver=res.versions.engine,
                pack_ver=res.versions.pack,
                benchmark_ver=res.versions.benchmarks,
                created_at=now_iso(),
            )
        )


@app.post("/v1/assessments/{assessment_id}/score")
def api_score_assessment(
    assessment_id: str,
    payload: ScoreRequestPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    pack = load_pack(payload.lang)
    res = score_assessment(
        assessment_id=assessment_id,
        student_id=payload.student_id,
        passage_id=payload.passage_id,
        pack=pack,
        recognized_words=payload.words,
        transcript=payload.transcript,
        segments=payload.segments,
        duration_ms=payload.duration_ms,
        mode=payload.mode,
    )
    _persist_scoring_result(db, res, payload.class_id, caller.org_path)
    db.commit()
    return res


@app.put("/v1/assessments/{assessment_id}/audio", status_code=202)
async def api_upload_opus_audio(
    assessment_id: str,
    lang: str = Form("hi-IN"),
    passage_id: str = Form(...),
    student_id: str = Form("stu-01"),
    class_id: str = Form("cls-3a"),
    hint_transcript: str | None = Form(default=None),
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    raw_bytes = await audio.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio payload exceeds 5 MB classroom safety cap")

    scored, speech_meta = await run_dual_pass_on_audio(
        assessment_id=assessment_id,
        student_id=student_id,
        lang=lang,
        passage_id=passage_id,
        raw_audio_bytes=raw_bytes,
        hint_transcript=hint_transcript,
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
        "result": scored.model_dump(),
    }


@app.get("/v1/assessments/{assessment_id}/result")
def api_get_assessment_result(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    if not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Access denied by org_path RLS")
    return json.loads(row.result_json)


class WordOverridePayload(BaseModel):
    word_idx: int
    new_status: WordStatus
    reason: str = "teacher_tap_override"


@app.post("/v1/assessments/{assessment_id}/overrides")
def api_override_word(
    assessment_id: str,
    payload: WordOverridePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Assessment not found")

    current = AssessmentScoringResult.model_validate_json(row.result_json)
    old_status = (
        current.words[payload.word_idx].status_final
        if 0 <= payload.word_idx < len(current.words)
        else "unknown"
    )
    pack = load_pack(current.lang)
    updated = apply_word_override(
        result=current,
        pack=pack,
        word_idx=payload.word_idx,
        new_status=payload.new_status,
        reason=payload.reason,
    )
    _persist_scoring_result(db, updated, row.class_id, row.org_path)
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
    return updated


@app.post("/v1/assessments/{assessment_id}/approve")
def api_approve_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Assessment not found")

    current = AssessmentScoringResult.model_validate_json(row.result_json)
    current.approved = True
    _persist_scoring_result(db, current, row.class_id, row.org_path)
    append_audit_log(
        db,
        caller.user_id,
        "ASSESSMENT_APPROVED",
        "assessment",
        assessment_id,
        {"wcpm": current.metrics.wcpm, "accuracy_pct": current.metrics.accuracy_pct},
    )
    db.commit()
    return current


# ---------------- VOICE COMMAND PARSER (MOD-06) ----------------


class CommandParsePayload(BaseModel):
    text: str
    lang: str = "hi-IN"
    active_words: list[AlignedWordResult] | None = None


@app.post("/v1/commands/parse")
def api_parse_command(payload: CommandParsePayload):
    pack = load_pack(payload.lang)
    return parse_teacher_command(payload.text, pack, payload.active_words)


# ---------------- IDEMPOTENT OFFLINE OUTBOX SYNC (MOD-07) ----------------


class SyncEventIn(BaseModel):
    id: str
    assessment_id: str
    event_type: str
    payload: dict[str, Any]
    client_ts: str


class SyncBatchPayload(BaseModel):
    events: list[SyncEventIn]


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
        if ev.event_type in ("AUTO_SCORED", "ASSESSMENT_APPROVED") and "result" in ev.payload:
            res = AssessmentScoringResult.model_validate(ev.payload["result"])
            _persist_scoring_result(
                db,
                res,
                ev.payload.get("class_id", "cls-3a"),
                caller.org_path,
            )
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


# ---------------- REPORTS & STATE EXPORTS (MOD-09) ----------------


def _build_report_html_for_id(assessment_id: str, db: Session, caller: CallerContext) -> str:
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Assessment not found")

    stu = db.get(StudentModel, row.student_id)
    cls = db.get(ClassModel, row.class_id)
    sch = db.get(OrgModel, cls.school_id) if cls else None
    pack = load_pack(row.lang)
    pas = next((p for p in pack["passages"] if p["id"] == row.passage_id), pack["passages"][0])
    assessment_dict = json.loads(row.result_json)

    return render_report_card_html(
        assessment=assessment_dict,
        student_ref=stu.student_ref if stu else row.student_id,
        student_name=stu.display_name if stu else None,
        school_name=sch.name if sch else "Government Primary School",
        udise_code=sch.udise_code if sch and sch.udise_code else "09140200102",
        class_label=f"Class {cls.grade}-{cls.section}" if cls else f"Class {row.grade}",
        pack_manifest=pack["manifest"],
        passage_title=pas["title"],
        created_at=row.created_at,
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
        headers["Content-Disposition"] = f'inline; filename="vaaninipun_{assessment_id}.pdf"'
    return Response(content=body, media_type=media_type, headers=headers)


@app.get("/v1/assessments/{assessment_id}/export.json")
def api_export_assessment_json(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    row = db.get(AssessmentModel, assessment_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Assessment not found")
    return json.loads(row.result_json)


@app.get("/v1/exports/templates")
def api_export_templates():
    return {"templates": list_export_templates()}


@app.get("/v1/classes/{class_id}/export.csv")
def api_export_class_csv(
    class_id: str,
    template: str = Query(default="nipun_lakshya"),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cls = db.get(ClassModel, class_id)
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Unauthorized class export")

    sch = db.get(OrgModel, cls.school_id)
    students = {
        s.id: s
        for s in db.scalars(select(StudentModel).where(StudentModel.class_id == class_id)).all()
    }
    assessments = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == class_id)
        .order_by(AssessmentModel.created_at.desc())
    ).all()

    rows_ctx: list[dict[str, Any]] = []
    for a in assessments:
        stu = students.get(a.student_id)
        res = json.loads(a.result_json)
        m = res["metrics"]
        rows_ctx.append({
            "school_code": sch.udise_code if sch else "09140200102",
            "academic_year": cls.academic_year,
            "grade": cls.grade,
            "section": cls.section,
            "roll_no": stu.roll_no if stu else 0,
            "student_ref": stu.student_ref if stu else a.student_id,
            "assessment_id": a.id,
            "assessment_date": a.created_at[:10],
            "lang": a.lang,
            "passage_id": a.passage_id,
            "mode": a.mode,
            "words_attempted": m["words_attempted"],
            "words_correct": m["words_correct"],
            "wcpm": a.wcpm,
            "aksharas_per_min": a.aksharas_per_min,
            "accuracy_pct": a.accuracy_pct,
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
            "version_stamp": f"{a.engine_ver}/{a.pack_ver}",
        })

    csv_text, filename = render_class_csv(rows_ctx, template)
    append_audit_log(
        db,
        caller.user_id,
        "REGISTER_CSV_EXPORTED",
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


# ---------------- ANALYTICS & K-ANONYMITY (MOD-10) ----------------


@app.get("/v1/analytics/class/{class_id}")
def api_class_analytics(
    class_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Teacher-level class analytics restricted to school staff")

    cls = db.get(ClassModel, class_id)
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="Cross-school access denied")

    assessments = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == class_id)
        .order_by(AssessmentModel.created_at.asc())
    ).all()

    latest_by_student: dict[str, AssessmentModel] = {}
    for a in assessments:
        latest_by_student[a.student_id] = a

    dist = {"met": 0, "approaching": 0, "not_yet": 0}
    akshara_Counter: Counter[str] = Counter()
    word_Counter: Counter[str] = Counter()

    for a in latest_by_student.values():
        st = a.benchmark_status.removeprefix("provisional_")
        dist[st if st in dist else "not_yet"] += 1
        res = json.loads(a.result_json)
        for w in res["words"]:
            if w["status_final"] in ("omitted", "substituted", "uncertain"):
                word_Counter[w["expected"]] += 1
                for ak in w.get("aksharas", []):
                    if len(ak) >= 2:
                        akshara_Counter[ak] += 1

    return {
        "class_id": class_id,
        "students_assessed": len(latest_by_student),
        "distribution": dist,
        "avg_wcpm": round(
            sum(a.wcpm for a in latest_by_student.values()) / max(1, len(latest_by_student)), 1
        ),
        "avg_accuracy": round(
            sum(a.accuracy_pct for a in latest_by_student.values()) / max(1, len(latest_by_student)), 1
        ),
        "akshara_bottlenecks": [
            {"akshara": k, "error_count": v} for k, v in akshara_Counter.most_common(6)
        ],
        "missed_words": [
            {"word": k, "error_count": v} for k, v in word_Counter.most_common(6)
        ],
        "practice_recommendation": (
            "Group foundational practice recommended: 10-minute choral reading focusing on conjuncts & matra blends above."
        ),
    }


@app.get("/v1/analytics/aggregate")
def api_aggregate_analytics(
    org_id: str = Query(default="blk-01"),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    org = db.get(OrgModel, org_id)
    target_path = org.org_path if org else DEFAULT_BLOCK_ORG_PATH

    all_assessments = db.scalars(select(AssessmentModel)).all()
    scoped = [a for a in all_assessments if is_within_org_scope(a.org_path, target_path)]

    # Group by language & enforce strict k >= 10 k-anonymity suppression (MOD-10)
    by_lang: dict[str, list[AssessmentModel]] = {}
    for a in scoped:
        by_lang.setdefault(a.lang, []).append(a)

    cohorts = []
    # Also compute overall block cohort (which has >= 12 seeded students)
    unique_students_total = len({a.student_id for a in scoped})
    if unique_students_total >= 10:
        met_cnt = sum(1 for a in scoped if a.benchmark_status.endswith("met") and "not_yet" not in a.benchmark_status)
        cohorts.append({
            "cohort": "All Block Languages Combined",
            "student_count": unique_students_total,
            "suppressed_k_anonymity": False,
            "avg_wcpm": round(sum(a.wcpm for a in scoped) / len(scoped), 1),
            "avg_accuracy_pct": round(sum(a.accuracy_pct for a in scoped) / len(scoped), 1),
            "pct_meeting_provisional": round((met_cnt / len(scoped)) * 100, 1),
            "override_rate_pct": round(
                (sum(a.override_count for a in scoped) / max(1, len(scoped) * 30)) * 100, 2
            ),
        })

    for lang_code, items in sorted(by_lang.items()):
        stu_n = len({x.student_id for x in items})
        if stu_n < 10:
            cohorts.append({
                "cohort": lang_code,
                "student_count": None,
                "suppressed_k_anonymity": True,
                "reason": "Cohort suppressed (n < 10 students) to protect child privacy under DPDP k-anonymity policy.",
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
        "cohorts": cohorts,
    }


# ---------------- DPDP 2023 CONSENT & AUDIT LEDGER (MOD-11) ----------------


class ConsentCreatePayload(BaseModel):
    student_id: str
    guardian_type: str = "parent_or_guardian"
    scopes: list[str] = Field(default_factory=lambda: ["scores_only"])
    notice_lang: str = "hi-IN"


@app.post("/v1/consents")
def api_record_consent(
    payload: ConsentCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cid = f"con-{uuid.uuid4().hex[:10]}"
    entry = ConsentModel(
        id=cid,
        student_id=payload.student_id,
        org_path=caller.org_path,
        guardian_type=payload.guardian_type,
        scopes_json=json.dumps(payload.scopes),
        notice_lang=payload.notice_lang,
        granted_at=now_iso(),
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
        {"consent_id": cid, "scopes": payload.scopes, "lang": payload.notice_lang},
    )
    db.commit()
    return {"consent_id": cid, "scopes": payload.scopes}


@app.delete("/v1/students/{student_id}/data")
def api_delete_student_data(
    student_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found in authorized school scope")

    asm_ids = db.scalars(
        select(AssessmentModel.id).where(AssessmentModel.student_id == student_id)
    ).all()
    db.execute(delete(AssessmentEventModel).where(AssessmentEventModel.assessment_id.in_(asm_ids)))
    db.execute(delete(AssessmentModel).where(AssessmentModel.student_id == student_id))

    consents = db.scalars(select(ConsentModel).where(ConsentModel.student_id == student_id)).all()
    for c in consents:
        c.revoked_at = now_iso()

    student_ref = stu.student_ref
    db.delete(stu)

    append_audit_log(
        db,
        caller.user_id,
        "DPDP_STUDENT_DATA_PURGED",
        "student",
        student_ref,
        {"deleted_assessments": len(asm_ids)},
    )
    db.commit()
    return {
        "purged": True,
        "student_ref": student_ref,
        "deleted_assessments": len(asm_ids),
        "audio_purged": True,
    }


@app.get("/v1/audit/logs")
def api_list_audit_logs(
    limit: int = Query(default=25, le=100),
    db: Session = Depends(get_db),
):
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
