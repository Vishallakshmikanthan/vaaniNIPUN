import React, { useEffect, useState } from "react";
import type { PackManifest, UserRole } from "@vaani/contracts";
import { AlertTriangle, BookOpen, CheckCircle2, FileUp, Play } from "lucide-react";
import {
  approveContentItem,
  fetchContentLibrary,
  patchContentItem,
  uploadContentFile,
} from "../lib/schoolApi";

interface ContentLibraryViewProps {
  role: UserRole;
  manifests: PackManifest[];
  readingLang: string;
  simulateOffline: boolean;
  onLaunchObserveWithPassage: (lang: string, passageId: string, grade: number) => void;
}

export const ContentLibraryView: React.FC<ContentLibraryViewProps> = ({
  role,
  manifests,
  readingLang,
  simulateOffline,
  onLaunchObserveWithPassage,
}) => {
  const [shelf, setShelf] = useState<"known_text" | "unknown_text">("unknown_text");
  const [items, setItems] = useState<any[]>([]);
  const [title, setTitle] = useState("School Reading Unit");
  const [lang, setLang] = useState(readingLang);
  const [gradeMin, setGradeMin] = useState(3);
  const [rightsAttested, setRightsAttested] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [qPrompts, setQPrompts] = useState<string[]>(["", "", "", ""]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const refreshItems = async () => {
    const list = await fetchContentLibrary({ kind: shelf }, role, simulateOffline);
    setItems(list);
  };

  useEffect(() => {
    void refreshItems();
  }, [shelf, role, simulateOffline]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-05 · PRIVATE SCHOOL CONTENT LIBRARY — SYLLABUS VS UNSEEN PASSAGES ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">School Reading Content Library</h1>
          <p className="text-xs text-[#5C5952]">
            Syllabus units are <code>known_text</code> (practice only, never NIPUN reference [S1:p200]). Assessment passages must be <code>unknown_text</code> (8–10 sentences + 4 Qs for Class 3 [S1:p201]).
          </p>
        </div>
        <div className="flex rounded-full border border-black/10 bg-[#FAF8F4] p-1">
          <button
            type="button"
            onClick={() => setShelf("unknown_text")}
            className={`rounded-full px-4 py-1.5 text-xs font-semibold ${
              shelf === "unknown_text" ? "bg-[#141413] text-white" : "text-[#5C5952]"
            }`}
          >
            Assessment Passages (Unknown Text)
          </button>
          <button
            type="button"
            onClick={() => setShelf("known_text")}
            className={`rounded-full px-4 py-1.5 text-xs font-semibold ${
              shelf === "known_text" ? "bg-[#141413] text-white" : "text-[#5C5952]"
            }`}
          >
            Syllabus Units (Known Text)
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs font-semibold text-sky-950">
          {statusMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Library Shelf */}
        <div className="space-y-4 lg:col-span-7">
          {items.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-xs text-[#5C5952]">
              No school-uploaded {shelf === "known_text" ? "syllabus units" : "assessment passages"} yet. Upload a <code>.txt</code>, <code>.csv</code>, <code>.docx</code>, or text-based <code>.pdf</code> file on the right.
            </div>
          ) : (
            items.map((it) => (
              <div key={it.id} className="rounded-2xl border border-black/10 bg-white p-5 shadow-2xs space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-base font-bold text-[#141413]">{it.title}</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono-tech text-[10px] font-bold ${
                          it.kind === "known_text"
                            ? "bg-indigo-100 text-indigo-950"
                            : "bg-emerald-100 text-emerald-950"
                        }`}
                      >
                        {it.kind === "known_text"
                          ? "KNOWN TEXT · PRACTICE ONLY (NOT NIPUN REF)"
                          : "UNKNOWN TEXT · ASSESSMENT PASSAGE"}
                      </span>
                      <span className="rounded-full bg-stone-100 px-2 py-0.5 font-mono-tech text-[10px]">
                        {it.review_status} · v{it.version}
                      </span>
                    </div>
                    <div className="mt-1 font-mono-tech text-[11px] text-[#5C5952]">
                      {it.lang} ({it.script}) · Grade {it.grade_min} · Words: {it.metrics?.word_count} · Aksharas:{" "}
                      {it.metrics?.akshara_count} · Sentences: {it.metrics?.sentence_count} · Conjunct ratio:{" "}
                      {it.metrics?.conjunct_ratio}
                    </div>
                  </div>
                </div>

                <p className="rounded-xl bg-[#FAF8F4] p-3 text-sm leading-relaxed text-[#141413]">{it.text}</p>

                {it.warnings?.map((w: string, i: number) => (
                  <div key={i} className="flex items-start gap-1.5 rounded-xl bg-amber-50 px-3 py-2 text-[11px] text-amber-950">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" />
                    <span>{w}</span>
                  </div>
                ))}

                <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
                  <button
                    type="button"
                    onClick={async () => {
                      const nextKind = it.kind === "known_text" ? "unknown_text" : "known_text";
                      await patchContentItem(it.id, { kind: nextKind }, role);
                      setStatusMsg(`Retagged '${it.title}' as ${nextKind}`);
                      await refreshItems();
                    }}
                    className="rounded-full border border-black/15 px-3 py-1.5 font-semibold"
                  >
                    Switch to {it.kind === "known_text" ? "Assessment Passage" : "Syllabus Known Text"}
                  </button>

                  {it.kind === "unknown_text" && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(editingId === it.id ? null : it.id);
                        const existingQs = (it.questions ?? []).map((q: any) => q.prompt);
                        setQPrompts([
                          existingQs[0] || "",
                          existingQs[1] || "",
                          existingQs[2] || "",
                          existingQs[3] || "",
                        ]);
                      }}
                      className="rounded-full border border-black/15 px-3 py-1.5 font-semibold"
                    >
                      4 Questions ({it.questions?.length || 0})
                    </button>
                  )}

                  {it.review_status !== "educator_signed_off" && (
                    <button
                      type="button"
                      onClick={async () => {
                        await approveContentItem(it.id, "educator_signed_off", role);
                        setStatusMsg(`Educator signed off '${it.title}' — now live in Observe!`);
                        await refreshItems();
                      }}
                      className="flex items-center gap-1 rounded-full bg-emerald-700 px-3.5 py-1.5 font-semibold text-white"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Confirm Lang &amp; Sign Off
                    </button>
                  )}

                  {it.review_status === "educator_signed_off" && (
                    <button
                      type="button"
                      onClick={() => onLaunchObserveWithPassage(it.lang, it.id, it.grade_min)}
                      className="flex items-center gap-1 rounded-full bg-[#141413] px-3.5 py-1.5 font-semibold text-white hover:bg-[#FF4F1F]"
                    >
                      <Play className="h-3.5 w-3.5" /> Observe with Passage
                    </button>
                  )}
                </div>

                {editingId === it.id && (
                  <div className="space-y-2 rounded-xl border border-stone-200 bg-[#FAF8F4] p-3 text-xs">
                    <div className="font-bold">Edit 4 Comprehension Questions (Literal / Vocabulary / Inference [S1:p201])</div>
                    {qPrompts.map((qp, idx) => (
                      <input
                        key={idx}
                        value={qp}
                        onChange={(e) => {
                          const copy = [...qPrompts];
                          copy[idx] = e.target.value;
                          setQPrompts(copy);
                        }}
                        placeholder={`Question ${idx + 1} (${idx === 3 ? "inference" : idx === 2 ? "vocabulary" : "literal"})`}
                        className="w-full rounded-lg border border-black/15 bg-white px-3 py-1.5"
                      />
                    ))}
                    <button
                      type="button"
                      onClick={async () => {
                        const qs = qPrompts
                          .filter((x) => x.trim())
                          .map((prompt, idx) => ({
                            id: `q${idx + 1}`,
                            type: idx === 3 ? "inference" : idx === 2 ? "vocabulary" : "literal",
                            prompt: prompt.trim(),
                            expected_answers: [],
                          }));
                        await patchContentItem(it.id, { questions: qs, lang_confirmed: true }, role);
                        setEditingId(null);
                        setStatusMsg("Saved comprehension questions.");
                        await refreshItems();
                      }}
                      className="rounded-full bg-[#141413] px-4 py-1.5 font-semibold text-white"
                    >
                      Save Questions
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* Right: Upload Wizard */}
        <div className="lg:col-span-5">
          <div className="rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#0B6BCB]">
              <FileUp className="h-4 w-4" />
              <span>Upload Reading Content (.txt, .csv, .docx, .pdf)</span>
            </div>
            <p className="text-[11px] text-[#5C5952]">
              Automatically splits units by headings/blank lines, detects script, and computes akshara &amp; sentence counts. Content stays strictly private to your school.
            </p>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Source / Book Title"
              className="w-full rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={lang}
                onChange={(e) => setLang(e.target.value)}
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              >
                {manifests.map((m) => (
                  <option key={m.code} value={m.code}>
                    {m.name_native} ({m.code})
                  </option>
                ))}
              </select>
              <select
                value={gradeMin}
                onChange={(e) => setGradeMin(Number(e.target.value))}
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-2 text-xs"
              >
                {[0, 1, 2, 3, 4, 5].map((g) => (
                  <option key={g} value={g}>
                    {g === 0 ? "Balvatika" : `Class ${g}`}
                  </option>
                ))}
              </select>
            </div>

            <label className="flex items-start gap-2 rounded-xl border border-stone-200 bg-[#FAF8F4] p-2.5 text-xs">
              <input
                type="checkbox"
                checked={rightsAttested}
                onChange={(e) => setRightsAttested(e.target.checked)}
                className="mt-0.5"
              />
              <span>My school has permission to use this text for classroom reading (private to our school).</span>
            </label>

            <input
              type="file"
              aria-label="Upload Content File"
              accept=".txt,.csv,.docx,.pdf"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                try {
                  const res = await uploadContentFile({
                    file,
                    title,
                    sourceKind: shelf === "known_text" ? "curriculum" : "assessment_bank",
                    defaultItemKind: shelf,
                    lang,
                    langConfirmed: true,
                    gradeMin,
                    gradeMax: gradeMin,
                    rightsAttested,
                    role,
                  });
                  setStatusMsg(`Detected ${res.units_count} unit(s) from '${file.name}'. Review & sign off to publish.`);
                  await refreshItems();
                } catch (err: any) {
                  setStatusMsg(err?.message || "Upload failed");
                } finally {
                  e.target.value = "";
                }
              }}
              className="w-full text-xs"
            />
            <div className="flex items-center gap-1.5 text-[11px] text-[#5C5952]">
              <BookOpen className="h-3.5 w-3.5" />
              <span>Scanned image PDFs show a clear OCR notice; use text PDFs, DOCX, CSV, or UTF-8 TXT.</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
