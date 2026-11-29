/**
 * MOD-01: Canonical Shared Contracts across PWA, Isomorphic ORF Engine, FastAPI & Speech Worker.
 * Synchronized with Python Pydantic v2 contracts in `packages/engine/vaani_engine/contracts.py`.
 */

export const ENGINE_VERSION = "1.0.0";
export const CONTRACT_VERSION = "1.0.0";

export type ScriptDirection = "ltr" | "rtl";
export type PackStatus = "draft" | "beta" | "educator_verified";
export type PackTier = "A" | "B" | "C";

export type WordStatus =
  | "correct"
  | "omitted"
  | "substituted"
  | "self_corrected"
  | "uncertain"
  | "unattempted";

export type CadenceLabel = "fluent" | "hesitant" | "word_by_word";
export type ProsodyQuality = "exact" | "approximate";

export type BenchmarkStatus =
  | "met"
  | "approaching"
  | "not_yet"
  | "provisional_met"
  | "provisional_approaching"
  | "provisional_not_yet";

export type AssessmentMode = "simulator" | "webspeech" | "dual_pass" | "manual" | "sarvam" | "bhashini";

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
  | "ASSESSMENT_APPROVED"
  | "CONSENT_RECORDED"
  | "CONSENT_REVOKED";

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

export interface ReviewLogEntry {
  date: string;
  reviewer: string;
  status: string;
  note: string;
}

export interface PackManifest {
  code: string;
  name: string;
  name_native: string;
  script: string;
  dir: ScriptDirection;
  tier: PackTier;
  version: string;
  status: PackStatus;
  reviewed_by: string | null;
  accent_color: string;
  region_label: string;
  review_log: ReviewLogEntry[];
  fonts: string[];
  asr: {
    webspeech: string;
    whisper: string;
    mms?: string;
    sarvam?: string;
    bhashini?: string;
    constrained_decoding: boolean;
  };
  files: {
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
  place: number;   // 0..1 normalized articulatory place
  manner: number;  // 0..1 normalized manner
  voiced: number;  // 0 or 1
  length: number;  // 0 short, 1 long/diphthong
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

export interface PassageItem {
  id: string;
  lang: string;
  grade: number;
  level: number;
  title: string;
  title_en: string;
  text: string;
  word_count: number;
  akshara_count: number;
  conjunct_ratio: number;
  phrase_break_indices: number[];
  line_break_indices: number[];
  comprehension_prompt: string;
  author_note: string;
  simulator: PassageSimulatorProfile;
}

export interface BenchmarkRow {
  lang: string;
  grade: number;
  state: string;
  wcpm_min: number;
  wcpm_approaching: number;
  accuracy_min: number;
  hesitation_ms: number;
  max_duration_sec: number;
  count_insertions_as_errors: boolean;
  source: string;
  source_date: string;
  status: "provisional" | "confirmed";
  approved_by: string | null;
}

export interface LanguagePackBundle {
  manifest: PackManifest;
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
  gop_score?: number;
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
  accuracy_pct: number;
  prosody: ProsodyMetrics;
}

export interface BenchmarkEvaluation {
  status: BenchmarkStatus;
  wcpm_target: number;
  accuracy_target: number;
  is_provisional: boolean;
  source: string;
  reason: string;
}

export interface VersionStamp {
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
  mode: AssessmentMode;
  approved: boolean;
  override_count: number;
  metrics: FluencyMetrics;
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
