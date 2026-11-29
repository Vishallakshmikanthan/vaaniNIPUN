"""MOD-01: Shared Pydantic v2 Contracts (v2.0.0) for VaaniNIPUN Engine & API."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

ENGINE_VERSION = "2.0.0"
CONTRACT_VERSION = "2.0.0"
OBSERVATION_SCHEMA_VERSION = "reading_observation.v1"

LanguageReadinessLevel = Literal["L0", "L1", "L2", "L3", "L4"]

StageAssessmentMode = Literal[
    "letter_sound_word_checklist",
    "sentence_reading",
    "orf_band",
    "orf_min_plus_comprehension",
    "observation_only",
]

BenchmarkStatus = Literal[
    "within_reference",
    "above_reference",
    "below_reference",
    "incomplete",
    "observation_only",
]

SbaProgressLevel = Literal["level_1", "level_2", "level_3", "level_4"]
ContentKind = Literal["known_text", "unknown_text"]
ComprehensionQuestionType = Literal["literal", "vocabulary", "inference"]
ComprehensionMark = Literal["understood", "needs_prompt", "not_yet"]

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


class SourceRef(BaseModel):
    source: str
    pdf_page: int | None = None
    printed_page: int | None = None
    slide: int | None = None
    note: str | None = None


class SourceConflict(BaseModel):
    id: str
    description: str
    ref: SourceRef
    resolution: str


class WcpmBand(BaseModel):
    lower: float
    upper: float
    approximate: bool = True


class ComprehensionTarget(BaseModel):
    asked: int
    min_correct: int | None = None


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


class ComprehensionResponseItem(BaseModel):
    question_id: str
    type: ComprehensionQuestionType
    prompt: str
    spoken_hint: str | None = None
    teacher_mark: ComprehensionMark


class ComprehensionResult(BaseModel):
    asked: int
    correct: int
    items: list[ComprehensionResponseItem] = Field(default_factory=list)


class BalvatikaChecklist(BaseModel):
    letters_and_sounds: bool = False
    two_three_akshara_words: bool = False
    picture_story_attempt: bool = False


class TeacherObservationNotes(BaseModel):
    sba_level: SbaProgressLevel | None = None
    oral_language_remark: str | None = None
    teacher_note: str | None = None
    consider_specialist_referral: bool = False
    referral_note: str | None = None
    hpc_term: str = "Term 1 (Baseline)"
    balvatika_checklist: BalvatikaChecklist | None = None
    class1_sentence_confirmed: bool | None = None


class BenchmarkEvaluation(BaseModel):
    stage_mode: StageAssessmentMode
    scope: Literal["nipun_lakshya", "outside_nipun_lakshya"]
    status: BenchmarkStatus
    state: str
    wcpm_min: float | None = None
    wcpm_band: WcpmBand | None = None
    comprehension_target: ComprehensionTarget | None = None
    language_specific_value: Literal["pending", "confirmed"]
    reference_status: Literal["national_reference", "state_scert_confirmed"]
    language_caveat: str
    source_refs: list[SourceRef] = Field(default_factory=list)
    source_conflicts: list[SourceConflict] = Field(default_factory=list)
    ecl_codes: list[str] = Field(default_factory=list)
    circular_ref: str | None = None
    approved_by: str | None = None
    reason: str


class VersionStamp(BaseModel):
    schema_version: str = Field(default=OBSERVATION_SCHEMA_VERSION, alias="schema")
    engine: str = ENGINE_VERSION
    pack: str
    benchmarks: str

    model_config = {"populate_by_name": True}


class AssessmentScoringResult(BaseModel):
    assessment_id: str
    student_id: str
    passage_id: str
    lang: str
    grade: int
    stage_mode: StageAssessmentMode
    mode: AssessmentMode
    readiness_level: LanguageReadinessLevel = "L0"
    content_kind: ContentKind = "unknown_text"
    is_practice: bool = False
    approved: bool = False
    override_count: int = 0
    metrics: FluencyMetrics
    comprehension: ComprehensionResult | None = None
    notes: TeacherObservationNotes = Field(default_factory=TeacherObservationNotes)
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
