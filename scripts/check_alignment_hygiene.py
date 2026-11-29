#!/usr/bin/env python3
"""
CI Alignment Hygiene Gate (AC-01, AC-11, AC-14).
Verifies:
1. Zero banned / unsupported legal, government-integration, or fabricated-citation claims across live code, configs & docs.
2. Byte-level mirror parity between `packs/` and `apps/web/public/packs/`.
3. Canonical NIPUN evidence pack & bibliography registry exist under `docs/nipun_reference/`.
"""

from __future__ import annotations

import filecmp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BANNED_PHRASES = [
    "register-ready",
    "nipun bharat lakshya classroom screening sheet",
    "nipun lakshya classroom screening sheet",
    "dpdp compliant",
    "dpdp 2023 compliant",
    "integrates with udise+",
    "100% aligned",
    "2022-07-05",
]

SCAN_PATHS = [
    ROOT / "README.md",
    ROOT / "docs" / "demo-script-and-deck.md",
    ROOT / "docs" / "evaluation-report.md",
    ROOT / "docs" / "scoring.md",
    ROOT / "docs" / "adr",
    ROOT / "configs",
    ROOT / "packs",
    ROOT / "apps" / "api",
    ROOT / "apps" / "web" / "src",
]

ALLOWED_EXTS = {".md", ".py", ".ts", ".tsx", ".yaml", ".yml", ".json"}


def iter_files() -> list[Path]:
    out: list[Path] = []
    for p in SCAN_PATHS:
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() in ALLOWED_EXTS and "__pycache__" not in str(f):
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

    # 1. Evidence registry check
    for req in [
        ROOT / "docs" / "nipun_reference" / "lakshya.reference.json",
        ROOT / "docs" / "nipun_reference" / "VAANINIPUN_NEXT_PHASE_MASTER_PLAN.md",
        ROOT / "docs" / "nipun_reference" / "sources" / "BIBLIOGRAPHY.md",
        ROOT / "packages" / "contracts" / "schemas" / "reading_observation.v1.schema.json",
    ]:
        if not req.exists():
            errors.append(f"Missing required NIPUN reference artifact: {req.relative_to(ROOT)}")

    # 2. Banned phrase scan (AC-11)
    for fpath in iter_files():
        text = fpath.read_text(encoding="utf-8", errors="ignore").lower()
        for phrase in BANNED_PHRASES:
            if phrase in text:
                errors.append(f"[AC-11] Banned phrase '{phrase}' found in {fpath.relative_to(ROOT)}")

    # 3. Mirror parity check (AC-14)
    check_mirror(errors)

    if errors:
        print("VaaniNIPUN Alignment Hygiene Gate FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("PASS: VaaniNIPUN Alignment Hygiene Gate (AC-01, AC-11, AC-14) verified cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
