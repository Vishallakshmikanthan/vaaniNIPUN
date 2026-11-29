"""
SP-01 & SP-11: Authentication, Argon2id Account Lockout, JWT Lifecycle, Revocation,
Scoped Read-Only IT API Tokens, and Strict DB-Backed Caller & Class Assignment Resolution.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.db import (
    AcademicYearModel,
    ApiTokenModel,
    AssessmentModel,
    ClassModel,
    CycleModel,
    DEFAULT_EPHEMERAL_JWT_SECRET,
    LevelRecommendationModel,
    OrgModel,
    ReadingLevelModel,
    RevokedTokenModel,
    SessionLocal,
    StudentLevelStateModel,
    StudentModel,
    TeacherClassAssignmentModel,
    UserModel,
    get_app_mode,
    is_within_org_scope,
    now_iso,
)

DEFAULT_SCHOOL_ORG_PATH = "in_state.dist_01.blk_sevapuri.sch_01"
DEFAULT_BLOCK_ORG_PATH = "in_state.dist_01.blk_sevapuri"
ACCESS_TOKEN_TTL_MIN = 120
REFRESH_TOKEN_TTL_DAYS = 7


def get_jwt_secret() -> str:
    return os.getenv("JWT_SECRET", DEFAULT_EPHEMERAL_JWT_SECRET)


def validate_production_startup() -> None:
    """SP-01.5 & SP-13.5: Refuse to start in production mode with default or empty JWT_SECRET."""
    if get_app_mode() == "production":
        raw = os.getenv("JWT_SECRET", "").strip()
        if not raw or raw == DEFAULT_EPHEMERAL_JWT_SECRET or len(raw) < 16:
            raise RuntimeError(
                "Refusing to start in APP_MODE=production: JWT_SECRET must be explicitly set to a strong secret (>=16 chars) and cannot use the default dev value."
            )


class CallerContext(BaseModel):
    user_id: str = "usr-teacher-01"
    role: str = "teacher"
    org_id: str = "sch-bharatpur-01"
    org_path: str = DEFAULT_SCHOOL_ORG_PATH
    display_name: str = "Smt. Sunita Verma"
    is_authenticated: bool = False
    is_api_token: bool = False
    scopes: list[str] = Field(default_factory=list)
    must_change_password: bool = False


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def issue_token_pair(user: UserModel) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    access_exp = now + timedelta(minutes=ACCESS_TOKEN_TTL_MIN)
    refresh_exp = now + timedelta(days=REFRESH_TOKEN_TTL_DAYS)
    secret = get_jwt_secret()

    access_jti = secrets.token_hex(12)
    refresh_jti = secrets.token_hex(12)

    access_token = jwt.encode(
        {
            "sub": user.id,
            "typ": "access",
            "jti": access_jti,
            "iat": int(now.timestamp()),
            "exp": int(access_exp.timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    refresh_token = jwt.encode(
        {
            "sub": user.id,
            "typ": "refresh",
            "jti": refresh_jti,
            "iat": int(now.timestamp()),
            "exp": int(refresh_exp.timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_TTL_MIN * 60,
    }


def get_caller(
    request: Request,
    authorization: str | None = Header(default=None),
    x_vaani_role: str | None = Header(default=None),
    x_vaani_org_path: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> CallerContext:
    app_mode = get_app_mode()

    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()

        # 1. Scoped read-only IT API token (SP-11)
        if token.startswith("vaani_ro_"):
            thash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            api_tok = db.scalar(
                select(ApiTokenModel).where(
                    ApiTokenModel.token_hash == thash,
                    ApiTokenModel.revoked_at.is_(None),
                )
            )
            if not api_tok:
                raise HTTPException(status_code=401, detail="Invalid or revoked API token")
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                raise HTTPException(status_code=403, detail="Read-only API token cannot perform write operations")
            return CallerContext(
                user_id=f"apitok:{api_tok.id}",
                role="head_teacher",
                org_id=api_tok.school_id,
                org_path=api_tok.org_path,
                display_name=f"API Token ({api_tok.name})",
                is_authenticated=True,
                is_api_token=True,
                scopes=json.loads(api_tok.scopes_json or "[]"),
            )

        # 2. Standard JWT session token (SP-01.4: load role & org_path strictly from DB user record)
        try:
            payload = jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

        if payload.get("typ", "access") != "access":
            raise HTTPException(status_code=401, detail="Refresh token cannot be used as an access token")

        jti = payload.get("jti")
        if jti and db.get(RevokedTokenModel, jti):
            raise HTTPException(status_code=401, detail="Session token has been logged out")

        sub = str(payload.get("sub", ""))
        user = db.get(UserModel, sub)
        if user:
            if user.status != "active":
                raise HTTPException(status_code=403, detail="User account is inactive")
            allowed_pw_paths = {"/v1/auth/change-password", "/v1/auth/logout", "/v1/auth/status"}
            if user.must_change_password and request.url.path not in allowed_pw_paths:
                raise HTTPException(
                    status_code=403,
                    detail="Password change required at first login before accessing school resources",
                )
            return CallerContext(
                user_id=user.id,
                role=user.role,
                org_id=user.org_id,
                org_path=user.org_path,
                display_name=user.display_name,
                is_authenticated=True,
                must_change_password=user.must_change_password,
            )

        # Ephemeral OTP demo user allowed ONLY in demo mode
        if app_mode == "demo" and payload.get("role") and payload.get("org_path"):
            return CallerContext(
                user_id=sub,
                role=str(payload["role"]),
                org_id="sch-bharatpur-01",
                org_path=str(payload["org_path"]),
                display_name="Demo OTP Session",
                is_authenticated=True,
            )
        raise HTTPException(status_code=401, detail="User account not found")

    # 3. Unauthenticated request handling
    if app_mode == "production":
        raise HTTPException(status_code=401, detail="Authentication required in production mode")

    # Demo mode zero-key fallback: resolve from seeded DB user records
    demo_role = x_vaani_role or "teacher"
    demo_uid = (
        "usr-hm-01"
        if demo_role == "head_teacher"
        else ("usr-brp-01" if demo_role in ("crp_brp", "diet_analyst", "state_admin") else "usr-teacher-01")
    )
    db_user = db.get(UserModel, demo_uid)
    if db_user and not x_vaani_org_path:
        return CallerContext(
            user_id=db_user.id,
            role=db_user.role,
            org_id=db_user.org_id,
            org_path=db_user.org_path,
            display_name=db_user.display_name,
            is_authenticated=False,
        )

    default_path = (
        DEFAULT_BLOCK_ORG_PATH
        if demo_role in ("crp_brp", "diet_analyst", "state_admin")
        else DEFAULT_SCHOOL_ORG_PATH
    )
    return CallerContext(
        user_id=demo_uid,
        role=demo_role,
        org_id="blk-01" if demo_role in ("crp_brp", "diet_analyst", "state_admin") else "sch-bharatpur-01",
        org_path=x_vaani_org_path or default_path,
        display_name="Demo Classroom User",
        is_authenticated=False,
    )


def require_head_teacher(caller: CallerContext) -> None:
    if caller.is_api_token or caller.role not in ("head_teacher", "state_admin"):
        raise HTTPException(status_code=403, detail="This action is restricted to the school Head Teacher")


def get_teacher_assigned_class_ids(db: Session, user_id: str) -> set[str]:
    rows = db.scalars(
        select(TeacherClassAssignmentModel.class_id).where(TeacherClassAssignmentModel.user_id == user_id)
    ).all()
    return set(rows)


def can_caller_access_class(
    db: Session,
    caller: CallerContext,
    cls: ClassModel,
    include_archived_for_admin: bool = True,
) -> bool:
    if not is_within_org_scope(cls.org_path, caller.org_path):
        return False
    if cls.status == "archived":
        if caller.role == "teacher" or not include_archived_for_admin:
            return False
    if caller.role in ("head_teacher", "crp_brp", "diet_analyst", "state_admin"):
        return True
    if caller.role == "teacher":
        assigned = get_teacher_assigned_class_ids(db, caller.user_id)
        if assigned or caller.is_authenticated or get_app_mode() == "production":
            return cls.id in assigned
        return True
    return False


def is_direct_teacher_of_class(db: Session, caller: CallerContext, cls: ClassModel) -> bool:
    """SP-09 rule: Named support lists are visible ONLY to the child's own assigned teacher."""
    if not is_within_org_scope(cls.org_path, caller.org_path):
        return False
    assigned = get_teacher_assigned_class_ids(db, caller.user_id)
    if cls.id in assigned:
        return True
    if caller.role == "teacher" and not assigned and not caller.is_authenticated and get_app_mode() == "demo":
        return True
    return False


def resolve_school_org(db: Session, caller: CallerContext) -> OrgModel:
    org = db.get(OrgModel, caller.org_id)
    if org and org.type == "school":
        return org
    sch = db.scalar(
        select(OrgModel).where(OrgModel.type == "school", OrgModel.org_path == caller.org_path)
    )
    if sch:
        return sch
    all_schools = db.scalars(select(OrgModel).where(OrgModel.type == "school")).all()
    for s in all_schools:
        if is_within_org_scope(s.org_path, caller.org_path):
            return s
    raise HTTPException(status_code=404, detail="School organisation not found in caller scope")


def resolve_active_cycle(db: Session, school_id: str) -> CycleModel | None:
    today = datetime.now(timezone.utc).date().isoformat()
    cycles = db.scalars(
        select(CycleModel)
        .where(CycleModel.school_id == school_id)
        .order_by(CycleModel.start_date.asc())
    ).all()
    if not cycles:
        return None
    for c in cycles:
        if c.start_date <= today <= c.end_date:
            return c
    active_ay = db.scalar(
        select(AcademicYearModel).where(
            AcademicYearModel.school_id == school_id,
            AcademicYearModel.status == "active",
        )
    )
    if active_ay:
        ay_cycles = [c for c in cycles if c.academic_year_id == active_ay.id]
        if ay_cycles:
            return ay_cycles[0]
    return cycles[0]


def stage_level_id_for_grade_and_tier(grade: int, tier: int = 1) -> tuple[str, str]:
    if grade <= 0:
        return "lvl-bal-t1", "letter_sound_word_checklist"
    if grade == 1:
        return (f"lvl-c1-t{min(2, max(1, tier))}", "sentence_reading")
    if grade == 2:
        return (f"lvl-c2-t{min(2, max(1, tier))}", "orf_band")
    if grade == 3:
        return (f"lvl-c3-t{min(2, max(1, tier))}", "orf_min_plus_comprehension")
    return "lvl-catchup-t1", "observation_only"


def evaluate_student_ladder_and_recommendations(
    db: Session,
    student: StudentModel,
) -> tuple[StudentLevelStateModel, list[LevelRecommendationModel]]:
    """
    SP-06: Compute current reading level state & evaluate next-level / support-plan suggestion rules.
    Design assumption (documented in ASSUMPTIONS.md):
      - 2 consecutive teacher-rated Level III/IV observations at current tier -> suggest next tier
      - Teacher-rated Level I observation -> suggest a support plan
      - Every recommendation stores assessment_ids evidence; teacher always decides.
    """
    state_row = db.scalar(
        select(StudentLevelStateModel).where(StudentLevelStateModel.student_id == student.id)
    )
    default_lvl_id, default_stage = stage_level_id_for_grade_and_tier(student.grade, 1)

    history = db.scalars(
        select(AssessmentModel)
        .where(
            AssessmentModel.student_id == student.id,
            AssessmentModel.content_kind == "unknown_text",
        )
        .order_by(AssessmentModel.created_at.asc())
    ).all()

    evidence_ids = [h.id for h in history[-4:]]
    if not state_row:
        state_row = StudentLevelStateModel(
            id=f"sls-{student.id}",
            student_id=student.id,
            org_path=student.org_path,
            lang=student.preferred_lang,
            level_id=default_lvl_id,
            stage_mode=default_stage,
            tier=1,
            since=now_iso(),
            evidence_ids_json=json.dumps(evidence_ids),
        )
        db.add(state_row)
        db.flush()
    else:
        state_row.evidence_ids_json = json.dumps(evidence_ids)

    rated_hist = [h for h in history if h.sba_level in ("level_1", "level_2", "level_3", "level_4")]
    existing_recs = db.scalars(
        select(LevelRecommendationModel)
        .where(LevelRecommendationModel.student_id == student.id)
        .order_by(LevelRecommendationModel.created_at.desc())
    ).all()
    existing_ev_sets = {r.evidence_json for r in existing_recs}

    # Check Level I support plan trigger
    if rated_hist and rated_hist[-1].sba_level == "level_1":
        ev_payload = json.dumps([{"assessment_id": rated_hist[-1].id, "sba_level": "level_1", "wcpm": rated_hist[-1].wcpm}])
        if ev_payload not in existing_ev_sets:
            rec = LevelRecommendationModel(
                id=f"rec-{secrets.token_hex(5)}",
                student_id=student.id,
                org_path=student.org_path,
                from_level=state_row.level_id,
                to_level=state_row.level_id,
                rec_type="support_plan",
                reason="Child was rated Level I (needs a lot of support) on the latest observation [S1:p137]; consider creating a 2-week joyful support plan (design assumption).",
                evidence_json=ev_payload,
                status="pending",
                created_at=now_iso(),
            )
            db.add(rec)
            db.flush()
            existing_recs.insert(0, rec)

    # Check 2 consecutive Level III/IV advance-tier trigger
    if len(rated_hist) >= 2 and all(x.sba_level in ("level_3", "level_4") for x in rated_hist[-2:]):
        curr_lvl = db.get(ReadingLevelModel, state_row.level_id)
        next_ord = (curr_lvl.ordinal + 1) if curr_lvl else 2
        next_lvl = db.scalar(select(ReadingLevelModel).where(ReadingLevelModel.ordinal == next_ord))
        if next_lvl and next_lvl.id != state_row.level_id:
            last_two = rated_hist[-2:]
            ev_payload = json.dumps([
                {"assessment_id": a.id, "sba_level": a.sba_level, "wcpm": a.wcpm}
                for a in last_two
            ])
            if ev_payload not in existing_ev_sets:
                rec = LevelRecommendationModel(
                    id=f"rec-{secrets.token_hex(5)}",
                    student_id=student.id,
                    org_path=student.org_path,
                    from_level=state_row.level_id,
                    to_level=next_lvl.id,
                    rec_type="advance_tier",
                    reason=f"Two consecutive observations at Level III/IV ({last_two[0].sba_level}, {last_two[1].sba_level}); suggest trying {next_lvl.descriptor} (design assumption — teacher decides [S1:p136]).",
                    evidence_json=ev_payload,
                    status="pending",
                    created_at=now_iso(),
                )
                db.add(rec)
                db.flush()
                existing_recs.insert(0, rec)

    return state_row, existing_recs
