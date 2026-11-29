import React, { useEffect, useState } from "react";
import type { LanguagePackBundle, PackManifest } from "@vaani/contracts";
import { CheckCircle2, Cpu, KeyRound, Languages } from "lucide-react";
import { fetchLanguagePackBundle } from "../lib/apiClient";

interface PacksAndGovernanceViewProps {
  manifests: PackManifest[];
  simulateOffline: boolean;
}

export const PacksAndGovernanceView: React.FC<PacksAndGovernanceViewProps> = ({
  manifests,
  simulateOffline,
}) => {
  const [selectedCode, setSelectedCode] = useState("hi-IN");
  const [bundle, setBundle] = useState<LanguagePackBundle | null>(null);
  const [providers, setProviders] = useState<any[]>([]);

  useEffect(() => {
    fetchLanguagePackBundle(selectedCode, simulateOffline).then(setBundle).catch(() => null);
  }, [selectedCode, simulateOffline]);

  useEffect(() => {
    if (simulateOffline) return;
    fetch("/v1/providers/capabilities")
      .then((r) => r.json())
      .then((d) => setProviders(d.providers ?? []))
      .catch(() => null);
  }, [simulateOffline]);

  return (
    <div className="space-y-6">
      {/* ASR Provider Tier Matrix (Honest Zero-Key & Cloud Key Status) */}
      <section className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-7">
        <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase tracking-wider text-[#0B6BCB]">
          <Cpu className="h-4 w-4" />
          <span>[ MOD-05 · MULTI-TIER SPEECH INTELLIGENCE &amp; ZERO-KEY BOOT ]</span>
        </div>
        <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
          Speech Provider Capability Matrix
        </h2>
        <p className="mt-1 text-xs text-[#5C5952]">
          VaaniNIPUN boots with zero API keys required. Optional sovereign cloud adapters display
          an explicit “Key Not Set” state until configured.
        </p>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(providers.length
            ? providers
            : [
                {
                  id: "simulator",
                  name: "Classroom Simulator",
                  tier: "0b",
                  status: "ready",
                  note: "Offline bundled classroom readings across 12 scripts.",
                },
                {
                  id: "webspeech",
                  name: "Browser Speech + VAD",
                  tier: "0",
                  status: "ready",
                  note: "Zero keys needed.",
                },
                {
                  id: "sarvam",
                  name: "Sarvam AI Indic ASR",
                  tier: "2",
                  status: "key_not_set",
                  note: "Key not set (SARVAM_API_KEY empty — zero-key fallback active).",
                },
              ]
          ).map((p) => {
            const isReady = p.status === "ready" || p.status === "local_aligner_ready";
            return (
              <div
                key={p.id}
                className="rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-4"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-[10px] font-bold uppercase text-[#6B6860]">
                    Tier {p.tier}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono-tech text-[10px] font-semibold ${
                      isReady
                        ? "bg-emerald-100 text-emerald-900"
                        : "bg-amber-100 text-amber-900"
                    }`}
                  >
                    {isReady ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : (
                      <KeyRound className="h-3 w-3" />
                    )}
                    {p.status}
                  </span>
                </div>
                <h3 className="mt-2 text-sm font-bold text-[#141413]">{p.name}</h3>
                <p className="mt-1 text-xs text-[#5C5952]">{p.note}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Language Pack Governance & Linguistic Rules Inspector (MOD-02) */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-4">
          <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase text-[#6B6860]">
            <Languages className="h-4 w-4 text-[#FF4F1F]" />
            <span>12 Validated Packs</span>
          </div>
          <div className="mt-4 space-y-2">
            {manifests.map((m) => (
              <button
                key={m.code}
                onClick={() => setSelectedCode(m.code)}
                className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3 text-left transition ${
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
                    className={`text-[11px] ${
                      selectedCode === m.code ? "text-white/70" : "text-[#6B6860]"
                    }`}
                  >
                    {m.region_label}
                  </div>
                </div>
                <span className="font-mono-tech text-[10px] uppercase">{m.status}</span>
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
                    {bundle.manifest.code} · ISO-15924={bundle.manifest.script} · dir=
                    {bundle.manifest.dir}
                  </span>
                  <h3 className="mt-1 font-editorial text-3xl text-[#141413]">
                    {bundle.manifest.name_native} ({bundle.manifest.name}) Pack Governance
                  </h3>
                </div>
                <span className="rounded-full bg-amber-100 px-3 py-1 font-mono-tech text-xs font-semibold text-amber-950">
                  Status: {bundle.manifest.status.toUpperCase()} (Educator Sign-Off Pending)
                </span>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="rounded-2xl bg-[#FAF8F4] p-4 text-xs">
                  <div className="font-mono-tech text-[10px] font-bold uppercase text-[#6B6860]">
                    ORTHOGRAPHY &amp; DIALECT EQUIVALENCES
                  </div>
                  <ul className="mt-2 space-y-1.5 text-[#141413]">
                    <li>
                      • Unicode NFC + ZWJ/ZWNJ Key Strip:{" "}
                      <strong>{bundle.orthography.nfc ? "Enabled" : "Off"}</strong>
                    </li>
                    <li>
                      • Word-Final Schwa Deletion:{" "}
                      <strong>{bundle.orthography.schwa_deletion_word_final ? "Active" : "No"}</strong>
                    </li>
                    <li>
                      • Positional Voicing:{" "}
                      <strong>{bundle.orthography.positional_voicing ? "Active (Tamil)" : "No"}</strong>
                    </li>
                    <li>
                      • Zero-Cost Dialect Pairs:{" "}
                      <strong>
                        {bundle.phonemes.equivalence_pairs
                          .map((p) => `${p[0]} ≡ ${p[1]}`)
                          .join(", ") || "Standard"}
                      </strong>
                    </li>
                  </ul>
                </div>

                <div className="rounded-2xl bg-[#FAF8F4] p-4 text-xs">
                  <div className="font-mono-tech text-[10px] font-bold uppercase text-[#6B6860]">
                    REVIEW AUDIT LOG
                  </div>
                  {bundle.manifest.review_log.map((r, idx) => (
                    <div key={idx} className="mt-2 space-y-1">
                      <div className="font-semibold text-[#141413]">
                        {r.date} — {r.reviewer}
                      </div>
                      <p className="text-[#5C5952]">{r.note}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Benchmark Governance Table */}
              <div>
                <h4 className="font-mono-tech text-[11px] font-bold uppercase text-[#6B6860]">
                  Grade-Wise Benchmark Thresholds (Config, Never Hardcoded)
                </h4>
                <div className="mt-2 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-black/[0.08] font-mono-tech text-[10px] text-[#6B6860]">
                        <th className="py-2">Grade</th>
                        <th className="py-2">Min WCPM</th>
                        <th className="py-2">Min Accuracy</th>
                        <th className="py-2">Hesitation Rule</th>
                        <th className="py-2">Status</th>
                        <th className="py-2">Mandatory Source Citation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-black/[0.05]">
                      {bundle.benchmarks.map((b) => (
                        <tr key={b.grade}>
                          <td className="py-2 font-bold">Grade {b.grade}</td>
                          <td className="py-2 font-mono-tech">{b.wcpm_min} WCPM</td>
                          <td className="py-2 font-mono-tech">{b.accuracy_min}%</td>
                          <td className="py-2 font-mono-tech">{b.hesitation_ms} ms</td>
                          <td className="py-2">
                            <span className="rounded-full bg-amber-50 px-2 py-0.5 font-mono-tech text-[10px] text-amber-900">
                              {b.status}
                            </span>
                          </td>
                          <td className="max-w-xs truncate py-2 text-[#5C5952]" title={b.source}>
                            {b.source}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          ) : (
            <p className="text-xs text-[#5C5952]">Loading language pack bundle…</p>
          )}
        </div>
      </section>
    </div>
  );
};
