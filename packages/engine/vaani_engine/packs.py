"""MOD-02: Language Pack Loader & Schema/Linguistic Validator."""

from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema

DEFAULT_PACKS_DIR = Path(__file__).resolve().parents[3] / "packs"


def _find_packs_dir(packs_dir: Path | str | None = None) -> Path:
    if packs_dir:
        return Path(packs_dir)
    if DEFAULT_PACKS_DIR.exists():
        return DEFAULT_PACKS_DIR
    alt = Path("/app/packs")
    if alt.exists():
        return alt
    return Path("packs").resolve()


@lru_cache(maxsize=32)
def load_pack(code: str, packs_dir: str | None = None) -> dict[str, Any]:
    root = _find_packs_dir(packs_dir)
    pack_dir = root / code
    if not pack_dir.exists():
        raise FileNotFoundError(f"Language pack not found: {code} in {root}")

    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    files = manifest["files"]
    return {
        "manifest": manifest,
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
        manifest_path = sub / "manifest.json"
        if sub.is_dir() and manifest_path.exists():
            manifests.append(json.loads(manifest_path.read_text(encoding="utf-8")))
    # Sort Tier A first, then alphabetical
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

    pack_dirs = [d for d in sorted(root.iterdir()) if d.is_dir()]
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
        try:
            jsonschema.validate(instance=manifest, schema=schema)
        except jsonschema.ValidationError as exc:
            errors.append(f"[{code}] Manifest schema error: {exc.message}")

        _check_nfc_recursive(bundle, code, errors)

        if not manifest.get("review_log"):
            errors.append(f"[{code}] Missing review_log entries")

        missing_ui = required_ui_keys - set(bundle["ui"].keys())
        if missing_ui:
            errors.append(f"[{code}] Missing UI keys: {sorted(missing_ui)}")

        passages = bundle["passages"]
        if not passages:
            errors.append(f"[{code}] Must contain at least 1 passage")
        for pas in passages:
            if pas.get("word_count", 0) < 15:
                errors.append(f"[{code}:{pas.get('id')}] Passage too short (<15 words)")
            if not pas.get("author_note"):
                errors.append(f"[{code}:{pas.get('id')}] Missing copyright-clean author_note")

        benchmarks = bundle["benchmarks"]
        if not benchmarks:
            errors.append(f"[{code}] Must contain benchmark rows")
        for b in benchmarks:
            if not b.get("source"):
                errors.append(f"[{code}:grade-{b.get('grade')}] Benchmark row missing mandatory source field")

        summaries.append({
            "code": code,
            "name": manifest["name"],
            "script": manifest["script"],
            "tier": manifest["tier"],
            "passages": len(passages),
            "benchmarks": len(benchmarks),
            "status": manifest["status"],
        })

    return len(errors) == 0, errors, summaries
