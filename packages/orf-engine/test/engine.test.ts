import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { LanguagePackBundle } from "@vaani/contracts";
import {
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

// 1. Normalization idempotency & Devanagari equivalence
assert.equal(normalizeToken("सूरज।", hiPack), normalizeToken(normalizeToken("सूरज।", hiPack), hiPack));
assert.equal(phonDistance("सूरज", "सुरज", hiPack), 0.0, "Dialect equivalence must have 0.0 distance");
assert.equal(phonDistance("பழம்", "பலம்", taPack), 0.0, "Tamil retroflex equivalence must match");
assert.ok(segmentAksharas("पुस्तकालय").length >= 4, "Devanagari akshara cluster segmentation");

// 2. Simulator scoring & live override recalculation
const pas = enPack.passages[0];
const scored = scoreAssessment({
  assessmentId: "test-a1",
  studentId: "stu-1",
  passageId: pas.id,
  pack: enPack,
  recognizedWords: pas.simulator.words,
  segments: pas.simulator.segments,
  durationMs: pas.simulator.duration_ms,
  mode: "simulator",
});

assert.ok(scored.metrics.wcpm > 10, "WCPM computed cleanly");
assert.ok(scored.metrics.self_corrections >= 1, "Self-correction detected");
assert.ok(scored.metrics.omissions >= 1, "Omission detected");
assert.ok(scored.metrics.uncertain_count >= 1, "Amber uncertain band detected");

// 3. Voice command slot & phonetic word override
const studentCmd = parseTeacherCommand("कक्षा तीन सेक्शन B रोल नंबर उनचास आरव", hiPack);
assert.equal(studentCmd.intent, "SET_STUDENT");
assert.equal(studentCmd.slots.grade, 3);
assert.equal(studentCmd.slots.section, "B");
assert.equal(studentCmd.slots.roll_no, 49);

const overrideCmd = parseTeacherCommand("Forest sahi bola tha approve karo", enPack, scored.words);
assert.equal(overrideCmd.intent, "APPROVE_WORD");
assert.ok((overrideCmd.slots.matched_word_indices?.length ?? 0) === 1, "Matched flagged word 'forest'");

const updated = applyWordOverride(
  scored,
  enPack,
  overrideCmd.slots.matched_word_indices![0],
  "correct",
  "voice_override"
);
assert.equal(updated.override_count, 1);
assert.ok(updated.metrics.wcpm >= scored.metrics.wcpm, "Approving uncertain word increases or maintains WCPM");

console.log("PASS: @vaani/orf-engine isomorphic unit & golden checks succeeded.");
