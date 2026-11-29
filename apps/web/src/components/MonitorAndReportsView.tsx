import React, { useEffect, useState } from "react";
import type { UserRole } from "@vaani/contracts";
import { Download, ExternalLink, FileSpreadsheet, Printer, Send, ShieldAlert } from "lucide-react";
// (Send icon used for guardian report generation)
import { downloadClassCsvOfflineSafe, type ClassSummaryItem, type StudentRosterItem } from "../lib/apiClient";
import {
  fetchCycles,
  fetchGuardianReports,
  fetchMonitorClass,
  fetchMonitorSchool,
  fetchMonitorSupportList,
  generateGuardianReports,
  getBackendDownloadUrl,
  shareGuardianReport,
  withdrawStudentConsent,
} from "../lib/schoolApi";

interface MonitorAndReportsViewProps {
  initialTab: "monitor" | "reports";
  role: UserRole;
  classes: ClassSummaryItem[];
  activeClassId: string;
  onSelectClass: (id: string) => void;
  roster: StudentRosterItem[];
  simulateOffline: boolean;
  onObserveStudent: (stu: StudentRosterItem) => void;
  onRefresh: () => void;
}

export const MonitorAndReportsView: React.FC<MonitorAndReportsViewProps> = ({
  initialTab,
  role,
  classes,
  activeClassId,
  onSelectClass,
  roster,
  simulateOffline,
  onObserveStudent,
  onRefresh,
}) => {
  const [tab, setTab] = useState<"monitor" | "reports">(initialTab);
  const [cycles, setCycles] = useState<any[]>([]);
  const [selectedCycle, setSelectedCycle] = useState<string>("");
  const [classMon, setClassMon] = useState<any | null>(null);
  const [schoolMon, setSchoolMon] = useState<any | null>(null);
  const [supportList, setSupportList] = useState<any | null>(null);
  const [supportDeniedMsg, setSupportDeniedMsg] = useState<string | null>(null);
  const [guardianReports, setGuardianReports] = useState<any[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    void fetchCycles(role, simulateOffline).then((cs) => {
      setCycles(cs);
      const curr = cs.find((c: any) => c.is_current) ?? cs[0];
      if (curr && !selectedCycle) setSelectedCycle(curr.id);
    });
  }, [role, simulateOffline]);

  useEffect(() => {
    if (simulateOffline) return;
    void fetchMonitorClass(activeClassId, selectedCycle || undefined, role)
      .then(setClassMon)
      .catch(() => setClassMon(null));
    if (role === "head_teacher") {
      void fetchMonitorSchool(selectedCycle || undefined)
        .then(setSchoolMon)
        .catch(() => setSchoolMon(null));
    }
    void fetchMonitorSupportList(activeClassId, role)
      .then((res) => {
        setSupportList(res);
        setSupportDeniedMsg(null);
      })
      .catch((err) => {
        setSupportList(null);
        setSupportDeniedMsg(err?.message || "Named support list restricted to the class's own teacher.");
      });
    void fetchGuardianReports(activeClassId, selectedCycle || undefined, role)
      .then(setGuardianReports)
      .catch(() => setGuardianReports([]));
  }, [activeClassId, selectedCycle, role, simulateOffline]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-09, SP-10 &amp; SP-11 · CLASSROOM MONITORING, PARENT REPORTS &amp; EXPORTS ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">
            {tab === "monitor" ? "Classroom & School Progress" : "Parent Reports & Interoperable Exports"}
          </h1>
          <p className="text-xs text-[#5C5952]">
            No child ranking, no teacher scorecards, no guardian phone storage [S1:p136–137].
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-full border border-black/10 bg-[#FAF8F4] p-1">
            <button
              type="button"
              onClick={() => setTab("monitor")}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                tab === "monitor" ? "bg-[#141413] text-white" : "text-[#5C5952]"
              }`}
            >
              Monitor
            </button>
            <button
              type="button"
              onClick={() => setTab("reports")}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                tab === "reports" ? "bg-[#141413] text-white" : "text-[#5C5952]"
              }`}
            >
              Parent Reports &amp; Exports
            </button>
          </div>

          <select
            aria-label="Filter by Observation Cycle"
            value={selectedCycle}
            onChange={(e) => setSelectedCycle(e.target.value)}
            className="rounded-full border border-black/15 bg-[#FAF8F4] px-3 py-1.5 text-xs font-semibold"
          >
            <option value="">All Cycles</option>
            {cycles.map((c) => (
              <option key={c.id} value={c.id}>
                {c.label}
              </option>
            ))}
          </select>

          <select
            aria-label="Select Monitored Class"
            value={activeClassId}
            onChange={(e) => onSelectClass(e.target.value)}
            className="rounded-full border border-black/15 bg-[#FAF8F4] px-3 py-1.5 text-xs font-semibold"
          >
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.label || `Class ${c.grade}-${c.section}`}
              </option>
            ))}
          </select>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-950">
          {statusMsg}
        </div>
      )}

      {tab === "monitor" && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-xs text-amber-950">
            {classMon?.support_context_note ||
              "Context from NIPUN Bharat Guidelines [S1:p137]: around 5–15% of children may need additional reading support and teacher-planned intervention. Shown as pedagogical context — never a quota."}
          </div>

          {classMon && (
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-4 lg:col-span-7">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-[#141413]">
                    {classMon.class_label} — Cycle Coverage &amp; SBA Continuum
                  </h2>
                  <span className="font-mono-tech text-xs font-bold text-emerald-800">
                    {classMon.observed_students}/{classMon.total_students} Observed
                  </span>
                </div>

                {/* Accessible SBA Level Bar + Text Table */}
                <div className="grid grid-cols-4 gap-2 text-center text-xs">
                  {(["level_1", "level_2", "level_3", "level_4"] as const).map((lv, idx) => (
                    <div key={lv} className="rounded-xl bg-[#FAF8F4] p-3 border border-stone-200">
                      <div className="font-mono-tech text-[10px] uppercase text-[#5C5952]">Level {idx + 1}</div>
                      <div className="mt-1 text-xl font-bold text-[#141413]">{classMon.sba_distribution?.[lv] ?? 0}</div>
                    </div>
                  ))}
                </div>

                <div className="space-y-2">
                  <div className="text-xs font-bold uppercase text-[#5C5952]">
                    4-Dimension Rubric Distribution (No Child Names)
                  </div>
                  <table className="w-full border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-stone-200 text-left text-[11px] text-[#5C5952]">
                        <th className="py-1.5">Dimension</th>
                        <th className="py-1.5">L1</th>
                        <th className="py-1.5">L2</th>
                        <th className="py-1.5">L3</th>
                        <th className="py-1.5">L4</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(classMon.rubric_dimension_distribution ?? {}).map(([dim, counts]: [string, any]) => (
                        <tr key={dim} className="border-b border-stone-100">
                          <td className="py-1.5 font-semibold capitalize">{dim}</td>
                          <td className="py-1.5">{counts["1"] ?? 0}</td>
                          <td className="py-1.5">{counts["2"] ?? 0}</td>
                          <td className="py-1.5 font-bold text-emerald-800">{counts["3"] ?? 0}</td>
                          <td className="py-1.5 font-bold text-sky-800">{counts["4"] ?? 0}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="space-y-1.5">
                  <div className="text-xs font-bold uppercase text-[#5C5952]">Trend Across Cycles</div>
                  {classMon.cycle_trends?.map((ct: any) => (
                    <div key={ct.cycle_id} className="flex items-center justify-between rounded-xl bg-[#FAF8F4] px-3 py-2 text-xs">
                      <span className="font-semibold">{ct.label}</span>
                      <span>
                        Observed: <strong>{ct.observed_count}</strong> · Level III/IV:{" "}
                        <strong className="text-emerald-800">{ct.level_3_or_4_count}</strong> · Support:{" "}
                        <strong>{ct.support_needed_count}</strong>
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Right: Teacher-Only Support List OR Privacy Notice */}
              <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3 lg:col-span-5">
                <h2 className="text-base font-bold text-[#141413]">
                  Children Who May Need Support (Teacher-Only)
                </h2>
                {supportDeniedMsg ? (
                  <div className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{supportDeniedMsg}</span>
                  </div>
                ) : supportList?.students?.length ? (
                  <div className="space-y-2">
                    {supportList.students.map((st: any) => {
                      const fullStu = roster.find((r) => r.id === st.student_id);
                      return (
                        <div key={st.student_id} className="flex items-center justify-between rounded-xl border border-stone-200 bg-[#FAF8F4] p-3 text-xs">
                          <div>
                            <strong>{st.display_name || st.student_ref}</strong> (Roll #{st.roll_no})
                            <div className="text-[11px] text-[#5C5952]">
                              {st.sba_level?.toUpperCase()} {st.active_support_plan_focus ? `· Plan: ${st.active_support_plan_focus}` : ""}
                            </div>
                          </div>
                          {fullStu && (
                            <button
                              type="button"
                              onClick={() => onObserveStudent(fullStu)}
                              className="rounded-full bg-[#141413] px-3 py-1 font-semibold text-white"
                            >
                              Observe
                            </button>
                          )}
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-xs text-[#5C5952]">No learners currently flagged at Level I/II in this class.</p>
                )}
              </div>
            </div>
          )}

          {/* Head Teacher School-Wide Summary (No Named Lists Across Classes!) */}
          {role === "head_teacher" && schoolMon && (
            <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-[#141413]">
                  Head Teacher School-Wide Class Summary ({schoolMon.cycle_label})
                </h2>
                <span className="rounded-full bg-emerald-50 px-3 py-1 font-mono-tech text-[10px] font-bold text-emerald-900">
                  ZERO CHILD NAMES EXPOSED ACROSS CLASSES
                </span>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                {schoolMon.classes?.map((c: any) => (
                  <div key={c.class_id} className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4 text-xs space-y-1.5">
                    <div className="text-sm font-bold text-[#141413]">{c.label}</div>
                    <div>
                      Coverage: <strong>{c.observed_students}/{c.total_students}</strong> ({c.coverage_pct}%)
                    </div>
                    <div className="font-mono-tech text-[11px] text-[#5C5952]">
                      L1: {c.sba_distribution.level_1} · L2: {c.sba_distribution.level_2} · L3:{" "}
                      {c.sba_distribution.level_3} · L4: {c.sba_distribution.level_4}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "reports" && (
        <div className="space-y-6">
          {/* Export Toolbar (SP-11) */}
          <div className="flex flex-wrap items-center gap-2.5 rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs">
            <button
              type="button"
              onClick={() => void downloadClassCsvOfflineSafe(activeClassId, "vaaninipun_observation_v1", simulateOffline)}
              className="flex items-center gap-1.5 rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              <FileSpreadsheet className="h-4 w-4" />
              <span>Export reading_observation.v1 CSV</span>
            </button>
            <a
              href={getBackendDownloadUrl(`/v1/classes/${activeClassId}/export/hpc-draft.csv`)}
              className="flex items-center gap-1.5 rounded-full border border-black/15 bg-[#FAF8F4] px-4 py-2 text-xs font-semibold text-[#141413]"
            >
              <Download className="h-4 w-4 text-[#0B6BCB]" />
              <span>HPC-Ready Draft CSV (Draft Mapping)</span>
            </a>
            <a
              href={getBackendDownloadUrl(`/v1/classes/${activeClassId}/reports/bulk.pdf`)}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1.5 rounded-full border border-black/15 bg-[#FAF8F4] px-4 py-2 text-xs font-semibold text-[#141413]"
            >
              <Printer className="h-4 w-4" />
              <span>Bulk Class Observation Reports</span>
            </a>
            <button
              type="button"
              onClick={async () => {
                const res = await generateGuardianReports(activeClassId, selectedCycle || undefined, role);
                setGuardianReports(res.reports ?? []);
                setStatusMsg(`Generated ${res.generated_count} one-page family reports in home languages (0 phone numbers stored).`);
              }}
              className="flex items-center gap-1.5 rounded-full bg-emerald-700 px-4 py-2 text-xs font-semibold text-white"
            >
              <Send className="h-3.5 w-3.5" />
              <span>Generate Cycle Parent Reports</span>
            </button>
          </div>

          {/* Guardian Reports List (SP-10) */}
          <div className="grid gap-4 sm:grid-cols-2">
            {guardianReports.map((gr) => (
              <div key={gr.id} className="rounded-2xl border border-black/10 bg-white p-5 shadow-2xs space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <strong className="text-sm text-[#141413]">{gr.student_label}</strong>
                  <span className="rounded-full bg-stone-100 px-2.5 py-0.5 font-mono-tech text-[10px]">
                    {gr.language_native} ({gr.language})
                  </span>
                </div>
                <div>
                  <strong>Read:</strong> &ldquo;{gr.what_child_read}&rdquo;
                </div>
                <div className="text-emerald-900 font-semibold">{gr.level_plain_words}</div>
                <p className="text-[11px] text-[#5C5952]">{gr.practice_suggestion}</p>
                <div className="flex flex-wrap gap-2 pt-2">
                  <a
                    href={getBackendDownloadUrl(`/v1/guardian-reports/${gr.id}.pdf`)}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-full border border-black/15 px-3 py-1 font-semibold"
                  >
                    Print / PDF Slip
                  </a>
                  <a
                    href={gr.whatsapp_share_url}
                    target="_blank"
                    rel="noreferrer"
                    onClick={() => void shareGuardianReport(gr.id, "whatsapp_link", role)}
                    className="flex items-center gap-1 rounded-full bg-emerald-700 px-3 py-1 font-semibold text-white"
                  >
                    <ExternalLink className="h-3 w-3" /> Share on Teacher Phone (wa.me)
                  </a>
                  <button
                    type="button"
                    onClick={async () => {
                      await withdrawStudentConsent(gr.student_id, false, role);
                      setStatusMsg(`Withdrew consent for ${gr.student_label}; removed from future guardian reports.`);
                      setGuardianReports((prev) => prev.filter((x) => x.id !== gr.id));
                      onRefresh();
                    }}
                    className="rounded-full border border-rose-300 px-3 py-1 font-semibold text-rose-800"
                  >
                    Withdraw Consent
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
