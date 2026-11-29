import React, { useEffect, useState } from "react";
import type { PackManifest, UserRole } from "@vaani/contracts";
import {
  BarChart3,
  BookOpenCheck,
  Download,
  Flame,
  Lock,
  Plus,
  ShieldAlert,
  Shuffle,
  TrendingUp,
  UserPlus,
} from "lucide-react";
import {
  fetchMentorSpotCheck,
  type ClassSummaryItem,
  type StudentRosterItem,
} from "../lib/apiClient";

interface RosterAndAnalyticsViewProps {
  role: UserRole;
  classes: ClassSummaryItem[];
  activeClassId: string;
  onSelectClass: (id: string) => void;
  roster: StudentRosterItem[];
  manifests: PackManifest[];
  simulateOffline: boolean;
  spotCheckMode?: boolean;
  onRefreshRoster: () => void;
  onStartStudent: (stu: StudentRosterItem) => void;
}

export const RosterAndAnalyticsView: React.FC<RosterAndAnalyticsViewProps> = ({
  role,
  classes,
  activeClassId,
  onSelectClass,
  roster,
  manifests,
  simulateOffline,
  spotCheckMode = false,
  onRefreshRoster,
  onStartStudent,
}) => {
  const [classAnalytics, setClassAnalytics] = useState<any>(null);
  const [blockAggregate, setBlockAggregate] = useState<any>(null);
  const [exportTemplate, setExportTemplate] = useState("vaaninipun_observation_v1");
  const [newName, setNewName] = useState("");
  const [newGrade, setNewGrade] = useState<number>(3);
  const [newLang, setNewLang] = useState("hi-IN");
  const [importing, setImporting] = useState(false);
  const [spotSample, setSpotSample] = useState<{
    protocol_note: string;
    selected: StudentRosterItem[];
  } | null>(null);

  const isAggregateOnlyRole = role === "crp_brp" || role === "diet_analyst";

  useEffect(() => {
    if (simulateOffline) return;
    if (isAggregateOnlyRole) {
      fetch("/v1/analytics/aggregate?org_id=blk-01", {
        headers: { "X-Vaani-Role": role },
      })
        .then((r) => r.json())
        .then(setBlockAggregate)
        .catch(() => null);
    } else {
      fetch(`/v1/analytics/class/${activeClassId}`, {
        headers: { "X-Vaani-Role": role },
      })
        .then((r) => r.json())
        .then(setClassAnalytics)
        .catch(() => null);

      fetch("/v1/analytics/aggregate?org_id=blk-01", {
        headers: { "X-Vaani-Role": role },
      })
        .then((r) => r.json())
        .then(setBlockAggregate)
        .catch(() => null);
    }
  }, [role, activeClassId, simulateOffline, roster.length]);

  const handleAddStudent = async () => {
    setImporting(true);
    try {
      const nextRoll = roster.reduce((max, s) => Math.max(max, s.roll_no), 0) + 1;
      await fetch(`/v1/classes/${activeClassId}/roster/import`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Vaani-Role": role },
        body: JSON.stringify({
          students: [
            {
              roll_no: nextRoll,
              grade: newGrade,
              display_name: newName.trim() || `Student Roll ${nextRoll}`,
              preferred_lang: newLang,
            },
          ],
        }),
      });
      setNewName("");
      onRefreshRoster();
    } finally {
      setImporting(false);
    }
  };

  const handleBatchGenerateRolls = async () => {
    setImporting(true);
    try {
      const startRoll = roster.reduce((max, s) => Math.max(max, s.roll_no), 0) + 1;
      const batch = Array.from({ length: 5 }, (_, i) => ({
        roll_no: startRoll + i,
        grade: newGrade,
        display_name: null,
        preferred_lang: newLang,
      }));
      await fetch(`/v1/classes/${activeClassId}/roster/import`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Vaani-Role": role },
        body: JSON.stringify({ students: batch }),
      });
      onRefreshRoster();
    } finally {
      setImporting(false);
    }
  };

  const handleDrawSpotCheck = async () => {
    if (simulateOffline) {
      const shuffled = [...roster].sort(() => Math.random() - 0.5).slice(0, 3);
      setSpotSample({
        protocol_note: "Offline random 3-student mentoring draw (SHIKSHA MP / Palli Paarvai pattern [S3:pp46,51]).",
        selected: shuffled,
      });
      return;
    }
    try {
      const data = await fetchMentorSpotCheck(activeClassId, 3, role);
      setSpotSample(data);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (spotCheckMode && !isAggregateOnlyRole && roster.length > 0 && !spotSample) {
      void handleDrawSpotCheck();
    }
  }, [spotCheckMode, isAggregateOnlyRole, roster.length, activeClassId]);

  if (isAggregateOnlyRole) {
    return (
      <div className="space-y-6">
        <div className="rounded-[28px] border border-amber-300 bg-amber-50 p-6 text-amber-950">
          <div className="flex items-center gap-2 font-mono-tech text-xs font-bold uppercase">
            <ShieldAlert className="h-4 w-4 text-amber-700" />
            <span>BRP / DIET K-Anonymity Guard Active (k ≥ 10)</span>
          </div>
          <h2 className="mt-1 font-editorial text-3xl">
            Sevapuri Block Resource Centre — Anonymized SBA Telemetry
          </h2>
          <p className="mt-1 text-xs">
            Individual child rows and cohorts with fewer than 10 assessed children are suppressed at
            the API &amp; PostgreSQL RLS layer. {blockAggregate?.sba_caveat}
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {(blockAggregate?.cohorts ?? []).map((c: any, idx: number) => (
            <div key={idx} className="rounded-3xl border border-black/[0.08] bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono-tech text-xs font-bold uppercase text-[#0B6BCB]">
                  {c.cohort}
                </span>
                {c.suppressed_k_anonymity ? (
                  <span className="flex shrink-0 items-center gap-1 rounded-full bg-stone-100 px-2.5 py-0.5 font-mono-tech text-[10px] text-stone-700">
                    <Lock className="h-3 w-3" /> k &lt; 10 Hidden
                  </span>
                ) : (
                  <span className="shrink-0 rounded-full bg-emerald-50 px-2.5 py-0.5 font-mono-tech text-[10px] font-semibold text-emerald-900">
                    n = {c.student_count} children
                  </span>
                )}
              </div>

              {c.suppressed_k_anonymity ? (
                <p className="mt-4 text-xs leading-relaxed text-[#5C5952]">{c.reason}</p>
              ) : (
                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-xl bg-[#FAF8F4] p-3">
                    <div className="font-mono-tech text-[10px] text-[#6B6860]">MEAN WCPM</div>
                    <div className="mt-0.5 text-2xl font-extrabold">{c.avg_wcpm}</div>
                  </div>
                  <div className="rounded-xl bg-[#FAF8F4] p-3">
                    <div className="font-mono-tech text-[10px] text-[#6B6860]">WITHIN REF</div>
                    <div className="mt-0.5 text-2xl font-extrabold text-emerald-700">
                      {c.pct_within_reference ?? "—"}%
                    </div>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  }

  const refDist = classAnalytics?.reference_distribution ?? {};
  const sbaDist = classAnalytics?.sba_distribution ?? {};
  const drill = classAnalytics?.blackboard_drill;

  return (
    <div className="space-y-6">
      {/* Top Toolbar: Class/Multigrade Switcher + Honest Draft Mapping CSV Exporter */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
            [ MOD-10 · INSTRUCTIONAL DRILL, MULTIGRADE ROSTER &amp; OPEN DRAFT EXPORTS ]
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h2 className="font-editorial text-3xl text-[#141413]">
              Classroom Roster &amp; Teaching Insights
            </h2>
            <select
              value={activeClassId}
              onChange={(e) => {
                onSelectClass(e.target.value);
                setSpotSample(null);
              }}
              className="rounded-full border border-black/15 bg-[#FAF8F4] px-3.5 py-1.5 text-xs font-semibold"
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label || `Class ${c.grade}-${c.section}`}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleDrawSpotCheck()}
            className="flex items-center gap-1.5 rounded-full border border-[#0B6BCB]/30 bg-sky-50 px-3.5 py-2 text-xs font-semibold text-sky-950 hover:bg-sky-100"
            title="Unbiased random 3-student draw for supportive ARP/Mentor visits [S3:pp46,51]"
          >
            <Shuffle className="h-3.5 w-3.5" />
            <span>ARP 3-Child Spot Check</span>
          </button>

          <select
            aria-label="Observation CSV Draft Template"
            value={exportTemplate}
            onChange={(e) => setExportTemplate(e.target.value)}
            className="rounded-full border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs font-semibold"
          >
            <option value="vaaninipun_observation_v1">VaaniNIPUN Observation v1 (Open Draft)</option>
            <option value="nipun_lakshya">NIPUN Reference Draft Mapping</option>
            <option value="udise_plus">UDISE+ Community Draft (Pending Confirmation)</option>
            <option value="maharashtra_saral">Maharashtra SARAL Draft (Pending SCERT)</option>
            <option value="tamilnadu_emis">Tamil Nadu EMIS Draft (Pending SCERT)</option>
            <option value="research_full">Anonymized Research CSV</option>
          </select>

          <a
            href={`/v1/classes/${activeClassId}/export.csv?template=${exportTemplate}`}
            download
            className="flex items-center gap-1.5 rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export Draft CSV</span>
          </a>
        </div>
      </div>

      {/* ARP / Mentor Random 3-Student Spot-Check Drawer (S3:p46, S3:p51) */}
      {spotSample && (
        <div className="rounded-[28px] border border-sky-300 bg-sky-50/80 p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="font-mono-tech text-[10px] font-bold uppercase text-sky-900">
                [ ARP / MENTOR SUPPORTIVE SPOT CHECK · SHIKSHA MP &amp; PALLI PAARVAI PATTERN ]
              </div>
              <p className="mt-0.5 text-xs text-sky-950">{spotSample.protocol_note}</p>
            </div>
            <button
              type="button"
              onClick={() => void handleDrawSpotCheck()}
              className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-sky-950 ring-1 ring-sky-300"
            >
              Re-Draw 3 Students
            </button>
          </div>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            {spotSample.selected.map((stu) => (
              <div
                key={stu.id}
                className="flex items-center justify-between rounded-2xl bg-white p-3.5 shadow-2xs"
              >
                <div>
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">
                    Roll #{stu.roll_no} · {stu.grade === 0 ? "Balvatika" : `Class ${stu.grade}`} · {stu.preferred_lang}
                  </div>
                  <div className="text-sm font-bold text-[#141413]">
                    {stu.display_name || stu.student_ref}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onStartStudent(stu)}
                  className="rounded-full bg-[#141413] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-[#FF4F1F]"
                >
                  Observe →
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* NEXT-PERIOD 10-MINUTE BLACKBOARD MINI-LESSON + AKSHARA HEATMAP */}
      {classAnalytics && (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Reference & SBA Level I-IV Distribution (Non-Judgmental!) */}
          <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-5">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#0B6BCB]">
              <BarChart3 className="h-4 w-4" />
              <span>Reference Posture &amp; SBA Level I–IV [S1:p137]</span>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-2.5 text-center">
              <div className="rounded-2xl bg-emerald-50 p-3 text-emerald-950">
                <div className="text-2xl font-extrabold">
                  {(refDist.within_reference ?? 0) + (refDist.above_reference ?? 0)}
                </div>
                <div className="mt-0.5 text-[10px] font-semibold">Within / Above Ref</div>
              </div>
              <div className="rounded-2xl bg-amber-50 p-3 text-amber-950">
                <div className="text-2xl font-extrabold">{refDist.below_reference ?? 0}</div>
                <div className="mt-0.5 text-[10px] font-semibold">Building Support</div>
              </div>
              <div className="rounded-2xl bg-stone-100 p-3 text-stone-800">
                <div className="text-2xl font-extrabold">
                  {(refDist.incomplete ?? 0) + (refDist.observation_only ?? 0)}
                </div>
                <div className="mt-0.5 text-[10px] font-semibold">Incomplete / Obs</div>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-4 gap-2 text-center text-[11px]">
              {(["level_1", "level_2", "level_3", "level_4"] as const).map((lvl, idx) => (
                <div key={lvl} className="rounded-xl bg-[#FAF8F4] p-2">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">L-{idx + 1}</div>
                  <div className="text-lg font-bold text-[#141413]">{sbaDist[lvl] ?? 0}</div>
                </div>
              ))}
            </div>

            {/* 10-Minute Next-Period Blackboard Mini-Lesson Card */}
            {drill && (
              <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 text-xs text-emerald-950">
                <div className="flex items-center gap-1.5 font-bold uppercase tracking-wider">
                  <BookOpenCheck className="h-4 w-4 text-emerald-700" />
                  <span>{drill.title}</span>
                </div>
                <ol className="mt-2 list-decimal space-y-1.5 pl-4 text-[11px] leading-relaxed">
                  {drill.steps.map((st: string, i: number) => (
                    <li key={i}>{st}</li>
                  ))}
                </ol>
              </div>
            )}
          </div>

          {/* Akshara & Sight-Word Bottleneck Heatmap */}
          <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-7">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#FF4F1F]">
              <Flame className="h-4 w-4" />
              <span>Akshara, Matra &amp; Sight-Word Bottleneck Heatmap</span>
            </div>
            <p className="mt-1 text-xs text-[#5C5952]">
              Aggregated across class observations so you know which exact conjuncts and words to
              practice on the blackboard in the very next period.
            </p>

            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                  TOP MISSED AKSHARA CLUSTERS
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(classAnalytics.akshara_bottlenecks ?? []).map((item: any, idx: number) => (
                    <span
                      key={idx}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-orange-200 bg-orange-50 px-3 py-1.5 text-base font-bold text-orange-950"
                    >
                      <span>{item.akshara}</span>
                      <span className="rounded-full bg-orange-200/80 px-1.5 py-0.2 font-mono-tech text-[10px]">
                        {item.error_count}×
                      </span>
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                  CHALLENGING PASSAGE WORDS
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(classAnalytics.missed_words ?? []).map((item: any, idx: number) => (
                    <span
                      key={idx}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 bg-[#FAF8F4] px-3 py-1.5 text-sm font-semibold text-[#141413]"
                    >
                      <span>{item.word}</span>
                      <span className="font-mono-tech text-[10px] text-[#6B6860]">
                        ({item.error_count})
                      </span>
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Pseudonymous Roster Onboarding & Longitudinal Table */}
      <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-black/[0.06] pb-4">
          <h3 className="text-base font-bold text-[#141413]">
            Teacher-Private Pseudonymous Roster ({roster.length} Learners)
          </h3>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Optional first name / alias"
              className="rounded-full border border-black/15 bg-[#FAF8F4] px-3.5 py-1.5 text-xs"
            />
            <select
              value={newGrade}
              onChange={(e) => setNewGrade(Number(e.target.value))}
              className="rounded-full border border-black/15 bg-[#FAF8F4] px-3 py-1.5 text-xs font-semibold"
            >
              <option value={0}>Balvatika</option>
              <option value={1}>Class 1</option>
              <option value={2}>Class 2</option>
              <option value={3}>Class 3</option>
              <option value={4}>Class 4</option>
              <option value={5}>Class 5</option>
            </select>
            <select
              value={newLang}
              onChange={(e) => setNewLang(e.target.value)}
              className="rounded-full border border-black/15 bg-[#FAF8F4] px-3 py-1.5 text-xs font-semibold"
            >
              {(manifests.length ? manifests.map((m) => m.code) : ["hi-IN", "en-IN", "ta-IN"]).map(
                (c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                )
              )}
            </select>
            <button
              type="button"
              disabled={importing}
              onClick={handleAddStudent}
              className="flex items-center gap-1 rounded-full bg-[#141413] px-3.5 py-1.5 text-xs font-semibold text-white"
            >
              <UserPlus className="h-3.5 w-3.5" />
              <span>Add</span>
            </button>
            <button
              type="button"
              disabled={importing}
              onClick={handleBatchGenerateRolls}
              className="flex items-center gap-1 rounded-full border border-black/15 px-3 py-1.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>+5 Rolls</span>
            </button>
          </div>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-black/[0.06] font-mono-tech text-[10px] uppercase text-[#6B6860]">
                <th className="py-2.5 pr-3">Roll</th>
                <th className="py-2.5 pr-3">Stage</th>
                <th className="py-2.5 pr-3">Learner (Teacher Private)</th>
                <th className="py-2.5 pr-3">Lang</th>
                <th className="py-2.5 pr-3">Observation</th>
                <th className="py-2.5 pr-3">SBA / Qs</th>
                <th className="py-2.5 pr-3">HPC Longitudinal</th>
                <th className="py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/[0.05]">
              {roster.map((stu) => (
                <tr key={stu.id} className="hover:bg-[#FAF8F4]/70">
                  <td className="py-3 pr-3 font-mono-tech font-bold">#{stu.roll_no}</td>
                  <td className="py-3 pr-3">
                    <span className="rounded-full bg-stone-100 px-2 py-0.5 font-mono-tech text-[10px] font-semibold">
                      {stu.grade === 0 ? "Balvatika" : `C${stu.grade}`}
                    </span>
                  </td>
                  <td className="py-3 pr-3 font-semibold text-[#141413]">
                    {stu.display_name || stu.student_ref}
                  </td>
                  <td className="py-3 pr-3 font-mono-tech">{stu.preferred_lang}</td>
                  <td className="py-3 pr-3 font-bold">
                    {stu.latest_status
                      ? stu.grade <= 1
                        ? stu.latest_status.replaceAll("_", " ")
                        : `${stu.latest_wcpm} WCPM`
                      : "—"}
                  </td>
                  <td className="py-3 pr-3 font-mono-tech text-[11px]">
                    {stu.latest_sba_level ? stu.latest_sba_level.replace("_", " ").toUpperCase() : "—"}
                    {stu.latest_comp ? ` · Q ${stu.latest_comp}` : ""}
                  </td>
                  <td className="py-3 pr-3">
                    {stu.trend && stu.trend.length > 0 ? (
                      <div className="flex items-center gap-1 font-mono-tech text-[10px] text-[#0B6BCB]">
                        <TrendingUp className="h-3.5 w-3.5" />
                        <span>{stu.trend.map((tr) => `${tr.cycle.split(" ")[0]}:${tr.wcpm}`).join(" → ")}</span>
                      </div>
                    ) : (
                      <span className="text-stone-400">Awaiting Term 1</span>
                    )}
                  </td>
                  <td className="py-3 text-right">
                    <button
                      onClick={() => onStartStudent(stu)}
                      className="rounded-full bg-[#141413] px-3 py-1 text-[11px] font-semibold text-white hover:bg-[#FF4F1F]"
                    >
                      Observe
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
