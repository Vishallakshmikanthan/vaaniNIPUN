import React from "react";
import type { PackManifest } from "@vaani/contracts";
import {
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Clock,
  FileSpreadsheet,
  Layers,
  Mic,
  Shield,
  Sparkles,
} from "lucide-react";
import type { ClassSummaryItem, StudentRosterItem } from "../lib/apiClient";

interface ClassroomBriefViewProps {
  manifests: PackManifest[];
  readingLang: string;
  onSelectReadingLang: (code: string) => void;
  classes: ClassSummaryItem[];
  activeClassId: string;
  onSelectClass: (id: string) => void;
  roster: StudentRosterItem[];
  onStartStudentAssessment: (student: StudentRosterItem) => void;
  onQuickDemo: (langCode?: string) => void;
  onOpenRosterTab: () => void;
  uiStrings: Record<string, string>;
}

export const ClassroomBriefView: React.FC<ClassroomBriefViewProps> = ({
  manifests,
  readingLang,
  onSelectReadingLang,
  classes,
  activeClassId,
  onSelectClass,
  roster,
  onStartStudentAssessment,
  onQuickDemo,
  onOpenRosterTab,
  uiStrings,
}) => {
  const t = (key: string, fallback: string) => uiStrings[key] || fallback;
  const activeClass = classes.find((c) => c.id === activeClassId) ?? classes[0];

  const assessedStudents = roster.filter((s) => s.latest_wcpm !== null);
  const avgWcpm = assessedStudents.length
    ? (
        assessedStudents.reduce((acc, s) => acc + (s.latest_wcpm ?? 0), 0) /
        assessedStudents.length
      ).toFixed(1)
    : "—";
  const metCount = assessedStudents.filter(
    (s) => s.latest_status?.endsWith("met") && !s.latest_status.includes("not_yet")
  ).length;

  return (
    <div className="space-y-8">
      {/* HERO GRID: Left Editorial Pitch (ref2 Mellua) + Right Atmospheric Morning Brief Card (ref4 Cora) */}
      <section className="grid gap-6 lg:grid-cols-12">
        {/* Left Column: Editorial Headline + Quick Actions */}
        <div className="flex flex-col justify-between rounded-[32px] border border-black/[0.08] bg-white p-7 shadow-xs sm:p-9 lg:col-span-7">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-black/[0.08] bg-[#FAF8F4] px-3 py-1 font-mono-tech text-[11px] text-[#5C5952]">
              <span className="h-2 w-2 rounded-full bg-[#FF4F1F]" />
              <span>[ NIPUN BHARAT · ZERO-KEY OFFLINE ORF STUDIO ]</span>
            </div>

            <h1 className="mt-5 font-editorial text-5xl leading-[1.03] text-[#141413] sm:text-6xl">
              Every child’s reading,{" "}
              <span className="italic text-[#0B6BCB]">briefed</span> in 45 seconds.
            </h1>

            <p className="mt-4 max-w-xl text-base leading-relaxed text-[#5C5952]">
              Replace 8-minute stopwatch tallies with passage-constrained Indic speech alignment,
              calm alabaster child reading sheets, <strong className="text-[#141413]">&lt;5ms</strong>{" "}
              offline word-chip overrides, and HarfBuzz-accurate state register exports.
            </p>
          </div>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <button
              onClick={() => onQuickDemo(readingLang)}
              className="group flex items-center gap-2.5 rounded-full bg-[#141413] px-6 py-3.5 text-sm font-semibold text-white shadow-md transition hover:bg-[#FF4F1F]"
            >
              <Sparkles className="h-4 w-4 text-[#FF4F1F] transition group-hover:text-white" />
              <span>{t("action.start_demo", "Run 1-Click Live Sample Reading")}</span>
              <ArrowUpRight className="h-4 w-4 opacity-75" />
            </button>

            <button
              onClick={() => {
                if (roster[0]) onStartStudentAssessment(roster[0]);
              }}
              className="flex items-center gap-2 rounded-full border border-black/15 bg-[#FAF8F4] px-5 py-3.5 text-sm font-semibold text-[#141413] transition hover:bg-black/[0.05]"
            >
              <Mic className="h-4 w-4 text-[#FF4F1F]" />
              <span>{t("action.start_reading", "Assess Student with Mic / Tap")}</span>
            </button>
          </div>

          {/* Technical Honesty Micro-Strip */}
          <div className="mt-7 grid grid-cols-3 gap-3 border-t border-black/[0.07] pt-5 text-xs">
            <div>
              <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">ENGINE</div>
              <div className="mt-0.5 font-semibold text-[#141413]">12 Language Packs</div>
            </div>
            <div>
              <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">BANDWIDTH</div>
              <div className="mt-0.5 font-semibold text-[#141413]">~120 KB Opus / 60s</div>
            </div>
            <div>
              <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">DPDP DEFAULT</div>
              <div className="mt-0.5 font-semibold text-emerald-800">0-Day Audio Retention</div>
            </div>
          </div>
        </div>

        {/* Right Column: Cora-inspired "Today's Classroom Brief" Dossier Card (ref4.mp4) */}
        <div className="brief-atmosphere-card relative overflow-hidden rounded-[32px] p-6 text-white shadow-lg sm:p-7 lg:col-span-5">
          <div className="flex items-center justify-between">
            <div>
              <div className="font-mono-tech text-[10px] uppercase tracking-widest text-white/80">
                {activeClass?.school_name || "PM SHRI Govt Primary School"}
              </div>
              <h2 className="mt-1 font-editorial text-4xl text-white">Today’s Brief</h2>
            </div>

            <select
              aria-label="Select Active Classroom"
              value={activeClassId}
              onChange={(e) => onSelectClass(e.target.value)}
              className="rounded-full border border-white/30 bg-white/15 px-3.5 py-1.5 text-xs font-semibold text-white backdrop-blur-md focus:outline-none"
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id} className="text-[#141413]">
                  Class {c.grade}-{c.section} ({c.student_count})
                </option>
              ))}
            </select>
          </div>

          {/* Stacked White Dossier Cards Floating Inside Brief */}
          <div className="mt-5 space-y-3">
            <div className="rounded-2xl bg-white/95 p-4 text-[#141413] shadow-sm backdrop-blur-xs">
              <div className="flex items-center justify-between text-xs font-semibold text-[#5C5952]">
                <span>Classroom Screening Pulse</span>
                <span className="rounded-full bg-amber-100 px-2 py-0.5 font-mono-tech text-[10px] text-amber-900">
                  PROVISIONAL NIPUN
                </span>
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2">
                <div className="rounded-xl bg-[#FAF8F4] p-2.5">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">ASSESSED</div>
                  <div className="mt-0.5 text-xl font-bold">
                    {assessedStudents.length}/{roster.length || 12}
                  </div>
                </div>
                <div className="rounded-xl bg-[#FAF8F4] p-2.5">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">MEAN WCPM</div>
                  <div className="mt-0.5 text-xl font-bold">{avgWcpm}</div>
                </div>
                <div className="rounded-xl bg-[#FAF8F4] p-2.5">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">ON TRACK</div>
                  <div className="mt-0.5 text-xl font-bold text-emerald-700">{metCount}</div>
                </div>
              </div>
            </div>

            <div className="rounded-2xl bg-white/95 p-4 text-[#141413] shadow-sm">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#5C5952]">
                Recommended Next Actions
              </div>
              <ul className="mt-2.5 space-y-2 text-xs">
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <span>
                    <strong>Teacher-in-the-loop:</strong> Resolve amber uncertain words in 1 tap or
                    Hinglish voice override.
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <FileSpreadsheet className="mt-0.5 h-4 w-4 shrink-0 text-[#0B6BCB]" />
                  <span>
                    <strong>UDISE+ / NIPUN Ready:</strong> Export register-ready CSV without manual
                    re-entry.
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <Shield className="mt-0.5 h-4 w-4 shrink-0 text-[#FF4F1F]" />
                  <span>
                    <strong>Child Privacy:</strong> Only pseudonymous IDs stored; child sees calm
                    passage only.
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* TASTE-INSPIRED TACTILE LANGUAGE PACK SLEEVE DECK (ref.mp4) */}
      <section className="rounded-[32px] border border-black/[0.08] bg-[#141413] p-6 text-[#FAF8F4] shadow-md sm:p-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-widest text-white/55">
              ( ONE ENGINE · 12 DATA-ONLY LANGUAGE PACKS )
            </div>
            <h2 className="mt-1 font-editorial text-3xl text-white sm:text-4xl">
              Select a Reading Script Sleeve
            </h2>
          </div>
          <p className="max-w-md text-xs text-white/65">
            Adding a scheduled Indian language requires zero engine code changes — orthography,
            virama clusters, dialect equivalences, and benchmarks live purely in validated JSON packs.
          </p>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {manifests.map((m) => {
            const selected = m.code === readingLang;
            return (
              <button
                key={m.code}
                onClick={() => onSelectReadingLang(m.code)}
                onDoubleClick={() => onQuickDemo(m.code)}
                className={`group relative flex flex-col justify-between overflow-hidden rounded-2xl border p-4 text-left transition-all duration-300 ${
                  selected
                    ? "scale-[1.03] border-white bg-white text-[#141413] shadow-xl"
                    : "border-white/12 bg-white/[0.06] text-white hover:-translate-y-1 hover:border-white/30 hover:bg-white/[0.11]"
                }`}
              >
                {/* Top Color Sleeve Strip */}
                <div
                  className="mb-3 h-1.5 w-10 rounded-full"
                  style={{ backgroundColor: m.accent_color || "#FF4F1F" }}
                />

                <div>
                  <div
                    dir={m.dir}
                    className="text-2xl font-bold tracking-tight"
                  >
                    {m.name_native}
                  </div>
                  <div
                    className={`mt-1 text-xs font-medium ${
                      selected ? "text-[#5C5952]" : "text-white/70"
                    }`}
                  >
                    {m.name}
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-current/10 pt-2 font-mono-tech text-[10px]">
                  <span>
                    {m.script} · {m.dir.toUpperCase()}
                  </span>
                  <span
                    className={`rounded-full px-1.5 py-0.5 ${
                      selected
                        ? "bg-[#141413] text-white"
                        : "bg-white/10 text-white/80"
                    }`}
                  >
                    Tier {m.tier}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* QUICK CLASSROOM ROSTER QUEUE */}
      <section className="rounded-[32px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
              [ QUICK LAUNCH STUDENT QUEUE ]
            </div>
            <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
              Class {activeClass?.grade}-{activeClass?.section} Reading Queue
            </h2>
          </div>
          <button
            onClick={onOpenRosterTab}
            className="flex items-center gap-1.5 rounded-full border border-black/15 px-4 py-2 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
          >
            <Layers className="h-3.5 w-3.5" />
            <span>Full Analytics &amp; Akshara Heatmap</span>
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {roster.slice(0, 8).map((stu) => {
            const isMet =
              stu.latest_status?.endsWith("met") && !stu.latest_status.includes("not_yet");
            return (
              <div
                key={stu.id}
                className="tactile-sleeve flex flex-col justify-between rounded-2xl border border-black/[0.08] bg-[#FAF8F4]/70 p-4"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <span className="font-mono-tech text-[11px] text-[#6B6860]">
                      Roll #{stu.roll_no} · {stu.student_ref}
                    </span>
                    <h3 className="mt-0.5 text-base font-bold text-[#141413]">
                      {stu.display_name || stu.student_ref}
                    </h3>
                  </div>
                  <span className="rounded-full border border-black/10 bg-white px-2 py-0.5 font-mono-tech text-[10px] font-semibold">
                    {stu.preferred_lang}
                  </span>
                </div>

                <div className="mt-4 flex items-center justify-between text-xs text-[#5C5952]">
                  {stu.latest_wcpm !== null ? (
                    <span className="font-semibold text-[#141413]">
                      {stu.latest_wcpm} WCPM ·{" "}
                      <span className={isMet ? "text-emerald-700" : "text-amber-700"}>
                        {stu.latest_accuracy}%
                      </span>
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-[#6B6860]">
                      <Clock className="h-3.5 w-3.5" /> Awaiting baseline
                    </span>
                  )}
                </div>

                <button
                  onClick={() => onStartStudentAssessment(stu)}
                  className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-full bg-[#141413] py-2 text-xs font-semibold text-white transition hover:bg-[#FF4F1F]"
                >
                  <BookOpen className="h-3.5 w-3.5" />
                  <span>Start Reading</span>
                </button>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
};
