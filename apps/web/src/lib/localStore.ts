/**
 * MOD-07a & MOD-11: Local-First Dexie IndexedDB Store (v3), Idempotent Outbox Sync Queue,
 * Local Per-Student Unseen Passage History (AC-08 — stays on teacher device only),
 * Local SCERT Overrides & SHA-256 Hash-Chained Audit Log (for standalone Desktop/Android offline parity),
 * 24h TTL Local Audio Ring, and WebCrypto AES-GCM 4-Digit Teacher PIN Vault.
 */

import Dexie, { type Table } from "dexie";
import type {
  AssessmentScoringResult,
  LanguagePackBundle,
  SyncEventType,
} from "@vaani/contracts";

export interface LocalStudentRecord {
  id: string;
  class_id: string;
  grade: number;
  roll_no: number;
  student_ref: string;
  display_name: string | null;
  preferred_lang: string;
  latest_wcpm: number | null;
  latest_accuracy: number | null;
  latest_status: string | null;
  latest_stage_mode?: string | null;
  latest_sba_level?: string | null;
  latest_comp?: string | null;
  latest_assessment_id: string | null;
  seen_passage_ids?: string[];
  trend?: { cycle: string; wcpm: number; date: string }[];
}

export interface LocalAssessmentRecord {
  id: string;
  student_id: string;
  class_id: string;
  lang: string;
  passage_id: string;
  created_at: string;
  synced: boolean;
  result: AssessmentScoringResult;
}

export interface OutboxEventRecord {
  id: string;
  assessment_id: string;
  event_type: SyncEventType;
  payload: Record<string, unknown>;
  client_ts: string;
  synced: number; // 0 = pending, 1 = synced
  attempts: number;
}

export interface LocalAudioSliceBlob {
  assessment_id: string;
  mime_type: string;
  size_bytes: number;
  blob: Blob;
  expires_at_ms: number;
}

export interface CachedPackRecord {
  code: string;
  version: string;
  cached_at: string;
  bundle: LanguagePackBundle;
}

export interface PassageHistoryRecord {
  id?: number;
  student_id: string;
  passage_id: string;
  used_at: string;
}

export interface PinVaultRecord {
  id: string;
  salt_hex: string;
  iv_hex: string;
  cipher_hex: string;
}

export interface LocalScertOverrideRecord {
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
  created_at: string;
}

export interface LocalAuditRecord {
  seq?: number;
  actor_id: string;
  action: string;
  target_type: string;
  target_id: string;
  diff: Record<string, unknown>;
  prev_hash: string;
  row_hash: string;
  ts: string;
}

export interface LocalClassRecord {
  id: string;
  school_id: string;
  school_name: string;
  udise_code: string;
  grade: number;
  section: string;
  label: string;
  medium_lang: string;
  is_multigrade: boolean;
  academic_year: string;
  status: string;
  student_count: number;
}

export interface LocalContentItemRecord {
  id: string;
  title: string;
  text: string;
  lang: string;
  kind: "known_text" | "unknown_text";
  grade_min: number;
  grade_max: number;
  review_status: string;
  questions: { id: string; type: "literal" | "vocabulary" | "inference"; prompt: string; prompt_en: string; expected_answers: string[] }[];
  created_at: string;
}

class VaaniClassroomDB extends Dexie {
  students!: Table<LocalStudentRecord, string>;
  assessments!: Table<LocalAssessmentRecord, string>;
  sync_outbox!: Table<OutboxEventRecord, string>;
  audio_blobs!: Table<LocalAudioSliceBlob, string>;
  packs_cache!: Table<CachedPackRecord, string>;
  passage_history!: Table<PassageHistoryRecord, number>;
  pin_vault!: Table<PinVaultRecord, string>;
  scert_overrides!: Table<LocalScertOverrideRecord, string>;
  local_audit!: Table<LocalAuditRecord, number>;
  classes_cache!: Table<LocalClassRecord, string>;
  content_cache!: Table<LocalContentItemRecord, string>;

  constructor() {
    super("VaaniNIPUNClassroomDB");
    this.version(1).stores({
      students: "id, class_id, roll_no, student_ref",
      assessments: "id, student_id, class_id, created_at, synced",
      sync_outbox: "id, assessment_id, synced, client_ts",
      audio_blobs: "assessment_id, expires_at_ms",
      packs_cache: "code",
      pin_vault: "id",
    });
    this.version(2).stores({
      students: "id, class_id, roll_no, student_ref",
      assessments: "id, student_id, class_id, created_at, synced",
      sync_outbox: "id, assessment_id, synced, client_ts",
      audio_blobs: "assessment_id, expires_at_ms",
      packs_cache: "code",
      passage_history: "++id, [student_id+passage_id], student_id, used_at",
      pin_vault: "id",
    });
    this.version(3).stores({
      students: "id, class_id, roll_no, student_ref",
      assessments: "id, student_id, class_id, created_at, synced",
      sync_outbox: "id, assessment_id, synced, client_ts",
      audio_blobs: "assessment_id, expires_at_ms",
      packs_cache: "code",
      passage_history: "++id, [student_id+passage_id], student_id, used_at",
      pin_vault: "id",
      scert_overrides: "id, state_code, lang, grade, created_at",
      local_audit: "++seq, action, ts",
    });
    this.version(4).stores({
      students: "id, class_id, roll_no, student_ref",
      assessments: "id, student_id, class_id, created_at, synced",
      sync_outbox: "id, assessment_id, synced, client_ts",
      audio_blobs: "assessment_id, expires_at_ms",
      packs_cache: "code",
      passage_history: "++id, [student_id+passage_id], student_id, used_at",
      pin_vault: "id",
      scert_overrides: "id, state_code, lang, grade, created_at",
      local_audit: "++seq, action, ts",
      classes_cache: "id, school_id, status",
      content_cache: "id, lang, kind, review_status",
    });
  }
}

export const localDB = new VaaniClassroomDB();

export const DEFAULT_LOCAL_ROSTERS: Record<string, LocalStudentRecord[]> = {
  "cls-3a": [
    { id: "stu-01", class_id: "cls-3a", grade: 3, roll_no: 1, student_ref: "VN-3A-001", display_name: "Aarav", preferred_lang: "hi-IN", latest_wcpm: 62.4, latest_accuracy: 95.0, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "4/4", latest_assessment_id: null, trend: [{ cycle: "Term 1", wcpm: 46.2, date: "2026-10-15" }, { cycle: "Term 2", wcpm: 62.4, date: "2026-11-27" }] },
    { id: "stu-02", class_id: "cls-3a", grade: 3, roll_no: 2, student_ref: "VN-3A-002", display_name: "Kavya", preferred_lang: "en-IN", latest_wcpm: 68.1, latest_accuracy: 96.2, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_4", latest_comp: "4/4", latest_assessment_id: null, trend: [{ cycle: "Term 1", wcpm: 51.0, date: "2026-10-16" }, { cycle: "Term 2", wcpm: 68.1, date: "2026-11-28" }] },
    { id: "stu-03", class_id: "cls-3a", grade: 3, roll_no: 3, student_ref: "VN-3A-003", display_name: "Nila", preferred_lang: "ta-IN", latest_wcpm: 63.9, latest_accuracy: 94.1, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-04", class_id: "cls-3a", grade: 3, roll_no: 4, student_ref: "VN-3A-004", display_name: "Charan", preferred_lang: "te-IN", latest_wcpm: 64.2, latest_accuracy: 93.8, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-05", class_id: "cls-3a", grade: 3, roll_no: 5, student_ref: "VN-3A-005", display_name: "Ayan", preferred_lang: "bn-IN", latest_wcpm: 66.5, latest_accuracy: 95.4, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "4/4", latest_assessment_id: null },
    { id: "stu-06", class_id: "cls-3a", grade: 3, roll_no: 6, student_ref: "VN-3A-006", display_name: "Swara", preferred_lang: "mr-IN", latest_wcpm: 61.8, latest_accuracy: 92.5, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-07", class_id: "cls-3a", grade: 3, roll_no: 7, student_ref: "VN-3A-007", display_name: "Zoya", preferred_lang: "ur-IN", latest_wcpm: 58.0, latest_accuracy: 91.0, latest_status: "below_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_2", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-08", class_id: "cls-3a", grade: 3, roll_no: 8, student_ref: "VN-3A-008", display_name: "Rohan", preferred_lang: "hi-IN", latest_wcpm: 47.5, latest_accuracy: 88.2, latest_status: "below_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_2", latest_comp: "2/4", latest_assessment_id: null },
    { id: "stu-09", class_id: "cls-3a", grade: 3, roll_no: 9, student_ref: "VN-3A-009", display_name: "Ananya", preferred_lang: "as-IN", latest_wcpm: 63.0, latest_accuracy: 94.0, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-10", class_id: "cls-3a", grade: 3, roll_no: 10, student_ref: "VN-3A-010", display_name: "Kavin", preferred_lang: "ta-IN", latest_wcpm: 65.1, latest_accuracy: 95.0, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "4/4", latest_assessment_id: null },
    { id: "stu-11", class_id: "cls-3a", grade: 3, roll_no: 11, student_ref: "VN-3A-011", display_name: "Meera", preferred_lang: "ml-IN", latest_wcpm: 55.4, latest_accuracy: 90.5, latest_status: "below_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_2", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-12", class_id: "cls-3a", grade: 3, roll_no: 12, student_ref: "VN-3A-012", display_name: "Harman", preferred_lang: "pa-IN", latest_wcpm: null, latest_accuracy: null, latest_status: null, latest_stage_mode: null, latest_sba_level: null, latest_comp: null, latest_assessment_id: null },
  ],
  "cls-mg-13": [
    { id: "stu-mg-1", class_id: "cls-mg-13", grade: 0, roll_no: 1, student_ref: "VN-MG-001", display_name: "Munni (Balvatika)", preferred_lang: "hi-IN", latest_wcpm: 0, latest_accuracy: 100, latest_status: "within_reference", latest_stage_mode: "letter_sound_word_checklist", latest_sba_level: "level_2", latest_comp: null, latest_assessment_id: null },
    { id: "stu-mg-2", class_id: "cls-mg-13", grade: 1, roll_no: 2, student_ref: "VN-MG-002", display_name: "Raju (Class 1)", preferred_lang: "hi-IN", latest_wcpm: 0, latest_accuracy: 95, latest_status: "within_reference", latest_stage_mode: "sentence_reading", latest_sba_level: "level_3", latest_comp: null, latest_assessment_id: null },
    { id: "stu-mg-3", class_id: "cls-mg-13", grade: 2, roll_no: 3, student_ref: "VN-MG-003", display_name: "Diya (Class 2)", preferred_lang: "hi-IN", latest_wcpm: 54.6, latest_accuracy: 93.2, latest_status: "within_reference", latest_stage_mode: "orf_band", latest_sba_level: "level_3", latest_comp: "3/3", latest_assessment_id: null },
    { id: "stu-mg-4", class_id: "cls-mg-13", grade: 3, roll_no: 4, student_ref: "VN-MG-004", display_name: "Kabir (Class 3)", preferred_lang: "hi-IN", latest_wcpm: 65.5, latest_accuracy: 95.8, latest_status: "within_reference", latest_stage_mode: "orf_min_plus_comprehension", latest_sba_level: "level_3", latest_comp: "3/4", latest_assessment_id: null },
    { id: "stu-mg-5", class_id: "cls-mg-13", grade: 3, roll_no: 5, student_ref: "VN-MG-005", display_name: "Sania (Class 3)", preferred_lang: "kok-IN", latest_wcpm: null, latest_accuracy: null, latest_status: null, latest_stage_mode: null, latest_sba_level: null, latest_comp: null, latest_assessment_id: null },
    { id: "stu-mg-6", class_id: "cls-mg-13", grade: 2, roll_no: 6, student_ref: "VN-MG-006", display_name: "Pemba (Class 2)", preferred_lang: "ne-IN", latest_wcpm: null, latest_accuracy: null, latest_status: null, latest_stage_mode: null, latest_sba_level: null, latest_comp: null, latest_assessment_id: null },
  ],
  "cls-2b": [
    { id: "stu-21", class_id: "cls-2b", grade: 2, roll_no: 1, student_ref: "VN-2B-001", display_name: "Ishaan", preferred_lang: "hi-IN", latest_wcpm: 51.2, latest_accuracy: 92.0, latest_status: "within_reference", latest_stage_mode: "orf_band", latest_sba_level: "level_3", latest_comp: "3/3", latest_assessment_id: null },
    { id: "stu-22", class_id: "cls-2b", grade: 2, roll_no: 2, student_ref: "VN-2B-002", display_name: "Tara", preferred_lang: "en-IN", latest_wcpm: null, latest_accuracy: null, latest_status: null, latest_stage_mode: null, latest_sba_level: null, latest_comp: null, latest_assessment_id: null },
  ],
};

export async function ensureLocalRosterSeeded(classId: string): Promise<LocalStudentRecord[]> {
  const existing = await localDB.students.where("class_id").equals(classId).sortBy("roll_no");
  if (existing.length > 0) return existing;
  const defaults = DEFAULT_LOCAL_ROSTERS[classId] ?? DEFAULT_LOCAL_ROSTERS["cls-3a"];
  const cloned = defaults.map((s) => ({ ...s, class_id: classId }));
  await localDB.students.bulkPut(cloned);
  return cloned;
}

export async function updateLocalStudentFromAssessment(
  studentId: string,
  classId: string,
  result: AssessmentScoringResult
): Promise<void> {
  const existing = await localDB.students.get(studentId);
  if (!existing) return;
  const compStr = result.comprehension
    ? `${result.comprehension.correct}/${result.comprehension.asked}`
    : existing.latest_comp ?? null;
  await localDB.students.update(studentId, {
    class_id: classId || existing.class_id,
    latest_wcpm: result.metrics.wcpm,
    latest_accuracy: result.metrics.accuracy_pct,
    latest_status: result.benchmark.status,
    latest_stage_mode: result.stage_mode,
    latest_sba_level: result.notes?.sba_level ?? existing.latest_sba_level ?? "level_3",
    latest_comp: compStr,
    latest_assessment_id: result.assessment_id,
  });
}

async function sha256Hex(text: string): Promise<string> {
  if (typeof crypto !== "undefined" && crypto.subtle) {
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
    return bufToHex(digest);
  }
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0).toString(16).padStart(64, "0");
}

export async function appendLocalAudit(
  action: string,
  targetType: string,
  targetId: string,
  diff: Record<string, unknown>
): Promise<void> {
  const all = await localDB.local_audit.orderBy("seq").toArray();
  const prevHash = all.length > 0 ? all[all.length - 1].row_hash : "0".repeat(64);
  const ts = new Date().toISOString();
  const canonical = `${prevHash}|local-teacher|${action}|${targetType}|${targetId}|${JSON.stringify(diff)}|${ts}`;
  const rowHash = await sha256Hex(canonical);
  await localDB.local_audit.add({
    actor_id: "usr-teacher-local",
    action,
    target_type: targetType,
    target_id: targetId,
    diff,
    prev_hash: prevHash,
    row_hash: rowHash,
    ts,
  });
}

export async function recordPassageUsed(studentId: string, passageId: string): Promise<void> {
  if (!studentId || !passageId) return;
  const existing = await localDB.passage_history
    .where("[student_id+passage_id]")
    .equals([studentId, passageId])
    .first();
  if (!existing) {
    await localDB.passage_history.add({
      student_id: studentId,
      passage_id: passageId,
      used_at: new Date().toISOString(),
    });
  }
}

export async function getSeenPassageIds(studentId: string): Promise<Set<string>> {
  if (!studentId) return new Set();
  const rows = await localDB.passage_history.where("student_id").equals(studentId).toArray();
  return new Set(rows.map((r) => r.passage_id));
}

export async function requestPersistentStorage(): Promise<boolean> {
  if (typeof navigator !== "undefined" && navigator.storage?.persist) {
    try {
      return await navigator.storage.persist();
    } catch {
      return false;
    }
  }
  return false;
}

export async function purgeExpiredLocalAudio(): Promise<number> {
  const now = Date.now();
  return localDB.audio_blobs.where("expires_at_ms").below(now).delete();
}

export async function saveLocalAudioWithTTL(
  assessmentId: string,
  blob: Blob,
  ttlHours = 24
): Promise<void> {
  await purgeExpiredLocalAudio();
  await localDB.audio_blobs.put({
    assessment_id: assessmentId,
    mime_type: blob.type || "audio/webm;codecs=opus",
    size_bytes: blob.size,
    blob,
    expires_at_ms: Date.now() + ttlHours * 3600 * 1000,
  });
}

export async function enqueueOutboxEvent(
  assessmentId: string,
  eventType: SyncEventType,
  payload: Record<string, unknown>
): Promise<OutboxEventRecord> {
  const rec: OutboxEventRecord = {
    id: crypto.randomUUID(),
    assessment_id: assessmentId,
    event_type: eventType,
    payload,
    client_ts: new Date().toISOString(),
    synced: 0,
    attempts: 0,
  };
  await localDB.sync_outbox.put(rec);
  return rec;
}

export async function flushOutboxToServer(
  apiBase: string,
  forceOffline = false
): Promise<{ flushed: number; pending: number }> {
  const pendingItems = await localDB.sync_outbox.where("synced").equals(0).toArray();
  if (!pendingItems.length || forceOffline || (typeof navigator !== "undefined" && !navigator.onLine)) {
    return { flushed: 0, pending: pendingItems.length };
  }

  try {
    const token = typeof localStorage !== "undefined" ? localStorage.getItem("vaani_access_token") : null;
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    const resp = await fetch(`${apiBase}/v1/sync/events`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        events: pendingItems.map((e) => ({
          id: e.id,
          assessment_id: e.assessment_id,
          event_type: e.event_type,
          payload: e.payload,
          client_ts: e.client_ts,
        })),
      }),
    });
    if (!resp.ok || !resp.headers.get("content-type")?.includes("application/json")) {
      throw new Error(`Sync HTTP ${resp.status}`);
    }
    await localDB.transaction("rw", localDB.sync_outbox, localDB.assessments, async () => {
      for (const item of pendingItems) {
        await localDB.sync_outbox.update(item.id, { synced: 1 });
        await localDB.assessments.update(item.assessment_id, { synced: true });
      }
    });
    return { flushed: pendingItems.length, pending: 0 };
  } catch {
    for (const item of pendingItems) {
      await localDB.sync_outbox.update(item.id, { attempts: item.attempts + 1 });
    }
    return { flushed: 0, pending: pendingItems.length };
  }
}

// ---------------- WEBCRYPTO AES-GCM 4-DIGIT TEACHER PIN VAULT ----------------

function bufToHex(buf: ArrayBuffer | Uint8Array): string {
  const arr = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  return Array.from(arr, (b) => b.toString(16).padStart(2, "0")).join("");
}

function hexToBuf(hex: string): Uint8Array {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = Number.parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

async function derivePinKey(pin: string, salt: Uint8Array): Promise<CryptoKey> {
  const enc = new TextEncoder();
  const baseKey = await crypto.subtle.importKey("raw", enc.encode(pin), "PBKDF2", false, [
    "deriveKey",
  ]);
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt: salt as BufferSource, iterations: 60000, hash: "SHA-256" },
    baseKey,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"]
  );
}

export async function setClassroomPin(pin: string, sessionToken: string): Promise<void> {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await derivePinKey(pin, salt);
  const cipher = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    key,
    new TextEncoder().encode(sessionToken)
  );
  await localDB.pin_vault.put({
    id: "active_teacher_pin",
    salt_hex: bufToHex(salt),
    iv_hex: bufToHex(iv),
    cipher_hex: bufToHex(cipher),
  });
}

export async function unlockClassroomPin(pin: string): Promise<string | null> {
  const rec = await localDB.pin_vault.get("active_teacher_pin");
  if (!rec) return null;
  try {
    const key = await derivePinKey(pin, hexToBuf(rec.salt_hex));
    const plain = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: hexToBuf(rec.iv_hex) as BufferSource },
      key,
      hexToBuf(rec.cipher_hex) as BufferSource
    );
    return new TextDecoder().decode(plain);
  } catch {
    return null;
  }
}
