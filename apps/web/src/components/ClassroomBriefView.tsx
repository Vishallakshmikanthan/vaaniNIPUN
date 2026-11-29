import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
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
import { fetchClassCoverage, markStudentCycleStatusOfflineSafe } from "../lib/schoolApi";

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

const READINESS_BADGE: Record<string, string> = {
  L0: "bg-stone-700 text-white",
  L1: "bg-sky-600 text-white",
  L2: "bg-emerald-600 text-white",
  L3: "bg-indigo-600 text-white",
  L4: "bg-amber-500 text-[#141413]",
};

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

  const assessedStudents = roster.filter((s) => s.latest_status !== null);
  const withinRefCount = assessedStudents.filter(
    (s) => s.latest_status === "within_reference" || s.latest_status === "above_reference"
  ).length;
  const nextUnassessed =
    roster.find((s) => s.latest_status === null) ?? roster[0] ?? null;

  const [coverage, setCoverage] = useState<any | null>(null);

  const reloadCoverage = () => {
    void fetchClassCoverage(activeClassId, undefined, "teacher").then(setCoverage).catch(() => null);
  };

  useEffect(() => {
    reloadCoverage();
  }, [activeClassId, roster.length]);

  return (
    <div className="space-y-8">
      {/* HERO GRID */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="flex flex-col justify-between rounded-[32px] border border-black/[0.08] bg-white p-7 shadow-xs sm:p-9 lg:col-span-7">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-black/[0.08] bg-[#FAF8F4] px-3 py-1 font-mono-tech text-[11px] text-[#5C5952]">
              <span className="h-2 w-2 rounded-full bg-[#FF4F1F]" />
              <span>[ PAN-INDIA NIPUN BHARAT · 18 LANGUAGES · ASR-OPTIONAL ]</span>
            </div>

            <h1 className="mt-5 font-editorial text-5xl leading-[1.03] text-[#141413] sm:text-6xl">
              Stress-free reading{" "}
              <span className="italic text-[#0B6BCB]">observations</span> in 45 seconds.
            </h1>

            <p className="mt-4 max-w-xl text-base leading-relaxed text-[#5C5952]">
              Built for real Indian primary &amp; multigrade classrooms: Balvatika checklists,
              Class 1 sentences, Class 2 approximate bands (45–60 WCPM), Class 3 fluency + 3-of-4
              comprehension <span className="font-mono-tech text-xs">[S1:pp199–201]</span>, offline
              L0 tap running-records, Blackboard Mini-Lessons, and Parent PTM Slips.
            </p>
          </div>

          <div className="mt-7 flex flex-wrap items-center gap-3">
            <button
              onClick={() => onQuickDemo(readingLang)}
              className="group flex items-center gap-2.5 rounded-full bg-[#141413] px-6 py-3.5 text-sm font-semibold text-white shadow-md transition hover:bg-[#FF4F1F]"
            >
              <Sparkles className="h-4 w-4 text-[#FF4F1F] transition group-hover:text-white" />
              <span>{t("action.start_demo", "Run 1-Click Sample Demo")}</span>
              <ArrowUpRight className="h-4 w-4 opacity-75" />
            </button>

            <button
              onClick={() => {
                if (nextUnassessed) onStartStudentAssessment(nextUnassessed);
              }}
              className="flex items-center gap-2 rounded-full border border-black/15 bg-[#FAF8F4] px-5 py-3.5 text-sm font-semibold text-[#141413] transition hover:bg-black/[0.05]"
            >
              <Mic className="h-4 w-4 text-[#FF4F1F]" />
              <span>
                Fast-Lane: {nextUnassessed?.display_name || "Observe Next Child"}
              </span>
            </button>
          </div>

          <div className="mt-7 grid grid-cols-3 gap-3 border-t border-black/[0.07] pt-5 text-xs">
            <div>
              <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">PAN-INDIA PACKS</div>
              <div className="mt-0.5 font-semibold text-[#141413]">{manifests.length || 18} Languages (L0–L2)</div>
            </div>
            <div>
              <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">OFFLINE FIRST</div>
              <div className="mt-0.5 font-semibold text-[#141413]">L0 Tap + Bundled Fonts</div>
            </div>
            <div>
              <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">CHILD PRIVACY</div>
              <div className="mt-0.5 font-semibold text-emerald-800">0-Day Audio Default</div>
            </div>
          </div>
        </div>

        {/* Right: Today's Classroom Brief Dossier Card */}
        <div className="brief-atmosphere-card relative overflow-hidden rounded-[32px] p-6 text-white shadow-lg sm:p-7 lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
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
              className="max-w-[190px] rounded-full border border-white/30 bg-white/15 px-3 py-1.5 text-xs font-semibold text-white backdrop-blur-md focus:outline-none"
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id} className="text-[#141413]">
                  {c.label || `Class ${c.grade}-${c.section}`} ({c.student_count})
                </option>
              ))}
            </select>
          </div>

          <div className="mt-5 space-y-3">
            <div className="rounded-2xl bg-white/95 p-4 text-[#141413] shadow-sm backdrop-blur-xs">
              <div className="flex items-center justify-between text-xs font-semibold text-[#5C5952]">
                <span>HPC Observation Pulse (Teacher-Only)</span>
                <span className="rounded-full bg-amber-100 px-2 py-0.5 font-mono-tech text-[10px] text-amber-950">
                  NATIONAL REF
                </span>
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2">
                <div className="rounded-xl bg-[#FAF8F4] p-2.5">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">OBSERVED</div>
                  <div className="mt-0.5 text-xl font-bold">
                    {assessedStudents.length}/{roster.length || 12}
                  </div>
                </div>
                <div className="rounded-xl bg-[#FAF8F4] p-2.5">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">WITHIN REF</div>
                  <div className="mt-0.5 text-xl font-bold text-emerald-700">{withinRefCount}</div>
                </div>
                <div className="rounded-xl bg-[#FAF8F4] p-2.5">
                  <div className="font-mono-tech text-[10px] text-[#6B6860]">MODE</div>
                  <div className="mt-0.5 text-sm font-bold text-[#0B6BCB]">
                    {activeClass?.is_multigrade ? "Multigrade" : `Grade ${activeClass?.grade ?? 3}`}
                  </div>
                </div>
              </div>
            </div>

            <div className="rounded-2xl bg-white/95 p-4 text-[#141413] shadow-sm">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#5C5952]">
                Why Teachers Prefer This Over Paper
              </div>
              <ul className="mt-2.5 space-y-2 text-xs">
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <span>
                    <strong>ASR-Optional L0 Tapper:</strong> Works offline in every Indian language on Day 1 with 1-tap running records.
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <FileSpreadsheet className="mt-0.5 h-4 w-4 shrink-0 text-[#0B6BCB]" />
                  <span>
                    <strong>Immediate Teaching Payback:</strong> Auto-builds a 10-minute Blackboard Drill &amp; Parent PTM Slip [S3:p76].
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <Shield className="mt-0.5 h-4 w-4 shrink-0 text-[#FF4F1F]" />
                  <span>
                    <strong>No Child Ranking:</strong> Disaggregated HPC observations &amp; SBA Level I–IV continuum [S1:p137, p205].
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* SP-08: CYCLE COVERAGE & ONE-TAP NEXT CHILD BAR */}
      {coverage && (
        <section className="rounded-[26px] border border-black/[0.08] bg-white p-5 shadow-2xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="font-mono-tech text-[10px] font-bold uppercase text-[#0B6BCB]">
                [ SP-08 · CYCLE COVERAGE QUEUE — {coverage.cycle_label} ]
              </div>
              <div className="mt-0.5 text-sm font-bold text-[#141413]">
                Observed: {coverage.counts?.observed ?? 0} · Pending: {coverage.counts?.pending ?? 0} · Absent Today:{" "}
                {coverage.counts?.absent ?? 0}
              </div>
              {coverage.soft_reminder && (
                <p className="text-xs text-[#5C5952]">{coverage.soft_reminder}</p>
              )}
            </div>
            {coverage.next_child && (
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const st = roster.find((r) => r.id === coverage.next_child.student_id) ?? nextUnassessed;
                    if (st) onStartStudentAssessment(st);
                  }}
                  className="rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
                >
                  Next Child: {coverage.next_child.display_name || coverage.next_child.student_ref} →
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await markStudentCycleStatusOfflineSafe(
                      activeClassId,
                      coverage.next_child.student_id,
                      "absent",
                      coverage.cycle_id
                    );
                    reloadCoverage();
                  }}
                  className="rounded-full border border-black/15 px-3.5 py-2 text-xs font-semibold text-[#5C5952] hover:bg-black/5"
                >
                  Mark Absent
                </button>
              </div>
            )}
          </div>
        </section>
      )}

      {/* V2 MULTI-ROUTE FEATURE LAUNCHER (IMMEDIATELY VISIBLE ON /) */}
      <section className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-mono-tech text-[11px] font-semibold uppercase tracking-wider text-[#FF4F1F]">
              [ NEW IN VAANINIPUN V2 · DEDICATED MULTI-ROUTE WORKFLOWS ]
            </div>
            <h2 className="mt-0.5 font-editorial text-2xl text-[#141413] sm:text-3xl">
              Explore Every Pan-India NIPUN Module by Route
            </h2>
          </div>
          <span className="rounded-full bg-[#FAF8F4] px-3 py-1 font-mono-tech text-[11px] font-semibold text-[#5C5952]">
            6 Focused Classroom &amp; Docs Routes · Bookmark Safe
          </span>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              to: "/assess/ready",
              badge: "/assess/:stage",
              title: "5-Stage NIPUN Studio",
              desc: "Practice mode, L0 3-tap running record, Class 3 3/4 Qs, SBA Level I–IV & Parent PTM Slip.",
            },
            {
              to: "/multigrade",
              badge: "/multigrade",
              title: "Multigrade Classroom Hub",
              desc: "Balvatika + Classes 1–3 mixed room [S3:p28] — auto-switches rules per child or stage.",
            },
            {
              to: "/roster",
              badge: "/roster",
              title: "Roster, Spot Check & Drill",
              desc: "Class roster, ARP 3-child mentoring spot check, 10-minute Blackboard Drill & CSV export.",
            },
            {
              to: "/languages",
              badge: "/languages",
              title: "18 Live Indian Languages",
              desc: "Wave 1 (12) + Wave 2 (Assamese, Konkani, Maithili, Nepali, Bodo, Dogri) + instant launcher.",
            },
            {
              to: "/docs/nipun",
              badge: "/docs/nipun",
              title: "NIPUN PDFs & Open Schema",
              desc: "Reference docs: 7 primary MoE PDFs in repo, 5-stage Lakshya table & reading_observation.v1.",
            },
            {
              to: "/docs/scert",
              badge: "/docs/scert",
              title: "Docs: SCERT, ASR & Privacy",
              desc: "State SCERT circular overrides, speech provider diagnostics, consent & SHA-256 audit log.",
            },
          ].map((card) => (
            <Link
              key={card.to}
              to={card.to}
              className="group flex flex-col justify-between rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-4 transition hover:border-[#141413] hover:bg-white"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full bg-[#141413] px-2.5 py-0.5 font-mono-tech text-[10px] font-bold text-white group-hover:bg-[#FF4F1F]">
                    {card.badge}
                  </span>
                  <ArrowUpRight className="h-3.5 w-3.5 text-[#5C5952] transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[#141413]" />
                </div>
                <h3 className="mt-2.5 text-sm font-bold text-[#141413]">{card.title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-[#5C5952]">{card.desc}</p>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* PAN-INDIA 18-LANGUAGE SLEEVE DECK WITH HONEST L0-L4 READINESS BADGES (AC-12) */}
      <section className="rounded-[32px] border border-black/[0.08] bg-[#141413] p-6 text-[#FAF8F4] shadow-md sm:p-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-widest text-white/55">
              ( ONE OPEN ENGINE · 18 SCHEDULED + ENGLISH PACKS · COMMUNITY TRIBAL MLE TEMPLATE )
            </div>
            <h2 className="mt-1 font-editorial text-3xl text-white sm:text-4xl">
              Pan-India Reading Script Deck
            </h2>
          </div>
          <div className="flex flex-wrap gap-1.5 font-mono-tech text-[10px]">
            <span className="rounded-full bg-stone-700 px-2.5 py-1 text-white">L0 Offline Tap</span>
            <span className="rounded-full bg-sky-600 px-2.5 py-1 text-white">L1 Localized UI</span>
            <span className="rounded-full bg-emerald-600 px-2.5 py-1 text-white">L2 Read-Speech Assisted</span>
          </div>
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
                <div className="mb-2.5 flex items-center justify-between">
                  <div
                    className="h-1.5 w-8 rounded-full"
                    style={{ backgroundColor: m.accent_color || "#FF4F1F" }}
                  />
                  <span
                    className={`rounded-full px-2 py-0.5 font-mono-tech text-[10px] font-bold ${
                      READINESS_BADGE[m.readiness_level] ?? READINESS_BADGE.L0
                    }`}
                  >
                    {m.readiness_level}
                  </span>
                </div>

                <div>
                  <div dir={m.dir} className="text-xl font-bold tracking-tight">
                    {m.name_native}
                  </div>
                  <div
                    className={`mt-0.5 text-xs font-medium ${
                      selected ? "text-[#5C5952]" : "text-white/70"
                    }`}
                  >
                    {m.name}
                  </div>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-current/10 pt-2 font-mono-tech text-[10px]">
                  <span>
                    {m.script} · {m.dir.toUpperCase()}
                  </span>
                  <span className="opacity-75">{m.wave === "wave_2" ? "W2" : "W1"}</span>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* FAST-LANE CLASS / MULTIGRADE READING QUEUE */}
      <section className="rounded-[32px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
              [ 1-TAP FAST-LANE STUDENT QUEUE · AUTO-MATCHES STAGE &amp; UNSEEN PASSAGE ]
            </div>
            <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
              {activeClass?.label || `Class ${activeClass?.grade}-${activeClass?.section}`} Queue
            </h2>
          </div>
          <button
            onClick={onOpenRosterTab}
            className="flex items-center gap-1.5 rounded-full border border-black/15 px-4 py-2 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
          >
            <Layers className="h-3.5 w-3.5" />
            <span>Blackboard Drill, Spot Check &amp; Exports</span>
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {roster.slice(0, 8).map((stu) => (
            <div
              key={stu.id}
              className="tactile-sleeve flex flex-col justify-between rounded-2xl border border-black/[0.08] bg-[#FAF8F4]/70 p-4"
            >
              <div className="flex items-start justify-between">
                <div>
                  <span className="font-mono-tech text-[10px] text-[#6B6860]">
                    Roll #{stu.roll_no} · {stu.grade === 0 ? "Balvatika" : `Class ${stu.grade}`}
                  </span>
                  <h3 className="mt-0.5 text-base font-bold text-[#141413]">
                    {stu.display_name || stu.student_ref}
                  </h3>
                </div>
                <span className="rounded-full border border-black/10 bg-white px-2 py-0.5 font-mono-tech text-[10px] font-semibold">
                  {stu.preferred_lang}
                </span>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-1 text-xs text-[#5C5952]">
                {stu.latest_status ? (
                  <span className="font-semibold text-[#141413]">
                    {stu.grade <= 1
                      ? stu.latest_sba_level?.replace("_", " ").toUpperCase() || "Observed"
                      : `${stu.latest_wcpm} WCPM`}
                    {stu.latest_comp && (
                      <span className="ml-1.5 text-emerald-700">· Q {stu.latest_comp}</span>
                    )}
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-[#6B6860]">
                    <Clock className="h-3.5 w-3.5" /> Ready for Term 1
                  </span>
                )}
              </div>

              <button
                onClick={() => onStartStudentAssessment(stu)}
                className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-full bg-[#141413] py-2 text-xs font-semibold text-white transition hover:bg-[#FF4F1F]"
              >
                <BookOpen className="h-3.5 w-3.5" />
                <span>Observe Child</span>
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
