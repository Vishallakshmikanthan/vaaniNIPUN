import React, { useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import type { PackManifest, UserRole } from "@vaani/contracts";
import {
  CloudOff,
  Globe,
  Lock,
  LogIn,
  LogOut,
  RefreshCw,
  Route as RouteIcon,
  ShieldCheck,
  Sparkles,
  Unlock,
  Wifi,
} from "lucide-react";
import { setClassroomPin, unlockClassroomPin } from "../lib/localStore";
import type { AuthUserSession } from "../lib/schoolApi";

export type StudioTab =
  | "brief"
  | "assess"
  | "multigrade"
  | "roster"
  | "spot-check"
  | "languages"
  | "scert"
  | "nipun"
  | "privacy";

interface TopStudioBarProps {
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
  demoBanner?: boolean;
  authUser?: AuthUserSession | null;
  onOpenSignIn?: () => void;
  onSignOut?: () => void;
}

export const TopStudioBar: React.FC<TopStudioBarProps> = ({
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
  demoBanner = true,
  authUser = null,
  onOpenSignIn,
  onSignOut,
}) => {
  const location = useLocation();
  const [pinModalOpen, setPinModalOpen] = useState(false);
  const [pinLocked, setPinLocked] = useState(false);
  const [pinInput, setPinInput] = useState("");
  const [pinStatus, setPinStatus] = useState<string | null>(null);

  const t = (key: string, fallback: string) => uiStrings[key] || fallback;
  const isAndroidApk =
    typeof window !== "undefined" &&
    (Boolean((window as any).Capacitor?.isNativePlatform?.()) ||
      (window as any).Capacitor?.getPlatform?.() === "android" ||
      /;\s*wv\)|Capacitor/i.test(navigator.userAgent));

  const navItems: { to: string; matchPrefixes?: string[]; label: string; isNew?: boolean }[] = [
    { to: "/", label: t("nav.brief", "Classroom Brief") },
    { to: "/classes", matchPrefixes: ["/classes"], label: t("nav.classes", "Classes") },
    { to: "/students", matchPrefixes: ["/students"], label: t("nav.students", "Students") },
    { to: "/library", matchPrefixes: ["/library"], label: t("nav.library", "Library") },
    { to: "/assess/ready", matchPrefixes: ["/assess"], label: "Reading Observation" },
    { to: "/rubrics", matchPrefixes: ["/rubrics"], label: t("nav.rubrics", "Rubrics") },
    { to: "/monitor", matchPrefixes: ["/monitor"], label: t("nav.monitor", "Monitor") },
    { to: "/reports", matchPrefixes: ["/reports"], label: t("nav.reports", "Reports") },
    { to: "/multigrade", matchPrefixes: ["/multigrade"], label: "Multigrade", isNew: true },
    { to: "/roster", matchPrefixes: ["/roster", "/spot-check"], label: "Roster & Drill" },
    { to: "/languages", matchPrefixes: ["/languages"], label: "18 Languages", isNew: true },
    { to: "/docs/nipun", matchPrefixes: ["/docs", "/nipun", "/scert", "/privacy"], label: "Docs & Misc" },
    { to: "/admin", matchPrefixes: ["/admin"], label: t("nav.admin", "Admin") },
    { to: "/help", matchPrefixes: ["/help"], label: t("nav.help", "Help") },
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
      {demoBanner && (
        <div className="no-print bg-amber-100/95 border-b border-amber-300 px-4 py-1 text-center font-mono-tech text-[11px] font-semibold text-amber-950">
          {t(
            "banner.demo_mode",
            "DEMO MODE — Sample school active. Sign in with school credentials or set APP_MODE=production for live deployment."
          )}
        </div>
      )}
      <header
        className={`no-print ${
          isAndroidApk ? "relative" : "relative lg:sticky lg:top-0"
        } z-40 border-b border-black/[0.07] bg-[#F7F5F0]/95 backdrop-blur-md`}
      >
        <div className="mx-auto max-w-7xl space-y-2.5 px-4 py-2.5 sm:px-6">
          {/* Row 1: Brand, Live Route Indicator, Dual Language Pickers, Role & Offline */}
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/"
                className="group flex items-center gap-2.5 rounded-full bg-[#141413] px-3.5 py-2 text-left text-[#FAF8F4] shadow-sm transition hover:bg-[#252422]"
              >
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#FF4F1F] font-serif text-sm font-bold text-white">
                  अ
                </span>
                <span className="text-sm font-semibold tracking-tight">VaaniNIPUN</span>
                <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 font-mono-tech text-[10px] font-bold text-emerald-300">
                  v2.0
                </span>
              </Link>

              <button
                type="button"
                onClick={onQuickDemo}
                className="flex items-center gap-1.5 rounded-full bg-[#FF4F1F] px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-[#e54114] active:scale-[0.98]"
                title="Run instant 1-click sample reading with zero mic required"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>{t("action.start_demo", "1-Click Sample Demo")}</span>
              </button>

              <span
                className="hidden items-center gap-1.5 rounded-full border border-black/10 bg-white px-2.5 py-1 font-mono-tech text-[10px] font-semibold text-[#5C5952] md:inline-flex"
                title="Active Browser URL Route"
              >
                <RouteIcon className="h-3 w-3 text-[#0B6BCB]" />
                <span>{location.pathname}</span>
              </span>
            </div>

            {/* Right Controls */}
            <div className="flex flex-wrap items-center gap-2">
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
                      {m.name_native} · {m.name} [{m.readiness_level}]
                    </option>
                  ))}
                </select>
              </label>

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

              <button
                type="button"
                onClick={() => setSimulateOffline(!simulateOffline)}
                className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 font-mono-tech text-[11px] font-medium transition ${
                  simulateOffline
                    ? "border-amber-400 bg-amber-50 text-amber-900"
                    : "border-emerald-300/80 bg-emerald-50/80 text-emerald-900"
                }`}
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
                  type="button"
                  onClick={onFlushSync}
                  className="flex items-center gap-1 rounded-full bg-[#0B6BCB] px-2.5 py-1.5 text-[11px] font-semibold text-white"
                >
                  <RefreshCw className="h-3 w-3" />
                  Sync
                </button>
              )}

              <button
                type="button"
                onClick={() => setPinModalOpen(true)}
                aria-label="Classroom Shared Tablet PIN Lock"
                className="flex h-8 w-8 items-center justify-center rounded-full border border-black/[0.09] bg-white text-[#141413] hover:bg-black/[0.04]"
                title="4-Digit WebCrypto Classroom PIN Lock"
              >
                {pinLocked ? <Lock className="h-3.5 w-3.5 text-[#FF4F1F]" /> : <Unlock className="h-3.5 w-3.5" />}
              </button>

              {authUser ? (
                <button
                  type="button"
                  onClick={onSignOut}
                  className="flex items-center gap-1 rounded-full border border-black/15 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-[#141413]"
                  title={`Signed in as ${authUser.display_name}`}
                >
                  <LogOut className="h-3 w-3" />
                  <span>{authUser.username || "Sign Out"}</span>
                </button>
              ) : (
                onOpenSignIn && (
                  <button
                    type="button"
                    onClick={onOpenSignIn}
                    className="flex items-center gap-1 rounded-full border border-black/15 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-[#141413]"
                  >
                    <LogIn className="h-3 w-3" />
                    <span>{t("action.login", "Sign In")}</span>
                  </button>
                )
              )}
            </div>
          </div>

          {/* Row 2: Dedicated Multi-Route Navigation Bar */}
          <nav
            aria-label="Primary URL routes"
            className="flex w-full items-center gap-1 overflow-x-auto touch-pan-x rounded-full border border-black/[0.08] bg-white/90 p-1 shadow-2xs"
          >
            {navItems.map((item) => {
              const isCustomActive = item.matchPrefixes
                ? item.matchPrefixes.some((pfx) => location.pathname.startsWith(pfx))
                : location.pathname === item.to;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={() =>
                    `inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                      isCustomActive
                        ? "bg-[#141413] text-white shadow-xs"
                        : "text-[#5C5952] hover:bg-black/[0.04] hover:text-[#141413]"
                    }`
                  }
                >
                  <span>{item.label}</span>
                  {item.isNew && (
                    <span
                      className={`rounded-full px-1.5 py-0.2 font-mono-tech text-[9px] font-bold uppercase ${
                        isCustomActive
                          ? "bg-[#FF4F1F] text-white"
                          : "bg-orange-100 text-[#9A3412]"
                      }`}
                    >
                      v2
                    </span>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </div>
      </header>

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
                  type="button"
                  onClick={() => setPinModalOpen(false)}
                  className="flex-1 rounded-full border border-black/15 py-2.5 text-xs font-semibold text-[#141413]"
                >
                  Cancel
                </button>
              )}
              <button
                type="button"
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
