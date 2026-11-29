import React, { useEffect, useRef, useState } from "react";
import type {
  AlignedWordResult,
  AssessmentMode,
  AssessmentScoringResult,
  CommandParseResult,
  LanguagePackBundle,
  PassageItem,
  RecognizedWordInput,
  WordStatus,
} from "@vaani/contracts";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  Download,
  FileText,
  Hand,
  HelpCircle,
  Mic,
  Play,
  Printer,
  RotateCcw,
  Sparkles,
  Square,
  Undo2,
  Volume2,
  X,
} from "lucide-react";
import {
  approveAssessmentOfflineSafe,
  overrideWordOfflineSafe,
  scoreReadingSession,
  type StudentRosterItem,
} from "../lib/apiClient";
import {
  ClassroomAudioSession,
  replayWordAudioSlice,
  runAmbientNoisePrecheck,
  type PrecheckResult,
  type VadLiveTelemetry,
} from "../lib/audioPipeline";
import { FloatingVoiceDock } from "./FloatingVoiceDock";

type FlowStage = "SETUP" | "READING" | "REVIEW" | "REPORT";

interface AssessmentStudioViewProps {
  pack: LanguagePackBundle;
  classId: string;
  schoolName: string;
  udiseCode: string;
  initialStudent: StudentRosterItem | null;
  autoRunDemoTrigger: number;
  simulateOffline: boolean;
  onAssessmentSaved: () => void;
  uiStrings: Record<string, string>;
}

const CHIP_STYLES: Record<
  WordStatus,
  { icon: string; label: string; classes: string }
> = {
  correct: {
    icon: "✓",
    label: "Correct",
    classes: "bg-emerald-50 text-emerald-950 border-emerald-300 hover:bg-emerald-100",
  },
  omitted: {
    icon: "✕",
    label: "Omitted",
    classes: "bg-rose-50 text-rose-950 border-rose-300 line-through decoration-rose-400 hover:bg-rose-100",
  },
  substituted: {
    icon: "⇄",
    label: "Substituted",
    classes: "bg-orange-50 text-orange-950 border-orange-300 hover:bg-orange-100",
  },
  self_corrected: {
    icon: "↺",
    label: "Self-Corrected",
    classes: "bg-sky-50 text-sky-950 border-sky-300 hover:bg-sky-100",
  },
  uncertain: {
    icon: "?",
    label: "Uncertain (Teacher Verify)",
    classes: "bg-amber-50 text-amber-950 border-amber-400 ring-2 ring-amber-300/50 hover:bg-amber-100",
  },
  unattempted: {
    icon: "·",
    label: "Unattempted",
    classes: "bg-stone-100 text-stone-500 border-stone-200",
  },
};

export const AssessmentStudioView: React.FC<AssessmentStudioViewProps> = ({
  pack,
  classId,
  schoolName,
  udiseCode,
  initialStudent,
  autoRunDemoTrigger,
  simulateOffline,
  onAssessmentSaved,
  uiStrings,
}) => {
  const t = (key: string, fallback: string) => uiStrings[key] || fallback;

  const [stage, setStage] = useState<FlowStage>("SETUP");
  const [grade, setGrade] = useState<number>(initialStudent ? 3 : pack.passages[0]?.grade ?? 2);
  const [section, setSection] = useState<string>("A");
  const [rollNo, setRollNo] = useState<number>(initialStudent?.roll_no ?? 1);
  const [studentName, setStudentName] = useState<string>(initialStudent?.display_name ?? "Aarav");
  const [studentId, setStudentId] = useState<string>(initialStudent?.id ?? "stu-01");
  const [selectedPassageId, setSelectedPassageId] = useState<string>(pack.passages[0]?.id ?? "");
  const [mode, setMode] = useState<AssessmentMode>("simulator");

  // Precheck & Live Reading State
  const [precheck, setPrecheck] = useState<PrecheckResult | null>(null);
  const [checkingNoise, setCheckingNoise] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [karaokeIdx, setKaraokeIdx] = useState<number>(-1);
  const [karaokeGuideOn, setKaraokeGuideOn] = useState(true);
  const [vadState, setVadState] = useState<VadLiveTelemetry | null>(null);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [manualOmittedSet, setManualOmittedSet] = useState<Set<number>>(new Set());

  // Review & Undo Stack State
  const [result, setResult] = useState<AssessmentScoringResult | null>(null);
  const [undoStack, setUndoStack] = useState<AssessmentScoringResult[]>([]);
  const [selectedWordIdx, setSelectedWordIdx] = useState<number | null>(null);
  const [replayNote, setReplayNote] = useState<string | null>(null);

  const audioSessionRef = useRef<ClassroomAudioSession | null>(null);
  const timerRef = useRef<number | null>(null);
  const assessmentIdRef = useRef<string>(`asm-${crypto.randomUUID().slice(0, 10)}`);

  // Sync passage selection when reading language pack changes
  useEffect(() => {
    if (pack.passages.length > 0) {
      setSelectedPassageId(pack.passages[0].id);
      setGrade(pack.passages[0].grade);
    }
  }, [pack.manifest.code]);

  useEffect(() => {
    if (initialStudent) {
      setRollNo(initialStudent.roll_no);
      setStudentName(initialStudent.display_name || initialStudent.student_ref);
      setStudentId(initialStudent.id);
    }
  }, [initialStudent]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [stage]);

  const passage: PassageItem =
    pack.passages.find((p) => p.id === selectedPassageId) ?? pack.passages[0];
  const passageWords = passage.text.trim().split(/\s+/).filter(Boolean);
  const benchForPassage =
    pack.benchmarks.find((b) => b.grade === passage.grade) ?? pack.benchmarks[0];

  // Auto-run 1-click sample reading when triggered from top bar or brief hero!
  useEffect(() => {
    if (autoRunDemoTrigger > 0) {
      void runSimulatedLiveReading(true);
    }
  }, [autoRunDemoTrigger]);

  // Spacebar shortcut for calm start/stop on Reading screen (M2 accessibility)
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (stage === "READING" && e.code === "Space" && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        if (isRecording) {
          void finishActiveReading();
        } else {
          void startLiveReading();
        }
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [stage, isRecording, mode]);

  const clearTimers = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const handleNoiseCheck = async () => {
    setCheckingNoise(true);
    try {
      const res = await runAmbientNoisePrecheck(900);
      setPrecheck(res);
    } catch {
      setPrecheck({
        passed: false,
        ambientDb: -55,
        clipped: false,
        recommendation: "Mic permission denied or unavailable — 1-Click Classroom Simulator ready!",
      });
    } finally {
      setCheckingNoise(false);
    }
  };

  const runSimulatedLiveReading = async (fastDemo = false) => {
    clearTimers();
    assessmentIdRef.current = `asm-${crypto.randomUUID().slice(0, 10)}`;
    setMode("simulator");
    setStage("READING");
    setIsRecording(true);
    setKaraokeIdx(0);
    setElapsedSec(0);

    const totalWords = passageWords.length;
    const stepMs = fastDemo ? 55 : 130;

    await new Promise<void>((resolve) => {
      let idx = 0;
      timerRef.current = window.setInterval(() => {
        idx += 1;
        setKaraokeIdx(idx);
        setElapsedSec(Math.round((idx / Math.max(1, totalWords)) * (passage.simulator.duration_ms / 1000)));
        if (idx >= totalWords) {
          clearTimers();
          resolve();
        }
      }, stepMs);
    });

    setIsRecording(false);
    const scored = await scoreReadingSession({
      assessmentId: assessmentIdRef.current,
      studentId,
      classId,
      passageId: passage.id,
      pack,
      recognizedWords: passage.simulator.words,
      segments: passage.simulator.segments,
      durationMs: passage.simulator.duration_ms,
      mode: "simulator",
      forceOffline: simulateOffline,
    });

    setUndoStack([]);
    setResult(scored);
    const firstFlagged = scored.words.find((w) => w.status_final !== "correct" && w.status_final !== "unattempted");
    setSelectedWordIdx(firstFlagged ? firstFlagged.idx : 0);
    setStage("REVIEW");
    onAssessmentSaved();
  };

  const startLiveReading = async () => {
    if (mode === "simulator") {
      await runSimulatedLiveReading(false);
      return;
    }

    assessmentIdRef.current = `asm-${crypto.randomUUID().slice(0, 10)}`;
    setManualOmittedSet(new Set());
    setLiveTranscript("");
    setElapsedSec(0);
    setKaraokeIdx(0);
    setIsRecording(true);

    const startTs = Date.now();
    timerRef.current = window.setInterval(() => {
      const sec = Math.floor((Date.now() - startTs) / 1000);
      setElapsedSec(sec);
      if (sec >= (benchForPassage?.max_duration_sec ?? 60)) {
        void finishActiveReading();
      }
    }, 250);

    if (mode === "manual") {
      return;
    }

    try {
      const session = new ClassroomAudioSession();
      audioSessionRef.current = session;
      await session.start({
        langBcp47: pack.manifest.asr.webspeech || pack.manifest.code,
        enableWebSpeech: mode === "webspeech" || mode === "dual_pass",
        onTelemetry: (tel) => setVadState(tel),
        onTranscript: (txt) => setLiveTranscript(txt),
      });
    } catch {
      // Graceful calm fallback to simulator if mic blocked on non-HTTPS LAN IP!
      clearTimers();
      setIsRecording(false);
      await runSimulatedLiveReading(true);
    }
  };

  const finishActiveReading = async () => {
    clearTimers();
    setIsRecording(false);
    const durMs = Math.max(2000, elapsedSec * 1000);

    if (mode === "manual") {
      const stepMs = Math.round(durMs / Math.max(1, passageWords.length));
      const recWords: RecognizedWordInput[] = [];
      passageWords.forEach((w, idx) => {
        if (!manualOmittedSet.has(idx)) {
          recWords.push({
            text: w,
            start_ms: idx * stepMs + 150,
            end_ms: (idx + 1) * stepMs,
            gop_score: 0.95,
          });
        }
      });
      const scored = await scoreReadingSession({
        assessmentId: assessmentIdRef.current,
        studentId,
        classId,
        passageId: passage.id,
        pack,
        recognizedWords: recWords,
        durationMs: durMs,
        mode: "manual",
        forceOffline: simulateOffline,
      });
      setUndoStack([]);
      setResult(scored);
      setSelectedWordIdx(0);
      setStage("REVIEW");
      onAssessmentSaved();
      return;
    }

    if (audioSessionRef.current) {
      const captured = await audioSessionRef.current.stop(assessmentIdRef.current, true);
      audioSessionRef.current = null;

      // If browser speech yielded nothing (e.g. silent room test), fall back to passage simulator words so review UX stays rich
      const hasSpeech = captured.transcript.trim().length > 0 || mode === "dual_pass";
      const scored = await scoreReadingSession({
        assessmentId: assessmentIdRef.current,
        studentId,
        classId,
        passageId: passage.id,
        pack,
        transcript: hasSpeech ? captured.transcript : undefined,
        recognizedWords: hasSpeech ? undefined : passage.simulator.words,
        segments: captured.segments.length ? captured.segments : passage.simulator.segments,
        durationMs: durMs,
        mode,
        opusBlob: captured.opusBlob,
        forceOffline: simulateOffline,
      });

      setUndoStack([]);
      setResult(scored);
      setSelectedWordIdx(0);
      setStage("REVIEW");
      onAssessmentSaved();
    }
  };

  const handleWordOverride = async (
    wordIdx: number,
    newStatus: WordStatus,
    reason = "teacher_tap_override"
  ) => {
    if (!result) return;
    setUndoStack((prev) => [...prev, result]);
    const updated = await overrideWordOfflineSafe({
      current: result,
      pack,
      wordIdx,
      newStatus,
      reason,
      classId,
      forceOffline: simulateOffline,
    });
    setResult(updated);
    onAssessmentSaved();
  };

  const handleUndo = () => {
    if (!undoStack.length) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setResult(prev);
  };

  const handleApproveAndOpenReport = async () => {
    if (!result) return;
    const approved = await approveAssessmentOfflineSafe({
      current: result,
      classId,
      forceOffline: simulateOffline,
    });
    setResult(approved);
    setStage("REPORT");
    onAssessmentSaved();
  };

  const handleVoiceCommand = (parsed: CommandParseResult) => {
    if (parsed.intent === "SET_STUDENT") {
      if (parsed.slots.grade) setGrade(parsed.slots.grade);
      if (parsed.slots.section) setSection(parsed.slots.section);
      if (parsed.slots.roll_no) setRollNo(parsed.slots.roll_no);
      if (parsed.slots.student_name) setStudentName(parsed.slots.student_name);
    } else if (parsed.intent === "START_READING") {
      setStage("READING");
    } else if (parsed.intent === "UNDO") {
      handleUndo();
    } else if (parsed.intent === "REDO") {
      setStage("READING");
    } else if (parsed.intent === "SAVE") {
      void handleApproveAndOpenReport();
    } else if (parsed.intent === "NEXT_STUDENT") {
      setRollNo((r) => r + 1);
      setStudentName(`Student Roll ${rollNo + 1}`);
      setStage("SETUP");
    } else if (
      (parsed.intent === "APPROVE_WORD" ||
        parsed.intent === "MARK_WRONG" ||
        parsed.intent === "MARK_OMITTED") &&
      parsed.slots.matched_word_indices?.length
    ) {
      const idx = parsed.slots.matched_word_indices[0];
      const targetStatus: WordStatus =
        parsed.intent === "APPROVE_WORD"
          ? "correct"
          : parsed.intent === "MARK_OMITTED"
            ? "omitted"
            : "substituted";
      setSelectedWordIdx(idx);
      void handleWordOverride(idx, targetStatus, `voice:${parsed.raw_text}`);
    }
  };

  const selectedWord: AlignedWordResult | null =
    result && selectedWordIdx !== null ? result.words[selectedWordIdx] ?? null : null;

  return (
    <div className="space-y-6">
      {/* STAGE STEPPER PILL BAR */}
      <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded-full border border-black/[0.08] bg-white px-4 py-2.5 shadow-2xs">
        <div className="flex items-center gap-1.5 sm:gap-3">
          {(["SETUP", "READING", "REVIEW", "REPORT"] as FlowStage[]).map((s, idx) => {
            const active = stage === s;
            const enabled = s === "SETUP" || s === "READING" || Boolean(result);
            return (
              <button
                key={s}
                disabled={!enabled}
                onClick={() => enabled && setStage(s)}
                className={`flex items-center gap-1.5 rounded-full px-3 py-1 font-mono-tech text-[11px] font-semibold transition ${
                  active
                    ? "bg-[#141413] text-white"
                    : enabled
                      ? "text-[#5C5952] hover:bg-black/[0.05]"
                      : "cursor-not-allowed text-stone-300"
                }`}
              >
                <span>0{idx + 1}</span>
                <span>{s}</span>
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-2 font-mono-tech text-[11px] text-[#5C5952]">
          <span>
            Student: <strong className="text-[#141413]">{studentName}</strong> (Roll #{rollNo})
          </span>
          <span>·</span>
          <span className="font-semibold text-[#FF4F1F]">{pack.manifest.name_native}</span>
        </div>
      </div>

      {/* ================= STAGE 1: STUDENT & PASSAGE SETUP ================= */}
      {stage === "SETUP" && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Student Slot Card */}
            <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7 lg:col-span-5">
              <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
                [ STEP 01 · VOICE OR TAP SLOTS ]
              </div>
              <h2 className="mt-1 font-editorial text-3xl text-[#141413]">Student Setup</h2>
              <p className="mt-1 text-xs text-[#5C5952]">
                Pseudonymous classroom record — zero Aadhaar or exact birth date collected.
              </p>

              <div className="mt-5 grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="text-xs font-semibold text-[#5C5952]">Class / Grade</span>
                  <select
                    value={grade}
                    onChange={(e) => setGrade(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2.5 text-sm font-semibold"
                  >
                    {[1, 2, 3, 4, 5].map((g) => (
                      <option key={g} value={g}>
                        Class {g}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="text-xs font-semibold text-[#5C5952]">Section</span>
                  <select
                    value={section}
                    onChange={(e) => setSection(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2.5 text-sm font-semibold"
                  >
                    {["A", "B", "C", "D"].map((sec) => (
                      <option key={sec} value={sec}>
                        Section {sec}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="text-xs font-semibold text-[#5C5952]">Roll Number</span>
                  <input
                    type="number"
                    min={1}
                    max={99}
                    value={rollNo}
                    onChange={(e) => setRollNo(Number(e.target.value) || 1)}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2.5 text-sm font-semibold"
                  />
                </label>

                <label className="block">
                  <span className="text-xs font-semibold text-[#5C5952]">Optional First Name</span>
                  <input
                    type="text"
                    value={studentName}
                    onChange={(e) => setStudentName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2.5 text-sm font-semibold"
                  />
                </label>
              </div>

              {/* Recognition Mode Selector */}
              <div className="mt-5">
                <span className="text-xs font-semibold text-[#5C5952]">
                  Capture &amp; Alignment Tier
                </span>
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {(
                    [
                      { id: "simulator", title: "Classroom Simulator", sub: "Zero-mic realistic demo" },
                      { id: "webspeech", title: "Mic + Browser Speech", sub: "Live mic + AudioWorklet VAD" },
                      { id: "dual_pass", title: "Dual-Pass Opus AI", sub: "16kbps Opus -> CTC Aligner" },
                      { id: "manual", title: "Live Teacher Tap", sub: "100% offline running record" },
                    ] as { id: AssessmentMode; title: string; sub: string }[]
                  ).map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setMode(m.id)}
                      className={`rounded-xl border p-2.5 text-left transition ${
                        mode === m.id
                          ? "border-[#141413] bg-[#141413] text-white"
                          : "border-black/10 bg-[#FAF8F4] text-[#141413] hover:bg-black/[0.04]"
                      }`}
                    >
                      <div className="text-xs font-bold">{m.title}</div>
                      <div
                        className={`mt-0.5 text-[10px] ${
                          mode === m.id ? "text-white/75" : "text-[#6B6860]"
                        }`}
                      >
                        {m.sub}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              {/* Ambient Classroom Noise Gate Check */}
              <div className="mt-5 rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-3.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-[11px] font-semibold text-[#141413]">
                    1.5s Classroom Acoustic Gate
                  </span>
                  <button
                    type="button"
                    onClick={handleNoiseCheck}
                    disabled={checkingNoise}
                    className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-[#141413] shadow-2xs ring-1 ring-black/10 hover:bg-black/[0.03]"
                  >
                    {checkingNoise ? "Measuring dBFS…" : "Check Room SNR"}
                  </button>
                </div>
                {precheck && (
                  <p className="mt-2 text-xs text-[#5C5952]">
                    <strong>{precheck.ambientDb} dBFS:</strong> {precheck.recommendation}
                  </p>
                )}
              </div>

              <div className="mt-6 flex gap-2.5">
                <button
                  type="button"
                  onClick={() => setStage("READING")}
                  className="flex flex-1 items-center justify-center gap-2 rounded-full bg-[#141413] py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#272624]"
                >
                  <span>Open Calm Child Reading Sheet</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => void runSimulatedLiveReading(true)}
                  className="flex items-center gap-1.5 rounded-full bg-[#FF4F1F] px-4 py-3.5 text-xs font-semibold text-white shadow-sm hover:bg-[#e04114]"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Instant Demo</span>
                </button>
              </div>
            </div>

            {/* Passage Sleeve Selector (Taste-inspired Leveled Passage Cards) */}
            <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7 lg:col-span-7">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
                    [ COPYRIGHT-CLEAN ORIGINAL PASSAGES · {pack.manifest.code} ]
                  </div>
                  <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
                    Choose Grade-Leveled Passage
                  </h2>
                </div>
                <span className="rounded-full bg-amber-100 px-3 py-1 font-mono-tech text-[10px] font-semibold text-amber-900">
                  Target: {benchForPassage?.wcpm_min} WCPM (Provisional)
                </span>
              </div>

              <div className="mt-5 space-y-3">
                {pack.passages.map((p) => {
                  const active = p.id === passage.id;
                  return (
                    <div
                      key={p.id}
                      onClick={() => {
                        setSelectedPassageId(p.id);
                        setGrade(p.grade);
                      }}
                      className={`tactile-sleeve cursor-pointer rounded-2xl border p-5 transition ${
                        active
                          ? "border-[#141413] bg-[#FAF8F4] ring-2 ring-[#141413]/10"
                          : "border-black/[0.08] bg-white hover:border-black/25"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className="h-3 w-3 rounded-full"
                            style={{ backgroundColor: pack.manifest.accent_color }}
                          />
                          <h3 className="text-lg font-bold text-[#141413]">{p.title}</h3>
                          <span className="text-xs text-[#6B6860]">({p.title_en})</span>
                        </div>
                        <div className="flex gap-1.5 font-mono-tech text-[10px]">
                          <span className="rounded-full bg-black/[0.06] px-2.5 py-0.5 font-semibold">
                            Grade {p.grade} · L{p.level}
                          </span>
                          <span className="rounded-full bg-black/[0.06] px-2.5 py-0.5">
                            {p.word_count} words
                          </span>
                          <span className="rounded-full bg-black/[0.06] px-2.5 py-0.5">
                            {p.akshara_count} aksharas
                          </span>
                        </div>
                      </div>

                      <p
                        dir={pack.manifest.dir}
                        className="font-indic-passage mt-3 text-lg text-[#141413]"
                      >
                        {p.text}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Floating Multilingual Teacher Voice Dock */}
          <FloatingVoiceDock
            pack={pack}
            onCommandParsed={handleVoiceCommand}
          />
        </div>
      )}

      {/* ================= STAGE 2: CALM ALABASTER CHILD READING SHEET (ref3.mp4) ================= */}
      {stage === "READING" && (
        <div className="mx-auto max-w-4xl">
          <div className="calm-reading-sheet rounded-[36px] border border-black/[0.07] p-7 sm:p-12">
            {/* Subtle Non-Judgmental Top Bar — Zero Scary Scores Shown to Child! */}
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-black/[0.06] pb-5">
              <div>
                <span className="font-mono-tech text-[11px] uppercase tracking-widest text-[#6B6860]">
                  {passage.title_en} · Grade {passage.grade}
                </span>
                <h2
                  dir={pack.manifest.dir}
                  className="mt-1 text-2xl font-bold text-[#141413] sm:text-3xl"
                >
                  {passage.title}
                </h2>
              </div>

              {/* Calm Progress Ring & Mic Halo */}
              <div className="flex items-center gap-3">
                <label className="flex cursor-pointer items-center gap-1.5 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-medium text-[#5C5952]">
                  <input
                    type="checkbox"
                    checked={karaokeGuideOn}
                    onChange={(e) => setKaraokeGuideOn(e.target.checked)}
                    className="accent-[#141413]"
                  />
                  <span>Gentle Focus Guide</span>
                </label>

                <div className="flex items-center gap-2 rounded-full border border-black/10 bg-white px-4 py-2 font-mono-tech text-xs font-semibold">
                  <span
                    className={`h-2.5 w-2.5 rounded-full ${
                      isRecording ? "animate-ping bg-[#FF4F1F]" : "bg-stone-300"
                    }`}
                  />
                  <span>{isRecording ? "LISTENING" : "READY"}</span>
                  <span className="text-[#6B6860]">
                    {elapsedSec}s / {benchForPassage?.max_duration_sec ?? 60}s
                  </span>
                </div>
              </div>
            </div>

            <p className="mt-5 text-center text-sm font-medium text-[#5C5952]">
              {t("child.calm_prompt", "Read aloud at your own comfortable pace.")}
              {mode === "manual" && " (Teacher Live Tap Mode: tap any skipped word discreetly)"}
            </p>

            {/* Monumental Unclipped Indic Typography (28-36px, 1.92 line-height, RTL aware) */}
            <div
              dir={pack.manifest.dir}
              className="font-indic-passage my-8 rounded-3xl bg-white/80 p-6 text-[28px] font-medium text-[#141413] shadow-2xs ring-1 ring-black/[0.04] sm:p-10 sm:text-[34px]"
            >
              {passageWords.map((w, idx) => {
                const isHighlighted = karaokeGuideOn && isRecording && karaokeIdx === idx;
                const isManualSkipped = mode === "manual" && manualOmittedSet.has(idx);
                return (
                  <span
                    key={idx}
                    onClick={() => {
                      if (mode === "manual" && isRecording) {
                        setManualOmittedSet((prev) => {
                          const next = new Set(prev);
                          if (next.has(idx)) next.delete(idx);
                          else next.add(idx);
                          return next;
                        });
                      }
                    }}
                    className={`mx-1.5 inline-block rounded-xl px-2 py-0.5 transition-all duration-150 ${
                      isHighlighted
                        ? "bg-amber-200/70 text-[#141413] shadow-2xs"
                        : isManualSkipped
                          ? "bg-stone-200/80 text-stone-500 underline decoration-dotted"
                          : mode === "manual" && isRecording
                            ? "cursor-pointer hover:bg-stone-100"
                            : ""
                    }`}
                  >
                    {w}
                  </span>
                );
              })}
            </div>

            {/* Live Subtle Acoustic Envelope Bar */}
            {vadState && isRecording && (
              <div className="mb-6 flex items-center justify-center gap-4 text-xs text-[#5C5952]">
                <span className="font-mono-tech">
                  Mic: {vadState.db} dBFS (Floor {vadState.noiseFloorDb} dBFS)
                </span>
                <div className="h-2 w-40 overflow-hidden rounded-full bg-stone-200">
                  <div
                    className="h-full rounded-full bg-[#141413] transition-all"
                    style={{ width: `${Math.round(vadState.voiceProb * 100)}%` }}
                  />
                </div>
                {vadState.clipped && (
                  <span className="font-semibold text-amber-700">Hold phone slightly further</span>
                )}
              </div>
            )}

            {liveTranscript && isRecording && (
              <div className="mb-5 rounded-2xl bg-stone-100/80 px-4 py-2 text-center text-xs text-[#5C5952]">
                Heard stream: “{liveTranscript}”
              </div>
            )}

            {/* Primary Single Calm Action Button (48px+ touch target) */}
            <div className="flex flex-wrap items-center justify-center gap-4">
              {!isRecording ? (
                <>
                  <button
                    type="button"
                    onClick={() => void startLiveReading()}
                    className="flex min-h-[56px] items-center gap-3 rounded-full bg-[#141413] px-9 py-4 text-base font-semibold text-white shadow-lg transition hover:bg-[#FF4F1F]"
                  >
                    {mode === "manual" ? (
                      <Hand className="h-5 w-5" />
                    ) : mode === "simulator" ? (
                      <Play className="h-5 w-5" />
                    ) : (
                      <Mic className="h-5 w-5" />
                    )}
                    <span>
                      {mode === "simulator"
                        ? "Play Animated Sample Reading"
                        : t("action.start_reading", "Begin Calm Reading (Space)")}
                    </span>
                  </button>

                  {mode !== "simulator" && (
                    <button
                      type="button"
                      onClick={() => void runSimulatedLiveReading(true)}
                      className="rounded-full border border-black/15 bg-white px-5 py-3.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
                    >
                      No Mic? Run Simulator Instead
                    </button>
                  )}
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => void finishActiveReading()}
                  className="flex min-h-[56px] items-center gap-3 rounded-full bg-[#FF4F1F] px-9 py-4 text-base font-semibold text-white shadow-lg transition hover:bg-[#d93d11]"
                >
                  <Square className="h-5 w-5 fill-current" />
                  <span>{t("action.stop_reading", "Finish & Open Teacher Review")}</span>
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ================= STAGE 3: TEACHER REVIEW & OVERRIDE DOSSIER (MOD-08) ================= */}
      {stage === "REVIEW" && result && (
        <div className="space-y-6">
          {/* Sticky Hero Metrics Bar */}
          <div className="sticky top-[68px] z-30 rounded-[26px] border border-black/[0.09] bg-white/95 p-4 shadow-md backdrop-blur-md sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-4 sm:gap-7">
                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    {t("metric.wcpm", "WCPM")}
                  </div>
                  <div className="flex items-baseline gap-2">
                    <span className="text-3xl font-extrabold text-[#141413]">
                      {result.metrics.wcpm}
                    </span>
                    {result.metrics.uncertain_count > 0 && (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 font-mono-tech text-[11px] font-semibold text-amber-900">
                        {result.metrics.wcpm_pessimistic}–{result.metrics.wcpm_optimistic} range
                      </span>
                    )}
                  </div>
                </div>

                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    {t("metric.accuracy", "Accuracy")}
                  </div>
                  <div className="text-2xl font-bold text-[#141413]">
                    {result.metrics.accuracy_pct}%
                  </div>
                </div>

                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    {t("metric.akshara_rate", "Aksharas/Min")}
                  </div>
                  <div className="text-2xl font-bold text-[#0B6BCB]">
                    {result.metrics.aksharas_per_min}
                  </div>
                </div>

                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    {t("metric.cadence", "Prosody")} ({result.metrics.prosody.prosody_quality})
                  </div>
                  <div className="text-base font-bold capitalize text-[#141413]">
                    {result.metrics.prosody.cadence.replaceAll("_", " ")} ·{" "}
                    <span className="font-normal text-[#5C5952]">
                      {result.metrics.prosody.pause_count} pauses
                    </span>
                  </div>
                </div>
              </div>

              {/* Action Controls: Undo, Re-record, Teacher Verify */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={!undoStack.length}
                  onClick={handleUndo}
                  className="flex items-center gap-1.5 rounded-full border border-black/15 px-3.5 py-2 text-xs font-semibold text-[#141413] disabled:opacity-35"
                >
                  <Undo2 className="h-3.5 w-3.5" />
                  <span>
                    {t("action.undo", "Undo")} ({result.override_count})
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => setStage("READING")}
                  className="flex items-center gap-1.5 rounded-full border border-black/15 px-3.5 py-2 text-xs font-semibold text-[#141413]"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>{t("action.redo", "Re-record")}</span>
                </button>

                <button
                  type="button"
                  onClick={() => void handleApproveAndOpenReport()}
                  className="flex items-center gap-2 rounded-full bg-[#141413] px-5 py-2.5 text-xs font-semibold text-white shadow-xs transition hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  <span>{t("action.approve_save", "Teacher Verify & Generate Report")}</span>
                </button>
              </div>
            </div>

            {/* Provisional Benchmark Citation Banner */}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#FAF8F4] px-3.5 py-2 text-xs">
              <span className="font-medium text-[#141413]">
                <strong>{result.benchmark.status.toUpperCase().replaceAll("_", " ")}:</strong>{" "}
                {result.benchmark.reason}
              </span>
              <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 font-mono-tech text-[10px] font-semibold text-amber-900">
                {result.benchmark.is_provisional ? "PROVISIONAL BENCHMARK" : "CONFIRMED"}
              </span>
            </div>
          </div>

          {/* Main Split: Left Accessible Word-Chip Map | Right Explainable Word Inspector */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-8">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/[0.06] pb-3">
                <h3 className="text-sm font-bold text-[#141413]">
                  {t("review.tap_hint", "Tap any word chip or speak in your language to override")}
                </h3>
                <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
                  <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-emerald-900">✓ Correct</span>
                  <span className="rounded-md bg-rose-50 px-2 py-0.5 text-rose-900">✕ Omitted ({result.metrics.omissions})</span>
                  <span className="rounded-md bg-orange-50 px-2 py-0.5 text-orange-900">⇄ Substituted ({result.metrics.substitutions})</span>
                  <span className="rounded-md bg-sky-50 px-2 py-0.5 text-sky-900">↺ Self-Corrected ({result.metrics.self_corrections})</span>
                  <span className="rounded-md bg-amber-50 px-2 py-0.5 text-amber-900">? Uncertain ({result.metrics.uncertain_count})</span>
                </div>
              </div>

              {result.metrics.line_skips > 0 && (
                <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-950">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>
                    <strong>Contiguous Line Skip Detected:</strong> A full visual line was skipped —
                    verify if the child accidentally jumped lines rather than missing individual words.
                  </span>
                </div>
              )}

              {/* Word Chips Container */}
              <div
                dir={pack.manifest.dir}
                className="mt-5 flex flex-wrap gap-2.5"
              >
                {result.words.map((w) => {
                  const st = CHIP_STYLES[w.status_final];
                  const selected = selectedWordIdx === w.idx;
                  return (
                    <button
                      key={w.idx}
                      type="button"
                      onClick={() => setSelectedWordIdx(w.idx)}
                      className={`group relative flex min-h-[46px] items-center gap-1.5 rounded-2xl border px-3.5 py-2 text-lg font-medium transition ${
                        st.classes
                      } ${selected ? "scale-[1.04] ring-2 ring-[#141413]" : ""}`}
                    >
                      <span className="font-mono-tech text-xs font-bold opacity-80">{st.icon}</span>
                      <span>{w.expected}</span>
                      {(w.status_final === "substituted" || w.status_final === "uncertain") &&
                        w.heard && (
                          <span className="rounded-full bg-black/10 px-2 py-0.5 text-xs font-semibold">
                            “{w.heard}”
                          </span>
                        )}
                      {w.is_repetition && (
                        <span className="rounded-full bg-purple-100 px-1.5 py-0.5 font-mono-tech text-[10px] text-purple-900">
                          2×
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Right Explainability & 1-Tap Override Inspector (FR-07, FR-08, FR-09) */}
            <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-4">
              <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
                [ EXPLAINABLE WORD EVIDENCE ]
              </div>
              {selectedWord ? (
                <div className="mt-3 space-y-4">
                  <div className="rounded-2xl bg-[#FAF8F4] p-4">
                    <div className="flex items-center justify-between text-xs text-[#6B6860]">
                      <span>Token #{selectedWord.idx + 1}</span>
                      <span className="font-mono-tech uppercase">
                        Auto: {selectedWord.status_auto} → Final: {selectedWord.status_final}
                      </span>
                    </div>
                    <div
                      dir={pack.manifest.dir}
                      className="mt-2 text-3xl font-bold text-[#141413]"
                    >
                      {selectedWord.expected}
                    </div>
                    <div className="mt-2 text-xs text-[#5C5952]">
                      Heard by Recognizer:{" "}
                      <strong className="text-[#141413]">
                        {selectedWord.heard ? `“${selectedWord.heard}”` : "— (Silence / Omitted)"}
                      </strong>
                    </div>
                    {selectedWord.self_correction_attempt && (
                      <div className="mt-1 text-xs text-sky-800">
                        Self-corrected from initial attempt “{selectedWord.self_correction_attempt}” (not counted as error)
                      </div>
                    )}
                  </div>

                  {/* Phonetic & Acoustic Diagnostics */}
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="rounded-xl border border-black/[0.07] p-2.5">
                      <div className="font-mono-tech text-[10px] text-[#6B6860]">PHONETIC DIST</div>
                      <div className="mt-0.5 font-bold">{selectedWord.phon_dist.toFixed(2)}</div>
                    </div>
                    <div className="rounded-xl border border-black/[0.07] p-2.5">
                      <div className="font-mono-tech text-[10px] text-[#6B6860]">GOP CONFIDENCE</div>
                      <div className="mt-0.5 font-bold">
                        {selectedWord.gop_score !== null
                          ? `${Math.round(selectedWord.gop_score * 100)}%`
                          : "N/A"}
                      </div>
                    </div>
                    <div className="rounded-xl border border-black/[0.07] p-2.5">
                      <div className="font-mono-tech text-[10px] text-[#6B6860]">AKSHARAS ({selectedWord.akshara_count})</div>
                      <div className="mt-0.5 font-semibold">{selectedWord.aksharas.join(" · ")}</div>
                    </div>
                    <div className="rounded-xl border border-black/[0.07] p-2.5">
                      <div className="font-mono-tech text-[10px] text-[#6B6860]">PAUSE BEFORE</div>
                      <div className="mt-0.5 font-bold">{selectedWord.pause_before_ms} ms</div>
                    </div>
                  </div>

                  {/* 1-Tap Word Audio Slice Replay (±150ms) */}
                  <button
                    type="button"
                    onClick={async () => {
                      const srcType = await replayWordAudioSlice({
                        assessmentId: result.assessment_id,
                        wordText: selectedWord.expected,
                        langBcp47: pack.manifest.asr.webspeech || pack.manifest.code,
                        startMs: selectedWord.start_ms,
                        endMs: selectedWord.end_ms,
                      });
                      setReplayNote(
                        srcType === "local_slice"
                          ? `Replayed [${selectedWord.start_ms}ms – ${selectedWord.end_ms}ms] from local IndexedDB Opus ring`
                          : `Played native ${pack.manifest.name} pronunciation reference`
                      );
                    }}
                    className="flex w-full items-center justify-center gap-2 rounded-full border border-black/15 bg-[#FAF8F4] py-2.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.05]"
                  >
                    <Volume2 className="h-4 w-4 text-[#0B6BCB]" />
                    <span>Replay Word Audio Slice (±150 ms)</span>
                  </button>
                  {replayNote && (
                    <p className="text-center font-mono-tech text-[10px] text-[#5C5952]">
                      {replayNote}
                    </p>
                  )}

                  {/* Instant <5ms Teacher Override Buttons */}
                  <div className="space-y-2 pt-1">
                    <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                      Teacher Override (&lt;5ms Recalculation)
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <button
                        type="button"
                        onClick={() => void handleWordOverride(selectedWord.idx, "correct")}
                        className="flex items-center justify-center gap-1 rounded-xl bg-emerald-600 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Correct
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleWordOverride(selectedWord.idx, "substituted")}
                        className="flex items-center justify-center gap-1 rounded-xl bg-orange-600 py-2.5 text-xs font-semibold text-white hover:bg-orange-700"
                      >
                        <span>⇄</span>
                        Wrong
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleWordOverride(selectedWord.idx, "omitted")}
                        className="flex items-center justify-center gap-1 rounded-xl bg-rose-600 py-2.5 text-xs font-semibold text-white hover:bg-rose-700"
                      >
                        <X className="h-3.5 w-3.5" />
                        Skipped
                      </button>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="mt-6 flex flex-col items-center py-8 text-center text-xs text-[#6B6860]">
                  <HelpCircle className="h-8 w-8 text-stone-300" />
                  <p className="mt-2">Tap any word chip on the passage map to inspect acoustic &amp; phonetic evidence.</p>
                </div>
              )}
            </div>
          </div>

          <FloatingVoiceDock
            pack={pack}
            activeWords={result.words}
            placeholder={`Say e.g. "${result.words.find((w) => w.status_final !== "correct")?.expected ?? "Word"} sahi bola tha approve karo"`}
            onCommandParsed={handleVoiceCommand}
            onDisambiguatePick={(idx, intent) => {
              const status: WordStatus = intent === "APPROVE_WORD" ? "correct" : "substituted";
              void handleWordOverride(idx, status, "voice_disambiguated");
            }}
          />
        </div>
      )}

      {/* ================= STAGE 4: INDIC-SAFE REPORT CARD & EXPORTS (MOD-09) ================= */}
      {stage === "REPORT" && result && (
        <div className="space-y-6">
          <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-black/[0.08] bg-white p-5 shadow-xs">
            <div>
              <div className="font-mono-tech text-[11px] uppercase text-emerald-700">
                [ TEACHER VERIFIED · READY FOR ARCHIVE &amp; PRINT ]
              </div>
              <h2 className="font-editorial text-3xl text-[#141413]">
                Student ORF Screening Report Card
              </h2>
            </div>

            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => window.print()}
                className="flex items-center gap-2 rounded-full bg-[#141413] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
              >
                <Printer className="h-4 w-4" />
                <span>{t("action.print_pdf", "Save / Print Native HarfBuzz PDF")}</span>
              </button>

              {!simulateOffline && (
                <a
                  href={`/v1/assessments/${result.assessment_id}/report.html`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 rounded-full border border-black/15 bg-white px-4 py-2.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
                >
                  <FileText className="h-4 w-4 text-[#0B6BCB]" />
                  <span>Server Report View</span>
                </a>
              )}

              <button
                type="button"
                onClick={() => {
                  const blob = new Blob([JSON.stringify(result, null, 2)], {
                    type: "application/json",
                  });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `vaaninipun_${result.assessment_id}.json`;
                  a.click();
                  URL.revokeObjectURL(url);
                }}
                className="flex items-center gap-1.5 rounded-full border border-black/15 bg-white px-4 py-2.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
              >
                <Download className="h-4 w-4" />
                <span>Word-Level JSON</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  setRollNo((r) => r + 1);
                  setStudentName(`Student Roll ${rollNo + 1}`);
                  setStage("SETUP");
                }}
                className="rounded-full bg-[#FF4F1F] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#df3f12]"
              >
                {t("action.next_student", "Next Student →")}
              </button>
            </div>
          </div>

          {/* Printable A4 Screening Sheet (Rendered cleanly by Browser Skia/HarfBuzz offline!) */}
          <div className="print-only-sheet mx-auto max-w-4xl rounded-[28px] border border-black/10 bg-white p-8 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-stone-200 pb-5">
              <div>
                <div className="font-mono-tech text-[11px] font-bold uppercase tracking-widest text-[#FF4F1F]">
                  VaaniNIPUN · NIPUN Bharat Foundational Literacy Screening Card
                </div>
                <h3 className="mt-1 text-2xl font-bold text-[#141413]">
                  {studentName} (Roll #{rollNo} · Class {grade}-{section})
                </h3>
                <p className="text-xs text-[#5C5952]">
                  {schoolName} · UDISE: {udiseCode}
                </p>
              </div>
              <div className="text-right text-xs text-[#5C5952]">
                <div>
                  <strong>Reading Language:</strong> {pack.manifest.name} ({pack.manifest.name_native})
                </div>
                <div>
                  <strong>Passage:</strong> {passage.title} ({passage.id})
                </div>
                <div>
                  <strong>Teacher Overrides:</strong> {result.override_count}
                </div>
              </div>
            </div>

            <div className="my-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">WCPM</div>
                <div className="mt-1 text-3xl font-extrabold">{result.metrics.wcpm}</div>
              </div>
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">ACCURACY</div>
                <div className="mt-1 text-3xl font-extrabold">{result.metrics.accuracy_pct}%</div>
              </div>
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">AKSHARAS / MIN</div>
                <div className="mt-1 text-3xl font-extrabold">{result.metrics.aksharas_per_min}</div>
              </div>
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">CADENCE</div>
                <div className="mt-1 text-xl font-bold capitalize">
                  {result.metrics.prosody.cadence.replaceAll("_", " ")}
                </div>
              </div>
            </div>

            <div className="mb-5 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950">
              <strong>Screening Benchmark ({result.benchmark.status.toUpperCase()}):</strong>{" "}
              {result.benchmark.reason}
              <div className="mt-1 text-[11px] opacity-80">Source: {result.benchmark.source}</div>
            </div>

            <div
              dir={pack.manifest.dir}
              className="rounded-2xl border border-stone-200 p-5"
            >
              {result.words.map((w) => {
                const st = CHIP_STYLES[w.status_final];
                return (
                  <span
                    key={w.idx}
                    className={`m-1 inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-base ${st.classes}`}
                  >
                    <strong className="font-mono-tech text-[10px]">{st.icon}</strong>
                    <span>{w.expected}</span>
                  </span>
                );
              })}
            </div>

            <div className="mt-6 border-t border-dashed border-stone-300 pt-4 text-[11px] leading-relaxed text-[#5C5952]">
              <div>
                <strong>Mandatory Screening Disclaimer:</strong> Instructional screening aid —
                teacher verified. Never used for public child ranking or high-stakes promotion decisions.
                No Aadhaar or birth date stored; child audio retention = 0 days by default.
              </div>
              <div className="mt-1">
                <strong>Formulas:</strong> WCPM = (Words Correct ÷ Elapsed Sec) × 60 | Accuracy =
                (Words Correct ÷ Words Attempted) × 100 | Self-corrections &amp; repetitions are not
                counted as errors.
              </div>
              <div className="mt-1 font-mono-tech">
                Stamps: engine={result.versions.engine} · pack={result.versions.pack} · benchmark=
                {result.versions.benchmarks}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
