"""School Platform SP-01 through SP-15 schema & cycle backfill (SQLite + PostgreSQL).

Revision ID: 0002_school_platform_sp01_sp15
Revises: 0001_v2_baseline
Create Date: 2026-11-29
"""
from __future__ import annotations

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_school_platform_sp01_sp15"
down_revision: Union[str, None] = "0001_v2_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_col(insp, table: str, col: str) -> bool:
    return any(c["name"] == col for c in insp.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    with op.batch_alter_table("orgs") as batch_op:
        if not _has_col(insp, "orgs", "state_code"):
            batch_op.add_column(sa.Column("state_code", sa.String(32), nullable=False, server_default="NATIONAL_REFERENCE"))
        if not _has_col(insp, "orgs", "medium_langs_json"):
            batch_op.add_column(sa.Column("medium_langs_json", sa.Text(), nullable=False, server_default='["hi-IN", "en-IN"]'))
        if not _has_col(insp, "orgs", "settings_json"):
            batch_op.add_column(sa.Column("settings_json", sa.Text(), nullable=False, server_default="{}"))
        if not _has_col(insp, "orgs", "is_demo"):
            batch_op.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table("users") as batch_op:
        if not _has_col(insp, "users", "username"):
            batch_op.add_column(sa.Column("username", sa.String(80), nullable=True))
        if not _has_col(insp, "users", "password_hash"):
            batch_op.add_column(sa.Column("password_hash", sa.String(255), nullable=True))
        if not _has_col(insp, "users", "must_change_password"):
            batch_op.add_column(sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()))
        if not _has_col(insp, "users", "failed_attempts"):
            batch_op.add_column(sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"))
        if not _has_col(insp, "users", "locked_until"):
            batch_op.add_column(sa.Column("locked_until", sa.String(40), nullable=True))
        if not _has_col(insp, "users", "language"):
            batch_op.add_column(sa.Column("language", sa.String(16), nullable=False, server_default="en-IN"))
        if not _has_col(insp, "users", "last_login_at"):
            batch_op.add_column(sa.Column("last_login_at", sa.String(40), nullable=True))
        if not _has_col(insp, "users", "is_demo"):
            batch_op.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table("classes") as batch_op:
        if not _has_col(insp, "classes", "academic_year_id"):
            batch_op.add_column(sa.Column("academic_year_id", sa.String(64), nullable=True))
        if not _has_col(insp, "classes", "medium_lang"):
            batch_op.add_column(sa.Column("medium_lang", sa.String(16), nullable=False, server_default="hi-IN"))
        if not _has_col(insp, "classes", "rubric_id"):
            batch_op.add_column(sa.Column("rubric_id", sa.String(64), nullable=True))
        if not _has_col(insp, "classes", "status"):
            batch_op.add_column(sa.Column("status", sa.String(24), nullable=False, server_default="active"))
        if not _has_col(insp, "classes", "is_demo"):
            batch_op.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table("students") as batch_op:
        if not _has_col(insp, "students", "home_lang"):
            batch_op.add_column(sa.Column("home_lang", sa.String(16), nullable=False, server_default="hi-IN"))
        if not _has_col(insp, "students", "status"):
            batch_op.add_column(sa.Column("status", sa.String(24), nullable=False, server_default="active"))
        if not _has_col(insp, "students", "pen_enc"):
            batch_op.add_column(sa.Column("pen_enc", sa.Text(), nullable=True))
        if not _has_col(insp, "students", "pen_hash"):
            batch_op.add_column(sa.Column("pen_hash", sa.String(64), nullable=True))
        if not _has_col(insp, "students", "support_note"):
            batch_op.add_column(sa.Column("support_note", sa.Text(), nullable=True))
        if not _has_col(insp, "students", "joined_on"):
            batch_op.add_column(sa.Column("joined_on", sa.String(16), nullable=True))
        if not _has_col(insp, "students", "left_on"):
            batch_op.add_column(sa.Column("left_on", sa.String(16), nullable=True))
        if not _has_col(insp, "students", "meta_version"):
            batch_op.add_column(sa.Column("meta_version", sa.Integer(), nullable=False, server_default="1"))
        if not _has_col(insp, "students", "is_demo"):
            batch_op.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table("consents") as batch_op:
        if not _has_col(insp, "consents", "informed_via"):
            batch_op.add_column(sa.Column("informed_via", sa.String(40), nullable=False, server_default="ptm_in_person"))
        if not _has_col(insp, "consents", "informed_at"):
            batch_op.add_column(sa.Column("informed_at", sa.String(40), nullable=True))

    with op.batch_alter_table("assessments") as batch_op:
        if not _has_col(insp, "assessments", "cycle_id"):
            batch_op.add_column(sa.Column("cycle_id", sa.String(64), nullable=True))
        if not _has_col(insp, "assessments", "content_kind"):
            batch_op.add_column(sa.Column("content_kind", sa.String(24), nullable=False, server_default="unknown_text"))
        if not _has_col(insp, "assessments", "is_demo"):
            batch_op.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))

    from apps.api.db import Base
    Base.metadata.create_all(bind=bind)

    sch = bind.execute(sa.text("SELECT id, org_path FROM orgs WHERE id = 'sch-bharatpur-01'")).fetchone()
    if sch:
        org_path = sch[1]
        ay_exists = bind.execute(sa.text("SELECT id FROM academic_years WHERE id = 'ay-2026-27'")).fetchone()
        if not ay_exists:
            bind.execute(
                sa.text(
                    "INSERT INTO academic_years (id, school_id, org_path, label, start_date, end_date, status, is_demo) "
                    "VALUES ('ay-2026-27', 'sch-bharatpur-01', :op, '2026-27', '2026-04-01', '2027-03-31', 'active', :demo)"
                ),
                {"op": org_path, "demo": True},
            )
        for cid, lbl, sd, ed, kind in [
            ("cyc-2026-baseline", "Term 1 (Baseline)", "2026-04-01", "2026-08-31", "baseline"),
            ("cyc-2026-midline", "Term 2 (Midline)", "2026-09-01", "2026-12-31", "midline"),
            ("cyc-2026-endline", "Term 3 (Endline)", "2027-01-01", "2027-03-31", "endline"),
        ]:
            if not bind.execute(sa.text("SELECT id FROM cycles WHERE id = :id"), {"id": cid}).fetchone():
                bind.execute(
                    sa.text(
                        "INSERT INTO cycles (id, school_id, org_path, academic_year_id, label, start_date, end_date, kind, is_demo) "
                        "VALUES (:id, 'sch-bharatpur-01', :op, 'ay-2026-27', :lbl, :sd, :ed, :kind, :demo)"
                    ),
                    {"id": cid, "op": org_path, "lbl": lbl, "sd": sd, "ed": ed, "kind": kind, "demo": True},
                )
        bind.execute(
            sa.text(
                "UPDATE assessments SET cycle_id = CASE "
                "WHEN lower(cycle_label) LIKE '%midline%' OR lower(cycle_label) LIKE '%term 2%' THEN 'cyc-2026-midline' "
                "WHEN lower(cycle_label) LIKE '%endline%' OR lower(cycle_label) LIKE '%term 3%' THEN 'cyc-2026-endline' "
                "ELSE 'cyc-2026-baseline' END "
                "WHERE cycle_id IS NULL"
            )
        )


def downgrade() -> None:
    for tbl in [
        "feedback_entries",
        "rights_requests",
        "guardian_reports",
        "anecdotal_notes",
        "cycle_student_statuses",
        "rubric_ratings",
        "class_rubric_assignments",
        "rubrics",
        "support_plans",
        "level_recommendations",
        "student_level_state",
        "reading_levels",
        "content_items",
        "content_sources",
        "import_jobs",
        "rollover_batches",
        "cycles",
        "academic_years",
        "teacher_class_assignments",
        "api_tokens",
        "revoked_tokens",
    ]:
        op.drop_table(tbl)
