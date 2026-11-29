"""MOD-02: Language Pack Loader & Strict NIPUN v2 Schema/Governance Validator."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PACKS_DIR = REPO_ROOT / "packs"
ALLOWED_REGISTERED_SOURCES = {"S1", "S2", "S3", "S4"}
SCERT_SOURCE_RE = re.compile(r"^SCERT_[A-Z]{2,3}_[0-9]{4}_[A-Z0-9_-]+$")


def _find_packs_dir(packs_dir: Path | str | None = None) -> Path:
    if packs_dir:
        return Path(packs_dir)
    if DEFAULT_PACKS_DIR.exists():
        return DEFAULT_PACKS_DIR
    alt = Path("/app/packs")
    if alt.exists():
        return alt
    return Path("packs").resolve()


@lru_cache(maxsize=64)
def load_pack(code: str, packs_dir: str | None = None) -> dict[str, Any]:
    root = _find_packs_dir(packs_dir)
    pack_dir = root / code
    if not pack_dir.exists():
        raise FileNotFoundError(f"Language pack not found: {code} in {root}")

    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    files = manifest["files"]
    return {
        "manifest": manifest,
        "profile": json.loads((pack_dir / files["profile"]).read_text(encoding="utf-8")),
        "orthography": json.loads((pack_dir / files["orthography"]).read_text(encoding="utf-8")),
        "phonemes": json.loads((pack_dir / files["phonemes"]).read_text(encoding="utf-8")),
        "commands": json.loads((pack_dir / files["commands"]).read_text(encoding="utf-8")),
        "passages": json.loads((pack_dir / files["passages"]).read_text(encoding="utf-8")),
        "benchmarks": json.loads((pack_dir / files["benchmarks"]).read_text(encoding="utf-8")),
        "ui": json.loads((pack_dir / files["ui"]).read_text(encoding="utf-8")),
    }


def list_pack_manifests(packs_dir: str | None = None) -> list[dict[str, Any]]:
    root = _find_packs_dir(packs_dir)
    manifests: list[dict[str, Any]] = []
    for sub in sorted(root.iterdir()):
        if not sub.is_dir() or sub.name.startswith("_"):
            continue
        manifest_path = sub / "manifest.json"
        if manifest_path.exists():
            manifests.append(json.loads(manifest_path.read_text(encoding="utf-8")))
    # Sort Tier A -> B -> C, then alphabetical
    manifests.sort(key=lambda m: (m.get("tier", "Z"), m["code"]))
    return manifests


def _check_nfc_recursive(obj: Any, path: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        if unicodedata.normalize("NFC", obj) != obj:
            errors.append(f"Non-NFC string at {path}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_nfc_recursive(item, f"{path}[{idx}]", errors)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _check_nfc_recursive(k, f"{path}.{k}(key)", errors)
            _check_nfc_recursive(v, f"{path}.{k}", errors)


def _is_valid_source_id(src: str) -> bool:
    return src in ALLOWED_REGISTERED_SOURCES or bool(SCERT_SOURCE_RE.match(src))


def validate_all_packs(packs_dir: Path | str | None = None) -> tuple[bool, list[str], list[dict[str, Any]]]:
    root = _find_packs_dir(packs_dir)
    schema_path = root / "schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    summaries: list[dict[str, Any]] = []

    required_ui_keys = {
        "app.title",
        "app.subtitle",
        "nav.brief",
        "nav.assess",
        "nav.roster",
        "nav.packs",
        "nav.privacy",
        "action.start_demo",
        "action.start_reading",
        "action.approve_save",
        "ethics.footer",
    }

    pack_dirs = [d for d in sorted(root.iterdir()) if d.is_dir() and not d.name.startswith("_")]
    if not pack_dirs:
        return False, ["No language pack directories found."], []

    for pdir in pack_dirs:
        code = pdir.name
        mpath = pdir / "manifest.json"
        if not mpath.exists():
            errors.append(f"[{code}] Missing manifest.json")
            continue

        bundle = load_pack(code, str(root))
        manifest = bundle["manifest"]
        profile = bundle["profile"]
        try:
            jsonschema.validate(instance=manifest, schema=schema)
        except jsonschema.ValidationError as exc:
            errors.append(f"[{code}] Manifest schema error: {exc.message}")

        _check_nfc_recursive(bundle, code, errors)

        if not manifest.get("review_log"):
            errors.append(f"[{code}] Missing review_log entries")

        # AC-12: Validate profile.json readiness level & ASR verification matrix
        rlevel = profile.get("readiness_level")
        if rlevel not in ("L0", "L1", "L2", "L3", "L4"):
            errors.append(f"[{code}] Invalid profile.readiness_level: {rlevel}")
        if rlevel != manifest.get("readiness_level"):
            errors.append(f"[{code}] Manifest readiness_level != profile readiness_level")
        if not profile.get("asr_verification"):
            errors.append(f"[{code}] Missing profile.asr_verification matrix")

        missing_ui = required_ui_keys - set(bundle["ui"].keys())
        if missing_ui:
            errors.append(f"[{code}] Missing UI keys: {sorted(missing_ui)}")

        # AC-08: Passages validation (Balvatika, C1, C2 8-10 sentences, C3 8-10 sentences + 4 Qs)
        passages = bundle["passages"]
        if not passages:
            errors.append(f"[{code}] Must contain passages")
        has_c2 = False
        has_c3 = False
        for pas in passages:
            pid = pas.get("id")
            grade = int(pas.get("grade", -1))
            if not pas.get("author_note"):
                errors.append(f"[{code}:{pid}] Missing copyright-clean author_note")
            if pas.get("review_status") not in ("draft_unreviewed", "educator_reviewed"):
                errors.append(f"[{code}:{pid}] Missing valid review_status")
            if pas.get("unknown_text_eligible") is not True:
                errors.append(f"[{code}:{pid}] Must declare unknown_text_eligible: true")
            if grade in (2, 3):
                sc = int(pas.get("sentence_count", 0))
                if not (8 <= sc <= 10):
                    errors.append(f"[{code}:{pid}] Grade {grade} passage must have 8-10 sentences (got {sc})")
                qs = pas.get("questions", [])
                if grade == 3:
                    has_c3 = True
                    if len(qs) < 4:
                        errors.append(f"[{code}:{pid}] Grade 3 passage must have at least 4 comprehension questions (got {len(qs)})")
                if grade == 2:
                    has_c2 = True
                    if len(qs) < 3:
                        errors.append(f"[{code}:{pid}] Grade 2 passage must have at least 3 comprehension questions (got {len(qs)})")
        if not has_c2 or not has_c3:
            errors.append(f"[{code}] Must provide both Class 2 and Class 3 unseen passages")

        # AC-01..AC-07: Strict NIPUN Benchmark Model v2 checks
        benchmarks = bundle["benchmarks"]
        raw_bench_text = (pdir / "benchmarks.json").read_text(encoding="utf-8")
        if "2022-07-05" in raw_bench_text:
            errors.append(f"[{code}] Forbidden fabricated date '2022-07-05' found in benchmarks.json")
        if not benchmarks:
            errors.append(f"[{code}] Must contain benchmark rows")
        grades_seen = set()
        for b in benchmarks:
            g = int(b.get("grade", -1))
            grades_seen.add(g)
            if "accuracy_min" in b:
                errors.append(f"[{code}:grade-{g}] Forbidden accuracy_min key present (AC-05)")
            srefs = b.get("source_refs") or []
            if not srefs:
                errors.append(f"[{code}:grade-{g}] Missing mandatory source_refs (AC-01)")
            for sr in srefs:
                sid = str(sr.get("source", ""))
                if not _is_valid_source_id(sid):
                    errors.append(f"[{code}:grade-{g}] Unregistered source ID '{sid}' (AC-01)")
            if g == 1 and (b.get("stage_mode") != "sentence_reading" or b.get("wcpm_min") is not None):
                errors.append(f"[{code}:grade-1] Class 1 must use sentence_reading with no WCPM target (AC-02)")
            if g == 2:
                band = b.get("wcpm_band") or {}
                if b.get("stage_mode") != "orf_band" or band.get("lower") != 45 or band.get("upper") != 60:
                    errors.append(f"[{code}:grade-2] Class 2 must use orf_band 45-60 (AC-03)")
            if g == 3:
                comp = b.get("comprehension") or {}
                if b.get("stage_mode") != "orf_min_plus_comprehension" or b.get("wcpm_min") != 60 or comp.get("asked") != 4 or comp.get("min_correct") != 3:
                    errors.append(f"[{code}:grade-3] Class 3 must require >=60 WCPM and 3/4 comprehension (AC-04)")
            if g in (4, 5) and b.get("stage_mode") != "observation_only":
                errors.append(f"[{code}:grade-{g}] Grades 4-5 must use observation_only (AC-06)")

        for req_g in (0, 1, 2, 3, 4, 5):
            if req_g not in grades_seen:
                errors.append(f"[{code}] Missing benchmark row for grade {req_g}")

        summaries.append({
            "code": code,
            "name": manifest["name"],
            "script": manifest["script"],
            "tier": manifest["tier"],
            "wave": manifest.get("wave", "wave_1"),
            "readiness": rlevel,
            "passages": len(passages),
            "benchmarks": len(benchmarks),
            "status": manifest["status"],
        })

    return len(errors) == 0, errors, summaries
