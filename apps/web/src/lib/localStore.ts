/**
 * MOD-07a & MOD-11: Local-First Dexie IndexedDB Store (v2), Idempotent Outbox Sync Queue,
 * Local Per-Student Unseen Passage History (AC-08 — stays on teacher device only),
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

class VaaniClassroomDB extends Dexie {
  students!: Table<LocalStudentRecord, string>;
  assessments!: Table<LocalAssessmentRecord, string>;
  sync_outbox!: Table<OutboxEventRecord, string>;
  audio_blobs!: Table<LocalAudioSliceBlob, string>;
  packs_cache!: Table<CachedPackRecord, string>;
  passage_history!: Table<PassageHistoryRecord, number>;
  pin_vault!: Table<PinVaultRecord, string>;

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
  }
}

export const localDB = new VaaniClassroomDB();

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
    const resp = await fetch(`${apiBase}/v1/sync/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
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
    if (!resp.ok) {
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
