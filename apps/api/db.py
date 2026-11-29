"""
MOD-07b & MOD-11: Database Models (v2.0.0), Multigrade Classrooms, State SCERT Benchmark Overrides,
Tenant `org_path` RLS Isolation, Seeded Demo School, Consent Ledger, Idempotent Event Store,
and Tamper-Evident SHA-256 Hash-Chained Audit Log.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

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


def _resolve_db_url() -> str:
    raw = os.getenv("DATABASE_URL", "")
    if raw:
        if raw.startswith("sqlite:////data/") and os.name == "nt":
            local_data = Path(__file__).resolve().parents[2] / "data"
            local_data.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{(local_data / 'app.db').as_posix()}"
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


class Base(DeclarativeBase):
    pass


class OrgModel(Base):
    __tablename__ = "orgs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)
    parent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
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
    section: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(120), default="")
    is_multigrade: Mapped[bool] = mapped_column(Boolean, default=False)
    academic_year: Mapped[str] = mapped_column(String(16), default="2026-27")


class StudentModel(Base):
    __tablename__ = "students"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    class_id: Mapped[str] = mapped_column(String(64), index=True)
    org_path: Mapped[str] = mapped_column(String(255), index=True)
    grade: Mapped[int] = mapped_column(Integer, default=3)  # 0=Balvatika, 1..5 (Multigrade support!)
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
    notice_version: Mapped[str] = mapped_column(String(32), default="ndear-minimization-v2")
    granted_at: Mapped[str] = mapped_column(String(40))
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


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
    cycle_label: Mapped[str] = mapped_column(String(32), default="Term 1 (Baseline)")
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


def _ensure_v2_schema() -> None:
    """Cleanly recreate SQLite schema if booting against a legacy v1 DB file."""
    insp = inspect(engine)
    if IS_SQLITE and insp.has_table("students"):
        cols = {c["name"] for c in insp.get_columns("students")}
        if "grade" not in cols or not insp.has_table("state_benchmark_overrides"):
            Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def init_and_seed_db() -> None:
    _ensure_v2_schema()
    with SessionLocal() as db:
        existing = db.scalar(select(OrgModel).where(OrgModel.id == "sch-bharatpur-01"))
        if existing:
            return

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
            ClassModel(id="cls-3a", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=3, section="A", label="Class 3-A", is_multigrade=False, academic_year="2026-27"),
            ClassModel(id="cls-mg-13", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=2, section="MG", label="Multigrade Room (Balvatika–Class 3)", is_multigrade=True, academic_year="2026-27"),
            ClassModel(id="cls-2b", school_id="sch-bharatpur-01", org_path="in_state.dist_01.blk_sevapuri.sch_01", grade=2, section="B", label="Class 2-B", is_multigrade=False, academic_year="2026-27"),
            ClassModel(id="cls-other-3a", school_id="sch-neighbor-02", org_path="in_state.dist_01.blk_sevapuri.sch_02", grade=3, section="A", label="Class 3-A (Neighbor)", is_multigrade=False, academic_year="2026-27"),
        ]
        db.add_all(classes)

        roster_specs = [
            # Class 3-A (12 students across Pan-India scripts for k>=10 block telemetry)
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
            # Multigrade Rural Room (Balvatika + Class 1 + Class 2 + Class 3 together [S3:p28]!)
            ("stu-mg-1", "cls-mg-13", 0, 1, "VN-MG-001", "Munni (Balvatika)", "hi-IN"),
            ("stu-mg-2", "cls-mg-13", 1, 2, "VN-MG-002", "Raju (Class 1)", "hi-IN"),
            ("stu-mg-3", "cls-mg-13", 2, 3, "VN-MG-003", "Diya (Class 2)", "hi-IN"),
            ("stu-mg-4", "cls-mg-13", 3, 4, "VN-MG-004", "Kabir (Class 3)", "hi-IN"),
            ("stu-mg-5", "cls-mg-13", 3, 5, "VN-MG-005", "Sania (Class 3)", "kok-IN"),
            ("stu-mg-6", "cls-mg-13", 2, 6, "VN-MG-006", "Pemba (Class 2)", "ne-IN"),
            # Class 2-B
            ("stu-21", "cls-2b", 2, 1, "VN-2B-001", "Ishaan", "hi-IN"),
            ("stu-22", "cls-2b", 2, 2, "VN-2B-002", "Tara", "en-IN"),
            # Protected Neighbor School (RLS verification target)
            ("stu-99", "cls-other-3a", 3, 1, "VN-OTH-001", "Protected Neighbor Student", "hi-IN"),
        ]

        now = datetime.now(timezone.utc)
        for sid, cid, sgrade, roll, sref, name, plang in roster_specs:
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
                    grade=sgrade,
                    roll_no=roll,
                    student_ref=sref,
                    display_name=name,
                    preferred_lang=plang,
                    active_consent_id=consent_id,
                )
            )

        # Seed realistic NIPUN v2 observations (Balvatika, Class 1, Class 2, Class 3 with comprehension)
        seed_runs: list[tuple[str, str, int, str, str, int, float, int | None, str]] = [
            # (stu_id, class_id, grade, lang, term, days_ago, speed_scale, comp_correct, sba_level)
            ("stu-01", "cls-3a", 3, "hi-IN", "Term 1 (Baseline)", 28, 0.72, 2, "level_2"),
            ("stu-01", "cls-3a", 3, "hi-IN", "Term 2 (Midline)", 2, 1.05, 4, "level_3"),
            ("stu-02", "cls-3a", 3, "en-IN", "Term 1 (Baseline)", 24, 0.85, 3, "level_2"),
            ("stu-02", "cls-3a", 3, "en-IN", "Term 2 (Midline)", 1, 1.15, 4, "level_4"),
            ("stu-03", "cls-3a", 3, "ta-IN", "Term 1 (Baseline)", 3, 0.88, 3, "level_2"),
            ("stu-04", "cls-3a", 3, "te-IN", "Term 1 (Baseline)", 4, 0.92, 3, "level_3"),
            ("stu-05", "cls-3a", 3, "bn-IN", "Term 1 (Baseline)", 5, 1.02, 4, "level_3"),
            ("stu-06", "cls-3a", 3, "mr-IN", "Term 1 (Baseline)", 5, 0.98, 3, "level_3"),
            ("stu-07", "cls-3a", 3, "ur-IN", "Term 1 (Baseline)", 6, 0.90, 3, "level_2"),
            ("stu-08", "cls-3a", 3, "hi-IN", "Term 1 (Baseline)", 6, 0.70, 2, "level_1"),
            ("stu-09", "cls-3a", 3, "as-IN", "Term 1 (Baseline)", 7, 1.04, 3, "level_3"),
            ("stu-10", "cls-3a", 3, "ta-IN", "Term 1 (Baseline)", 8, 1.02, 4, "level_3"),
            ("stu-11", "cls-3a", 3, "ml-IN", "Term 1 (Baseline)", 8, 0.85, 3, "level_2"),
            ("stu-12", "cls-3a", 3, "pa-IN", "Term 1 (Baseline)", 9, 1.06, 4, "level_3"),
            # Multigrade seeds (Balvatika, Class 1, Class 2, Class 3)
            ("stu-mg-1", "cls-mg-13", 0, "hi-IN", "Term 1 (Baseline)", 3, 1.0, None, "level_2"),
            ("stu-mg-2", "cls-mg-13", 1, "hi-IN", "Term 1 (Baseline)", 3, 1.0, None, "level_3"),
            ("stu-mg-3", "cls-mg-13", 2, "hi-IN", "Term 1 (Baseline)", 2, 0.92, 3, "level_3"),
            ("stu-mg-4", "cls-mg-13", 3, "hi-IN", "Term 1 (Baseline)", 1, 1.08, 3, "level_3"),
        ]

        for sid, cid, sgrade, lang_code, term, days_ago, speed_scale, comp_ok, sba_lvl in seed_runs:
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
                    cycle_label=term,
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
                )
            )

        append_audit_log(
            db=db,
            actor_id="system-bootstrap",
            action="DEMO_SCHOOL_SEEDED_V2",
            target_type="school",
            target_id="sch-bharatpur-01",
            diff={"note": "NIPUN v2 benchmark model, 18 Indian packs, multigrade room & zero audio retention defaults initialized"},
        )
        db.commit()
