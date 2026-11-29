"""MOD-01: Shared Pydantic v2 Contracts for VaaniNIPUN Engine & API."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

ENGINE_VERSION = "1.0.0"
CONTRACT_VERSION = "1.0.0"

WordStatus = Literal[
    "correct",
    "omitted",
    "substituted",
    "self_corrected",
    "uncertain",
    "unattempted",
]

CadenceLabel = Literal["fluent", "hesitant", "word_by_word"]
ProsodyQuality = Literal["exact", "approximate"]

BenchmarkStatus = Literal[
    "met",
    "approaching",
    "not_yet",
    "provisional_met",
    "provisional_approaching",
    "provisional_not_yet",
]

AssessmentMode = Literal[
    "simulator", "webspeech", "dual_pass", "manual", "sarvam", "bhashini"
]

TeacherCommandIntent = Literal[
    "SET_STUDENT",
    "APPROVE_WORD",
    "MARK_WRONG",
    "MARK_OMITTED",
    "REDO",
    "UNDO",
    "SAVE",
    "NEXT_STUDENT",
    "START_READING",
    "UNKNOWN",
]


class SpeechSegment(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)


class RecognizedWordInput(BaseModel):
    text: str
    start_ms: int | None = None
    end_ms: int | None = None
    confidence: float | None = None
    gop_score: float | None = None


class AlignedWordResult(BaseModel):
    idx: int
    expected: str
    norm_key: str
    heard: str | None = None
    status_auto: WordStatus
    status_final: WordStatus
    akshara_count: int
    aksharas: list[str]
    phon_dist: float
    gop_score: float | None = None
    confidence: float | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    pause_before_ms: int = 0
    is_phrase_boundary: bool = False
    is_hesitation: bool = False
    is_repetition: bool = False
    is_line_skip: bool = False
    self_correction_attempt: str | None = None
    override_reason: str | None = None


class InsertedWordToken(BaseModel):
    after_passage_idx: int
    heard: str
    start_ms: int | None = None
    end_ms: int | None = None


class ProsodyMetrics(BaseModel):
    pause_count: int
    long_hesitation_count: int
    boundary_pause_ratio: float
    off_boundary_pauses: int
    pause_time_ratio: float
    aksharas_per_sec: float
    word_by_word_index: float
    cadence: CadenceLabel
    prosody_quality: ProsodyQuality


class FluencyMetrics(BaseModel):
    words_total: int
    words_attempted: int
    words_correct: int
    errors: int
    omissions: int
    substitutions: int
    self_corrections: int
    repetitions: int
    insertions: int
    uncertain_count: int
    line_skips: int
    elapsed_sec: float
    wcpm: float
    wcpm_optimistic: float
    wcpm_pessimistic: float
    aksharas_per_min: float
    accuracy_pct: float
    prosody: ProsodyMetrics


class BenchmarkEvaluation(BaseModel):
    status: BenchmarkStatus
    wcpm_target: float
    accuracy_target: float
    is_provisional: bool
    source: str
    reason: str


class VersionStamp(BaseModel):
    engine: str = ENGINE_VERSION
    pack: str
    benchmarks: str


class AssessmentScoringResult(BaseModel):
    assessment_id: str
    student_id: str
    passage_id: str
    lang: str
    grade: int
    mode: AssessmentMode
    approved: bool = False
    override_count: int = 0
    metrics: FluencyMetrics
    benchmark: BenchmarkEvaluation
    words: list[AlignedWordResult]
    insertions: list[InsertedWordToken] = Field(default_factory=list)
    versions: VersionStamp


class AmbiguousCandidate(BaseModel):
    idx: int
    expected: str
    distance: float


class ParsedCommandSlots(BaseModel):
    grade: int | None = None
    section: str | None = None
    roll_no: int | None = None
    student_name: str | None = None
    passage_level: int | None = None
    target_word_query: str | None = None
    matched_word_indices: list[int] = Field(default_factory=list)
    ambiguous_candidates: list[AmbiguousCandidate] = Field(default_factory=list)


class CommandParseResult(BaseModel):
    raw_text: str
    normalized_text: str
    detected_lang: str
    intent: TeacherCommandIntent
    confidence: float
    needs_confirmation: bool = False
    confirmation_prompt: str | None = None
    slots: ParsedCommandSlots
