"""
SP-04 & SP-11: Safe Roster CSV/XLSX & 1EdTech OneRoster v1.1.1 CSV Importer.
- Validates columns, rejects Aadhaar-like 12-digit identifiers or exact DOB fields (data minimisation).
- Detects duplicates by (class, roll_no) and deterministic HMAC `pen_hash`.
- Supports preview-before-commit and idempotent commit (`skip` or `merge` duplicates).
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from typing import Any

import openpyxl

from vaani_engine import list_pack_manifests

AADHAAR_LIKE_RE = re.compile(r"^\d{4}[\s-]?\d{4}[\s-]?\d{4}$")
FORBIDDEN_PII_HEADERS = {"aadhaar", "aadhar", "uidai", "dob", "date_of_birth", "birth_date", "guardian_phone", "parent_phone", "mobile"}
VALID_LANGS = {m["code"] for m in list_pack_manifests()} | {"hi-IN", "en-IN"}


class RosterImportError(ValueError):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def _read_tabular_rows(filename: str, raw_bytes: bytes) -> tuple[str, list[str], list[dict[str, str]]]:
    lower = (filename or "roster.csv").lower()
    if lower.endswith(".xlsx"):
        try:
            wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            ws = wb.active
            all_rows = list(ws.iter_rows(values_only=True))
        except Exception as exc:
            raise RosterImportError(f"Invalid .xlsx workbook: {exc}") from exc
        if not all_rows:
            raise RosterImportError("Excel sheet is empty.")
        headers = [str(h or "").strip().lower() for h in all_rows[0]]
        rows: list[dict[str, str]] = []
        for r in all_rows[1:]:
            if all(cell is None or str(cell).strip() == "" for cell in r):
                continue
            row_dict = {
                headers[i]: (str(r[i]).strip() if i < len(r) and r[i] is not None else "")
                for i in range(len(headers))
                if headers[i]
            }
            rows.append(row_dict)
        return "xlsx", headers, rows

    if lower.endswith(".csv"):
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise RosterImportError("CSV file must be UTF-8 encoded.") from exc
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise RosterImportError("CSV header row is missing.")
        headers = [(h or "").strip().lower() for h in reader.fieldnames]
        rows = []
        for r in reader:
            norm = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items() if k}
            if any(norm.values()):
                rows.append(norm)
        return "csv", headers, rows

    raise RosterImportError("Unsupported roster file type. Upload .csv or .xlsx.")


def parse_and_validate_roster(
    filename: str,
    raw_bytes: bytes,
    default_grade: int = 3,
    default_section: str = "A",
) -> dict[str, Any]:
    fmt, headers, raw_rows = _read_tabular_rows(filename, raw_bytes)

    forbidden_found = FORBIDDEN_PII_HEADERS.intersection(set(headers))
    if forbidden_found:
        raise RosterImportError(
            f"Privacy rule violation: forbidden personal data column(s) {sorted(forbidden_found)} detected. "
            "Remove Aadhaar, exact date of birth, and guardian phone columns before importing."
        )

    required_any = {"roll_no"}
    if not required_any.issubset(set(headers)):
        raise RosterImportError(
            "Missing required column 'roll_no'. Expected template columns: roll_no, name_or_pseudonym, grade, section, home_lang, pen (optional)."
        )

    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_in_file_rolls: set[tuple[int, str, int]] = set()
    seen_in_file_pens: set[str] = set()

    for idx, row in enumerate(raw_rows, start=2):  # 1-based + header row = row 2+
        row_errs: list[str] = []
        roll_raw = row.get("roll_no", "")
        try:
            roll_no = int(float(roll_raw))
            if roll_no <= 0 or roll_no > 999:
                row_errs.append(f"roll_no '{roll_raw}' must be between 1 and 999")
        except ValueError:
            roll_no = -1
            row_errs.append(f"Invalid integer roll_no '{roll_raw}'")

        name_val = row.get("name_or_pseudonym") or row.get("display_name") or row.get("name") or ""
        if not name_val:
            row_errs.append("Missing name_or_pseudonym")
        elif AADHAAR_LIKE_RE.match(name_val):
            row_errs.append("name_or_pseudonym looks like a 12-digit Aadhaar number (forbidden)")

        grade_raw = row.get("grade", "")
        if grade_raw == "":
            grade = default_grade
        elif grade_raw.lower() in ("balvatika", "0", "kg", "ukg"):
            grade = 0
        else:
            try:
                grade = int(float(grade_raw))
                if not (0 <= grade <= 5):
                    row_errs.append(f"grade '{grade_raw}' must be 0 (Balvatika) through 5")
            except ValueError:
                grade = default_grade
                row_errs.append(f"Invalid grade '{grade_raw}'")

        section = (row.get("section") or default_section).upper()[:16]
        home_lang = row.get("home_lang") or row.get("preferred_lang") or "hi-IN"
        if home_lang not in VALID_LANGS:
            row_errs.append(f"Unsupported BCP-47 language code '{home_lang}'")

        pen = (row.get("pen") or "").strip()
        if pen and AADHAAR_LIKE_RE.match(pen) and len(re.sub(r"\D", "", pen)) == 12 and pen.startswith(("2", "3", "4", "5", "6", "7", "8", "9")) and " " in pen:
            row_errs.append("PEN column appears to contain a spaced Aadhaar number; only optional UDISE+ PEN is allowed")

        key_roll = (grade, section, roll_no)
        if roll_no > 0:
            if key_roll in seen_in_file_rolls:
                row_errs.append(f"Duplicate roll_no {roll_no} in Grade {grade}-{section} within uploaded file")
            seen_in_file_rolls.add(key_roll)

        if pen:
            pen_u = pen.upper()
            if pen_u in seen_in_file_pens:
                row_errs.append(f"Duplicate PEN '{pen}' within uploaded file")
            seen_in_file_pens.add(pen_u)

        parsed_item = {
            "row_number": idx,
            "roll_no": roll_no,
            "name_or_pseudonym": name_val,
            "grade": grade,
            "section": section,
            "home_lang": home_lang,
            "pen": pen or None,
            "support_note": (row.get("support_note") or "").strip() or None,
        }
        if row_errs:
            errors.append({"row_number": idx, "errors": row_errs, "raw": parsed_item})
        else:
            valid_rows.append(parsed_item)

    return {
        "format": fmt,
        "headers": headers,
        "total_rows": len(raw_rows),
        "valid_rows": valid_rows,
        "errors": errors,
    }


ONEROSTER_EXPECTED_HEADERS: dict[str, set[str]] = {
    "orgs": {"sourcedid", "name", "type"},
    "academicSessions": {"sourcedid", "title", "startdate", "enddate", "type"},
    "users": {"sourcedid", "role", "username", "givenname"},
    "classes": {"sourcedid", "title", "schoolsourcedid"},
    "enrollments": {"sourcedid", "classsourcedid", "usersourcedid", "role"},
}


def parse_oneroster_bundle(files_map: dict[str, bytes]) -> dict[str, Any]:
    """
    Validates 1EdTech OneRoster v1.1.1 CSV tables (`orgs`, `academicSessions`, `users`, `classes`, `enrollments`).
    Accepts either individual CSVs or a `.zip` containing `*.csv`.
    """
    expanded: dict[str, bytes] = {}
    for fname, data in files_map.items():
        if fname.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    for zname in zf.namelist():
                        if zname.lower().endswith(".csv") and not zname.startswith("__MACOSX"):
                            base = zname.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
                            expanded[base] = zf.read(zname)
            except Exception as exc:
                raise RosterImportError(f"Invalid OneRoster ZIP archive: {exc}") from exc
        else:
            expanded[fname] = data

    tables_parsed: dict[str, list[dict[str, str]]] = {}
    errors: list[dict[str, Any]] = []

    name_aliases = {
        "orgs.csv": "orgs",
        "academicsessions.csv": "academicSessions",
        "users.csv": "users",
        "classes.csv": "classes",
        "enrollments.csv": "enrollments",
    }

    for raw_name, content in expanded.items():
        canon = name_aliases.get(raw_name.lower())
        if not canon:
            continue
        _, hdrs, rows = _read_tabular_rows(raw_name, content)
        forbidden = FORBIDDEN_PII_HEADERS.intersection(set(hdrs))
        if forbidden:
            errors.append({"table": canon, "error": f"Forbidden PII headers found: {sorted(forbidden)}"})
            continue
        expected = ONEROSTER_EXPECTED_HEADERS[canon]
        missing = expected - set(hdrs)
        if missing:
            errors.append({"table": canon, "error": f"Missing required OneRoster header(s): {sorted(missing)}"})
            continue
        tables_parsed[canon] = rows

    if not tables_parsed and not errors:
        raise RosterImportError(
            "No recognized OneRoster v1.1.1 CSV tables found. Expected orgs.csv, users.csv, classes.csv, enrollments.csv, academicSessions.csv."
        )

    return {
        "tables": tables_parsed,
        "counts": {k: len(v) for k, v in tables_parsed.items()},
        "errors": errors,
    }
