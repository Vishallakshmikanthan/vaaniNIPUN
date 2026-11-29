"""Baseline v2.0 tables (idempotent on pre-existing v2 databases).

Revision ID: 0001_v2_baseline
Revises: None
Create Date: 2026-11-29
"""
from __future__ import annotations

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001_v2_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("orgs"):
        op.create_table(
            "orgs",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("type", sa.String(24), nullable=False),
            sa.Column("parent_id", sa.String(64), nullable=True),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("udise_code", sa.String(32), nullable=True),
            sa.Column("name", sa.String(200), nullable=False),
        )
        op.create_index("ix_orgs_type", "orgs", ["type"])
        op.create_index("ix_orgs_org_path", "orgs", ["org_path"])

    if not insp.has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("org_id", sa.String(64), nullable=False),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("role", sa.String(32), nullable=False),
            sa.Column("phone_hash", sa.String(128), nullable=False),
            sa.Column("display_name", sa.String(120), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        )
        op.create_index("ix_users_org_id", "users", ["org_id"])
        op.create_index("ix_users_org_path", "users", ["org_path"])

    if not insp.has_table("classes"):
        op.create_table(
            "classes",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("school_id", sa.String(64), nullable=False),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("grade", sa.Integer(), nullable=False),
            sa.Column("section", sa.String(16), nullable=False),
            sa.Column("label", sa.String(120), nullable=False, server_default=""),
            sa.Column("is_multigrade", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("academic_year", sa.String(16), nullable=False, server_default="2026-27"),
        )
        op.create_index("ix_classes_school_id", "classes", ["school_id"])
        op.create_index("ix_classes_org_path", "classes", ["org_path"])

    if not insp.has_table("students"):
        op.create_table(
            "students",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("class_id", sa.String(64), nullable=False),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("grade", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("roll_no", sa.Integer(), nullable=False),
            sa.Column("student_ref", sa.String(64), nullable=False, unique=True),
            sa.Column("display_name", sa.String(120), nullable=True),
            sa.Column("preferred_lang", sa.String(16), nullable=False, server_default="hi-IN"),
            sa.Column("active_consent_id", sa.String(64), nullable=True),
        )
        op.create_index("ix_students_class_id", "students", ["class_id"])
        op.create_index("ix_students_org_path", "students", ["org_path"])

    if not insp.has_table("consents"):
        op.create_table(
            "consents",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("student_id", sa.String(64), nullable=False),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("guardian_type", sa.String(32), nullable=False),
            sa.Column("scopes_json", sa.Text(), nullable=False),
            sa.Column("notice_lang", sa.String(16), nullable=False),
            sa.Column("notice_version", sa.String(32), nullable=False, server_default="ndear-minimization-v2"),
            sa.Column("granted_at", sa.String(40), nullable=False),
            sa.Column("revoked_at", sa.String(40), nullable=True),
        )

    if not insp.has_table("state_benchmark_overrides"):
        op.create_table(
            "state_benchmark_overrides",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("state_code", sa.String(32), nullable=False),
            sa.Column("lang", sa.String(16), nullable=False),
            sa.Column("grade", sa.Integer(), nullable=False),
            sa.Column("stage_mode", sa.String(40), nullable=False),
            sa.Column("wcpm_min", sa.Float(), nullable=True),
            sa.Column("wcpm_band_json", sa.Text(), nullable=True),
            sa.Column("comprehension_json", sa.Text(), nullable=True),
            sa.Column("circular_ref", sa.String(160), nullable=False),
            sa.Column("effective_date", sa.String(32), nullable=False),
            sa.Column("approved_by", sa.String(120), nullable=False),
            sa.Column("created_at", sa.String(40), nullable=False),
        )

    if not insp.has_table("assessments"):
        op.create_table(
            "assessments",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("student_id", sa.String(64), nullable=False),
            sa.Column("class_id", sa.String(64), nullable=False),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("passage_id", sa.String(64), nullable=False),
            sa.Column("cycle_label", sa.String(32), nullable=False, server_default="Term 1 (Baseline)"),
            sa.Column("lang", sa.String(16), nullable=False),
            sa.Column("grade", sa.Integer(), nullable=False),
            sa.Column("stage_mode", sa.String(40), nullable=False, server_default="orf_min_plus_comprehension"),
            sa.Column("mode", sa.String(24), nullable=False),
            sa.Column("wcpm", sa.Float(), nullable=False),
            sa.Column("aksharas_per_min", sa.Float(), nullable=False),
            sa.Column("accuracy_pct", sa.Float(), nullable=False),
            sa.Column("cadence", sa.String(24), nullable=False),
            sa.Column("benchmark_status", sa.String(40), nullable=False),
            sa.Column("comprehension_asked", sa.Integer(), nullable=True),
            sa.Column("comprehension_correct", sa.Integer(), nullable=True),
            sa.Column("sba_level", sa.String(16), nullable=True),
            sa.Column("uncertain_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("override_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("result_json", sa.Text(), nullable=False),
            sa.Column("engine_ver", sa.String(24), nullable=False),
            sa.Column("pack_ver", sa.String(32), nullable=False),
            sa.Column("benchmark_ver", sa.String(64), nullable=False),
            sa.Column("created_at", sa.String(40), nullable=False),
        )

    if not insp.has_table("assessment_events"):
        op.create_table(
            "assessment_events",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("assessment_id", sa.String(64), nullable=False),
            sa.Column("org_path", sa.String(255), nullable=False),
            sa.Column("event_type", sa.String(40), nullable=False),
            sa.Column("payload_json", sa.Text(), nullable=False),
            sa.Column("actor_id", sa.String(64), nullable=False),
            sa.Column("client_ts", sa.String(40), nullable=False),
            sa.Column("server_ts", sa.String(40), nullable=False),
        )

    if not insp.has_table("audit_log"):
        op.create_table(
            "audit_log",
            sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("actor_id", sa.String(64), nullable=False),
            sa.Column("action", sa.String(64), nullable=False),
            sa.Column("target_type", sa.String(40), nullable=False),
            sa.Column("target_id", sa.String(64), nullable=False),
            sa.Column("diff_json", sa.Text(), nullable=False),
            sa.Column("prev_hash", sa.String(64), nullable=False),
            sa.Column("row_hash", sa.String(64), nullable=False),
            sa.Column("ts", sa.String(40), nullable=False),
        )


def downgrade() -> None:
    for tbl in [
        "audit_log",
        "assessment_events",
        "assessments",
        "state_benchmark_overrides",
        "consents",
        "students",
        "classes",
        "users",
        "orgs",
    ]:
        op.drop_table(tbl)
