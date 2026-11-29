/**
 * MOD-04: Classroom AudioWorkletProcessor (16 kHz Mono Frame Aggregator + Spectral/Adaptive Hysteresis VAD).
 * Processes 512-sample (32ms) frames, tracks running low-percentile ambient fan noise floor,
 * detects clipping (>= -0.5 dBFS), and emits speech onset/offset segments with hysteresis:
 *   min_speech_ms = 120, hangover_ms = 180, merge_gap_ms = 100.
 */
class ClassroomVadProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frameBuffer = new Float32Array(512);
    this.writeIndex = 0;
    this.totalSamples = 0;
    this.noiseFloorDb = -52.0;
    this.isSpeaking = false;
    this.speechStartMs = 0;
    this.lastVoiceMs = 0;
    this.segments = [];
    this.clipped = false;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) return true;
    const channel = input[0];

    for (let i = 0; i < channel.length; i++) {
      const sample = channel[i];
      if (Math.abs(sample) >= 0.944) {
        this.clipped = true;
      }
      this.frameBuffer[this.writeIndex++] = sample;
      this.totalSamples++;

      if (this.writeIndex >= 512) {
        this.analyzeFrame(this.frameBuffer);
        this.writeIndex = 0;
      }
    }
    return true;
  }

  analyzeFrame(frame) {
    let sumSq = 0;
    let zeroCrossings = 0;
    for (let i = 0; i < frame.length; i++) {
      sumSq += frame[i] * frame[i];
      if (i > 0 && ((frame[i] >= 0 && frame[i - 1] < 0) || (frame[i] < 0 && frame[i - 1] >= 0))) {
        zeroCrossings++;
      }
    }
    const rms = Math.sqrt(sumSq / frame.length);
    const db = 20 * Math.log10(Math.max(rms, 1e-6));
    const zcr = zeroCrossings / frame.length;
    const nowMs = Math.round((this.totalSamples / sampleRate) * 1000);

    // Adaptive ambient noise floor tracker (slow upward drift so steady ceiling-fan hum is rejected)
    if (!this.isSpeaking) {
      this.noiseFloorDb = 0.96 * this.noiseFloorDb + 0.04 * Math.min(db, -22);
    }

    const snrDb = db - this.noiseFloorDb;
    // Voice probability proxy combining SNR above fan hum + vocal ZCR band (Silero-compatible hysteresis)
    const voiceProb = Math.max(0, Math.min(1, (snrDb - 4.5) / 14.0)) * (zcr > 0.42 ? 0.65 : 1.0);

    if (!this.isSpeaking && voiceProb >= 0.55) {
      this.isSpeaking = true;
      this.speechStartMs = nowMs;
      this.lastVoiceMs = nowMs;
    } else if (this.isSpeaking) {
      if (voiceProb >= 0.35) {
        this.lastVoiceMs = nowMs;
      } else if (nowMs - this.lastVoiceMs >= 180) {
        const endMs = this.lastVoiceMs + 60;
        if (endMs - this.speechStartMs >= 120) {
          const prev = this.segments[this.segments.length - 1];
          if (prev && this.speechStartMs - prev.end_ms <= 100) {
            prev.end_ms = endMs;
          } else {
            const seg = { start_ms: this.speechStartMs, end_ms: endMs };
            this.segments.push(seg);
            this.port.postMessage({ type: "segment", segment: seg });
          }
        }
        this.isSpeaking = false;
      }
    }

    this.port.postMessage({
      type: "telemetry",
      nowMs,
      db: Math.round(db * 10) / 10,
      noiseFloorDb: Math.round(this.noiseFloorDb * 10) / 10,
      voiceProb: Math.round(voiceProb * 100) / 100,
      isSpeaking: this.isSpeaking,
      clipped: this.clipped,
    });
  }
}

registerProcessor("classroom-vad-processor", ClassroomVadProcessor);
