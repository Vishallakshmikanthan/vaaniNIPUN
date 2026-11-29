import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import type { PackManifest, UserRole } from "@vaani/contracts";
import { CheckCircle2, Database, HelpCircle, Key, Printer, Shield, Users } from "lucide-react";
import { fetchAuditLogsOfflineSafe, type ClassSummaryItem, type StudentRosterItem } from "../lib/apiClient";
import {
  createCycle,
  createEncryptedBackup,
  createItApiToken,
  createSchoolUser,
  fetchAcademicYears,
  fetchAdminStatus,
  fetchCycles,
  fetchItApiTokens,
  fetchOnboardingChecklist,
  fetchPrivacyPosture,
  fetchRightsRequests,
  fetchSchoolProfile,
  fetchSchoolUsers,
  getBackendDownloadUrl,
  patchSchoolUser,
  reseedDemoData,
  resetSchoolUserPassword,
  restoreEncryptedBackup,
  revokeItApiToken,
  runRetentionJob,
  submitAppFeedback,
  submitRightsRequest,
  updateSchoolProfile,
} from "../lib/schoolApi";

interface AdminAndHelpViewProps {
  mode: "admin" | "help";
  role: UserRole;
  classes: ClassSummaryItem[];
  roster: StudentRosterItem[];
  manifests: PackManifest[];
  uiLang: string;
  simulateOffline: boolean;
  onRefresh: () => void;
}

export const AdminAndHelpView: React.FC<AdminAndHelpViewProps> = ({
  mode,
  role,
  classes,
  roster,
  manifests,
  uiLang,
  simulateOffline,
  onRefresh,
}) => {
  const [adminTab, setAdminTab] = useState<"school" | "teachers" | "calendar" | "ops" | "privacy">("school");
  const [school, setSchool] = useState<any | null>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [years, setYears] = useState<any[]>([]);
  const [cycles, setCycles] = useState<any[]>([]);
  const [adminStatus, setAdminStatus] = useState<any | null>(null);
  const [posture, setPosture] = useState<any | null>(null);
  const [rightsReqs, setRightsReqs] = useState<any[]>([]);
  const [auditData, setAuditData] = useState<any | null>(null);
  const [apiTokens, setApiTokens] = useState<any[]>([]);
  const [checklist, setChecklist] = useState<any | null>(null);

  // Teacher creation state
  const [newUsername, setNewUsername] = useState("");
  const [newTeacherName, setNewTeacherName] = useState("");
  const [assignedClassIds, setAssignedClassIds] = useState<string[]>([]);
  const [tempPwBanner, setTempPwBanner] = useState<string | null>(null);

  // Cycle state
  const [cycLabel, setCycLabel] = useState("");
  const [cycStart, setCycStart] = useState("2027-04-01");
  const [cycEnd, setCycEnd] = useState("2027-07-31");

  // Backup / Token / Rights / Feedback state
  const [lastBackupB64, setLastBackupB64] = useState("");
  const [newTokenName, setNewTokenName] = useState("School ERP Read-Only");
  const [shownRawToken, setShownRawToken] = useState<string | null>(null);
  const [rrStudentId, setRrStudentId] = useState(roster[0]?.id || "");
  const [rrType, setRrType] = useState<"access" | "correction" | "deletion">("access");
  const [rrGuardian, setRrGuardian] = useState("");
  const [rrOutput, setRrOutput] = useState<any | null>(null);

  const [fbMsg, setFbMsg] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadAll = async () => {
    void fetchOnboardingChecklist(role, simulateOffline).then(setChecklist);
    if (mode === "help" || simulateOffline) return;
    void fetchSchoolProfile(role).then(setSchool).catch(() => null);
    void fetchAcademicYears(role).then(setYears).catch(() => null);
    void fetchCycles(role).then(setCycles).catch(() => null);
    if (role === "head_teacher") {
      void fetchSchoolUsers().then(setUsers).catch(() => null);
      void fetchAdminStatus().then(setAdminStatus).catch(() => null);
      void fetchPrivacyPosture().then(setPosture).catch(() => null);
      void fetchRightsRequests().then(setRightsReqs).catch(() => null);
      void fetchAuditLogsOfflineSafe(false).then(setAuditData).catch(() => null);
      void fetchItApiTokens().then(setApiTokens).catch(() => null);
    }
  };

  useEffect(() => {
    void loadAll();
  }, [mode, role, simulateOffline]);

  if (mode === "help") {
    return (
      <div className="space-y-6">
        <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-15 · FIRST-RUN ONBOARDING CHECKLIST, TRAINING VIDEOS &amp; QUICK-START ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">Onboarding, Training &amp; Classroom Help</h1>
          <p className="text-xs text-[#5C5952]">
            Complete the 6-step school checklist below or print the 1-page classroom quick-start guide.
          </p>
        </div>

        {statusMsg && (
          <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-950">
            {statusMsg}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-7">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-[#141413]">Head Teacher Onboarding Checklist</h2>
              <a
                href={getBackendDownloadUrl("/v1/help/quickstart.html")}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1.5 rounded-full bg-[#141413] px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                <Printer className="h-3.5 w-3.5" /> Printable 1-Page Quick-Start
              </a>
            </div>
            {(checklist?.steps ?? []).map((st: any) => (
              <Link
                key={st.id}
                to={st.link}
                className="flex items-center justify-between rounded-xl border border-stone-200 bg-[#FAF8F4] px-4 py-3 text-xs hover:border-[#141413]"
              >
                <span className="font-semibold text-[#141413]">{st.title}</span>
                <span
                  className={`rounded-full px-2.5 py-0.5 font-mono-tech text-[10px] font-bold ${
                    st.done ? "bg-emerald-100 text-emerald-900" : "bg-amber-100 text-amber-900"
                  }`}
                >
                  {st.done ? "DONE" : "OPEN"}
                </span>
              </Link>
            ))}

            <div className="pt-2">
              <div className="text-xs font-bold uppercase text-[#5C5952]">3–5 Minute Classroom Walkthrough Videos (Placeholders)</div>
              <div className="mt-2 grid gap-2 sm:grid-cols-2 text-xs">
                {manifests.slice(0, 6).map((m) => (
                  <div key={m.code} className="rounded-xl border border-stone-200 p-2.5">
                    <strong>{m.name_native} ({m.name})</strong> — 4-min L0 Tap &amp; Rubric Walkthrough (Pilot video slot)
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-5">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#0B6BCB]">
              <HelpCircle className="h-4 w-4" />
              <span>Teacher Feedback (Zero Child PII)</span>
            </div>
            <p className="text-[11px] text-[#5C5952]">
              Records app version, UI language ({uiLang}), and device type only. Never include student names or phone numbers.
            </p>
            <textarea
              rows={4}
              value={fbMsg}
              onChange={(e) => setFbMsg(e.target.value)}
              placeholder="What felt fast or confusing during today's reading period?"
              className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] p-3 text-xs"
            />
            <button
              type="button"
              onClick={async () => {
                if (!fbMsg.trim()) return;
                try {
                  await submitAppFeedback({
                    language: uiLang,
                    device_type: navigator.userAgent.includes("Android") ? "android_apk" : "desktop_or_pwa",
                    category: "pilot_feedback",
                    message: fbMsg,
                  });
                  setFbMsg("");
                  setStatusMsg("Thank you! Feedback recorded with zero child data.");
                } catch (err: any) {
                  setStatusMsg(err?.message || "Could not submit feedback");
                }
              }}
              className="w-full rounded-full bg-[#141413] py-2.5 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              Submit Classroom Feedback
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-01, SP-02, SP-13 &amp; SP-14 · HEAD TEACHER ADMINISTRATION &amp; GOVERNANCE ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">School Settings &amp; Administration</h1>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["school", "School Profile"],
              ["teachers", "Teachers"],
              ["calendar", "Calendar & Cycles"],
              ["ops", "Backups & Tokens"],
              ["privacy", "Privacy & Rights"],
            ] as const
          ).map(([id, lbl]) => (
            <button
              key={id}
              type="button"
              onClick={() => setAdminTab(id)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                adminTab === id ? "bg-[#141413] text-white" : "border border-black/10 bg-[#FAF8F4] text-[#5C5952]"
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {role !== "head_teacher" && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs font-semibold text-amber-950">
          Switch to <strong>( Headmaster )</strong> in the top bar or sign in as <code>headmaster</code> to perform administrative actions.
        </div>
      )}

      {(statusMsg || tempPwBanner) && (
        <div className="rounded-2xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-950">
          {tempPwBanner || statusMsg}
        </div>
      )}

      {adminTab === "school" && school && (
        <div className="rounded-[24px] border border-black/[0.08] bg-white p-6 shadow-xs space-y-3 max-w-2xl">
          <h2 className="text-base font-bold">School Profile &amp; Default Recognition Mode</h2>
          <input
            value={school.name || ""}
            onChange={(e) => setSchool({ ...school, name: e.target.value })}
            placeholder="School Name"
            className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3.5 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <input
              value={school.udise_code || ""}
              onChange={(e) => setSchool({ ...school, udise_code: e.target.value })}
              placeholder="UDISE+ Code"
              className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3.5 py-2 text-xs"
            />
            <input
              value={school.state_code || "NATIONAL_REFERENCE"}
              onChange={(e) => setSchool({ ...school, state_code: e.target.value })}
              placeholder="State Code"
              className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3.5 py-2 text-xs"
            />
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={async () => {
                await updateSchoolProfile({
                  name: school.name,
                  udise_code: school.udise_code,
                  state_code: school.state_code,
                  medium_langs: school.medium_langs || ["hi-IN", "en-IN"],
                  settings: { default_asr_provider: "manual" },
                });
                setStatusMsg("Updated school profile.");
                onRefresh();
              }}
              className="rounded-full bg-[#141413] px-5 py-2 text-xs font-semibold text-white"
            >
              Save School Profile
            </button>
            <button
              type="button"
              onClick={async () => {
                await reseedDemoData();
                setStatusMsg("Restored sample demo school.");
                onRefresh();
              }}
              className="rounded-full border border-black/15 px-4 py-2 text-xs font-semibold"
            >
              Load Sample Demo School
            </button>
          </div>
        </div>
      )}

      {adminTab === "teachers" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-7">
            <h2 className="flex items-center gap-2 text-base font-bold">
              <Users className="h-4 w-4 text-[#0B6BCB]" /> School Accounts ({users.length})
            </h2>
            {users.map((u) => (
              <div key={u.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-stone-200 bg-[#FAF8F4] p-3 text-xs">
                <div>
                  <strong>{u.display_name}</strong> (<code>{u.username}</code> · {u.role})
                  <div className="text-[11px] text-[#5C5952]">
                    Assigned classes: {u.assigned_class_ids?.join(", ") || "All / None"}
                  </div>
                </div>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await resetSchoolUserPassword(u.id);
                      setTempPwBanner(
                        `One-time temporary password for ${res.username}: ${res.temporary_password} (forced change on login)`
                      );
                    }}
                    className="flex items-center gap-1 rounded-full border border-black/15 bg-white px-3 py-1 font-semibold"
                  >
                    <Key className="h-3 w-3" /> Reset Password
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await patchSchoolUser(u.id, { class_ids: [classes[0]?.id].filter(Boolean) });
                      setStatusMsg(`Updated class assignment for ${u.username}`);
                      await loadAll();
                    }}
                    className="rounded-full border border-black/15 bg-white px-3 py-1 font-semibold"
                  >
                    Assign Active Class
                  </button>
                </div>
              </div>
            ))}
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const res = await createSchoolUser({
                  username: newUsername,
                  display_name: newTeacherName,
                  role: "teacher",
                  language: uiLang,
                  class_ids: assignedClassIds,
                });
                setTempPwBanner(
                  `Created teacher '${res.username}'! One-time temporary password: ${res.temporary_password}`
                );
                setNewUsername("");
                setNewTeacherName("");
                await loadAll();
              } catch (err: any) {
                setStatusMsg(err?.message || "Failed to add teacher");
              }
            }}
            className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-5"
          >
            <h2 className="text-base font-bold">Add Teacher Account</h2>
            <input
              required
              value={newTeacherName}
              onChange={(e) => setNewTeacherName(e.target.value)}
              placeholder="Teacher Full Name"
              className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
            />
            <input
              required
              value={newUsername}
              onChange={(e) => setNewUsername(e.target.value)}
              placeholder="Username (e.g. meena_c2)"
              className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
            />
            <div className="space-y-1 text-xs">
              <div className="font-semibold">Assign Classes:</div>
              {classes.map((c) => (
                <label key={c.id} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={assignedClassIds.includes(c.id)}
                    onChange={(e) =>
                      setAssignedClassIds(
                        e.target.checked
                          ? [...assignedClassIds, c.id]
                          : assignedClassIds.filter((x) => x !== c.id)
                      )
                    }
                  />
                  <span>{c.label}</span>
                </label>
              ))}
            </div>
            <button type="submit" className="w-full rounded-full bg-[#141413] py-2.5 text-xs font-semibold text-white">
              Create Teacher (Argon2id + Force Password Change)
            </button>
          </form>
        </div>
      )}

      {adminTab === "calendar" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-2 lg:col-span-7">
            <h2 className="text-base font-bold">Observation Cycles (HPC 3x/Year Cadence [S1:p250])</h2>
            {cycles.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-xl border border-stone-200 bg-[#FAF8F4] px-4 py-2.5 text-xs">
                <strong>{c.label}</strong>
                <span className="font-mono-tech">
                  {c.start_date} → {c.end_date} ({c.kind})
                </span>
              </div>
            ))}
          </div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await createCycle({
                  academic_year_id: years[0]?.id || "ay-2026-27",
                  label: cycLabel,
                  start_date: cycStart,
                  end_date: cycEnd,
                  kind: "custom",
                });
                setCycLabel("");
                setStatusMsg("Added non-overlapping observation cycle.");
                await loadAll();
              } catch (err: any) {
                setStatusMsg(err?.message || "Cycle overlap or validation error");
              }
            }}
            className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-5"
          >
            <h2 className="text-base font-bold">Add Observation Cycle</h2>
            <input
              required
              value={cycLabel}
              onChange={(e) => setCycLabel(e.target.value)}
              placeholder="Cycle Label"
              className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <input type="date" value={cycStart} onChange={(e) => setCycStart(e.target.value)} className="rounded-xl border px-3 py-2 text-xs" />
              <input type="date" value={cycEnd} onChange={(e) => setCycEnd(e.target.value)} className="rounded-xl border px-3 py-2 text-xs" />
            </div>
            <button type="submit" className="w-full rounded-full bg-[#141413] py-2.5 text-xs font-semibold text-white">
              Save Cycle
            </button>
          </form>
        </div>
      )}

      {adminTab === "ops" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 text-xs">
            <h2 className="flex items-center gap-2 text-base font-bold">
              <Database className="h-4 w-4 text-[#0B6BCB]" /> System Health, Encrypted Backups &amp; Retention
            </h2>
            {adminStatus && (
              <div className="rounded-xl bg-[#FAF8F4] p-3 font-mono-tech text-[11px] space-y-1">
                <div>Mode: {adminStatus.app_mode} · Engine: v{adminStatus.engine_version}</div>
                <div>Audio Retention: {adminStatus.audio_retention_days} days · Log Retention: {adminStatus.log_retention_days} days</div>
                <div>Audit Chain Valid: {String(adminStatus.audit_chain?.valid)} ({adminStatus.audit_chain?.checked_rows} rows)</div>
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={async () => {
                  const b = await createEncryptedBackup();
                  setLastBackupB64(b.encrypted_backup_b64);
                  setStatusMsg(`Created Fernet-encrypted backup (${b.counts.students} students, ${b.counts.assessments} observations).`);
                }}
                className="rounded-full bg-[#141413] px-4 py-2 font-semibold text-white"
              >
                Create Encrypted Backup
              </button>
              {lastBackupB64 && (
                <button
                  type="button"
                  onClick={async () => {
                    const r = await restoreEncryptedBackup(lastBackupB64);
                    setStatusMsg(`Verified restore (${r.counts.students} students).`);
                  }}
                  className="rounded-full border border-black/15 px-4 py-2 font-semibold"
                >
                  Verify Restore
                </button>
              )}
              <button
                type="button"
                onClick={async () => {
                  const r = await runRetentionJob();
                  setStatusMsg(`Retention complete: audio retained = ${r.audio_files_retained}.`);
                }}
                className="rounded-full border border-black/15 px-4 py-2 font-semibold"
              >
                Run Retention Job
              </button>
              <a
                href={getBackendDownloadUrl("/v1/admin/export-everything")}
                target="_blank"
                rel="noreferrer"
                className="rounded-full border border-black/15 px-4 py-2 font-semibold"
              >
                Export Everything (JSON)
              </a>
            </div>
          </div>

          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 text-xs">
            <h2 className="text-base font-bold">Read-Only School IT API Tokens (SP-11)</h2>
            <div className="flex gap-2">
              <input
                value={newTokenName}
                onChange={(e) => setNewTokenName(e.target.value)}
                className="flex-1 rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2"
              />
              <button
                type="button"
                onClick={async () => {
                  const res = await createItApiToken(newTokenName);
                  setShownRawToken(res.token);
                  await loadAll();
                }}
                className="rounded-full bg-[#141413] px-4 py-2 font-semibold text-white"
              >
                Generate Token
              </button>
            </div>
            {shownRawToken && (
              <div className="rounded-xl bg-amber-50 p-2.5 font-mono-tech text-[11px] break-all">
                Copy once: <strong>{shownRawToken}</strong>
              </div>
            )}
            {apiTokens.map((t) => (
              <div key={t.id} className="flex items-center justify-between rounded-xl bg-[#FAF8F4] px-3 py-2">
                <span>{t.name} ({t.revoked_at ? "Revoked" : "Active"})</span>
                {!t.revoked_at && (
                  <button
                    type="button"
                    onClick={async () => {
                      await revokeItApiToken(t.id);
                      await loadAll();
                    }}
                    className="text-rose-700 font-semibold"
                  >
                    Revoke
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {adminTab === "privacy" && (
        <div className="grid gap-6 lg:grid-cols-12 text-xs">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-6">
            <h2 className="flex items-center gap-2 text-base font-bold">
              <Shield className="h-4 w-4 text-emerald-700" /> Live Privacy Posture &amp; Guardian Rights (SP-14)
            </h2>
            <div className="rounded-xl bg-emerald-50 p-3 font-semibold text-emerald-950">
              {posture?.posture_statement || "Designed for data minimisation, legal review pending."}
            </div>
            <p className="text-[11px] text-[#5C5952]">{posture?.browser_speech_caveat}</p>

            <div className="border-t border-stone-200 pt-3 space-y-2">
              <div className="font-bold">Fulfil Parent / Guardian Rights Request</div>
              <select
                value={rrStudentId}
                onChange={(e) => setRrStudentId(e.target.value)}
                className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2"
              >
                {roster.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.display_name || s.student_ref} (Roll #{s.roll_no})
                  </option>
                ))}
              </select>
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={rrType}
                  onChange={(e) => setRrType(e.target.value as any)}
                  className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2"
                >
                  <option value="access">Access (Show Stored Record)</option>
                  <option value="correction">Correction</option>
                  <option value="deletion">Deletion (Cascade Purge)</option>
                </select>
                <input
                  value={rrGuardian}
                  onChange={(e) => setRrGuardian(e.target.value)}
                  placeholder="Guardian Name / Relation"
                  className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2"
                />
              </div>
              <button
                type="button"
                onClick={async () => {
                  if (!rrStudentId || !rrGuardian) return;
                  const res = await submitRightsRequest({
                    student_id: rrStudentId,
                    request_type: rrType,
                    requested_by_guardian: rrGuardian,
                  });
                  setRrOutput(res.result);
                  await loadAll();
                  onRefresh();
                }}
                className="w-full rounded-full bg-[#141413] py-2 font-semibold text-white"
              >
                Execute &amp; Audit-Log Rights Request
              </button>
              {rrOutput && (
                <pre className="max-h-40 overflow-auto rounded-xl bg-stone-900 p-3 font-mono-tech text-[10px] text-emerald-300">
                  {JSON.stringify(rrOutput, null, 2)}
                </pre>
              )}
              {rightsReqs.length > 0 && (
                <div className="text-[11px] text-[#5C5952]">
                  Completed requests logged: {rightsReqs.length}
                </div>
              )}
            </div>
          </div>

          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-2 lg:col-span-6">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold">Tamper-Evident Audit Log (Head Teacher)</h2>
              {auditData?.chain_integrity?.valid && (
                <span className="flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono-tech text-[10px] font-bold text-emerald-900">
                  <CheckCircle2 className="h-3 w-3" /> SHA-256 VERIFIED
                </span>
              )}
            </div>
            <div className="max-h-80 overflow-y-auto space-y-1.5">
              {(auditData?.logs ?? []).map((l: any) => (
                <div key={l.seq} className="rounded-xl bg-[#FAF8F4] px-3 py-2 font-mono-tech text-[11px]">
                  <strong>#{l.seq} {l.action}</strong> · {l.target_type}:{l.target_id} ({l.ts.slice(0, 19)})
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
