import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import type { LanguagePackBundle, PackManifest } from "@vaani/contracts";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Cpu,
  FileCheck2,
  KeyRound,
  Languages,
  PlusCircle,
  Sparkles,
} from "lucide-react";
import {
  createStateBenchmarkOverride,
  fetchLanguagePackBundle,
  fetchStateBenchmarkOverrides,
  getApiBaseUrl,
  type StateOverrideItem,
} from "../lib/apiClient";

interface PacksAndGovernanceViewProps {
  manifests: PackManifest[];
  activeStateCode: string;
  onSelectStateCode: (state: string) => void;
  simulateOffline: boolean;
  focusMode?: "languages" | "scert" | "all";
  readingLang?: string;
  onSelectReadingLang?: (code: string) => void;
  onQuickDemo?: (code: string) => void;
}

export const PacksAndGovernanceView: React.FC<PacksAndGovernanceViewProps> = ({
  manifests,
  activeStateCode,
  onSelectStateCode,
  simulateOffline,
  focusMode = "all",
  readingLang,
  onSelectReadingLang,
  onQuickDemo,
}) => {
  const params = useParams<{ langCode?: string }>();
  const navigate = useNavigate();
  const [selectedCode, setSelectedCode] = useState(params.langCode || readingLang || "hi-IN");
  const [bundle, setBundle] = useState<LanguagePackBundle | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [providers, setProviders] = useState<any[]>([]);
  const [overrides, setOverrides] = useState<StateOverrideItem[]>([]);

  // State SCERT Override Form State (WP-09 / AC-07)
  const [scertState, setScertState] = useState("IN-UP");
  const [scertGrade, setScertGrade] = useState<number>(3);
  const [scertWcpm, setScertWcpm] = useState<number>(55);
  const [scertCircular, setScertCircular] = useState("SCERT-UP/FLN/2026/042");
  const [scertApprover, setScertApprover] = useState("SCERT Academic Coordinator");
  const [scertDate, setScertDate] = useState("2026-04-01");
  const [scertMsg, setScertMsg] = useState<string | null>(null);

  const loadOverrides = () => {
    fetchStateBenchmarkOverrides(undefined, simulateOffline)
      .then(setOverrides)
      .catch(() => null);
  };

  useEffect(() => {
    if (params.langCode && params.langCode !== selectedCode) {
      setSelectedCode(params.langCode);
    }
  }, [params.langCode]);

  useEffect(() => {
    let active = true;
    setLoadError(null);
    fetchLanguagePackBundle(selectedCode, simulateOffline)
      .then((b) => {
        if (active) setBundle(b);
      })
      .catch((err) => {
        if (active) setLoadError(err instanceof Error ? err.message : "Could not load language pack");
      });
    return () => {
      active = false;
    };
  }, [selectedCode, simulateOffline]);

  useEffect(() => {
    loadOverrides();
    if (simulateOffline) return;
    const base = getApiBaseUrl();
    fetch(`${base}/v1/providers/capabilities`)
      .then((r) => (r.ok && (r.headers.get("content-type") || "").includes("application/json") ? r.json() : null))
      .then((d) => {
        if (d?.providers) setProviders(d.providers);
      })
      .catch(() => null);
  }, [simulateOffline]);

  const handleRegisterScertOverride = async () => {
    if (!scertCircular.trim() || !scertApprover.trim()) {
      setScertMsg("Circular reference and approver name are mandatory [S1:p188,p199].");
      return;
    }
    try {
      await createStateBenchmarkOverride(
        {
          state_code: scertState,
          lang: selectedCode,
          grade: scertGrade,
          stage_mode: scertGrade === 2 ? "orf_band" : "orf_min_plus_comprehension",
          wcpm_min: scertGrade === 3 ? scertWcpm : null,
          wcpm_band:
            scertGrade === 2 ? { lower: scertWcpm - 10, upper: scertWcpm, approximate: true } : null,
          comprehension: scertGrade === 3 ? { asked: 4, min_correct: 3 } : { asked: 3, min_correct: null },
          circular_ref: scertCircular,
          effective_date: scertDate,
          approved_by: scertApprover,
        },
        simulateOffline
      );
      onSelectStateCode(scertState.toUpperCase());
      setScertMsg(
        `Registered & activated ${scertState.toUpperCase()} SCERT override for ${selectedCode} Class ${scertGrade} (audited).`
      );
      loadOverrides();
    } catch (err: any) {
      setScertMsg(err?.message || "Failed to register override.");
    }
  };

  return (
    <div className="space-y-6">
      {/* 18-Language Pack Governance & Classroom Launcher */}
      {focusMode !== "scert" && (
        <section className="grid gap-6 lg:grid-cols-12">
          <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-4">
            <div className="flex items-center justify-between font-mono-tech text-[11px] uppercase text-[#6B6860]">
              <span className="flex items-center gap-1.5">
                <Languages className="h-4 w-4 text-[#FF4F1F]" />
                {manifests.length || 18} Validated Indian Packs
              </span>
            </div>
            <div className="mt-4 max-h-[520px] space-y-2 overflow-y-auto pr-1">
              {manifests.map((m) => (
                <button
                  key={m.code}
                  type="button"
                  onClick={() => {
                    setSelectedCode(m.code);
                    if (focusMode === "languages") {
                      navigate(`/languages/${m.code}`);
                    }
                  }}
                  className={`flex w-full items-center justify-between rounded-2xl border px-3.5 py-2.5 text-left transition ${
                    selectedCode === m.code
                      ? "border-[#141413] bg-[#141413] text-white"
                      : "border-black/[0.07] bg-[#FAF8F4] text-[#141413] hover:bg-black/[0.04]"
                  }`}
                >
                  <div>
                    <div className="text-sm font-bold">
                      {m.name_native} · {m.name}
                    </div>
                    <div
                      className={`text-[10px] ${
                        selectedCode === m.code ? "text-white/70" : "text-[#6B6860]"
                      }`}
                    >
                      {m.region_label}
                    </div>
                  </div>
                  <span className="rounded-full bg-[#FF4F1F]/90 px-2 py-0.5 font-mono-tech text-[10px] font-bold text-white">
                    {m.readiness_level || "L0"}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-8">
            {bundle ? (
              <div className="space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-black/[0.07] pb-4">
                  <div>
                    <span className="font-mono-tech text-xs text-[#FF4F1F]">
                      {bundle.manifest.code} · {bundle.manifest.script} · dir={bundle.manifest.dir} ·{" "}
                      {(bundle.manifest.wave || "wave_1").toUpperCase()}
                    </span>
                    <h3 className="mt-1 font-editorial text-3xl text-[#141413]">
                      {bundle.manifest.name_native} ({bundle.manifest.name}) — Level{" "}
                      {bundle.profile?.readiness_level || bundle.manifest.readiness_level || "L0"}
                    </h3>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        onSelectReadingLang?.(bundle.manifest.code);
                        navigate("/assess/ready");
                      }}
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#FF4F1F]"
                    >
                      <BookOpen className="h-3.5 w-3.5" />
                      <span>Observe in {bundle.manifest.name}</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>

                    {onQuickDemo && (
                      <button
                        type="button"
                        onClick={() => onQuickDemo(bundle.manifest.code)}
                        className="inline-flex items-center gap-1.5 rounded-full bg-[#FF4F1F] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#e14114]"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        <span>Sample Demo</span>
                      </button>
                    )}
                  </div>
                </div>

                {bundle.profile && (
                  <div className="rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-xs text-sky-950">
                    <div>
                      <strong>Readiness ({bundle.profile.readiness_level}):</strong>{" "}
                      {bundle.profile.readiness_summary}
                    </div>
                    <div className="mt-1.5">
                      <strong>Orthographic Caveat:</strong> {bundle.profile.orthographic_complexity_note}
                    </div>
                  </div>
                )}

                {/* Unseen Passages Preview in Selected Language */}
                <div>
                  <h4 className="font-mono-tech text-[11px] font-bold uppercase text-[#6B6860]">
                    Bundled Offline Unseen Passages ({bundle.passages.length} Stage Texts)
                  </h4>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {bundle.passages.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => {
                          onSelectReadingLang?.(bundle.manifest.code);
                          navigate(`/assess/ready?grade=${p.grade}`);
                        }}
                        className="flex flex-col justify-between rounded-xl border border-black/[0.08] bg-[#FAF8F4] p-3 text-left transition hover:border-[#141413] hover:bg-white"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono-tech text-[10px] font-bold uppercase text-[#FF4F1F]">
                            {p.grade === 0 ? "Balvatika" : `Class ${p.grade}`}
                          </span>
                          <span className="font-mono-tech text-[10px] text-[#6B6860]">
                            {(p.questions?.length ?? 0) > 0 ? `${p.questions.length} Qs` : "Cards / Sentences"}
                          </span>
                        </div>
                        <div dir={bundle.manifest.dir} className="mt-1 text-sm font-bold text-[#141413]">
                          {p.title}
                        </div>
                        <div className="text-[11px] text-[#5C5952]">{p.title_en}</div>
                      </button>
                    ))}
                  </div>
                </div>

                {/* Verified ASR Matrix */}
                {bundle.profile?.asr_verification && (
                  <div>
                    <h4 className="font-mono-tech text-[11px] font-bold uppercase text-[#6B6860]">
                      ASR Verification Matrix (Honest Tested Dates)
                    </h4>
                    <div className="mt-2 grid gap-2 sm:grid-cols-3">
                      {bundle.profile.asr_verification.map((a, idx) => (
                        <div key={idx} className="rounded-xl border border-black/[0.08] bg-[#FAF8F4] p-3 text-xs">
                          <div className="font-bold text-[#141413]">{a.provider}</div>
                          <div className="mt-0.5 font-mono-tech text-[10px] text-[#0B6BCB]">
                            {a.status} · code={a.lang_code || "none"}
                          </div>
                          <p className="mt-1 text-[11px] text-[#5C5952]">{a.note}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Cited NIPUN Benchmark Model v2 Table */}
                <div>
                  <h4 className="font-mono-tech text-[11px] font-bold uppercase text-[#6B6860]">
                    Cited NIPUN Lakshya Benchmark Model v2 (Zero Accuracy Gating)
                  </h4>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-black/[0.08] font-mono-tech text-[10px] text-[#6B6860]">
                          <th className="py-2">Stage</th>
                          <th className="py-2">Mode</th>
                          <th className="py-2">Speed Reference</th>
                          <th className="py-2">Comprehension</th>
                          <th className="py-2">Citations</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-black/[0.05]">
                        {bundle.benchmarks.map((b) => (
                          <tr key={b.grade}>
                            <td className="py-2 font-bold">
                              {b.grade === 0 ? "Balvatika" : `Class ${b.grade}`}
                            </td>
                            <td className="py-2 font-mono-tech text-[11px]">{b.stage_mode}</td>
                            <td className="py-2 font-mono-tech">
                              {b.wcpm_band
                                ? `~${b.wcpm_band.lower}–${b.wcpm_band.upper} WCPM`
                                : b.wcpm_min !== null && b.wcpm_min !== undefined
                                  ? `≥${b.wcpm_min} WCPM`
                                  : "None"}
                            </td>
                            <td className="py-2 font-mono-tech">
                              {b.comprehension
                                ? b.comprehension.min_correct
                                  ? `${b.comprehension.min_correct}/${b.comprehension.asked} Qs`
                                  : `${b.comprehension.asked} Qs (obs)`
                                : "—"}
                            </td>
                            <td className="py-2 font-mono-tech text-[10px] text-[#0B6BCB]">
                              {(b.source_refs ?? [])
                                .map((r) =>
                                  r.pdf_page ? `${r.source}:p${r.pdf_page}` : `${r.source}:s${r.slide}`
                                )
                                .join(", ")}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            ) : loadError ? (
              <p className="text-xs font-medium text-rose-700">{loadError}</p>
            ) : (
              <p className="text-xs text-[#5C5952]">Loading {selectedCode} language pack bundle…</p>
            )}
          </div>
        </section>
      )}

      {/* Multi-Tier Honest Speech Provider Matrix & SCERT Benchmark Overrides */}
      {focusMode !== "languages" && (
        <>
          <section className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase text-emerald-800">
                  <FileCheck2 className="h-4 w-4" />
                  <span>[ STATE SCERT BENCHMARK OVERRIDE CONFIGURATION — S1:p188, p199 ]</span>
                </div>
                <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
                  Active Benchmark Scope &amp; SCERT Circular Registry
                </h2>
                <p className="mt-1 text-xs text-[#5C5952]">
                  Overrides registered here immediately apply to live Class 2 &amp; Class 3 fluency scoring (online &amp; offline).
                </p>
              </div>

              <label className="flex items-center gap-2 rounded-full border border-black/15 bg-[#FAF8F4] px-4 py-2 text-xs font-semibold">
                <span>Active Benchmark Scope:</span>
                <select
                  value={activeStateCode}
                  onChange={(e) => onSelectStateCode(e.target.value)}
                  className="bg-transparent font-bold text-[#141413] focus:outline-none"
                >
                  <option value="NATIONAL_REFERENCE">NATIONAL_REFERENCE (Default Pending)</option>
                  {Array.from(
                    new Set(["IN-UP", "IN-TN", "IN-GJ", "IN-MH", "IN-OD", ...overrides.map((o) => o.state_code)])
                  ).map((st) => (
                    <option key={st} value={st}>
                      {st} (SCERT Override)
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="mt-4 grid gap-3 rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-4 sm:grid-cols-6">
              <input
                type="text"
                value={scertState}
                onChange={(e) => setScertState(e.target.value.toUpperCase())}
                placeholder="State e.g. IN-UP"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs font-semibold"
              />
              <select
                value={scertGrade}
                onChange={(e) => setScertGrade(Number(e.target.value))}
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs font-semibold"
              >
                <option value={2}>Class 2 Band</option>
                <option value={3}>Class 3 Floor</option>
              </select>
              <input
                type="number"
                min={20}
                max={90}
                value={scertWcpm}
                onChange={(e) => setScertWcpm(Number(e.target.value) || 55)}
                placeholder="WCPM"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs font-semibold"
              />
              <input
                type="text"
                value={scertCircular}
                onChange={(e) => setScertCircular(e.target.value)}
                placeholder="SCERT Circular Ref"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs"
              />
              <input
                type="text"
                value={scertApprover}
                onChange={(e) => setScertApprover(e.target.value)}
                placeholder="Approver Name"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs"
              />
              <button
                type="button"
                onClick={() => void handleRegisterScertOverride()}
                className="flex items-center justify-center gap-1.5 rounded-xl bg-[#141413] px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                <PlusCircle className="h-3.5 w-3.5" />
                <span>Register ({selectedCode})</span>
              </button>
            </div>

            {scertMsg && <p className="mt-2 text-xs font-semibold text-emerald-800">{scertMsg}</p>}

            {overrides.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {overrides.map((ov) => (
                  <span
                    key={ov.id}
                    className="rounded-full border border-emerald-300 bg-emerald-50 px-3 py-1 font-mono-tech text-[11px] text-emerald-950"
                  >
                    {ov.state_code} · {ov.lang} · Class {ov.grade} ·{" "}
                    {ov.wcpm_min ? `≥${ov.wcpm_min} WCPM` : `${ov.wcpm_band?.lower}–${ov.wcpm_band?.upper}`} ·{" "}
                    {ov.circular_ref} (by {ov.approved_by})
                  </span>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7">
            <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase tracking-wider text-[#0B6BCB]">
              <Cpu className="h-4 w-4" />
              <span>[ REFERENCE · SPEECH PROVIDER CAPABILITY &amp; ZERO-KEY ARCHITECTURE ]</span>
            </div>
            <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
              Speech Provider Capability &amp; Privacy Matrix
            </h2>
            <p className="mt-1 text-xs text-[#5C5952]">
              Informational runtime diagnostic: every Indian language works offline on Day 1 at L0 Manual-Assist
              with zero API keys. Optional cloud/server adapters report whether environment keys are configured.
            </p>

            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {(providers.length
                ? providers
                : [
                    {
                      id: "manual",
                      name: "L0 Offline Tap Running-Record",
                      tier: "L0-offline",
                      status: "ready",
                      note: "Works offline in all 18+ languages with zero AI failure risk.",
                    },
                    {
                      id: "simulator",
                      name: "Classroom Simulator (Demo Mode)",
                      tier: "0B-demo",
                      status: "ready",
                      note: "Bundled realistic demo readings across all 18 Indian languages.",
                    },
                    {
                      id: "webspeech",
                      name: "Browser Speech Recognition + AudioWorklet VAD",
                      tier: "0-browser",
                      status: "ready",
                      note: "Zero API keys needed. Prosody timings marked approximate.",
                    },
                    {
                      id: "whisper_local",
                      name: "Self-Hosted Local ASR (WHISPER_URL)",
                      tier: "1-local",
                      status: "key_not_set",
                      note: "Optional server adapter; falls back honestly to local L0 alignment.",
                    },
                    {
                      id: "sarvam",
                      name: "Sarvam AI Indic ASR (Optional Cloud Adapter)",
                      tier: "2-cloud",
                      status: "key_not_set",
                      note: "Key not set (SARVAM_API_KEY empty).",
                    },
                    {
                      id: "bhashini",
                      name: "Digital India Bhashini ULCA ASR (Optional Adapter)",
                      tier: "2-cloud",
                      status: "key_not_set",
                      note: "Key not set (BHASHINI_API_KEY empty).",
                    },
                  ]
              ).map((p) => {
                const isReady = p.status === "ready";
                return (
                  <div key={p.id} className="rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-4">
                    <div className="flex items-center justify-between">
                      <span className="font-mono-tech text-[10px] font-bold uppercase text-[#6B6860]">
                        Tier {p.tier}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono-tech text-[10px] font-semibold ${
                          isReady ? "bg-emerald-100 text-emerald-900" : "bg-amber-100 text-amber-900"
                        }`}
                      >
                        {isReady ? <CheckCircle2 className="h-3 w-3" /> : <KeyRound className="h-3 w-3" />}
                        {p.status}
                      </span>
                    </div>
                    <h3 className="mt-2 text-sm font-bold text-[#141413]">{p.name}</h3>
                    <p className="mt-1 text-xs text-[#5C5952]">{p.note}</p>
                    {p.privacy_note && (
                      <p className="mt-1.5 text-[11px] font-medium text-[#0B6BCB]">{p.privacy_note}</p>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        </>
      )}
    </div>
  );
};
