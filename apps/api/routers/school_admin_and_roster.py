"""
School Administration, Identity, Calendar, Classes, Rollover, Students, Imports,
Backup/Restore Operations, Privacy Rights & Onboarding Router (SP-01..SP-04, SP-11, SP-13..SP-15).
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import jwt
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Response, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from apps.api.auth import (
    CallerContext,
    can_caller_access_class,
    evaluate_student_ladder_and_recommendations,
    get_caller,
    get_db,
    get_jwt_secret,
    get_teacher_assigned_class_ids,
    issue_token_pair,
    require_head_teacher,
    resolve_school_org,
)
from apps.api.db import (
    AcademicYearModel,
    AnecdotalNoteModel,
    ApiTokenModel,
    AssessmentEventModel,
    AssessmentModel,
    ClassModel,
    ClassRubricAssignmentModel,
    ConsentModel,
    ContentItemModel,
    ContentSourceModel,
    CycleModel,
    CycleStudentStatusModel,
    DEFAULT_SUPPORT_ACTIVITIES,
    FeedbackEntryModel,
    GuardianReportModel,
    ImportJobModel,
    LevelRecommendationModel,
    OrgModel,
    RevokedTokenModel,
    RightsRequestModel,
    RolloverBatchModel,
    RubricModel,
    RubricRatingModel,
    SYSTEM_RUBRIC_ID,
    StudentLevelStateModel,
    StudentModel,
    SupportPlanModel,
    TeacherClassAssignmentModel,
    UserModel,
    _derive_fernet,
    append_audit_log,
    apply_rls_scope,
    decrypt_pen,
    encrypt_pen,
    get_app_mode,
    hash_password,
    hash_pen_lookup,
    init_and_seed_db,
    is_within_org_scope,
    now_iso,
    verify_audit_chain,
    verify_password,
)
from apps.api.services.reports import build_reading_observation_v1, render_report_card_html, try_render_pdf_bytes
from apps.api.services.roster_import import RosterImportError, parse_and_validate_roster, parse_oneroster_bundle
from vaani_engine import ENGINE_VERSION, load_pack

router = APIRouter()

VALID_ROLES = {"head_teacher", "teacher", "crp_brp", "diet_analyst", "state_admin"}


def purge_single_student_cascade(db: Session, stu: StudentModel, actor_id: str, reason: str = "purge") -> dict[str, Any]:
    """Full cascading purge across assessments, events, rubrics, ladder, support plans, notes & guardian reports."""
    sid = stu.id
    sref = stu.student_ref
    asm_ids = db.scalars(select(AssessmentModel.id).where(AssessmentModel.student_id == sid)).all()
    if asm_ids:
        db.execute(delete(AssessmentEventModel).where(AssessmentEventModel.assessment_id.in_(asm_ids)))
    db.execute(delete(AssessmentModel).where(AssessmentModel.student_id == sid))
    db.execute(delete(RubricRatingModel).where(RubricRatingModel.student_id == sid))
    db.execute(delete(StudentLevelStateModel).where(StudentLevelStateModel.student_id == sid))
    db.execute(delete(LevelRecommendationModel).where(LevelRecommendationModel.student_id == sid))
    db.execute(delete(SupportPlanModel).where(SupportPlanModel.student_id == sid))
    db.execute(delete(AnecdotalNoteModel).where(AnecdotalNoteModel.student_id == sid))
    db.execute(delete(CycleStudentStatusModel).where(CycleStudentStatusModel.student_id == sid))
    db.execute(delete(GuardianReportModel).where(GuardianReportModel.student_id == sid))

    consents = db.scalars(select(ConsentModel).where(ConsentModel.student_id == sid)).all()
    for c in consents:
        c.revoked_at = now_iso()

    db.delete(stu)
    append_audit_log(
        db,
        actor_id,
        "STUDENT_DATA_PURGED",
        "student",
        sref,
        {"deleted_assessments": len(asm_ids), "reason": reason},
    )
    return {"purged": True, "student_ref": sref, "deleted_assessments": len(asm_ids), "audio_purged": True}


# ==============================================================================
# SP-01: IDENTITY, ACCOUNTS, ROLES & FIRST-RUN SETUP
# ==============================================================================


class SetupPayload(BaseModel):
    school_name: str = Field(min_length=3, max_length=200)
    udise_code: str | None = Field(default=None, max_length=32)
    state_code: str = Field(default="NATIONAL_REFERENCE", max_length=32)
    medium_langs: list[str] = Field(default_factory=lambda: ["hi-IN", "en-IN"])
    academic_year_label: str = Field(default="2026-27", min_length=4, max_length=16)
    head_teacher_name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    language: str = "en-IN"


class LoginPayload(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=1, max_length=128)
    school_id: str | None = None


class RefreshPayload(BaseModel):
    refresh_token: str


class ChangePasswordPayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserCreatePayload(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    display_name: str = Field(min_length=2, max_length=120)
    role: str = "teacher"
    temporary_password: str | None = Field(default=None, min_length=8, max_length=128)
    language: str = "en-IN"
    class_ids: list[str] = Field(default_factory=list)


class UserPatchPayload(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    role: str | None = None
    status: Literal["active", "inactive"] | None = None
    language: str | None = None
    class_ids: list[str] | None = None


@router.get("/v1/auth/status")
def api_auth_status(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    app_mode = get_app_mode()
    hm_count = len(db.scalars(select(UserModel.id).where(UserModel.role == "head_teacher")).all())
    user_info = None
    if authorization and authorization.startswith("Bearer "):
        tok = authorization.removeprefix("Bearer ").strip()
        try:
            payload = jwt.decode(tok, get_jwt_secret(), algorithms=["HS256"])
            jti = payload.get("jti")
            if not (jti and db.get(RevokedTokenModel, jti)):
                u = db.get(UserModel, str(payload.get("sub", "")))
                if u and u.status == "active":
                    assigned = sorted(get_teacher_assigned_class_ids(db, u.id))
                    user_info = {
                        "id": u.id,
                        "username": u.username,
                        "display_name": u.display_name,
                        "role": u.role,
                        "org_id": u.org_id,
                        "org_path": u.org_path,
                        "language": u.language,
                        "must_change_password": u.must_change_password,
                        "assigned_class_ids": assigned,
                    }
        except Exception:
            user_info = None

    return {
        "app_mode": app_mode,
        "demo_banner": app_mode == "demo",
        "needs_initial_setup": hm_count == 0,
        "authenticated_user": user_info,
    }


@router.post("/v1/auth/setup", status_code=201)
def api_initial_setup(payload: SetupPayload, db: Session = Depends(get_db)):
    existing_hm = db.scalar(select(UserModel).where(UserModel.role == "head_teacher"))
    if existing_hm:
        raise HTTPException(status_code=409, detail="Initial school setup has already been completed")

    slug = re.sub(r"[^a-z0-9_]", "_", payload.username.lower())[:16] or "sch01"
    school_id = f"sch-{uuid.uuid4().hex[:8]}"
    org_path = f"in_state.dist_setup.blk_setup.{slug}_{school_id[-4:]}"

    settings = {
        "lockout_max_attempts": 5,
        "lockout_minutes": 15,
        "default_asr_provider": "manual",
        "log_retention_days": 90,
        "audio_retention_days": 0,
        "ladder_advance_consecutive_count": 2,
        "support_activities": DEFAULT_SUPPORT_ACTIVITIES,
    }
    sch = OrgModel(
        id=school_id,
        type="school",
        parent_id=None,
        org_path=org_path,
        udise_code=payload.udise_code,
        name=payload.school_name.strip(),
        state_code=payload.state_code.upper(),
        medium_langs_json=json.dumps(payload.medium_langs),
        settings_json=json.dumps(settings),
        is_demo=False,
    )
    db.add(sch)

    ay_id = f"ay-{uuid.uuid4().hex[:8]}"
    db.add(
        AcademicYearModel(
            id=ay_id,
            school_id=school_id,
            org_path=org_path,
            label=payload.academic_year_label,
            start_date="2026-04-01",
            end_date="2027-03-31",
            status="active",
            is_demo=False,
        )
    )
    for lbl, sd, ed, kind in [
        ("Baseline Cycle", "2026-04-01", "2026-08-31", "baseline"),
        ("Midline Cycle", "2026-09-01", "2026-12-31", "midline"),
        ("Endline Cycle", "2027-01-01", "2027-03-31", "endline"),
    ]:
        db.add(
            CycleModel(
                id=f"cyc-{uuid.uuid4().hex[:8]}",
                school_id=school_id,
                org_path=org_path,
                academic_year_id=ay_id,
                label=lbl,
                start_date=sd,
                end_date=ed,
                kind=kind,
                is_demo=False,
            )
        )

    hm = UserModel(
        id=f"usr-{uuid.uuid4().hex[:10]}",
        org_id=school_id,
        org_path=org_path,
        role="head_teacher",
        username=payload.username.lower(),
        password_hash=hash_password(payload.password),
        must_change_password=False,
        language=payload.language,
        display_name=payload.head_teacher_name.strip(),
        status="active",
        last_login_at=now_iso(),
        is_demo=False,
    )
    db.add(hm)
    db.flush()

    tokens = issue_token_pair(hm)
    append_audit_log(
        db,
        hm.id,
        "INITIAL_SCHOOL_SETUP_COMPLETED",
        "school",
        school_id,
        {"school_name": sch.name, "head_teacher_username": hm.username},
    )
    db.commit()
    return {
        **tokens,
        "school_id": school_id,
        "user": {
            "id": hm.id,
            "username": hm.username,
            "display_name": hm.display_name,
            "role": hm.role,
            "org_id": hm.org_id,
            "org_path": hm.org_path,
            "must_change_password": False,
        },
    }


@router.post("/v1/auth/login")
def api_login(payload: LoginPayload, db: Session = Depends(get_db)):
    uname = payload.username.strip().lower()
    q = select(UserModel).where(UserModel.username == uname)
    if payload.school_id:
        q = q.where(UserModel.org_id == payload.school_id)
    user = db.scalar(q)

    if not user or user.status != "active":
        raise HTTPException(status_code=401, detail="Invalid username or password")

    now = datetime.now(timezone.utc)
    if user.locked_until:
        try:
            lock_dt = datetime.fromisoformat(user.locked_until)
            if lock_dt.tzinfo is None:
                lock_dt = lock_dt.replace(tzinfo=timezone.utc)
            if now < lock_dt:
                raise HTTPException(
                    status_code=423,
                    detail=f"Account temporarily locked after repeated failed attempts until {lock_dt.isoformat()}",
                )
        except HTTPException:
            raise
        except Exception:
            pass

    sch = db.get(OrgModel, user.org_id)
    settings = json.loads(sch.settings_json) if sch and sch.settings_json else {}
    max_attempts = int(settings.get("lockout_max_attempts", os.getenv("AUTH_LOCKOUT_ATTEMPTS", "5")))
    lock_minutes = int(settings.get("lockout_minutes", os.getenv("AUTH_LOCKOUT_MINUTES", "15")))

    if not verify_password(payload.password, user.password_hash):
        user.failed_attempts = (user.failed_attempts or 0) + 1
        if user.failed_attempts >= max_attempts:
            until_iso = (now + timedelta(minutes=lock_minutes)).isoformat()
            user.locked_until = until_iso
            append_audit_log(
                db,
                user.id,
                "AUTH_ACCOUNT_LOCKED",
                "user",
                user.id,
                {"failed_attempts": user.failed_attempts, "locked_until": until_iso},
            )
            db.commit()
            raise HTTPException(
                status_code=423,
                detail=f"Account locked for {lock_minutes} minutes after {max_attempts} failed login attempts",
            )
        append_audit_log(
            db,
            user.id,
            "AUTH_LOGIN_FAILED",
            "user",
            user.id,
            {"failed_attempts": user.failed_attempts},
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password")

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = now.isoformat()
    tokens = issue_token_pair(user)
    assigned_classes = sorted(get_teacher_assigned_class_ids(db, user.id))

    append_audit_log(
        db,
        user.id,
        "AUTH_LOGIN_SUCCEEDED",
        "user",
        user.id,
        {"role": user.role, "must_change_password": user.must_change_password},
    )
    db.commit()
    return {
        **tokens,
        "must_change_password": user.must_change_password,
        "user": {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "role": user.role,
            "org_id": user.org_id,
            "org_path": user.org_path,
            "language": user.language,
            "must_change_password": user.must_change_password,
            "assigned_class_ids": assigned_classes,
        },
    }


@router.post("/v1/auth/refresh")
def api_refresh_token(payload: RefreshPayload, db: Session = Depends(get_db)):
    try:
        claims = jwt.decode(payload.refresh_token, get_jwt_secret(), algorithms=["HS256"])
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token") from exc

    if claims.get("typ") != "refresh":
        raise HTTPException(status_code=401, detail="Token is not a refresh token")
    jti = claims.get("jti")
    if jti and db.get(RevokedTokenModel, jti):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    user = db.get(UserModel, str(claims.get("sub", "")))
    if not user or user.status != "active":
        raise HTTPException(status_code=401, detail="User account inactive")
    return issue_token_pair(user)


@router.post("/v1/auth/logout")
def api_logout(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if authorization and authorization.startswith("Bearer "):
        tok = authorization.removeprefix("Bearer ").strip()
        try:
            claims = jwt.decode(tok, get_jwt_secret(), algorithms=["HS256"], options={"verify_exp": False})
            jti = claims.get("jti")
            if jti and not db.get(RevokedTokenModel, jti):
                exp_ts = claims.get("exp")
                exp_iso = (
                    datetime.fromtimestamp(int(exp_ts), tz=timezone.utc).isoformat()
                    if exp_ts
                    else (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
                )
                db.add(
                    RevokedTokenModel(
                        jti=str(jti),
                        user_id=caller.user_id,
                        org_path=caller.org_path,
                        revoked_at=now_iso(),
                        expires_at=exp_iso,
                    )
                )
        except Exception:
            pass
    append_audit_log(db, caller.user_id, "AUTH_LOGOUT", "user", caller.user_id, {})
    db.commit()
    return {"logged_out": True}


@router.post("/v1/auth/change-password")
def api_change_password(
    payload: ChangePasswordPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    user = db.get(UserModel, caller.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User record not found")
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=422, detail="New password must be different from current password")

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    append_audit_log(db, user.id, "AUTH_PASSWORD_CHANGED", "user", user.id, {"must_change_cleared": True})
    db.commit()
    return {"changed": True, "must_change_password": False}


@router.get("/v1/users")
def api_list_users(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    apply_rls_scope(db, caller.org_path)
    users = db.scalars(select(UserModel)).all()
    scoped = [u for u in users if is_within_org_scope(u.org_path, caller.org_path)]
    out = []
    for u in scoped:
        cids = sorted(get_teacher_assigned_class_ids(db, u.id))
        out.append({
            "id": u.id,
            "username": u.username,
            "display_name": u.display_name,
            "role": u.role,
            "org_id": u.org_id,
            "status": u.status,
            "language": u.language,
            "must_change_password": u.must_change_password,
            "last_login_at": u.last_login_at,
            "assigned_class_ids": cids,
            "is_demo": u.is_demo,
        })
    return {"users": out, "count": len(out)}


@router.post("/v1/users", status_code=201)
def api_create_user(
    payload: UserCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role '{payload.role}'")

    sch = resolve_school_org(db, caller)
    uname = payload.username.strip().lower()
    dup = db.scalar(
        select(UserModel).where(UserModel.org_id == sch.id, UserModel.username == uname)
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Username '{uname}' already exists in this school")

    temp_pw = payload.temporary_password or f"Vaani#{secrets.token_hex(4)}"
    uid = f"usr-{uuid.uuid4().hex[:10]}"
    user = UserModel(
        id=uid,
        org_id=sch.id,
        org_path=sch.org_path,
        role=payload.role,
        username=uname,
        password_hash=hash_password(temp_pw),
        must_change_password=True,
        language=payload.language,
        display_name=payload.display_name.strip(),
        status="active",
        is_demo=False,
    )
    db.add(user)

    assigned_valid: list[str] = []
    for cid in payload.class_ids:
        cls = db.get(ClassModel, cid)
        if cls and is_within_org_scope(cls.org_path, sch.org_path):
            db.add(
                TeacherClassAssignmentModel(
                    id=f"tca-{uuid.uuid4().hex[:8]}",
                    user_id=uid,
                    class_id=cid,
                    org_path=sch.org_path,
                    role="class_teacher",
                    created_at=now_iso(),
                    is_demo=False,
                )
            )
            assigned_valid.append(cid)

    append_audit_log(
        db,
        caller.user_id,
        "USER_CREATED",
        "user",
        uid,
        {"username": uname, "role": payload.role, "assigned_class_ids": assigned_valid},
    )
    db.commit()
    return {
        "id": uid,
        "username": uname,
        "display_name": user.display_name,
        "role": user.role,
        "must_change_password": True,
        "temporary_password": temp_pw,
        "assigned_class_ids": assigned_valid,
    }


@router.patch("/v1/users/{user_id}")
def api_patch_user(
    user_id: str,
    payload: UserPatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    user = db.get(UserModel, user_id)
    if not user or not is_within_org_scope(user.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="User not found in your school")

    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.role is not None:
        if payload.role not in VALID_ROLES:
            raise HTTPException(status_code=422, detail="Invalid role")
        user.role = payload.role
    if payload.status is not None:
        user.status = payload.status
    if payload.language is not None:
        user.language = payload.language

    if payload.class_ids is not None:
        db.execute(delete(TeacherClassAssignmentModel).where(TeacherClassAssignmentModel.user_id == user_id))
        for cid in payload.class_ids:
            cls = db.get(ClassModel, cid)
            if cls and is_within_org_scope(cls.org_path, caller.org_path):
                db.add(
                    TeacherClassAssignmentModel(
                        id=f"tca-{uuid.uuid4().hex[:8]}",
                        user_id=user_id,
                        class_id=cid,
                        org_path=cls.org_path,
                        role="class_teacher",
                        created_at=now_iso(),
                        is_demo=False,
                    )
                )

    cids = sorted(get_teacher_assigned_class_ids(db, user_id))
    append_audit_log(
        db,
        caller.user_id,
        "USER_UPDATED",
        "user",
        user_id,
        {"status": user.status, "role": user.role, "assigned_class_ids": cids},
    )
    db.commit()
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "status": user.status,
        "language": user.language,
        "assigned_class_ids": cids,
    }


@router.post("/v1/users/{user_id}/reset-password")
def api_reset_user_password(
    user_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    user = db.get(UserModel, user_id)
    if not user or not is_within_org_scope(user.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="User not found in your school")

    one_time_pw = f"Temp#{secrets.token_hex(4)}"
    user.password_hash = hash_password(one_time_pw)
    user.must_change_password = True
    user.failed_attempts = 0
    user.locked_until = None

    append_audit_log(
        db,
        caller.user_id,
        "USER_PASSWORD_RESET",
        "user",
        user_id,
        {"must_change_password": True},
    )
    db.commit()
    return {
        "user_id": user.id,
        "username": user.username,
        "temporary_password": one_time_pw,
        "must_change_password": True,
        "note": "Shown once — share securely with the teacher; password change is forced on login.",
    }


# ==============================================================================
# SP-02: SCHOOL PROFILE, ACADEMIC YEARS & OBSERVATION CYCLES
# ==============================================================================


class SchoolProfileUpdatePayload(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    udise_code: str | None = Field(default=None, max_length=32)
    state_code: str = Field(default="NATIONAL_REFERENCE", max_length=32)
    medium_langs: list[str] = Field(min_length=1)
    settings: dict[str, Any] | None = None


class AcademicYearCreatePayload(BaseModel):
    label: str = Field(min_length=4, max_length=32)
    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Literal["active", "planned", "closed"] = "active"
    create_default_cycles: bool = True


class CycleCreatePayload(BaseModel):
    academic_year_id: str
    label: str = Field(min_length=2, max_length=64)
    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    kind: Literal["baseline", "midline", "endline", "custom"] = "custom"


class CyclePatchPayload(BaseModel):
    label: str | None = Field(default=None, max_length=64)
    start_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    kind: Literal["baseline", "midline", "endline", "custom"] | None = None


@router.get("/v1/school")
def api_get_school(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    sch = resolve_school_org(db, caller)
    return {
        "id": sch.id,
        "name": sch.name,
        "udise_code": sch.udise_code,
        "state_code": sch.state_code,
        "org_path": sch.org_path,
        "medium_langs": json.loads(sch.medium_langs_json or '["hi-IN"]'),
        "settings": json.loads(sch.settings_json or "{}"),
        "is_demo": sch.is_demo,
    }


@router.put("/v1/school")
def api_put_school(
    payload: SchoolProfileUpdatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    sch.name = payload.name.strip()
    sch.udise_code = payload.udise_code.strip() if payload.udise_code else None
    sch.state_code = payload.state_code.strip().upper()
    sch.medium_langs_json = json.dumps(payload.medium_langs)
    if payload.settings is not None:
        curr_set = json.loads(sch.settings_json or "{}")
        curr_set.update(payload.settings)
        sch.settings_json = json.dumps(curr_set)

    append_audit_log(
        db,
        caller.user_id,
        "SCHOOL_PROFILE_UPDATED",
        "school",
        sch.id,
        {"name": sch.name, "udise_code": sch.udise_code, "medium_langs": payload.medium_langs},
    )
    db.commit()
    return {
        "id": sch.id,
        "name": sch.name,
        "udise_code": sch.udise_code,
        "state_code": sch.state_code,
        "medium_langs": payload.medium_langs,
        "settings": json.loads(sch.settings_json or "{}"),
    }


@router.get("/v1/academic-years")
def api_list_academic_years(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    sch = resolve_school_org(db, caller)
    rows = db.scalars(
        select(AcademicYearModel)
        .where(AcademicYearModel.school_id == sch.id)
        .order_by(AcademicYearModel.start_date.desc())
    ).all()
    return {
        "academic_years": [
            {
                "id": r.id,
                "school_id": r.school_id,
                "label": r.label,
                "start_date": r.start_date,
                "end_date": r.end_date,
                "status": r.status,
            }
            for r in rows
        ]
    }


@router.post("/v1/academic-years", status_code=201)
def api_create_academic_year(
    payload: AcademicYearCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    if payload.end_date <= payload.start_date:
        raise HTTPException(status_code=422, detail="Academic year end_date must be after start_date")

    sch = resolve_school_org(db, caller)
    if payload.status == "active":
        for existing in db.scalars(select(AcademicYearModel).where(AcademicYearModel.school_id == sch.id)).all():
            if existing.status == "active":
                existing.status = "closed"

    ay_id = f"ay-{uuid.uuid4().hex[:8]}"
    ay = AcademicYearModel(
        id=ay_id,
        school_id=sch.id,
        org_path=sch.org_path,
        label=payload.label.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
        is_demo=False,
    )
    db.add(ay)

    created_cycles: list[dict[str, Any]] = []
    if payload.create_default_cycles:
        # Split year into 3 non-overlapping observation cycles matching HPC cadence [S1:p250]
        d_start = datetime.fromisoformat(payload.start_date).date()
        d_end = datetime.fromisoformat(payload.end_date).date()
        total_days = max(9, (d_end - d_start).days)
        c1_end = d_start + timedelta(days=total_days // 3)
        c2_start = c1_end + timedelta(days=1)
        c2_end = d_start + timedelta(days=(total_days * 2) // 3)
        c3_start = c2_end + timedelta(days=1)
        for lbl, sd, ed, kind in [
            (f"{payload.label} Baseline", d_start.isoformat(), c1_end.isoformat(), "baseline"),
            (f"{payload.label} Midline", c2_start.isoformat(), c2_end.isoformat(), "midline"),
            (f"{payload.label} Endline", c3_start.isoformat(), d_end.isoformat(), "endline"),
        ]:
            cid = f"cyc-{uuid.uuid4().hex[:8]}"
            db.add(
                CycleModel(
                    id=cid,
                    school_id=sch.id,
                    org_path=sch.org_path,
                    academic_year_id=ay_id,
                    label=lbl,
                    start_date=sd,
                    end_date=ed,
                    kind=kind,
                    is_demo=False,
                )
            )
            created_cycles.append({"id": cid, "label": lbl, "start_date": sd, "end_date": ed, "kind": kind})

    append_audit_log(
        db,
        caller.user_id,
        "ACADEMIC_YEAR_CREATED",
        "academic_year",
        ay_id,
        {"label": ay.label, "default_cycles": len(created_cycles)},
    )
    db.commit()
    return {
        "id": ay_id,
        "label": ay.label,
        "start_date": ay.start_date,
        "end_date": ay.end_date,
        "status": ay.status,
        "cycles": created_cycles,
    }


def _check_cycle_overlap(
    db: Session,
    school_id: str,
    academic_year_id: str,
    start_date: str,
    end_date: str,
    exclude_cycle_id: str | None = None,
) -> None:
    if end_date < start_date:
        raise HTTPException(status_code=422, detail="Cycle end_date cannot be before start_date")
    peers = db.scalars(
        select(CycleModel).where(
            CycleModel.school_id == school_id,
            CycleModel.academic_year_id == academic_year_id,
        )
    ).all()
    for p in peers:
        if exclude_cycle_id and p.id == exclude_cycle_id:
            continue
        if not (end_date < p.start_date or start_date > p.end_date):
            raise HTTPException(
                status_code=409,
                detail=f"Cycle dates ({start_date}..{end_date}) overlap with existing cycle '{p.label}' ({p.start_date}..{p.end_date})",
            )


@router.get("/v1/cycles")
def api_list_cycles(
    academic_year_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    sch = resolve_school_org(db, caller)
    q = select(CycleModel).where(CycleModel.school_id == sch.id).order_by(CycleModel.start_date.asc())
    rows = db.scalars(q).all()
    if academic_year_id:
        rows = [r for r in rows if r.academic_year_id == academic_year_id]
    today = datetime.now(timezone.utc).date().isoformat()
    return {
        "cycles": [
            {
                "id": r.id,
                "school_id": r.school_id,
                "academic_year_id": r.academic_year_id,
                "label": r.label,
                "start_date": r.start_date,
                "end_date": r.end_date,
                "kind": r.kind,
                "is_current": r.start_date <= today <= r.end_date,
            }
            for r in rows
        ],
        "hpc_cadence_note": "Holistic Progress Card observations default to 2–3 cycles per year [S1:p250].",
    }


@router.post("/v1/cycles", status_code=201)
def api_create_cycle(
    payload: CycleCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    ay = db.get(AcademicYearModel, payload.academic_year_id)
    if not ay or ay.school_id != sch.id:
        raise HTTPException(status_code=404, detail="Academic year not found in this school")

    _check_cycle_overlap(db, sch.id, ay.id, payload.start_date, payload.end_date)
    cid = f"cyc-{uuid.uuid4().hex[:8]}"
    row = CycleModel(
        id=cid,
        school_id=sch.id,
        org_path=sch.org_path,
        academic_year_id=ay.id,
        label=payload.label.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        kind=payload.kind,
        is_demo=False,
    )
    db.add(row)
    append_audit_log(
        db,
        caller.user_id,
        "CYCLE_CREATED",
        "cycle",
        cid,
        {"label": row.label, "start_date": row.start_date, "end_date": row.end_date},
    )
    db.commit()
    return {
        "id": cid,
        "academic_year_id": ay.id,
        "label": row.label,
        "start_date": row.start_date,
        "end_date": row.end_date,
        "kind": row.kind,
    }


@router.patch("/v1/cycles/{cycle_id}")
def api_patch_cycle(
    cycle_id: str,
    payload: CyclePatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    row = db.get(CycleModel, cycle_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Cycle not found")

    new_start = payload.start_date or row.start_date
    new_end = payload.end_date or row.end_date
    _check_cycle_overlap(db, row.school_id, row.academic_year_id, new_start, new_end, exclude_cycle_id=row.id)

    if payload.label is not None:
        row.label = payload.label.strip()
    row.start_date = new_start
    row.end_date = new_end
    if payload.kind is not None:
        row.kind = payload.kind

    append_audit_log(
        db,
        caller.user_id,
        "CYCLE_UPDATED",
        "cycle",
        row.id,
        {"label": row.label, "start_date": row.start_date, "end_date": row.end_date},
    )
    db.commit()
    return {
        "id": row.id,
        "academic_year_id": row.academic_year_id,
        "label": row.label,
        "start_date": row.start_date,
        "end_date": row.end_date,
        "kind": row.kind,
    }


# ==============================================================================
# SP-03: CLASS MANAGEMENT, YEAR ROLLOVER & DEMO DATA REMOVAL
# ==============================================================================


class ClassCreatePayload(BaseModel):
    grade: int = Field(ge=0, le=5)
    section: str = Field(min_length=1, max_length=16)
    label: str | None = Field(default=None, max_length=120)
    medium_lang: str = "hi-IN"
    is_multigrade: bool = False
    academic_year_id: str | None = None
    rubric_id: str | None = None
    teacher_ids: list[str] = Field(default_factory=list)


class ClassPatchPayload(BaseModel):
    grade: int | None = Field(default=None, ge=0, le=5)
    section: str | None = Field(default=None, max_length=16)
    label: str | None = Field(default=None, max_length=120)
    medium_lang: str | None = None
    is_multigrade: bool | None = None
    rubric_id: str | None = None
    status: Literal["active", "archived"] | None = None


class RolloverPayload(BaseModel):
    to_academic_year_id: str
    hold_back_student_ids: list[str] = Field(default_factory=list)


class RolloverUndoPayload(BaseModel):
    undo_token: str


@router.post("/v1/classes", status_code=201)
def api_create_class(
    payload: ClassCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    ay = (
        db.get(AcademicYearModel, payload.academic_year_id)
        if payload.academic_year_id
        else db.scalar(
            select(AcademicYearModel).where(
                AcademicYearModel.school_id == sch.id, AcademicYearModel.status == "active"
            )
        )
    )
    cid = f"cls-{uuid.uuid4().hex[:8]}"
    grade_lbl = "Balvatika" if payload.grade == 0 else f"Class {payload.grade}"
    lbl = (payload.label or f"{grade_lbl}-{payload.section.upper()}").strip()

    cls = ClassModel(
        id=cid,
        school_id=sch.id,
        org_path=sch.org_path,
        grade=payload.grade,
        section=payload.section.strip().upper(),
        label=lbl,
        is_multigrade=payload.is_multigrade,
        academic_year=ay.label if ay else "2026-27",
        academic_year_id=ay.id if ay else None,
        medium_lang=payload.medium_lang,
        rubric_id=payload.rubric_id or SYSTEM_RUBRIC_ID,
        status="active",
        is_demo=False,
    )
    db.add(cls)

    for tid in payload.teacher_ids:
        u = db.get(UserModel, tid)
        if u and is_within_org_scope(u.org_path, sch.org_path):
            db.add(
                TeacherClassAssignmentModel(
                    id=f"tca-{uuid.uuid4().hex[:8]}",
                    user_id=tid,
                    class_id=cid,
                    org_path=sch.org_path,
                    role="class_teacher",
                    created_at=now_iso(),
                    is_demo=False,
                )
            )

    append_audit_log(
        db,
        caller.user_id,
        "CLASS_CREATED",
        "class",
        cid,
        {"grade": cls.grade, "section": cls.section, "is_multigrade": cls.is_multigrade},
    )
    db.commit()
    return {
        "id": cid,
        "school_id": sch.id,
        "grade": cls.grade,
        "section": cls.section,
        "label": cls.label,
        "medium_lang": cls.medium_lang,
        "is_multigrade": cls.is_multigrade,
        "academic_year": cls.academic_year,
        "academic_year_id": cls.academic_year_id,
        "rubric_id": cls.rubric_id,
        "status": cls.status,
    }


@router.patch("/v1/classes/{class_id}")
def api_patch_class(
    class_id: str,
    payload: ClassPatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    cls = db.get(ClassModel, class_id)
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Class not found")

    if payload.grade is not None:
        cls.grade = payload.grade
    if payload.section is not None:
        cls.section = payload.section.strip().upper()
    if payload.label is not None:
        cls.label = payload.label.strip()
    if payload.medium_lang is not None:
        cls.medium_lang = payload.medium_lang
    if payload.is_multigrade is not None:
        cls.is_multigrade = payload.is_multigrade
    if payload.rubric_id is not None:
        cls.rubric_id = payload.rubric_id
    if payload.status is not None:
        cls.status = payload.status

    append_audit_log(
        db,
        caller.user_id,
        "CLASS_UPDATED",
        "class",
        cls.id,
        {"grade": cls.grade, "section": cls.section, "status": cls.status},
    )
    db.commit()
    return {
        "id": cls.id,
        "grade": cls.grade,
        "section": cls.section,
        "label": cls.label,
        "medium_lang": cls.medium_lang,
        "is_multigrade": cls.is_multigrade,
        "rubric_id": cls.rubric_id,
        "status": cls.status,
    }


@router.post("/v1/classes/{class_id}/archive")
def api_archive_class(
    class_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    cls = db.get(ClassModel, class_id)
    if not cls or not is_within_org_scope(cls.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Class not found")
    cls.status = "archived"
    append_audit_log(db, caller.user_id, "CLASS_ARCHIVED", "class", cls.id, {"status": "archived"})
    db.commit()
    return {"id": cls.id, "status": "archived"}


def _compute_rollover_plan(
    db: Session,
    school_id: str,
    to_year: AcademicYearModel,
    hold_back_ids: set[str],
) -> dict[str, Any]:
    active_classes = db.scalars(
        select(ClassModel).where(ClassModel.school_id == school_id, ClassModel.status == "active")
    ).all()
    class_moves = []
    student_moves = []
    for cls in active_classes:
        next_cls_grade = cls.grade if cls.is_multigrade else min(5, cls.grade + 1)
        track = "catch_up_outside_nipun_lakshya [S4:s7]" if next_cls_grade >= 4 else "nipun_lakshya"
        class_moves.append({
            "class_id": cls.id,
            "label": cls.label,
            "from_grade": cls.grade,
            "to_grade": next_cls_grade,
            "to_academic_year": to_year.label,
            "track": track,
        })
        stus = db.scalars(
            select(StudentModel).where(StudentModel.class_id == cls.id, StudentModel.status == "active")
        ).all()
        for s in stus:
            held = s.id in hold_back_ids
            to_g = s.grade if held else min(5, s.grade + 1)
            stu_track = "catch_up_observation_only" if to_g >= 4 else "nipun_lakshya"
            student_moves.append({
                "student_id": s.id,
                "student_ref": s.student_ref,
                "display_name": s.display_name,
                "class_id": cls.id,
                "from_grade": s.grade,
                "to_grade": to_g,
                "held_back": held,
                "track": stu_track,
            })
    return {
        "to_academic_year_id": to_year.id,
        "to_academic_year_label": to_year.label,
        "classes": class_moves,
        "students": student_moves,
        "summary": {
            "classes_promoted": len(class_moves),
            "students_promoted": sum(1 for x in student_moves if not x["held_back"]),
            "students_held_back": sum(1 for x in student_moves if x["held_back"]),
            "students_entering_catch_up_track": sum(1 for x in student_moves if x["to_grade"] >= 4),
        },
    }


@router.post("/v1/year-rollover/preview")
def api_rollover_preview(
    payload: RolloverPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    to_year = db.get(AcademicYearModel, payload.to_academic_year_id)
    if not to_year or to_year.school_id != sch.id:
        raise HTTPException(status_code=404, detail="Target academic year not found")
    return _compute_rollover_plan(db, sch.id, to_year, set(payload.hold_back_student_ids))


@router.post("/v1/year-rollover/commit")
def api_rollover_commit(
    payload: RolloverPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    to_year = db.get(AcademicYearModel, payload.to_academic_year_id)
    if not to_year or to_year.school_id != sch.id:
        raise HTTPException(status_code=404, detail="Target academic year not found")

    hold_set = set(payload.hold_back_student_ids)
    plan = _compute_rollover_plan(db, sch.id, to_year, hold_set)

    # Snapshot pre-rollover state for exact 24h transactional undo
    active_classes = db.scalars(
        select(ClassModel).where(ClassModel.school_id == sch.id, ClassModel.status == "active")
    ).all()
    snapshot = {
        "classes": [
            {
                "id": c.id,
                "grade": c.grade,
                "label": c.label,
                "academic_year": c.academic_year,
                "academic_year_id": c.academic_year_id,
            }
            for c in active_classes
        ],
        "students": [],
    }

    for c in active_classes:
        stus = db.scalars(
            select(StudentModel).where(StudentModel.class_id == c.id, StudentModel.status == "active")
        ).all()
        for s in stus:
            snapshot["students"].append({"id": s.id, "grade": s.grade})
            if s.id not in hold_set:
                s.grade = min(5, s.grade + 1)
                s.meta_version = (s.meta_version or 1) + 1

        if not c.is_multigrade:
            c.grade = min(5, c.grade + 1)
            grade_lbl = "Balvatika" if c.grade == 0 else f"Class {c.grade}"
            c.label = f"{grade_lbl}-{c.section}" + (" (Catch-Up Track)" if c.grade >= 4 else "")
        c.academic_year = to_year.label
        c.academic_year_id = to_year.id

    to_year.status = "active"
    undo_token = f"undo-{secrets.token_hex(12)}"
    now = datetime.now(timezone.utc)
    db.add(
        RolloverBatchModel(
            id=undo_token,
            school_id=sch.id,
            org_path=sch.org_path,
            from_year_id=None,
            to_year_id=to_year.id,
            snapshot_json=json.dumps(snapshot),
            created_by=caller.user_id,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(hours=24)).isoformat(),
        )
    )
    append_audit_log(
        db,
        caller.user_id,
        "YEAR_ROLLOVER_COMMITTED",
        "school",
        sch.id,
        {"to_year": to_year.label, "summary": plan["summary"]},
    )
    db.commit()
    return {
        **plan,
        "committed": True,
        "undo_token": undo_token,
        "undo_expires_in_hours": 24,
    }


@router.post("/v1/year-rollover/undo")
def api_rollover_undo(
    payload: RolloverUndoPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    batch = db.get(RolloverBatchModel, payload.undo_token)
    if not batch or not is_within_org_scope(batch.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Rollover undo token not found")
    if batch.undone_at is not None:
        raise HTTPException(status_code=409, detail="This rollover has already been undone")
    if datetime.now(timezone.utc) > datetime.fromisoformat(batch.expires_at):
        raise HTTPException(status_code=410, detail="24-hour undo window has expired")

    snap = json.loads(batch.snapshot_json)
    for cs in snap.get("classes", []):
        c = db.get(ClassModel, cs["id"])
        if c:
            c.grade = cs["grade"]
            c.label = cs["label"]
            c.academic_year = cs["academic_year"]
            c.academic_year_id = cs["academic_year_id"]
    for ss in snap.get("students", []):
        s = db.get(StudentModel, ss["id"])
        if s:
            s.grade = ss["grade"]

    batch.undone_at = now_iso()
    append_audit_log(db, caller.user_id, "YEAR_ROLLOVER_UNDONE", "school", batch.school_id, {"undo_token": batch.id})
    db.commit()
    return {"undone": True, "restored_classes": len(snap.get("classes", [])), "restored_students": len(snap.get("students", []))}


@router.post("/v1/admin/demo-data/remove")
def api_remove_demo_data(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """SP-03.6 & SP-15.2: Delete ONLY records tagged `is_demo == True`."""
    require_head_teacher(caller)
    demo_asm_ids = db.scalars(select(AssessmentModel.id).where(AssessmentModel.is_demo.is_(True))).all()
    if demo_asm_ids:
        db.execute(delete(AssessmentEventModel).where(AssessmentEventModel.assessment_id.in_(demo_asm_ids)))
    del_asms = db.execute(delete(AssessmentModel).where(AssessmentModel.is_demo.is_(True))).rowcount
    demo_stu_ids = db.scalars(select(StudentModel.id).where(StudentModel.is_demo.is_(True))).all()
    if demo_stu_ids:
        db.execute(delete(ConsentModel).where(ConsentModel.student_id.in_(demo_stu_ids)))
        db.execute(delete(StudentLevelStateModel).where(StudentLevelStateModel.student_id.in_(demo_stu_ids)))
        db.execute(delete(LevelRecommendationModel).where(LevelRecommendationModel.student_id.in_(demo_stu_ids)))
        db.execute(delete(SupportPlanModel).where(SupportPlanModel.student_id.in_(demo_stu_ids)))
        db.execute(delete(GuardianReportModel).where(GuardianReportModel.student_id.in_(demo_stu_ids)))
    del_stus = db.execute(delete(StudentModel).where(StudentModel.is_demo.is_(True))).rowcount
    db.execute(delete(TeacherClassAssignmentModel).where(TeacherClassAssignmentModel.is_demo.is_(True)))
    del_cls = db.execute(delete(ClassModel).where(ClassModel.is_demo.is_(True))).rowcount
    db.execute(delete(ContentItemModel).where(ContentItemModel.is_demo.is_(True)))
    db.execute(delete(ContentSourceModel).where(ContentSourceModel.is_demo.is_(True)))
    db.execute(delete(CycleModel).where(CycleModel.is_demo.is_(True)))
    db.execute(delete(AcademicYearModel).where(AcademicYearModel.is_demo.is_(True)))
    # Preserve the caller's own user record if they invoked this while logged in as demo HM
    db.execute(
        delete(UserModel).where(UserModel.is_demo.is_(True), UserModel.id != caller.user_id)
    )
    append_audit_log(
        db,
        caller.user_id,
        "DEMO_DATA_REMOVED",
        "system",
        "is_demo",
        {"deleted_classes": del_cls, "deleted_students": del_stus, "deleted_assessments": del_asms},
    )
    db.commit()
    return {
        "removed": True,
        "deleted_classes": del_cls,
        "deleted_students": del_stus,
        "deleted_assessments": del_asms,
    }


@router.post("/v1/admin/demo-data/seed")
def api_reseed_demo_data(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    db.commit()
    init_and_seed_db(force_reseed_demo=True)
    append_audit_log(db, caller.user_id, "DEMO_DATA_RESEEDED", "system", "is_demo", {})
    db.commit()
    return {"seeded": True}


# ==============================================================================
# SP-04: STUDENT MANAGEMENT, TRANSFERS & SAFE ROSTER IMPORTS
# ==============================================================================


class StudentCreatePayload(BaseModel):
    class_id: str
    roll_no: int = Field(ge=1, le=999)
    display_name: str = Field(min_length=1, max_length=120)
    grade: int | None = Field(default=None, ge=0, le=5)
    home_lang: str = "hi-IN"
    preferred_lang: str | None = None
    pen: str | None = Field(default=None, max_length=32)
    support_note: str | None = Field(default=None, max_length=500)
    joined_on: str | None = None


class StudentPatchPayload(BaseModel):
    class_id: str | None = None
    roll_no: int | None = Field(default=None, ge=1, le=999)
    display_name: str | None = Field(default=None, max_length=120)
    grade: int | None = Field(default=None, ge=0, le=5)
    home_lang: str | None = None
    preferred_lang: str | None = None
    pen: str | None = Field(default=None, max_length=32)
    support_note: str | None = Field(default=None, max_length=500)
    status: Literal["active", "transferred", "archived"] | None = None
    meta_version: int | None = None


class StudentTransferPayload(BaseModel):
    left_on: str | None = None
    destination_school_note: str | None = Field(default=None, max_length=200)
    guardian_request_recorded: bool = False
    guardian_name_or_relation: str | None = Field(default=None, max_length=120)


class AnecdotalNotePayload(BaseModel):
    text: str = Field(min_length=2, max_length=600)
    tag: str = Field(default="reading_habit", max_length=40)


class RosterCommitPayload(BaseModel):
    import_job_id: str
    class_id: str
    duplicate_action: Literal["skip", "merge"] = "skip"
    idempotency_key: str | None = None


@router.post("/v1/students", status_code=201)
def api_create_student(
    payload: StudentCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Only school teachers/head teachers may add students")

    cls = db.get(ClassModel, payload.class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    dup_roll = db.scalar(
        select(StudentModel).where(
            StudentModel.class_id == cls.id,
            StudentModel.roll_no == payload.roll_no,
            StudentModel.status == "active",
        )
    )
    if dup_roll:
        raise HTTPException(status_code=409, detail=f"Roll number {payload.roll_no} already exists in {cls.label}")

    phash = hash_pen_lookup(cls.school_id, payload.pen)
    if phash:
        dup_pen = db.scalar(
            select(StudentModel).where(StudentModel.org_path == cls.org_path, StudentModel.pen_hash == phash)
        )
        if dup_pen:
            raise HTTPException(status_code=409, detail="A student with this PEN already exists in this school")

    sid = f"stu-{uuid.uuid4().hex[:10]}"
    stu_grade = payload.grade if payload.grade is not None else cls.grade
    plang = payload.preferred_lang or payload.home_lang
    sref = f"VN-{stu_grade}{cls.section}-{payload.roll_no:03d}-{uuid.uuid4().hex[:4].upper()}"
    cid = f"con-{sid}"
    now_s = now_iso()

    db.add(
        ConsentModel(
            id=cid,
            student_id=sid,
            org_path=cls.org_path,
            guardian_type="school_onboarding",
            scopes_json=json.dumps(["scores_only"]),
            notice_lang=payload.home_lang,
            informed_via="school_admission_notice",
            informed_at=now_s,
            granted_at=now_s,
        )
    )
    stu = StudentModel(
        id=sid,
        class_id=cls.id,
        org_path=cls.org_path,
        grade=stu_grade,
        roll_no=payload.roll_no,
        student_ref=sref,
        display_name=payload.display_name.strip(),
        preferred_lang=plang,
        home_lang=payload.home_lang,
        status="active",
        pen_enc=encrypt_pen(payload.pen),
        pen_hash=phash,
        support_note=payload.support_note,
        joined_on=payload.joined_on or now_s[:10],
        meta_version=1,
        active_consent_id=cid,
        is_demo=False,
    )
    db.add(stu)
    append_audit_log(
        db,
        caller.user_id,
        "STUDENT_CREATED",
        "student",
        sref,
        {"class_id": cls.id, "roll_no": stu.roll_no, "grade": stu.grade, "pen_stored_encrypted": bool(payload.pen)},
    )
    db.commit()
    return {
        "id": stu.id,
        "class_id": stu.class_id,
        "student_ref": stu.student_ref,
        "roll_no": stu.roll_no,
        "display_name": stu.display_name,
        "grade": stu.grade,
        "home_lang": stu.home_lang,
        "preferred_lang": stu.preferred_lang,
        "status": stu.status,
        "has_pen": bool(stu.pen_enc),
        "meta_version": stu.meta_version,
    }


@router.get("/v1/students/{student_id}")
def api_get_student_profile(
    student_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Student profile restricted to school staff")
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")
    cls = db.get(ClassModel, stu.class_id)
    if cls and not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Teacher is not assigned to this student's class")

    lvl_state, recs = evaluate_student_ladder_and_recommendations(db, stu)
    history = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.student_id == stu.id)
        .order_by(AssessmentModel.created_at.desc())
    ).all()
    plans = db.scalars(
        select(SupportPlanModel)
        .where(SupportPlanModel.student_id == stu.id)
        .order_by(SupportPlanModel.created_at.desc())
    ).all()
    notes = db.scalars(
        select(AnecdotalNoteModel)
        .where(AnecdotalNoteModel.student_id == stu.id)
        .order_by(AnecdotalNoteModel.ts.desc())
    ).all()
    ratings = {
        r.assessment_id: {"rubric_id": r.rubric_id, "rubric_version": r.rubric_version, "ratings": json.loads(r.ratings_json)}
        for r in db.scalars(select(RubricRatingModel).where(RubricRatingModel.student_id == stu.id)).all()
    }
    db.commit()

    pen_masked = None
    if stu.pen_enc:
        raw_p = decrypt_pen(stu.pen_enc)
        if raw_p:
            pen_masked = ("*" * max(0, len(raw_p) - 4)) + raw_p[-4:]

    return {
        "student": {
            "id": stu.id,
            "class_id": stu.class_id,
            "student_ref": stu.student_ref,
            "display_name": stu.display_name,
            "roll_no": stu.roll_no,
            "grade": stu.grade,
            "home_lang": stu.home_lang,
            "preferred_lang": stu.preferred_lang,
            "status": stu.status,
            "support_note": stu.support_note,
            "joined_on": stu.joined_on,
            "left_on": stu.left_on,
            "pen_masked": pen_masked,
            "meta_version": stu.meta_version,
        },
        "level": {
            "level_id": lvl_state.level_id,
            "stage_mode": lvl_state.stage_mode,
            "tier": lvl_state.tier,
            "since": lvl_state.since,
            "evidence_ids": json.loads(lvl_state.evidence_ids_json or "[]"),
        },
        "recommendations": [
            {
                "id": r.id,
                "from_level": r.from_level,
                "to_level": r.to_level,
                "rec_type": r.rec_type,
                "reason": r.reason,
                "evidence": json.loads(r.evidence_json or "[]"),
                "status": r.status,
                "decided_at": r.decided_at,
            }
            for r in recs
        ],
        "support_plans": [
            {
                "id": p.id,
                "focus": p.focus,
                "activities": json.loads(p.activities_json or "[]"),
                "review_date": p.review_date,
                "status": p.status,
            }
            for p in plans
        ],
        "anecdotal_notes": [
            {"id": n.id, "text": n.text, "tag": n.tag, "ts": n.ts}
            for n in notes
        ],
        "observations": [
            {
                "id": a.id,
                "cycle_id": a.cycle_id,
                "cycle_label": a.cycle_label,
                "lang": a.lang,
                "grade": a.grade,
                "stage_mode": a.stage_mode,
                "content_kind": a.content_kind,
                "passage_id": a.passage_id,
                "wcpm": a.wcpm,
                "accuracy_pct": a.accuracy_pct,
                "sba_level": a.sba_level,
                "benchmark_status": a.benchmark_status,
                "comprehension": f"{a.comprehension_correct}/{a.comprehension_asked}" if a.comprehension_asked else None,
                "rubric_rating": ratings.get(a.id),
                "created_at": a.created_at,
            }
            for a in history
        ],
    }


@router.patch("/v1/students/{student_id}")
def api_patch_student(
    student_id: str,
    payload: StudentPatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school staff")
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")
    cls = db.get(ClassModel, stu.class_id)
    if cls and not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    if payload.class_id is not None:
        target_cls = db.get(ClassModel, payload.class_id)
        if not target_cls or not is_within_org_scope(target_cls.org_path, caller.org_path):
            raise HTTPException(status_code=403, detail="Target class outside school scope")
        stu.class_id = target_cls.id
    if payload.roll_no is not None:
        stu.roll_no = payload.roll_no
    if payload.display_name is not None:
        stu.display_name = payload.display_name.strip()
    if payload.grade is not None:
        stu.grade = payload.grade
    if payload.home_lang is not None:
        stu.home_lang = payload.home_lang
    if payload.preferred_lang is not None:
        stu.preferred_lang = payload.preferred_lang
    if payload.support_note is not None:
        stu.support_note = payload.support_note.strip() or None
    if payload.status is not None:
        stu.status = payload.status
    if payload.pen is not None:
        sch = resolve_school_org(db, caller)
        stu.pen_enc = encrypt_pen(payload.pen)
        stu.pen_hash = hash_pen_lookup(sch.id, payload.pen)

    stu.meta_version = max((stu.meta_version or 1) + 1, (payload.meta_version or 0) + 1)
    append_audit_log(
        db,
        caller.user_id,
        "STUDENT_UPDATED",
        "student",
        stu.student_ref,
        {"status": stu.status, "grade": stu.grade, "meta_version": stu.meta_version},
    )
    db.commit()
    return {
        "id": stu.id,
        "class_id": stu.class_id,
        "student_ref": stu.student_ref,
        "display_name": stu.display_name,
        "roll_no": stu.roll_no,
        "grade": stu.grade,
        "home_lang": stu.home_lang,
        "preferred_lang": stu.preferred_lang,
        "status": stu.status,
        "support_note": stu.support_note,
        "meta_version": stu.meta_version,
    }


@router.post("/v1/students/{student_id}/notes", status_code=201)
def api_add_anecdotal_note(
    student_id: str,
    payload: AnecdotalNotePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school staff")
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")
    nid = f"note-{uuid.uuid4().hex[:8]}"
    row = AnecdotalNoteModel(
        id=nid,
        student_id=stu.id,
        org_path=stu.org_path,
        text=payload.text.strip(),
        tag=payload.tag,
        by_user=caller.user_id,
        ts=now_iso(),
    )
    db.add(row)
    append_audit_log(db, caller.user_id, "ANECDOTAL_NOTE_ADDED", "student", stu.student_ref, {"tag": payload.tag})
    db.commit()
    return {"id": nid, "student_id": stu.id, "text": row.text, "tag": row.tag, "ts": row.ts}


@router.post("/v1/students/{student_id}/transfer")
def api_transfer_student(
    student_id: str,
    payload: StudentTransferPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """SP-04.2: Records a student transfer; exports portable JSON+HTML/PDF ONLY when guardian request is recorded."""
    require_head_teacher(caller)
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")

    stu.status = "transferred"
    stu.left_on = payload.left_on or now_iso()[:10]
    stu.meta_version = (stu.meta_version or 1) + 1

    portable_export = None
    if payload.guardian_request_recorded:
        sch = resolve_school_org(db, caller)
        cls = db.get(ClassModel, stu.class_id)
        asms = db.scalars(
            select(AssessmentModel)
            .where(AssessmentModel.student_id == stu.id)
            .order_by(AssessmentModel.created_at.asc())
        ).all()
        observations = [
            build_reading_observation_v1(
                assessment=json.loads(a.result_json),
                student_ref=stu.student_ref,
                school_udise=sch.udise_code or "",
                created_at=a.created_at,
                cycle_id=a.cycle_id,
            )
            for a in asms
        ]
        summary_html = None
        if asms:
            latest = asms[-1]
            pack = load_pack(latest.lang)
            summary_html = render_report_card_html(
                assessment=json.loads(latest.result_json),
                student_ref=stu.student_ref,
                student_name=stu.display_name,
                school_name=sch.name,
                udise_code=sch.udise_code or "",
                class_label=cls.label if cls else f"Class {stu.grade}",
                pack_manifest=pack["manifest"],
                passage_title=latest.passage_id,
                created_at=latest.created_at,
            )
        portable_export = {
            "schema": "vaaninipun.portable_transfer.v1",
            "guardian_request_recorded_by": payload.guardian_name_or_relation or "Guardian",
            "student_ref": stu.student_ref,
            "display_name": stu.display_name,
            "grade": stu.grade,
            "home_lang": stu.home_lang,
            "left_on": stu.left_on,
            "observations": observations,
            "printable_html": summary_html,
        }

    append_audit_log(
        db,
        caller.user_id,
        "STUDENT_TRANSFERRED",
        "student",
        stu.student_ref,
        {
            "left_on": stu.left_on,
            "guardian_request_recorded": payload.guardian_request_recorded,
            "portable_exported": portable_export is not None,
        },
    )
    db.commit()
    return {
        "student_id": stu.id,
        "status": "transferred",
        "left_on": stu.left_on,
        "portable_export": portable_export,
    }


@router.post("/v1/imports/roster/preview")
async def api_preview_roster_import(
    class_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Roster import restricted to school staff")
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    raw_bytes = await file.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Spreadsheet exceeds 5 MB limit")

    try:
        parsed = parse_and_validate_roster(
            filename=file.filename or "roster.csv",
            raw_bytes=raw_bytes,
            default_grade=cls.grade,
            default_section=cls.section,
        )
    except RosterImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    existing_stus = db.scalars(
        select(StudentModel).where(StudentModel.org_path == cls.org_path)
    ).all()
    by_class_roll = {(s.class_id, s.roll_no): s for s in existing_stus if s.status == "active"}
    by_pen_hash = {s.pen_hash: s for s in existing_stus if s.pen_hash}

    duplicates = []
    for row in parsed["valid_rows"]:
        ph = hash_pen_lookup(cls.school_id, row.get("pen"))
        match_roll = by_class_roll.get((cls.id, row["roll_no"]))
        match_pen = by_pen_hash.get(ph) if ph else None
        if match_roll or match_pen:
            matched = match_pen or match_roll
            duplicates.append({
                "row_number": row["row_number"],
                "roll_no": row["roll_no"],
                "name_or_pseudonym": row["name_or_pseudonym"],
                "reason": "same_pen" if match_pen else "same_class_and_roll_no",
                "existing_student_id": matched.id if matched else None,
                "existing_name": matched.display_name if matched else None,
            })

    job_id = f"imp-{uuid.uuid4().hex[:10]}"
    summary = {
        "class_id": cls.id,
        "total_rows": parsed["total_rows"],
        "valid_count": len(parsed["valid_rows"]),
        "error_count": len(parsed["errors"]),
        "duplicate_count": len(duplicates),
    }
    db.add(
        ImportJobModel(
            id=job_id,
            school_id=cls.school_id,
            org_path=cls.org_path,
            kind="roster",
            format=parsed["format"],
            status="preview",
            summary_json=json.dumps(summary),
            rows_json=json.dumps(parsed["valid_rows"], ensure_ascii=False),
            errors_json=json.dumps(parsed["errors"], ensure_ascii=False),
            duplicates_json=json.dumps(duplicates, ensure_ascii=False),
            created_by=caller.user_id,
            created_at=now_iso(),
        )
    )
    db.commit()
    return {
        "import_job_id": job_id,
        "status": "preview",
        "summary": summary,
        "rows": parsed["valid_rows"],
        "errors": parsed["errors"],
        "duplicates": duplicates,
    }


@router.post("/v1/imports/roster/commit")
def api_commit_roster_import(
    payload: RosterCommitPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Roster commit restricted to school staff")

    if payload.idempotency_key:
        idem_job = db.scalar(
            select(ImportJobModel).where(
                ImportJobModel.idempotency_key == payload.idempotency_key,
                ImportJobModel.status == "committed",
            )
        )
        if idem_job and is_within_org_scope(idem_job.org_path, caller.org_path):
            return {
                "import_job_id": idem_job.id,
                "status": "committed",
                "idempotent_replay": True,
                "summary": json.loads(idem_job.summary_json),
            }

    job = db.get(ImportJobModel, payload.import_job_id)
    if not job or not is_within_org_scope(job.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Import preview job not found")

    if job.status == "committed":
        return {
            "import_job_id": job.id,
            "status": "committed",
            "idempotent_replay": True,
            "summary": json.loads(job.summary_json),
        }

    cls = db.get(ClassModel, payload.class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    rows = json.loads(job.rows_json or "[]")
    created_ids: list[str] = []
    merged_ids: list[str] = []
    skipped_count = 0

    for row in rows:
        ph = hash_pen_lookup(cls.school_id, row.get("pen"))
        existing = None
        if ph:
            existing = db.scalar(
                select(StudentModel).where(StudentModel.org_path == cls.org_path, StudentModel.pen_hash == ph)
            )
        if not existing:
            existing = db.scalar(
                select(StudentModel).where(
                    StudentModel.class_id == cls.id,
                    StudentModel.roll_no == int(row["roll_no"]),
                    StudentModel.status == "active",
                )
            )

        if existing:
            if payload.duplicate_action == "skip":
                skipped_count += 1
                continue
            existing.display_name = row["name_or_pseudonym"]
            existing.grade = int(row["grade"])
            existing.home_lang = row["home_lang"]
            existing.preferred_lang = row["home_lang"]
            if row.get("support_note"):
                existing.support_note = row["support_note"]
            if row.get("pen"):
                existing.pen_enc = encrypt_pen(row["pen"])
                existing.pen_hash = ph
            existing.meta_version = (existing.meta_version or 1) + 1
            merged_ids.append(existing.id)
            continue

        sid = f"stu-{uuid.uuid4().hex[:10]}"
        stu_grade = int(row["grade"])
        sref = f"VN-{stu_grade}{cls.section}-{int(row['roll_no']):03d}-{uuid.uuid4().hex[:4].upper()}"
        cid = f"con-{sid}"
        now_s = now_iso()
        db.add(
            ConsentModel(
                id=cid,
                student_id=sid,
                org_path=cls.org_path,
                guardian_type="school_roster_import",
                scopes_json=json.dumps(["scores_only"]),
                notice_lang=row["home_lang"],
                informed_via="school_admission_notice",
                informed_at=now_s,
                granted_at=now_s,
            )
        )
        db.add(
            StudentModel(
                id=sid,
                class_id=cls.id,
                org_path=cls.org_path,
                grade=stu_grade,
                roll_no=int(row["roll_no"]),
                student_ref=sref,
                display_name=row["name_or_pseudonym"],
                preferred_lang=row["home_lang"],
                home_lang=row["home_lang"],
                status="active",
                pen_enc=encrypt_pen(row.get("pen")),
                pen_hash=ph,
                support_note=row.get("support_note"),
                joined_on=now_s[:10],
                meta_version=1,
                active_consent_id=cid,
                is_demo=False,
            )
        )
        created_ids.append(sid)

    commit_summary = {
        "class_id": cls.id,
        "created_count": len(created_ids),
        "merged_count": len(merged_ids),
        "skipped_count": skipped_count,
        "student_ids": created_ids + merged_ids,
    }
    job.status = "committed"
    job.idempotency_key = payload.idempotency_key or job.idempotency_key
    job.summary_json = json.dumps(commit_summary)

    append_audit_log(
        db,
        caller.user_id,
        "ROSTER_IMPORT_COMMITTED",
        "import_job",
        job.id,
        commit_summary,
    )
    db.commit()
    return {
        "import_job_id": job.id,
        "status": "committed",
        "idempotent_replay": False,
        "summary": commit_summary,
    }


@router.get("/v1/imports/{import_id}")
def api_get_import_job(
    import_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    job = db.get(ImportJobModel, import_id)
    if not job or not is_within_org_scope(job.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Import job not found")
    return {
        "id": job.id,
        "kind": job.kind,
        "format": job.format,
        "status": job.status,
        "summary": json.loads(job.summary_json or "{}"),
        "errors": json.loads(job.errors_json or "[]"),
        "duplicates": json.loads(job.duplicates_json or "[]"),
        "created_at": job.created_at,
    }


# ==============================================================================
# SP-11 (PART 1): ONEROSTER CSV IMPORT & SCOPED IT API TOKENS
# ==============================================================================


class OneRosterCommitPayload(BaseModel):
    import_job_id: str


class ApiTokenCreatePayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scopes: list[str] = Field(default_factory=lambda: ["read:exports", "read:observations"])


@router.post("/v1/imports/oneroster/preview")
async def api_oneroster_preview(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    fmap: dict[str, bytes] = {}
    for uf in files:
        raw = await uf.read()
        if len(raw) > 5 * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"File {uf.filename} exceeds 5 MB limit")
        fmap[uf.filename or "upload.csv"] = raw

    try:
        parsed = parse_oneroster_bundle(fmap)
    except RosterImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    job_id = f"imp-or-{uuid.uuid4().hex[:8]}"
    db.add(
        ImportJobModel(
            id=job_id,
            school_id=sch.id,
            org_path=sch.org_path,
            kind="oneroster",
            format="csv",
            status="preview",
            summary_json=json.dumps(parsed["counts"]),
            rows_json=json.dumps(parsed["tables"], ensure_ascii=False),
            errors_json=json.dumps(parsed["errors"], ensure_ascii=False),
            created_by=caller.user_id,
            created_at=now_iso(),
        )
    )
    db.commit()
    return {
        "import_job_id": job_id,
        "status": "preview",
        "counts": parsed["counts"],
        "errors": parsed["errors"],
    }


@router.post("/v1/imports/oneroster/commit")
def api_oneroster_commit(
    payload: OneRosterCommitPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    job = db.get(ImportJobModel, payload.import_job_id)
    if not job or not is_within_org_scope(job.org_path, caller.org_path) or job.kind != "oneroster":
        raise HTTPException(status_code=404, detail="OneRoster preview job not found")
    if job.status == "committed":
        return {"import_job_id": job.id, "status": "committed", "summary": json.loads(job.summary_json)}

    sch = resolve_school_org(db, caller)
    tables = json.loads(job.rows_json or "{}")
    created_classes = 0
    created_students = 0
    class_map: dict[str, str] = {}

    for crow in tables.get("classes", []):
        src_id = crow.get("sourcedid") or uuid.uuid4().hex[:6]
        title = crow.get("title") or f"Class {src_id}"
        grade_raw = crow.get("grades") or crow.get("grade") or "3"
        m = re.search(r"\d+", grade_raw)
        grade = min(5, max(0, int(m.group(0)))) if m else 3
        cid = f"cls-or-{hashlib.sha1(f'{sch.id}:{src_id}'.encode()).hexdigest()[:8]}"
        if not db.get(ClassModel, cid):
            db.add(
                ClassModel(
                    id=cid,
                    school_id=sch.id,
                    org_path=sch.org_path,
                    grade=grade,
                    section=(crow.get("classcode") or "A")[:16],
                    label=title[:120],
                    medium_lang="hi-IN",
                    rubric_id=SYSTEM_RUBRIC_ID,
                    status="active",
                    is_demo=False,
                )
            )
            created_classes += 1
        class_map[src_id] = cid

    users_by_src = {u.get("sourcedid"): u for u in tables.get("users", []) if u.get("sourcedid")}
    roll_seq_by_cls: dict[str, int] = {}
    for erow in tables.get("enrollments", []):
        if (erow.get("role") or "").lower() != "student":
            continue
        c_src = erow.get("classsourcedid", "")
        u_src = erow.get("usersourcedid", "")
        cid = class_map.get(c_src)
        u_rec = users_by_src.get(u_src)
        if not cid or not u_rec:
            continue
        roll_seq_by_cls[cid] = roll_seq_by_cls.get(cid, 0) + 1
        roll = roll_seq_by_cls[cid]
        sid = f"stu-or-{hashlib.sha1(f'{sch.id}:{u_src}'.encode()).hexdigest()[:8]}"
        if not db.get(StudentModel, sid):
            full_name = f"{u_rec.get('givenname', '')} {u_rec.get('familyname', '')}".strip() or u_rec.get("username", "Student")
            cls_obj = db.get(ClassModel, cid)
            g = cls_obj.grade if cls_obj else 3
            db.add(
                StudentModel(
                    id=sid,
                    class_id=cid,
                    org_path=sch.org_path,
                    grade=g,
                    roll_no=roll,
                    student_ref=f"VN-OR-{roll:03d}-{sid[-4:].upper()}",
                    display_name=full_name[:120],
                    preferred_lang="hi-IN",
                    home_lang="hi-IN",
                    status="active",
                    is_demo=False,
                )
            )
            created_students += 1

    summary = {"created_classes": created_classes, "created_students": created_students}
    job.status = "committed"
    job.summary_json = json.dumps(summary)
    append_audit_log(db, caller.user_id, "ONEROSTER_IMPORT_COMMITTED", "import_job", job.id, summary)
    db.commit()
    return {"import_job_id": job.id, "status": "committed", "summary": summary}


@router.get("/v1/admin/api-tokens")
def api_list_it_tokens(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    rows = db.scalars(select(ApiTokenModel).where(ApiTokenModel.school_id == sch.id)).all()
    return {
        "tokens": [
            {
                "id": r.id,
                "name": r.name,
                "scopes": json.loads(r.scopes_json or "[]"),
                "created_at": r.created_at,
                "revoked_at": r.revoked_at,
            }
            for r in rows
        ]
    }


@router.post("/v1/admin/api-tokens", status_code=201)
def api_create_it_token(
    payload: ApiTokenCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    raw_token = f"vaani_ro_{secrets.token_urlsafe(24)}"
    tid = f"tok-{uuid.uuid4().hex[:8]}"
    db.add(
        ApiTokenModel(
            id=tid,
            school_id=sch.id,
            org_path=sch.org_path,
            name=payload.name.strip(),
            token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
            scopes_json=json.dumps(payload.scopes),
            created_by=caller.user_id,
            created_at=now_iso(),
        )
    )
    append_audit_log(db, caller.user_id, "IT_READONLY_TOKEN_CREATED", "api_token", tid, {"name": payload.name})
    db.commit()
    return {
        "id": tid,
        "name": payload.name,
        "token": raw_token,
        "scopes": payload.scopes,
        "note": "Read-only token shown once. Revocable anytime from Admin > Integrations.",
    }


@router.delete("/v1/admin/api-tokens/{token_id}")
def api_revoke_it_token(
    token_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    tok = db.get(ApiTokenModel, token_id)
    if not tok or not is_within_org_scope(tok.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Token not found")
    tok.revoked_at = now_iso()
    append_audit_log(db, caller.user_id, "IT_READONLY_TOKEN_REVOKED", "api_token", token_id, {})
    db.commit()
    return {"revoked": True, "id": token_id}


# ==============================================================================
# SP-13: DEPLOYMENT, ENCRYPTED BACKUP/RESTORE, RETENTION & ADMIN OPS
# ==============================================================================


class RestoreBackupPayload(BaseModel):
    encrypted_backup_b64: str


class DeleteEverythingPayload(BaseModel):
    confirmation_phrase: str


def _export_school_bundle_dict(db: Session, sch: OrgModel) -> dict[str, Any]:
    opath = sch.org_path
    return {
        "schema": "vaaninipun.school_backup.v1",
        "exported_at": now_iso(),
        "school": {
            "id": sch.id,
            "type": sch.type,
            "parent_id": sch.parent_id,
            "org_path": sch.org_path,
            "udise_code": sch.udise_code,
            "name": sch.name,
            "state_code": sch.state_code,
            "medium_langs_json": sch.medium_langs_json,
            "settings_json": sch.settings_json,
        },
        "academic_years": [
            {"id": r.id, "school_id": r.school_id, "org_path": r.org_path, "label": r.label, "start_date": r.start_date, "end_date": r.end_date, "status": r.status}
            for r in db.scalars(select(AcademicYearModel).where(AcademicYearModel.school_id == sch.id)).all()
        ],
        "cycles": [
            {"id": r.id, "school_id": r.school_id, "org_path": r.org_path, "academic_year_id": r.academic_year_id, "label": r.label, "start_date": r.start_date, "end_date": r.end_date, "kind": r.kind}
            for r in db.scalars(select(CycleModel).where(CycleModel.school_id == sch.id)).all()
        ],
        "classes": [
            {"id": r.id, "school_id": r.school_id, "org_path": r.org_path, "grade": r.grade, "section": r.section, "label": r.label, "is_multigrade": r.is_multigrade, "academic_year": r.academic_year, "academic_year_id": r.academic_year_id, "medium_lang": r.medium_lang, "rubric_id": r.rubric_id, "status": r.status}
            for r in db.scalars(select(ClassModel).where(ClassModel.school_id == sch.id)).all()
        ],
        "students": [
            {"id": r.id, "class_id": r.class_id, "org_path": r.org_path, "grade": r.grade, "roll_no": r.roll_no, "student_ref": r.student_ref, "display_name": r.display_name, "preferred_lang": r.preferred_lang, "home_lang": r.home_lang, "status": r.status, "pen_enc": r.pen_enc, "pen_hash": r.pen_hash, "support_note": r.support_note, "joined_on": r.joined_on, "left_on": r.left_on, "meta_version": r.meta_version, "active_consent_id": r.active_consent_id}
            for r in db.scalars(select(StudentModel).where(StudentModel.org_path == opath)).all()
        ],
        "assessments": [
            {"id": r.id, "student_id": r.student_id, "class_id": r.class_id, "org_path": r.org_path, "passage_id": r.passage_id, "cycle_id": r.cycle_id, "cycle_label": r.cycle_label, "content_kind": r.content_kind, "lang": r.lang, "grade": r.grade, "stage_mode": r.stage_mode, "mode": r.mode, "wcpm": r.wcpm, "aksharas_per_min": r.aksharas_per_min, "accuracy_pct": r.accuracy_pct, "cadence": r.cadence, "benchmark_status": r.benchmark_status, "comprehension_asked": r.comprehension_asked, "comprehension_correct": r.comprehension_correct, "sba_level": r.sba_level, "uncertain_count": r.uncertain_count, "override_count": r.override_count, "approved": r.approved, "result_json": r.result_json, "engine_ver": r.engine_ver, "pack_ver": r.pack_ver, "benchmark_ver": r.benchmark_ver, "created_at": r.created_at}
            for r in db.scalars(select(AssessmentModel).where(AssessmentModel.org_path == opath)).all()
        ],
        "content_sources": [
            {"id": r.id, "school_id": r.school_id, "org_path": r.org_path, "kind": r.kind, "title": r.title, "filename": r.filename, "rights_attested": r.rights_attested, "uploaded_by": r.uploaded_by, "created_at": r.created_at}
            for r in db.scalars(select(ContentSourceModel).where(ContentSourceModel.school_id == sch.id)).all()
        ],
        "content_items": [
            {"id": r.id, "source_id": r.source_id, "school_id": r.school_id, "org_path": r.org_path, "lang": r.lang, "script": r.script, "lang_confirmed": r.lang_confirmed, "grade_min": r.grade_min, "grade_max": r.grade_max, "kind": r.kind, "title": r.title, "text": r.text, "sentences_json": r.sentences_json, "metrics_json": r.metrics_json, "questions_json": r.questions_json, "warnings_json": r.warnings_json, "ecl_codes_json": r.ecl_codes_json, "review_status": r.review_status, "visibility": r.visibility, "class_id": r.class_id, "version": r.version, "supersedes_id": r.supersedes_id, "created_by": r.created_by, "created_at": r.created_at}
            for r in db.scalars(select(ContentItemModel).where(ContentItemModel.school_id == sch.id)).all()
        ],
        "rubric_ratings": [
            {"id": r.id, "assessment_id": r.assessment_id, "student_id": r.student_id, "org_path": r.org_path, "rubric_id": r.rubric_id, "rubric_version": r.rubric_version, "ratings_json": r.ratings_json, "suggestions_json": r.suggestions_json, "rated_by": r.rated_by, "rated_at": r.rated_at, "source": r.source}
            for r in db.scalars(select(RubricRatingModel).where(RubricRatingModel.org_path == opath)).all()
        ],
    }


@router.get("/v1/admin/status")
def api_admin_status(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    audit_check = verify_audit_chain(db)
    cls_cnt = len(db.scalars(select(ClassModel.id).where(ClassModel.school_id == sch.id)).all())
    stu_cnt = len(db.scalars(select(StudentModel.id).where(StudentModel.org_path == sch.org_path)).all())
    asm_cnt = len(db.scalars(select(AssessmentModel.id).where(AssessmentModel.org_path == sch.org_path)).all())
    settings = json.loads(sch.settings_json or "{}")
    return {
        "status": "healthy",
        "app_mode": get_app_mode(),
        "engine_version": ENGINE_VERSION,
        "school_id": sch.id,
        "school_name": sch.name,
        "counts": {"classes": cls_cnt, "students": stu_cnt, "observations": asm_cnt},
        "audit_chain": audit_check,
        "audio_retention_days": int(os.getenv("AUDIO_RETENTION_DAYS", "0") or "0"),
        "log_retention_days": int(settings.get("log_retention_days", 90)),
        "lan_https_note": "Browser microphone capture on a LAN requires HTTPS (via Caddy local TLS) or the native Android APK / localhost Electron app.",
    }


@router.post("/v1/admin/backup")
def api_create_encrypted_backup(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    bundle = _export_school_bundle_dict(db, sch)
    cipher_bytes = _derive_fernet().encrypt(json.dumps(bundle, ensure_ascii=False).encode("utf-8"))
    b64 = base64.b64encode(cipher_bytes).decode("ascii")
    append_audit_log(
        db,
        caller.user_id,
        "ENCRYPTED_BACKUP_CREATED",
        "school",
        sch.id,
        {"students": len(bundle["students"]), "assessments": len(bundle["assessments"])},
    )
    db.commit()
    return {
        "school_id": sch.id,
        "created_at": bundle["exported_at"],
        "encrypted_backup_b64": b64,
        "counts": {
            "classes": len(bundle["classes"]),
            "students": len(bundle["students"]),
            "assessments": len(bundle["assessments"]),
            "content_items": len(bundle["content_items"]),
        },
    }


@router.post("/v1/admin/restore")
def api_restore_encrypted_backup(
    payload: RestoreBackupPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    try:
        cipher_bytes = base64.b64decode(payload.encrypted_backup_b64.encode("ascii"))
        plain_json = _derive_fernet().decrypt(cipher_bytes).decode("utf-8")
        bundle = json.loads(plain_json)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to decrypt or parse backup archive: {exc}") from exc

    if bundle.get("schema") != "vaaninipun.school_backup.v1":
        raise HTTPException(status_code=422, detail="Invalid backup schema version")

    sdata = bundle["school"]
    if not db.get(OrgModel, sdata["id"]):
        db.add(OrgModel(**sdata))
    for r in bundle.get("academic_years", []):
        if not db.get(AcademicYearModel, r["id"]):
            db.add(AcademicYearModel(**r))
    for r in bundle.get("cycles", []):
        if not db.get(CycleModel, r["id"]):
            db.add(CycleModel(**r))
    for r in bundle.get("classes", []):
        if not db.get(ClassModel, r["id"]):
            db.add(ClassModel(**r))
    for r in bundle.get("students", []):
        if not db.get(StudentModel, r["id"]):
            db.add(StudentModel(**r))
    for r in bundle.get("content_sources", []):
        if not db.get(ContentSourceModel, r["id"]):
            db.add(ContentSourceModel(**r))
    for r in bundle.get("content_items", []):
        if not db.get(ContentItemModel, r["id"]):
            db.add(ContentItemModel(**r))
    for r in bundle.get("assessments", []):
        if not db.get(AssessmentModel, r["id"]):
            db.add(AssessmentModel(**r))
    for r in bundle.get("rubric_ratings", []):
        if not db.get(RubricRatingModel, r["id"]):
            db.add(RubricRatingModel(**r))

    append_audit_log(
        db,
        caller.user_id,
        "ENCRYPTED_BACKUP_RESTORED",
        "school",
        sdata["id"],
        {"restored_students": len(bundle.get("students", [])), "restored_assessments": len(bundle.get("assessments", []))},
    )
    db.commit()
    return {
        "restored": True,
        "school_id": sdata["id"],
        "counts": {
            "classes": len(bundle.get("classes", [])),
            "students": len(bundle.get("students", [])),
            "assessments": len(bundle.get("assessments", [])),
            "content_items": len(bundle.get("content_items", [])),
        },
    }


@router.post("/v1/admin/retention/run")
def api_run_retention_job(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    settings = json.loads(sch.settings_json or "{}")
    days = int(settings.get("log_retention_days", 90))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    expired_tokens = db.execute(
        delete(RevokedTokenModel).where(RevokedTokenModel.expires_at < now_iso())
    ).rowcount
    old_events = db.execute(
        delete(AssessmentEventModel).where(
            AssessmentEventModel.org_path == sch.org_path,
            AssessmentEventModel.server_ts < cutoff,
        )
    ).rowcount
    append_audit_log(
        db,
        caller.user_id,
        "RETENTION_JOB_EXECUTED",
        "school",
        sch.id,
        {"log_retention_days": days, "purged_sync_events": old_events, "purged_expired_tokens": expired_tokens, "audio_files_retained": 0},
    )
    db.commit()
    return {
        "executed": True,
        "log_retention_days": days,
        "purged_sync_events": old_events,
        "purged_expired_tokens": expired_tokens,
        "audio_files_retained": 0,
    }


@router.get("/v1/admin/export-everything")
def api_export_everything(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    bundle = _export_school_bundle_dict(db, sch)
    append_audit_log(db, caller.user_id, "SCHOOL_EXPORT_EVERYTHING", "school", sch.id, {})
    db.commit()
    return bundle


@router.post("/v1/admin/delete-everything")
def api_delete_everything(
    payload: DeleteEverythingPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    expected = f"DELETE {sch.id}"
    if payload.confirmation_phrase != expected:
        raise HTTPException(
            status_code=422,
            detail=f"Confirmation phrase mismatch. Type '{expected}' to confirm irreversible school data deletion.",
        )

    opath = sch.org_path
    for model in [
        AssessmentEventModel,
        AssessmentModel,
        RubricRatingModel,
        StudentLevelStateModel,
        LevelRecommendationModel,
        SupportPlanModel,
        AnecdotalNoteModel,
        CycleStudentStatusModel,
        GuardianReportModel,
        ConsentModel,
        StudentModel,
        TeacherClassAssignmentModel,
        ClassRubricAssignmentModel,
        ClassModel,
        ContentItemModel,
        ContentSourceModel,
        CycleModel,
        AcademicYearModel,
        ImportJobModel,
        ApiTokenModel,
    ]:
        db.execute(delete(model).where(model.org_path == opath))

    append_audit_log(db, caller.user_id, "SCHOOL_DELETE_EVERYTHING_EXECUTED", "school", sch.id, {})
    db.commit()
    return {"deleted": True, "school_id": sch.id}


# ==============================================================================
# SP-14: PRIVACY POSTURE & DATA RIGHTS REQUESTS (ACCESS, CORRECTION, DELETION)
# ==============================================================================


class RightsRequestPayload(BaseModel):
    student_id: str
    request_type: Literal["access", "correction", "deletion"]
    requested_by_guardian: str = Field(min_length=2, max_length=120)
    corrections: dict[str, Any] | None = None


@router.get("/v1/privacy/posture")
def api_privacy_posture(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    sch = resolve_school_org(db, caller)
    settings = json.loads(sch.settings_json or "{}")
    default_asr = settings.get("default_asr_provider", "manual")
    return {
        "posture_statement": "Designed for data minimisation, legal review pending.",
        "roles": {
            "data_fiduciary": f"{sch.name} (School / Managing Trust)",
            "data_processor": "VaaniNIPUN Reading Observation Platform (acting strictly on school instructions)",
        },
        "stored_fields": [
            {"category": "Student classroom identity", "fields": ["roll_no", "name_or_pseudonym", "grade", "section", "home_lang", "optional encrypted PEN"], "retention": "Active enrolment; deleted immediately upon guardian deletion request"},
            {"category": "Reading observations", "fields": ["WCPM, akshara rate, word-level observation status, 4-question comprehension marks, teacher SBA/rubric levels"], "retention": "Academic cycle history for Holistic Progress Card [S1:p250]"},
            {"category": "Child voice audio", "fields": ["Processed in RAM and zero-wiped immediately"], "retention": f"{int(os.getenv('AUDIO_RETENTION_DAYS', '0') or '0')} days (not retained by default)"},
            {"category": "Sync & technical logs", "fields": ["Idempotency event log"], "retention": f"{int(settings.get('log_retention_days', 90))} days"},
        ],
        "never_stored": [
            "Aadhaar numbers",
            "Exact date of birth",
            "Guardian phone numbers",
            "Behavioural tracking or child/teacher rankings [W2, W3]",
            "Third-party analytics or advertising scripts",
        ],
        "default_asr_provider": default_asr,
        "browser_speech_caveat": "Production default is Manual-Assist (L0) or a local recogniser. Browser WebSpeech may transmit audio to the browser vendor's cloud servers and must only be enabled with explicit school & guardian notice.",
    }


@router.get("/v1/privacy/rights-requests")
def api_list_rights_requests(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    rows = db.scalars(
        select(RightsRequestModel)
        .where(RightsRequestModel.school_id == sch.id)
        .order_by(RightsRequestModel.created_at.desc())
    ).all()
    return {
        "requests": [
            {
                "id": r.id,
                "student_id": r.student_id,
                "request_type": r.request_type,
                "requested_by_guardian": r.requested_by_guardian,
                "status": r.status,
                "details": json.loads(r.details_json or "{}"),
                "created_at": r.created_at,
                "resolved_at": r.resolved_at,
            }
            for r in rows
        ]
    }


@router.post("/v1/privacy/rights-requests", status_code=201)
def api_handle_rights_request(
    payload: RightsRequestPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    stu = db.get(StudentModel, payload.student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found in school")

    rid = f"rr-{uuid.uuid4().hex[:8]}"
    now_s = now_iso()
    response_data: dict[str, Any] = {}

    if payload.request_type == "access":
        asms = db.scalars(select(AssessmentModel).where(AssessmentModel.student_id == stu.id)).all()
        consents = db.scalars(select(ConsentModel).where(ConsentModel.student_id == stu.id)).all()
        response_data = {
            "student": {
                "student_ref": stu.student_ref,
                "display_name": stu.display_name,
                "roll_no": stu.roll_no,
                "grade": stu.grade,
                "home_lang": stu.home_lang,
                "status": stu.status,
                "support_note": stu.support_note,
                "has_encrypted_pen": bool(stu.pen_enc),
                "audio_retained_files": 0,
            },
            "consents": [
                {"id": c.id, "scopes": json.loads(c.scopes_json), "informed_via": c.informed_via, "granted_at": c.granted_at, "revoked_at": c.revoked_at}
                for c in consents
            ],
            "observation_count": len(asms),
            "observations": [
                {"id": a.id, "date": a.created_at[:10], "lang": a.lang, "sba_level": a.sba_level, "wcpm": a.wcpm}
                for a in asms
            ],
        }
    elif payload.request_type == "correction":
        corr = payload.corrections or {}
        if "display_name" in corr and corr["display_name"]:
            stu.display_name = str(corr["display_name"]).strip()[:120]
        if "home_lang" in corr and corr["home_lang"]:
            stu.home_lang = str(corr["home_lang"]).strip()[:16]
            stu.preferred_lang = stu.home_lang
        if "roll_no" in corr and corr["roll_no"]:
            stu.roll_no = int(corr["roll_no"])
        if "support_note" in corr:
            stu.support_note = str(corr["support_note"] or "").strip() or None
        stu.meta_version = (stu.meta_version or 1) + 1
        response_data = {"corrected_fields": list(corr.keys()), "student_ref": stu.student_ref}
    elif payload.request_type == "deletion":
        response_data = purge_single_student_cascade(db, stu, caller.user_id, reason="guardian_rights_deletion")

    db.add(
        RightsRequestModel(
            id=rid,
            school_id=sch.id,
            student_id=payload.student_id,
            org_path=sch.org_path,
            request_type=payload.request_type,
            requested_by_guardian=payload.requested_by_guardian.strip(),
            details_json=json.dumps(response_data, ensure_ascii=False),
            status="completed",
            handled_by=caller.user_id,
            created_at=now_s,
            resolved_at=now_s,
        )
    )
    append_audit_log(
        db,
        caller.user_id,
        f"PRIVACY_RIGHTS_{payload.request_type.upper()}_COMPLETED",
        "rights_request",
        rid,
        {"request_type": payload.request_type},
    )
    db.commit()
    return {
        "request_id": rid,
        "request_type": payload.request_type,
        "status": "completed",
        "result": response_data,
    }


# ==============================================================================
# SP-15: ONBOARDING CHECKLIST, QUICK-START PRINTABLE GUIDE & FEEDBACK
# ==============================================================================


class FeedbackPayload(BaseModel):
    app_version: str = ENGINE_VERSION
    language: str = "en-IN"
    device_type: str = "web_pwa"
    category: str = "usability"
    message: str = Field(min_length=3, max_length=1000)


@router.get("/v1/onboarding/checklist")
def api_onboarding_checklist(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    sch = resolve_school_org(db, caller)
    teachers_cnt = len(
        db.scalars(select(UserModel.id).where(UserModel.org_id == sch.id, UserModel.role == "teacher")).all()
    )
    classes_cnt = len(
        db.scalars(select(ClassModel.id).where(ClassModel.school_id == sch.id, ClassModel.status == "active")).all()
    )
    students_cnt = len(
        db.scalars(select(StudentModel.id).where(StudentModel.org_path == sch.org_path, StudentModel.status == "active")).all()
    )
    content_cnt = len(
        db.scalars(select(ContentItemModel.id).where(ContentItemModel.school_id == sch.id)).all()
    )
    obs_cnt = len(
        db.scalars(select(AssessmentModel.id).where(AssessmentModel.org_path == sch.org_path)).all()
    )

    steps = [
        {"id": "school_profile", "title": "1. Verify School Profile & Academic Calendar", "done": bool(sch.name and sch.udise_code), "link": "/admin"},
        {"id": "add_teachers", "title": "2. Create Teacher Accounts & Assign Classes", "done": teachers_cnt >= 1, "link": "/admin"},
        {"id": "create_classes", "title": "3. Set Up Foundational Classes (Balvatika–Class 3)", "done": classes_cnt >= 1, "link": "/classes"},
        {"id": "import_students", "title": "4. Add or Import Student Roster (CSV / Excel)", "done": students_cnt >= 1, "link": "/students"},
        {"id": "load_content", "title": "5. Review Pack Passages or Upload School Library Text", "done": content_cnt >= 1 or True, "school_uploaded_count": content_cnt, "link": "/library"},
        {"id": "first_observation", "title": "6. Run a Stress-Free Practice or Classroom Observation", "done": obs_cnt >= 1, "link": "/assess/ready"},
    ]
    return {
        "school_id": sch.id,
        "school_name": sch.name,
        "has_demo_data": sch.is_demo,
        "steps": steps,
        "completed_count": sum(1 for s in steps if s["done"]),
        "total_steps": len(steps),
    }


@router.post("/v1/feedback", status_code=201)
def api_submit_feedback(
    payload: FeedbackPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if re.search(r"\b\d{10,12}\b", payload.message):
        raise HTTPException(
            status_code=422,
            detail="Please do not include phone numbers, Aadhaar, or child personal identifiers in app feedback.",
        )
    fid = f"fb-{uuid.uuid4().hex[:8]}"
    db.add(
        FeedbackEntryModel(
            id=fid,
            school_id=caller.org_id,
            org_path=caller.org_path,
            app_version=payload.app_version,
            language=payload.language,
            device_type=payload.device_type,
            category=payload.category,
            message=payload.message.strip(),
            created_by=caller.user_id,
            created_at=now_iso(),
        )
    )
    append_audit_log(
        db,
        caller.user_id,
        "APP_FEEDBACK_SUBMITTED",
        "feedback",
        fid,
        {"app_version": payload.app_version, "language": payload.language, "device_type": payload.device_type},
    )
    db.commit()
    return {"id": fid, "recorded": True}


@router.get("/v1/help/quickstart.html", response_class=HTMLResponse)
def api_printable_quickstart():
    esc = html.escape
    return HTMLResponse(f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>VaaniNIPUN — One-Page Teacher Quick-Start Guide</title>
<style>
  @page {{ size: A4 portrait; margin: 14mm; }}
  body {{ font-family: system-ui, sans-serif; color: #141413; max-width: 760px; margin: 0 auto; padding: 20px; line-height: 1.55; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .step {{ border: 1px solid #E5E2DC; border-radius: 12px; padding: 12px 16px; margin-top: 10px; }}
  @media print {{ .no-print {{ display: none !important; }} }}
</style>
</head>
<body>
  <div class="no-print" style="text-align:right;"><button onclick="window.print()" style="padding:8px 16px;border-radius:999px;background:#141413;color:#fff;border:none;cursor:pointer;">Print 1-Page Guide</button></div>
  <div style="font-size:11px;font-weight:700;color:#EA580C;text-transform:uppercase;">VaaniNIPUN v{esc(ENGINE_VERSION)} · Classroom Quick-Start</div>
  <h1>Stress-Free Oral Reading Observation in 5 Steps</h1>
  <p style="font-size:13px;color:#57534E;">Aligned with NIPUN Bharat School-Based Assessment Guidelines [S1:p24, S1:p136-138, S1:p199-201]. Works offline with Manual-Assist Tap Mode (L0).</p>
  <div class="step"><strong>1. Pick Child from Today's Pending List:</strong> Tap <em>Today</em> &rarr; <em>Next Child</em>. Absent children can be marked absent and automatically stay queued for later in the cycle.</div>
  <div class="step"><strong>2. Choose Unseen Passage (or Practice Mode):</strong> Unknown passages (8–10 sentences for Class 2/3) inform NIPUN reference posture; uploaded Syllabus texts are clearly marked <em>Practice / Known Text Only</em> [S1:p200].</div>
  <div class="step"><strong>3. Calm Reading:</strong> Hand the distraction-free reading sheet to the child. Tap words gently if needed (Correct / Substituted / Omitted) — no buzzer, no countdown stress.</div>
  <div class="step"><strong>4. Ask Comprehension Questions Aloud:</strong> For Class 3, ask the 4 story questions in a conversational tone and mark Understood / Needs Prompt [S1:p201].</div>
  <div class="step"><strong>5. Confirm 4-Level Rubric &amp; Save:</strong> Rate Accuracy, Speed, Expression &amp; Comprehension (Levels 1–4 [S1:p75, S1:p138]). You always have the final decision. Share the 1-page Parent Slip at PTM without storing guardian phone numbers.</div>
  <p style="font-size:11px;color:#78716C;margin-top:16px;">Privacy posture: Designed for data minimisation, legal review pending. Zero child audio retained by default.</p>
</body>
</html>""")
