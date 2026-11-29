import React, { useEffect, useState } from "react";
import type { PackManifest, UserRole } from "@vaani/contracts";
import { ArrowRight, BookOpen, Layers, Sparkles, Users } from "lucide-react";
import {
  fetchClassRoster,
  type ClassSummaryItem,
  type StudentRosterItem,
} from "../lib/apiClient";

interface MultigradeHubViewProps {
  role: UserRole;
  classes: ClassSummaryItem[];
  manifests: PackManifest[];
  simulateOffline: boolean;
  onLaunchStudent: (stu: StudentRosterItem, classId: string, fullRoster?: StudentRosterItem[]) => void;
  onLaunchStage: (grade: number, classId: string, fullRoster?: StudentRosterItem[]) => void;
}

const STAGE_BUCKETS = [
  {
    grade: 0,
    title: "Balvatika (Age 5–6)",
    modeBadge: "letter_sound_word_checklist",
    rule: "Qualitative letter/sound & 2–3 akshara word cards — NO WCPM timer [S1:p199]",
    accent: "border-emerald-200 bg-emerald-50/60 text-emerald-950 hover:border-emerald-400",
  },
  {
    grade: 1,
    title: "Class 1",
    modeBadge: "sentence_reading",
    rule: "4–5 simple unseen sentences — teacher confirms independent reading, NO WCPM [S1:p200]",
    accent: "border-sky-200 bg-sky-50/60 text-sky-950 hover:border-sky-400",
  },
  {
    grade: 2,
    title: "Class 2",
    modeBadge: "orf_band",
    rule: "Unseen 8–10 sentence text · Approximate 45–60 WCPM band + 3 oral Qs [S1:p200]",
    accent: "border-amber-200 bg-amber-50/60 text-amber-950 hover:border-amber-400",
  },
  {
    grade: 3,
    title: "Class 3",
    modeBadge: "orf_min_plus_comprehension",
    rule: "Unseen 8–10 sentence text · ≥60 WCPM AND ≥3 of 4 comprehension Qs [S1:p201]",
    accent: "border-orange-200 bg-orange-50/60 text-orange-950 hover:border-orange-400",
  },
];

export const MultigradeHubView: React.FC<MultigradeHubViewProps> = ({
  role,
  classes,
  manifests,
  simulateOffline,
  onLaunchStudent,
  onLaunchStage,
}) => {
  const mgClass = classes.find((c) => c.is_multigrade || c.id === "cls-mg-13") ?? classes[0];
  const targetClassId = mgClass?.id || "cls-mg-13";
  const [mgRoster, setMgRoster] = useState<StudentRosterItem[]>([]);

  useEffect(() => {
    fetchClassRoster(targetClassId, role === "crp_brp" ? "teacher" : role, simulateOffline)
      .then(setMgRoster)
      .catch(() => setMgRoster([]));
  }, [targetClassId, role, simulateOffline]);

  const findLangLabel = (code?: string | null) => {
    if (!code) return "hi-IN";
    const found = manifests.find((m) => m.code === code);
    return found ? `${found.name_native} (${found.code})` : code;
  };

  const handleStageActivate = (grade: number) => {
    const stageLearners = mgRoster.filter((s) => (s.grade ?? 3) === grade);
    const nextInStage = stageLearners.find((s) => !s.latest_status) ?? stageLearners[0];
    if (nextInStage) {
      onLaunchStudent(nextInStage, targetClassId, mgRoster);
    } else {
      onLaunchStage(grade, targetClassId, mgRoster);
    }
  };

  const nextQueueStudent =
    mgRoster.find((s) => !s.latest_status) ?? mgRoster[0] ?? null;

  return (
    <div className="space-y-6">
      {/* Hero Header */}
      <div className="rounded-[32px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-orange-50 px-3 py-1 font-mono-tech text-[11px] font-semibold uppercase tracking-wider text-[#9A3412]">
              <Layers className="h-3.5 w-3.5" />
              <span>ROUTE /multigrade · RURAL INDIA MULTIGRADE REALITY [S3:pp28–29, S6:p3]</span>
            </div>
            <h1 className="mt-2 font-editorial text-3xl text-[#141413] sm:text-4xl">
              {mgClass?.label || "Multigrade Room (Balvatika + Classes 1–3)"}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-[#5C5952]">
              Across rural India — including 80,000+ primary schools in Madhya Pradesh alone [S3:p28] — one
              teacher guides Balvatika, Class 1, Class 2, and Class 3 simultaneously in a single room. Tap any
              stage card or learner below to auto-switch assessment rules, timers, unseen texts, and comprehension steps.
            </p>
          </div>

          <div className="rounded-2xl border border-black/10 bg-[#FAF8F4] px-5 py-4 text-right">
            <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">LEARNERS IN ROOM</div>
            <div className="mt-0.5 text-3xl font-extrabold text-[#141413]">{mgRoster.length}</div>
            <div className="font-mono-tech text-[11px] text-[#5C5952]">4 NIPUN stages · 1 queue</div>
          </div>
        </div>
      </div>

      {/* 4 Stage Columns — Every Stage Card, Student Card & Footer Button is Interactive */}
      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">
        {STAGE_BUCKETS.map((bucket) => {
          const learners = mgRoster.filter((s) => (s.grade ?? 3) === bucket.grade);
          return (
            <div
              key={bucket.grade}
              className="flex flex-col justify-between rounded-[28px] border border-black/[0.08] bg-white p-5 shadow-xs"
            >
              <div>
                <button
                  type="button"
                  onClick={() => handleStageActivate(bucket.grade)}
                  className={`w-full cursor-pointer rounded-2xl border p-3.5 text-left transition ${bucket.accent}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-extrabold">{bucket.title}</span>
                    <span className="rounded-full bg-white/80 px-2 py-0.5 font-mono-tech text-[10px] font-bold">
                      {learners.length} {learners.length === 1 ? "child" : "children"}
                    </span>
                  </div>
                  <div className="mt-1 font-mono-tech text-[10px] opacity-80">{bucket.modeBadge}</div>
                  <p className="mt-2 text-[11px] leading-snug">{bucket.rule}</p>
                </button>

                <div className="mt-4 space-y-2.5">
                  {learners.length === 0 ? (
                    <button
                      type="button"
                      onClick={() => onLaunchStage(bucket.grade, targetClassId, mgRoster)}
                      className="w-full rounded-2xl border border-dashed border-stone-300 p-4 text-center text-xs font-medium text-[#5C5952] hover:border-[#141413] hover:bg-[#FAF8F4]"
                    >
                      Open {bucket.title} Studio →
                    </button>
                  ) : (
                    learners.map((stu) => (
                      <div
                        key={stu.id}
                        onClick={() => onLaunchStudent(stu, targetClassId, mgRoster)}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            onLaunchStudent(stu, targetClassId, mgRoster);
                          }
                        }}
                        className="cursor-pointer rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-3.5 transition hover:border-[#141413] hover:bg-white"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div>
                            <div className="text-sm font-bold text-[#141413]">
                              {stu.display_name || stu.student_ref}
                            </div>
                            <div className="font-mono-tech text-[10px] text-[#6B6860]">
                              Roll #{stu.roll_no} · {findLangLabel(stu.preferred_lang)}
                            </div>
                          </div>
                          {stu.latest_sba_level && (
                            <span className="rounded-full bg-white px-2 py-0.5 font-mono-tech text-[10px] font-bold text-[#141413] ring-1 ring-black/10">
                              {stu.latest_sba_level.toUpperCase()}
                            </span>
                          )}
                        </div>

                        <div className="mt-2.5 flex items-center justify-between gap-2">
                          <span className="font-mono-tech text-[11px] text-[#5C5952]">
                            {stu.latest_wcpm !== null && stu.latest_wcpm !== undefined && bucket.grade >= 2
                              ? `${stu.latest_wcpm} WCPM`
                              : stu.latest_status
                                ? stu.latest_status.replaceAll("_", " ")
                                : "Ready for baseline"}
                          </span>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onLaunchStudent(stu, targetClassId, mgRoster);
                            }}
                            className="inline-flex items-center gap-1 rounded-full bg-[#141413] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-[#FF4F1F]"
                          >
                            <span>Observe</span>
                            <ArrowRight className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={() => handleStageActivate(bucket.grade)}
                className="mt-4 flex w-full items-center justify-between border-t border-black/[0.06] pt-3 text-left text-[11px] font-semibold text-[#5C5952] transition hover:text-[#FF4F1F]"
              >
                <span className="inline-flex items-center gap-1">
                  <Sparkles className="h-3 w-3 text-[#FF4F1F]" />
                  Configure {bucket.title} UI
                </span>
                <ArrowRight className="h-3 w-3" />
              </button>
            </div>
          );
        })}
      </div>

      {/* Classroom Management Tip & Multigrade Queue Launcher */}
      <div className="rounded-[26px] border border-black/[0.08] bg-[#141413] p-6 text-[#FAF8F4]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase tracking-wider text-[#FF4F1F]">
              <Users className="h-4 w-4" />
              <span>HOW TO OBSERVE IN A BUSY MULTIGRADE ROOM WITHOUT LOSING CLASS ORDER [S1:p137, S3:p29]</span>
            </div>
            <p className="max-w-4xl text-xs leading-relaxed text-white/85">
              Pair your SBA <strong>Level III &amp; IV</strong> readers ("Achieves &amp; helps peers" [S1:p137]) as
              quiet Reading Buddies for younger groups at the blackboard corner while you call one child at a time
              to your desk for a 45-second calm observation. Tap <strong>"Verify &amp; Next Child →"</strong> to
              move seamlessly from a Balvatika card check to a Class 3 passage without touching settings.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              if (nextQueueStudent) {
                onLaunchStudent(nextQueueStudent, targetClassId, mgRoster);
              } else {
                onLaunchStage(0, targetClassId, mgRoster);
              }
            }}
            className="inline-flex items-center gap-2 rounded-full bg-[#FF4F1F] px-5 py-3 text-xs font-semibold text-white transition hover:bg-[#e14114]"
          >
            <BookOpen className="h-4 w-4" />
            <span>Start Multigrade Queue →</span>
          </button>
        </div>
      </div>
    </div>
  );
};
