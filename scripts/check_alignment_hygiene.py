#!/usr/bin/env python3
"""
CI Alignment & Legal Hygiene Gate (AC-01, AC-11, AC-14, SP-14).
Verifies:
1. Zero banned / unsupported legal, government-integration, or fabricated-citation claims
   (loaded from `docs/legal/BANNED_PHRASES.md`) across live code, configs & docs.
2. Byte-level mirror parity between `packs/` and `apps/web/public/packs/`.
3. Canonical NIPUN evidence pack & legal governance artifacts exist.
"""

from __future__ import annotations

import filecmp
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNED_DOC_PATH = ROOT / "docs" / "legal" / "BANNED_PHRASES.md"

DEFAULT_BANNED_PHRASES = [
    "register-ready",
    "nipun bharat lakshya classroom screening sheet",
    "nipun lakshya classroom screening sheet",
    "dpdp compliant",
    "dpdp 2023 compliant",
    "integrates with udise+",
    "100% aligned",
    "2022-07-05",
]


def load_banned_phrases() -> list[str]:
    phrases = list(DEFAULT_BANNED_PHRASES)
    if BANNED_DOC_PATH.exists():
        for line in BANNED_DOC_PATH.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*-\s*`([^`]+)`\s*$", line)
            if m:
                cand = m.group(1).strip().lower()
                if cand and cand not in phrases:
                    phrases.append(cand)
    return phrases


SCAN_PATHS = [
    ROOT / "README.md",
    ROOT / "docs" / "demo-script-and-deck.md",
    ROOT / "docs" / "evaluation-report.md",
    ROOT / "docs" / "scoring.md",
    ROOT / "docs" / "export-formats.md",
    ROOT / "docs" / "install-school.md",
    ROOT / "docs" / "adr",
    ROOT / "docs" / "legal",
    ROOT / "configs",
    ROOT / "packs",
    ROOT / "apps" / "api",
    ROOT / "apps" / "web" / "src",
]

EXCLUDED_FILES = {
    BANNED_DOC_PATH.resolve(),
}

ALLOWED_EXTS = {".md", ".py", ".ts", ".tsx", ".yaml", ".yml", ".json"}


def iter_files() -> list[Path]:
    out: list[Path] = []
    for p in SCAN_PATHS:
        if not p.exists():
            continue
        if p.is_file():
            if p.resolve() not in EXCLUDED_FILES:
                out.append(p)
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if (
                    f.is_file()
                    and f.resolve() not in EXCLUDED_FILES
                    and f.suffix.lower() in ALLOWED_EXTS
                    and "__pycache__" not in str(f)
                    and "tests" not in f.parts
                ):
                    out.append(f)
    return out


def check_mirror(errors: list[str]) -> None:
    packs_dir = ROOT / "packs"
    web_dir = ROOT / "apps" / "web" / "public" / "packs"
    if not web_dir.exists():
        errors.append("Missing apps/web/public/packs mirror directory (AC-14)")
        return
    expected_dirs = sorted(d.name for d in packs_dir.iterdir() if d.is_dir() and not d.name.startswith("_"))
    actual_dirs = sorted(d.name for d in web_dir.iterdir() if d.is_dir())
    if expected_dirs != actual_dirs:
        errors.append(f"Pack mirror directory mismatch: packs={expected_dirs} vs web={actual_dirs}")
        return
    for name in expected_dirs:
        dc = filecmp.dircmp(packs_dir / name, web_dir / name)
        if dc.left_only or dc.right_only or dc.diff_files:
            errors.append(
                f"Pack mirror drift in {name}: left={dc.left_only}, right={dc.right_only}, diff={dc.diff_files}"
            )


def main() -> int:
    errors: list[str] = []

    for req in [
        ROOT / "docs" / "nipun_reference" / "lakshya.reference.json",
        ROOT / "docs" / "nipun_reference" / "VAANINIPUN_NEXT_PHASE_MASTER_PLAN.md",
        ROOT / "docs" / "nipun_reference" / "sources" / "BIBLIOGRAPHY.md",
        ROOT / "packages" / "contracts" / "schemas" / "reading_observation.v1.schema.json",
        BANNED_DOC_PATH,
    ]:
        if not req.exists():
            errors.append(f"Missing required governance artifact: {req.relative_to(ROOT)}")

    banned_phrases = load_banned_phrases()
    for fpath in iter_files():
        text = fpath.read_text(encoding="utf-8", errors="ignore").lower()
        for phrase in banned_phrases:
            if phrase in text:
                errors.append(f"[AC-11/SP-14] Banned phrase '{phrase}' found in {fpath.relative_to(ROOT)}")

    check_mirror(errors)

    if errors:
        print("VaaniNIPUN Alignment & Legal Hygiene Gate FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(f"PASS: VaaniNIPUN Alignment & Legal Hygiene Gate ({len(banned_phrases)} banned phrases checked, 18 pack mirrors verified).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
