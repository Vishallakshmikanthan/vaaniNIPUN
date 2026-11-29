import React, { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import type {
  AlignedWordResult,
  AssessmentMode,
  AssessmentScoringResult,
  BalvatikaChecklist,
  CommandParseResult,
  ComprehensionMark,
  ComprehensionResponseItem,
  ComprehensionResult,
  LanguagePackBundle,
  PassageItem,
  RecognizedWordInput,
  SbaProgressLevel,
  TeacherObservationNotes,
  WordStatus,
} from "@vaani/contracts";
import {
  AlertTriangle,
  ArrowRight,
  BookHeart,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  Hand,
  HelpCircle,
  MessageSquareHeart,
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
  selectNextUnseenPassage,
  updateComprehensionAndNotesOfflineSafe,
  type StudentRosterItem,
} from "../lib/apiClient";
import {
  fetchMergedSchoolPassages,
  fetchRubricSuggestion,
  saveRubricRatingOfflineSafe,
} from "../lib/schoolApi";
import {
  ClassroomAudioSession,
  hasLiveSpeechRecognitionSupport,
  replayWordAudioSlice,
  runAmbientNoisePrecheck,
  type PrecheckResult,
  type VadLiveTelemetry,
} from "../lib/audioPipeline";
import { FloatingVoiceDock } from "./FloatingVoiceDock";

type FlowStage = "READY" | "READING" | "UNDERSTANDING" | "OBSERVATION" | "REPORT";
type ManualTapMark = "correct" | "omitted" | "substituted" | "self_corrected";

interface AssessmentStudioViewProps {
  pack: LanguagePackBundle;
  classId: string;
  schoolName: string;
  udiseCode: string;
  activeStateCode: string;
  roster: StudentRosterItem[];
  initialStudent: StudentRosterItem | null;
  autoRunDemoTrigger: number;
  simulateOffline: boolean;
  onAssessmentSaved: () => void;
  onAdvanceToStudent?: (student: StudentRosterItem) => void;
  uiStrings: Record<string, string>;
}

const CHIP_STYLES: Record<WordStatus, { icon: string; label: string; classes: string }> = {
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
    label: "Self-Corrected (Not Error)",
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

const SBA_LEVELS: { id: SbaProgressLevel; label: string; desc: string }[] = [
  { id: "level_1", label: "Level I", desc: "Trying with teacher's support [S1:p137]" },
  { id: "level_2", label: "Level II", desc: "Achieves with teacher's support [S1:p137]" },
  { id: "level_3", label: "Level III", desc: "Achieves independently [S1:p137]" },
  { id: "level_4", label: "Level IV", desc: "Achieves & helps peers [S1:p137]" },
];

const GRADE_OPTIONS = [
  { value: 0, label: "Balvatika (Age 5–6)" },
  { value: 1, label: "Class 1 (Sentences · No WCPM)" },
  { value: 2, label: "Class 2 (Approx 45–60 WCPM)" },
  { value: 3, label: "Class 3 (≥60 WCPM + 3/4 Comp)" },
  { value: 4, label: "Class 4 (Catch-up Observation)" },
  { value: 5, label: "Class 5 (Catch-up Observation)" },
];

const STATUS_BADGE_STYLES: Record<string, string> = {
  within_reference: "bg-emerald-100 text-emerald-950 border-emerald-300",
  above_reference: "bg-sky-100 text-sky-950 border-sky-300",
  below_reference: "bg-amber-100 text-amber-950 border-amber-300",
  incomplete: "bg-orange-100 text-orange-950 border-orange-300",
  observation_only: "bg-stone-100 text-stone-800 border-stone-300",
};

function nextTapCycle(curr: ManualTapMark | undefined): ManualTapMark {
  if (!curr || curr === "correct") return "omitted";
  if (curr === "omitted") return "substituted";
  if (curr === "substituted") return "self_corrected";
  return "correct";
}

export const AssessmentStudioView: React.FC<AssessmentStudioViewProps> = ({
  pack,
  classId,
  schoolName,
  udiseCode,
  activeStateCode,
  roster,
  initialStudent,
  autoRunDemoTrigger,
  simulateOffline,
  onAssessmentSaved,
  onAdvanceToStudent,
  uiStrings,
}) => {
  const t = (key: string, fallback: string) => uiStrings[key] || fallback;
  const params = useParams<{ stage?: string }>();
  const navigate = useNavigate();
  const location = useLocation();

  const normalizeStageParam = (raw?: string): FlowStage => {
    const upper = (raw || "ready").toUpperCase();
    if (
      upper === "READY" ||
      upper === "READING" ||
      upper === "UNDERSTANDING" ||
      upper === "OBSERVATION" ||
      upper === "REPORT"
    ) {
      return upper;
    }
    return "READY";
  };

  const [stage, setStageState] = useState<FlowStage>(() => normalizeStageParam(params.stage));

  const setStage = (nextStage: FlowStage) => {
    setStageState(nextStage);
    const targetPath = `/assess/${nextStage.toLowerCase()}${location.search || ""}`;
    if (`${location.pathname}${location.search || ""}` !== targetPath) {
      navigate(targetPath);
    }
  };
  const queryParams = useMemo(() => new URLSearchParams(location.search), [location.search]);
  const urlStudentId = queryParams.get("student");
  const urlGradeParam = queryParams.get("grade");
  const urlPassageParam = queryParams.get("passage");
  const resolvedStudent = useMemo(
    () =>
      initialStudent ??
      (urlStudentId ? roster.find((s) => s.id === urlStudentId) ?? null : null),
    [initialStudent, urlStudentId, roster]
  );

  const initialGradeVal =
    resolvedStudent?.grade ??
    (urlGradeParam !== null && !Number.isNaN(Number(urlGradeParam)) ? Number(urlGradeParam) : 3);

  const [grade, setGrade] = useState<number>(initialGradeVal);
  const [section, setSection] = useState<string>("A");
  const [rollNo, setRollNo] = useState<number>(resolvedStudent?.roll_no ?? 1);
  const [studentName, setStudentName] = useState<string>(
    resolvedStudent?.display_name ?? resolvedStudent?.student_ref ?? "Aarav"
  );
  const [studentId, setStudentId] = useState<string>(resolvedStudent?.id ?? "stu-01");
  const [selectedPassageId, setSelectedPassageId] = useState<string>(
    urlPassageParam ?? pack.passages.find((p) => p.grade === initialGradeVal)?.id ?? pack.passages[0]?.id ?? ""
  );
  const [schoolPassages, setSchoolPassages] = useState<PassageItem[]>([]);
  const [seenPassageIds, setSeenPassageIds] = useState<Set<string>>(new Set());
  const [isPractice, setIsPractice] = useState<boolean>(false);
  const [rubricRatings, setRubricRatings] = useState<{
    accuracy: number;
    speed: number;
    expression: number;
    comprehension: number;
  }>({ accuracy: 3, speed: 3, expression: 3, comprehension: 3 });
  const [rubricMeta, setRubricMeta] = useState<any | null>(null);

  // Default to Voice Mic ("webspeech") across all languages whenever browser or native Android ASR is available
  const [mode, setMode] = useState<AssessmentMode>(() =>
    hasLiveSpeechRecognitionSupport() ? "webspeech" : "manual"
  );

  // Live reading & L0 running-record state
  const [precheck, setPrecheck] = useState<PrecheckResult | null>(null);
  const [checkingNoise, setCheckingNoise] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [karaokeIdx, setKaraokeIdx] = useState<number>(-1);
  const [karaokeGuideOn, setKaraokeGuideOn] = useState(true);
  const [vadState, setVadState] = useState<VadLiveTelemetry | null>(null);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [honestNotice, setHonestNotice] = useState<string | null>(null);

  // Upgraded L0 Manual Tap Running-Record state
  const [manualMarks, setManualMarks] = useState<Record<number, ManualTapMark>>({});
  const [lastWordIdx, setLastWordIdx] = useState<number | null>(null);
  const [settingCutoff, setSettingCutoff] = useState<boolean>(false);

  // Stage-specific checklists & Comprehension (Stage 3)
  const [balChecklist, setBalChecklist] = useState<BalvatikaChecklist>({
    letters_and_sounds: false,
    two_three_akshara_words: false,
    picture_story_attempt: false,
  });
  const [class1Confirmed, setClass1Confirmed] = useState<boolean | null>(null);
  const [compMarks, setCompMarks] = useState<Record<string, ComprehensionMark>>({});
  const [compHints, setCompHints] = useState<Record<string, string>>({});
  const [listeningQId, setListeningQId] = useState<string | null>(null);

  // SBA Qualitative Observation Notes
  const [sbaLevel, setSbaLevel] = useState<SbaProgressLevel | null>("level_3");
  const [hpcTerm, setHpcTerm] = useState<string>("Term 2 (Midline)");
  const [oralRemark, setOralRemark] = useState<string>("");
  const [teacherNote, setTeacherNote] = useState<string>("");
  const [considerReferral, setConsiderReferral] = useState<boolean>(false);
  const [referralNote, setReferralNote] = useState<string>("");

  // Review & Undo Stack
  const [result, setResult] = useState<AssessmentScoringResult | null>(null);
  const [undoStack, setUndoStack] = useState<AssessmentScoringResult[]>([]);
  const [selectedWordIdx, setSelectedWordIdx] = useState<number | null>(null);
  const [replayNote, setReplayNote] = useState<string | null>(null);
  const [ptmCopied, setPtmCopied] = useState<boolean>(false);

  const audioSessionRef = useRef<ClassroomAudioSession | null>(null);
  const timerRef = useRef<number | null>(null);
  const assessmentIdRef = useRef<string>(`asm-${crypto.randomUUID().slice(0, 10)}`);

  // Sync student -> auto-select unseen passage for their exact grade & language (AC-08!)
  useEffect(() => {
    if (resolvedStudent) {
      setGrade(resolvedStudent.grade ?? 3);
      setRollNo(resolvedStudent.roll_no);
      setStudentName(resolvedStudent.display_name || resolvedStudent.student_ref);
      setStudentId(resolvedStudent.id);
    } else if (urlGradeParam !== null && !Number.isNaN(Number(urlGradeParam))) {
      setGrade(Number(urlGradeParam));
    } else {
      setGrade(3);
      setRollNo(1);
      setStudentName("Aarav");
      setStudentId("stu-01");
    }
  }, [resolvedStudent, urlGradeParam]);

  useEffect(() => {
    let active = true;
    void fetchMergedSchoolPassages(pack.manifest.code, "teacher", simulateOffline).then((extra) => {
      if (!active) return;
      setSchoolPassages(extra);
      if (urlPassageParam && extra.some((ep) => ep.id === urlPassageParam)) {
        setSelectedPassageId(urlPassageParam);
        return;
      }
      const srvSeen = resolvedStudent?.seen_passage_ids ?? [];
      void selectNextUnseenPassage(studentId, pack, grade, srvSeen, extra).then(({ passage: nextP, seenSet }) => {
        if (!active || !nextP) return;
        if (!urlPassageParam) setSelectedPassageId(nextP.id);
        setSeenPassageIds(seenSet);
      });
    });
    return () => {
      active = false;
    };
  }, [pack.manifest.code, grade, studentId, resolvedStudent, simulateOffline, urlPassageParam]);

  useEffect(() => {
    if (stage === "OBSERVATION" && result && !result.is_practice) {
      void fetchRubricSuggestion(result.assessment_id, "teacher", simulateOffline).then((meta) => {
        if (!meta) return;
        setRubricMeta(meta);
        setRubricRatings((prev) => ({
          ...prev,
          speed: meta.suggestions?.speed?.level ?? prev.speed,
          comprehension: meta.suggestions?.comprehension?.level ?? prev.comprehension,
        }));
      });
    }
  }, [stage, result?.assessment_id, simulateOffline]);

  // Keep voice-first mic capture active across language switches whenever live speech recognition is supported
  useEffect(() => {
    if (mode !== "simulator") {
      setMode(hasLiveSpeechRecognitionSupport() ? "webspeech" : "manual");
    }
  }, [pack.manifest.code]);

  useEffect(() => {
    const fromUrl = normalizeStageParam(params.stage);
    if ((fromUrl === "UNDERSTANDING" || fromUrl === "OBSERVATION" || fromUrl === "REPORT") && !result) {
      if (stage !== "READY") setStageState("READY");
      navigate(`/assess/ready${location.search || ""}`, { replace: true });
      return;
    }
    if (fromUrl !== stage) {
      setStageState(fromUrl);
    }
  }, [params.stage]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [stage]);

  const allPassages = useMemo(
    () => [...pack.passages, ...schoolPassages],
    [pack.passages, schoolPassages]
  );

  const passage: PassageItem = useMemo(() => {
    const targetG = grade >= 4 ? 3 : grade;
    return (
      allPassages.find((p) => p.id === selectedPassageId) ??
      allPassages.find((p) => p.grade === targetG) ??
      allPassages[0]
    );
  }, [allPassages, selectedPassageId, grade]);

  const gradePassages = useMemo(() => {
    const targetG = grade >= 4 ? 3 : grade;
    const filtered = allPassages.filter((p) => p.grade === targetG);
    return filtered.length ? filtered : allPassages;
  }, [allPassages, grade]);

  const passageWords = useMemo(
    () => (passage?.text || "").trim().split(/\s+/).filter(Boolean),
    [passage?.text]
  );

  const passageQuestions = useMemo(() => passage?.questions ?? [], [passage]);

  const benchForGrade = useMemo(
    () => pack.benchmarks.find((b) => b.grade === grade) ?? pack.benchmarks[0],
    [pack.benchmarks, grade]
  );

  // Auto-run explicit 1-click Judge Demo when triggered from header/brief
  useEffect(() => {
    if (autoRunDemoTrigger > 0) {
      const c3 = pack.passages.find((p) => p.grade === 3) ?? pack.passages[0];
      setGrade(c3.grade);
      setSelectedPassageId(c3.id);
      setIsPractice(false);
      void runSimulatedLiveReading(true, c3);
    }
  }, [autoRunDemoTrigger]);

  // Spacebar shortcut on Reading sheet
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (
        stage === "READING" &&
        e.code === "Space" &&
        document.activeElement?.tagName !== "INPUT" &&
        document.activeElement?.tagName !== "TEXTAREA"
      ) {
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
  }, [stage, isRecording, mode, manualMarks, lastWordIdx]);

  const clearTimers = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const resetObservationState = () => {
    setManualMarks({});
    setLastWordIdx(null);
    setSettingCutoff(false);
    setCompMarks({});
    setCompHints({});
    setHonestNotice(null);
    setLiveTranscript("");
    setReplayNote(null);
    setPtmCopied(false);
    setBalChecklist({ letters_and_sounds: false, two_three_akshara_words: false, picture_story_attempt: false });
    setClass1Confirmed(null);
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
        recommendation: "Mic unavailable — L0 Offline Tap Running-Record works cleanly with zero mic!",
      });
    } finally {
      setCheckingNoise(false);
    }
  };

  const buildCurrentNotes = (): TeacherObservationNotes => ({
    sba_level: sbaLevel,
    hpc_term: hpcTerm,
    oral_language_remark: oralRemark.trim() || null,
    teacher_note: teacherNote.trim() || null,
    consider_specialist_referral: considerReferral,
    referral_note: referralNote.trim() || null,
    balvatika_checklist: grade === 0 ? balChecklist : null,
    class1_sentence_confirmed: grade === 1 ? class1Confirmed : null,
  });

  const buildComprehensionResult = (pItem: PassageItem): ComprehensionResult | null => {
    if (!pItem.questions || pItem.questions.length === 0) return null;
    const items: ComprehensionResponseItem[] = pItem.questions.map((qItem) => ({
      question_id: qItem.id,
      type: qItem.type,
      prompt: qItem.prompt,
      spoken_hint: compHints[qItem.id] || null,
      teacher_mark: compMarks[qItem.id] ?? "not_yet",
    }));
    const answered = pItem.questions.filter((qItem) => Boolean(compMarks[qItem.id])).length;
    if (answered === 0) return null;
    const correct = items.filter((it) => it.teacher_mark === "understood").length;
    return { asked: answered, correct, items };
  };

  const runSimulatedLiveReading = async (fastDemo = false, overridePassage?: PassageItem) => {
    const targetPas = overridePassage ?? passage;
    const targetWords = targetPas.text.trim().split(/\s+/).filter(Boolean);
    clearTimers();
    resetObservationState();
    assessmentIdRef.current = `asm-${crypto.randomUUID().slice(0, 10)}`;
    setMode("simulator");
    setStage("READING");
    setIsRecording(true);
    setKaraokeIdx(0);
    setElapsedSec(0);

    const stepMs = fastDemo ? 35 : 85;
    await new Promise<void>((resolve) => {
      let idx = 0;
      timerRef.current = window.setInterval(() => {
        idx += 1;
        setKaraokeIdx(idx);
        setElapsedSec(
          Math.round((idx / Math.max(1, targetWords.length)) * (targetPas.simulator.duration_ms / 1000))
        );
        if (idx >= targetWords.length) {
          clearTimers();
          resolve();
        }
      }, stepMs);
    });

    setIsRecording(false);
    // Scale demo slightly faster so Class 3 demo lands naturally around ~64 WCPM!
    const demoDurMs = Math.max(12000, Math.round(targetPas.simulator.duration_ms * 0.72));
    const scored = await scoreReadingSession({
      assessmentId: assessmentIdRef.current,
      studentId,
      classId,
      passageId: targetPas.id,
      pack,
      grade: targetPas.grade,
      stateCode: activeStateCode,
      recognizedWords: targetPas.simulator.words.map((w) => ({
        ...w,
        start_ms: Math.round(w.start_ms * 0.72),
        end_ms: Math.round(w.end_ms * 0.72),
      })),
      segments: targetPas.simulator.segments.map((s) => ({
        start_ms: Math.round(s.start_ms * 0.72),
        end_ms: Math.round(s.end_ms * 0.72),
      })),
      durationMs: demoDurMs,
      mode: "simulator",
      notes: buildCurrentNotes(),
      isPractice,
      forceOffline: simulateOffline,
      customPassage: targetPas.is_school_content ? targetPas : undefined,
    });

    setUndoStack([]);
    setResult(scored);
    const firstFlagged = scored.words.find(
      (w) => w.status_final !== "correct" && w.status_final !== "unattempted"
    );
    setSelectedWordIdx(firstFlagged ? firstFlagged.idx : 0);

    // Go straight to Stage 3 UNDERSTANDING when passage has comprehension questions!
    if (targetPas.questions && targetPas.questions.length > 0 && !isPractice) {
      setStage("UNDERSTANDING");
    } else {
      setStage("OBSERVATION");
    }
    onAssessmentSaved();
  };

  const startLiveReading = async () => {
    if (mode === "simulator") {
      await runSimulatedLiveReading(false);
      return;
    }

    resetObservationState();
    assessmentIdRef.current = `asm-${crypto.randomUUID().slice(0, 10)}`;
    setElapsedSec(0);
    setKaraokeIdx(0);
    setIsRecording(true);

    const startTs = Date.now();
    timerRef.current = window.setInterval(() => {
      const sec = Math.floor((Date.now() - startTs) / 1000);
      setElapsedSec(sec);
      if (!isPractice && grade >= 2 && sec >= (benchForGrade?.max_duration_sec ?? 60)) {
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
      // Honest AC-13 fallback: switch cleanly to L0 Manual Tap mode — NEVER fake simulator words!
      setMode("manual");
      setHonestNotice(
        "Microphone unavailable in this browser/network — switched honestly to L0 Offline Tap Running-Record. Tap any missed/substituted word while listening."
      );
    }
  };

  const buildManualRecognizedWords = (durMs: number): RecognizedWordInput[] => {
    const cutoff = lastWordIdx !== null ? lastWordIdx : passageWords.length - 1;
    const attemptedWords = passageWords.slice(0, cutoff + 1);
    const stepMs = Math.round(durMs / Math.max(1, attemptedWords.length));
    const recWords: RecognizedWordInput[] = [];

    attemptedWords.forEach((w, idx) => {
      const mark = manualMarks[idx] ?? "correct";
      const sMs = idx * stepMs + 120;
      const eMs = (idx + 1) * stepMs;
      if (mark === "omitted") {
        return;
      } else if (mark === "substituted") {
        recWords.push({ text: "✕", start_ms: sMs, end_ms: eMs, gop_score: null });
      } else if (mark === "self_corrected") {
        recWords.push({ text: w.slice(0, Math.max(1, Math.floor(w.length / 2))), start_ms: sMs, end_ms: sMs + 160, gop_score: null });
        recWords.push({ text: w, start_ms: sMs + 180, end_ms: eMs, gop_score: null });
      } else {
        recWords.push({ text: w, start_ms: sMs, end_ms: eMs, gop_score: null });
      }
    });
    return recWords;
  };

  const finishActiveReading = async (manualZeroOverride = false) => {
    // Guard L0 Manual Tap mode against accidental 0-tap 100% completion
    if (
      mode === "manual" &&
      grade > 0 &&
      !manualZeroOverride &&
      lastWordIdx === null &&
      Object.keys(manualMarks).length === 0
    ) {
      clearTimers();
      setSettingCutoff(true);
      setHonestNotice(
        "L0 Tap Mode is manual (no speech-to-text): tap the LAST word the child read in the passage below (or choose '✓ Child Read All Words' / '✕ 0 Words Read'), then tap Finish."
      );
      return;
    }

    clearTimers();
    setIsRecording(false);
    const durMs = Math.max(2000, elapsedSec * 1000);

    // Balvatika checklist finishes directly to Observation!
    if (grade === 0) {
      const scored = await scoreReadingSession({
        assessmentId: assessmentIdRef.current,
        studentId,
        classId,
        passageId: passage.id,
        pack,
        grade: 0,
        stateCode: activeStateCode,
        recognizedWords: [],
        durationMs: durMs,
        mode: "manual",
        notes: buildCurrentNotes(),
        isPractice,
        forceOffline: simulateOffline,
        customPassage: passage.is_school_content ? passage : undefined,
      });
      setUndoStack([]);
      setResult(scored);
      setStage("OBSERVATION");
      onAssessmentSaved();
      return;
    }

    if (mode === "manual") {
      const recWords = manualZeroOverride ? [] : buildManualRecognizedWords(durMs);
      const scored = await scoreReadingSession({
        assessmentId: assessmentIdRef.current,
        studentId,
        classId,
        passageId: passage.id,
        pack,
        grade,
        stateCode: activeStateCode,
        recognizedWords: recWords,
        durationMs: durMs,
        mode: "manual",
        notes: buildCurrentNotes(),
        isPractice,
        forceOffline: simulateOffline,
        customPassage: passage.is_school_content ? passage : undefined,
      });
      setUndoStack([]);
      setResult(scored);
      setSelectedWordIdx(0);
      setStage(passageQuestions.length > 0 && !isPractice ? "UNDERSTANDING" : "OBSERVATION");
      onAssessmentSaved();
      return;
    }

    if (audioSessionRef.current) {
      const captured = await audioSessionRef.current.stop(assessmentIdRef.current, true);
      audioSessionRef.current = null;

      const trimmed = captured.transcript.trim();
      // STRICT SCORING HONESTY: NEVER inject passage words or 100% manual words when transcript is empty!
      if (!trimmed) {
        setHonestNotice(
          "No spoken words were recognized from the microphone (0% accuracy). Check microphone permission and speak clearly in the selected reading language, or use L0 Live Teacher Tap mode."
        );
      }

      const scored = await scoreReadingSession({
        assessmentId: assessmentIdRef.current,
        studentId,
        classId,
        passageId: passage.id,
        pack,
        grade,
        stateCode: activeStateCode,
        transcript: trimmed || undefined,
        recognizedWords: trimmed ? undefined : [],
        segments: captured.segments,
        durationMs: durMs,
        mode,
        notes: buildCurrentNotes(),
        isPractice,
        opusBlob: captured.opusBlob,
        forceOffline: simulateOffline,
        customPassage: passage.is_school_content ? passage : undefined,
      });

      setUndoStack([]);
      setResult(scored);
      setSelectedWordIdx(0);
      setStage(passageQuestions.length > 0 && !isPractice ? "UNDERSTANDING" : "OBSERVATION");
      onAssessmentSaved();
    }
  };

  const captureSpokenAnswerHint = (qId: string) => {
    const langCode = pack.manifest.asr.webspeech || pack.manifest.code;
    const androidSpeech = (window as any).VaaniAndroidSpeech;
    if (androidSpeech && typeof androidSpeech.isAvailable === "function" && androidSpeech.isAvailable()) {
      setListeningQId(qId);
      const prevResult = (window as any).__vaaniOnAndroidSpeechResult;
      const prevError = (window as any).__vaaniOnAndroidSpeechError;
      const restore = () => {
        (window as any).__vaaniOnAndroidSpeechResult = prevResult;
        (window as any).__vaaniOnAndroidSpeechError = prevError;
      };
      (window as any).__vaaniOnAndroidSpeechResult = (spoken: string, isFinal: boolean) => {
        if (spoken && spoken.trim()) {
          setCompHints((prev) => ({ ...prev, [qId]: spoken.trim() }));
        }
        if (isFinal) {
          setListeningQId(null);
          restore();
        }
      };
      (window as any).__vaaniOnAndroidSpeechError = () => {
        setListeningQId(null);
        restore();
      };
      androidSpeech.startListening(langCode, false);
      return;
    }

    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = langCode;
    rec.interimResults = false;
    setListeningQId(qId);
    rec.onresult = (e: any) => {
      const spoken = e.results?.[0]?.[0]?.transcript ?? "";
      setListeningQId(null);
      if (spoken) {
        setCompHints((prev) => ({ ...prev, [qId]: spoken }));
      }
    };
    rec.onerror = () => setListeningQId(null);
    rec.onend = () => setListeningQId(null);
    rec.start();
  };

  const commitComprehensionAndNotes = async (nextStage?: FlowStage) => {
    if (!result) return;
    const compObj = buildComprehensionResult(passage);
    const notesObj = buildCurrentNotes();
    const updated = await updateComprehensionAndNotesOfflineSafe({
      current: result,
      pack,
      comprehension: compObj,
      notes: notesObj,
      classId,
      stateCode: activeStateCode,
      forceOffline: simulateOffline,
    });
    setResult(updated);
    onAssessmentSaved();
    if (nextStage) setStage(nextStage);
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
      stateCode: activeStateCode,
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

  const handleApproveAndFinish = async (advanceNext = false) => {
    if (!result) return;
    // Persist latest SBA notes + comprehension first, then lock teacher verification
    const withNotes = await updateComprehensionAndNotesOfflineSafe({
      current: result,
      pack,
      comprehension: result.comprehension ?? buildComprehensionResult(passage),
      notes: buildCurrentNotes(),
      classId,
      stateCode: activeStateCode,
      forceOffline: simulateOffline,
    });
    const approved = await approveAssessmentOfflineSafe({
      current: withNotes,
      classId,
      forceOffline: simulateOffline,
    });
    if (!approved.is_practice) {
      await saveRubricRatingOfflineSafe(
        approved.assessment_id,
        studentId,
        rubricRatings,
        sbaLevel,
        "teacher",
        simulateOffline
      );
    }
    setResult(approved);
    onAssessmentSaved();

    if (advanceNext && roster.length > 0) {
      const curIdx = roster.findIndex((s) => s.id === studentId);
      const nextStu = roster[(curIdx + 1) % roster.length];
      if (nextStu && onAdvanceToStudent) {
        onAdvanceToStudent(nextStu);
      } else if (nextStu) {
        setStudentId(nextStu.id);
        setRollNo(nextStu.roll_no);
        setGrade(nextStu.grade ?? grade);
        setStudentName(nextStu.display_name || nextStu.student_ref);
      }
      resetObservationState();
      setResult(null);
      setStage("READY");
      return;
    }
    setStage("REPORT");
  };

  const handleVoiceCommand = (parsed: CommandParseResult) => {
    if (parsed.intent === "SET_STUDENT") {
      if (parsed.slots.grade !== undefined) setGrade(parsed.slots.grade);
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
      void handleApproveAndFinish(false);
    } else if (parsed.intent === "NEXT_STUDENT") {
      void handleApproveAndFinish(true);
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

  const buildParentPtmText = () => {
    const sbaLbl = SBA_LEVELS.find((l) => l.id === sbaLevel)?.label ?? "Growing Reader";
    const compLine = result?.comprehension
      ? `Story understanding: ${result.comprehension.correct}/${result.comprehension.asked} questions discussed.`
      : "";
    return [
      `Namaste! Reading Update for ${studentName} (${grade === 0 ? "Balvatika" : `Class ${grade}`}) — ${schoolName}`,
      `Today ${studentName} read calmly in ${pack.manifest.name_native} (${pack.manifest.name}). Progress: ${sbaLbl}. ${compLine}`,
      `2 Fun 5-Minute Home Habits (NIPUN Bharat):`,
      `1) Read shop signboards, food wrappers, or bus boards aloud together.`,
      `2) Listen to a short story for 5 minutes and ask "What happened next?" with encouragement.`,
    ].join("\n");
  };

  const selectedWord: AlignedWordResult | null =
    result && selectedWordIdx !== null ? result.words[selectedWordIdx] ?? null : null;

  const isSpeedApplicable =
    benchForGrade?.stage_mode === "orf_band" ||
    benchForGrade?.stage_mode === "orf_min_plus_comprehension" ||
    benchForGrade?.stage_mode === "observation_only";

  const readinessLevel = pack.profile?.readiness_level ?? pack.manifest.readiness_level ?? "L0";

  return (
    <div className="space-y-6">
      {/* 5-STAGE NIPUN STEPPER BAR */}
      <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded-full border border-black/[0.08] bg-white px-4 py-2.5 shadow-2xs">
        <div className="flex flex-wrap items-center gap-1 sm:gap-2">
          {(["READY", "READING", "UNDERSTANDING", "OBSERVATION", "REPORT"] as FlowStage[]).map(
            (s, idx) => {
              const active = stage === s;
              const enabled =
                s === "READY" ||
                s === "READING" ||
                (s === "UNDERSTANDING" && Boolean(result) && passageQuestions.length > 0) ||
                ((s === "OBSERVATION" || s === "REPORT") && Boolean(result));
              return (
                <button
                  key={s}
                  disabled={!enabled}
                  onClick={() => enabled && setStage(s)}
                  className={`flex items-center gap-1.5 rounded-full px-3 py-1 font-mono-tech text-[11px] font-semibold transition ${active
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
            }
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono-tech text-[11px] text-[#5C5952]">
          <span>
            <strong className="text-[#141413]">{studentName}</strong> ·{" "}
            {grade === 0 ? "Balvatika" : `Class ${grade}`} (Roll #{rollNo})
          </span>
          <span>·</span>
          <span className="font-semibold text-[#FF4F1F]">{pack.manifest.name_native}</span>
          <span className="rounded-full bg-[#141413] px-2 py-0.5 text-[10px] font-bold text-white">
            {readinessLevel}
          </span>
          {isPractice && (
            <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-900">
              PRACTICE
            </span>
          )}
        </div>
      </div>

      {/* ================= STAGE 1: FAST-LANE READY SETUP ================= */}
      {stage === "READY" && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left: Fast-Lane Student, Stage Mode & Practice Toggle */}
            <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7 lg:col-span-5">
              <div className="flex items-center justify-between">
                <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
                  [ STEP 01 · FAST-LANE CLASSROOM SETUP ]
                </div>
                <span className="rounded-full bg-sky-50 px-2.5 py-0.5 font-mono-tech text-[10px] font-bold text-sky-900">
                  {readinessLevel} · {pack.manifest.code}
                </span>
              </div>
              <h2 className="mt-1 font-editorial text-3xl text-[#141413]">Ready to Observe</h2>
              <p className="mt-1 text-xs text-[#5C5952]">
                Stage mode &amp; unseen passage auto-selected for this learner. Zero Aadhaar or DOB collected.
              </p>

              {/* Stress-Free Practice Reading Toggle [S1:p24, S1:p136] */}
              <div className="mt-4 flex items-center justify-between rounded-2xl border border-emerald-200 bg-emerald-50/70 px-4 py-3">
                <div className="flex items-center gap-2.5">
                  <BookHeart className="h-4 w-4 text-emerald-700" />
                  <div>
                    <div className="text-xs font-bold text-emerald-950">
                      Practice Reading Mode (Unscored)
                    </div>
                    <div className="text-[11px] text-emerald-900/80">
                      Hides timer &amp; skips recording — stress-free warm-up [S1:p136]
                    </div>
                  </div>
                </div>
                <input
                  type="checkbox"
                  aria-label="Toggle Unscored Practice Reading Mode"
                  checked={isPractice}
                  onChange={(e) => setIsPractice(e.target.checked)}
                  className="h-4 w-4 accent-emerald-700"
                />
              </div>

              {passage?.content_kind === "known_text" && (
                <div className="mt-3 rounded-2xl border border-indigo-300 bg-indigo-50 px-4 py-2.5 text-xs font-semibold text-indigo-950">
                  Known Syllabus Text — Practice &amp; classroom observation only; never produces NIPUN reference status [S1:p200, S1:p201].
                </div>
              )}

              <div className="mt-4 grid grid-cols-2 gap-3">
                <label className="col-span-2 block">
                  <span className="text-xs font-semibold text-[#5C5952]">NIPUN Stage / Grade</span>
                  <select
                    value={grade}
                    onChange={(e) => setGrade(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2.5 text-sm font-semibold"
                  >
                    {GRADE_OPTIONS.map((g) => (
                      <option key={g.value} value={g.value}>
                        {g.label}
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
                  <span className="text-xs font-semibold text-[#5C5952]">First Name / Alias</span>
                  <input
                    type="text"
                    value={studentName}
                    onChange={(e) => setStudentName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2.5 text-sm font-semibold"
                  />
                </label>
              </div>

              {/* Honest Capture Tier Picker */}
              <div className="mt-4">
                <span className="text-xs font-semibold text-[#5C5952]">
                  Capture Tier (ASR-Optional — L0 Works Day 1 Offline)
                </span>
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {(
                    [
                      {
                        id: "manual",
                        title: "L0 Live Teacher Tap",
                        sub: "100% offline · 3-state running record",
                      },
                      {
                        id: "webspeech",
                        title: "Mic + Live Speech",
                        sub: "Live voice speech-to-text alignment",
                      },
                      {
                        id: "dual_pass",
                        title: "Local / Sovereign ASR",
                        sub: "16kbps Opus · RAM zero-wiped",
                      },
                      {
                        id: "simulator",
                        title: "Judge / Training Demo",
                        sub: "Explicit scripted sample reading",
                      },
                    ] as { id: AssessmentMode; title: string; sub: string }[]
                  ).map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setMode(m.id)}
                      className={`rounded-xl border p-2.5 text-left transition ${mode === m.id
                        ? "border-[#141413] bg-[#141413] text-white"
                        : "border-black/10 bg-[#FAF8F4] text-[#141413] hover:bg-black/[0.04]"
                        }`}
                    >
                      <div className="text-xs font-bold">{m.title}</div>
                      <div
                        className={`mt-0.5 text-[10px] ${mode === m.id ? "text-white/75" : "text-[#6B6860]"
                          }`}
                      >
                        {m.sub}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              {/* Acoustic Gate Check */}
              <div className="mt-4 rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-3">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-[11px] font-semibold text-[#141413]">
                    Classroom Acoustic Precheck
                  </span>
                  <button
                    type="button"
                    onClick={handleNoiseCheck}
                    disabled={checkingNoise}
                    className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-[#141413] shadow-2xs ring-1 ring-black/10 hover:bg-black/[0.03]"
                  >
                    {checkingNoise ? "Checking…" : "Check Room SNR"}
                  </button>
                </div>
                {precheck && (
                  <p className="mt-1.5 text-xs text-[#5C5952]">
                    <strong>{precheck.ambientDb} dBFS:</strong> {precheck.recommendation}
                  </p>
                )}
              </div>

              <div className="mt-5 flex gap-2.5">
                <button
                  type="button"
                  onClick={() => setStage("READING")}
                  className="flex flex-1 items-center justify-center gap-2 rounded-full bg-[#141413] py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#272624]"
                >
                  <span>Open Calm Child Sheet</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => void runSimulatedLiveReading(true)}
                  className="flex items-center gap-1.5 rounded-full bg-[#FF4F1F] px-4 py-3.5 text-xs font-semibold text-white shadow-sm hover:bg-[#e04114]"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Sample Demo</span>
                </button>
              </div>
            </div>

            {/* Right: Unseen Passage Bank Selector with No-Repeat Badges (AC-08) */}
            <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7 lg:col-span-7">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
                    [ UNKNOWN-TEXT BANK · {pack.manifest.code} · {(benchForGrade?.stage_mode || "orf_min_plus_comprehension").replaceAll("_", " ")} ]
                  </div>
                  <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
                    {grade === 0
                      ? "Balvatika Letter & Word Cards"
                      : grade === 1
                        ? "Class 1 Unseen Short Sentences"
                        : "Select Unseen Passage (8–10 Sentences)"}
                  </h2>
                </div>
                <span className="rounded-full border border-amber-300 bg-amber-50 px-3 py-1 font-mono-tech text-[10px] font-semibold text-amber-950">
                  {benchForGrade?.stage_mode === "orf_band"
                    ? "Ref: ~45–60 WCPM Band [S1:p200]"
                    : benchForGrade?.stage_mode === "orf_min_plus_comprehension"
                      ? "Ref: ≥60 WCPM + 3/4 Qs [S1:p201]"
                      : benchForGrade?.stage_mode === "sentence_reading"
                        ? "No WCPM Target [S1:p200]"
                        : benchForGrade?.stage_mode === "letter_sound_word_checklist"
                          ? "Checklist Only [S1:p199]"
                          : "Observation Only [S4:s7]"}
                </span>
              </div>

              {pack.profile?.orthographic_complexity_note && (
                <div className="mt-3 rounded-xl border border-sky-200 bg-sky-50/70 px-3.5 py-2 text-[11px] text-sky-950">
                  <strong>Language Note ({readinessLevel}):</strong> {pack.profile.orthographic_complexity_note}
                </div>
              )}

              <div className="mt-4 space-y-3">
                {gradePassages.map((p) => {
                  const active = p.id === passage.id;
                  const alreadySeen = seenPassageIds.has(p.id);
                  return (
                    <div
                      key={p.id}
                      onClick={() => setSelectedPassageId(p.id)}
                      className={`tactile-sleeve cursor-pointer rounded-2xl border p-4 transition ${active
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
                          <h3 className="text-base font-bold text-[#141413]">{p.title}</h3>
                          <span className="text-xs text-[#6B6860]">({p.title_en})</span>
                        </div>
                        <div className="flex flex-wrap gap-1.5 font-mono-tech text-[10px]">
                          <span
                            className={`rounded-full px-2 py-0.5 font-semibold ${alreadySeen
                              ? "bg-amber-100 text-amber-900"
                              : "bg-emerald-100 text-emerald-900"
                              }`}
                          >
                            {alreadySeen ? "Already Read" : "Unseen ✓"}
                          </span>
                          <span className="rounded-full bg-black/[0.06] px-2 py-0.5">
                            {p.sentence_count} sentences
                          </span>
                          {(p.questions?.length ?? 0) > 0 && (
                            <span className="rounded-full bg-sky-100 px-2 py-0.5 text-sky-900">
                              {p.questions.length} Qs
                            </span>
                          )}
                          <span className="rounded-full bg-stone-100 px-2 py-0.5 text-stone-700">
                            {p.review_status}
                          </span>
                        </div>
                      </div>

                      <p
                        dir={pack.manifest.dir}
                        className="font-indic-passage mt-2.5 line-clamp-2 text-base text-[#141413]"
                      >
                        {p.text}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          <FloatingVoiceDock pack={pack} onCommandParsed={handleVoiceCommand} />
        </div>
      )}

      {/* ================= STAGE 2: CALM ALABASTER CHILD READING SHEET ================= */}
      {stage === "READING" && (
        <div className="mx-auto max-w-4xl">
          <div className="calm-reading-sheet rounded-[36px] border border-black/[0.07] p-7 sm:p-11">
            {isPractice && (
              <div className="mb-4 flex items-center justify-center gap-2 rounded-full bg-emerald-100 px-4 py-1.5 text-xs font-semibold text-emerald-950">
                <BookHeart className="h-4 w-4" />
                <span>Practice Reading Mode — Unscored &amp; Stress-Free (Timer Hidden)</span>
              </div>
            )}

            {honestNotice && (
              <div className="mb-4 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
                {honestNotice}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-black/[0.06] pb-5">
              <div>
                <span className="font-mono-tech text-[11px] uppercase tracking-widest text-[#6B6860]">
                  {passage.title_en} · {grade === 0 ? "Balvatika" : `Class ${grade}`} · {readinessLevel}
                </span>
                <h2
                  dir={pack.manifest.dir}
                  className="mt-1 text-2xl font-bold text-[#141413] sm:text-3xl"
                >
                  {passage.title}
                </h2>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                {grade >= 2 && (
                  <label className="flex cursor-pointer items-center gap-1.5 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-medium text-[#5C5952]">
                    <input
                      type="checkbox"
                      checked={karaokeGuideOn}
                      onChange={(e) => setKaraokeGuideOn(e.target.checked)}
                      className="accent-[#141413]"
                    />
                    <span>Gentle Guide</span>
                  </label>
                )}

                {!isPractice && isSpeedApplicable && (
                  <div className="flex items-center gap-2 rounded-full border border-black/10 bg-white px-4 py-2 font-mono-tech text-xs font-semibold">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${isRecording ? "animate-ping bg-[#FF4F1F]" : "bg-stone-300"
                        }`}
                    />
                    <span>{isRecording ? "LISTENING" : "READY"}</span>
                    <span className="text-[#6B6860]" title="Configurable operational window">
                      {elapsedSec}s / {benchForGrade?.max_duration_sec ?? 60}s
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* BALVATIKA MODE (Grade 0) — Letter/Sound & 2-3 Akshara Word Cards [S1:p199] */}
            {grade === 0 && passage.balvatika_cards ? (
              <div className="my-6 space-y-6">
                <div>
                  <div className="font-mono-tech text-[11px] uppercase text-[#6B6860]">
                    Letters &amp; Sounds (Tap to hear pronunciation)
                  </div>
                  <div dir={pack.manifest.dir} className="mt-3 grid grid-cols-4 gap-3 sm:grid-cols-8">
                    {passage.balvatika_cards.letters.map((ch, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() =>
                          void replayWordAudioSlice({
                            assessmentId: "practice",
                            wordText: ch,
                            langBcp47: pack.manifest.asr.webspeech || pack.manifest.code,
                            startMs: null,
                            endMs: null,
                          })
                        }
                        className="font-indic-passage rounded-2xl border border-black/10 bg-white py-4 text-center text-3xl font-bold text-[#141413] shadow-2xs hover:bg-amber-50"
                      >
                        {ch}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="font-mono-tech text-[11px] uppercase text-[#6B6860]">
                    Simple 2–3 Akshara Words [S1:p199]
                  </div>
                  <div dir={pack.manifest.dir} className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
                    {passage.balvatika_cards.simple_words.map((w, idx) => (
                      <div
                        key={idx}
                        className="font-indic-passage rounded-2xl border border-black/10 bg-white py-5 text-center text-3xl font-bold text-[#141413] shadow-2xs"
                      >
                        {w}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-2xl border border-black/10 bg-white p-5">
                  <div className="text-xs font-bold uppercase tracking-wider text-[#141413]">
                    Teacher Qualitative Checklist (No WCPM Score [S1:p199])
                  </div>
                  <div className="mt-3 space-y-2.5 text-sm">
                    <label className="flex items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={balChecklist.letters_and_sounds}
                        onChange={(e) =>
                          setBalChecklist((c) => ({ ...c, letters_and_sounds: e.target.checked }))
                        }
                        className="h-4 w-4 accent-[#141413]"
                      />
                      <span>Recognises letters and corresponding sounds</span>
                    </label>
                    <label className="flex items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={balChecklist.two_three_akshara_words}
                        onChange={(e) =>
                          setBalChecklist((c) => ({ ...c, two_three_akshara_words: e.target.checked }))
                        }
                        className="h-4 w-4 accent-[#141413]"
                      />
                      <span>Reads simple words of 2 to 3 aksharas</span>
                    </label>
                    <label className="flex items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={Boolean(balChecklist.picture_story_attempt)}
                        onChange={(e) =>
                          setBalChecklist((c) => ({ ...c, picture_story_attempt: e.target.checked }))
                        }
                        className="h-4 w-4 accent-[#141413]"
                      />
                      <span>Attempts reading story / familiar print with pictures</span>
                    </label>
                  </div>
                </div>

                <div className="flex justify-center">
                  <button
                    type="button"
                    onClick={() => void finishActiveReading()}
                    className="flex min-h-[54px] items-center gap-2 rounded-full bg-[#141413] px-8 py-3.5 text-sm font-semibold text-white hover:bg-[#FF4F1F]"
                  >
                    <CheckCircle2 className="h-5 w-5" />
                    <span>Save Balvatika Checklist Observation</span>
                  </button>
                </div>
              </div>
            ) : (
              <>
                <p className="mt-4 text-center text-sm font-medium text-[#5C5952]">
                  {t("child.calm_prompt", "Read aloud at your own comfortable pace.")}
                  {mode === "manual" &&
                    " (L0 Tap Running-Record: 1 tap ✕ Omitted · 2 taps ⇄ Substituted · 3 taps ↺ Self-Corrected)"}
                </p>

                {honestNotice && (
                  <div className="mt-4 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-center text-xs font-medium text-amber-950">
                    {honestNotice}
                  </div>
                )}

                {/* L0 Manual Running-Record Cutoff Toolbar */}
                {mode === "manual" && isRecording && (
                  <div className="mt-3 flex flex-wrap items-center justify-center gap-2 text-xs">
                    <button
                      type="button"
                      onClick={() => setSettingCutoff((v) => !v)}
                      className={`rounded-full px-3.5 py-1.5 font-semibold transition ${settingCutoff
                        ? "bg-[#FF4F1F] text-white"
                        : "border border-black/15 bg-white text-[#141413]"
                        }`}
                    >
                      {settingCutoff
                        ? "Tap the LAST word the child read…"
                        : lastWordIdx !== null
                          ? `Last word marked: #${lastWordIdx + 1} (Tap to change)`
                          : "Mark Last Word Read (60s Cutoff)"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setLastWordIdx(passageWords.length - 1);
                        setSettingCutoff(false);
                        setHonestNotice(null);
                      }}
                      className="rounded-full border border-emerald-700/30 bg-emerald-50 px-3.5 py-1.5 font-semibold text-emerald-900 transition hover:bg-emerald-100"
                    >
                      ✓ Child Read All Words
                    </button>
                    <button
                      type="button"
                      onClick={() => void finishActiveReading(true)}
                      className="rounded-full border border-rose-700/30 bg-rose-50 px-3.5 py-1.5 font-semibold text-rose-900 transition hover:bg-rose-100"
                    >
                      ✕ 0 Words Read
                    </button>
                  </div>
                )}

                {/* Monumental Unclipped Indic Passage / Class 1 Sentences */}
                <div
                  dir={pack.manifest.dir}
                  className="font-indic-passage my-7 rounded-3xl bg-white/85 p-6 text-[26px] font-medium text-[#141413] shadow-2xs ring-1 ring-black/[0.04] sm:p-9 sm:text-[32px]"
                >
                  {passageWords.map((w, idx) => {
                    const isHighlighted = karaokeGuideOn && isRecording && karaokeIdx === idx;
                    const tapMark = manualMarks[idx];
                    const afterCutoff = lastWordIdx !== null && idx > lastWordIdx;
                    return (
                      <span
                        key={idx}
                        onClick={() => {
                          if (isPractice) {
                            void replayWordAudioSlice({
                              assessmentId: "practice",
                              wordText: w,
                              langBcp47: pack.manifest.asr.webspeech || pack.manifest.code,
                              startMs: null,
                              endMs: null,
                            });
                            return;
                          }
                          if (mode === "manual" && isRecording) {
                            if (settingCutoff) {
                              setLastWordIdx(idx);
                              setSettingCutoff(false);
                              return;
                            }
                            setManualMarks((prev) => ({
                              ...prev,
                              [idx]: nextTapCycle(prev[idx]),
                            }));
                          }
                        }}
                        className={`mx-1.5 inline-block rounded-xl px-2 py-0.5 transition-all duration-150 ${afterCutoff
                          ? "opacity-35"
                          : isHighlighted
                            ? "bg-amber-200/70 text-[#141413] shadow-2xs"
                            : tapMark === "omitted"
                              ? "bg-stone-200 text-stone-600 underline decoration-dotted"
                              : tapMark === "substituted"
                                ? "bg-stone-200/90 text-[#141413] ring-1 ring-stone-400"
                                : tapMark === "self_corrected"
                                  ? "bg-sky-100/80 text-sky-950"
                                  : (mode === "manual" && isRecording) || isPractice
                                    ? "cursor-pointer hover:bg-stone-100"
                                    : ""
                          }`}
                      >
                        {w}
                        {mode === "manual" && tapMark && tapMark !== "correct" && (
                          <sup className="ml-0.5 font-mono-tech text-[11px] font-bold text-[#5C5952]">
                            {tapMark === "omitted" ? "✕" : tapMark === "substituted" ? "⇄" : "↺"}
                          </sup>
                        )}
                      </span>
                    );
                  })}
                </div>

                {/* Class 1 Qualitative Confirmation Toggle (No WCPM [S1:p200]) */}
                {grade === 1 && !isPractice && (
                  <div className="mb-6 flex flex-wrap items-center justify-center gap-3 rounded-2xl border border-black/10 bg-white px-4 py-3 text-xs">
                    <span className="font-semibold text-[#141413]">
                      Class 1 Observation (4–5 word unknown sentences, no WCPM [S1:p200]):
                    </span>
                    <button
                      type="button"
                      onClick={() => setClass1Confirmed(true)}
                      className={`rounded-full px-3.5 py-1.5 font-semibold ${class1Confirmed === true
                        ? "bg-emerald-700 text-white"
                        : "border border-black/15 bg-[#FAF8F4]"
                        }`}
                    >
                      ✓ Reads short sentences independently
                    </button>
                    <button
                      type="button"
                      onClick={() => setClass1Confirmed(false)}
                      className={`rounded-full px-3.5 py-1.5 font-semibold ${class1Confirmed === false
                        ? "bg-amber-600 text-white"
                        : "border border-black/15 bg-[#FAF8F4]"
                        }`}
                    >
                      Needs teacher decoding support
                    </button>
                  </div>
                )}

                {vadState && isRecording && (
                  <div className="mb-5 flex items-center justify-center gap-4 text-xs text-[#5C5952]">
                    <span className="font-mono-tech">
                      Mic: {vadState.db} dBFS (Floor {vadState.noiseFloorDb} dBFS)
                    </span>
                    <div className="h-2 w-40 overflow-hidden rounded-full bg-stone-200">
                      <div
                        className="h-full rounded-full bg-[#141413] transition-all"
                        style={{ width: `${Math.round(vadState.voiceProb * 100)}%` }}
                      />
                    </div>
                  </div>
                )}

                {liveTranscript && isRecording && (
                  <div className="mb-5 rounded-2xl bg-stone-100/80 px-4 py-2 text-center text-xs text-[#5C5952]">
                    Live heard stream: “{liveTranscript}”
                  </div>
                )}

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
                            ? "Play Sample Demo Reading"
                            : mode === "manual"
                              ? "Start L0 Tap Running-Record (Space)"
                              : t("action.start_reading", "Begin Calm Reading (Space)")}
                        </span>
                      </button>

                      {mode !== "simulator" && (
                        <button
                          type="button"
                          onClick={() => void runSimulatedLiveReading(true)}
                          className="rounded-full border border-black/15 bg-white px-5 py-3.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.04]"
                        >
                          Preview Sample Demo Instead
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
                      <span>
                        {passageQuestions.length > 0 && !isPractice
                          ? "Finish Reading → Ask Understanding Questions"
                          : "Finish & Open Observation Review"}
                      </span>
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* ================= STAGE 3: UNDERSTANDING / COMPREHENSION STEP (WP-02 / AC-04) ================= */}
      {stage === "UNDERSTANDING" && result && (
        <div className="mx-auto max-w-4xl space-y-5">
          {honestNotice && (
            <div className="rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-950">
              {honestNotice}
            </div>
          )}
          <div className="rounded-[32px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-8">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-black/[0.06] pb-4">
              <div>
                <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#0B6BCB]">
                  [ STEP 03 · UNDERSTANDING (COMPREHENSION) · TEACHER DECIDES — S1:p136, p201 ]
                </div>
                <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
                  Ask Aloud &amp; Mark Understanding
                </h2>
                <p className="mt-1 text-xs text-[#5C5952]">
                  {grade === 3
                    ? "Class 3 NIPUN Lakshya requires answering at least 3 of 4 questions on the unseen passage [S1:p201]. Never auto-graded — teacher taps each mark."
                    : "Class 2 comprehension observation (teacher-judged, disaggregated in Holistic Progress Card [S1:p200])."}
                </p>
              </div>

              <div className="rounded-2xl bg-[#FAF8F4] px-4 py-2.5 text-right">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">MARKED UNDERSTOOD</div>
                <div className="text-2xl font-extrabold text-[#141413]">
                  {Object.values(compMarks).filter((m) => m === "understood").length} /{" "}
                  {passageQuestions.length}
                </div>
              </div>
            </div>

            <div className="mt-5 space-y-4">
              {passageQuestions.map((qItem, idx) => {
                const chosen = compMarks[qItem.id];
                const hint = compHints[qItem.id];
                return (
                  <div
                    key={qItem.id}
                    className="rounded-2xl border border-black/[0.08] bg-[#FAF8F4]/70 p-4 sm:p-5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <span className="rounded-full bg-white px-2.5 py-0.5 font-mono-tech text-[10px] font-bold uppercase text-[#5C5952] ring-1 ring-black/10">
                          Q{idx + 1} · {qItem.type}
                        </span>
                        <h3
                          dir={pack.manifest.dir}
                          className="font-indic-passage mt-2 text-lg font-bold text-[#141413]"
                        >
                          {qItem.prompt}
                        </h3>
                        <p className="text-xs text-[#6B6860]">{qItem.prompt_en}</p>
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-[#5C5952]">
                          <span className="font-semibold">Acceptable ideas:</span>
                          {qItem.expected_answers.map((ans, aIdx) => (
                            <span
                              key={aIdx}
                              className="rounded-full bg-white px-2 py-0.5 ring-1 ring-black/10"
                            >
                              {ans}
                            </span>
                          ))}
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => captureSpokenAnswerHint(qItem.id)}
                        className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold ${listeningQId === qItem.id
                          ? "border-[#FF4F1F] bg-[#FF4F1F] text-white"
                          : "border-black/15 bg-white text-[#141413]"
                          }`}
                        title="Optional speech helper — teacher still decides mark"
                      >
                        <Mic className="h-3.5 w-3.5" />
                        <span>{listeningQId === qItem.id ? "Listening…" : "Hear Hint"}</span>
                      </button>
                    </div>

                    {hint && (
                      <div className="mt-2 rounded-xl bg-white px-3 py-1.5 text-xs text-[#5C5952]">
                        Spoken suggestion: <strong>“{hint}”</strong> (Teacher decides below)
                      </div>
                    )}

                    <div className="mt-3 grid grid-cols-3 gap-2">
                      {(
                        [
                          { id: "understood", label: "✓ Understood", activeCls: "bg-emerald-600 text-white border-emerald-700" },
                          { id: "needs_prompt", label: "◐ Needs Prompt", activeCls: "bg-amber-500 text-white border-amber-600" },
                          { id: "not_yet", label: "✕ Not Yet", activeCls: "bg-rose-600 text-white border-rose-700" },
                        ] as { id: ComprehensionMark; label: string; activeCls: string }[]
                      ).map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() =>
                            setCompMarks((prev) => ({ ...prev, [qItem.id]: opt.id }))
                          }
                          className={`rounded-xl border py-2.5 text-xs font-semibold transition ${chosen === opt.id
                            ? opt.activeCls
                            : "border-black/10 bg-white text-[#141413] hover:bg-black/[0.04]"
                            }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={() => setStage("OBSERVATION")}
                className="rounded-full border border-black/15 px-5 py-2.5 text-xs font-semibold text-[#5C5952]"
              >
                Skip for Now (Marks Class 3 Incomplete)
              </button>
              <button
                type="button"
                onClick={() => void commitComprehensionAndNotes("OBSERVATION")}
                className="flex items-center gap-2 rounded-full bg-[#141413] px-7 py-3 text-sm font-semibold text-white shadow-sm hover:bg-[#FF4F1F]"
              >
                <span>Continue to Teacher Observation Review</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ================= STAGE 4: EXPLAINABLE TEACHER OBSERVATION REVIEW ================= */}
      {stage === "OBSERVATION" && result && (
        <div className="space-y-6">
          {honestNotice && (
            <div className="rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
              {honestNotice}
            </div>
          )}

          {/* Disaggregated Observation Header (non-sticky on mobile / APK for full reading scrollability) */}
          <div
            className={`${typeof window !== "undefined" &&
              (Boolean((window as any).Capacitor?.isNativePlatform?.()) ||
                (window as any).Capacitor?.getPlatform?.() === "android" ||
                /;\s*wv\)|Capacitor/i.test(navigator.userAgent))
              ? "relative"
              : "relative lg:sticky lg:top-[68px]"
              } z-30 rounded-[26px] border border-black/[0.09] bg-white/95 p-4 shadow-md backdrop-blur-md sm:p-5`}
          >
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-4 sm:gap-6">
                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    {isSpeedApplicable ? t("metric.wcpm", "Speed (WCPM)") : "STAGE MODE"}
                  </div>
                  <div className="flex items-baseline gap-2">
                    <span className="text-2xl font-extrabold text-[#141413]">
                      {isSpeedApplicable ? result.metrics.wcpm : result.stage_mode.replaceAll("_", " ")}
                    </span>
                    {isSpeedApplicable && result.metrics.uncertain_count > 0 && (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 font-mono-tech text-[10px] font-semibold text-amber-900">
                        {result.metrics.wcpm_pessimistic}–{result.metrics.wcpm_optimistic}
                      </span>
                    )}
                  </div>
                </div>

                {isSpeedApplicable && (
                  <div>
                    <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                      AKSHARAS/MIN
                    </div>
                    <div className="text-2xl font-bold text-[#0B6BCB]">
                      {result.metrics.aksharas_per_min}
                    </div>
                  </div>
                )}

                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    ACCURACY (OBS. ONLY)
                  </div>
                  <div className="text-2xl font-bold text-[#141413]">
                    {result.metrics.accuracy_pct}%
                  </div>
                </div>

                <div>
                  <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                    PROSODY ({result.metrics.prosody.prosody_quality})
                  </div>
                  <div className="text-sm font-bold capitalize text-[#141413]">
                    {result.metrics.prosody.cadence.replaceAll("_", " ")} ·{" "}
                    <span className="font-normal text-[#5C5952]">
                      {result.metrics.prosody.pause_count} pauses
                    </span>
                  </div>
                </div>

                {passageQuestions.length > 0 && (
                  <div>
                    <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                      UNDERSTANDING
                    </div>
                    <button
                      type="button"
                      onClick={() => setStage("UNDERSTANDING")}
                      className="text-lg font-extrabold text-emerald-800 underline decoration-dotted"
                    >
                      {result.comprehension
                        ? `${result.comprehension.correct}/${result.comprehension.asked}`
                        : "Add Qs →"}
                    </button>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={!undoStack.length}
                  onClick={handleUndo}
                  className="flex items-center gap-1 rounded-full border border-black/15 px-3 py-2 text-xs font-semibold text-[#141413] disabled:opacity-35"
                >
                  <Undo2 className="h-3.5 w-3.5" />
                  <span>Undo ({result.override_count})</span>
                </button>
                <button
                  type="button"
                  onClick={() => setStage("READING")}
                  className="flex items-center gap-1 rounded-full border border-black/15 px-3 py-2 text-xs font-semibold text-[#141413]"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Re-read</span>
                </button>
                <button
                  type="button"
                  onClick={() => void handleApproveAndFinish(false)}
                  className="flex items-center gap-1.5 rounded-full bg-[#141413] px-4 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  <span>Verify &amp; HPC Card</span>
                </button>
                <button
                  type="button"
                  onClick={() => void handleApproveAndFinish(true)}
                  className="flex items-center gap-1.5 rounded-full bg-[#FF4F1F] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#dd3e12]"
                  title="Saves verified observation & jumps straight to Roll N+1 in <1s"
                >
                  <span>Verify &amp; Next Child →</span>
                </button>
              </div>
            </div>

            {/* Honest NIPUN Reference & Pending Language-Specific Caveat Banner */}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#FAF8F4] px-3.5 py-2 text-xs">
              <div>
                <span
                  className={`mr-2 inline-block rounded-full border px-2 py-0.5 font-mono-tech text-[10px] font-bold uppercase ${STATUS_BADGE_STYLES[result.benchmark.status] ?? STATUS_BADGE_STYLES.observation_only
                    }`}
                >
                  {result.benchmark.status.replaceAll("_", " ")}
                </span>
                <span className="font-medium text-[#141413]">{result.benchmark.reason}</span>
                <div className="mt-0.5 text-[11px] text-[#5C5952]">
                  {result.benchmark.language_caveat}
                  {result.benchmark.source_conflicts.length > 0 && (
                    <span className="ml-2 text-amber-800">
                      (Source conflict noted: S1:p16 vs S1:p200 — defaults to Lakshya table)
                    </span>
                  )}
                </div>
              </div>
              <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 font-mono-tech text-[10px] font-semibold text-amber-950">
                {result.benchmark.reference_status === "state_scert_confirmed"
                  ? `SCERT CONFIRMED (${result.benchmark.state})`
                  : "NATIONAL REF · LANG PENDING"}
              </span>
            </div>
          </div>

          {/* Word Chips + Explainability Inspector */}
          {grade >= 1 && (
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-8">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/[0.06] pb-3">
                  <h3 className="text-sm font-bold text-[#141413]">
                    {t("review.tap_hint", "Tap any word chip or speak in your language to override")}
                  </h3>
                  <div className="flex flex-wrap gap-1.5 text-[11px] font-semibold">
                    <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-emerald-900">✓ Correct</span>
                    <span className="rounded-md bg-rose-50 px-2 py-0.5 text-rose-900">✕ Omitted ({result.metrics.omissions})</span>
                    <span className="rounded-md bg-orange-50 px-2 py-0.5 text-orange-900">⇄ Sub ({result.metrics.substitutions})</span>
                    <span className="rounded-md bg-sky-50 px-2 py-0.5 text-sky-900">↺ Self-Corr ({result.metrics.self_corrections})</span>
                    <span className="rounded-md bg-amber-50 px-2 py-0.5 text-amber-900">? Verify ({result.metrics.uncertain_count})</span>
                  </div>
                </div>

                {result.metrics.line_skips > 0 && (
                  <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-950">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>
                      <strong>Visual Line Skip Detected:</strong> Verify if the child accidentally jumped lines.
                    </span>
                  </div>
                )}

                <div dir={pack.manifest.dir} className="mt-4 flex flex-wrap gap-2">
                  {result.words.map((w) => {
                    const st = CHIP_STYLES[w.status_final];
                    const selected = selectedWordIdx === w.idx;
                    return (
                      <button
                        key={w.idx}
                        type="button"
                        onClick={() => setSelectedWordIdx(w.idx)}
                        className={`flex min-h-[44px] items-center gap-1.5 rounded-2xl border px-3 py-1.5 text-base font-medium transition ${st.classes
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
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-4">
                <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
                  [ WORD EVIDENCE &amp; 1-TAP OVERRIDE ]
                </div>
                {selectedWord ? (
                  <div className="mt-3 space-y-3.5">
                    <div className="rounded-2xl bg-[#FAF8F4] p-4">
                      <div className="flex items-center justify-between text-xs text-[#6B6860]">
                        <span>Word #{selectedWord.idx + 1}</span>
                        <span className="font-mono-tech uppercase">{selectedWord.status_final}</span>
                      </div>
                      <div dir={pack.manifest.dir} className="mt-1.5 text-3xl font-bold text-[#141413]">
                        {selectedWord.expected}
                      </div>
                      <div className="mt-1.5 text-xs text-[#5C5952]">
                        Heard: <strong>{selectedWord.heard ? `“${selectedWord.heard}”` : "—"}</strong> ·
                        Aksharas: <strong>{selectedWord.aksharas.join(" · ")}</strong>
                      </div>
                    </div>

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
                            ? `Replayed [${selectedWord.start_ms}ms–${selectedWord.end_ms}ms] local Opus slice`
                            : `Played ${pack.manifest.name} pronunciation reference`
                        );
                      }}
                      className="flex w-full items-center justify-center gap-2 rounded-full border border-black/15 bg-[#FAF8F4] py-2.5 text-xs font-semibold text-[#141413] hover:bg-black/[0.05]"
                    >
                      <Volume2 className="h-4 w-4 text-[#0B6BCB]" />
                      <span>Replay Word Audio Slice (±150 ms)</span>
                    </button>
                    {replayNote && (
                      <p className="text-center font-mono-tech text-[10px] text-[#5C5952]">{replayNote}</p>
                    )}

                    <div className="grid grid-cols-3 gap-2">
                      <button
                        type="button"
                        onClick={() => void handleWordOverride(selectedWord.idx, "correct")}
                        className="flex items-center justify-center gap-1 rounded-xl bg-emerald-600 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700"
                      >
                        <Check className="h-3.5 w-3.5" /> Correct
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleWordOverride(selectedWord.idx, "substituted")}
                        className="flex items-center justify-center gap-1 rounded-xl bg-orange-600 py-2.5 text-xs font-semibold text-white hover:bg-orange-700"
                      >
                        ⇄ Sub
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleWordOverride(selectedWord.idx, "omitted")}
                        className="flex items-center justify-center gap-1 rounded-xl bg-rose-600 py-2.5 text-xs font-semibold text-white hover:bg-rose-700"
                      >
                        <X className="h-3.5 w-3.5" /> Skip
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-6 flex flex-col items-center py-6 text-center text-xs text-[#6B6860]">
                    <HelpCircle className="h-7 w-7 text-stone-300" />
                    <p className="mt-2">Tap any word chip to inspect evidence &amp; override.</p>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* OFFICIAL NIPUN SBA 4-LEVEL CONTINUUM, HPC TERM & NON-DIAGNOSTIC CWSN REFERRAL */}
          <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#0B6BCB]">
                  [ HOLISTIC PROGRESS CARD INPUT · OFFICIAL SBA 4-LEVEL CONTINUUM — S1:p137 ]
                </div>
                <h3 className="mt-1 text-lg font-bold text-[#141413]">
                  Qualitative Teacher Observation &amp; Inclusion Support
                </h3>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {result.benchmark.ecl_codes.map((c) => (
                  <span
                    key={c}
                    className="rounded-full bg-sky-50 px-2.5 py-1 font-mono-tech text-[10px] font-bold text-sky-900"
                  >
                    {c}
                  </span>
                ))}
                <select
                  value={hpcTerm}
                  onChange={(e) => setHpcTerm(e.target.value)}
                  className="rounded-full border border-black/15 bg-[#FAF8F4] px-3 py-1 text-xs font-semibold"
                >
                  <option value="Term 1 (Baseline)">HPC Term 1 (Baseline)</option>
                  <option value="Term 2 (Midline)">HPC Term 2 (Midline)</option>
                  <option value="Term 3 (Endline)">HPC Term 3 (Endline)</option>
                </select>
              </div>
            </div>

            <div className="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {SBA_LEVELS.map((lvl) => (
                <button
                  key={lvl.id}
                  type="button"
                  onClick={() => setSbaLevel(lvl.id)}
                  className={`rounded-2xl border p-3.5 text-left transition ${sbaLevel === lvl.id
                    ? "border-[#141413] bg-[#141413] text-white"
                    : "border-black/10 bg-[#FAF8F4] text-[#141413] hover:bg-black/[0.04]"
                    }`}
                >
                  <div className="text-sm font-bold">{lvl.label}</div>
                  <div
                    className={`mt-1 text-[11px] ${sbaLevel === lvl.id ? "text-white/80" : "text-[#5C5952]"
                      }`}
                  >
                    {lvl.desc}
                  </div>
                </button>
              ))}
            </div>

            {/* SP-07: COMPACT 4x4 NIPUN READING RUBRIC RATING PANEL (<20 SECONDS) */}
            <div className="mt-4 rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="font-bold text-[#141413]">
                  4-Dimension Reading Rubric [S1:p75, S1:p138] — Teacher Confirms
                </span>
                <span className="font-mono-tech text-[10px] text-[#5C5952]">
                  {rubricMeta?.rubric?.name || "System Rubric"} (v{rubricMeta?.rubric?.version ?? 1})
                </span>
              </div>
              <div className="mt-2.5 space-y-2">
                {(
                  [
                    {
                      key: "accuracy" as const,
                      label: "Accuracy",
                      ev: `${result.metrics.words_correct}/${result.metrics.words_attempted} words · ${result.metrics.omissions} omit`,
                      sug: null,
                    },
                    {
                      key: "speed" as const,
                      label: "Speed",
                      ev: isSpeedApplicable ? `${result.metrics.wcpm} WCPM` : "Untimed stage",
                      sug: rubricMeta?.suggestions?.speed,
                    },
                    {
                      key: "expression" as const,
                      label: "Expression",
                      ev: `${result.metrics.prosody.cadence} · ${result.metrics.prosody.pause_count} pauses`,
                      sug: null,
                    },
                    {
                      key: "comprehension" as const,
                      label: "Comprehension",
                      ev: result.comprehension
                        ? `${result.comprehension.correct}/${result.comprehension.asked} Qs`
                        : "Teacher oral check",
                      sug: rubricMeta?.suggestions?.comprehension,
                    },
                  ]
                ).map((row) => (
                  <div
                    key={row.key}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white px-3 py-2 text-xs border border-stone-200"
                  >
                    <div>
                      <span className="font-bold text-[#141413]">{row.label}</span>{" "}
                      <span className="text-[11px] text-[#5C5952]">({row.ev})</span>
                      {row.sug ? (
                        <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 font-mono-tech text-[10px] font-semibold text-emerald-900">
                          Suggested L{row.sug.level} {row.sug.source}
                        </span>
                      ) : (
                        <span className="ml-2 font-mono-tech text-[10px] text-stone-500">
                          Teacher-only
                        </span>
                      )}
                    </div>
                    <div className="flex gap-1">
                      {[1, 2, 3, 4].map((lv) => (
                        <button
                          key={lv}
                          type="button"
                          onClick={() => setRubricRatings((prev) => ({ ...prev, [row.key]: lv }))}
                          className={`rounded-lg px-2.5 py-1 font-mono-tech text-xs font-bold transition ${rubricRatings[row.key] === lv
                            ? "bg-[#141413] text-white"
                            : "border border-stone-200 bg-[#FAF8F4] text-[#5C5952] hover:bg-stone-100"
                            }`}
                        >
                          L{lv}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <input
                type="text"
                value={oralRemark}
                onChange={(e) => setOralRemark(e.target.value)}
                placeholder="Oral language remark (e.g. expressive voice, connects story to daily life)"
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3.5 py-2.5 text-xs"
              />
              <input
                type="text"
                value={teacherNote}
                onChange={(e) => setTeacherNote(e.target.value)}
                placeholder="Teacher anecdotal note for HPC (optional)"
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3.5 py-2.5 text-xs"
              />
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-3 rounded-xl border border-orange-200 bg-orange-50/70 px-3.5 py-2.5 text-xs text-orange-950">
              <label className="flex items-center gap-2 font-semibold">
                <input
                  type="checkbox"
                  checked={considerReferral}
                  onChange={(e) => setConsiderReferral(e.target.checked)}
                  className="accent-orange-700"
                />
                <span>Consider specialist / CWSN referral (Strictly non-diagnostic [S1:p24, S4:s12])</span>
              </label>
              {considerReferral && (
                <input
                  type="text"
                  value={referralNote}
                  onChange={(e) => setReferralNote(e.target.value)}
                  placeholder="Supportive observation note (e.g., speech clarity / visual tracking support)"
                  className="min-w-[240px] flex-1 rounded-lg border border-orange-300 bg-white px-2.5 py-1 text-xs"
                />
              )}
            </div>
          </div>

          <FloatingVoiceDock
            pack={pack}
            activeWords={result.words}
            onCommandParsed={handleVoiceCommand}
            onDisambiguatePick={(idx, intent) => {
              const status: WordStatus = intent === "APPROVE_WORD" ? "correct" : "substituted";
              void handleWordOverride(idx, status, "voice_disambiguated");
            }}
          />
        </div>
      )}

      {/* ================= STAGE 5: DISAGGREGATED HPC OBSERVATION & PARENT PTM SLIP ================= */}
      {stage === "REPORT" && result && (
        <div className="space-y-6">
          <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-black/[0.08] bg-white p-5 shadow-xs">
            <div>
              <div className="font-mono-tech text-[11px] uppercase text-emerald-700">
                [ TEACHER VERIFIED · DISAGGREGATED HPC OBSERVATION — NO COMPOSITE SCORE ]
              </div>
              <h2 className="font-editorial text-3xl text-[#141413]">
                Reading Observation &amp; Parent PTM Slip
              </h2>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => window.print()}
                className="flex items-center gap-1.5 rounded-full bg-[#141413] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
              >
                <Printer className="h-4 w-4" />
                <span>Print HPC Observation PDF</span>
              </button>

              {!simulateOffline && !result.is_practice && (
                <>
                  <a
                    href={`/v1/assessments/${result.assessment_id}/report.html`}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1.5 rounded-full border border-black/15 bg-white px-4 py-2.5 text-xs font-semibold text-[#141413]"
                  >
                    <FileText className="h-4 w-4 text-[#0B6BCB]" />
                    <span>Server HTML/PDF</span>
                  </a>
                  <a
                    href={`/v1/assessments/${result.assessment_id}/observation.v1.json`}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1.5 rounded-full border border-black/15 bg-white px-4 py-2.5 text-xs font-semibold text-[#141413]"
                  >
                    <Download className="h-4 w-4" />
                    <span>reading_observation.v1.json</span>
                  </a>
                </>
              )}

              <button
                type="button"
                onClick={() => void handleApproveAndFinish(true)}
                className="rounded-full bg-[#FF4F1F] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#df3f12]"
              >
                Next Student →
              </button>
            </div>
          </div>

          {/* Printable Disaggregated HPC Reading Observation Sheet (AC-09) */}
          <div className="print-only-sheet mx-auto max-w-4xl rounded-[28px] border border-black/10 bg-white p-7 shadow-sm sm:p-9">
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-stone-200 pb-4">
              <div>
                <div className="font-mono-tech text-[11px] font-bold uppercase tracking-widest text-[#FF4F1F]">
                  VaaniNIPUN · Reading Observation (Holistic Progress Card Input)
                </div>
                <h3 className="mt-1 text-2xl font-bold text-[#141413]">
                  {studentName} ({grade === 0 ? "Balvatika" : `Class ${grade}`} · Roll #{rollNo})
                </h3>
                <p className="text-xs text-[#5C5952]">
                  {schoolName} · UDISE: {udiseCode} · {hpcTerm}
                </p>
              </div>
              <div className="text-right text-xs text-[#5C5952]">
                <div>
                  <strong>Language:</strong> {pack.manifest.name} ({pack.manifest.name_native}) ·{" "}
                  <strong>Readiness {readinessLevel}</strong>
                </div>
                <div>
                  <strong>Passage:</strong> {passage.title} ({passage.review_status})
                </div>
                <div>
                  <strong>ECL Outcomes:</strong> {result.benchmark.ecl_codes.join(", ") || "Catch-up"}
                </div>
              </div>
            </div>

            {/* Disaggregated Dimensions Table (AC-09 — Zero Single Score!) */}
            <div className="my-5 grid gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">1. SPEED (AUTOMATICITY)</div>
                <div className="mt-1 text-lg font-bold text-[#141413]">
                  {isSpeedApplicable
                    ? `${result.metrics.wcpm} WCPM · ${result.metrics.aksharas_per_min} Aksharas/min`
                    : "Not timed for this NIPUN stage [S1:p199–200]"}
                </div>
              </div>
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">2. ACCURACY (OBSERVATION ONLY)</div>
                <div className="mt-1 text-lg font-bold text-[#141413]">
                  {result.metrics.accuracy_pct}%{" "}
                  <span className="text-xs font-normal text-[#5C5952]">
                    (Self-corr: {result.metrics.self_corrections}, non-gating)
                  </span>
                </div>
              </div>
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">
                  3. EXPRESSION / PROSODY ({result.metrics.prosody.prosody_quality})
                </div>
                <div className="mt-1 text-lg font-bold capitalize text-[#141413]">
                  {result.metrics.prosody.cadence.replaceAll("_", " ")} · {result.metrics.prosody.pause_count} pauses
                </div>
              </div>
              <div className="rounded-2xl border border-stone-200 bg-[#FAF8F4] p-4">
                <div className="font-mono-tech text-[10px] uppercase text-[#6B6860]">4. COMPREHENSION (TEACHER-MARKED)</div>
                <div className="mt-1 text-lg font-bold text-[#141413]">
                  {result.comprehension
                    ? `${result.comprehension.correct} / ${result.comprehension.asked} Understood`
                    : grade <= 1
                      ? "Oral story conversation"
                      : "Pending"}
                </div>
              </div>
            </div>

            <div className="mb-5 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950">
              <div className="font-bold">
                Reference Posture (Teacher-Only): {result.benchmark.status.toUpperCase().replaceAll("_", " ")}
              </div>
              <div className="mt-0.5">{result.benchmark.reason}</div>
              <div className="mt-1 text-[11px] opacity-85">{result.benchmark.language_caveat}</div>
            </div>

            {/* Official SBA Qualitative Row */}
            <div className="mb-5 rounded-2xl border border-stone-200 bg-white p-4 text-xs">
              <strong>5. Official NIPUN SBA Continuum [S1:p137]:</strong>{" "}
              {SBA_LEVELS.find((l) => l.id === sbaLevel)?.label} —{" "}
              {SBA_LEVELS.find((l) => l.id === sbaLevel)?.desc}
              {oralRemark && <div className="mt-1"><strong>Oral Language:</strong> {oralRemark}</div>}
              {teacherNote && <div className="mt-1"><strong>Teacher Note:</strong> {teacherNote}</div>}
              {considerReferral && (
                <div className="mt-2 rounded-lg bg-orange-50 px-3 py-1.5 text-orange-950">
                  <strong>Non-Diagnostic Support Flag [S1:p24]:</strong> Consider specialist / CWSN review. {referralNote}
                </div>
              )}
            </div>

            {/* Parent PTM Conversation Slip (Abhibhavak Baithak [S3:p76]) */}
            <div className="mt-5 rounded-2xl border-2 border-dashed border-stone-300 bg-[#FFFDF7] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#9A3412]">
                  <MessageSquareHeart className="h-4 w-4" />
                  <span>Parent PTM Slip (Abhibhavak Baithak · S3:p76 / S1:p205)</span>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    void navigator.clipboard?.writeText(buildParentPtmText());
                    setPtmCopied(true);
                    setTimeout(() => setPtmCopied(false), 2000);
                  }}
                  className="no-print flex items-center gap-1 rounded-full border border-black/15 bg-white px-3 py-1 text-[11px] font-semibold text-[#141413] hover:bg-black/[0.04]"
                >
                  <Copy className="h-3 w-3" />
                  <span>{ptmCopied ? "Copied for WhatsApp ✓" : "Copy WhatsApp Note"}</span>
                </button>
              </div>
              <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-[#141413]">
                {buildParentPtmText()}
              </pre>
            </div>

            <div className="mt-5 border-t border-dashed border-stone-300 pt-3 text-[11px] text-[#5C5952]">
              <div>
                <strong>Stress-Free SBA &amp; Privacy Notice:</strong> Teacher-verified reading observation aid. Never used for child ranking. Designed for child data minimisation (NDEAR-aligned open posture; DPDP legal review pending); default child audio retention = 0 days.
              </div>
              <div className="mt-1 font-mono-tech">
                Versions: schema={result.versions.schema} · engine={result.versions.engine} · pack={result.versions.pack} · benchmark={result.versions.benchmarks}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
