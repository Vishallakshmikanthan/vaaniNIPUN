#!/usr/bin/env python3
"""
SP-13.3: Nightly Encrypted Backup & Clean-Database Restore Rehearsal Script.
Creates a Fernet-encrypted school backup, wipes/creates a fresh temporary SQLite database,
restores the encrypted archive, and asserts 100% row parity across classes, students, and observations.
"""

from __future__ import annotations

import base64
import json
import sys
import tempfile
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from apps.api.db import (
    AssessmentModel,
    Base,
    ClassModel,
    OrgModel,
    SessionLocal,
    StudentModel,
    _derive_fernet,
    ensure_system_reference_rows,
    init_and_seed_db,
)
from apps.api.routers.school_admin_and_roster import _export_school_bundle_dict


def run_rehearsal() -> dict[str, int]:
    init_and_seed_db()
    with SessionLocal() as src_db:
        sch = src_db.scalar(select(OrgModel).where(OrgModel.type == "school"))
        if not sch:
            raise RuntimeError("No school found in source database to back up.")
        bundle = _export_school_bundle_dict(src_db, sch)

    cipher_bytes = _derive_fernet().encrypt(json.dumps(bundle, ensure_ascii=False).encode("utf-8"))
    b64_payload = base64.b64encode(cipher_bytes).decode("ascii")

    # Restore onto a brand-new isolated SQLite file
    with tempfile.TemporaryDirectory() as tmpdir:
        clean_db_path = Path(tmpdir) / "clean_restore_check.db"
        clean_engine = create_engine(f"sqlite:///{clean_db_path.as_posix()}", future=True)
        Base.metadata.create_all(bind=clean_engine)
        CleanSession = sessionmaker(bind=clean_engine, future=True)

        decrypted = json.loads(_derive_fernet().decrypt(base64.b64decode(b64_payload)).decode("utf-8"))
        with CleanSession() as dst_db:
            ensure_system_reference_rows(dst_db)
            dst_db.add(OrgModel(**decrypted["school"]))
            for c in decrypted["classes"]:
                dst_db.add(ClassModel(**c))
            for s in decrypted["students"]:
                dst_db.add(StudentModel(**s))
            for a in decrypted["assessments"]:
                dst_db.add(AssessmentModel(**a))
            dst_db.commit()

            cls_n = len(dst_db.scalars(select(ClassModel.id)).all())
            stu_n = len(dst_db.scalars(select(StudentModel.id)).all())
            asm_n = len(dst_db.scalars(select(AssessmentModel.id)).all())

        clean_engine.dispose()

    assert cls_n == len(bundle["classes"]), "Class count mismatch on restore"
    assert stu_n == len(bundle["students"]), "Student count mismatch on restore"
    assert asm_n == len(bundle["assessments"]), "Observation count mismatch on restore"
    return {"classes": cls_n, "students": stu_n, "assessments": asm_n}


if __name__ == "__main__":
    counts = run_rehearsal()
    print(f"PASS: Encrypted backup & clean restore rehearsal verified -> {counts}")
    sys.exit(0)
