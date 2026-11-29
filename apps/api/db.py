"""
MOD-07b & MOD-11: Database Models, Tenant `org_path` RLS Isolation, Seeded Demo School,
Consent Ledger, Idempotent Event Store, and Tamper-Evident SHA-256 Hash-Chained Audit Log.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import Boolean, Float, Integer, String, Text, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from vaani_engine import load_pack, score_assessment
from vaani_engine.contracts import RecognizedWordInput, SpeechSegment


def _resolve_db_url() -> str:
    raw = os.getenv("DATABASE_URL", "")
    if raw:
        # Handle relative path cleanly on Windows & Linux
        if raw.startswith("sqlite:////data/") and os.name == "nt":
            local_data = Path(__file__).resolve().parents[2] / "data"
            local_data.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{(local_data / 'app.db').as_posix()}"
        return raw
    local_data = Path(__file__).resolve().parents[2] / "data"
    local_data.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(local_data / 'vaaninipun.db').as_posix()}"


DATABASE_URL = _resolve_db_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


class OrgModel(Base):
    __tablename__ = "orgs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)  # state|district|block|cluster|school
    parent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)  # ltree-compatible dotted path
    udise_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(200))


class UserModel(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    role: Mapped[str] = mapped_column(String(32))
    phone_hash: Mapped[str] = mapped_column(String(128))
    display_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24), default="active")


class ClassModel(Base):
    __tablename__ = "classes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    grade: Mapped[int] = mapped_column(Integer)
    section: Mapped[str] = mapped_column(String(8))
    academic_year: Mapped[str] = mapped_column(String(16), default="2026-27")


class StudentModel(Base):
    __tablename__ = "students"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    roll_no: Mapped[int] = mapped_column(Integer)
    student_ref: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_lang: Mapped[str] = mapped_column(String(16), default="hi-IN")
    active_consent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ConsentModel(Base):
    __tablename__ = "consents"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    guardian_type: Mapped[str] = mapped_column(String(32))
    scopes_json: Mapped[str] = mapped_column(Text)
    notice_lang: Mapped[str] = mapped_column(String(16))
    notice_version: Mapped[str] = mapped_column(String(24), default="dpdp-2023-v1")
    granted_at: Mapped[str] = mapped_column(String(40))
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class AssessmentModel(Base):
    __tablename__ = "assessments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    passage_id: Mapped[str] = mapped_column(String(64))
    cycle_label: Mapped[str] = mapped_column(String(24), default="Current")
    lang: Mapped[str] = mapped_column(String(16), index=True)
    grade: Mapped[int] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String(24))
    wcpm: Mapped[float] = mapped_column(Float)
    aksharas_per_min: Mapped[float] = mapped_column(Float)
    accuracy_pct: Mapped[float] = mapped_column(Float)
    cadence: Mapped[str] = mapped_column(String(24))
    benchmark_status: Mapped[str] = mapped_column(String(40))
    uncertain_count: Mapped[int] = mapped_column(Integer, default=0)
    override_count: Mapped[int] = mapped_column(Integer, default=0)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    result_json: Mapped[str] = mapped_column(Text)
    engine_ver: Mapped[str] = mapped_column(String(24))
    pack_ver: Mapped[str] = mapped_column(String(32))
    benchmark_ver: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40), index=True)


class AssessmentEventModel(Base):
    __tablename__ = "assessment_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # Idempotency UUID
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


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def apply_rls_scope(db: Session, org_path: str) -> None:
    """Set Postgres RLS session variable when running on PostgreSQL."""
    if not IS_SQLITE:
        db.execute(text("SELECT set_config('app.current_org_path', :path, true)"), {"path": org_path})


def is_within_org_scope(row_org_path: str, caller_org_path: str) -> bool:
    """Enforce `ltree` descendant check identically across SQLite and PostgreSQL."""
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


def init_and_seed_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing = db.scalar(select(OrgModel).where(OrgModel.id == "sch-bharatpur-01"))
        if existing:
            return

        # 1. Seed Administrative Org Tree (State -> District -> Block -> Cluster -> 2 Schools)
        orgs = [
            OrgModel(id="st-in", type="state", parent_id=None, org_path="in_state", udise_code="09", name="State FLN Mission Directorate"),
            OrgModel(id="dist-01", type="district", parent_id="st-in", org_path="in_state.dist_01", udise_code="0914", name="Varanasi DIET District"),
            OrgModel(id="blk-01", type="block", parent_id="dist-01", org_path="in_state.dist_01.blk_sevapuri", udise_code="091402", name="Sevapuri Block Resource Centre"),
            OrgModel(id="sch-bharatpur-01", type="school", parent_id="blk-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", udise_code="09140200102", name="PM SHRI Govt Primary School, Rampur"),
            OrgModel(id="sch-neighbor-02", type="school", parent_id="blk-01", org_path="in_state.dist_01.blk_sevapuri.sch_02", udise_code="09140200109", name="GPS Kashi Vidyapeeth Cluster School"),
        ]
        db.add_all(orgs)

        users = [
            UserModel(
                id="usr-teacher-01",
                org_id="sch-bharatpur-01",
                org_path="in_state.dist_01.blk_sevapuri.sch_01",
                role="teacher",
                phone_hash=hashlib.sha256(b"9876543210").hexdigest(),
                display_name="Smt. Sunita Verma (FLN Teacher)",
            ),
            UserModel(
                id="usr-brp-01",
                org_id="blk-01",
                org_path="in_state.dist_01.blk_sevapuri",
                role="crp_brp",
                phone_hash=hashlib.sha256(b"9876500001").hexdigest(),
                display_name="Shri R.K. Mishra (Block Resource Person)",
            ),
        ]
        db.add_all(users)

        classes = [
            ClassModel(id="cls-3a", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=3, section="A", academic_year="2026-27"),
            ClassModel(id="cls-2b", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=2, section="B", academic_year="2026-27"),
            ClassModel(id="cls-other-3a", school_id="sch-neighbor-02", org_path="in_state.dist_01.blk_sevapuri.sch_02", grade=3, section="A", academic_year="2026-27"),
        ]
        db.add_all(classes)

        roster_specs = [
            ("stu-01", "cls-3a", 1, "VN-3A-001", "Aarav", "hi-IN"),
            ("stu-02", "cls-3a", 2, "VN-3A-002", "Kavya", "en-IN"),
            ("stu-03", "cls-3a", 3, "VN-3A-003", "Nila", "ta-IN"),
            ("stu-04", "cls-3a", 4, "VN-3A-004", "Charan", "te-IN"),
            ("stu-05", "cls-3a", 5, "VN-3A-005", "Ayan", "bn-IN"),
            ("stu-06", "cls-3a", 6, "VN-3A-006", "Swara", "mr-IN"),
            ("stu-07", "cls-3a", 7, "VN-3A-007", "Zoya", "ur-IN"),
            ("stu-08", "cls-3a", 8, "VN-3A-008", "Rohan", "hi-IN"),
            ("stu-09", "cls-3a", 9, "VN-3A-009", "Ananya", "hi-IN"),
            ("stu-10", "cls-3a", 10, "VN-3A-010", "Kavin", "ta-IN"),
            ("stu-11", "cls-3a", 11, "VN-3A-011", "Meera", "ml-IN"),
            ("stu-12", "cls-3a", 12, "VN-3A-012", "Harman", "pa-IN"),
            ("stu-21", "cls-2b", 1, "VN-2B-001", "Diya", "hi-IN"),
            ("stu-22", "cls-2b", 2, "VN-2B-002", "Ishaan", "en-IN"),
            ("stu-99", "cls-other-3a", 1, "VN-OTH-001", "Protected Neighbor Student", "hi-IN"),
        ]

        now = datetime.now(timezone.utc)
        for sid, cid, roll, sref, name, plang in roster_specs:
            opath = (
                "in_state.dist_01.blk_sevapuri.sch_02"
                if cid == "cls-other-3a"
                else "in_state.dist_01.blk_sevapuri.sch_01"
            )
            consent_id = f"con-{sid}"
            db.add(
                ConsentModel(
                    id=consent_id,
                    student_id=sid,
                    org_path=opath,
                    guardian_type="school_parent_committee",
                    scopes_json=json.dumps(["scores_only"]),
                    notice_lang=plang,
                    granted_at=(now - timedelta(days=30)).isoformat(),
                )
            )
            db.add(
                StudentModel(
                    id=sid,
                    class_id=cid,
                    org_path=opath,
                    roll_no=roll,
                    student_ref=sref,
                    display_name=name,
                    preferred_lang=plang,
                    active_consent_id=consent_id,
                )
            )

        # Seed realistic Baseline -> Midline -> Current assessments for analytics & bottleneck heatmaps
        seed_runs = [
            ("stu-01", "cls-3a", "hi-IN", 0, "Baseline", 28, 0.45),
            ("stu-01", "cls-3a", "hi-IN", 1, "Midline", 14, 0.56),
            ("stu-01", "cls-3a", "hi-IN", 1, "Current", 2, 0.68),
            ("stu-02", "cls-3a", "en-IN", 0, "Baseline", 25, 0.52),
            ("stu-02", "cls-3a", "en-IN", 0, "Current", 1, 0.68),
            ("stu-03", "cls-3a", "ta-IN", 0, "Current", 3, 0.66),
            ("stu-04", "cls-3a", "te-IN", 0, "Current", 4, 0.64),
            ("stu-05", "cls-3a", "bn-IN", 0, "Current", 5, 0.65),
            ("stu-06", "cls-3a", "mr-IN", 0, "Current", 5, 0.64),
            ("stu-07", "cls-3a", "ur-IN", 0, "Current", 6, 0.68),
            ("stu-08", "cls-3a", "hi-IN", 0, "Current", 6, 0.50),
            ("stu-09", "cls-3a", "hi-IN", 1, "Current", 7, 0.72),
            ("stu-10", "cls-3a", "ta-IN", 1, "Current", 8, 0.70),
            ("stu-11", "cls-3a", "ml-IN", 0, "Current", 8, 0.65),
            ("stu-12", "cls-3a", "pa-IN", 0, "Current", 9, 0.66),
        ]

        for sid, cid, lang_code, pas_idx, cycle, days_ago, speed_scale in seed_runs:
            pack = load_pack(lang_code)
            pas = pack["passages"][min(pas_idx, len(pack["passages"]) - 1)]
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
                    cycle_label=cycle,
                    lang=lang_code,
                    grade=scored.grade,
                    mode="simulator",
                    wcpm=scored.metrics.wcpm,
                    aksharas_per_min=scored.metrics.aksharas_per_min,
                    accuracy_pct=scored.metrics.accuracy_pct,
                    cadence=scored.metrics.prosody.cadence,
                    benchmark_status=scored.benchmark.status,
                    uncertain_count=scored.metrics.uncertain_count,
                    override_count=0,
                    approved=True,
                    result_json=scored.model_dump_json(),
                    engine_ver=scored.versions.engine,
                    pack_ver=scored.versions.pack,
                    benchmark_ver=scored.versions.benchmarks,
                    created_at=created,
                )
            )

        append_audit_log(
            db=db,
            actor_id="system-bootstrap",
            action="DEMO_SCHOOL_SEEDED",
            target_type="school",
            target_id="sch-bharatpur-01",
            diff={"note": "Zero-key classroom roster & DPDP zero-retention defaults initialized"},
        )
        db.commit()
