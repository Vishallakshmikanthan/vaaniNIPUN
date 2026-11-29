import React, { useState } from "react";
import type { PackManifest } from "@vaani/contracts";
import { KeyRound, LogIn, ShieldCheck, School, X } from "lucide-react";
import {
  changePassword,
  initialSetupSchool,
  loginWithPassword,
  type AuthUserSession,
} from "../lib/schoolApi";

interface AuthAndSetupModalProps {
  mode: "login" | "setup" | "change_password";
  manifests: PackManifest[];
  onClose?: () => void;
  onAuthenticated: (user: AuthUserSession) => void;
}

export const AuthAndSetupModal: React.FC<AuthAndSetupModalProps> = ({
  mode,
  manifests,
  onClose,
  onAuthenticated,
}) => {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [schoolName, setSchoolName] = useState("Govt Primary School");
  const [udiseCode, setUdiseCode] = useState("");
  const [stateCode, setStateCode] = useState("IN-UP");
  const [hmName, setHmName] = useState("");
  const [uiLang, setUiLang] = useState("en-IN");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await loginWithPassword(username, password);
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err?.message || "Login failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await initialSetupSchool({
        school_name: schoolName,
        udise_code: udiseCode || undefined,
        state_code: stateCode,
        medium_langs: ["hi-IN", "en-IN"],
        academic_year_label: "2026-27",
        head_teacher_name: hmName,
        username,
        password,
        language: uiLang,
      });
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err?.message || "Setup failed");
    } finally {
      setBusy(false);
    }
  };

  const handleChangePw = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await changePassword(password, newPassword);
      const refreshed = await loginWithPassword(username || "teacher", newPassword).catch(() => null);
      if (refreshed?.user) {
        onAuthenticated(refreshed.user);
      } else if (onClose) {
        onClose();
      }
    } catch (err: any) {
      setError(err?.message || "Could not update password");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-3xl border border-black/10 bg-[#FAF8F4] p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 font-mono-tech text-xs font-bold uppercase text-[#FF4F1F]">
            {mode === "setup" ? <School className="h-4 w-4" /> : mode === "change_password" ? <KeyRound className="h-4 w-4" /> : <ShieldCheck className="h-4 w-4" />}
            <span>
              {mode === "setup"
                ? "First-Run School Setup"
                : mode === "change_password"
                  ? "Password Change Required"
                  : "School Staff Sign In"}
            </span>
          </div>
          {onClose && mode === "login" && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close sign in dialog"
              className="rounded-full p-1 text-[#5C5952] hover:bg-black/5"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {mode === "login" && (
          <form onSubmit={handleLogin} className="mt-3 space-y-3">
            <h2 className="font-editorial text-3xl text-[#141413]">Sign in to Classroom</h2>
            <p className="text-xs text-[#5C5952]">
              Teachers only see their assigned classes. Demo credentials: <code>headmaster</code>, <code>sunita</code>, or <code>ravi</code> (password: <code>Vaani@2026</code>).
            </p>
            <label className="block text-xs font-semibold text-[#141413]">
              Username
              <input
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. sunita or headmaster"
                className="mt-1 w-full rounded-xl border border-black/15 bg-white px-3.5 py-2.5 text-sm"
              />
            </label>
            <label className="block text-xs font-semibold text-[#141413]">
              Password
              <input
                required
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="mt-1 w-full rounded-xl border border-black/15 bg-white px-3.5 py-2.5 text-sm"
              />
            </label>
            {error && <p className="rounded-xl bg-rose-50 p-2.5 text-xs font-medium text-rose-800">{error}</p>}
            <button
              type="submit"
              disabled={busy}
              className="flex w-full items-center justify-center gap-2 rounded-full bg-[#141413] py-3 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              <LogIn className="h-4 w-4" />
              <span>{busy ? "Signing in…" : "Sign In"}</span>
            </button>
          </form>
        )}

        {mode === "setup" && (
          <form onSubmit={handleSetup} className="mt-3 space-y-3">
            <h2 className="font-editorial text-3xl text-[#141413]">Set Up Your School</h2>
            <p className="text-xs text-[#5C5952]">
              Creates your school profile, 3 default observation cycles [S1:p250], and the first Head Teacher account.
            </p>
            <input
              required
              value={schoolName}
              onChange={(e) => setSchoolName(e.target.value)}
              placeholder="School Name"
              className="w-full rounded-xl border border-black/15 bg-white px-3.5 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                value={udiseCode}
                onChange={(e) => setUdiseCode(e.target.value)}
                placeholder="UDISE+ Code (optional)"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs"
              />
              <input
                value={stateCode}
                onChange={(e) => setStateCode(e.target.value)}
                placeholder="State Code (e.g. IN-TN)"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs"
              />
            </div>
            <input
              required
              value={hmName}
              onChange={(e) => setHmName(e.target.value)}
              placeholder="Head Teacher Full Name"
              className="w-full rounded-xl border border-black/15 bg-white px-3.5 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username (e.g. hm_school)"
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs"
              />
              <select
                value={uiLang}
                onChange={(e) => setUiLang(e.target.value)}
                className="rounded-xl border border-black/15 bg-white px-3 py-2 text-xs"
              >
                {manifests.map((m) => (
                  <option key={m.code} value={m.code}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
            <input
              required
              type="password"
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Strong Password (min 8 chars)"
              className="w-full rounded-xl border border-black/15 bg-white px-3.5 py-2 text-sm"
            />
            {error && <p className="rounded-xl bg-rose-50 p-2.5 text-xs font-medium text-rose-800">{error}</p>}
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-full bg-[#141413] py-3 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              {busy ? "Creating School…" : "Complete First-Run School Setup"}
            </button>
          </form>
        )}

        {mode === "change_password" && (
          <form onSubmit={handleChangePw} className="mt-3 space-y-3">
            <h2 className="font-editorial text-3xl text-[#141413]">Set Your Personal Password</h2>
            <p className="text-xs text-[#5C5952]">
              Your account was issued a temporary password by the Head Teacher. Choose a new password (min 8 characters) to continue.
            </p>
            <input
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Confirm Username"
              className="w-full rounded-xl border border-black/15 bg-white px-3.5 py-2 text-sm"
            />
            <input
              required
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Current Temporary Password"
              className="w-full rounded-xl border border-black/15 bg-white px-3.5 py-2 text-sm"
            />
            <input
              required
              type="password"
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New Password (min 8 chars)"
              className="w-full rounded-xl border border-black/15 bg-white px-3.5 py-2 text-sm"
            />
            {error && <p className="rounded-xl bg-rose-50 p-2.5 text-xs font-medium text-rose-800">{error}</p>}
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-full bg-[#141413] py-3 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              {busy ? "Updating…" : "Save New Password"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
