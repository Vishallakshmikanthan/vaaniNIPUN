/**
 * Offline-Resilient API & Isomorphic Engine Bridge.
 * Fetches from `/v1/...` when online, caches packs & rosters in Dexie IndexedDB,
 * and falls back seamlessly to static `/packs/<code>/` + local `@vaani/orf-engine` when offline!
 */

import type {
  AlignedWordResult,
  AssessmentMode,
  AssessmentScoringResult,
  CommandParseResult,
  LanguagePackBundle,
  PackManifest,
  RecognizedWordInput,
  SpeechSegment,
  UserRole,
  WordStatus,
} from "@vaani/contracts";
import {
  applyWordOverride,
  parseTeacherCommand,
  scoreAssessment,
} from "@vaani/orf-engine";
import {
  enqueueOutboxEvent,
  flushOutboxToServer,
  localDB,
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
];

export interface ClassSummaryItem {
  id: string;
  school_id: string;
  school_name: string;
  udise_code: string;
  grade: number;
  section: string;
  academic_year: string;
  student_count: number;
}

export interface StudentRosterItem extends LocalStudentRecord {
  assessment_count?: number;
  trend?: { cycle: string; wcpm: number; date: string }[];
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
    if (cached.length >= 6) {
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
    if (cached) return cached.bundle;

    // Load directly from bundled static `/packs/<code>/` assets
    const manifest = (await (await fetch(`/packs/${code}/manifest.json`)).json()) as PackManifest;
    const [orthography, phonemes, commands, passages, benchmarks, ui] = await Promise.all([
      fetch(`/packs/${code}/${manifest.files.orthography}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.phonemes}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.commands}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.passages}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.benchmarks}`).then((r) => r.json()),
      fetch(`/packs/${code}/${manifest.files.ui}`).then((r) => r.json()),
    ]);
    const bundle: LanguagePackBundle = {
      manifest,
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
        academic_year: "2026-27",
        student_count: 12,
      },
      {
        id: "cls-2b",
        school_id: "sch-bharatpur-01",
        school_name: "PM SHRI Govt Primary School, Rampur",
        udise_code: "09140200102",
        grade: 2,
        section: "B",
        academic_year: "2026-27",
        student_count: 2,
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
        roll_no: 1,
        student_ref: "VN-3A-001",
        display_name: "Aarav",
        preferred_lang: "hi-IN",
        latest_wcpm: 44.2,
        latest_accuracy: 92.4,
        latest_status: "provisional_met",
        latest_assessment_id: null,
      },
      {
        id: "stu-02",
        class_id: classId,
        roll_no: 2,
        student_ref: "VN-3A-002",
        display_name: "Kavya",
        preferred_lang: "en-IN",
        latest_wcpm: 51.0,
        latest_accuracy: 93.8,
        latest_status: "provisional_met",
        latest_assessment_id: null,
      },
      {
        id: "stu-03",
        class_id: classId,
        roll_no: 3,
        student_ref: "VN-3A-003",
        display_name: "Nila",
        preferred_lang: "ta-IN",
        latest_wcpm: 31.5,
        latest_accuracy: 90.0,
        latest_status: "provisional_approaching",
        latest_assessment_id: null,
      },
    ];
  }
}

export async function scoreReadingSession(params: {
  assessmentId: string;
  studentId: string;
  classId: string;
  passageId: string;
  pack: LanguagePackBundle;
  recognizedWords?: RecognizedWordInput[];
  transcript?: string;
  segments?: SpeechSegment[];
  durationMs?: number;
  mode: AssessmentMode;
  opusBlob?: Blob | null;
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  // 1. Always compute instant (<5ms) deterministic score locally via isomorphic @vaani/orf-engine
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
  });

  // 2. If online and mode is dual_pass with Opus blob, invoke MOD-05 server Dual-Pass pipeline
  if (!params.forceOffline && params.mode === "dual_pass" && params.opusBlob && params.opusBlob.size > 0) {
    try {
      const fd = new FormData();
      fd.append("lang", params.pack.manifest.code);
      fd.append("passage_id", params.passageId);
      fd.append("student_id", params.studentId);
      fd.append("class_id", params.classId);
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
      // Gracefully fall back to local isomorphic engine + outbox sync!
    }
  }

  // 3. Try server `/score` if online, else enqueue idempotent event into Dexie Outbox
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
            mode: params.mode,
            transcript: params.transcript,
            words: params.recognizedWords,
            segments: params.segments ?? [],
            duration_ms: params.durationMs,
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
      // Offline fallback below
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
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  // Instant <5ms local recalculation
  const updated = applyWordOverride(
    params.current,
    params.pack,
    params.wordIdx,
    params.newStatus,
    params.reason
  );

  if (!params.forceOffline) {
    try {
      const srv = await fetchJsonWithRole<AssessmentScoringResult>(
        `/v1/assessments/${params.current.assessment_id}/overrides`,
        "teacher",
        {
          method: "POST",
          body: JSON.stringify({
            word_idx: params.wordIdx,
            new_status: params.newStatus,
            reason: params.reason,
          }),
        }
      );
      return srv;
    } catch {
      // Enqueue offline event
    }
  }

  await enqueueOutboxEvent(params.current.assessment_id, "WORD_OVERRIDDEN", {
    word_idx: params.wordIdx,
    new_status: params.newStatus,
    reason: params.reason,
  });
  return updated;
}

export async function approveAssessmentOfflineSafe(params: {
  current: AssessmentScoringResult;
  classId: string;
  forceOffline?: boolean;
}): Promise<AssessmentScoringResult> {
  const approvedLocal: AssessmentScoringResult = { ...params.current, approved: true };

  if (!params.forceOffline) {
    try {
      return await fetchJsonWithRole<AssessmentScoringResult>(
        `/v1/assessments/${params.current.assessment_id}/approve`,
        "teacher",
        { method: "POST" }
      );
    } catch {
      // Queue offline below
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
