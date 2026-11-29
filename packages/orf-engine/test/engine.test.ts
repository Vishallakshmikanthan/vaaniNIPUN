import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { LanguagePackBundle } from "@vaani/contracts";
import {
  applyComprehensionAndNotes,
  applyWordOverride,
  normalizeToken,
  parseTeacherCommand,
  phonDistance,
  scoreAssessment,
  segmentAksharas,
} from "../src/index.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const packsRoot = path.resolve(__dirname, "../../../packs");

function loadPackFS(code: string): LanguagePackBundle {
  const dir = path.join(packsRoot, code);
  const manifest = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json"), "utf8"));
  return {
    manifest,
    profile: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.profile), "utf8")),
    orthography: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.orthography), "utf8")),
    phonemes: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.phonemes), "utf8")),
    commands: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.commands), "utf8")),
    passages: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.passages), "utf8")),
    benchmarks: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.benchmarks), "utf8")),
    ui: JSON.parse(fs.readFileSync(path.join(dir, manifest.files.ui), "utf8")),
  };
}

const hiPack = loadPackFS("hi-IN");
const enPack = loadPackFS("en-IN");
const taPack = loadPackFS("ta-IN");
const asPack = loadPackFS("as-IN"); // Wave 2 language check!

// 1. Normalization idempotency & dialect equivalence
assert.equal(normalizeToken("सूरज।", hiPack), normalizeToken(normalizeToken("सूरज।", hiPack), hiPack));
assert.equal(phonDistance("सूरज", "सुरज", hiPack), 0.0, "Dialect equivalence must have 0.0 distance");
assert.equal(phonDistance("பழம்", "பலம்", taPack), 0.0, "Tamil retroflex equivalence must match");
assert.ok(segmentAksharas("पुस्तकालय").length >= 4, "Devanagari akshara cluster segmentation");
assert.equal(asPack.profile.readiness_level, "L0", "Wave 2 Assamese starts honestly at L0");

// 2. AC-02: Class 1 has NO WCPM pass/fail
const c1Pas = hiPack.passages.find((p) => p.grade === 1)!;
const c1Scored = scoreAssessment({
  assessmentId: "ts-c1",
  studentId: "stu-1",
  passageId: c1Pas.id,
  pack: hiPack,
  transcript: c1Pas.text,
  durationMs: 30000,
  mode: "manual",
});
assert.equal(c1Scored.stage_mode, "sentence_reading");
assert.equal(c1Scored.benchmark.wcpm_min, null);
assert.equal(c1Scored.benchmark.status, "incomplete");

const c1Confirmed = applyComprehensionAndNotes(c1Scored, hiPack, null, {
  class1_sentence_confirmed: true,
});
assert.equal(c1Confirmed.benchmark.status, "within_reference");

// 3. AC-03: Class 2 approximate band (45-60 WCPM)
const c2Pas = enPack.passages.find((p) => p.grade === 2)!;
const c2Tokens = c2Pas.text.split(/\s+/).slice(0, 40);
const c2Within = scoreAssessment({
  assessmentId: "ts-c2-in",
  studentId: "stu-2",
  passageId: c2Pas.id,
  pack: enPack,
  recognizedWords: c2Tokens.map((text) => ({ text })),
  durationMs: 48000, // 40 / 48 * 60 = 50 WCPM
  mode: "manual",
});
assert.equal(c2Within.stage_mode, "orf_band");
assert.equal(c2Within.benchmark.status, "within_reference");
assert.equal(c2Within.benchmark.source_conflicts.length, 1);

// 4. AC-04 & AC-05: Class 3 requires WCPM >= 60 AND 3/4 comprehension; accuracy never gates status
const c3Pas = enPack.passages.find((p) => p.grade === 3)!;
const c3Scored = scoreAssessment({
  assessmentId: "ts-c3",
  studentId: "stu-3",
  passageId: c3Pas.id,
  pack: enPack,
  recognizedWords: c3Pas.text.split(/\s+/).slice(0, 40).map((text) => ({ text })),
  durationMs: 36000, // 66.7 WCPM
  mode: "manual",
});
assert.equal(c3Scored.benchmark.status, "incomplete", "Missing comprehension -> incomplete");

const c3With3of4 = applyComprehensionAndNotes(
  c3Scored,
  enPack,
  {
    asked: 4,
    correct: 3,
    items: [
      { question_id: "q1", type: "literal", prompt: "Q1", teacher_mark: "understood" },
      { question_id: "q2", type: "literal", prompt: "Q2", teacher_mark: "understood" },
      { question_id: "q3", type: "vocabulary", prompt: "Q3", teacher_mark: "understood" },
      { question_id: "q4", type: "inference", prompt: "Q4", teacher_mark: "not_yet" },
    ],
  },
  { sba_level: "level_3" }
);
assert.equal(c3With3of4.benchmark.status, "within_reference");

// 5. Simulator + Live Override Recalculation (<5ms)
const simScored = scoreAssessment({
  assessmentId: "ts-sim",
  studentId: "stu-4",
  passageId: c3Pas.id,
  pack: enPack,
  recognizedWords: c3Pas.simulator.words,
  segments: c3Pas.simulator.segments,
  durationMs: c3Pas.simulator.duration_ms,
  mode: "simulator",
});
assert.ok(simScored.metrics.self_corrections >= 1, "Self-correction detected");
assert.ok(simScored.metrics.omissions >= 1, "Omission detected");
assert.ok(simScored.metrics.uncertain_count >= 1, "Amber uncertain band detected");

const flagged = simScored.words.find((w) => w.status_final === "uncertain")!;
const updated = applyWordOverride(simScored, enPack, flagged.idx, "correct", "teacher_override");
assert.equal(updated.override_count, 1);
assert.ok(updated.metrics.wcpm >= simScored.metrics.wcpm);

// 6. Voice command slot parsing
const studentCmd = parseTeacherCommand("कक्षा तीन सेक्शन B रोल नंबर उनचास आरव", hiPack);
assert.equal(studentCmd.intent, "SET_STUDENT");
assert.equal(studentCmd.slots.grade, 3);
assert.equal(studentCmd.slots.section, "B");
assert.equal(studentCmd.slots.roll_no, 49);

// 7. Regression guard: random speech, mixed wrong speech, and empty speech NEVER produce 100% accuracy
const bnPack = loadPackFS("bn-IN");
const randomCases: Array<[LanguagePackBundle, string]> = [
  [enPack, "pizza burger rocket laptop batman"],
  [hiPack, "मोटरसाइकिल कंप्यूटर अंतरिक्ष टेलीविजन क्रिकेट"],
  [taPack, "கணினி விண்வெளி தொலைக்காட்சி கிரிக்கெட் விமானம்"],
  [bnPack, "কম্পিউটার মহাকাশ টেলিভিশন ক্রিকেট মোটরসাইকেল"],
];
for (const [pBundle, randomSpeech] of randomCases) {
  const pas = pBundle.passages.find((p) => p.grade === 3)!;
  const randScored = scoreAssessment({
    assessmentId: `ts-rand-${pBundle.manifest.code}`,
    studentId: "stu-rand",
    passageId: pas.id,
    pack: pBundle,
    transcript: randomSpeech,
    durationMs: 10000,
    mode: "webspeech",
  });
  assert.equal(randScored.metrics.words_correct, 0, `${pBundle.manifest.code} random speech must have 0 correct`);
  assert.equal(randScored.metrics.accuracy_pct, 0.0, `${pBundle.manifest.code} random speech must have 0% accuracy`);
  assert.equal(randScored.metrics.wcpm, 0.0);

  const emptyScored = scoreAssessment({
    assessmentId: `ts-empty-${pBundle.manifest.code}`,
    studentId: "stu-empty",
    passageId: pas.id,
    pack: pBundle,
    recognizedWords: [],
    durationMs: 10000,
    mode: "webspeech",
  });
  assert.equal(emptyScored.metrics.words_correct, 0);
  assert.equal(emptyScored.metrics.accuracy_pct, 0.0);
  assert.equal(emptyScored.metrics.wcpm, 0.0);
}

const firstEnWord = c3Pas.text.split(/\s+/)[0]!;
const mixedScored = scoreAssessment({
  assessmentId: "ts-mixed-en",
  studentId: "stu-mix",
  passageId: c3Pas.id,
  pack: enPack,
  transcript: `${firstEnWord} pizza burger rocket laptop`,
  durationMs: 10000,
  mode: "webspeech",
});
assert.equal(mixedScored.metrics.words_correct, 1);
assert.equal(mixedScored.metrics.accuracy_pct, 20.0);

console.log("PASS: @vaani/orf-engine v2 isomorphic unit & NIPUN alignment checks succeeded.");
