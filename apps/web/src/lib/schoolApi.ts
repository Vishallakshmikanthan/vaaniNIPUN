/**
 * School Platform API & Offline Event Log Client (SP-01 through SP-15).
 * Every classroom write operation falls back seamlessly to IndexedDB + idempotent outbox sync (SP-12).
 */

import type { PassageItem, UserRole } from "@vaani/contracts";
import { fetchJsonWithRole, getApiBaseUrl } from "./apiClient";
import { appendLocalAudit, enqueueOutboxEvent, localDB } from "./localStore";

export interface AuthUserSession {
  id: string;
  username: string | null;
  display_name: string;
  role: UserRole;
  org_id: string;
  org_path: string;
  language?: string;
  must_change_password: boolean;
  assigned_class_ids?: string[];
}

export interface AuthStatusResponse {
  app_mode: "demo" | "production";
  demo_banner: boolean;
  needs_initial_setup: boolean;
  authenticated_user: AuthUserSession | null;
}

export function saveAuthTokens(accessToken: string, refreshToken?: string): void {
  localStorage.setItem("vaani_access_token", accessToken);
  if (refreshToken) localStorage.setItem("vaani_refresh_token", refreshToken);
}

export function clearAuthTokens(): void {
  localStorage.removeItem("vaani_access_token");
  localStorage.removeItem("vaani_refresh_token");
}

// ---------------- SP-01: AUTH, SETUP & USERS ----------------

export async function fetchAuthStatus(forceOffline = false): Promise<AuthStatusResponse> {
  try {
    return await fetchJsonWithRole<AuthStatusResponse>("/v1/auth/status", "teacher", undefined, forceOffline);
  } catch {
    return {
      app_mode: "demo",
      demo_banner: true,
      needs_initial_setup: false,
      authenticated_user: null,
    };
  }
}

export async function initialSetupSchool(payload: {
  school_name: string;
  udise_code?: string;
  state_code: string;
  medium_langs: string[];
  academic_year_label: string;
  head_teacher_name: string;
  username: string;
  password: string;
  language: string;
}): Promise<any> {
  const res = await fetchJsonWithRole<any>("/v1/auth/setup", "head_teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (res.access_token) saveAuthTokens(res.access_token, res.refresh_token);
  return res;
}

export async function loginWithPassword(username: string, password: string): Promise<any> {
  const res = await fetchJsonWithRole<any>("/v1/auth/login", "teacher", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  if (res.access_token) saveAuthTokens(res.access_token, res.refresh_token);
  return res;
}

export async function logoutSession(): Promise<void> {
  try {
    await fetchJsonWithRole("/v1/auth/logout", "teacher", { method: "POST" });
  } catch {
    // ignore offline logout
  }
  clearAuthTokens();
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<any> {
  return fetchJsonWithRole("/v1/auth/change-password", "teacher", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
}

export async function fetchSchoolUsers(forceOffline = false): Promise<any[]> {
  try {
    const res = await fetchJsonWithRole<{ users: any[] }>("/v1/users", "head_teacher", undefined, forceOffline);
    return res.users ?? [];
  } catch {
    return [];
  }
}

export async function createSchoolUser(payload: {
  username: string;
  display_name: string;
  role: string;
  language: string;
  class_ids: string[];
}): Promise<any> {
  return fetchJsonWithRole("/v1/users", "head_teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function patchSchoolUser(userId: string, payload: Record<string, unknown>): Promise<any> {
  return fetchJsonWithRole(`/v1/users/${userId}`, "head_teacher", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function resetSchoolUserPassword(userId: string): Promise<any> {
  return fetchJsonWithRole(`/v1/users/${userId}/reset-password`, "head_teacher", {
    method: "POST",
  });
}

// ---------------- SP-02: SCHOOL, ACADEMIC YEARS & CYCLES ----------------

export async function fetchSchoolProfile(role: UserRole = "head_teacher", forceOffline = false): Promise<any> {
  try {
    return await fetchJsonWithRole("/v1/school", role, undefined, forceOffline);
  } catch {
    return {
      id: "sch-bharatpur-01",
      name: "PM SHRI Govt Primary School, Rampur",
      udise_code: "09140200102",
      state_code: "IN-UP",
      medium_langs: ["hi-IN", "en-IN"],
      settings: { default_asr_provider: "manual", log_retention_days: 90, audio_retention_days: 0 },
      is_demo: true,
    };
  }
}

export async function updateSchoolProfile(payload: Record<string, unknown>): Promise<any> {
  return fetchJsonWithRole("/v1/school", "head_teacher", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function fetchAcademicYears(role: UserRole = "head_teacher", forceOffline = false): Promise<any[]> {
  try {
    const r = await fetchJsonWithRole<{ academic_years: any[] }>("/v1/academic-years", role, undefined, forceOffline);
    return r.academic_years ?? [];
  } catch {
    return [{ id: "ay-2026-27", label: "2026-27", start_date: "2026-04-01", end_date: "2027-03-31", status: "active" }];
  }
}

export async function createAcademicYear(payload: {
  label: string;
  start_date: string;
  end_date: string;
  create_default_cycles?: boolean;
}): Promise<any> {
  return fetchJsonWithRole("/v1/academic-years", "head_teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchCycles(role: UserRole = "teacher", forceOffline = false): Promise<any[]> {
  try {
    const r = await fetchJsonWithRole<{ cycles: any[] }>("/v1/cycles", role, undefined, forceOffline);
    return r.cycles ?? [];
  } catch {
    return [
      { id: "cyc-2026-baseline", label: "Term 1 (Baseline)", start_date: "2026-04-01", end_date: "2026-08-31", kind: "baseline" },
      { id: "cyc-2026-midline", label: "Term 2 (Midline)", start_date: "2026-09-01", end_date: "2026-12-31", kind: "midline", is_current: true },
      { id: "cyc-2026-endline", label: "Term 3 (Endline)", start_date: "2027-01-01", end_date: "2027-03-31", kind: "endline" },
    ];
  }
}

export async function createCycle(payload: {
  academic_year_id: string;
  label: string;
  start_date: string;
  end_date: string;
  kind: string;
}): Promise<any> {
  return fetchJsonWithRole("/v1/cycles", "head_teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// ---------------- SP-03: CLASSES, ROLLOVER & DEMO DATA ----------------

export async function createClassOfflineSafe(
  payload: {
    grade: number;
    section: string;
    label?: string;
    medium_lang: string;
    is_multigrade: boolean;
    teacher_ids?: string[];
  },
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole("/v1/classes", "head_teacher", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    } catch (err: any) {
      if (String(err?.message).includes("restricted") || String(err?.message).includes("403")) throw err;
    }
  }
  const cid = `cls-${crypto.randomUUID().slice(0, 8)}`;
  const rec = {
    id: cid,
    school_id: "sch-bharatpur-01",
    school_name: "School",
    udise_code: "",
    grade: payload.grade,
    section: payload.section.toUpperCase(),
    label: payload.label || `Class ${payload.grade}-${payload.section.toUpperCase()}`,
    medium_lang: payload.medium_lang,
    is_multigrade: payload.is_multigrade,
    academic_year: "2026-27",
    status: "active",
    student_count: 0,
  };
  await localDB.classes_cache.put(rec);
  await enqueueOutboxEvent(cid, "CLASS_CREATED", rec);
  return rec;
}

export async function archiveClass(classId: string): Promise<any> {
  return fetchJsonWithRole(`/v1/classes/${classId}/archive`, "head_teacher", { method: "POST" });
}

export async function previewRollover(toYearId: string, holdBackIds: string[]): Promise<any> {
  return fetchJsonWithRole("/v1/year-rollover/preview", "head_teacher", {
    method: "POST",
    body: JSON.stringify({ to_academic_year_id: toYearId, hold_back_student_ids: holdBackIds }),
  });
}

export async function commitRollover(toYearId: string, holdBackIds: string[]): Promise<any> {
  return fetchJsonWithRole("/v1/year-rollover/commit", "head_teacher", {
    method: "POST",
    body: JSON.stringify({ to_academic_year_id: toYearId, hold_back_student_ids: holdBackIds }),
  });
}

export async function undoRollover(undoToken: string): Promise<any> {
  return fetchJsonWithRole("/v1/year-rollover/undo", "head_teacher", {
    method: "POST",
    body: JSON.stringify({ undo_token: undoToken }),
  });
}

export async function removeDemoData(): Promise<any> {
  return fetchJsonWithRole("/v1/admin/demo-data/remove", "head_teacher", { method: "POST" });
}

export async function reseedDemoData(): Promise<any> {
  return fetchJsonWithRole("/v1/admin/demo-data/seed", "head_teacher", { method: "POST" });
}

// ---------------- SP-04 & SP-11: STUDENTS, NOTES, TRANSFERS & IMPORTS ----------------

export async function createStudentOfflineSafe(
  payload: {
    class_id: string;
    roll_no: number;
    display_name: string;
    grade: number;
    home_lang: string;
    pen?: string;
    support_note?: string;
  },
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      const srv = await fetchJsonWithRole<any>("/v1/students", role, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await localDB.students.put({
        id: srv.id,
        class_id: srv.class_id,
        grade: srv.grade,
        roll_no: srv.roll_no,
        student_ref: srv.student_ref,
        display_name: srv.display_name,
        preferred_lang: srv.preferred_lang,
        latest_wcpm: null,
        latest_accuracy: null,
        latest_status: null,
        latest_assessment_id: null,
      });
      return srv;
    } catch (err: any) {
      if (String(err?.message).includes("already exists")) throw err;
    }
  }
  const sid = `stu-${crypto.randomUUID().slice(0, 8)}`;
  const sref = `VN-${payload.grade}A-${String(payload.roll_no).padStart(3, "0")}`;
  const localStu = {
    id: sid,
    class_id: payload.class_id,
    grade: payload.grade,
    roll_no: payload.roll_no,
    student_ref: sref,
    display_name: payload.display_name,
    preferred_lang: payload.home_lang,
    latest_wcpm: null,
    latest_accuracy: null,
    latest_status: null,
    latest_assessment_id: null,
  };
  await localDB.students.put(localStu);
  await enqueueOutboxEvent(sid, "STUDENT_ADDED", {
    ...localStu,
    home_lang: payload.home_lang,
    support_note: payload.support_note,
    meta_version: 1,
  });
  await appendLocalAudit("STUDENT_ADDED_OFFLINE", "student", sref, { roll_no: payload.roll_no });
  return localStu;
}

export async function patchStudentOfflineSafe(
  studentId: string,
  payload: Record<string, unknown>,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole(`/v1/students/${studentId}`, role, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
    } catch {
      // queue below
    }
  }
  await localDB.students.update(studentId, payload as any);
  await enqueueOutboxEvent(studentId, "STUDENT_EDITED", { id: studentId, ...payload, meta_version: Date.now() });
  return { id: studentId, ...payload };
}

export async function fetchStudentProfile(studentId: string, role: UserRole = "teacher", forceOffline = false): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole(`/v1/students/${studentId}`, role);
    } catch {
      // local fallback
    }
  }
  const stu = await localDB.students.get(studentId);
  const asms = await localDB.assessments.where("student_id").equals(studentId).toArray();
  return {
    student: stu,
    level: { level_id: `lvl-c${stu?.grade ?? 3}-t1`, stage_mode: "orf_min_plus_comprehension", tier: 1, evidence_ids: [] },
    recommendations: [],
    support_plans: [],
    anecdotal_notes: [],
    observations: asms.map((a) => ({
      id: a.id,
      lang: a.lang,
      grade: a.result.grade,
      wcpm: a.result.metrics.wcpm,
      accuracy_pct: a.result.metrics.accuracy_pct,
      sba_level: a.result.notes?.sba_level,
      benchmark_status: a.result.benchmark.status,
      created_at: a.created_at,
    })),
  };
}

export async function addAnecdotalNoteOfflineSafe(
  studentId: string,
  text: string,
  tag = "reading_habit",
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole(`/v1/students/${studentId}/notes`, role, {
        method: "POST",
        body: JSON.stringify({ text, tag }),
      });
    } catch {
      // offline queue
    }
  }
  const nid = `note-${crypto.randomUUID().slice(0, 8)}`;
  await enqueueOutboxEvent(nid, "ANECDOTAL_NOTE_ADDED", { id: nid, student_id: studentId, text, tag });
  return { id: nid, student_id: studentId, text, tag, ts: new Date().toISOString() };
}

export async function transferStudent(
  studentId: string,
  payload: { guardian_request_recorded: boolean; guardian_name_or_relation?: string; destination_school_note?: string }
): Promise<any> {
  return fetchJsonWithRole(`/v1/students/${studentId}/transfer`, "head_teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function previewRosterImport(classId: string, file: File, role: UserRole = "head_teacher"): Promise<any> {
  const fd = new FormData();
  fd.append("class_id", classId);
  fd.append("file", file);
  return fetchJsonWithRole("/v1/imports/roster/preview", role, { method: "POST", body: fd });
}

export async function commitRosterImport(
  importJobId: string,
  classId: string,
  duplicateAction: "skip" | "merge" = "skip",
  role: UserRole = "head_teacher"
): Promise<any> {
  return fetchJsonWithRole("/v1/imports/roster/commit", role, {
    method: "POST",
    body: JSON.stringify({
      import_job_id: importJobId,
      class_id: classId,
      duplicate_action: duplicateAction,
      idempotency_key: `commit-${importJobId}`,
    }),
  });
}

export async function previewOneRosterImport(files: File[]): Promise<any> {
  const fd = new FormData();
  for (const f of files) fd.append("files", f);
  return fetchJsonWithRole("/v1/imports/oneroster/preview", "head_teacher", { method: "POST", body: fd });
}

export async function commitOneRosterImport(importJobId: string): Promise<any> {
  return fetchJsonWithRole("/v1/imports/oneroster/commit", "head_teacher", {
    method: "POST",
    body: JSON.stringify({ import_job_id: importJobId }),
  });
}

// ---------------- SP-05: CONTENT LIBRARY ----------------

export async function uploadContentFile(params: {
  file: File;
  title: string;
  sourceKind: "curriculum" | "assessment_bank";
  defaultItemKind: "known_text" | "unknown_text";
  lang?: string;
  langConfirmed: boolean;
  gradeMin: number;
  gradeMax: number;
  rightsAttested: boolean;
  role?: UserRole;
}): Promise<any> {
  const fd = new FormData();
  fd.append("title", params.title);
  fd.append("source_kind", params.sourceKind);
  fd.append("default_item_kind", params.defaultItemKind);
  if (params.lang) fd.append("lang", params.lang);
  fd.append("lang_confirmed", String(params.langConfirmed));
  fd.append("grade_min", String(params.gradeMin));
  fd.append("grade_max", String(params.gradeMax));
  fd.append("rights_attested", String(params.rightsAttested));
  fd.append("file", params.file);
  return fetchJsonWithRole("/v1/content/upload", params.role ?? "teacher", { method: "POST", body: fd });
}

export async function fetchContentLibrary(
  filters: { lang?: string; kind?: "known_text" | "unknown_text" } = {},
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any[]> {
  if (!forceOffline) {
    try {
      const qs = new URLSearchParams();
      if (filters.lang) qs.set("lang", filters.lang);
      if (filters.kind) qs.set("kind", filters.kind);
      const qstr = qs.toString() ? `?${qs.toString()}` : "";
      const res = await fetchJsonWithRole<{ items: any[] }>(`/v1/content${qstr}`, role);
      for (const it of res.items ?? []) {
        await localDB.content_cache.put({
          id: it.id,
          title: it.title,
          text: it.text,
          lang: it.lang,
          kind: it.kind,
          grade_min: it.grade_min,
          grade_max: it.grade_max,
          review_status: it.review_status,
          questions: it.questions ?? [],
          created_at: it.created_at,
        });
      }
      return res.items ?? [];
    } catch {
      // local fallback
    }
  }
  const all = await localDB.content_cache.toArray();
  return all.filter((x) => (!filters.lang || x.lang === filters.lang) && (!filters.kind || x.kind === filters.kind));
}

export async function patchContentItem(contentId: string, payload: Record<string, unknown>, role: UserRole = "teacher"): Promise<any> {
  return fetchJsonWithRole(`/v1/content/${contentId}`, role, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function approveContentItem(
  contentId: string,
  targetStatus: "teacher_reviewed" | "educator_signed_off",
  role: UserRole = "teacher"
): Promise<any> {
  return fetchJsonWithRole(`/v1/content/${contentId}/approve`, role, {
    method: "POST",
    body: JSON.stringify({ target_status: targetStatus, lang_confirmed: true }),
  });
}

export async function fetchMergedSchoolPassages(
  lang: string,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<PassageItem[]> {
  if (!forceOffline) {
    try {
      const r = await fetchJsonWithRole<{ passages: PassageItem[] }>(
        `/v1/passages?lang=${encodeURIComponent(lang)}&include_known_text=true`,
        role
      );
      return (r.passages ?? []).filter((p) => p.is_school_content);
    } catch {
      // local cache fallback
    }
  }
  const cached = await localDB.content_cache.where("lang").equals(lang).toArray();
  return cached
    .filter((c) => c.review_status === "educator_signed_off")
    .map((c) => {
      const words = c.text.split(/\s+/).filter(Boolean);
      return {
        id: c.id,
        lang: c.lang,
        grade: c.grade_min,
        level: 1,
        stage_kind: c.grade_min === 0 ? "balvatika" : c.grade_min === 1 ? "class1_sentences" : "passage",
        title: c.title,
        title_en: c.title,
        text: c.text,
        sentences: [c.text],
        sentence_count: 8,
        word_count: words.length,
        akshara_count: words.length * 2,
        conjunct_ratio: 0.1,
        phrase_break_indices: [],
        line_break_indices: [],
        unknown_text_eligible: c.kind === "unknown_text",
        content_kind: c.kind,
        is_school_content: true,
        review_status: "educator_signed_off",
        ecl_codes: [],
        questions: c.questions,
        author_note: "School Library Content",
        simulator: {
          label: "School Passage Preview",
          description: "School content preview",
          duration_ms: Math.max(2000, words.length * 480),
          transcript: c.text,
          words: words.map((w, i) => ({ text: w, start_ms: i * 480, end_ms: (i + 1) * 440, gop_score: 0.9 })),
          segments: [{ start_ms: 0, end_ms: Math.max(2000, words.length * 480) }],
        },
      };
    });
}

// ---------------- SP-06: LADDER, RECOMMENDATIONS & SUPPORT PLANS ----------------

export async function decideRecommendationOfflineSafe(
  recId: string,
  decision: "accept" | "decline",
  reason?: string,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole(`/v1/recommendations/${recId}/decision`, role, {
        method: "POST",
        body: JSON.stringify({ decision, reason }),
      });
    } catch {
      // queue offline
    }
  }
  await enqueueOutboxEvent(recId, "RECOMMENDATION_DECIDED", { recommendation_id: recId, decision, reason });
  return { id: recId, status: decision === "accept" ? "accepted" : "declined" };
}

export async function createSupportPlanOfflineSafe(
  payload: { student_id: string; focus: string; activities: string[]; review_date: string },
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole("/v1/support-plans", role, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    } catch {
      // queue offline
    }
  }
  const pid = `sp-${crypto.randomUUID().slice(0, 8)}`;
  await enqueueOutboxEvent(pid, "SUPPORT_PLAN_SAVED", { id: pid, ...payload });
  return { id: pid, ...payload, status: "active" };
}

// ---------------- SP-07: RUBRICS ----------------

export async function fetchRubrics(role: UserRole = "teacher", forceOffline = false): Promise<any[]> {
  try {
    const r = await fetchJsonWithRole<{ rubrics: any[] }>("/v1/rubrics", role, undefined, forceOffline);
    return r.rubrics ?? [];
  } catch {
    return [];
  }
}

export async function cloneRubric(rubricId: string, name: string, role: UserRole = "head_teacher"): Promise<any> {
  return fetchJsonWithRole(`/v1/rubrics/${rubricId}/clone?name=${encodeURIComponent(name)}`, role, {
    method: "POST",
  });
}

export async function editRubricVersioned(rubricId: string, payload: { name: string; dimensions: any[] }, role: UserRole = "head_teacher"): Promise<any> {
  return fetchJsonWithRole(`/v1/rubrics/${rubricId}`, role, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function assignClassRubric(classId: string, rubricId: string, role: UserRole = "head_teacher"): Promise<any> {
  return fetchJsonWithRole(`/v1/classes/${classId}/rubric`, role, {
    method: "PUT",
    body: JSON.stringify({ rubric_id: rubricId }),
  });
}

export async function fetchRubricSuggestion(assessmentId: string, role: UserRole = "teacher", forceOffline = false): Promise<any> {
  if (forceOffline) return null;
  try {
    return await fetchJsonWithRole(`/v1/assessments/${assessmentId}/rubric-suggestion`, role);
  } catch {
    return null;
  }
}

export async function saveRubricRatingOfflineSafe(
  assessmentId: string,
  studentId: string,
  ratings: { accuracy: number; speed: number; expression: number; comprehension: number },
  overallSbaLevel?: string | null,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole(`/v1/assessments/${assessmentId}/rubric-rating`, role, {
        method: "POST",
        body: JSON.stringify({ ...ratings, overall_sba_level: overallSbaLevel }),
      });
    } catch {
      // queue offline
    }
  }
  await enqueueOutboxEvent(assessmentId, "RUBRIC_RATED", {
    assessment_id: assessmentId,
    student_id: studentId,
    ratings,
  });
  return { assessment_id: assessmentId, ratings, rubric_version: 1 };
}

// ---------------- SP-08 & SP-09: COVERAGE & MONITORING ----------------

export async function fetchClassCoverage(
  classId: string,
  cycleId?: string,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      const qs = cycleId ? `?cycle=${encodeURIComponent(cycleId)}` : "";
      return await fetchJsonWithRole(`/v1/classes/${classId}/coverage${qs}`, role);
    } catch {
      // offline fallback
    }
  }
  const stus = await localDB.students.where("class_id").equals(classId).sortBy("roll_no");
  const items = stus.map((s) => ({
    student_id: s.id,
    roll_no: s.roll_no,
    student_ref: s.student_ref,
    display_name: s.display_name,
    grade: s.grade,
    preferred_lang: s.preferred_lang,
    status: s.latest_status ? "observed" : "pending",
  }));
  const observed = items.filter((x) => x.status === "observed").length;
  const pending = items.length - observed;
  return {
    class_id: classId,
    cycle_label: "Current Cycle (Offline)",
    counts: { total: items.length, observed, pending, absent: 0 },
    next_child: items.find((x) => x.status === "pending") ?? items[0] ?? null,
    students: items,
  };
}

export async function markStudentCycleStatusOfflineSafe(
  classId: string,
  studentId: string,
  status: "absent" | "pending",
  cycleId?: string,
  role: UserRole = "teacher",
  forceOffline = false
): Promise<any> {
  if (!forceOffline) {
    try {
      return await fetchJsonWithRole(`/v1/classes/${classId}/students/${studentId}/cycle-status`, role, {
        method: "POST",
        body: JSON.stringify({ status, cycle_id: cycleId }),
      });
    } catch {
      // queue offline
    }
  }
  await enqueueOutboxEvent(studentId, "STUDENT_MARKED_ABSENT", {
    class_id: classId,
    student_id: studentId,
    cycle_id: cycleId,
    status,
  });
  return { student_id: studentId, status };
}

export async function fetchMonitorClass(classId: string, cycleId?: string, role: UserRole = "teacher", forceOffline = false): Promise<any> {
  const qs = cycleId ? `?cycle=${encodeURIComponent(cycleId)}` : "";
  return fetchJsonWithRole(`/v1/monitor/class/${classId}${qs}`, role, undefined, forceOffline);
}

export async function fetchMonitorSchool(cycleId?: string, forceOffline = false): Promise<any> {
  const qs = cycleId ? `?cycle=${encodeURIComponent(cycleId)}` : "";
  return fetchJsonWithRole(`/v1/monitor/school${qs}`, "head_teacher", undefined, forceOffline);
}

export async function fetchMonitorSupportList(classId: string, role: UserRole = "teacher", forceOffline = false): Promise<any> {
  return fetchJsonWithRole(`/v1/monitor/support-list?class=${encodeURIComponent(classId)}`, role, undefined, forceOffline);
}

// ---------------- SP-10: GUARDIAN REPORTS & CONSENT WITHDRAWAL ----------------

export async function generateGuardianReports(classId: string, cycleId?: string, role: UserRole = "teacher"): Promise<any> {
  return fetchJsonWithRole("/v1/guardian-reports/generate", role, {
    method: "POST",
    body: JSON.stringify({ class_id: classId, cycle_id: cycleId }),
  });
}

export async function fetchGuardianReports(classId: string, cycleId?: string, role: UserRole = "teacher"): Promise<any[]> {
  const qs = new URLSearchParams({ class_id: classId });
  if (cycleId) qs.set("cycle_id", cycleId);
  const r = await fetchJsonWithRole<{ reports: any[] }>(`/v1/guardian-reports?${qs.toString()}`, role);
  return r.reports ?? [];
}

export async function shareGuardianReport(
  reportId: string,
  sharedVia: "pdf" | "print" | "whatsapp_link",
  role: UserRole = "teacher"
): Promise<any> {
  return fetchJsonWithRole(`/v1/guardian-reports/${reportId}/share`, role, {
    method: "POST",
    body: JSON.stringify({ shared_via: sharedVia }),
  });
}

export async function withdrawStudentConsent(studentId: string, deleteExistingData = false, role: UserRole = "teacher"): Promise<any> {
  return fetchJsonWithRole(`/v1/consents/${studentId}/withdraw`, role, {
    method: "POST",
    body: JSON.stringify({ delete_existing_data: deleteExistingData }),
  });
}

// ---------------- SP-13, SP-14 & SP-15: OPS, PRIVACY RIGHTS & ONBOARDING ----------------

export async function fetchAdminStatus(): Promise<any> {
  return fetchJsonWithRole("/v1/admin/status", "head_teacher");
}

export async function createEncryptedBackup(): Promise<any> {
  return fetchJsonWithRole("/v1/admin/backup", "head_teacher", { method: "POST" });
}

export async function restoreEncryptedBackup(b64: string): Promise<any> {
  return fetchJsonWithRole("/v1/admin/restore", "head_teacher", {
    method: "POST",
    body: JSON.stringify({ encrypted_backup_b64: b64 }),
  });
}

export async function runRetentionJob(): Promise<any> {
  return fetchJsonWithRole("/v1/admin/retention/run", "head_teacher", { method: "POST" });
}

export async function fetchPrivacyPosture(role: UserRole = "head_teacher"): Promise<any> {
  return fetchJsonWithRole("/v1/privacy/posture", role);
}

export async function fetchRightsRequests(): Promise<any[]> {
  const r = await fetchJsonWithRole<{ requests: any[] }>("/v1/privacy/rights-requests", "head_teacher");
  return r.requests ?? [];
}

export async function submitRightsRequest(payload: {
  student_id: string;
  request_type: "access" | "correction" | "deletion";
  requested_by_guardian: string;
  corrections?: Record<string, unknown>;
}): Promise<any> {
  return fetchJsonWithRole("/v1/privacy/rights-requests", "head_teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchOnboardingChecklist(role: UserRole = "head_teacher", forceOffline = false): Promise<any> {
  try {
    return await fetchJsonWithRole("/v1/onboarding/checklist", role, undefined, forceOffline);
  } catch {
    return null;
  }
}

export async function submitAppFeedback(payload: {
  language: string;
  device_type: string;
  category: string;
  message: string;
}): Promise<any> {
  return fetchJsonWithRole("/v1/feedback", "teacher", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchItApiTokens(): Promise<any[]> {
  const r = await fetchJsonWithRole<{ tokens: any[] }>("/v1/admin/api-tokens", "head_teacher");
  return r.tokens ?? [];
}

export async function createItApiToken(name: string): Promise<any> {
  return fetchJsonWithRole("/v1/admin/api-tokens", "head_teacher", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export async function revokeItApiToken(tokenId: string): Promise<any> {
  return fetchJsonWithRole(`/v1/admin/api-tokens/${tokenId}`, "head_teacher", { method: "DELETE" });
}

export function getBackendDownloadUrl(path: string): string {
  return `${getApiBaseUrl()}${path}`;
}
