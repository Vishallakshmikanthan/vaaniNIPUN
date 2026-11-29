import React, { useState } from "react";
import type { PackManifest, UserRole } from "@vaani/contracts";
import { Check, FileUp, Plus, Sparkles, UserPlus, X } from "lucide-react";
import type { ClassSummaryItem, StudentRosterItem } from "../lib/apiClient";
import {
  addAnecdotalNoteOfflineSafe,
  commitOneRosterImport,
  commitRosterImport,
  createStudentOfflineSafe,
  createSupportPlanOfflineSafe,
  decideRecommendationOfflineSafe,
  fetchStudentProfile,
  previewOneRosterImport,
  previewRosterImport,
  transferStudent,
} from "../lib/schoolApi";

interface StudentsAndImportViewProps {
  role: UserRole;
  classes: ClassSummaryItem[];
  activeClassId: string;
  onSelectClass: (id: string) => void;
  roster: StudentRosterItem[];
  manifests: PackManifest[];
  simulateOffline: boolean;
  onRefresh: () => void;
  onObserveStudent: (stu: StudentRosterItem) => void;
}

export const StudentsAndImportView: React.FC<StudentsAndImportViewProps> = ({
  role,
  classes,
  activeClassId,
  onSelectClass,
  roster,
  manifests,
  simulateOffline,
  onRefresh,
  onObserveStudent,
}) => {
  const activeCls = classes.find((c) => c.id === activeClassId) ?? classes[0];
  const [rollNo, setRollNo] = useState((roster.at(-1)?.roll_no ?? 0) + 1);
  const [displayName, setDisplayName] = useState("");
  const [grade, setGrade] = useState(activeCls?.grade ?? 3);
  const [homeLang, setHomeLang] = useState("hi-IN");
  const [pen, setPen] = useState("");
  const [supportNote, setSupportNote] = useState("");

  const [previewJob, setPreviewJob] = useState<any | null>(null);
  const [dupAction, setDupAction] = useState<"skip" | "merge">("skip");
  const [oneRosterPreview, setOneRosterPreview] = useState<any | null>(null);

  const [profile, setProfile] = useState<any | null>(null);
  const [planFocus, setPlanFocus] = useState("Decoding conjunct aksharas & smooth phrase grouping");
  const [planDate, setPlanDate] = useState("2026-12-20");
  const [noteText, setNoteText] = useState("");
  const [guardianTransferReq, setGuardianTransferReq] = useState(false);
  const [transferResult, setTransferResult] = useState<any | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const openProfile = async (stuId: string) => {
    const p = await fetchStudentProfile(stuId, role, simulateOffline);
    setProfile(p);
    setTransferResult(null);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-04 &amp; SP-06 · STUDENTS, SPREADSHEET IMPORT, READING LADDER &amp; SUPPORT PLANS ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">Students &amp; Roster Onboarding</h1>
          <p className="text-xs text-[#5C5952]">
            Zero Aadhaar, zero exact birth date, zero guardian phone numbers. Optional UDISE+ PEN encrypted at rest [W4, W5].
          </p>
        </div>
        <select
          aria-label="Select Class for Students"
          value={activeClassId}
          onChange={(e) => onSelectClass(e.target.value)}
          className="rounded-full border border-black/15 bg-[#FAF8F4] px-4 py-2 text-xs font-semibold"
        >
          {classes.map((c) => (
            <option key={c.id} value={c.id}>
              {c.label || `Class ${c.grade}-${c.section}`} ({c.student_count})
            </option>
          ))}
        </select>
      </div>

      {banner && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-950">
          {banner}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Roster Table + Student Profile Drawer */}
        <div className="space-y-4 lg:col-span-7">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs">
            <h2 className="text-sm font-bold text-[#141413]">Class Roster ({roster.length} active)</h2>
            <div className="mt-3 divide-y divide-stone-100">
              {roster.map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                  <div>
                    <span className="font-mono-tech font-bold text-[#5C5952]">#{s.roll_no}</span>{" "}
                    <strong className="text-sm text-[#141413]">{s.display_name || s.student_ref}</strong>{" "}
                    <span className="text-[#5C5952]">
                      (G{s.grade} · {s.preferred_lang})
                    </span>
                    {s.latest_sba_level && (
                      <span className="ml-2 rounded-full bg-stone-100 px-2 py-0.5 font-mono-tech text-[10px] font-semibold">
                        {s.latest_sba_level.toUpperCase()}
                      </span>
                    )}
                  </div>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => void openProfile(s.id)}
                      className="rounded-full border border-black/15 px-3 py-1 font-semibold text-[#141413] hover:bg-black/5"
                    >
                      Ladder &amp; Profile
                    </button>
                    <button
                      type="button"
                      onClick={() => onObserveStudent(s)}
                      className="rounded-full bg-[#141413] px-3 py-1 font-semibold text-white hover:bg-[#FF4F1F]"
                    >
                      Observe
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {profile?.student && (
            <div className="rounded-[24px] border-2 border-[#141413] bg-white p-5 shadow-md space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-mono-tech text-[10px] font-bold uppercase text-[#0B6BCB]">
                    STUDENT PROFILE &amp; READING LADDER [S1:pp199–201]
                  </div>
                  <h3 className="font-editorial text-2xl text-[#141413]">
                    {profile.student.display_name} ({profile.student.student_ref})
                  </h3>
                  <div className="text-xs text-[#5C5952]">
                    Current Stage &amp; Tier: <strong>{profile.level?.level_id}</strong> (Tier {profile.level?.tier}) · PEN:{" "}
                    {profile.student.pen_masked || "Not linked"}
                  </div>
                </div>
                <button type="button" onClick={() => setProfile(null)} className="rounded-full p-1 hover:bg-black/5">
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* SP-06 Recommendations with Evidence & 1-Tap Accept / Not Now */}
              {profile.recommendations?.filter((r: any) => r.status === "pending").map((rec: any) => (
                <div key={rec.id} className="rounded-2xl border border-amber-300 bg-amber-50/80 p-3.5 text-xs space-y-2">
                  <div className="flex items-center gap-1.5 font-bold text-amber-950">
                    <Sparkles className="h-4 w-4 text-[#FF4F1F]" />
                    <span>Teacher-Decided Suggestion (Design Assumption)</span>
                  </div>
                  <p className="text-amber-950">{rec.reason}</p>
                  <div className="font-mono-tech text-[10px] text-amber-900">
                    Evidence IDs: {rec.evidence?.map((e: any) => `${e.assessment_id} (${e.sba_level})`).join(", ")}
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={async () => {
                        await decideRecommendationOfflineSafe(rec.id, "accept", "Teacher confirmed", role, simulateOffline);
                        setBanner("Accepted recommendation (audit-logged).");
                        await openProfile(profile.student.id);
                      }}
                      className="flex items-center gap-1 rounded-full bg-emerald-700 px-3.5 py-1.5 font-semibold text-white"
                    >
                      <Check className="h-3.5 w-3.5" /> Accept
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await decideRecommendationOfflineSafe(rec.id, "decline", "Not now", role, simulateOffline);
                        setBanner("Declined recommendation in one tap (audit-logged).");
                        await openProfile(profile.student.id);
                      }}
                      className="rounded-full border border-black/15 bg-white px-3.5 py-1.5 font-semibold text-[#141413]"
                    >
                      Not now
                    </button>
                  </div>
                </div>
              ))}

              {/* Support Plan Editor (SP-06) */}
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-3.5 space-y-2 text-xs">
                <div className="font-bold text-[#141413]">Classroom Support Plan (Non-Diagnostic [S1:p137])</div>
                {profile.support_plans?.map((sp: any) => (
                  <div key={sp.id} className="rounded-xl bg-white p-2.5 border border-stone-200">
                    <strong>Focus:</strong> {sp.focus} · <strong>Review:</strong> {sp.review_date} ({sp.status})
                  </div>
                ))}
                <div className="grid gap-2 sm:grid-cols-3">
                  <input
                    value={planFocus}
                    onChange={(e) => setPlanFocus(e.target.value)}
                    placeholder="Focus skill"
                    className="sm:col-span-2 rounded-xl border border-black/15 bg-white px-3 py-1.5"
                  />
                  <input
                    type="date"
                    value={planDate}
                    onChange={(e) => setPlanDate(e.target.value)}
                    className="rounded-xl border border-black/15 bg-white px-2.5 py-1.5"
                  />
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await createSupportPlanOfflineSafe(
                      {
                        student_id: profile.student.id,
                        focus: planFocus,
                        activities: [
                          "5-min Akshara Clapping Blend",
                          "Joyful Peer-Buddy Partner Reading [S1:p137]",
                        ],
                        review_date: planDate,
                      },
                      role,
                      simulateOffline
                    );
                    setBanner("Saved classroom support plan.");
                    await openProfile(profile.student.id);
                  }}
                  className="rounded-full bg-[#141413] px-3.5 py-1.5 font-semibold text-white"
                >
                  + Save Support Plan
                </button>
              </div>

              {/* Anecdotal Note + Guardian Transfer */}
              <div className="flex gap-2 text-xs">
                <input
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="Add anecdotal reading note [S1:p24]…"
                  className="flex-1 rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-1.5"
                />
                <button
                  type="button"
                  onClick={async () => {
                    if (!noteText.trim()) return;
                    await addAnecdotalNoteOfflineSafe(profile.student.id, noteText, "reading_habit", role, simulateOffline);
                    setNoteText("");
                    setBanner("Anecdotal note saved.");
                    await openProfile(profile.student.id);
                  }}
                  className="rounded-full border border-black/15 px-3.5 py-1.5 font-semibold"
                >
                  Add Note
                </button>
              </div>

              {role === "head_teacher" && (
                <div className="border-t border-stone-200 pt-3 text-xs space-y-2">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={guardianTransferReq}
                      onChange={(e) => setGuardianTransferReq(e.target.checked)}
                    />
                    <span>Guardian requested portable transfer record (JSON + Printable HTML)</span>
                  </label>
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await transferStudent(profile.student.id, {
                        guardian_request_recorded: guardianTransferReq,
                        guardian_name_or_relation: "Parent / Guardian",
                      });
                      setTransferResult(res);
                      onRefresh();
                    }}
                    className="rounded-full border border-amber-400 bg-amber-50 px-3.5 py-1.5 font-semibold text-amber-950"
                  >
                    Record School Transfer
                  </button>
                  {transferResult && (
                    <div className="rounded-xl bg-stone-100 p-2 font-mono-tech text-[11px]">
                      Status: {transferResult.status} · Portable package:{" "}
                      {transferResult.portable_export ? "Generated for guardian" : "Withheld (no guardian request ticked)"}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right: Add Student + CSV/XLSX Preview Import Wizard + OneRoster */}
        <div className="space-y-5 lg:col-span-5">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await createStudentOfflineSafe(
                  {
                    class_id: activeClassId,
                    roll_no: rollNo,
                    display_name: displayName,
                    grade,
                    home_lang: homeLang,
                    pen: pen || undefined,
                    support_note: supportNote || undefined,
                  },
                  role,
                  simulateOffline
                );
                setDisplayName("");
                setPen("");
                setSupportNote("");
                setRollNo((r) => r + 1);
                setBanner("Student added (offline-safe).");
                onRefresh();
              } catch (err: any) {
                setBanner(err?.message || "Could not add student");
              }
            }}
            className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3"
          >
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#FF4F1F]">
              <UserPlus className="h-4 w-4" />
              <span>Add Single Student</span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <input
                type="number"
                required
                min={1}
                value={rollNo}
                onChange={(e) => setRollNo(Number(e.target.value) || 1)}
                placeholder="Roll #"
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              />
              <input
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Name or Pseudonym"
                className="col-span-2 rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={grade}
                onChange={(e) => setGrade(Number(e.target.value))}
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              >
                {[0, 1, 2, 3, 4, 5].map((g) => (
                  <option key={g} value={g}>
                    {g === 0 ? "Balvatika" : `Class ${g}`}
                  </option>
                ))}
              </select>
              <select
                value={homeLang}
                onChange={(e) => setHomeLang(e.target.value)}
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              >
                {manifests.map((m) => (
                  <option key={m.code} value={m.code}>
                    {m.name_native} ({m.code})
                  </option>
                ))}
              </select>
            </div>
            <input
              value={pen}
              onChange={(e) => setPen(e.target.value)}
              placeholder="Optional UDISE+ PEN (encrypted at rest; never mandatory)"
              className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
            />
            <button
              type="submit"
              className="flex w-full items-center justify-center gap-1.5 rounded-full bg-[#141413] py-2.5 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              <Plus className="h-3.5 w-3.5" /> Add Student
            </button>
          </form>

          {/* Spreadsheet Import Wizard (CSV / XLSX) */}
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#0B6BCB]">
              <FileUp className="h-4 w-4" />
              <span>Roster Spreadsheet Wizard (.csv / .xlsx)</span>
            </div>
            <p className="text-[11px] text-[#5C5952]">
              Columns: <code>roll_no, name_or_pseudonym, grade, section, home_lang, pen</code>. Rejects Aadhaar, DOB &amp; phone columns.
            </p>
            <input
              type="file"
              aria-label="Upload Roster CSV or XLSX"
              accept=".csv,.xlsx"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                try {
                  const res = await previewRosterImport(activeClassId, file, role);
                  setPreviewJob(res);
                } catch (err: any) {
                  setBanner(err?.message || "Roster preview error");
                } finally {
                  e.target.value = "";
                }
              }}
              className="w-full text-xs"
            />

            {previewJob && (
              <div className="rounded-xl border border-stone-200 bg-[#FAF8F4] p-3 text-xs space-y-2">
                <div className="font-bold">
                  Preview: {previewJob.summary.valid_count} valid ·{" "}
                  <span className="text-rose-700">{previewJob.summary.error_count} errors</span> ·{" "}
                  {previewJob.summary.duplicate_count} duplicates
                </div>
                {previewJob.errors?.map((er: any) => (
                  <div key={er.row_number} className="rounded bg-rose-50 px-2 py-1 text-[11px] text-rose-900">
                    Row {er.row_number}: {er.errors.join("; ")}
                  </div>
                ))}
                {previewJob.duplicates?.length > 0 && (
                  <div className="flex items-center gap-2">
                    <span>Duplicates:</span>
                    <select
                      value={dupAction}
                      onChange={(e) => setDupAction(e.target.value as "skip" | "merge")}
                      className="rounded border px-2 py-1 text-xs"
                    >
                      <option value="skip">Skip existing</option>
                      <option value="merge">Merge / update existing</option>
                    </select>
                  </div>
                )}
                {previewJob.summary.valid_count > 0 && (
                  <button
                    type="button"
                    onClick={async () => {
                      const committed = await commitRosterImport(previewJob.import_job_id, activeClassId, dupAction, role);
                      setPreviewJob(null);
                      setBanner(`Imported ${committed.summary.created_count} new, merged ${committed.summary.merged_count} students.`);
                      onRefresh();
                    }}
                    className="w-full rounded-full bg-emerald-700 py-2 font-semibold text-white"
                  >
                    Commit {previewJob.summary.valid_count} Valid Rows
                  </button>
                )}
              </div>
            )}
          </div>

          {/* OneRoster v1.1.1 CSV Import (SP-11) */}
          {role === "head_teacher" && (
            <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-2">
              <div className="text-xs font-bold uppercase text-[#5C5952]">
                1EdTech OneRoster v1.1.1 CSV Import [W6]
              </div>
              <input
                type="file"
                multiple
                accept=".csv,.zip"
                onChange={async (e) => {
                  const files = Array.from(e.target.files ?? []);
                  if (!files.length) return;
                  try {
                    const prev = await previewOneRosterImport(files);
                    setOneRosterPreview(prev);
                  } catch (err: any) {
                    setBanner(err?.message || "OneRoster validation error");
                  }
                }}
                className="w-full text-xs"
              />
              {oneRosterPreview && (
                <div className="rounded-xl bg-[#FAF8F4] p-3 text-xs space-y-2">
                  <div>Tables parsed: {JSON.stringify(oneRosterPreview.counts)}</div>
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await commitOneRosterImport(oneRosterPreview.import_job_id);
                      setOneRosterPreview(null);
                      setBanner(`OneRoster imported: ${JSON.stringify(res.summary)}`);
                      onRefresh();
                    }}
                    className="w-full rounded-full bg-[#141413] py-2 font-semibold text-white"
                  >
                    Commit OneRoster Bundle
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
