import React, { useEffect, useState } from "react";
import { CheckCircle2, Link2, ShieldCheck, Trash2 } from "lucide-react";
import type { StudentRosterItem } from "../lib/apiClient";

interface PrivacyAndAuditViewProps {
  roster: StudentRosterItem[];
  uiLang: string;
  simulateOffline: boolean;
  onRosterChanged: () => void;
}

export const PrivacyAndAuditView: React.FC<PrivacyAndAuditViewProps> = ({
  roster,
  uiLang,
  simulateOffline,
  onRosterChanged,
}) => {
  const [auditData, setAuditData] = useState<any>(null);
  const [selectedStudentId, setSelectedStudentId] = useState(roster[0]?.id ?? "");
  const [scopes, setScopes] = useState<string[]>(["scores_only"]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadAudit = () => {
    if (simulateOffline) return;
    fetch("/v1/audit/logs?limit=20")
      .then((r) => r.json())
      .then(setAuditData)
      .catch(() => null);
  };

  useEffect(() => {
    loadAudit();
  }, [simulateOffline]);

  const toggleScope = (sc: string) => {
    setScopes((prev) =>
      prev.includes(sc) ? prev.filter((x) => x !== sc) : [...prev, sc]
    );
  };

  const handleRecordConsent = async () => {
    if (!selectedStudentId) return;
    await fetch("/v1/consents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_id: selectedStudentId,
        guardian_type: "parent_or_guardian",
        scopes: scopes.length ? scopes : ["scores_only"],
        notice_lang: uiLang,
      }),
    });
    setStatusMsg("Guardian consent logged & hash-chained in DPDP ledger.");
    loadAudit();
  };

  const handlePurgeStudent = async (sid: string) => {
    const resp = await fetch(`/v1/students/${sid}/data`, { method: "DELETE" });
    if (resp.ok) {
      const body = await resp.json();
      setStatusMsg(
        `Purged ${body.student_ref} (${body.deleted_assessments} assessments deleted & consent revoked).`
      );
      onRosterChanged();
      loadAudit();
    }
  };

  return (
    <div className="space-y-6">
      {/* DPDP 2023 Safeguards Overview & Consent Capture */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-6">
          <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase text-emerald-800">
            <ShieldCheck className="h-4 w-4" />
            <span>[ MOD-11 · DPDP ACT 2023 CHILD DATA SAFEGUARDS ]</span>
          </div>
          <h2 className="mt-1 font-editorial text-3xl text-[#141413]">
            Guardian Consent &amp; Right to Erasure
          </h2>
          <ul className="mt-3 space-y-2 text-xs text-[#5C5952]">
            <li>• <strong>Zero-Retention Audio Default:</strong> Child voice buffers are zeroed out in server RAM (`AUDIO_RETENTION_DAYS=0`).</li>
            <li>• <strong>PII Minimization:</strong> No Aadhaar, no exact birth date, no behavioural tracking or advertising.</li>
            <li>• <strong>Tier-0 Honesty Disclosure:</strong> Browser WebSpeech sends audio to the browser vendor’s cloud; real school pilots use self-hosted Tier-1 Dual-Pass ONNX/Whisper or offline manual mode.</li>
          </ul>

          <div className="mt-5 space-y-3 rounded-2xl bg-[#FAF8F4] p-4">
            <label className="block text-xs font-semibold text-[#141413]">
              Select Student Record
              <select
                value={selectedStudentId}
                onChange={(e) => setSelectedStudentId(e.target.value)}
                className="mt-1 w-full rounded-xl border border-black/15 bg-white px-3 py-2 text-xs font-semibold"
              >
                {roster.map((s) => (
                  <option key={s.id} value={s.id}>
                    Roll #{s.roll_no} · {s.display_name || s.student_ref} ({s.student_ref})
                  </option>
                ))}
              </select>
            </label>

            <div className="space-y-1.5 text-xs">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={scopes.includes("scores_only")}
                  onChange={() => toggleScope("scores_only")}
                />
                <span>Pseudonymous Fluency Scores Only (Default)</span>
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={scopes.includes("7d_teacher_review_audio")}
                  onChange={() => toggleScope("7d_teacher_review_audio")}
                />
                <span>7-Day Encrypted Teacher Audio Replay Opt-In</span>
              </label>
            </div>

            <div className="flex flex-wrap gap-2 pt-2">
              <button
                type="button"
                onClick={handleRecordConsent}
                className="rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                Record Guardian Consent ({uiLang})
              </button>

              {selectedStudentId && (
                <button
                  type="button"
                  onClick={() => void handlePurgeStudent(selectedStudentId)}
                  className="flex items-center gap-1.5 rounded-full border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-900 hover:bg-rose-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Revoke &amp; Cascade Purge Student Data</span>
                </button>
              )}
            </div>

            {statusMsg && (
              <p className="text-xs font-semibold text-emerald-800">{statusMsg}</p>
            )}
          </div>
        </div>

        {/* Tamper-Evident SHA-256 Hash-Chained Audit Log Viewer */}
        <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs lg:col-span-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-mono-tech text-[11px] uppercase text-[#0B6BCB]">
              <Link2 className="h-4 w-4" />
              <span>SHA-256 Hash-Chained Audit Ledger</span>
            </div>
            {auditData?.chain_integrity?.valid && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 font-mono-tech text-[10px] font-bold text-emerald-900">
                <CheckCircle2 className="h-3.5 w-3.5" />
                CHAIN VERIFIED ({auditData.chain_integrity.checked_rows} EVENTS)
              </span>
            )}
          </div>

          <h3 className="mt-1 font-editorial text-3xl text-[#141413]">
            Immutable Override &amp; Privacy Trail
          </h3>

          <div className="mt-4 max-h-[340px] space-y-2 overflow-y-auto pr-1">
            {(auditData?.logs ?? []).map((log: any) => (
              <div
                key={log.seq}
                className="rounded-2xl border border-black/[0.07] bg-[#FAF8F4] p-3 text-xs"
              >
                <div className="flex items-center justify-between font-mono-tech text-[10px] text-[#6B6860]">
                  <span>
                    #{log.seq} · <strong className="text-[#141413]">{log.action}</strong>
                  </span>
                  <span>{log.ts.slice(0, 19).replace("T", " ")}</span>
                </div>
                <div className="mt-1 text-[11px] text-[#5C5952]">
                  Target: {log.target_type}/{log.target_id} · {JSON.stringify(log.diff)}
                </div>
                <div className="mt-1 font-mono-tech text-[10px] text-[#0B6BCB]">
                  prev={log.prev_hash} → hash={log.row_hash}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
