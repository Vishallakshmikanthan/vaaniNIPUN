/**
 * MOD-04: Classroom Audio Capture, Pre-Flight SNR Gate, AudioWorklet VAD,
 * 16 kbps VoIP Opus Compression (~120 KB / 60s), and Instant Word-Slice Audio Replay.
 */

import type { SpeechSegment } from "@vaani/contracts";
import { localDB, saveLocalAudioWithTTL } from "./localStore";

export interface VadLiveTelemetry {
  nowMs: number;
  db: number;
  noiseFloorDb: number;
  voiceProb: number;
  isSpeaking: boolean;
  clipped: boolean;
}

export interface PrecheckResult {
  passed: boolean;
  ambientDb: number;
  clipped: boolean;
  recommendation: string;
}

export function hasLiveSpeechRecognitionSupport(): boolean {
  if (typeof window === "undefined") return false;
  const w = window as any;
  if (w.VaaniAndroidSpeech?.isAvailable) {
    try {
      if (w.VaaniAndroidSpeech.isAvailable()) return true;
    } catch {
      // ignore bridge check error
    }
  }
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export async function runAmbientNoisePrecheck(durationMs = 1200): Promise<PrecheckResult> {
  if (!navigator.mediaDevices?.getUserMedia) {
    return {
      passed: false,
      ambientDb: -60,
      clipped: false,
      recommendation: "Microphone unavailable in this browser context. Use 1-Click Classroom Simulator or Live Manual Tap mode.",
    };
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      sampleRate: 16000,
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
    },
  });

  const ctx = new AudioContext({ sampleRate: 16000 });
  const src = ctx.createMediaStreamSource(stream);
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 512;
  src.connect(analyser);

  const buf = new Float32Array(analyser.fftSize);
  const samplesDb: number[] = [];
  let clipped = false;

  const start = performance.now();
  while (performance.now() - start < durationMs) {
    analyser.getFloatTimeDomainData(buf);
    let sumSq = 0;
    for (let i = 0; i < buf.length; i++) {
      if (Math.abs(buf[i]) >= 0.944) clipped = true;
      sumSq += buf[i] * buf[i];
    }
    const rms = Math.sqrt(sumSq / buf.length);
    samplesDb.push(20 * Math.log10(Math.max(rms, 1e-6)));
    await new Promise((r) => setTimeout(r, 80));
  }

  stream.getTracks().forEach((t) => t.stop());
  await ctx.close();

  samplesDb.sort((a, b) => a - b);
  const medianDb = Math.round((samplesDb[Math.floor(samplesDb.length / 2)] ?? -48) * 10) / 10;
  const tooNoisy = medianDb > -28.0;

  return {
    passed: !tooNoisy && !clipped,
    ambientDb: medianDb,
    clipped,
    recommendation: clipped
      ? "Input clipping detected (>= -0.5 dBFS). Hold the phone 15–20 cm from the child."
      : tooNoisy
        ? `High classroom noise (${medianDb} dBFS > -28 dBFS). Move away from ceiling fan/corridor or use Live Tap Mode.`
        : `Quiet acoustic floor (${medianDb} dBFS) — optimal for Dual-Pass ORF capture.`,
  };
}

export class ClassroomAudioSession {
  private stream: MediaStream | null = null;
  private audioCtx: AudioContext | null = null;
  private workletNode: AudioWorkletNode | null = null;
  private recorder: MediaRecorder | null = null;
  private chunks: BlobPart[] = [];
  private segments: SpeechSegment[] = [];
  private recognition: any = null;
  private usingNativeAndroidBridge = false;
  private sessionStartMs = 0;
  private lastSegmentStartMs: number | null = null;
  private interimTranscript = "";
  private finalTranscript = "";
  private isActive = false;

  async start(params: {
    langBcp47: string;
    enableWebSpeech: boolean;
    onTelemetry: (t: VadLiveTelemetry) => void;
    onTranscript?: (text: string, isFinal: boolean) => void;
  }): Promise<void> {
    this.chunks = [];
    this.segments = [];
    this.interimTranscript = "";
    this.finalTranscript = "";
    this.isActive = true;
    this.usingNativeAndroidBridge = false;
    this.sessionStartMs = performance.now();
    this.lastSegmentStartMs = null;

    const nativeBridge = typeof window !== "undefined" ? (window as any).VaaniAndroidSpeech : null;
    if (params.enableWebSpeech && nativeBridge?.startListening) {
      // On Android APK, native SpeechRecognizer requires exclusive mic access (getUserMedia blocks it with ERROR_AUDIO)
      this.usingNativeAndroidBridge = true;
      (window as any).__onVaaniAndroidSpeech = (chunk: string, isFinal: boolean, rmsDb: number) => {
        if (!this.isActive && !isFinal) return;
        const nowRel = Math.round(performance.now() - this.sessionStartMs);
        if (typeof rmsDb === "number" && !chunk) {
          const approxDb = Math.max(-58, Math.min(-6, Math.round((-42 + rmsDb * 2.8) * 10) / 10));
          const prob = Math.max(0, Math.min(1, (rmsDb + 2) / 12));
          params.onTelemetry({
            nowMs: nowRel,
            db: approxDb,
            noiseFloorDb: -45,
            voiceProb: prob,
            isSpeaking: rmsDb > 1.5,
            clipped: rmsDb > 11.5,
          });
          return;
        }
        if (chunk) {
          if (this.lastSegmentStartMs === null) {
            this.lastSegmentStartMs = Math.max(0, nowRel - 350);
          }
          if (isFinal) {
            this.finalTranscript = `${this.finalTranscript} ${chunk}`.trim();
            this.interimTranscript = "";
            this.segments.push({
              start_ms: this.lastSegmentStartMs,
              end_ms: Math.max(this.lastSegmentStartMs + 250, nowRel),
            });
            this.lastSegmentStartMs = null;
          } else {
            this.interimTranscript = chunk;
          }
          params.onTranscript?.(
            `${this.finalTranscript} ${this.interimTranscript}`.trim(),
            isFinal
          );
        }
      };
      nativeBridge.startListening(params.langBcp47, true);
      return;
    }

    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        sampleRate: 16000,
        echoCancellation: false,
        noiseSuppression: false,
        autoGainControl: false,
      },
    });

    this.audioCtx = new AudioContext({ sampleRate: 16000 });
    await this.audioCtx.audioWorklet.addModule("/vad-worklet.js");
    const source = this.audioCtx.createMediaStreamSource(this.stream);
    this.workletNode = new AudioWorkletNode(this.audioCtx, "classroom-vad-processor");

    this.workletNode.port.onmessage = (ev) => {
      if (ev.data?.type === "segment") {
        this.segments.push(ev.data.segment);
      } else if (ev.data?.type === "telemetry") {
        params.onTelemetry(ev.data as VadLiveTelemetry);
      }
    };
    source.connect(this.workletNode);

    // 16 kbps VoIP Opus encoding (~120 KB per 60s reading for 2G resilience)
    const preferredMime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : MediaRecorder.isTypeSupported("audio/ogg;codecs=opus")
        ? "audio/ogg;codecs=opus"
        : "";

    this.recorder = new MediaRecorder(this.stream, {
      ...(preferredMime ? { mimeType: preferredMime } : {}),
      audioBitsPerSecond: 16000,
    });
    this.recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) this.chunks.push(e.data);
    };
    this.recorder.start(250);

    if (params.enableWebSpeech) {
      const SpeechRec =
        (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SpeechRec) {
        const rec = new SpeechRec();
        rec.lang = params.langBcp47;
        rec.continuous = true;
        rec.interimResults = true;
        rec.onresult = (event: any) => {
          let interim = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const txt = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              this.finalTranscript += " " + txt;
            } else {
              interim += txt;
            }
          }
          this.interimTranscript = interim;
          params.onTranscript?.(
            `${this.finalTranscript} ${this.interimTranscript}`.trim(),
            Boolean(!interim)
          );
        };
        rec.onend = () => {
          // Auto-restart continuous session if child pauses >3s while recording is still active
          if (this.isActive) {
            try {
              rec.start();
            } catch {
              // Ignore if already started
            }
          }
        };
        try {
          rec.start();
          this.recognition = rec;
        } catch {
          this.recognition = null;
        }
      }
    }
  }

  async stop(assessmentId: string, retainLocalSlice = true): Promise<{
    opusBlob: Blob;
    sizeBytes: number;
    segments: SpeechSegment[];
    transcript: string;
  }> {
    this.isActive = false;

    if (this.usingNativeAndroidBridge) {
      const nativeBridge = typeof window !== "undefined" ? (window as any).VaaniAndroidSpeech : null;
      try {
        nativeBridge?.stopListening?.();
      } catch {
        // ignore
      }
      await new Promise((r) => setTimeout(r, 380));
      (window as any).__onVaaniAndroidSpeech = undefined;
      return {
        opusBlob: new Blob([], { type: "audio/webm;codecs=opus" }),
        sizeBytes: 0,
        segments: this.segments,
        transcript: `${this.finalTranscript} ${this.interimTranscript}`.trim(),
      };
    }

    if (this.recognition) {
      try {
        this.recognition.stop();
      } catch {
        // ignore
      }
      // Allow pending WebSpeech `onresult` event to flush before reading transcript
      await new Promise((r) => setTimeout(r, 250));
    }

    const opusBlob = await new Promise<Blob>((resolve) => {
      if (!this.recorder || this.recorder.state === "inactive") {
        resolve(new Blob(this.chunks, { type: "audio/webm;codecs=opus" }));
        return;
      }
      this.recorder.onstop = () => {
        resolve(
          new Blob(this.chunks, {
            type: this.recorder?.mimeType || "audio/webm;codecs=opus",
          })
        );
      };
      this.recorder.stop();
    });

    this.workletNode?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    if (this.audioCtx && this.audioCtx.state !== "closed") {
      await this.audioCtx.close();
    }

    if (retainLocalSlice && opusBlob.size > 0) {
      await saveLocalAudioWithTTL(assessmentId, opusBlob, 24);
    }

    return {
      opusBlob,
      sizeBytes: opusBlob.size,
      segments: this.segments,
      transcript: `${this.finalTranscript} ${this.interimTranscript}`.trim(),
    };
  }
}

/**
 * Replay exact word slice `[start_ms - 150, end_ms + 150]` from local IndexedDB Opus ring (`MOD-04`),
 * falling back to native browser SpeechSynthesis pronunciation preview in Simulator mode!
 */
export async function replayWordAudioSlice(params: {
  assessmentId: string;
  wordText: string;
  langBcp47: string;
  startMs: number | null;
  endMs: number | null;
}): Promise<"local_slice" | "tts_preview"> {
  const stored = await localDB.audio_blobs.get(params.assessmentId);
  if (stored && stored.blob.size > 0 && params.startMs !== null && params.endMs !== null) {
    try {
      const ctx = new AudioContext();
      const arrayBuf = await stored.blob.arrayBuffer();
      const audioBuf = await ctx.decodeAudioData(arrayBuf);
      const offsetSec = Math.max(0, (params.startMs - 150) / 1000);
      const durSec = Math.max(0.35, (params.endMs - params.startMs + 300) / 1000);
      const src = ctx.createBufferSource();
      src.buffer = audioBuf;
      src.connect(ctx.destination);
      src.start(0, offsetSec, Math.min(durSec, Math.max(0.1, audioBuf.duration - offsetSec)));
      src.onended = () => {
        void ctx.close();
      };
      return "local_slice";
    } catch {
      // Fall through to browser speech synthesis preview
    }
  }

  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(params.wordText);
    utter.lang = params.langBcp47;
    utter.rate = 0.88;
    window.speechSynthesis.speak(utter);
  }
  return "tts_preview";
}
