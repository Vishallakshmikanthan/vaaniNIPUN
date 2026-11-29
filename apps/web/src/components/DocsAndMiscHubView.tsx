import React from "react";
import { NavLink, useParams } from "react-router-dom";
import type { PackManifest } from "@vaani/contracts";
import { BookOpen, Cpu, ShieldCheck } from "lucide-react";
import type { StudentRosterItem } from "../lib/apiClient";
import { NipunAlignmentHubView } from "./NipunAlignmentHubView";
import { PacksAndGovernanceView } from "./PacksAndGovernanceView";
import { PrivacyAndAuditView } from "./PrivacyAndAuditView";

export type DocsSectionTab = "nipun" | "scert" | "privacy";

interface DocsAndMiscHubViewProps {
  manifests: PackManifest[];
  activeStateCode: string;
  onSelectStateCode: (code: string) => void;
  roster: StudentRosterItem[];
  uiLang: string;
  simulateOffline: boolean;
  onRosterChanged: () => void;
  defaultTab?: DocsSectionTab;
}

export const DocsAndMiscHubView: React.FC<DocsAndMiscHubViewProps> = ({
  manifests,
  activeStateCode,
  onSelectStateCode,
  roster,
  uiLang,
  simulateOffline,
  onRosterChanged,
  defaultTab,
}) => {
  const params = useParams<{ section?: string }>();
  const rawTab = (params.section || defaultTab || "nipun").toLowerCase();
  const activeTab: DocsSectionTab =
    rawTab === "scert" || rawTab === "privacy" || rawTab === "nipun" ? rawTab : "nipun";

  const tabs: { id: DocsSectionTab; to: string; label: string; sub: string; icon: React.ReactNode }[] = [
    {
      id: "nipun",
      to: "/docs/nipun",
      label: "NIPUN & 7 PDFs",
      sub: "Official MoE sources, 5-stage Lakshya rules & open JSON schema",
      icon: <BookOpen className="h-4 w-4" />,
    },
    {
      id: "scert",
      to: "/docs/scert",
      label: "SCERT & ASR Config",
      sub: "State benchmark circular overrides & speech provider diagnostics",
      icon: <Cpu className="h-4 w-4" />,
    },
    {
      id: "privacy",
      to: "/docs/privacy",
      label: "Privacy, Consent & Audit",
      sub: "Data minimisation notes, learner erasure & SHA-256 audit log",
      icon: <ShieldCheck className="h-4 w-4" />,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-[28px] border border-black/[0.08] bg-white p-5 shadow-xs sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-mono-tech text-[11px] font-semibold uppercase tracking-wider text-[#6B6860]">
              [ DOCUMENTATION, CONFIGURATION &amp; MISCELLANEOUS REFERENCE ]
            </div>
            <h1 className="mt-1 font-editorial text-3xl text-[#141413]">
              Docs, Policy PDFs &amp; System Governance
            </h1>
          </div>
          <span className="rounded-full bg-[#FAF8F4] px-3 py-1 font-mono-tech text-[11px] text-[#5C5952]">
            Reference &amp; Admin Utilities
          </span>
        </div>

        <div className="mt-4 grid gap-2.5 sm:grid-cols-3">
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <NavLink
                key={tab.id}
                to={tab.to}
                className={`flex items-start gap-3 rounded-2xl border p-3.5 transition ${
                  isActive
                    ? "border-[#141413] bg-[#141413] text-white shadow-xs"
                    : "border-black/[0.08] bg-[#FAF8F4] text-[#141413] hover:border-black/25 hover:bg-white"
                }`}
              >
                <div
                  className={`mt-0.5 rounded-xl p-2 ${
                    isActive ? "bg-[#FF4F1F] text-white" : "bg-white text-[#141413]"
                  }`}
                >
                  {tab.icon}
                </div>
                <div>
                  <div className="text-xs font-bold">{tab.label}</div>
                  <div
                    className={`mt-0.5 text-[11px] leading-snug ${
                      isActive ? "text-white/75" : "text-[#6B6860]"
                    }`}
                  >
                    {tab.sub}
                  </div>
                </div>
              </NavLink>
            );
          })}
        </div>
      </div>

      {activeTab === "nipun" && <NipunAlignmentHubView />}

      {activeTab === "scert" && (
        <PacksAndGovernanceView
          manifests={manifests}
          activeStateCode={activeStateCode}
          onSelectStateCode={onSelectStateCode}
          simulateOffline={simulateOffline}
          focusMode="scert"
        />
      )}

      {activeTab === "privacy" && (
        <PrivacyAndAuditView
          roster={roster}
          uiLang={uiLang}
          simulateOffline={simulateOffline}
          onRosterChanged={onRosterChanged}
        />
      )}
    </div>
  );
};
