/**
 * MOD-01: Canonical Shared Contracts v2.0.0 across PWA, Isomorphic ORF Engine, FastAPI & Speech Worker.
 * Synchronized with Python Pydantic v2 contracts in `packages/engine/vaani_engine/contracts.py`
 * and `packages/contracts/schemas/reading_observation.v1.schema.json`.
 *
 * Grounded in NIPUN Bharat Guidelines (`docs/nipun_reference/lakshya.reference.json` & `sources/BIBLIOGRAPHY.md`).
 */

export const ENGINE_VERSION = "2.0.0";
export const CONTRACT_VERSION = "2.0.0";
export const OBSERVATION_SCHEMA_VERSION = "reading_observation.v1";

export type ScriptDirection = "ltr" | "rtl";
export type PackStatus = "draft" | "beta" | "educator_verified";
export type PackTier = "A" | "B" | "C";

/** ASR-optional language readiness progression (L0 works Day-1 offline via tap running-record). */
export type LanguageReadinessLevel = "L0" | "L1" | "L2" | "L3" | "L4";

/** Official NIPUN stage-specific reading modes [S1:pp199-201, S4:s7,s11]. */
export type StageAssessmentMode =
  | "letter_sound_word_checklist"   // Balvatika (Grade 0) [S1:p199]
  | "sentence_reading"              // Class 1 (Grade 1) — NO WCPM pass/fail [S1:p200]
  | "orf_band"                      // Class 2 (Grade 2) — approx 45-60 WCPM band [S1:p200]
  | "orf_min_plus_comprehension"    // Class 3 (Grade 3) — >=60 WCPM + >=3/4 comp [S1:p201]
  | "observation_only";             // Grades 4-5 catch-up — outside NIPUN Lakshya [S4:s7]

/** Non-judgmental teacher-only reference status vocabulary (AC-02..AC-06, F-11). */
export type BenchmarkStatus =
  | "within_reference"
  | "above_reference"
  | "below_reference"
  | "incomplete"
  | "observation_only";

/** Official MoE NIPUN 4-Level SBA Progress Continuum [S1:p137]. */
export type SbaProgressLevel = "level_1" | "level_2" | "level_3" | "level_4";
export type ContentKind = "known_text" | "unknown_text";

export type ComprehensionQuestionType = "literal" | "vocabulary" | "inference";
export type ComprehensionMark = "understood" | "needs_prompt" | "not_yet";
export type PassageReviewStatus = "draft_unreviewed" | "educator_reviewed" | "draft" | "teacher_reviewed" | "educator_signed_off";
export type PassageStageKind = "balvatika" | "class1_sentences" | "passage";

export type WordStatus =
  | "correct"
  | "omitted"
  | "substituted"
  | "self_corrected"
  | "uncertain"
  | "unattempted";

export type CadenceLabel = "fluent" | "hesitant" | "word_by_word";
export type ProsodyQuality = "exact" | "approximate";

export type AssessmentMode =
  | "simulator"
  | "webspeech"
  | "dual_pass"
  | "manual"
  | "sarvam"
  | "bhashini";

export type ConsentScope =
  | "scores_only"
  | "7d_teacher_review_audio"
  | "eval_corpus_opt_in";

export type UserRole =
  | "teacher"
  | "head_teacher"
  | "crp_brp"
  | "diet_analyst"
  | "state_admin"
  | "content_curator";

export type SyncEventType =
  | "ASSESSMENT_CREATED"
  | "AUTO_SCORED"
  | "WORD_OVERRIDDEN"
  | "COMPREHENSION_RECORDED"
  | "OBSERVATION_UPDATED"
  | "ASSESSMENT_APPROVED"
  | "CONSENT_RECORDED"
  | "CONSENT_REVOKED"
  | "CLASS_CREATED"
  | "CLASS_EDITED"
  | "STUDENT_ADDED"
  | "STUDENT_EDITED"
  | "CONTENT_META_CREATED"
  | "RUBRIC_RATED"
  | "SUPPORT_PLAN_SAVED"
  | "RECOMMENDATION_DECIDED"
  | "ANECDOTAL_NOTE_ADDED"
  | "STUDENT_MARKED_ABSENT";

export type TeacherCommandIntent =
  | "SET_STUDENT"
  | "APPROVE_WORD"
  | "MARK_WRONG"
  | "MARK_OMITTED"
  | "REDO"
  | "UNDO"
  | "SAVE"
  | "NEXT_STUDENT"
  | "START_READING"
  | "UNKNOWN";

export interface SourceRef {
  source: string;
  pdf_page?: number | null;
  printed_page?: number | null;
  slide?: number | null;
  note?: string | null;
}

export interface SourceConflict {
  id: string;
  description: string;
  ref: SourceRef;
  resolution: string;
}

export interface ReviewLogEntry {
  date: string;
  reviewer: string;
  status: string;
  note: string;
}

export interface AsrVerificationEntry {
  provider: string;
  lang_code: string | null;
  status: "verified_read_speech" | "untested" | "unsupported" | "manual_fallback";
  tested_date: string | null;
  note: string;
}

export interface LanguageProfile {
  code: string;
  readiness_level: LanguageReadinessLevel;
  readiness_summary: string;
  script: string;
  direction: ScriptDirection;
  orthographic_complexity_note: string;
  orthographic_complexity_refs: SourceRef[];
  positional_voicing: boolean;
  akshara_counting_rule: string;
  bundled_fonts: string[];
  asr_verification: AsrVerificationEntry[];
  benchmark_status: "national_reference_pending" | "state_scert_confirmed";
  native_reviewer: string | null;
  review_date: string | null;
  wave: "wave_1" | "wave_2" | "wave_3" | "community_mle";
}

export interface PackManifest {
  code: string;
  name: string;
  name_native: string;
  script: string;
  dir: ScriptDirection;
  tier: PackTier;
  wave: "wave_1" | "wave_2" | "wave_3" | "community_mle";
  readiness_level: LanguageReadinessLevel;
  version: string;
  status: PackStatus;
  reviewed_by: string | null;
  accent_color: string;
  region_label: string;
  review_log: ReviewLogEntry[];
  fonts: string[];
  asr: {
    webspeech: string | null;
    whisper: string | null;
    constrained_decoding: boolean;
  };
  files: {
    profile: string;
    orthography: string;
    phonemes: string;
    commands: string;
    passages: string;
    benchmarks: string;
    ui: string;
  };
}

export interface OrthographyRules {
  nfc: boolean;
  strip_zw: boolean;
  lowercase_latin: boolean;
  canonical_replacements: Record<string, string>;
  schwa_deletion_word_final: boolean;
  positional_voicing: boolean;
  numeral_map: Record<string, string>;
  sentence_boundaries: string[];
  phrase_boundaries: string[];
  virama_chars: string[];
}

export interface PhonemeFeature {
  symbol: string;
  type: "vowel" | "consonant";
  place: number;
  manner: number;
  voiced: number;
  length: number;
}

export interface PhonemeRules {
  grapheme_to_phoneme: Record<string, string>;
  features: Record<string, PhonemeFeature>;
  equivalence_pairs: [string, string][];
  dialect_notes: string[];
  fillers: string[];
}

export interface CommandGrammar {
  numbers: Record<string, number>;
  grade_keywords: string[];
  section_keywords: string[];
  roll_keywords: string[];
  level_keywords: string[];
  intents: {
    approve_word: string[];
    mark_wrong: string[];
    mark_omitted: string[];
    redo: string[];
    undo: string[];
    save: string[];
    next_student: string[];
    start_reading: string[];
  };
  sample_commands: string[];
}

export interface SimulatorWordEvent {
  text: string;
  start_ms: number;
  end_ms: number;
  gop_score?: number;
}

export interface PassageSimulatorProfile {
  label: string;
  description: string;
  duration_ms: number;
  transcript: string;
  words: SimulatorWordEvent[];
  segments: SpeechSegment[];
}

export interface ComprehensionQuestion {
  id: string;
  type: ComprehensionQuestionType;
  prompt: string;
  prompt_en: string;
  expected_answers: string[];
}

export interface BalvatikaCardSet {
  letters: string[];
  simple_words: string[];
}

export interface PassageItem {
  id: string;
  lang: string;
  grade: number; // 0 = Balvatika, 1..5
  level: number;
  stage_kind: PassageStageKind;
  title: string;
  title_en: string;
  text: string;
  sentences: string[];
  sentence_count: number;
  word_count: number;
  akshara_count: number;
  conjunct_ratio: number;
  phrase_break_indices: number[];
  line_break_indices: number[];
  unknown_text_eligible: boolean;
  content_kind?: ContentKind;
  is_school_content?: boolean;
  review_status: PassageReviewStatus;
  ecl_codes: string[];
  questions: ComprehensionQuestion[];
  balvatika_cards?: BalvatikaCardSet | null;
  comprehension_prompt?: string;
  author_note: string;
  simulator: PassageSimulatorProfile;
}

export interface WcpmBand {
  lower: number;
  upper: number;
  approximate: boolean;
}

export interface ComprehensionTarget {
  asked: number;
  min_correct: number | null;
}

export interface BenchmarkRow {
  lang: string;
  grade: number; // 0 = Balvatika, 1..5
  state: string; // "NATIONAL_REFERENCE" or ISO state code e.g. "IN-UP"
  stage_mode: StageAssessmentMode;
  scope: "nipun_lakshya" | "outside_nipun_lakshya";
  wcpm_min: number | null;
  wcpm_band: WcpmBand | null;
  comprehension: ComprehensionTarget | null;
  checklist_criteria?: string | null;
  ecl_codes: string[];
  hesitation_ms: number;
  max_duration_sec: number;
  duration_assumption_note: string;
  count_insertions_as_errors: boolean;
  language_specific_value: "pending" | "confirmed";
  status: "national_reference" | "state_scert_confirmed";
  source_refs: SourceRef[];
  source_conflicts: SourceConflict[];
  approved_by: string | null;
  circular_ref?: string | null;
  effective_date?: string | null;
}

export interface LanguagePackBundle {
  manifest: PackManifest;
  profile: LanguageProfile;
  orthography: OrthographyRules;
  phonemes: PhonemeRules;
  commands: CommandGrammar;
  passages: PassageItem[];
  benchmarks: BenchmarkRow[];
  ui: Record<string, string>;
}

export interface SpeechSegment {
  start_ms: number;
  end_ms: number;
}

export interface RecognizedWordInput {
  text: string;
  start_ms?: number;
  end_ms?: number;
  confidence?: number;
  gop_score?: number | null;
}

export interface AlignedWordResult {
  idx: number;
  expected: string;
  norm_key: string;
  heard: string | null;
  status_auto: WordStatus;
  status_final: WordStatus;
  akshara_count: number;
  aksharas: string[];
  phon_dist: number;
  gop_score: number | null;
  confidence: number | null;
  start_ms: number | null;
  end_ms: number | null;
  pause_before_ms: number;
  is_phrase_boundary: boolean;
  is_hesitation: boolean;
  is_repetition: boolean;
  is_line_skip: boolean;
  self_correction_attempt?: string | null;
  override_reason?: string | null;
}

export interface InsertedWordToken {
  after_passage_idx: number;
  heard: string;
  start_ms?: number | null;
  end_ms?: number | null;
}

export interface ProsodyMetrics {
  pause_count: number;
  long_hesitation_count: number;
  boundary_pause_ratio: number;
  off_boundary_pauses: number;
  pause_time_ratio: number;
  aksharas_per_sec: number;
  word_by_word_index: number;
  cadence: CadenceLabel;
  prosody_quality: ProsodyQuality;
}

export interface FluencyMetrics {
  words_total: number;
  words_attempted: number;
  words_correct: number;
  errors: number;
  omissions: number;
  substitutions: number;
  self_corrections: number;
  repetitions: number;
  insertions: number;
  uncertain_count: number;
  line_skips: number;
  elapsed_sec: number;
  wcpm: number;
  wcpm_optimistic: number;
  wcpm_pessimistic: number;
  aksharas_per_min: number;
  accuracy_pct: number; // Disaggregated observation ONLY — never gates NIPUN status (AC-05)
  prosody: ProsodyMetrics;
}

export interface ComprehensionResponseItem {
  question_id: string;
  type: ComprehensionQuestionType;
  prompt: string;
  spoken_hint?: string | null;
  teacher_mark: ComprehensionMark;
}

export interface ComprehensionResult {
  asked: number;
  correct: number;
  items: ComprehensionResponseItem[];
}

export interface BalvatikaChecklist {
  letters_and_sounds: boolean;
  two_three_akshara_words: boolean;
  picture_story_attempt?: boolean;
}

export interface TeacherObservationNotes {
  sba_level?: SbaProgressLevel | null;
  oral_language_remark?: string | null;
  teacher_note?: string | null;
  consider_specialist_referral?: boolean;
  referral_note?: string | null;
  hpc_term?: string;
  balvatika_checklist?: BalvatikaChecklist | null;
  class1_sentence_confirmed?: boolean | null;
}

export interface BenchmarkEvaluation {
  stage_mode: StageAssessmentMode;
  scope: "nipun_lakshya" | "outside_nipun_lakshya";
  status: BenchmarkStatus;
  state: string;
  wcpm_min: number | null;
  wcpm_band: WcpmBand | null;
  comprehension_target: ComprehensionTarget | null;
  language_specific_value: "pending" | "confirmed";
  reference_status: "national_reference" | "state_scert_confirmed";
  language_caveat: string;
  source_refs: SourceRef[];
  source_conflicts: SourceConflict[];
  ecl_codes: string[];
  circular_ref?: string | null;
  approved_by?: string | null;
  reason: string;
}

export interface VersionStamp {
  schema: string;
  engine: string;
  pack: string;
  benchmarks: string;
}

export interface AssessmentScoringResult {
  assessment_id: string;
  student_id: string;
  passage_id: string;
  lang: string;
  grade: number;
  stage_mode: StageAssessmentMode;
  mode: AssessmentMode;
  readiness_level: LanguageReadinessLevel;
  content_kind?: ContentKind;
  is_practice: boolean;
  approved: boolean;
  override_count: number;
  metrics: FluencyMetrics;
  comprehension: ComprehensionResult | null;
  notes: TeacherObservationNotes;
  benchmark: BenchmarkEvaluation;
  words: AlignedWordResult[];
  insertions: InsertedWordToken[];
  versions: VersionStamp;
}

export interface ParsedCommandSlots {
  grade?: number;
  section?: string;
  roll_no?: number;
  student_name?: string;
  passage_level?: number;
  target_word_query?: string;
  matched_word_indices?: number[];
  ambiguous_candidates?: { idx: number; expected: string; distance: number }[];
}

export interface CommandParseResult {
  raw_text: string;
  normalized_text: string;
  detected_lang: string;
  intent: TeacherCommandIntent;
  confidence: number;
  needs_confirmation: boolean;
  confirmation_prompt?: string;
  slots: ParsedCommandSlots;
}

export interface ProblemDetails {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance?: string;
  versions?: VersionStamp;
}
