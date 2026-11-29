"""VaaniNIPUN Core Scoring, Alignment, Phonetic & Voice Command Engine (v2.0.0)."""

from vaani_engine.aligner import align_reading
from vaani_engine.commands import parse_teacher_command
from vaani_engine.contracts import ENGINE_VERSION, OBSERVATION_SCHEMA_VERSION
from vaani_engine.linguistics import (
    g2p,
    normalize_token,
    phon_distance,
    segment_aksharas,
    tokenize_passage,
)
from vaani_engine.packs import list_pack_manifests, load_pack, validate_all_packs
from vaani_engine.scorer import (
    apply_comprehension_and_notes,
    apply_word_override,
    score_assessment,
)

__version__ = ENGINE_VERSION

__all__ = [
    "ENGINE_VERSION",
    "OBSERVATION_SCHEMA_VERSION",
    "__version__",
    "align_reading",
    "apply_comprehension_and_notes",
    "apply_word_override",
    "g2p",
    "list_pack_manifests",
    "load_pack",
    "normalize_token",
    "parse_teacher_command",
    "phon_distance",
    "score_assessment",
    "segment_aksharas",
    "tokenize_passage",
    "validate_all_packs",
]
