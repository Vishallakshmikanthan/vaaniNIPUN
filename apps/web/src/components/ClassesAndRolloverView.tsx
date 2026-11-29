import React, { useEffect, useState } from "react";
import type { PackManifest, UserRole } from "@vaani/contracts";
import { Archive, ArrowRightLeft, Plus, RotateCcw, Trash2, Users } from "lucide-react";
import type { ClassSummaryItem, StudentRosterItem } from "../lib/apiClient";
import {
  archiveClass,
  commitRollover,
  createAcademicYear,
  createClassOfflineSafe,
  fetchAcademicYears,
  previewRollover,
  removeDemoData,
  undoRollover,
} from "../lib/schoolApi";

interface ClassesAndRolloverViewProps {
  role: UserRole;
  classes: ClassSummaryItem[];
  activeClassId: string;
  onSelectClass: (id: string) => void;
  roster: StudentRosterItem[];
  manifests: PackManifest[];
  simulateOffline: boolean;
  onRefresh: () => void;
}

export const ClassesAndRolloverView: React.FC<ClassesAndRolloverViewProps> = ({
  role,
  classes,
  activeClassId,
  onSelectClass,
  manifests,
  simulateOffline,
  onRefresh,
}) => {
  const [grade, setGrade] = useState(3);
  const [section, setSection] = useState("A");
  const [label, setLabel] = useState("");
  const [mediumLang, setMediumLang] = useState("hi-IN");
  const [isMultigrade, setIsMultigrade] = useState(false);

  const [years, setYears] = useState<any[]>([]);
  const [targetYearId, setTargetYearId] = useState("");
  const [holdBackIds, setHoldBackIds] = useState<string[]>([]);
  const [rolloverPlan, setRolloverPlan] = useState<any | null>(null);
  const [undoToken, setUndoToken] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const isHeadTeacher = role === "head_teacher" || role === "state_admin";

  useEffect(() => {
    void fetchAcademicYears(role, simulateOffline).then((ys) => {
      setYears(ys);
      if (ys[0]?.id) setTargetYearId(ys[0].id);
    });
  }, [role, simulateOffline]);

  const handleCreateClass = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await createClassOfflineSafe(
        { grade, section, label: label || undefined, medium_lang: mediumLang, is_multigrade: isMultigrade },
        simulateOffline
      );
      setLabel("");
      setStatusMsg(`Created ${created.label || created.id}`);
      onRefresh();
    } catch (err: any) {
      setStatusMsg(err?.message || "Could not create class");
    }
  };

  const handleNewAcademicYearForRollover = async () => {
    try {
      const ay = await createAcademicYear({
        label: "2027-28",
        start_date: "2027-04-01",
        end_date: "2028-03-31",
        create_default_cycles: true,
      });
      setYears((prev) => [ay, ...prev]);
      setTargetYearId(ay.id);
      setStatusMsg(`Created academic year ${ay.label} with 3 default cycles.`);
    } catch (err: any) {
      setStatusMsg(err?.message || "Failed to create academic year");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-03 · SCHOOL CLASSROOMS, MULTIGRADE &amp; YEAR ROLLOVER ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">Classes &amp; Academic Rollover</h1>
          <p className="text-xs text-[#5C5952]">
            School-created foundational rooms (Balvatika–Class 3) plus Class 4–5 catch-up track outside NIPUN Lakshya [S4:s7].
          </p>
        </div>
        {isHeadTeacher && (
          <button
            type="button"
            onClick={async () => {
              const res = await removeDemoData();
              setStatusMsg(`Removed demo data (${res.deleted_classes} classes, ${res.deleted_students} students).`);
              onRefresh();
            }}
            className="flex items-center gap-1.5 rounded-full border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-900 hover:bg-rose-100"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Remove Demo Data</span>
          </button>
        )}
      </div>

      {statusMsg && (
        <div className="rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs font-semibold text-sky-950">
          {statusMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-7">
          <h2 className="text-sm font-bold uppercase tracking-wider text-[#5C5952]">
            Active Classrooms ({classes.length})
          </h2>
          {classes.map((c) => (
            <div
              key={c.id}
              className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4 transition ${
                c.id === activeClassId ? "border-[#141413] bg-white shadow-sm" : "border-black/10 bg-white/80"
              }`}
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-base font-bold text-[#141413]">
                    {c.label || `Class ${c.grade}-${c.section}`}
                  </span>
                  {c.is_multigrade && (
                    <span className="rounded-full bg-amber-100 px-2 py-0.5 font-mono-tech text-[10px] font-bold text-amber-950">
                      MULTIGRADE
                    </span>
                  )}
                  {c.grade >= 4 && (
                    <span className="rounded-full bg-stone-200 px-2 py-0.5 font-mono-tech text-[10px] font-bold text-stone-800">
                      CATCH-UP [S4:s7]
                    </span>
                  )}
                </div>
                <div className="mt-1 text-xs text-[#5C5952]">
                  Grade {c.grade === 0 ? "Balvatika" : c.grade} · Section {c.section} · Year {c.academic_year} ·{" "}
                  <strong>{c.student_count}</strong> students
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => onSelectClass(c.id)}
                  className="flex items-center gap-1 rounded-full bg-[#141413] px-3.5 py-1.5 text-xs font-semibold text-white"
                >
                  <Users className="h-3.5 w-3.5" />
                  <span>Select</span>
                </button>
                {isHeadTeacher && (
                  <button
                    type="button"
                    onClick={async () => {
                      await archiveClass(c.id);
                      setStatusMsg(`Archived ${c.label}`);
                      onRefresh();
                    }}
                    className="flex items-center gap-1 rounded-full border border-black/15 px-3 py-1.5 text-xs font-semibold text-[#5C5952] hover:bg-black/5"
                  >
                    <Archive className="h-3.5 w-3.5" />
                    <span>Archive</span>
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        <div className="space-y-6 lg:col-span-5">
          {isHeadTeacher ? (
            <form onSubmit={handleCreateClass} className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#FF4F1F]">
                <Plus className="h-4 w-4" />
                <span>Create New Class</span>
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <label className="text-xs font-semibold">
                  Grade
                  <select
                    value={grade}
                    onChange={(e) => setGrade(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
                  >
                    <option value={0}>Balvatika</option>
                    <option value={1}>Class 1</option>
                    <option value={2}>Class 2</option>
                    <option value={3}>Class 3</option>
                    <option value={4}>Class 4 (Catch-up)</option>
                    <option value={5}>Class 5 (Catch-up)</option>
                  </select>
                </label>
                <label className="text-xs font-semibold">
                  Section
                  <input
                    required
                    value={section}
                    onChange={(e) => setSection(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
                  />
                </label>
              </div>
              <label className="block text-xs font-semibold">
                Medium Language
                <select
                  value={mediumLang}
                  onChange={(e) => setMediumLang(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
                >
                  {manifests.map((m) => (
                    <option key={m.code} value={m.code}>
                      {m.name_native} ({m.name})
                    </option>
                  ))}
                </select>
              </label>
              <input
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="Optional custom room label"
                className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              />
              <label className="flex items-center gap-2 text-xs font-medium">
                <input
                  type="checkbox"
                  checked={isMultigrade}
                  onChange={(e) => setIsMultigrade(e.target.checked)}
                />
                <span>Multigrade room (learners of multiple grades together)</span>
              </label>
              <button
                type="submit"
                className="w-full rounded-full bg-[#141413] py-2.5 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
              >
                Create Class
              </button>
            </form>
          ) : (
            <div className="rounded-2xl border border-black/10 bg-white p-5 text-xs text-[#5C5952]">
              Switch to <strong>Headmaster</strong> role or sign in as Head Teacher to create, archive, or roll over classes.
            </div>
          )}

          {isHeadTeacher && (
            <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-xs font-bold uppercase text-[#0B6BCB]">
                  <ArrowRightLeft className="h-4 w-4" />
                  <span>Academic Year Rollover Wizard</span>
                </span>
                <button
                  type="button"
                  onClick={handleNewAcademicYearForRollover}
                  className="text-[11px] font-semibold text-[#0B6BCB] underline"
                >
                  + Open 2027-28
                </button>
              </div>
              <select
                value={targetYearId}
                onChange={(e) => setTargetYearId(e.target.value)}
                className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs font-semibold"
              >
                {years.map((y) => (
                  <option key={y.id} value={y.id}>
                    Target Year: {y.label} ({y.status})
                  </option>
                ))}
              </select>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={async () => {
                    if (!targetYearId) return;
                    const plan = await previewRollover(targetYearId, holdBackIds);
                    setRolloverPlan(plan);
                  }}
                  className="flex-1 rounded-full border border-black/15 py-2 text-xs font-semibold"
                >
                  Preview Promotion
                </button>
                {rolloverPlan && (
                  <button
                    type="button"
                    onClick={async () => {
                      const committed = await commitRollover(targetYearId, holdBackIds);
                      setUndoToken(committed.undo_token);
                      setRolloverPlan(null);
                      setStatusMsg("Rollover committed! 24-hour undo token active.");
                      onRefresh();
                    }}
                    className="flex-1 rounded-full bg-[#141413] py-2 text-xs font-semibold text-white"
                  >
                    Commit Rollover
                  </button>
                )}
              </div>

              {rolloverPlan && (
                <div className="max-h-56 overflow-y-auto rounded-xl border border-stone-200 bg-[#FAF8F4] p-3 text-xs space-y-2">
                  <div className="font-bold">
                    Preview: {rolloverPlan.summary.students_promoted} promoted ·{" "}
                    {rolloverPlan.summary.students_entering_catch_up_track} to Catch-Up Track
                  </div>
                  {rolloverPlan.students.slice(0, 15).map((st: any) => (
                    <label key={st.student_id} className="flex items-center justify-between border-t border-stone-200 pt-1">
                      <span>
                        {st.display_name || st.student_ref}: G{st.from_grade} → G{st.to_grade}
                      </span>
                      <input
                        type="checkbox"
                        checked={holdBackIds.includes(st.student_id)}
                        onChange={(e) => {
                          const next = e.target.checked
                            ? [...holdBackIds, st.student_id]
                            : holdBackIds.filter((x) => x !== st.student_id);
                          setHoldBackIds(next);
                        }}
                        title="Hold back in current grade"
                      />
                    </label>
                  ))}
                </div>
              )}

              {undoToken && (
                <button
                  type="button"
                  onClick={async () => {
                    await undoRollover(undoToken);
                    setUndoToken(null);
                    setStatusMsg("Rollover cleanly undone within 24h window.");
                    onRefresh();
                  }}
                  className="flex w-full items-center justify-center gap-1.5 rounded-full border border-amber-400 bg-amber-50 py-2 text-xs font-semibold text-amber-950"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Undo Rollover (24h Token)</span>
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
