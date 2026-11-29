/**
 * MOD-03: Browser Web Worker executing Isomorphic ORF Scoring & Overrides off the main UI thread (<5ms).
 */

import {
  applyWordOverride,
  parseTeacherCommand,
  scoreAssessment,
} from "@vaani/orf-engine";

self.onmessage = (event: MessageEvent) => {
  const { id, action, payload } = event.data;
  try {
    if (action === "SCORE") {
      const result = scoreAssessment(payload);
      self.postMessage({ id, ok: true, result });
    } else if (action === "OVERRIDE") {
      const result = applyWordOverride(
        payload.result,
        payload.pack,
        payload.wordIdx,
        payload.newStatus,
        payload.reason
      );
      self.postMessage({ id, ok: true, result });
    } else if (action === "PARSE_CMD") {
      const result = parseTeacherCommand(payload.text, payload.pack, payload.activeWords);
      self.postMessage({ id, ok: true, result });
    }
  } catch (err: any) {
    self.postMessage({ id, ok: false, error: err?.message ?? String(err) });
  }
};
