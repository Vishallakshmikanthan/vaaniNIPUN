# ADR-002: Language Packs Strictly as Validated Data (`MOD-02`)

- **Status:** Accepted (2026-11-28)
- **Context:** NEP 2020 and NIPUN Bharat prioritize mother-tongue foundational literacy across 22+ scheduled languages and regional dialects. Hardcoding script branches (`if lang == "hi-IN"`) makes scaling brittle and opaque to educators.
- **Decision:** Keep zero language-specific `if/else` branches in engine code. Every script's viramas, canonical replacements, positional voicing flags, G2P tables, dialect equivalence pairs, spoken number words, leveled original passages, and source-cited benchmarks reside in `packs/<bcp47>/*.json`, gated in CI by `python -m vaani_engine.validate_packs`.
- **Consequences:** Onboarding any scheduled or tribal language is a pure curriculum data task reviewed by native-speaking educators.
