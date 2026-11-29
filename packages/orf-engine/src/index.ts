/**
 * MOD-03 & MOD-06: Zero-Dependency Isomorphic TypeScript ORF & Voice Command Engine.
 * Runs identically in Browser Web Workers (<5ms offline) and Node/CI tests,
 * maintaining 100% algorithmic parity with Python `vaani_engine`.
 */

import {
  ENGINE_VERSION,
  OBSERVATION_SCHEMA_VERSION,
  type AlignedWordResult,
  type AssessmentMode,
  type AssessmentScoringResult,
  type BenchmarkEvaluation,
  type BenchmarkRow,
  type BenchmarkStatus,
  type CadenceLabel,
  type CommandParseResult,
  type ComprehensionResult,
  type ContentKind,
  type FluencyMetrics,
  type InsertedWordToken,
  type LanguagePackBundle,
  type ParsedCommandSlots,
  type PassageItem,
  type PhonemeFeature,
  type ProsodyMetrics,
  type ProsodyQuality,
  type RecognizedWordInput,
  type SpeechSegment,
  type TeacherCommandIntent,
  type TeacherObservationNotes,
  type WordStatus,
} from "@vaani/contracts";

const PUNCT_STRIP_RE = /[.,!?;:।॥؟،"'“”‘’()[\]{}\-—…/\\]+/g;

const DEFAULT_VIRAMAS = new Set([
  "\u094d",
  "\u09cd",
  "\u0a4d",
  "\u0acd",
  "\u0b4d",
  "\u0bcd",
  "\u0c4d",
  "\u0ccd",
  "\u0d4d",
]);

const COMBINING_MARK_RE = /^\p{M}$/u;

export interface PassageTokenTS {
  idx: number;
  display: string;
  norm_key: string;
  aksharas: string[];
  phonemes: string[];
  is_phrase_boundary: boolean;
}

export function segmentAksharas(word: string, viramaChars?: Set<string>): string[] {
  const viramas = viramaChars ?? DEFAULT_VIRAMAS;
  const clean = word.normalize("NFC").replace(PUNCT_STRIP_RE, "").trim();
  if (!clean) return [];

  const chars = Array.from(clean);
  const clusters: string[] = [];
  let current = "";
  let i = 0;

  while (i < chars.length) {
    const ch = chars[i];
    const isMark = COMBINING_MARK_RE.test(ch) || ch === "\u200d" || ch === "\u200c";
    if (!current) {
      current = ch;
    } else if (isMark) {
      current += ch;
      if (viramas.has(ch) && i + 1 < chars.length) {
        i += 1;
        current += chars[i];
      }
    } else if (current && viramas.has(Array.from(current).at(-1) ?? "")) {
      current += ch;
    } else {
      clusters.push(current);
      current = ch;
    }
    i += 1;
  }
  if (current) clusters.push(current);
  return clusters;
}

export function normalizeToken(token: string, pack: LanguagePackBundle): string {
  const ortho = pack.orthography;
  let s = ortho.nfc !== false ? token.normalize("NFC") : token;
  if (ortho.strip_zw !== false) {
    s = s.replaceAll("\u200d", "").replaceAll("\u200c", "");
  }
  s = s.replace(PUNCT_STRIP_RE, "").trim();
  if (ortho.lowercase_latin !== false) {
    s = s.toLowerCase();
  }
  for (const [src, dst] of Object.entries(ortho.numeral_map ?? {})) {
    s = s.replaceAll(src, dst);
  }
  for (const [src, dst] of Object.entries(ortho.canonical_replacements ?? {})) {
    s = s.replaceAll(src, dst);
  }
  return s.normalize("NFC");
}

export function g2p(normWord: string, pack: LanguagePackBundle): string[] {
  const table = pack.phonemes.grapheme_to_phoneme ?? {};
  const viramas = new Set(pack.orthography.virama_chars ?? []);
  const keysSorted = Object.keys(table).sort((a, b) => b.length - a.length);
  const phonemes: string[] = [];

  let i = 0;
  while (i < normWord.length) {
    const ch = normWord[i];
    if (viramas.has(ch)) {
      i += 1;
      continue;
    }
    let matched = false;
    for (const k of keysSorted) {
      if (k && normWord.startsWith(k, i)) {
        phonemes.push(table[k]);
        i += k.length;
        matched = true;
        break;
      }
    }
    if (!matched) {
      if (!COMBINING_MARK_RE.test(ch)) {
        phonemes.push(ch);
      }
      i += 1;
    }
  }

  if (
    pack.orthography.schwa_deletion_word_final &&
    phonemes.length > 2 &&
    phonemes[phonemes.length - 1] === "a"
  ) {
    phonemes.pop();
  }

  return phonemes;
}

function featureSubCost(
  p1: string,
  p2: string,
  features: Record<string, PhonemeFeature>,
  positionalVoicing: boolean
): number {
  if (p1 === p2) return 0.0;
  const f1 = features[p1];
  const f2 = features[p2];
  if (!f1 || !f2) return 0.75;
  if (f1.type !== f2.type) return 0.95;

  const placeDiff = Math.abs(f1.place - f2.place);
  const mannerDiff = Math.abs(f1.manner - f2.manner);
  const voiceDiff = positionalVoicing ? 0.0 : Math.abs(f1.voiced - f2.voiced);
  const lenDiff = Math.abs(f1.length - f2.length);

  const raw =
    f1.type === "vowel"
      ? 0.35 * placeDiff + 0.25 * mannerDiff + 0.18 * lenDiff
      : 0.42 * placeDiff + 0.3 * mannerDiff + 0.18 * voiceDiff + 0.1 * lenDiff;

  return Math.min(0.95, Math.max(0.08, Math.round(raw * 10000) / 10000));
}

export function phonDistance(wordA: string, wordB: string, pack: LanguagePackBundle): number {
  const na = normalizeToken(wordA, pack);
  const nb = normalizeToken(wordB, pack);
  if (!na && !nb) return 0.0;
  if (!na || !nb) return 1.0;
  if (na === nb) return 0.0;

  for (const pair of pack.phonemes.equivalence_pairs ?? []) {
    if (pair.length === 2) {
      const pa = normalizeToken(pair[0], pack);
      const pb = normalizeToken(pair[1], pack);
      if ((na === pa && nb === pb) || (na === pb && nb === pa)) {
        return 0.0;
      }
    }
  }

  const seqA = g2p(na, pack);
  const seqB = g2p(nb, pack);
  if (!seqA.length || !seqB.length) return 1.0;
  if (seqA.length === seqB.length && seqA.every((v, idx) => v === seqB[idx])) {
    return 0.05;
  }

  const features = pack.phonemes.features ?? {};
  const posVoicing = Boolean(pack.orthography.positional_voicing);
  const m = seqA.length;
  const n = seqB.length;

  const dp: number[][] = Array.from({ length: m + 1 }, () => new Array<number>(n + 1).fill(0));
  for (let i = 1; i <= m; i++) dp[i][0] = i * 0.7;
  for (let j = 1; j <= n; j++) dp[0][j] = j * 0.7;

  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      const sub = featureSubCost(seqA[i - 1], seqB[j - 1], features, posVoicing);
      dp[i][j] = Math.min(dp[i - 1][j - 1] + sub, dp[i - 1][j] + 0.65, dp[i][j - 1] + 0.65);
    }
  }

  const normDenom = Math.max(0.85, Math.max(m, n) * 0.85);
  return Math.round(Math.min(1.0, dp[m][n] / normDenom) * 10000) / 10000;
}

export function tokenizePassage(text: string, pack: LanguagePackBundle): PassageTokenTS[] {
  const boundaries = new Set([
    ...(pack.orthography.sentence_boundaries ?? []),
    ...(pack.orthography.phrase_boundaries ?? []),
  ]);
  const viramas = new Set(pack.orthography.virama_chars ?? []);
  const rawWords = text
    .normalize("NFC")
    .trim()
    .split(/\s+/)
    .filter(Boolean);

  const tokens: PassageTokenTS[] = [];
  for (const disp of rawWords) {
    const nkey = normalizeToken(disp, pack);
    if (!nkey) continue;
    const aks = segmentAksharas(disp, viramas);
    const phons = g2p(nkey, pack);
    let isBound = false;
    for (const b of boundaries) {
      if (disp.endsWith(b)) {
        isBound = true;
        break;
      }
    }
    tokens.push({
      idx: tokens.length,
      display: disp,
      norm_key: nkey,
      aksharas: aks.length ? aks : [nkey],
      phonemes: phons,
      is_phrase_boundary: isBound,
    });
  }
  return tokens;
}

export function alignReading(
  passageTokens: PassageTokenTS[],
  recognizedWords: RecognizedWordInput[],
  pack: LanguagePackBundle,
  lineBreakIndices: number[] = []
): { words: AlignedWordResult[]; insertions: InsertedWordToken[] } {
  const fillers = new Set((pack.phonemes.fillers ?? []).map((f) => normalizeToken(f, pack)));
  const hypTokens: { rw: RecognizedWordInput; nk: string }[] = [];
  for (const rw of recognizedWords) {
    const nk = normalizeToken(rw.text, pack);
    if (nk && !fillers.has(nk)) {
      hypTokens.push({ rw, nk });
    }
  }

  const n = passageTokens.length;
  const m = hypTokens.length;
  if (n === 0) return { words: [], insertions: [] };

  if (m === 0) {
    return {
      words: passageTokens.map((pt) => ({
        idx: pt.idx,
        expected: pt.display,
        norm_key: pt.norm_key,
        heard: null,
        status_auto: "unattempted",
        status_final: "unattempted",
        akshara_count: pt.aksharas.length,
        aksharas: pt.aksharas,
        phon_dist: 1.0,
        gop_score: null,
        confidence: null,
        start_ms: null,
        end_ms: null,
        pause_before_ms: 0,
        is_phrase_boundary: pt.is_phrase_boundary,
        is_hesitation: false,
        is_repetition: false,
        is_line_skip: false,
      })),
      insertions: [],
    };
  }

  const distMatrix: number[][] = Array.from({ length: n }, (_, i) =>
    Array.from({ length: m }, (__, j) =>
      phonDistance(passageTokens[i].display, hypTokens[j].rw.text, pack)
    )
  );

  const delCost = 0.88;
  const insCost = 0.88;

  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  const back: string[][] = Array.from({ length: n + 1 }, () => new Array<string>(m + 1).fill(""));

  for (let i = 1; i <= n; i++) {
    dp[i][0] = i * delCost;
    back[i][0] = "DEL";
  }
  for (let j = 1; j <= m; j++) {
    dp[0][j] = j * insCost;
    back[0][j] = "INS";
  }

  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) {
      const d = distMatrix[i - 1][j - 1];
      const subCost = d === 0.0 ? 0.0 : d <= 0.48 ? d * 0.92 : 1.02;
      const cMatch = dp[i - 1][j - 1] + subCost;
      const cDel = dp[i - 1][j] + delCost;
      const cIns = dp[i][j - 1] + insCost;

      const best = Math.min(cMatch, cDel, cIns);
      dp[i][j] = best;
      if (best === cMatch) back[i][j] = "MATCH";
      else if (best === cDel) back[i][j] = "DEL";
      else back[i][j] = "INS";
    }
  }

  let bestI = 0;
  let bestScore = Number.POSITIVE_INFINITY;
  for (let i = 1; i <= n; i++) {
    if (dp[i][m] <= bestScore + 1e-6) {
      bestScore = dp[i][m];
      bestI = i;
    }
  }

  type OpItem = { op: "UNATTEMPTED" | "MATCH" | "DEL" | "INS"; pIdx: number | null; hIdx: number | null };
  const ops: OpItem[] = [];
  for (let ti = n - 1; ti >= bestI; ti--) {
    ops.push({ op: "UNATTEMPTED", pIdx: ti, hIdx: null });
  }

  let ci = bestI;
  let cj = m;
  while (ci > 0 || cj > 0) {
    const op = back[ci][cj];
    if (ci > 0 && cj > 0 && op === "MATCH") {
      ops.push({ op: "MATCH", pIdx: ci - 1, hIdx: cj - 1 });
      ci -= 1;
      cj -= 1;
    } else if (ci > 0 && (cj === 0 || op === "DEL")) {
      ops.push({ op: "DEL", pIdx: ci - 1, hIdx: null });
      ci -= 1;
    } else {
      ops.push({ op: "INS", pIdx: null, hIdx: cj - 1 });
      cj -= 1;
    }
  }
  ops.reverse();

  const alignedMap = new Map<number, AlignedWordResult>();
  const rawInsertions: { afterIdx: number; rw: RecognizedWordInput; hNorm: string }[] = [];
  let lastPassageIdx = -1;

  for (const item of ops) {
    if (item.op === "UNATTEMPTED" && item.pIdx !== null) {
      const pt = passageTokens[item.pIdx];
      alignedMap.set(item.pIdx, {
        idx: pt.idx,
        expected: pt.display,
        norm_key: pt.norm_key,
        heard: null,
        status_auto: "unattempted",
        status_final: "unattempted",
        akshara_count: pt.aksharas.length,
        aksharas: pt.aksharas,
        phon_dist: 1.0,
        gop_score: null,
        confidence: null,
        start_ms: null,
        end_ms: null,
        pause_before_ms: 0,
        is_phrase_boundary: pt.is_phrase_boundary,
        is_hesitation: false,
        is_repetition: false,
        is_line_skip: false,
      });
    } else if (item.op === "DEL" && item.pIdx !== null) {
      const pt = passageTokens[item.pIdx];
      lastPassageIdx = item.pIdx;
      alignedMap.set(item.pIdx, {
        idx: pt.idx,
        expected: pt.display,
        norm_key: pt.norm_key,
        heard: null,
        status_auto: "omitted",
        status_final: "omitted",
        akshara_count: pt.aksharas.length,
        aksharas: pt.aksharas,
        phon_dist: 1.0,
        gop_score: null,
        confidence: null,
        start_ms: null,
        end_ms: null,
        pause_before_ms: 0,
        is_phrase_boundary: pt.is_phrase_boundary,
        is_hesitation: false,
        is_repetition: false,
        is_line_skip: false,
      });
    } else if (item.op === "MATCH" && item.pIdx !== null && item.hIdx !== null) {
      const pt = passageTokens[item.pIdx];
      const hw = hypTokens[item.hIdx].rw;
      lastPassageIdx = item.pIdx;
      const d = distMatrix[item.pIdx][item.hIdx];
      const gop = hw.gop_score ?? null;
      const conf = hw.confidence ?? gop;

      let status: WordStatus;
      if (d === 0.0) {
        status = gop !== null && gop >= 0.35 && gop <= 0.6 ? "uncertain" : "correct";
      } else if (d <= 0.18 && (gop === null || gop >= 0.62)) {
        status = "correct";
      } else if ((d > 0.18 && d <= 0.46) || (gop !== null && gop >= 0.35 && gop <= 0.65)) {
        status = "uncertain";
      } else {
        status = "substituted";
      }

      alignedMap.set(item.pIdx, {
        idx: pt.idx,
        expected: pt.display,
        norm_key: pt.norm_key,
        heard: hw.text,
        status_auto: status,
        status_final: status,
        akshara_count: pt.aksharas.length,
        aksharas: pt.aksharas,
        phon_dist: d,
        gop_score: gop,
        confidence: conf,
        start_ms: hw.start_ms ?? null,
        end_ms: hw.end_ms ?? null,
        pause_before_ms: 0,
        is_phrase_boundary: pt.is_phrase_boundary,
        is_hesitation: false,
        is_repetition: false,
        is_line_skip: false,
      });
    } else if (item.op === "INS" && item.hIdx !== null) {
      const h = hypTokens[item.hIdx];
      rawInsertions.push({ afterIdx: lastPassageIdx, rw: h.rw, hNorm: h.nk });
    }
  }

  const keptInsertions: InsertedWordToken[] = [];
  for (const ins of rawInsertions) {
    const prevWord = alignedMap.get(ins.afterIdx);
    const nextWord = alignedMap.get(ins.afterIdx + 1);
    if (prevWord && prevWord.norm_key === ins.hNorm) {
      prevWord.is_repetition = true;
      continue;
    }
    if (nextWord && nextWord.norm_key === ins.hNorm) {
      nextWord.is_repetition = true;
      continue;
    }
    if (
      nextWord &&
      (nextWord.status_auto === "correct" || nextWord.status_auto === "uncertain")
    ) {
      const prefixLen = Math.max(1, ins.hNorm.length - 1);
      const isPartial =
        ins.hNorm.length >= 1 &&
        (nextWord.norm_key.startsWith(ins.hNorm.slice(0, prefixLen)) ||
          phonDistance(ins.rw.text, nextWord.expected, pack) <= 0.68);
      if (isPartial) {
        nextWord.status_auto = "self_corrected";
        nextWord.status_final = "self_corrected";
        nextWord.self_correction_attempt = ins.rw.text;
        continue;
      }
    }
    keptInsertions.push({
      after_passage_idx: ins.afterIdx,
      heard: ins.rw.text,
      start_ms: ins.rw.start_ms ?? null,
      end_ms: ins.rw.end_ms ?? null,
    });
  }

  const wordsList: AlignedWordResult[] = [];
  for (let i = 0; i < n; i++) {
    wordsList.push(alignedMap.get(i)!);
  }

  const breaks = Array.from(new Set([-1, ...lineBreakIndices, n - 1])).sort((a, b) => a - b);
  for (let b = 0; b < breaks.length - 1; b++) {
    const startW = breaks[b] + 1;
    const endW = breaks[b + 1];
    if (endW - startW + 1 >= 5) {
      const span = wordsList.slice(startW, endW + 1);
      if (span.every((w) => w.status_auto === "omitted")) {
        for (const w of span) w.is_line_skip = true;
      }
    }
  }

  return { words: wordsList, insertions: keptInsertions };
}

function assignApproximateTimings(
  words: AlignedWordResult[],
  segments: SpeechSegment[],
  durationMs?: number
): ProsodyQuality {
  const voiced = words.filter(
    (w) => w.status_final !== "omitted" && w.status_final !== "unattempted"
  );
  if (!voiced.length) return "approximate";
  if (voiced.every((w) => w.start_ms !== null && w.end_ms !== null)) {
    return "exact";
  }

  let segs = segments.filter((s) => s.end_ms > s.start_ms);
  if (!segs.length) {
    const total = durationMs && durationMs > 500 ? durationMs : voiced.length * 480;
    segs = [{ start_ms: 200, end_ms: total }];
  }

  const totalVoicedMs = segs.reduce((acc, s) => acc + (s.end_ms - s.start_ms), 0);
  const totalAksharas = voiced.reduce((acc, w) => acc + Math.max(1, w.akshara_count), 0);
  const msPerAkshara = totalVoicedMs / Math.max(1, totalAksharas);

  let segIdx = 0;
  let cursor = segs[0].start_ms;
  for (const w of voiced) {
    const dur = Math.max(140, Math.round(Math.max(1, w.akshara_count) * msPerAkshara));
    while (segIdx < segs.length - 1 && cursor >= segs[segIdx].end_ms - 40) {
      segIdx += 1;
      cursor = segs[segIdx].start_ms;
    }
    w.start_ms = cursor;
    let endCand = Math.min(cursor + dur, segs[segIdx].end_ms);
    if (endCand <= cursor) endCand = cursor + 120;
    w.end_ms = endCand;
    cursor = endCand + 20;
  }

  return "approximate";
}

function computeProsody(
  words: AlignedWordResult[],
  hesitationMs: number,
  quality: ProsodyQuality
): ProsodyMetrics {
  const voiced = words.filter(
    (w) =>
      w.status_final !== "omitted" &&
      w.status_final !== "unattempted" &&
      w.start_ms !== null &&
      w.end_ms !== null
  );

  if (voiced.length < 2) {
    return {
      pause_count: 0,
      long_hesitation_count: 0,
      boundary_pause_ratio: 1.0,
      off_boundary_pauses: 0,
      pause_time_ratio: 0.0,
      aksharas_per_sec: 0.0,
      word_by_word_index: 0.0,
      cadence: "hesitant",
      prosody_quality: quality,
    };
  }

  const pauseThresholdMs = 280;
  let pauseCount = 0;
  let hesitationCount = 0;
  let boundaryPauses = 0;
  let offBoundaryPauses = 0;
  let totalPauseMs = 0;
  const boundaryOpportunities = Math.max(
    1,
    voiced.slice(0, -1).filter((w) => w.is_phrase_boundary).length
  );

  voiced[0].pause_before_ms = 0;
  voiced[0].is_hesitation = false;

  for (let i = 1; i < voiced.length; i++) {
    const prev = voiced[i - 1];
    const curr = voiced[i];
    const gap = Math.max(0, (curr.start_ms ?? 0) - (prev.end_ms ?? 0));
    curr.pause_before_ms = gap;
    curr.is_hesitation = gap >= hesitationMs;
    if (gap >= pauseThresholdMs) {
      pauseCount += 1;
      totalPauseMs += gap;
      if (prev.is_phrase_boundary) boundaryPauses += 1;
      else offBoundaryPauses += 1;
    }
    if (gap >= hesitationMs) hesitationCount += 1;
  }

  const spanMs = Math.max(500, (voiced.at(-1)!.end_ms ?? 1000) - (voiced[0].start_ms ?? 0));
  const voicedMs = Math.max(300, spanMs - totalPauseMs);
  const totalAks = voiced.reduce((acc, w) => acc + w.akshara_count, 0);
  const aksPerSec = Math.round((totalAks / (voicedMs / 1000)) * 100) / 100;
  const wbwIndex = Math.round((pauseCount / Math.max(1, voiced.length - 1)) * 1000) / 1000;
  const pauseRatio = Math.round(Math.min(1, totalPauseMs / spanMs) * 1000) / 1000;
  const bRatio = Math.round(Math.min(1, boundaryPauses / boundaryOpportunities) * 1000) / 1000;

  let cadence: CadenceLabel = "fluent";
  if (wbwIndex >= 0.52 || pauseRatio >= 0.42) cadence = "word_by_word";
  else if (wbwIndex >= 0.24 || hesitationCount >= 1 || pauseRatio >= 0.24) cadence = "hesitant";

  return {
    pause_count: pauseCount,
    long_hesitation_count: hesitationCount,
    boundary_pause_ratio: bRatio,
    off_boundary_pauses: offBoundaryPauses,
    pause_time_ratio: pauseRatio,
    aksharas_per_sec: aksPerSec,
    word_by_word_index: wbwIndex,
    cadence,
    prosody_quality: quality,
  };
}

function selectBenchmark(
  pack: LanguagePackBundle,
  grade: number,
  state = "NATIONAL_REFERENCE",
  overrideBenchRow?: BenchmarkRow
): BenchmarkRow {
  if (overrideBenchRow) return overrideBenchRow;
  return (
    pack.benchmarks.find((r) => r.grade === grade && r.state === state) ??
    pack.benchmarks.find((r) => r.grade === grade) ??
    pack.benchmarks[0]
  );
}

export function computeMetricsAndBenchmark(
  words: AlignedWordResult[],
  insertions: InsertedWordToken[],
  benchRow: BenchmarkRow,
  prosodyQuality: ProsodyQuality,
  explicitDurationMs?: number,
  comprehension: ComprehensionResult | null = null,
  notes: TeacherObservationNotes | null = null,
  isPractice = false,
  contentKind: ContentKind = "unknown_text"
): { metrics: FluencyMetrics; benchmark: BenchmarkEvaluation } {
  const hesitationMs = benchRow.hesitation_ms ?? 3000;
  const maxDurSec = benchRow.max_duration_sec ?? 60;
  const countIns = Boolean(benchRow.count_insertions_as_errors);

  const prosody = computeProsody(words, hesitationMs, prosodyQuality);
  const attempted = words.filter((w) => w.status_final !== "unattempted");
  const wordsAttempted = attempted.length;

  const omissions = attempted.filter((w) => w.status_final === "omitted").length;
  const substitutions = attempted.filter((w) => w.status_final === "substituted").length;
  const selfCorrections = attempted.filter((w) => w.status_final === "self_corrected").length;
  const uncertainCount = attempted.filter((w) => w.status_final === "uncertain").length;
  const repetitions = attempted.filter((w) => w.is_repetition).length;
  const lineSkips = attempted.some((w) => w.is_line_skip && w.status_final === "omitted") ? 1 : 0;
  const unpromptedHesitations = attempted.filter(
    (w) => w.is_hesitation && w.status_final === "correct"
  ).length;
  const insErrors = countIns ? insertions.length : 0;

  const errorsPessimistic =
    omissions + substitutions + uncertainCount + unpromptedHesitations + insErrors;
  const errorsOptimistic = omissions + substitutions + unpromptedHesitations + insErrors;

  const correctOptimistic = Math.max(0, wordsAttempted - errorsOptimistic);
  const correctPessimistic = Math.max(0, wordsAttempted - errorsPessimistic);
  const wordsCorrect = uncertainCount > 0 ? correctPessimistic : correctOptimistic;
  const errorsFinal = uncertainCount > 0 ? errorsPessimistic : errorsOptimistic;

  const voicedTimes = attempted.filter((w) => w.start_ms !== null && w.end_ms !== null);
  let rawSec: number;
  if (voicedTimes.length) {
    rawSec = ((voicedTimes.at(-1)!.end_ms ?? 1000) - (voicedTimes[0].start_ms ?? 0)) / 1000;
  } else if (explicitDurationMs) {
    rawSec = explicitDurationMs / 1000;
  } else {
    rawSec = Math.max(1.0, wordsAttempted * 0.8);
  }

  const elapsedSec = Math.round(Math.min(maxDurSec, Math.max(1.0, rawSec)) * 100) / 100;
  const wcpm = Math.round(((wordsCorrect / elapsedSec) * 60) * 10) / 10;
  const wcpmOpt = Math.round(((correctOptimistic / elapsedSec) * 60) * 10) / 10;
  const wcpmPes = Math.round(((correctPessimistic / elapsedSec) * 60) * 10) / 10;

  const correctAksharas = attempted
    .filter((w) => w.status_final === "correct" || w.status_final === "self_corrected")
    .reduce((acc, w) => acc + w.akshara_count, 0);
  const aksharasPerMin = Math.round(((correctAksharas / elapsedSec) * 60) * 10) / 10;
  const accuracyPct =
    wordsAttempted > 0
      ? Math.round(((wordsCorrect / Math.max(1, wordsAttempted)) * 100) * 10) / 10
      : 0.0;

  const stageMode = benchRow.stage_mode;
  const scope = benchRow.scope ?? "nipun_lakshya";
  const langVal = benchRow.language_specific_value ?? "pending";
  const refStatus = benchRow.status ?? "national_reference";
  const caveat =
    refStatus === "state_scert_confirmed" && langVal === "confirmed"
      ? `State SCERT confirmed value (${benchRow.state}, circular: ${benchRow.circular_ref ?? "recorded"}).`
      : "National reference; language-specific SCERT/NCERT value pending [S1:p199].";

  // Strict NIPUN Benchmark Model v2 (AC-02..AC-06: accuracy_pct NEVER gates status!)
  let statusTyped: BenchmarkStatus;
  let reason: string;

  if (isPractice) {
    statusTyped = "observation_only";
    reason = "Practice reading session — unscored and stress-free [S1:p24, S1:p136].";
  } else if (contentKind === "known_text") {
    statusTyped = "observation_only";
    reason =
      "Known syllabus text observation — not eligible for NIPUN reference status (targets require unknown text [S1:p200, S1:p201]).";
  } else if (stageMode === "letter_sound_word_checklist") {
    const chk = notes?.balvatika_checklist ?? null;
    if (!chk) {
      statusTyped = "incomplete";
      reason =
        "Balvatika checklist pending teacher observation (letters/sounds & 2-3 akshara words; no WCPM target) [S1:p199].";
    } else if (chk.letters_and_sounds && chk.two_three_akshara_words) {
      statusTyped = "within_reference";
      reason =
        "Balvatika observation within reference: recognises letters/sounds and reads simple 2-3 akshara words [S1:p199].";
    } else {
      statusTyped = "below_reference";
      reason =
        "Balvatika observation: building letter-sound recognition and 2-3 akshara word decoding with teacher support [S1:p199].";
    }
  } else if (stageMode === "sentence_reading") {
    const confirmed = notes?.class1_sentence_confirmed;
    if (confirmed === undefined || confirmed === null) {
      statusTyped = "incomplete";
      reason =
        "Class 1 sentence reading observation pending teacher confirmation (4-5 simple words; no WCPM pass/fail) [S1:p200].";
    } else if (confirmed) {
      statusTyped = "within_reference";
      reason =
        "Class 1 sentence reading within reference: reads short sentences of 4-5 simple words in unknown text (no WCPM target) [S1:p200].";
    } else {
      statusTyped = "below_reference";
      reason =
        "Class 1 sentence reading: building confidence decoding short 4-5 word sentences with teacher support [S1:p200].";
    }
  } else if (stageMode === "orf_band" && benchRow.wcpm_band) {
    const { lower, upper } = benchRow.wcpm_band;
    if (wcpm > upper) {
      statusTyped = "above_reference";
      reason = `Observed speed (${wcpm} WCPM) is above the Class 2 approximate national reference band (${lower}–${upper} WCPM) [S1:p200].`;
    } else if (wcpm >= lower) {
      statusTyped = "within_reference";
      reason = `Observed speed (${wcpm} WCPM) is within the Class 2 approximate national reference band (${lower}–${upper} WCPM) [S1:p200].`;
    } else {
      statusTyped = "below_reference";
      reason = `Observed speed (${wcpm} WCPM) is below the Class 2 approximate national reference band (${lower}–${upper} WCPM) [S1:p200].`;
    }
  } else if (
    stageMode === "orf_min_plus_comprehension" &&
    benchRow.wcpm_min !== null &&
    benchRow.comprehension
  ) {
    const minWcpm = benchRow.wcpm_min;
    const reqAsked = benchRow.comprehension.asked;
    const reqCorrect = benchRow.comprehension.min_correct ?? 3;
    if (!comprehension || comprehension.asked < reqAsked) {
      statusTyped = "incomplete";
      reason = `Observed speed is ${wcpm} WCPM (Class 3 reference floor: >= ${minWcpm} WCPM), but all ${reqAsked} comprehension questions are required before completing Class 3 observation [S1:p201].`;
    } else if (wcpm >= minWcpm && comprehension.correct >= reqCorrect) {
      statusTyped = "within_reference";
      reason = `Class 3 observation within reference: ${wcpm} WCPM (>= ${minWcpm}) and ${comprehension.correct}/${comprehension.asked} comprehension answers (>= ${reqCorrect}/${reqAsked}) [S1:p201].`;
    } else {
      statusTyped = "below_reference";
      reason = `Class 3 observation below reference: ${wcpm} WCPM (reference >= ${minWcpm}) and ${comprehension.correct}/${comprehension.asked} comprehension (reference >= ${reqCorrect}/${reqAsked}) [S1:p201].`;
    }
  } else {
    statusTyped = "observation_only";
    reason = `Grade ${benchRow.grade} catch-up observation (${wcpm} WCPM) — outside published NIPUN Lakshya (Balvatika–Class 3) [S4:s7].`;
  }

  if (
    uncertainCount > 0 &&
    (stageMode === "orf_band" || stageMode === "orf_min_plus_comprehension") &&
    !isPractice
  ) {
    reason += ` Resolve ${uncertainCount} amber uncertain word(s) to confirm speed range (${wcpmPes}–${wcpmOpt} WCPM).`;
  }

  return {
    metrics: {
      words_total: words.length,
      words_attempted: wordsAttempted,
      words_correct: wordsCorrect,
      errors: errorsFinal,
      omissions,
      substitutions,
      self_corrections: selfCorrections,
      repetitions,
      insertions: insertions.length,
      uncertain_count: uncertainCount,
      line_skips: lineSkips,
      elapsed_sec: elapsedSec,
      wcpm,
      wcpm_optimistic: wcpmOpt,
      wcpm_pessimistic: wcpmPes,
      aksharas_per_min: aksharasPerMin,
      accuracy_pct: accuracyPct,
      prosody,
    },
    benchmark: {
      stage_mode: stageMode,
      scope,
      status: statusTyped,
      state: benchRow.state,
      wcpm_min: benchRow.wcpm_min,
      wcpm_band: benchRow.wcpm_band,
      comprehension_target: benchRow.comprehension,
      language_specific_value: langVal,
      reference_status: refStatus,
      language_caveat: caveat,
      source_refs: benchRow.source_refs ?? [],
      source_conflicts: benchRow.source_conflicts ?? [],
      ecl_codes: benchRow.ecl_codes ?? [],
      circular_ref: benchRow.circular_ref ?? null,
      approved_by: benchRow.approved_by ?? null,
      reason,
    },
  };
}

export function scoreAssessment(params: {
  assessmentId: string;
  studentId: string;
  passageId: string;
  pack: LanguagePackBundle;
  recognizedWords?: RecognizedWordInput[];
  transcript?: string;
  segments?: SpeechSegment[];
  durationMs?: number;
  mode?: AssessmentMode;
  state?: string;
  gradeOverride?: number;
  comprehension?: ComprehensionResult | null;
  notes?: TeacherObservationNotes;
  isPractice?: boolean;
  overrideBenchRow?: BenchmarkRow;
  customPassage?: Partial<PassageItem> & { id: string; text: string; grade: number };
  contentKind?: ContentKind;
}): AssessmentScoringResult {
  const { pack } = params;
  const passage =
    params.customPassage ??
    pack.passages.find((p) => p.id === params.passageId) ??
    pack.passages[0];
  const effKind: ContentKind =
    params.contentKind ??
    (passage.unknown_text_eligible === false || passage.content_kind === "known_text"
      ? "known_text"
      : "unknown_text");
  const grade = params.gradeOverride ?? passage.grade;
  const pTokens = tokenizePassage(passage.text, pack);

  const recWords: RecognizedWordInput[] =
    params.recognizedWords ??
    (params.transcript ?? "")
      .split(/\s+/)
      .filter(Boolean)
      .map((text) => ({ text }));

  const { words, insertions } = alignReading(
    pTokens,
    recWords,
    pack,
    passage.line_break_indices ?? []
  );

  const quality = assignApproximateTimings(words, params.segments ?? [], params.durationMs);
  const benchRow = selectBenchmark(
    pack,
    grade,
    params.state ?? "NATIONAL_REFERENCE",
    params.overrideBenchRow
  );
  const obsNotes: TeacherObservationNotes = params.notes ?? {
    hpc_term: "Term 1 (Baseline)",
    consider_specialist_referral: false,
  };
  const { metrics, benchmark } = computeMetricsAndBenchmark(
    words,
    insertions,
    benchRow,
    quality,
    params.durationMs,
    params.comprehension ?? null,
    obsNotes,
    Boolean(params.isPractice),
    effKind
  );

  return {
    assessment_id: params.assessmentId,
    student_id: params.studentId,
    passage_id: passage.id,
    lang: pack.manifest.code,
    grade,
    stage_mode: benchmark.stage_mode,
    mode: params.mode ?? "simulator",
    readiness_level: pack.profile?.readiness_level ?? pack.manifest.readiness_level ?? "L0",
    content_kind: effKind,
    is_practice: Boolean(params.isPractice),
    approved: false,
    override_count: 0,
    metrics,
    comprehension: params.comprehension ?? null,
    notes: obsNotes,
    benchmark,
    words,
    insertions,
    versions: {
      schema: OBSERVATION_SCHEMA_VERSION,
      engine: ENGINE_VERSION,
      pack: `${pack.manifest.code}@${pack.manifest.version}`,
      benchmarks: `${benchRow.state}:${benchRow.status}`,
    },
  };
}

export function applyWordOverride(
  result: AssessmentScoringResult,
  pack: LanguagePackBundle,
  wordIdx: number,
  newStatus: WordStatus,
  reason = "teacher_override",
  state = "NATIONAL_REFERENCE",
  overrideBenchRow?: BenchmarkRow
): AssessmentScoringResult {
  const updatedWords: AlignedWordResult[] = result.words.map((w) => ({
    ...w,
    aksharas: [...w.aksharas],
  }));

  if (wordIdx >= 0 && wordIdx < updatedWords.length) {
    updatedWords[wordIdx].status_final = newStatus;
    updatedWords[wordIdx].override_reason = reason;
    if (newStatus === "correct") {
      updatedWords[wordIdx].is_hesitation = false;
    }
  }

  const overrideCount = updatedWords.filter((w) => w.status_final !== w.status_auto).length;
  const benchRow = selectBenchmark(pack, result.grade, state, overrideBenchRow);
  const { metrics, benchmark } = computeMetricsAndBenchmark(
    updatedWords,
    result.insertions,
    benchRow,
    result.metrics.prosody.prosody_quality,
    Math.round(result.metrics.elapsed_sec * 1000),
    result.comprehension,
    result.notes,
    result.is_practice,
    result.content_kind ?? "unknown_text"
  );

  return {
    ...result,
    words: updatedWords,
    override_count: overrideCount,
    metrics,
    benchmark,
  };
}

export function applyComprehensionAndNotes(
  result: AssessmentScoringResult,
  pack: LanguagePackBundle,
  comprehension: ComprehensionResult | null,
  notes: TeacherObservationNotes,
  state = "NATIONAL_REFERENCE",
  overrideBenchRow?: BenchmarkRow
): AssessmentScoringResult {
  const benchRow = selectBenchmark(pack, result.grade, state, overrideBenchRow);
  const { metrics, benchmark } = computeMetricsAndBenchmark(
    result.words,
    result.insertions,
    benchRow,
    result.metrics.prosody.prosody_quality,
    Math.round(result.metrics.elapsed_sec * 1000),
    comprehension,
    notes,
    result.is_practice,
    result.content_kind ?? "unknown_text"
  );

  return {
    ...result,
    comprehension,
    notes,
    metrics,
    benchmark,
  };
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function replaceNumberWords(text: string, pack: LanguagePackBundle): string {
  let s = text.normalize("NFC");
  for (const [src, dst] of Object.entries(pack.orthography.numeral_map ?? {})) {
    s = s.replaceAll(src, dst);
  }
  const entries = Object.entries(pack.commands.numbers ?? {}).sort(
    (a, b) => b[0].length - a[0].length
  );
  for (const [word, val] of entries) {
    const re = new RegExp(`(^|\\s)${escapeRegExp(word)}(?=\\s|$)`, "giu");
    s = s.replace(re, `$1${val}`);
  }
  return s;
}

export function parseTeacherCommand(
  rawText: string,
  pack: LanguagePackBundle,
  activeWords?: AlignedWordResult[]
): CommandParseResult {
  const cmdCfg = pack.commands;
  const langCode = pack.manifest.code;
  const norm = replaceNumberWords(rawText.trim(), pack);
  const lower = norm.toLowerCase();
  const slots: ParsedCommandSlots = {};

  const hasPhrase = (phrases: string[] = []) =>
    phrases.some((p) => p && lower.includes(p.toLowerCase()));

  if (hasPhrase(cmdCfg.intents.undo)) {
    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: "UNDO",
      confidence: 0.96,
      needs_confirmation: false,
      slots,
    };
  }
  if (hasPhrase(cmdCfg.intents.redo)) {
    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: "REDO",
      confidence: 0.95,
      needs_confirmation: false,
      slots,
    };
  }
  if (hasPhrase(cmdCfg.intents.next_student)) {
    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: "NEXT_STUDENT",
      confidence: 0.95,
      needs_confirmation: false,
      slots,
    };
  }

  const gradePat = cmdCfg.grade_keywords.map(escapeRegExp).sort((a, b) => b.length - a.length).join("|");
  const secPat = cmdCfg.section_keywords.map(escapeRegExp).sort((a, b) => b.length - a.length).join("|");
  const rollPat = cmdCfg.roll_keywords.map(escapeRegExp).sort((a, b) => b.length - a.length).join("|");
  const lvlPat = cmdCfg.level_keywords.map(escapeRegExp).sort((a, b) => b.length - a.length).join("|");

  const gradeMatch = gradePat ? new RegExp(`(?:${gradePat})\\s*[:\\-]?\\s*(\\d{1,2})`, "iu").exec(norm) : null;
  const secMatch = secPat ? new RegExp(`(?:${secPat})\\s*[:\\-]?\\s*([a-dA-Dअ-द])`, "iu").exec(norm) : null;
  const rollMatch = rollPat ? new RegExp(`(?:${rollPat})\\s*[:\\-]?\\s*(\\d{1,3})`, "iu").exec(norm) : null;
  const lvlMatch = lvlPat ? new RegExp(`(?:${lvlPat})\\s*[:\\-]?\\s*(\\d{1})`, "iu").exec(norm) : null;

  if (gradeMatch || rollMatch) {
    if (gradeMatch) {
      const g = Number.parseInt(gradeMatch[1], 10);
      if (g >= 1 && g <= 8) slots.grade = g;
    }
    if (secMatch) {
      const secMap: Record<string, string> = { अ: "A", ब: "B", क: "C", द: "D" };
      const rawSec = secMatch[1].toUpperCase();
      slots.section = secMap[rawSec] ?? rawSec;
    } else if (gradeMatch) {
      const after = norm.slice(gradeMatch.index + gradeMatch[0].length).trim();
      const compact = /^([A-Da-d])\b/.exec(after);
      if (compact) slots.section = compact[1].toUpperCase();
    }
    if (rollMatch) slots.roll_no = Number.parseInt(rollMatch[1], 10);
    if (lvlMatch) slots.passage_level = Number.parseInt(lvlMatch[1], 10);

    const stopWords = new Set(
      [
        ...cmdCfg.grade_keywords,
        ...cmdCfg.section_keywords,
        ...cmdCfg.roll_keywords,
        ...cmdCfg.level_keywords,
        "number",
        "नंबर",
        "नाम",
        "name",
      ].map((x) => x.toLowerCase())
    );
    const nameTokens = norm
      .split(/\s+/)
      .map((t) => t.replace(/[^\p{L}\p{M}]/gu, ""))
      .filter((t) => t.length > 1 && !/^\d+$/.test(t) && !stopWords.has(t.toLowerCase()));
    if (nameTokens.length) {
      const last = nameTokens.at(-1)!;
      slots.student_name = /^[a-z]+$/i.test(last)
        ? last[0].toUpperCase() + last.slice(1).toLowerCase()
        : last;
    }

    const missingCore = slots.grade === undefined || slots.roll_no === undefined;
    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: "SET_STUDENT",
      confidence: missingCore ? 0.82 : 0.94,
      needs_confirmation: missingCore,
      confirmation_prompt: missingCore ? "Confirm class and roll number?" : undefined,
      slots,
    };
  }

  let overrideIntent: TeacherCommandIntent | null = null;
  const triggerWords = new Set<string>();
  const intentPairs: [string[], TeacherCommandIntent][] = [
    [cmdCfg.intents.approve_word, "APPROVE_WORD"],
    [cmdCfg.intents.mark_wrong, "MARK_WRONG"],
    [cmdCfg.intents.mark_omitted, "MARK_OMITTED"],
  ];

  for (const [phrases, intentEnum] of intentPairs) {
    for (const p of phrases ?? []) {
      if (p && lower.includes(p.toLowerCase())) {
        overrideIntent = intentEnum;
        for (const tw of p.toLowerCase().split(/\s+/)) triggerWords.add(tw);
      }
    }
  }

  if (overrideIntent) {
    for (const fw of ["word", "tha", "thi", "karo", "please", "ko", "शब्द", "था", "बोला", "पढ़ा", "mark"]) {
      triggerWords.add(fw);
    }
    const queryCandidates = norm
      .split(/\s+/)
      .filter((t) => normalizeToken(t, pack) && !triggerWords.has(t.toLowerCase()));
    const targetQuery = queryCandidates[0] ?? "";
    slots.target_word_query = targetQuery;

    if (activeWords?.length && targetQuery) {
      const allAttempted = activeWords.filter((w) => w.status_final !== "unattempted");
      let pool =
        overrideIntent === "APPROVE_WORD"
          ? allAttempted.filter((w) => w.status_final !== "correct")
          : allAttempted;
      if (!pool.length) pool = allAttempted;

      let scored = pool
        .map((w) => ({ w, d: phonDistance(targetQuery, w.expected, pack) }))
        .sort((a, b) => a.d - b.d);

      if ((!scored.length || scored[0].d > 0.45) && pool.length < allAttempted.length) {
        scored = allAttempted
          .map((w) => ({ w, d: phonDistance(targetQuery, w.expected, pack) }))
          .sort((a, b) => a.d - b.d);
      }

      if (scored.length && scored[0].d <= 0.6) {
        if (
          scored.length >= 2 &&
          scored[1].d - scored[0].d < 0.2 &&
          scored[1].d <= 0.55
        ) {
          slots.ambiguous_candidates = [
            { idx: scored[0].w.idx, expected: scored[0].w.expected, distance: scored[0].d },
            { idx: scored[1].w.idx, expected: scored[1].w.expected, distance: scored[1].d },
          ];
          return {
            raw_text: rawText,
            normalized_text: norm,
            detected_lang: langCode,
            intent: overrideIntent,
            confidence: 0.72,
            needs_confirmation: true,
            confirmation_prompt: `Did you mean '${scored[0].w.expected}' or '${scored[1].w.expected}'?`,
            slots,
          };
        }
        slots.matched_word_indices = [scored[0].w.idx];
        return {
          raw_text: rawText,
          normalized_text: norm,
          detected_lang: langCode,
          intent: overrideIntent,
          confidence: Math.round(Math.max(0.78, 1 - scored[0].d * 0.4) * 100) / 100,
          needs_confirmation: false,
          slots,
        };
      }
    }

    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: overrideIntent,
      confidence: 0.68,
      needs_confirmation: true,
      confirmation_prompt: "Tap the word chip you want to update.",
      slots,
    };
  }

  if (hasPhrase(cmdCfg.intents.save)) {
    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: "SAVE",
      confidence: 0.93,
      needs_confirmation: false,
      slots,
    };
  }

  if (hasPhrase(cmdCfg.intents.start_reading)) {
    return {
      raw_text: rawText,
      normalized_text: norm,
      detected_lang: langCode,
      intent: "START_READING",
      confidence: 0.92,
      needs_confirmation: false,
      slots,
    };
  }

  return {
    raw_text: rawText,
    normalized_text: norm,
    detected_lang: langCode,
    intent: "UNKNOWN",
    confidence: 0.25,
    needs_confirmation: true,
    confirmation_prompt: "Try saying student class & roll, or '<word> sahi bola approve'.",
    slots,
  };
}
