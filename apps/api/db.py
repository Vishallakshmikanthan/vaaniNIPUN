"""
VaaniNIPUN School Platform Database Models & Security Helpers (v2.4.0 — SP-01..SP-15).
- Full tenant `org_path` row-level isolation across every table
- Argon2id password hashing + failed-login lockout + revocable tokens (SP-01)
- Academic years & 3-cycle HPC calendar [S1:p250] (SP-02)
- School-owned classes, undoable year rollover & removable `is_demo` data (SP-03)
- Fernet-encrypted optional PEN, duplicate lookup hash, student transfers & import jobs (SP-04, SP-11)
- School content library (`known_text` syllabus vs `unknown_text` passages [S1:p200, S1:p201]) (SP-05)
- Reading ladder, teacher-confirmed next-level recommendations & support plans (SP-06)
- Four-dimension, four-level NIPUN SBA rubrics with versioning [S1:p75, S1:p137-p138] (SP-07)
- Cycle coverage & absent queue (SP-08), Parent reports without phone storage (SP-10),
  Rights requests & feedback ledger (SP-14, SP-15), SHA-256 hash-chained audit trail.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Boolean, Float, Integer, String, Text, create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from vaani_engine import load_pack, score_assessment
from vaani_engine.contracts import (
    BalvatikaChecklist,
    ComprehensionResponseItem,
    ComprehensionResult,
    RecognizedWordInput,
    SpeechSegment,
    TeacherObservationNotes,
)

DEFAULT_EPHEMERAL_JWT_SECRET = "vaaninipun-local-dev-ephemeral-secret-change-in-prod"


def get_app_mode() -> str:
    mode = os.getenv("APP_MODE", "").strip().lower()
    if mode in ("demo", "production"):
        return mode
    if os.getenv("DEMO_MODE", "").strip().lower() in ("false", "0", "no"):
        return "production"
    return "demo"


def _resolve_db_url() -> str:
    raw = os.getenv("DATABASE_URL", "")
    if raw:
        if raw.startswith("sqlite:////data/") and os.name == "nt":
            local_data = Path(__file__).resolve().parents[2] / "data"
            local_data.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{(local_data / 'app.db').as_posix()}"
        if raw.startswith("postgresql://"):
            try:
                import psycopg  # noqa: F401
            except ImportError:
                try:
                    import psycopg2  # noqa: F401
                    return raw.replace("postgresql://", "postgresql+psycopg2://", 1)
                except ImportError:
                    pass
        return raw
    local_data = Path(__file__).resolve().parents[2] / "data"
    local_data.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(local_data / 'vaaninipun_v2.db').as_posix()}"


DATABASE_URL = _resolve_db_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

_PASSWORD_HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=2)


def hash_password(plain_password: str) -> str:
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def _derive_fernet() -> Fernet:
    raw_key = os.getenv("VAANI_DATA_KEY") or os.getenv("JWT_SECRET") or DEFAULT_EPHEMERAL_JWT_SECRET
    digest = hashlib.sha256(f"vaaninipun-pen-v1:{raw_key}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_pen(pen_plain: str | None) -> str | None:
    if not pen_plain or not pen_plain.strip():
        return None
    clean = pen_plain.strip()
    return _derive_fernet().encrypt(clean.encode("utf-8")).decode("ascii")


def decrypt_pen(pen_enc: str | None) -> str | None:
    if not pen_enc:
        return None
    try:
        return _derive_fernet().decrypt(pen_enc.encode("ascii")).decode("utf-8")
    except (InvalidToken, Exception):
        return None


def hash_pen_lookup(school_id: str, pen_plain: str | None) -> str | None:
    if not pen_plain or not pen_plain.strip():
        return None
    secret = (os.getenv("VAANI_DATA_KEY") or os.getenv("JWT_SECRET") or DEFAULT_EPHEMERAL_JWT_SECRET).encode("utf-8")
    msg = f"{school_id}:{pen_plain.strip().upper()}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


class Base(DeclarativeBase):
    pass


# ---------------- CORE TENANT, IDENTITY & CALENDAR MODELS (SP-01, SP-02) ----------------


class OrgModel(Base):
    __tablename__ = "orgs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)
    parent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    udise_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    state_code: Mapped[str] = mapped_column(String(32), default="NATIONAL_REFERENCE")
    medium_langs_json: Mapped[str] = mapped_column(Text, default='["hi-IN", "en-IN"]')
    settings_json: Mapped[str] = mapped_column(Text, default="{}")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class UserModel(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    role: Mapped[str] = mapped_column(String(32))
    username: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[str | None] = mapped_column(String(40), nullable=True)
    language: Mapped[str] = mapped_column(String(16), default="en-IN")
    last_login_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    phone_hash: Mapped[str] = mapped_column(String(128), default="")
    display_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24), default="active")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class RevokedTokenModel(Base):
    __tablename__ = "revoked_tokens"
    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    revoked_at: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[str] = mapped_column(String(40))


class ApiTokenModel(Base):
    """Scoped, revocable read-only API token for school IT exports (SP-11)."""
    __tablename__ = "api_tokens"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    name: Mapped[str] = mapped_column(String(120))
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    scopes_json: Mapped[str] = mapped_column(Text, default='["read:exports"]')
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class TeacherClassAssignmentModel(Base):
    __tablename__ = "teacher_class_assignments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    role: Mapped[str] = mapped_column(String(32), default="class_teacher")
    created_at: Mapped[str] = mapped_column(String(40))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class AcademicYearModel(Base):
    __tablename__ = "academic_years"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    label: Mapped[str] = mapped_column(String(32))
    start_date: Mapped[str] = mapped_column(String(16))
    end_date: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(24), default="active")  # active | planned | closed
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class CycleModel(Base):
    """Observation cycles defaulting to 3/year matching HPC cadence [S1:p250] (SP-02)."""
    __tablename__ = "cycles"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    academic_year_id: Mapped[str] = mapped_column(String(64), index=True)
    label: Mapped[str] = mapped_column(String(64))
    start_date: Mapped[str] = mapped_column(String(16))
    end_date: Mapped[str] = mapped_column(String(16))
    kind: Mapped[str] = mapped_column(String(24), default="baseline")  # baseline | midline | endline | custom
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


# ---------------- CLASSES, ROLLOVER, STUDENTS & IMPORTS (SP-03, SP-04, SP-11) ----------------


class ClassModel(Base):
    __tablename__ = "classes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    grade: Mapped[int] = mapped_column(Integer)
    section: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(120), default="")
    is_multigrade: Mapped[bool] = mapped_column(Boolean, default=False)
    academic_year: Mapped[str] = mapped_column(String(16), default="2026-27")
    academic_year_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    medium_lang: Mapped[str] = mapped_column(String(16), default="hi-IN")
    rubric_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="active")  # active | archived
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class RolloverBatchModel(Base):
    """Transactional year rollover snapshot with 24-hour undo token (SP-03)."""
    __tablename__ = "rollover_batches"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    from_year_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    to_year_id: Mapped[str] = mapped_column(String(64))
    snapshot_json: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[str] = mapped_column(String(40))
    undone_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class StudentModel(Base):
    __tablename__ = "students"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    grade: Mapped[int] = mapped_column(Integer, default=3)  # 0=Balvatika, 1..5
    roll_no: Mapped[int] = mapped_column(Integer)
    student_ref: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_lang: Mapped[str] = mapped_column(String(16), default="hi-IN")
    home_lang: Mapped[str] = mapped_column(String(16), default="hi-IN")
    status: Mapped[str] = mapped_column(String(24), default="active")  # active | transferred | archived
    pen_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    pen_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    support_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    joined_on: Mapped[str | None] = mapped_column(String(16), nullable=True)
    left_on: Mapped[str | None] = mapped_column(String(16), nullable=True)
    meta_version: Mapped[int] = mapped_column(Integer, default=1)
    active_consent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class ImportJobModel(Base):
    __tablename__ = "import_jobs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(32), default="roster")  # roster | oneroster
    format: Mapped[str] = mapped_column(String(16), default="csv")
    status: Mapped[str] = mapped_column(String(24), default="preview")  # preview | committed | failed
    summary_json: Mapped[str] = mapped_column(Text, default="{}")
    rows_json: Mapped[str] = mapped_column(Text, default="[]")
    errors_json: Mapped[str] = mapped_column(Text, default="[]")
    duplicates_json: Mapped[str] = mapped_column(Text, default="[]")
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))


# ---------------- CONTENT LIBRARY, LADDER & RUBRICS (SP-05, SP-06, SP-07) ----------------


class ContentSourceModel(Base):
    __tablename__ = "content_sources"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # curriculum | assessment_bank
    title: Mapped[str] = mapped_column(String(200))
    filename: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rights_attested: Mapped[bool] = mapped_column(Boolean, default=False)
    uploaded_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class ContentItemModel(Base):
    __tablename__ = "content_items"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(String(64), index=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    lang: Mapped[str] = mapped_column(String(16), index=True)
    script: Mapped[str] = mapped_column(String(32), default="Deva")
    lang_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    grade_min: Mapped[int] = mapped_column(Integer, default=2)
    grade_max: Mapped[int] = mapped_column(Integer, default=3)
    kind: Mapped[str] = mapped_column(String(24), index=True)  # known_text | unknown_text
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    sentences_json: Mapped[str] = mapped_column(Text, default="[]")
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    questions_json: Mapped[str] = mapped_column(Text, default="[]")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    ecl_codes_json: Mapped[str] = mapped_column(Text, default="[]")
    review_status: Mapped[str] = mapped_column(String(32), default="draft")  # draft | teacher_reviewed | educator_signed_off
    visibility: Mapped[str] = mapped_column(String(24), default="school")  # school | class
    class_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    supersedes_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class ReadingLevelModel(Base):
    __tablename__ = "reading_levels"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True, default="in_state")
    lang: Mapped[str] = mapped_column(String(16), default="*")
    stage_mode: Mapped[str] = mapped_column(String(40))
    grade: Mapped[int] = mapped_column(Integer)
    tier: Mapped[int] = mapped_column(Integer, default=1)
    ordinal: Mapped[int] = mapped_column(Integer)
    descriptor: Mapped[str] = mapped_column(String(255))
    rule_json: Mapped[str] = mapped_column(Text, default="{}")
    source_refs_json: Mapped[str] = mapped_column(Text, default="[]")


class StudentLevelStateModel(Base):
    __tablename__ = "student_level_state"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    lang: Mapped[str] = mapped_column(String(16))
    level_id: Mapped[str] = mapped_column(String(64))
    stage_mode: Mapped[str] = mapped_column(String(40))
    tier: Mapped[int] = mapped_column(Integer, default=1)
    since: Mapped[str] = mapped_column(String(40))
    evidence_ids_json: Mapped[str] = mapped_column(Text, default="[]")


class LevelRecommendationModel(Base):
    __tablename__ = "level_recommendations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    from_level: Mapped[str] = mapped_column(String(64))
    to_level: Mapped[str] = mapped_column(String(64))
    rec_type: Mapped[str] = mapped_column(String(32), default="advance_tier")  # advance_tier | support_plan
    reason: Mapped[str] = mapped_column(Text)
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | accepted | declined
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decided_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))


class SupportPlanModel(Base):
    __tablename__ = "support_plans"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    focus: Mapped[str] = mapped_column(String(200))
    activities_json: Mapped[str] = mapped_column(Text, default="[]")
    review_date: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(24), default="active")  # active | completed | archived
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))


class RubricModel(Base):
    __tablename__ = "rubrics"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    name: Mapped[str] = mapped_column(String(160))
    version: Mapped[int] = mapped_column(Integer, default=1)
    dimensions_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="active")  # system | active | superseded
    parent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))


class ClassRubricAssignmentModel(Base):
    __tablename__ = "class_rubric_assignments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    rubric_id: Mapped[str] = mapped_column(String(64))
    rubric_version: Mapped[int] = mapped_column(Integer, default=1)
    from_cycle: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assigned_by: Mapped[str] = mapped_column(String(64))
    assigned_at: Mapped[str] = mapped_column(String(40))


class RubricRatingModel(Base):
    __tablename__ = "rubric_ratings"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    assessment_id: Mapped[str] = mapped_column(String(64), index=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    rubric_id: Mapped[str] = mapped_column(String(64))
    rubric_version: Mapped[int] = mapped_column(Integer, default=1)
    ratings_json: Mapped[str] = mapped_column(Text)
    suggestions_json: Mapped[str] = mapped_column(Text, default="{}")
    rated_by: Mapped[str] = mapped_column(String(64))
    rated_at: Mapped[str] = mapped_column(String(40))
    source: Mapped[str] = mapped_column(String(32), default="teacher_confirmed")


# ---------------- COVERAGE, NOTES, CONSENT, GUARDIAN REPORTS & PRIVACY (SP-08..SP-15) ----------------


class CycleStudentStatusModel(Base):
    __tablename__ = "cycle_student_statuses"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    cycle_id: Mapped[str] = mapped_column(String(64), index=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | absent | observed
    marked_absent_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40))


class AnecdotalNoteModel(Base):
    __tablename__ = "anecdotal_notes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    text: Mapped[str] = mapped_column(Text)
    tag: Mapped[str] = mapped_column(String(40), default="reading_habit")
    by_user: Mapped[str] = mapped_column(String(64))
    ts: Mapped[str] = mapped_column(String(40))


class ConsentModel(Base):
    __tablename__ = "consents"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    guardian_type: Mapped[str] = mapped_column(String(32))
    scopes_json: Mapped[str] = mapped_column(Text)
    notice_lang: Mapped[str] = mapped_column(String(16))
    notice_version: Mapped[str] = mapped_column(String(32), default="ndear-minimization-v2")
    informed_via: Mapped[str] = mapped_column(String(40), default="ptm_in_person")
    informed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    granted_at: Mapped[str] = mapped_column(String(40))
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class GuardianReportModel(Base):
    """Parent report generated per cycle — NEVER stores guardian phone numbers (SP-10)."""
    __tablename__ = "guardian_reports"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    cycle_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    language: Mapped[str] = mapped_column(String(16))
    report_json: Mapped[str] = mapped_column(Text)
    generated_at: Mapped[str] = mapped_column(String(40))
    shared_via: Mapped[str | None] = mapped_column(String(24), nullable=True)
    shared_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class RightsRequestModel(Base):
    """Data rights ledger: access, correction, deletion (SP-14)."""
    __tablename__ = "rights_requests"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    request_type: Mapped[str] = mapped_column(String(24))  # access | correction | deletion
    requested_by_guardian: Mapped[str] = mapped_column(String(120))
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(24), default="completed")
    handled_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    resolved_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class FeedbackEntryModel(Base):
    """Teacher feedback log recording app version, language & device type — zero child data (SP-15)."""
    __tablename__ = "feedback_entries"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    app_version: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(16))
    device_type: Mapped[str] = mapped_column(String(40))
    category: Mapped[str] = mapped_column(String(40), default="usability")
    message: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))


class StateBenchmarkOverrideModel(Base):
    """State SCERT benchmark override register with mandatory circular citation & approver [S1:p188,p199]."""
    __tablename__ = "state_benchmark_overrides"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    state_code: Mapped[str] = mapped_column(String(32), index=True)
    lang: Mapped[str] = mapped_column(String(16), index=True)
    grade: Mapped[int] = mapped_column(Integer, index=True)
    stage_mode: Mapped[str] = mapped_column(String(40))
    wcpm_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    wcpm_band_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    comprehension_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    circular_ref: Mapped[str] = mapped_column(String(160))
    effective_date: Mapped[str] = mapped_column(String(32))
    approved_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[str] = mapped_column(String(40))


class AssessmentModel(Base):
    __tablename__ = "assessments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    passage_id: Mapped[str] = mapped_column(String(64))
    cycle_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    cycle_label: Mapped[str] = mapped_column(String(32), default="Term 1 (Baseline)")
    content_kind: Mapped[str] = mapped_column(String(24), default="unknown_text")
    lang: Mapped[str] = mapped_column(String(16), index=True)
    grade: Mapped[int] = mapped_column(Integer)
    stage_mode: Mapped[str] = mapped_column(String(40), default="orf_min_plus_comprehension")
    mode: Mapped[str] = mapped_column(String(24))
    wcpm: Mapped[float] = mapped_column(Float)
    aksharas_per_min: Mapped[float] = mapped_column(Float)
    accuracy_pct: Mapped[float] = mapped_column(Float)
    cadence: Mapped[str] = mapped_column(String(24))
    benchmark_status: Mapped[str] = mapped_column(String(40))
    comprehension_asked: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comprehension_correct: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sba_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    uncertain_count: Mapped[int] = mapped_column(Integer, default=0)
    override_count: Mapped[int] = mapped_column(Integer, default=0)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    result_json: Mapped[str] = mapped_column(Text)
    engine_ver: Mapped[str] = mapped_column(String(24))
    pack_ver: Mapped[str] = mapped_column(String(32))
    benchmark_ver: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40), index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class AssessmentEventModel(Base):
    __tablename__ = "assessment_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    assessment_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    event_type: Mapped[str] = mapped_column(String(40))
    payload_json: Mapped[str] = mapped_column(Text)
    actor_id: Mapped[str] = mapped_column(String(64))
    client_ts: Mapped[str] = mapped_column(String(40))
    server_ts: Mapped[str] = mapped_column(String(40))


class AuditLogModel(Base):
    __tablename__ = "audit_log"
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_id: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64), index=True)
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[str] = mapped_column(String(64))
    diff_json: Mapped[str] = mapped_column(Text)
    prev_hash: Mapped[str] = mapped_column(String(64))
    row_hash: Mapped[str] = mapped_column(String(64))
    ts: Mapped[str] = mapped_column(String(40))


# ---------------- SYSTEM RUBRIC & READING LADDER REFERENCE DATA ----------------

SYSTEM_RUBRIC_ID = "rub-system-nipun-v1"

SYSTEM_RUBRIC_DIMENSIONS: dict[str, Any] = {
    "source_refs": [
        {"source": "S1", "pdf_page": 75, "note": "Four fluency dimensions"},
        {"source": "S1", "pdf_page": 137, "note": "Four-level SBA continuum"},
        {"source": "S1", "pdf_page": 138, "note": "Level descriptors"},
    ],
    "dimensions": [
        {
            "key": "accuracy",
            "label": {"en-IN": "Accuracy (Decoding)", "hi-IN": "शुद्धता (डिकोडिंग)"},
            "system_suggestion_allowed": False,
            "levels": {
                "1": {
                    "label_en": "Needs a lot of support",
                    "en-IN": "Decodes single aksharas with frequent teacher prompting [S1:p75, S1:p138].",
                    "hi-IN": "शिक्षक की निरंतर सहायता से एक-एक अक्षर जोड़कर पढ़ने का प्रयास करता/करती है [S1:p75, S1:p138]।",
                },
                "2": {
                    "label_en": "Can do with support",
                    "en-IN": "Reads familiar words with occasional matra or conjunct support [S1:p138].",
                    "hi-IN": "मात्रा या संयुक्त अक्षरों में थोड़ी सहायता के साथ परिचित शब्द पढ़ लेता/लेती है [S1:p138]।",
                },
                "3": {
                    "label_en": "Age-appropriate",
                    "en-IN": "Reads age-appropriate words accurately and self-corrects slips [S1:p73, S1:p138].",
                    "hi-IN": "आयु-उपयुक्त शब्दों को सही उच्चारण के साथ पढ़ता/पढ़ती है और स्वयं सुधार करता/करती है [S1:p73, S1:p138]।",
                },
                "4": {
                    "label_en": "More than expected",
                    "en-IN": "Decodes unfamiliar multisyllabic and conjunct words effortlessly and supports peers [S1:p137, S1:p138].",
                    "hi-IN": "अपरिचित एवं संयुक्त अक्षरों वाले शब्दों को सहजता से पढ़ता/पढ़ती है तथा साथियों की मदद करता/करती है [S1:p137, S1:p138]।",
                },
            },
        },
        {
            "key": "speed",
            "label": {"en-IN": "Speed (Automaticity)", "hi-IN": "गति (स्वचालित प्रवाह)"},
            "system_suggestion_allowed": True,
            "levels": {
                "1": {
                    "label_en": "Needs a lot of support",
                    "en-IN": "Reads letter-by-letter with long pauses; needs teacher support [S1:p75, S1:p138].",
                    "hi-IN": "लंबे विरामों के साथ अक्षर-दर-अक्षर पढ़ता/पढ़ती है; शिक्षक सहयोग आवश्यक [S1:p75, S1:p138]।",
                },
                "2": {
                    "label_en": "Can do with support",
                    "en-IN": "Approaching reference pace with occasional word-level pauses [S1:p138, S1:p200].",
                    "hi-IN": "संदर्भ गति के निकट पहुँच रहा/रही है, बीच-बीच में रुककर पढ़ता/पढ़ती है [S1:p138, S1:p200]।",
                },
                "3": {
                    "label_en": "Age-appropriate",
                    "en-IN": "Reads within the stage reference pace smoothly on her/his own [S1:p137, S1:p200, S1:p201].",
                    "hi-IN": "निर्धारित चरण की संदर्भ गति में स्वतंत्र रूप से सहज पठन करता/करती है [S1:p137, S1:p200, S1:p201]।",
                },
                "4": {
                    "label_en": "More than expected",
                    "en-IN": "Reads comfortably above stage reference pace while maintaining clarity [S1:p138, S1:p200].",
                    "hi-IN": "स्पष्टता बनाए रखते हुए अपेक्षा से अधिक सहज गति में पठन करता/करती है [S1:p138, S1:p200]।",
                },
            },
        },
        {
            "key": "expression",
            "label": {"en-IN": "Expression (Prosody)", "hi-IN": "हाव-भाव व लय (प्रोसोडी)"},
            "system_suggestion_allowed": False,
            "levels": {
                "1": {
                    "label_en": "Needs a lot of support",
                    "en-IN": "Monotone word-by-word reading without phrase grouping [S1:p75, S1:p138].",
                    "hi-IN": "बिना विराम-चिह्न ध्यान दिए एकसमान स्वर में शब्द-दर-शब्द पठन [S1:p75, S1:p138]।",
                },
                "2": {
                    "label_en": "Can do with support",
                    "en-IN": "Pauses at full stops/dandas when reminded by the teacher [S1:p138].",
                    "hi-IN": "शिक्षक के संकेत पर पूर्णविराम व वाक्य अंत में रुककर पढ़ता/पढ़ती है [S1:p138]।",
                },
                "3": {
                    "label_en": "Age-appropriate",
                    "en-IN": "Reads in meaningful phrases with natural intonation and pauses [S1:p75, S1:p275].",
                    "hi-IN": "सार्थक वाक्यांशों में उचित उतार-चढ़ाव और विराम के साथ पढ़ता/पढ़ती है [S1:p75, S1:p275]।",
                },
                "4": {
                    "label_en": "More than expected",
                    "en-IN": "Reads expressively with voice modulation suited to story meaning [S1:p138, S1:p275].",
                    "hi-IN": "कहानी के भाव के अनुसार स्वर-उतार-चढ़ाव के साथ प्रभावशाली पठन करता/करती है [S1:p138, S1:p275]।",
                },
            },
        },
        {
            "key": "comprehension",
            "label": {"en-IN": "Comprehension (Meaning)", "hi-IN": "समझ (अर्थग्रहण)"},
            "system_suggestion_allowed": True,
            "levels": {
                "1": {
                    "label_en": "Needs a lot of support",
                    "en-IN": "Needs picture cues and teacher retelling to recall basic story facts [S1:p73, S1:p138].",
                    "hi-IN": "कहानी की मुख्य बातें बताने के लिए चित्रों व शिक्षक के संकेतों की आवश्यकता होती है [S1:p73, S1:p138]।",
                },
                "2": {
                    "label_en": "Can do with support",
                    "en-IN": "Answers 1–2 literal questions with gentle teacher prompts [S1:p138, S1:p201].",
                    "hi-IN": "शिक्षक के हल्के संकेतों से 1–2 सीधे प्रश्नों के उत्तर देता/देती है [S1:p138, S1:p201]।",
                },
                "3": {
                    "label_en": "Age-appropriate",
                    "en-IN": "Answers at least 3 of 4 questions independently from unknown text [S1:p137, S1:p201].",
                    "hi-IN": "अपठित गद्यांश के 4 में से कम-से-कम 3 प्रश्नों के स्वतंत्र उत्तर देता/देती है [S1:p137, S1:p201]।",
                },
                "4": {
                    "label_en": "More than expected",
                    "en-IN": "Answers all literal and inference questions and connects story ideas in own words [S1:p138, S1:p275].",
                    "hi-IN": "तथ्यात्मक व अनुमान आधारित सभी प्रश्नों के उत्तर देकर अपने शब्दों में कहानी समझाता/समझाती है [S1:p138, S1:p275]।",
                },
            },
        },
    ],
}

DEFAULT_READING_LADDER: list[dict[str, Any]] = [
    {
        "id": "lvl-bal-t1",
        "stage_mode": "letter_sound_word_checklist",
        "grade": 0,
        "tier": 1,
        "ordinal": 1,
        "descriptor": "Balvatika Tier 1: Print awareness, letter-sound association & 2-3 akshara words [S1:p199]",
        "rule": {"max_conjunct_ratio": 0.05, "max_avg_sentence_words": 3},
        "source_refs": [{"source": "S1", "pdf_page": 199}],
    },
    {
        "id": "lvl-c1-t1",
        "stage_mode": "sentence_reading",
        "grade": 1,
        "tier": 1,
        "ordinal": 2,
        "descriptor": "Class 1 Tier 1: Simple 4-5 word unseen sentences without heavy conjuncts [S1:p200]",
        "rule": {"max_conjunct_ratio": 0.08, "max_avg_sentence_words": 5},
        "source_refs": [{"source": "S1", "pdf_page": 200}],
    },
    {
        "id": "lvl-c1-t2",
        "stage_mode": "sentence_reading",
        "grade": 1,
        "tier": 2,
        "ordinal": 3,
        "descriptor": "Class 1 Tier 2: Connected 4-6 word sentences with matras [S1:p200]",
        "rule": {"max_conjunct_ratio": 0.14, "max_avg_sentence_words": 6},
        "source_refs": [{"source": "S1", "pdf_page": 200}],
    },
    {
        "id": "lvl-c2-t1",
        "stage_mode": "orf_band",
        "grade": 2,
        "tier": 1,
        "ordinal": 4,
        "descriptor": "Class 2 Tier 1: 8-10 short sentences with simple everyday words [S1:p200]",
        "rule": {"sentence_min": 8, "sentence_max": 10, "max_conjunct_ratio": 0.12, "design_assumption": True},
        "source_refs": [{"source": "S1", "pdf_page": 200}],
    },
    {
        "id": "lvl-c2-t2",
        "stage_mode": "orf_band",
        "grade": 2,
        "tier": 2,
        "ordinal": 5,
        "descriptor": "Class 2 Tier 2: 8-10 sentences with moderate matras & conjunct blends [S1:p200]",
        "rule": {"sentence_min": 8, "sentence_max": 10, "max_conjunct_ratio": 0.22, "design_assumption": True},
        "source_refs": [{"source": "S1", "pdf_page": 200}],
    },
    {
        "id": "lvl-c3-t1",
        "stage_mode": "orf_min_plus_comprehension",
        "grade": 3,
        "tier": 1,
        "ordinal": 6,
        "descriptor": "Class 3 Tier 1: 8-10 sentence unseen story with 4 comprehension questions [S1:p201]",
        "rule": {"sentence_min": 8, "sentence_max": 10, "questions_min": 4, "max_conjunct_ratio": 0.16, "design_assumption": True},
        "source_refs": [{"source": "S1", "pdf_page": 201}],
    },
    {
        "id": "lvl-c3-t2",
        "stage_mode": "orf_min_plus_comprehension",
        "grade": 3,
        "tier": 2,
        "ordinal": 7,
        "descriptor": "Class 3 Tier 2: 8-10 sentence unseen text with richer vocabulary & inference [S1:p201]",
        "rule": {"sentence_min": 8, "sentence_max": 10, "questions_min": 4, "max_conjunct_ratio": 0.30, "design_assumption": True},
        "source_refs": [{"source": "S1", "pdf_page": 201}],
    },
    {
        "id": "lvl-catchup-t1",
        "stage_mode": "observation_only",
        "grade": 4,
        "tier": 1,
        "ordinal": 8,
        "descriptor": "Grades 4–5 Catch-Up Track: Supportive reading observation outside NIPUN Lakshya [S4:s7]",
        "rule": {"outside_nipun_lakshya": True},
        "source_refs": [{"source": "S4", "slide": 7}],
    },
]

DEFAULT_SUPPORT_ACTIVITIES: list[dict[str, str]] = [
    {"id": "act-akshara-clap", "title": "5-min Akshara & Matra Blackboard Clapping Blend [S1:p75]"},
    {"id": "act-echo-read", "title": "Teacher-Child Echo Reading of 3 Short Sentences [S1:p137]"},
    {"id": "act-peer-buddy", "title": "Joyful Peer-Buddy Partner Reading (Level III/IV + Level I/II) [S1:p137]"},
    {"id": "act-story-talk", "title": "Oral Picture-Walk & 'What Happened Next?' Story Talk [S1:p73]"},
    {"id": "act-word-wall", "title": "Classroom Print-Rich Sight-Word Wall Hunt [S1:p204]"},
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def apply_rls_scope(db: Session, org_path: str) -> None:
    if not IS_SQLITE:
        db.execute(text("SELECT set_config('app.current_org_path', :path, true)"), {"path": org_path})


def is_within_org_scope(row_org_path: str, caller_org_path: str) -> bool:
    if row_org_path == caller_org_path:
        return True
    return row_org_path.startswith(caller_org_path + ".")


def append_audit_log(
    db: Session,
    actor_id: str,
    action: str,
    target_type: str,
    target_id: str,
    diff: dict[str, Any],
) -> AuditLogModel:
    last_row = db.scalars(select(AuditLogModel).order_by(AuditLogModel.seq.desc()).limit(1)).first()
    prev_hash = last_row.row_hash if last_row else ("0" * 64)
    ts = now_iso()
    diff_str = json.dumps(diff, ensure_ascii=False, sort_keys=True)
    canonical = f"{prev_hash}|{actor_id}|{action}|{target_type}|{target_id}|{diff_str}|{ts}"
    row_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    entry = AuditLogModel(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        diff_json=diff_str,
        prev_hash=prev_hash,
        row_hash=row_hash,
        ts=ts,
    )
    db.add(entry)
    db.flush()
    return entry


def verify_audit_chain(db: Session) -> dict[str, Any]:
    rows = db.scalars(select(AuditLogModel).order_by(AuditLogModel.seq.asc())).all()
    expected_prev = "0" * 64
    for r in rows:
        if r.prev_hash != expected_prev:
            return {"valid": False, "checked_rows": len(rows), "broken_at_seq": r.seq}
        canonical = f"{r.prev_hash}|{r.actor_id}|{r.action}|{r.target_type}|{r.target_id}|{r.diff_json}|{r.ts}"
        recomputed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if recomputed != r.row_hash:
            return {"valid": False, "checked_rows": len(rows), "broken_at_seq": r.seq}
        expected_prev = r.row_hash
    return {
        "valid": True,
        "checked_rows": len(rows),
        "head_hash": expected_prev,
    }


def _upgrade_existing_columns_idempotent(target_engine=None) -> None:
    """Safely add any newly introduced SP-01..SP-15 columns to an existing v2 database without losing rows."""
    eng = target_engine or engine
    insp = inspect(eng)
    alter_specs: dict[str, list[tuple[str, str]]] = {
        "orgs": [
            ("state_code", "VARCHAR(32) DEFAULT 'NATIONAL_REFERENCE' NOT NULL"),
            ("medium_langs_json", "TEXT DEFAULT '[\"hi-IN\", \"en-IN\"]' NOT NULL"),
            ("settings_json", "TEXT DEFAULT '{}' NOT NULL"),
            ("is_demo", "BOOLEAN DEFAULT 0 NOT NULL"),
        ],
        "users": [
            ("username", "VARCHAR(80)"),
            ("password_hash", "VARCHAR(255)"),
            ("must_change_password", "BOOLEAN DEFAULT 0 NOT NULL"),
            ("failed_attempts", "INTEGER DEFAULT 0 NOT NULL"),
            ("locked_until", "VARCHAR(40)"),
            ("language", "VARCHAR(16) DEFAULT 'en-IN' NOT NULL"),
            ("last_login_at", "VARCHAR(40)"),
            ("is_demo", "BOOLEAN DEFAULT 0 NOT NULL"),
        ],
        "classes": [
            ("academic_year_id", "VARCHAR(64)"),
            ("medium_lang", "VARCHAR(16) DEFAULT 'hi-IN' NOT NULL"),
            ("rubric_id", "VARCHAR(64)"),
            ("status", "VARCHAR(24) DEFAULT 'active' NOT NULL"),
            ("is_demo", "BOOLEAN DEFAULT 0 NOT NULL"),
        ],
        "students": [
            ("home_lang", "VARCHAR(16) DEFAULT 'hi-IN' NOT NULL"),
            ("status", "VARCHAR(24) DEFAULT 'active' NOT NULL"),
            ("pen_enc", "TEXT"),
            ("pen_hash", "VARCHAR(64)"),
            ("support_note", "TEXT"),
            ("joined_on", "VARCHAR(16)"),
            ("left_on", "VARCHAR(16)"),
            ("meta_version", "INTEGER DEFAULT 1 NOT NULL"),
            ("is_demo", "BOOLEAN DEFAULT 0 NOT NULL"),
        ],
        "consents": [
            ("informed_via", "VARCHAR(40) DEFAULT 'ptm_in_person' NOT NULL"),
            ("informed_at", "VARCHAR(40)"),
        ],
        "assessments": [
            ("cycle_id", "VARCHAR(64)"),
            ("content_kind", "VARCHAR(24) DEFAULT 'unknown_text' NOT NULL"),
            ("is_demo", "BOOLEAN DEFAULT 0 NOT NULL"),
        ],
    }

    with eng.begin() as conn:
        for table_name, cols_to_add in alter_specs.items():
            if not insp.has_table(table_name):
                continue
            existing_cols = {c["name"] for c in insp.get_columns(table_name)}
            for col_name, col_ddl in cols_to_add:
                if col_name not in existing_cols:
                    ddl = col_ddl
                    if not eng.url.drivername.startswith("sqlite"):
                        ddl = ddl.replace("DEFAULT 0", "DEFAULT FALSE")
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {ddl}"))


def ensure_system_reference_rows(db: Session) -> None:
    """Seed the canonical system rubric (SP-07) and reading ladder levels (SP-06) in both demo and production modes."""
    sys_rub = db.get(RubricModel, SYSTEM_RUBRIC_ID)
    if not sys_rub:
        db.add(
            RubricModel(
                id=SYSTEM_RUBRIC_ID,
                school_id=None,
                org_path="in_state",
                name="NIPUN Bharat System 4-Level Reading Rubric [S1:p75, S1:p137-138]",
                version=1,
                dimensions_json=json.dumps(SYSTEM_RUBRIC_DIMENSIONS, ensure_ascii=False),
                status="system",
                parent_id=None,
                created_by="system-bootstrap",
                created_at=now_iso(),
            )
        )
    for lvl in DEFAULT_READING_LADDER:
        if not db.get(ReadingLevelModel, lvl["id"]):
            db.add(
                ReadingLevelModel(
                    id=lvl["id"],
                    org_path="in_state",
                    lang="*",
                    stage_mode=lvl["stage_mode"],
                    grade=lvl["grade"],
                    tier=lvl["tier"],
                    ordinal=lvl["ordinal"],
                    descriptor=lvl["descriptor"],
                    rule_json=json.dumps(lvl["rule"]),
                    source_refs_json=json.dumps(lvl["source_refs"]),
                )
            )
    db.flush()


def backfill_cycles_and_demo_accounts(db: Session) -> None:
    """Backfill academic year, 3 default cycles, and demo credentials on an upgraded database (SP-01, SP-02)."""
    sch = db.get(OrgModel, "sch-bharatpur-01")
    if not sch:
        return

    ay = db.get(AcademicYearModel, "ay-2026-27")
    if not ay:
        ay = AcademicYearModel(
            id="ay-2026-27",
            school_id="sch-bharatpur-01",
            org_path=sch.org_path,
            label="2026-27",
            start_date="2026-04-01",
            end_date="2027-03-31",
            status="active",
            is_demo=True,
        )
        db.add(ay)
        db.flush()

    cycle_defs = [
        ("cyc-2026-baseline", "Term 1 (Baseline)", "2026-04-01", "2026-08-31", "baseline"),
        ("cyc-2026-midline", "Term 2 (Midline)", "2026-09-01", "2026-12-31", "midline"),
        ("cyc-2026-endline", "Term 3 (Endline)", "2027-01-01", "2027-03-31", "endline"),
    ]
    cycle_by_kind: dict[str, str] = {}
    for cid, lbl, sdate, edate, kind in cycle_defs:
        c_row = db.get(CycleModel, cid)
        if not c_row:
            c_row = CycleModel(
                id=cid,
                school_id="sch-bharatpur-01",
                org_path=sch.org_path,
                academic_year_id=ay.id,
                label=lbl,
                start_date=sdate,
                end_date=edate,
                kind=kind,
                is_demo=True,
            )
            db.add(c_row)
        cycle_by_kind[kind] = cid
    db.flush()

    # Backfill existing assessments' cycle_id from cycle_label text (SP-02 requirement 5)
    unmapped = db.scalars(select(AssessmentModel).where(AssessmentModel.cycle_id.is_(None))).all()
    for a in unmapped:
        lbl_low = (a.cycle_label or "").lower()
        if "midline" in lbl_low or "term 2" in lbl_low:
            a.cycle_id = cycle_by_kind["midline"]
        elif "endline" in lbl_low or "term 3" in lbl_low:
            a.cycle_id = cycle_by_kind["endline"]
        else:
            a.cycle_id = cycle_by_kind["baseline"]

    # Ensure demo head_teacher & teacher credentials + class assignments exist
    hm = db.get(UserModel, "usr-hm-01")
    if not hm:
        db.add(
            UserModel(
                id="usr-hm-01",
                org_id="sch-bharatpur-01",
                org_path=sch.org_path,
                role="head_teacher",
                username="headmaster",
                password_hash=hash_password("Vaani@2026"),
                must_change_password=False,
                language="en-IN",
                phone_hash=hashlib.sha256(b"9876543200").hexdigest(),
                display_name="Shri A.P. Sharma (Head Teacher)",
                status="active",
                is_demo=True,
            )
        )
    t1 = db.get(UserModel, "usr-teacher-01")
    if not t1:
        db.add(
            UserModel(
                id="usr-teacher-01",
                org_id="sch-bharatpur-01",
                org_path=sch.org_path,
                role="teacher",
                username="sunita",
                password_hash=hash_password("Vaani@2026"),
                must_change_password=False,
                language="hi-IN",
                phone_hash=hashlib.sha256(b"9876543210").hexdigest(),
                display_name="Smt. Sunita Verma (FLN Teacher)",
                status="active",
                is_demo=True,
            )
        )
    elif not t1.username:
        t1.username = "sunita"
        t1.password_hash = hash_password("Vaani@2026")
        t1.language = "hi-IN"
        t1.is_demo = True

    t2 = db.get(UserModel, "usr-teacher-02")
    if not t2:
        db.add(
            UserModel(
                id="usr-teacher-02",
                org_id="sch-bharatpur-01",
                org_path=sch.org_path,
                role="teacher",
                username="ravi",
                password_hash=hash_password("Vaani@2026"),
                must_change_password=False,
                language="en-IN",
                phone_hash=hashlib.sha256(b"9876543211").hexdigest(),
                display_name="Shri Ravi Kumar (Class 2-B Teacher)",
                status="active",
                is_demo=True,
            )
        )

    brp = db.get(UserModel, "usr-brp-01")
    if not brp and db.get(OrgModel, "blk-01"):
        db.add(
            UserModel(
                id="usr-brp-01",
                org_id="blk-01",
                org_path="in_state.dist_01.blk_sevapuri",
                role="crp_brp",
                username="brp_mishra",
                password_hash=hash_password("Vaani@2026"),
                must_change_password=False,
                language="en-IN",
                phone_hash=hashlib.sha256(b"9876500001").hexdigest(),
                display_name="Shri R.K. Mishra (Block Resource Person)",
                status="active",
                is_demo=True,
            )
        )
    elif brp and not brp.username:
        brp.username = "brp_mishra"
        brp.password_hash = hash_password("Vaani@2026")
        brp.is_demo = True

    # Assign Sunita -> cls-3a & cls-mg-13; Ravi -> cls-2b (so teacher class isolation is live!)
    assign_specs = [
        ("tca-sunita-3a", "usr-teacher-01", "cls-3a"),
        ("tca-sunita-mg", "usr-teacher-01", "cls-mg-13"),
        ("tca-ravi-2b", "usr-teacher-02", "cls-2b"),
    ]
    for aid, uid, cid in assign_specs:
        if not db.get(TeacherClassAssignmentModel, aid) and db.get(ClassModel, cid):
            db.add(
                TeacherClassAssignmentModel(
                    id=aid,
                    user_id=uid,
                    class_id=cid,
                    org_path=sch.org_path,
                    role="class_teacher",
                    created_at=now_iso(),
                    is_demo=True,
                )
            )

    for cls in db.scalars(select(ClassModel).where(ClassModel.school_id == "sch-bharatpur-01")).all():
        if not cls.academic_year_id:
            cls.academic_year_id = ay.id
        if not cls.rubric_id:
            cls.rubric_id = SYSTEM_RUBRIC_ID


def _ensure_v2_schema() -> None:
    insp = inspect(engine)
    if IS_SQLITE and insp.has_table("students"):
        cols = {c["name"] for c in insp.get_columns("students")}
        if "grade" not in cols:
            Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    _upgrade_existing_columns_idempotent(engine)


def init_and_seed_db(force_reseed_demo: bool = False) -> None:
    _ensure_v2_schema()
    app_mode = get_app_mode()
    with SessionLocal() as db:
        ensure_system_reference_rows(db)
        existing = db.scalar(select(OrgModel).where(OrgModel.id == "sch-bharatpur-01"))
        if existing and not force_reseed_demo:
            backfill_cycles_and_demo_accounts(db)
            db.commit()
            return

        if app_mode == "production" and not force_reseed_demo:
            # Production fresh install: seed NO demo school/classes/students; Head Teacher Setup Wizard runs first (SP-01.8)
            db.commit()
            return

        default_settings = json.dumps(
            {
                "lockout_max_attempts": 5,
                "lockout_minutes": 15,
                "default_asr_provider": "manual",
                "log_retention_days": 90,
                "audio_retention_days": 0,
                "ladder_advance_consecutive_count": 2,
                "support_activities": DEFAULT_SUPPORT_ACTIVITIES,
            }
        )

        orgs = [
            OrgModel(id="st-in", type="state", parent_id=None, org_path="in_state", udise_code="09", name="State FLN Mission Directorate", state_code="IN-UP", is_demo=True),
            OrgModel(id="dist-01", type="district", parent_id="st-in", org_path="in_state.dist_01", udise_code="0914", name="Varanasi DIET District", state_code="IN-UP", is_demo=True),
            OrgModel(id="blk-01", type="block", parent_id="dist-01", org_path="in_state.dist_01.blk_sevapuri", udise_code="091402", name="Sevapuri Block Resource Centre", state_code="IN-UP", is_demo=True),
            OrgModel(
                id="sch-bharatpur-01",
                type="school",
                parent_id="blk-01",
                org_path="in_state.dist_01.blk_sevapuri.sch_01",
                udise_code="09140200102",
                name="PM SHRI Govt Primary School, Rampur",
                state_code="IN-UP",
                medium_langs_json=json.dumps(["hi-IN", "en-IN", "ta-IN", "ur-IN"]),
                settings_json=default_settings,
                is_demo=True,
            ),
            OrgModel(
                id="sch-neighbor-02",
                type="school",
                parent_id="blk-01",
                org_path="in_state.dist_01.blk_sevapuri.sch_02",
                udise_code="09140200109",
                name="GPS Kashi Vidyapeeth Cluster School",
                state_code="IN-UP",
                is_demo=True,
            ),
        ]
        for o in orgs:
            if not db.get(OrgModel, o.id):
                db.add(o)

        pw_hash = hash_password("Vaani@2026")
        users = [
            UserModel(
                id="usr-hm-01",
                org_id="sch-bharatpur-01",
                org_path="in_state.dist_01.blk_sevapuri.sch_01",
                role="head_teacher",
                username="headmaster",
                password_hash=pw_hash,
                language="en-IN",
                phone_hash=hashlib.sha256(b"9876543200").hexdigest(),
                display_name="Shri A.P. Sharma (Head Teacher)",
                is_demo=True,
            ),
            UserModel(
                id="usr-teacher-01",
                org_id="sch-bharatpur-01",
                org_path="in_state.dist_01.blk_sevapuri.sch_01",
                role="teacher",
                username="sunita",
                password_hash=pw_hash,
                language="hi-IN",
                phone_hash=hashlib.sha256(b"9876543210").hexdigest(),
                display_name="Smt. Sunita Verma (FLN Teacher)",
                is_demo=True,
            ),
            UserModel(
                id="usr-teacher-02",
                org_id="sch-bharatpur-01",
                org_path="in_state.dist_01.blk_sevapuri.sch_01",
                role="teacher",
                username="ravi",
                password_hash=pw_hash,
                language="en-IN",
                phone_hash=hashlib.sha256(b"9876543211").hexdigest(),
                display_name="Shri Ravi Kumar (Class 2-B Teacher)",
                is_demo=True,
            ),
            UserModel(
                id="usr-brp-01",
                org_id="blk-01",
                org_path="in_state.dist_01.blk_sevapuri",
                role="crp_brp",
                username="brp_mishra",
                password_hash=pw_hash,
                language="en-IN",
                phone_hash=hashlib.sha256(b"9876500001").hexdigest(),
                display_name="Shri R.K. Mishra (Block Resource Person)",
                is_demo=True,
            ),
        ]
        for u in users:
            if not db.get(UserModel, u.id):
                db.add(u)

        if not db.get(AcademicYearModel, "ay-2026-27"):
            db.add(
                AcademicYearModel(
                    id="ay-2026-27",
                    school_id="sch-bharatpur-01",
                    org_path="in_state.dist_01.blk_sevapuri.sch_01",
                    label="2026-27",
                    start_date="2026-04-01",
                    end_date="2027-03-31",
                    status="active",
                    is_demo=True,
                )
            )

        cycles = [
            CycleModel(id="cyc-2026-baseline", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", academic_year_id="ay-2026-27", label="Term 1 (Baseline)", start_date="2026-04-01", end_date="2026-08-31", kind="baseline", is_demo=True),
            CycleModel(id="cyc-2026-midline", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", academic_year_id="ay-2026-27", label="Term 2 (Midline)", start_date="2026-09-01", end_date="2026-12-31", kind="midline", is_demo=True),
            CycleModel(id="cyc-2026-endline", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", academic_year_id="ay-2026-27", label="Term 3 (Endline)", start_date="2027-01-01", end_date="2027-03-31", kind="endline", is_demo=True),
        ]
        for cy in cycles:
            if not db.get(CycleModel, cy.id):
                db.add(cy)

        classes = [
            ClassModel(id="cls-3a", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=3, section="A", label="Class 3-A", is_multigrade=False, academic_year="2026-27", academic_year_id="ay-2026-27", medium_lang="hi-IN", rubric_id=SYSTEM_RUBRIC_ID, status="active", is_demo=True),
            ClassModel(id="cls-mg-13", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=2, section="MG", label="Multigrade Room (Balvatika–Class 3)", is_multigrade=True, academic_year="2026-27", academic_year_id="ay-2026-27", medium_lang="hi-IN", rubric_id=SYSTEM_RUBRIC_ID, status="active", is_demo=True),
            ClassModel(id="cls-2b", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=2, section="B", label="Class 2-B", is_multigrade=False, academic_year="2026-27", academic_year_id="ay-2026-27", medium_lang="hi-IN", rubric_id=SYSTEM_RUBRIC_ID, status="active", is_demo=True),
            ClassModel(id="cls-other-3a", school_id="sch-neighbor-02", org_path="in_state.dist_01.blk_sevapuri.sch_02", grade=3, section="A", label="Class 3-A (Neighbor)", is_multigrade=False, academic_year="2026-27", medium_lang="hi-IN", status="active", is_demo=True),
        ]
        for cl in classes:
            if not db.get(ClassModel, cl.id):
                db.add(cl)

        for tca in [
            TeacherClassAssignmentModel(id="tca-sunita-3a", user_id="usr-teacher-01", class_id="cls-3a", org_path="in_state.dist_01.blk_sevapuri.sch_01", role="class_teacher", created_at=now_iso(), is_demo=True),
            TeacherClassAssignmentModel(id="tca-sunita-mg", user_id="usr-teacher-01", class_id="cls-mg-13", org_path="in_state.dist_01.blk_sevapuri.sch_01", role="class_teacher", created_at=now_iso(), is_demo=True),
            TeacherClassAssignmentModel(id="tca-ravi-2b", user_id="usr-teacher-02", class_id="cls-2b", org_path="in_state.dist_01.blk_sevapuri.sch_01", role="class_teacher", created_at=now_iso(), is_demo=True),
        ]:
            if not db.get(TeacherClassAssignmentModel, tca.id):
                db.add(tca)

        roster_specs = [
            ("stu-01", "cls-3a", 3, 1, "VN-3A-001", "Aarav", "hi-IN"),
            ("stu-02", "cls-3a", 3, 2, "VN-3A-002", "Kavya", "en-IN"),
            ("stu-03", "cls-3a", 3, 3, "VN-3A-003", "Nila", "ta-IN"),
            ("stu-04", "cls-3a", 3, 4, "VN-3A-004", "Charan", "te-IN"),
            ("stu-05", "cls-3a", 3, 5, "VN-3A-005", "Ayan", "bn-IN"),
            ("stu-06", "cls-3a", 3, 6, "VN-3A-006", "Swara", "mr-IN"),
            ("stu-07", "cls-3a", 3, 7, "VN-3A-007", "Zoya", "ur-IN"),
            ("stu-08", "cls-3a", 3, 8, "VN-3A-008", "Rohan", "hi-IN"),
            ("stu-09", "cls-3a", 3, 9, "VN-3A-009", "Ananya", "as-IN"),
            ("stu-10", "cls-3a", 3, 10, "VN-3A-010", "Kavin", "ta-IN"),
            ("stu-11", "cls-3a", 3, 11, "VN-3A-011", "Meera", "ml-IN"),
            ("stu-12", "cls-3a", 3, 12, "VN-3A-012", "Harman", "pa-IN"),
            ("stu-mg-1", "cls-mg-13", 0, 1, "VN-MG-001", "Munni (Balvatika)", "hi-IN"),
            ("stu-mg-2", "cls-mg-13", 1, 2, "VN-MG-002", "Raju (Class 1)", "hi-IN"),
            ("stu-mg-3", "cls-mg-13", 2, 3, "VN-MG-003", "Diya (Class 2)", "hi-IN"),
            ("stu-mg-4", "cls-mg-13", 3, 4, "VN-MG-004", "Kabir (Class 3)", "hi-IN"),
            ("stu-mg-5", "cls-mg-13", 3, 5, "VN-MG-005", "Sania (Class 3)", "kok-IN"),
            ("stu-mg-6", "cls-mg-13", 2, 6, "VN-MG-006", "Pemba (Class 2)", "ne-IN"),
            ("stu-21", "cls-2b", 2, 1, "VN-2B-001", "Ishaan", "hi-IN"),
            ("stu-22", "cls-2b", 2, 2, "VN-2B-002", "Tara", "en-IN"),
            ("stu-99", "cls-other-3a", 3, 1, "VN-OTH-001", "Protected Neighbor Student", "hi-IN"),
        ]

        now = datetime.now(timezone.utc)
        for sid, cid, sgrade, roll, sref, name, plang in roster_specs:
            if db.get(StudentModel, sid):
                continue
            opath = (
                "in_state.dist_01.blk_sevapuri.sch_02"
                if cid == "cls-other-3a"
                else "in_state.dist_01.blk_sevapuri.sch_01"
            )
            consent_id = f"con-{sid}"
            granted_ts = (now - timedelta(days=30)).isoformat()
            if not db.get(ConsentModel, consent_id):
                db.add(
                    ConsentModel(
                        id=consent_id,
                        student_id=sid,
                        org_path=opath,
                        guardian_type="school_parent_committee",
                        scopes_json=json.dumps(["scores_only"]),
                        notice_lang=plang,
                        informed_via="ptm_in_person",
                        informed_at=granted_ts,
                        granted_at=granted_ts,
                    )
                )
            db.add(
                StudentModel(
                    id=sid,
                    class_id=cid,
                    org_path=opath,
                    grade=sgrade,
                    roll_no=roll,
                    student_ref=sref,
                    display_name=name,
                    preferred_lang=plang,
                    home_lang=plang,
                    status="active",
                    joined_on="2026-04-01",
                    active_consent_id=consent_id,
                    is_demo=True,
                )
            )

        seed_runs: list[tuple[str, str, int, str, str, str, int, float, int | None, str]] = [
            ("stu-01", "cls-3a", 3, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 28, 0.72, 2, "level_2"),
            ("stu-01", "cls-3a", 3, "hi-IN", "Term 2 (Midline)", "cyc-2026-midline", 2, 1.05, 4, "level_3"),
            ("stu-02", "cls-3a", 3, "en-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 24, 0.85, 3, "level_2"),
            ("stu-02", "cls-3a", 3, "en-IN", "Term 2 (Midline)", "cyc-2026-midline", 1, 1.15, 4, "level_4"),
            ("stu-03", "cls-3a", 3, "ta-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 3, 0.88, 3, "level_2"),
            ("stu-04", "cls-3a", 3, "te-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 4, 0.92, 3, "level_3"),
            ("stu-05", "cls-3a", 3, "bn-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 5, 1.02, 4, "level_3"),
            ("stu-06", "cls-3a", 3, "mr-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 5, 0.98, 3, "level_3"),
            ("stu-07", "cls-3a", 3, "ur-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 6, 0.90, 3, "level_2"),
            ("stu-08", "cls-3a", 3, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 6, 0.70, 2, "level_1"),
            ("stu-09", "cls-3a", 3, "as-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 7, 1.04, 3, "level_3"),
            ("stu-10", "cls-3a", 3, "ta-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 8, 1.02, 4, "level_3"),
            ("stu-11", "cls-3a", 3, "ml-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 8, 0.85, 3, "level_2"),
            ("stu-12", "cls-3a", 3, "pa-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 9, 1.06, 4, "level_3"),
            ("stu-mg-1", "cls-mg-13", 0, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 3, 1.0, None, "level_2"),
            ("stu-mg-2", "cls-mg-13", 1, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 3, 1.0, None, "level_3"),
            ("stu-mg-3", "cls-mg-13", 2, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 2, 0.92, 3, "level_3"),
            ("stu-mg-4", "cls-mg-13", 3, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 1, 1.08, 3, "level_3"),
            ("stu-21", "cls-2b", 2, "hi-IN", "Term 1 (Baseline)", "cyc-2026-baseline", 2, 0.95, 3, "level_3"),
        ]

        for sid, cid, sgrade, lang_code, term, cycle_id, days_ago, speed_scale, comp_ok, sba_lvl in seed_runs:
            pack = load_pack(lang_code)
            grade_passages = [p for p in pack["passages"] if int(p["grade"]) == sgrade]
            pas = grade_passages[0] if grade_passages else pack["passages"][0]
            sim = pas["simulator"]
            scaled_words = [
                RecognizedWordInput(
                    text=w["text"],
                    start_ms=int(w["start_ms"] / speed_scale),
                    end_ms=int(w["end_ms"] / speed_scale),
                    gop_score=w.get("gop_score", 0.9),
                )
                for w in sim["words"]
            ]
            scaled_segs = [
                SpeechSegment(
                    start_ms=int(s["start_ms"] / speed_scale),
                    end_ms=int(s["end_ms"] / speed_scale),
                )
                for s in sim["segments"]
            ]

            comp_obj: ComprehensionResult | None = None
            if comp_ok is not None and pas.get("questions"):
                qs = pas["questions"]
                items = [
                    ComprehensionResponseItem(
                        question_id=q["id"],
                        type=q["type"],
                        prompt=q["prompt"],
                        teacher_mark="understood" if i < comp_ok else "needs_prompt",
                    )
                    for i, q in enumerate(qs)
                ]
                comp_obj = ComprehensionResult(asked=len(qs), correct=min(comp_ok, len(qs)), items=items)

            notes_obj = TeacherObservationNotes(
                sba_level=sba_lvl,  # type: ignore[arg-type]
                hpc_term=term,
                balvatika_checklist=(
                    BalvatikaChecklist(letters_and_sounds=True, two_three_akshara_words=True)
                    if sgrade == 0
                    else None
                ),
                class1_sentence_confirmed=True if sgrade == 1 else None,
            )

            aid = f"asm-{uuid.uuid4().hex[:10]}"
            scored = score_assessment(
                assessment_id=aid,
                student_id=sid,
                passage_id=pas["id"],
                pack=pack,
                recognized_words=scaled_words,
                segments=scaled_segs,
                duration_ms=int(sim["duration_ms"] / speed_scale),
                mode="simulator",
                grade_override=sgrade,
                comprehension=comp_obj,
                notes=notes_obj,
            )
            scored.approved = True
            created = (now - timedelta(days=days_ago)).isoformat()
            db.add(
                AssessmentModel(
                    id=aid,
                    student_id=sid,
                    class_id=cid,
                    org_path="in_state.dist_01.blk_sevapuri.sch_01",
                    passage_id=pas["id"],
                    cycle_id=cycle_id,
                    cycle_label=term,
                    content_kind="unknown_text",
                    lang=lang_code,
                    grade=scored.grade,
                    stage_mode=scored.stage_mode,
                    mode="simulator",
                    wcpm=scored.metrics.wcpm,
                    aksharas_per_min=scored.metrics.aksharas_per_min,
                    accuracy_pct=scored.metrics.accuracy_pct,
                    cadence=scored.metrics.prosody.cadence,
                    benchmark_status=scored.benchmark.status,
                    comprehension_asked=comp_obj.asked if comp_obj else None,
                    comprehension_correct=comp_obj.correct if comp_obj else None,
                    sba_level=sba_lvl,
                    uncertain_count=scored.metrics.uncertain_count,
                    override_count=0,
                    approved=True,
                    result_json=scored.model_dump_json(by_alias=True),
                    engine_ver=scored.versions.engine,
                    pack_ver=scored.versions.pack,
                    benchmark_ver=scored.versions.benchmarks,
                    created_at=created,
                    is_demo=True,
                )
            )

        append_audit_log(
            db=db,
            actor_id="system-bootstrap",
            action="DEMO_SCHOOL_SEEDED_V2",
            target_type="school",
            target_id="sch-bharatpur-01",
            diff={"note": "NIPUN v2 school platform demo seeded (removable via is_demo)"},
        )
        db.commit()
