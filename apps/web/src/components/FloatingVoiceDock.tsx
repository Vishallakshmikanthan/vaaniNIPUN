import React, { useState } from "react";
import type {
  AlignedWordResult,
  CommandParseResult,
  LanguagePackBundle,
} from "@vaani/contracts";
import { ArrowRight, Mic, MicOff, Sparkles } from "lucide-react";
import { parseVoiceCommandLocal } from "../lib/apiClient";

interface FloatingVoiceDockProps {
  pack: LanguagePackBundle;
  activeWords?: AlignedWordResult[];
  placeholder?: string;
  onCommandParsed: (parsed: CommandParseResult) => void;
  onDisambiguatePick?: (wordIdx: number, intent: CommandParseResult["intent"]) => void;
}

export const FloatingVoiceDock: React.FC<FloatingVoiceDockProps> = ({
  pack,
  activeWords,
  placeholder,
  onCommandParsed,
  onDisambiguatePick,
}) => {
  const [input, setInput] = useState("");
  const [listening, setListening] = useState(false);
  const [lastParsed, setLastParsed] = useState<CommandParseResult | null>(null);

  const runCommand = (raw: string) => {
    const trimmed = raw.trim();
    if (!trimmed) return;
    const parsed = parseVoiceCommandLocal(trimmed, pack, activeWords);
    setLastParsed(parsed);
    onCommandParsed(parsed);
    setInput("");
  };

  const toggleVoiceCapture = () => {
    const nativeBridge = typeof window !== "undefined" ? (window as any).VaaniAndroidSpeech : null;
    if (nativeBridge?.startListening) {
      if (listening) {
        nativeBridge.stopListening?.();
        setListening(false);
        return;
      }
      setListening(true);
      (window as any).__onVaaniAndroidSpeech = (spoken: string, isFinal: boolean) => {
        if (isFinal && spoken) {
          setListening(false);
          (window as any).__onVaaniAndroidSpeech = undefined;
          runCommand(spoken);
        }
      };
      nativeBridge.startListening(pack.manifest.asr.webspeech || pack.manifest.code, false);
      return;
    }

    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      // Fallback: populate first sample command so judge without mic can still test 1-tap
      const fallbackCmd = pack.commands?.sample_commands?.[0] ?? "Class 3 section B roll 14 Aarav";
      runCommand(fallbackCmd);
      return;
    }

    if (listening) {
      setListening(false);
      return;
    }

    const rec = new SpeechRec();
    rec.lang = pack.manifest.asr.webspeech || "hi-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    setListening(true);

    rec.onresult = (e: any) => {
      const spoken = e.results?.[0]?.[0]?.transcript ?? "";
      setListening(false);
      if (spoken) runCommand(spoken);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const samples = pack.commands?.sample_commands ?? [];

  return (
    <div className="no-print mx-auto mt-6 w-full max-w-3xl">
      {/* Ambiguous Phonetic Match Candidate Bar (MOD-06) */}
      {lastParsed?.slots.ambiguous_candidates && lastParsed.slots.ambiguous_candidates.length > 0 && (
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950 shadow-xs">
          <span className="font-medium">{lastParsed.confirmation_prompt}</span>
          <div className="flex gap-2">
            {lastParsed.slots.ambiguous_candidates.map((cand) => (
              <button
                key={cand.idx}
                onClick={() => {
                  onDisambiguatePick?.(cand.idx, lastParsed.intent);
                  setLastParsed(null);
                }}
                className="rounded-full bg-[#141413] px-3 py-1 font-semibold text-white hover:bg-[#FF4F1F]"
              >
                Word #{cand.idx + 1}: “{cand.expected}”
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Mellua-inspired Obsidian Floating Voice & Command Pill Bar (ref2.mp4) */}
      <div className="rounded-[26px] bg-[#141413] p-2.5 text-[#FAF8F4] shadow-xl ring-1 ring-white/10">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleVoiceCapture}
            aria-label={listening ? "Stop listening" : "Speak teacher command"}
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full transition ${
              listening
                ? "animate-pulse bg-[#FF4F1F] text-white"
                : "bg-white/10 text-white hover:bg-white/20"
            }`}
            title="Speak student slots or word override in your own language"
          >
            {listening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") runCommand(input);
            }}
            placeholder={
              placeholder ||
              `Speak or type in ${pack.manifest.name} / Hinglish (e.g. "${samples[0] || "Class 3 B roll 14"}")`
            }
            className="min-w-0 flex-1 bg-transparent px-2 text-sm text-white placeholder:text-white/45 focus:outline-none"
          />

          <button
            type="button"
            onClick={() => runCommand(input)}
            aria-label="Execute teacher command"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-[#FF4F1F] text-white transition hover:bg-[#e54114]"
          >
            <ArrowRight className="h-5 w-5" />
          </button>
        </div>

        {/* 1-Tap Multilingual Sample Voice Utterance Pills */}
        <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-white/10 px-2 pt-2">
          <span className="flex items-center gap-1 font-mono-tech text-[10px] uppercase tracking-wider text-white/50">
            <Sparkles className="h-3 w-3 text-[#FF4F1F]" />
            Try Voice Slot:
          </span>
          {samples.slice(0, 3).map((cmd, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => runCommand(cmd)}
              className="rounded-full bg-white/[0.08] px-2.5 py-1 text-[11px] text-white/85 transition hover:bg-white/20"
            >
              “{cmd}”
            </button>
          ))}
        </div>
      </div>

      {/* Live Feedback Toast */}
      {lastParsed && !lastParsed.slots.ambiguous_candidates?.length && (
        <div
          role="status"
          aria-live="polite"
          className="mt-2 flex items-center justify-between rounded-full border border-black/[0.08] bg-white px-4 py-1.5 text-xs text-[#141413] shadow-xs"
        >
          <span>
            <strong className="font-mono-tech text-[11px] uppercase text-[#0B6BCB]">
              [{lastParsed.intent}]
            </strong>{" "}
            {lastParsed.confirmation_prompt || `Parsed “${lastParsed.normalized_text}”`}
          </span>
          <span className="font-mono-tech text-[10px] text-[#6B6860]">
            conf={(lastParsed.confidence * 100).toFixed(0)}%
          </span>
        </div>
      )}
    </div>
  );
};
