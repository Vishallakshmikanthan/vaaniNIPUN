# ADR-001: Isomorphic TypeScript + Python ORF Engine (`MOD-03`)

- **Status:** Accepted (2026-11-28)
- **Context:** Primary schools in rural/semi-urban India operate under intermittent 2G or zero connectivity. A server-only Python scoring engine prevents teachers from scoring manual running-records or recalculating WCPM on word-chip overrides while offline.
- **Decision:** Implement the deterministic linguistic normalizer, akshara segmenter, articulatory G2P distance, semi-global Needleman-Wunsch aligner, prosody analyzer, and voice-command slot parser identically in zero-dependency TypeScript (`@vaani/orf-engine`) and Python (`vaani_engine`), verified against shared golden test suites in CI.
- **Consequences:** `<5 ms` client-side offline scoring and instant word-override recalculation on ₹6,000 Android phones, with 100% deterministic server parity during batch sync and dual-pass speech worker scoring.
