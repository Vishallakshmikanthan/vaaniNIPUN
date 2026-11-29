import React, { useState } from "react";
import type { PackManifest, UserRole } from "@vaani/contracts";
import {
  CloudOff,
  Globe,
  Lock,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Unlock,
  Wifi,
} from "lucide-react";
import { setClassroomPin, unlockClassroomPin } from "../lib/localStore";

export type StudioTab = "brief" | "assess" | "roster" | "packs" | "privacy";

interface TopStudioBarProps {
  activeTab: StudioTab;
  setActiveTab: (tab: StudioTab) => void;
  manifests: PackManifest[];
  uiLang: string;
  setUiLang: (code: string) => void;
  readingLang: string;
  setReadingLang: (code: string) => void;
  uiStrings: Record<string, string>;
  role: UserRole;
  setRole: (role: UserRole) => void;
  pendingOutbox: number;
  simulateOffline: boolean;
  setSimulateOffline: (val: boolean) => void;
  onFlushSync: () => void;
  onQuickDemo: () => void;
}

export const TopStudioBar: React.FC<TopStudioBarProps> = ({
  activeTab,
  setActiveTab,
  manifests,
  uiLang,
  setUiLang,
  readingLang,
  setReadingLang,
  uiStrings,
  role,
  setRole,
  pendingOutbox,
  simulateOffline,
  setSimulateOffline,
  onFlushSync,
  onQuickDemo,
}) => {
  const [pinModalOpen, setPinModalOpen] = useState(false);
  const [pinLocked, setPinLocked] = useState(false);
  const [pinInput, setPinInput] = useState("");
  const [pinStatus, setPinStatus] = useState<string | null>(null);

  const t = (key: string, fallback: string) => uiStrings[key] || fallback;

  const navItems: { id: StudioTab; label: string }[] = [
    { id: "brief", label: t("nav.brief", "Classroom Brief") },
    { id: "assess", label: t("nav.assess", "New Assessment") },
    { id: "roster", label: t("nav.roster", "Roster & Insights") },
    { id: "packs", label: t("nav.packs", "Language Packs") },
    { id: "privacy", label: t("nav.privacy", "Privacy & Audit") },
  ];

  const handlePinAction = async () => {
    if (pinInput.length !== 4) {
      setPinStatus("Enter 4 digits");
      return;
    }
    if (!pinLocked) {
      await setClassroomPin(pinInput, `vaani-device-token-${role}`);
      setPinLocked(true);
      setPinInput("");
      setPinStatus("Encrypted with WebCrypto AES-GCM. Tablet locked.");
    } else {
      const token = await unlockClassroomPin(pinInput);
      if (token) {
        setPinLocked(false);
        setPinModalOpen(false);
        setPinInput("");
        setPinStatus(null);
      } else {
        setPinStatus("Incorrect 4-digit PIN");
      }
    }
  };

  return (
    <>
      <header className="no-print sticky top-0 z-40 border-b border-black/[0.07] bg-[#F7F5F0]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          {/* Mellua & Taste-inspired Obsidian Brand Pill */}
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setActiveTab("brief")}
              className="group flex items-center gap-2.5 rounded-full bg-[#141413] px-3.5 py-2 text-left text-[#FAF8F4] shadow-sm transition hover:bg-[#252422]"
            >
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#FF4F1F] font-serif text-sm font-bold text-white">
                अ
              </span>
              <span className="text-sm font-semibold tracking-tight">VaaniNIPUN</span>
              <span className="hidden rounded-full bg-white/10 px-2 py-0.5 font-mono-tech text-[10px] text-white/80 sm:inline">
                v1.0
              </span>
            </button>

            <button
              onClick={onQuickDemo}
              className="flex items-center gap-1.5 rounded-full bg-[#FF4F1F] px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-[#e54114] active:scale-[0.98]"
              title="Run instant 1-click sample reading with zero mic required"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{t("action.start_demo", "1-Click Sample Demo")}</span>
            </button>
          </div>

          {/* Primary Navigation Tabs */}
          <nav
            aria-label="Primary sections"
            className="order-3 flex w-full items-center gap-1 overflow-x-auto rounded-full border border-black/[0.08] bg-white/80 p-1 lg:order-2 lg:w-auto"
          >
            {navItems.map((item) => {
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`whitespace-nowrap rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "bg-[#141413] text-white shadow-xs"
                      : "text-[#5C5952] hover:bg-black/[0.04] hover:text-[#141413]"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>

          {/* Right Controls: Dual Language Pickers, Role, Offline Toggle & PIN */}
          <div className="order-2 flex flex-wrap items-center gap-2 lg:order-3">
            {/* Independent Teacher UI Language (FR-01) */}
            <label className="flex items-center gap-1.5 rounded-full border border-black/[0.09] bg-white px-2.5 py-1.5 text-xs shadow-2xs">
              <Globe className="h-3.5 w-3.5 text-[#5C5952]" />
              <span className="hidden font-mono-tech text-[10px] uppercase text-[#6B6860] xl:inline">
                UI:
              </span>
              <select
                aria-label="Teacher UI Language"
                value={uiLang}
                onChange={(e) => setUiLang(e.target.value)}
                className="bg-transparent font-medium text-[#141413] focus:outline-none"
              >
                {manifests.map((m) => (
                  <option key={m.code} value={m.code}>
                    {m.name_native} ({m.code.split("-")[0].toUpperCase()})
                  </option>
                ))}
              </select>
            </label>

            {/* Independent Child Reading Language */}
            <label className="flex items-center gap-1.5 rounded-full border border-[#FF4F1F]/25 bg-[#FFF5F2] px-2.5 py-1.5 text-xs shadow-2xs">
              <span className="font-mono-tech text-[10px] font-semibold uppercase text-[#C23B16]">
                Read:
              </span>
              <select
                aria-label="Child Reading Language"
                value={readingLang}
                onChange={(e) => setReadingLang(e.target.value)}
                className="bg-transparent font-semibold text-[#141413] focus:outline-none"
              >
                {manifests.map((m) => (
                  <option key={m.code} value={m.code}>
                    {m.name_native} · {m.name}
                  </option>
                ))}
              </select>
            </label>

            {/* Persona / Role Selector (Tests RLS & k>=10 k-anonymity live) */}
            <select
              aria-label="Active Persona Role"
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
              className="rounded-full border border-black/[0.09] bg-white px-2.5 py-1.5 text-xs font-medium text-[#141413] shadow-2xs focus:outline-none"
            >
              <option value="teacher">( Teacher View )</option>
              <option value="head_teacher">( Headmaster )</option>
              <option value="crp_brp">( BRP Block k≥10 )</option>
            </select>

            {/* Offline / 2G Outbox Control */}
            <button
              onClick={() => setSimulateOffline(!simulateOffline)}
              className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 font-mono-tech text-[11px] font-medium transition ${
                simulateOffline
                  ? "border-amber-400 bg-amber-50 text-amber-900"
                  : "border-emerald-300/80 bg-emerald-50/80 text-emerald-900"
              }`}
              title="Toggle simulated offline classroom mode to test Dexie IndexedDB queueing"
            >
              {simulateOffline ? (
                <CloudOff className="h-3.5 w-3.5 text-amber-700" />
              ) : (
                <Wifi className="h-3.5 w-3.5 text-emerald-700" />
              )}
              <span>{simulateOffline ? "OFFLINE" : "ONLINE"}</span>
              {pendingOutbox > 0 && (
                <span className="rounded-full bg-[#141413] px-1.5 py-0.2 text-[10px] text-white">
                  {pendingOutbox}Q
                </span>
              )}
            </button>

            {pendingOutbox > 0 && !simulateOffline && (
              <button
                onClick={onFlushSync}
                className="flex items-center gap-1 rounded-full bg-[#0B6BCB] px-2.5 py-1.5 text-[11px] font-semibold text-white"
              >
                <RefreshCw className="h-3 w-3" />
                Sync
              </button>
            )}

            <button
              onClick={() => setPinModalOpen(true)}
              aria-label="Classroom Shared Tablet PIN Lock"
              className="flex h-8 w-8 items-center justify-center rounded-full border border-black/[0.09] bg-white text-[#141413] hover:bg-black/[0.04]"
              title="4-Digit WebCrypto Classroom PIN Lock"
            >
              {pinLocked ? <Lock className="h-3.5 w-3.5 text-[#FF4F1F]" /> : <Unlock className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
      </header>

      {/* Classroom 4-Digit WebCrypto AES-GCM Lock Overlay */}
      {(pinModalOpen || pinLocked) && (
        <div className="no-print fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="w-full max-w-sm rounded-3xl border border-black/10 bg-[#FAF8F4] p-6 shadow-2xl">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#FF4F1F]">
              <ShieldCheck className="h-4 w-4" />
              <span>Shared Phone WebCrypto PIN Vault</span>
            </div>
            <h3 className="mt-2 font-editorial text-3xl text-[#141413]">
              {pinLocked ? "Unlock Teacher Session" : "Set 4-Digit Classroom PIN"}
            </h3>
            <p className="mt-1 text-xs text-[#5C5952]">
              Wraps your 30-day device token with PBKDF2 + AES-GCM-256 in IndexedDB so children cannot view class scores.
            </p>
            <input
              type="password"
              maxLength={4}
              inputMode="numeric"
              value={pinInput}
              onChange={(e) => setPinInput(e.target.value.replace(/\D/g, ""))}
              placeholder="••••"
              className="mt-4 w-full rounded-2xl border border-black/15 bg-white px-4 py-3 text-center font-mono-tech text-2xl tracking-[0.5em] focus:border-[#141413] focus:outline-none"
            />
            {pinStatus && <p className="mt-2 text-center text-xs font-medium text-[#C23B16]">{pinStatus}</p>}
            <div className="mt-4 flex gap-2">
              {!pinLocked && (
                <button
                  onClick={() => setPinModalOpen(false)}
                  className="flex-1 rounded-full border border-black/15 py-2.5 text-xs font-semibold text-[#141413]"
                >
                  Cancel
                </button>
              )}
              <button
                onClick={handlePinAction}
                className="flex-1 rounded-full bg-[#141413] py-2.5 text-xs font-semibold text-white hover:bg-[#2a2927]"
              >
                {pinLocked ? "Unlock Session" : "Encrypt & Lock"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
