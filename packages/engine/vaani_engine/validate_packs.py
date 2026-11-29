"""CLI entrypoint: `python -m vaani_engine.validate_packs`."""

from __future__ import annotations

import sys
from vaani_engine.packs import validate_all_packs


def main() -> int:
    ok, errors, summaries = validate_all_packs()
    print("VaaniNIPUN Language Pack Validator v2 (MOD-02 / AC-01..AC-12)")
    print("=" * 78)
    for s in summaries:
        print(
            f"  [OK] {s['code']:<6} | {s['name']:<16} | {s['script']} "
            f"| {s['wave']:<6} | {s['readiness']} | Passages={s['passages']:<2} | Status={s['status']}"
        )
    if not ok:
        print("\nValidation FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print(f"\nAll {len(summaries)} Indian language packs passed NFC, schema, NIPUN Lakshya citation, passage sentence-count, and readiness governance checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
