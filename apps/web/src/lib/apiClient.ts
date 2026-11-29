/**
 * Offline-Resilient API & Isomorphic Engine Bridge (v2.0.0).
 * Supports all 18 Indian language packs, local unseen-passage selector (AC-08),
 * comprehension & SBA updates, State SCERT overrides, and ARP random spot checks.
 */

import type {
  AlignedWordResult,
  AssessmentMode,
  AssessmentScoringResult,
  BenchmarkRow,
  CommandParseResult,
  ComprehensionResult,
  LanguagePackBundle,
  PackManifest,
  PassageItem,
  RecognizedWordInput,
  SpeechSegment,
  TeacherObservationNotes,
  UserRole,
  WordStatus,
} from "@vaani/contracts";
import {
  applyComprehensionAndNotes,
  applyWordOverride,
  parseTeacherCommand,
  scoreAssessment,
} from "@vaani/orf-engine";
import {
  enqueueOutboxEvent,
  flushOutboxToServer,
  getSeenPassageIds,
  localDB,
  recordPassageUsed,
  type LocalStudentRecord,
} from "./localStore";

const FALLBACK_PACK_CODES = [
  "hi-IN",
  "en-IN",
  "ta-IN",
  "te-IN",
  "bn-IN",
  "mr-IN",
  "kn-IN",
  "ml-IN",
  "gu-IN",
  "pa-IN",
  "or-IN",
  "ur-IN",
  "as-IN",
  "kok-IN",
  "mai-IN",
  "ne-IN",
  "brx-IN",
  "doi-IN",
];

export interface ClassSummaryItem {
  id: string;
  school_id: string;
  school_name: string;
  udise_code: string;
  grade: number;
  section: string;
  label?: string;
  is_multigrade?: boolean;
  academic_year: string;
  student_count: number;
}

export interface StudentRosterItem extends LocalStudentRecord {
  assessment_count?: number;
  trend?: { cycle: string; wcpm: number; date: string }[];
}

export interface StateOverrideItem {
  id: string;
  state_code: string;
  lang: string;
  grade: number;
  stage_mode: string;
  wcpm_min: number | null;
  wcpm_band: { lower: number; upper: number; approximate: boolean } | null;
  comprehension: { asked: number; min_correct: number | null } | null;
  circular_ref: string;
  effective_date: string;
  approved_by: string;
  created_at?: string;
}

async function fetchJsonWithRole<T>(
  url: string,
  role: UserRole = "teacher",
  init?: RequestInit,
  forceOffline = false
): Promise<T> {
  if (forceOffline) {
    throw new Error("Simulated offline classroom mode active");
  }
  const resp = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Vaani-Role": role,
      ...(init?.headers ?? {}),
    },
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: `HTTP ${resp.status}` }));
    throw new Error(body.detail || `HTTP ${resp.status}`);
  }
  return resp.json() as Promise<T>;
}

export async function fetchPackManifests(forceOffline = false): Promise<PackManifest[]> {
  try {
    const data = await fetchJsonWithRole<{ packs: PackManifest[] }>(
      "/v1/packs",
      "teacher",
      undefined,
      forceOffline
    );
    return data.packs;
  } catch {
    const cached = await localDB.packs_cache.toArray();
    if (cached.length >= 12 && cached[0]?.bundle?.manifest?.version?.startsWith("2.")) {
      return cached.map((c) => c.bundle.manifest);
    }
    const loaded: PackManifest[] = [];
    for (const code of FALLBACK_PACK_CODES) {
      try {
        const r = await fetch(`/packs/${code}/manifest.json`);
        if (r.ok) loaded.push(await r.json());
      } catch {
        // ignore
      }
    }
    return loaded;
  }
}

export async function fetchLanguagePackBundle(
  code: string,
  forceOffline = false
): Promise<LanguagePackBundle> {
  try {
    const bundle = await fetchJsonWithRole<LanguagePackBundle>(
      `/v1/packs/${code}`,
      "teacher",
      undefined,
      forceOffline
    );
    await localDB.packs_cache.put({
      code,
      version: bundle.manifest.version,
      cached_at: new Date().toISOString(),
      bundle,
    });
    return bundle;
  } catch {
    const cached = await localDB.packs_cache.get(code);
    if (cached && cached.version.startsWith("2.") && cached.bundle.profile) {
      return cached.bundle;
    }

    const manifest = (await (await fetch(`/packs/${code}/manifest.json`)).json()) as PackManifest;
    const [profile, orthography, phonemes, commands, passages, benchmarks, ui] = await Promise.all([
      fetch(`/packs/${code}/${manifest.files.profile}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.orthography}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.phonemes}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.commands}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.passages}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.benchmarks}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.ui}`).then((r) => r.json()),
    ]);
    const bundle: LanguagePackBundle = {
      manifest,
      profile,
      orthography,
      phonemes,
      commands,
      passages,
      benchmarks,
      ui,
    };
    await localDB.packs_cache.put({
      code,
      version: manifest.version,
      cached_at: new Date().toISOString(),
      bundle,
    });
    return bundle;
  }
}

export async function fetchClasses(
  role: UserRole = "teacher",
  forceOffline = false
): Promise<ClassSummaryItem[]> {
  try {
    const data = await fetchJsonWithRole<{ classes: ClassSummaryItem[] }>(
      "/v1/classes",
      role,
      undefined,
      forceOffline
    );
    return data.classes;
  } catch {
    return [
      {
        id: "cls-3a",
        school_id: "sch-bharatpur-01",
        school_name: "PM SHRI Govt Primary School, Rampur",
        udise_code: "09140200102",
        grade: 3,
        section: "A",
        label: "Class 3-A",
        is_multigrade: false,
        academic_year: "2026-27",
        student_count: 12,
      },
      {
        id: "cls-mg-13",
        school_id: "sch-bharatpur-01",
        school_name: "PM SHRI Govt Primary School, Rampur",
        udise_code: "09140200102",
        grade: 2,
        section: "MG",
        label: "Multigrade Room (Balvatika–Class 3)",
        is_multigrade: true,
        academic_year: "2026-27",
        student_count: 6,
      },
    ];
  }
}

export async function fetchClassRoster(
  classId: string,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<StudentRosterItem[]> {
  try {
    const data = await fetchJsonWithRole<{ students: StudentRosterItem[] }>(
      `/v1/classes/${classId}/students`,
      role,
      undefined,
      forceOffline
    );
    await localDB.students.bulkPut(data.students);
    return data.students;
  } catch (err: any) {
    if (String(err?.message).includes("restricted") || String(err?.message).includes("denied")) {
      throw err;
    }
    const local = await localDB.students.where("class_id").equals(classId).sortBy("roll_no");
    if (local.length) return local;
    return [
      {
        id: "stu-01",
        class_id: classId,
        grade: 3,
        roll_no: 1,
        student_ref: "VN-3A-001",
        display_name: "Aarav",
        preferred_lang: "hi-IN",
        latest_wcpm: 62.4,
        latest_accuracy: 95.0,
        latest_status: "within_reference",
        latest_stage_mode: "orf_min_plus_comprehension",
        latest_sba_level: "level_3",
        latest_comp: "4/4",
        latest_assessment_id: null,
      },
    ];
  }
}

export async function selectNextUnseenPassage(
  studentId: string,
  pack: LanguagePackBundle,
  grade: number,
  serverSeenIds: string[] = []
): Promise<{ passage: PassageItem; seenSet: Set<string>; allSeen: boolean }> {
  const localSeen = await getSeenPassageIds(studentId);
  const seenSet = new Set<string>([...localSeen, ...serverSeenIds]);

  const targetGrade = grade >= 4 ? 3 : grade;
  const matching = pack.passages.filter(
    (p) => p.grade === targetGrade && p.unknown_text_eligible
  );
  const pool = matching.length ? matching : pack.passages;
  const unseen = pool.find((p) => !seenSet.has(p.id));
  return {
    passage: unseen ?? pool[0],
    seenSet,
    allSeen: !unseen,
  };
}

export async function fetchStateBenchmarkOverrides(
  lang?: string,
  forceOffline = false
): Promise<StateOverrideItem[]> {
  if (forceOffline) return [];
  try {
    const qs = lang ? `?lang=${encodeURIComponent(lang)}` : "";
    const data = await fetchJsonWithRole<{ overrides: StateOverrideItem[] }>(
      `/v1/benchmarks/overrides${qs}`,
      "teacher"
    );
    return data.overrides ?? [];
  } catch {
    return [];
  }
}

export async function createStateBenchmarkOverride(payload: {
  state_code: string;
  lang: string;
  grade: number;
  stage_mode: string;
  wcpm_min?: number | null;
  wcpm_band?: { lower: number; upper: number; approximate: boolean } | null;
  comprehension?: { asked: number; min_correct: number | null } | null;
  circular_ref: string;
  effective_date: string;
  approved_by: string;
}): Promise<StateOverrideItem> {
  return fetchJsonWithRole<StateOverrideItem>("/v1/benchmarks/overrides", "state_admin", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchMentorSpotCheck(
  classId: string,
  count = 3,
  role: UserRole = "head_teacher"
): Promise<{ protocol_note: string; selected: StudentRosterItem[] }> {
  return fetchJsonWithRole(`/v1/classes/${classId}/spot-check?count=${count}`, role);
}

export async function scoreReadingSession(params: {
  assessmentId: string;
  studentId: string;
  classId: string;
  passageId: string;
  pack: LanguagePackBundle;
  grade: number;
  stateCode?: string;
  overrideBenchRow?: BenchmarkRow;
  recognizedWords?: RecognizedWordInput[];
  transcript?: string;
  segments?: SpeechSegment[];
  durationMs?: number;
  mode: AssessmentMode;
  comprehension?: ComprehensionResult | null;
  notes?: TeacherObservationNotes;
  isPractice?: boolean;
  opusBlob?: Blob | null;
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  const localResult = scoreAssessment({
    assessmentId: params.assessmentId,
    studentId: params.studentId,
    passageId: params.passageId,
    pack: params.pack,
    recognizedWords: params.recognizedWords,
    transcript: params.transcript,
    segments: params.segments,
    durationMs: params.durationMs,
    mode: params.mode,
    state: params.stateCode ?? "NATIONAL_REFERENCE",
    gradeOverride: params.grade,
    comprehension: params.comprehension ?? null,
    notes: params.notes,
    isPractice: params.isPractice,
    overrideBenchRow: params.overrideBenchRow,
  });

  if (params.isPractice) {
    return localResult; // Practice reading never persists or marks passage seen!
  }

  await recordPassageUsed(params.studentId, params.passageId);

  if (
    !params.forceOffline &&
    params.mode === "dual_pass" &&
    params.opusBlob &&
    params.opusBlob.size > 0
  ) {
    try {
      const fd = new FormData();
      fd.append("lang", params.pack.manifest.code);
      fd.append("passage_id", params.passageId);
      fd.append("student_id", params.studentId);
      fd.append("class_id", params.classId);
      fd.append("grade", String(params.grade));
      fd.append("state", params.stateCode ?? "NATIONAL_REFERENCE");
      if (params.transcript) fd.append("hint_transcript", params.transcript);
      fd.append("audio", params.opusBlob, "reading.opus");

      const r = await fetch(`/v1/assessments/${params.assessmentId}/audio`, {
        method: "PUT",
        body: fd,
      });
      if (r.ok) {
        const body = await r.json();
        await localDB.assessments.put({
          id: params.assessmentId,
          student_id: params.studentId,
          class_id: params.classId,
          lang: params.pack.manifest.code,
          passage_id: params.passageId,
          created_at: new Date().toISOString(),
          synced: true,
          result: body.result,
        });
        return body.result as AssessmentScoringResult;
      }
    } catch {
      // Fallback to local engine + outbox sync
    }
  }

  if (!params.forceOffline) {
    try {
      const srv = await fetchJsonWithRole<AssessmentScoringResult>(
        `/v1/assessments/${params.assessmentId}/score`,
        "teacher",
        {
          method: "POST",
          body: JSON.stringify({
            lang: params.pack.manifest.code,
            passage_id: params.passageId,
            student_id: params.studentId,
            class_id: params.classId,
            grade: params.grade,
            state: params.stateCode ?? "NATIONAL_REFERENCE",
            mode: params.mode,
            transcript: params.transcript,
            words: params.recognizedWords,
            segments: params.segments ?? [],
            duration_ms: params.durationMs,
            comprehension: params.comprehension ?? null,
            notes: params.notes,
            is_practice: false,
          }),
        }
      );
      await localDB.assessments.put({
        id: params.assessmentId,
        student_id: params.studentId,
        class_id: params.classId,
        lang: params.pack.manifest.code,
        passage_id: params.passageId,
        created_at: new Date().toISOString(),
        synced: true,
        result: srv,
      });
      return srv;
    } catch {
      // Offline queue fallback below
    }
  }

  await localDB.assessments.put({
    id: params.assessmentId,
    student_id: params.studentId,
    class_id: params.classId,
    lang: params.pack.manifest.code,
    passage_id: params.passageId,
    created_at: new Date().toISOString(),
    synced: false,
    result: localResult,
  });
  await enqueueOutboxEvent(params.assessmentId, "AUTO_SCORED", {
    class_id: params.classId,
    result: localResult,
  });

  return localResult;
}

export async function overrideWordOfflineSafe(params: {
  current: AssessmentScoringResult;
  pack: LanguagePackBundle;
  wordIdx: number;
  newStatus: WordStatus;
  reason: string;
  classId: string;
  stateCode?: string;
  overrideBenchRow?: BenchmarkRow;
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  const updated = applyWordOverride(
    params.current,
    params.pack,
    params.wordIdx,
    params.newStatus,
    params.reason,
    params.stateCode ?? "NATIONAL_REFERENCE",
    params.overrideBenchRow
  );

  if (params.current.is_practice) return updated;

  if (!params.forceOffline) {
    try {
      return await fetchJsonWithRole<AssessmentScoringResult>(
        `/v1/assessments/${params.current.assessment_id}/overrides`,
        "teacher",
        {
          method: "POST",
          body: JSON.stringify({
            word_idx: params.wordIdx,
            new_status: params.newStatus,
            reason: params.reason,
            state: params.stateCode ?? "NATIONAL_REFERENCE",
          }),
        }
      );
    } catch {
      // Queue offline
    }
  }

  await enqueueOutboxEvent(params.current.assessment_id, "WORD_OVERRIDDEN", {
    word_idx: params.wordIdx,
    new_status: params.newStatus,
    reason: params.reason,
  });
  return updated;
}

export async function updateComprehensionAndNotesOfflineSafe(params: {
  current: AssessmentScoringResult;
  pack: LanguagePackBundle;
  comprehension: ComprehensionResult | null;
  notes: TeacherObservationNotes;
  classId: string;
  stateCode?: string;
  overrideBenchRow?: BenchmarkRow;
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  const updated = applyComprehensionAndNotes(
    params.current,
    params.pack,
    params.comprehension,
    params.notes,
    params.stateCode ?? "NATIONAL_REFERENCE",
    params.overrideBenchRow
  );

  if (params.current.is_practice) return updated;

  if (!params.forceOffline) {
    try {
      return await fetchJsonWithRole<AssessmentScoringResult>(
        `/v1/assessments/${params.current.assessment_id}/comprehension`,
        "teacher",
        {
          method: "POST",
          body: JSON.stringify({
            comprehension: params.comprehension,
            notes: params.notes,
            state: params.stateCode ?? "NATIONAL_REFERENCE",
          }),
        }
      );
    } catch {
      // Queue offline
    }
  }

  await enqueueOutboxEvent(params.current.assessment_id, "COMPREHENSION_RECORDED", {
    class_id: params.classId,
    result: updated,
  });
  return updated;
}

export async function approveAssessmentOfflineSafe(params: {
  current: AssessmentScoringResult;
  classId: string;
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  const approvedLocal: AssessmentScoringResult = { ...params.current, approved: true };
  if (params.current.is_practice) return approvedLocal;

  if (!params.forceOffline) {
    try {
      return await fetchJsonWithRole<AssessmentScoringResult>(
        `/v1/assessments/${params.current.assessment_id}/approve`,
        "teacher",
        { method: "POST" }
      );
    } catch {
      // Queue offline
    }
  }

  await enqueueOutboxEvent(params.current.assessment_id, "ASSESSMENT_APPROVED", {
    class_id: params.classId,
    result: approvedLocal,
  });
  return approvedLocal;
}

export function parseVoiceCommandLocal(
  text: string,
  pack: LanguagePackBundle,
  activeWords?: AlignedWordResult[]
): CommandParseResult {
  return parseTeacherCommand(text, pack, activeWords);
}

export { flushOutboxToServer };
