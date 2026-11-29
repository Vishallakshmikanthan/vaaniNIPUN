"""CLI entrypoint: `python -m vaani_engine.validate_packs`."""

from __future__ import annotations

import sys
from vaani_engine.packs import validate_all_packs


def main() -> int:
    ok, errors, summaries = validate_all_packs()
    print("VaaniNIPUN Language Pack Validator (MOD-02)")
    print("=" * 64)
    for s in summaries:
        print(
            f"  [OK] {s['code']:<6} | {s['name']:<16} | Script={s['script']} "
            f"| Tier={s['tier']} | Passages={s['passages']} | Status={s['status']}"
        )
    if not ok:
        print("\nValidation FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print(f"\nAll {len(summaries)} language packs passed NFC, schema, UI, and benchmark governance checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
