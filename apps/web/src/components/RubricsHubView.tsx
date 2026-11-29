import React, { useEffect, useState } from "react";
import type { UserRole } from "@vaani/contracts";
import { Copy, Save } from "lucide-react";
import type { ClassSummaryItem } from "../lib/apiClient";
import { assignClassRubric, cloneRubric, editRubricVersioned, fetchRubrics } from "../lib/schoolApi";

interface RubricsHubViewProps {
  role: UserRole;
  classes: ClassSummaryItem[];
  activeClassId: string;
  uiLang: string;
  simulateOffline: boolean;
  onRefresh: () => void;
}

export const RubricsHubView: React.FC<RubricsHubViewProps> = ({
  role,
  classes,
  activeClassId,
  uiLang,
  simulateOffline,
  onRefresh,
}) => {
  const [rubrics, setRubrics] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>("rub-system-nipun-v1");
  const [cloneName, setCloneName] = useState("Class Reading Rubric");
  const [editLevelText, setEditLevelText] = useState<Record<string, string>>({});
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadAll = async () => {
    const list = await fetchRubrics(role, simulateOffline);
    setRubrics(list);
    if (list.length && !list.find((x) => x.id === selectedId)) {
      setSelectedId(list[0].id);
    }
  };

  useEffect(() => {
    void loadAll();
  }, [role, simulateOffline]);

  const activeRubric = rubrics.find((r) => r.id === selectedId) ?? rubrics[0];
  const langKey = uiLang === "hi-IN" ? "hi-IN" : "en-IN";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div>
          <div className="font-mono-tech text-[11px] font-bold uppercase text-[#FF4F1F]">
            [ SP-07 · FOUR-LEVEL READING RUBRICS — S1:p75, S1:p137–138 ]
          </div>
          <h1 className="mt-1 font-editorial text-3xl text-[#141413]">Reading Fluency Rubrics</h1>
          <p className="text-xs text-[#5C5952]">
            Fixed dimensions (Accuracy, Speed, Expression, Comprehension) &amp; 4 progress levels. Editing descriptors creates a new version so historical ratings stay immutable.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-full border border-black/15 bg-[#FAF8F4] px-3.5 py-2 text-xs font-semibold"
          >
            {rubrics.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} (v{r.version})
              </option>
            ))}
          </select>

          {activeRubric && (
            <button
              type="button"
              onClick={async () => {
                await assignClassRubric(activeClassId, activeRubric.id, role);
                setStatusMsg(`Assigned '${activeRubric.name}' (v${activeRubric.version}) to ${activeClassId}.`);
                onRefresh();
              }}
              className="rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
            >
              Assign to {classes.find((c) => c.id === activeClassId)?.label || activeClassId}
            </button>
          )}
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-950">
          {statusMsg}
        </div>
      )}

      {activeRubric && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-black/10 bg-white p-4 text-xs">
            <div className="flex items-center gap-2">
              <input
                value={cloneName}
                onChange={(e) => setCloneName(e.target.value)}
                placeholder="New Class Rubric Name"
                className="rounded-xl border border-black/15 bg-[#FAF8F4] px-3 py-1.5"
              />
              <button
                type="button"
                onClick={async () => {
                  const cloned = await cloneRubric(activeRubric.id, cloneName, role);
                  setStatusMsg(`Cloned '${cloned.name}' (v${cloned.version}). You can now edit its descriptors.`);
                  setSelectedId(cloned.id);
                  await loadAll();
                }}
                className="flex items-center gap-1 rounded-full border border-black/15 px-3.5 py-1.5 font-semibold hover:bg-black/5"
              >
                <Copy className="h-3.5 w-3.5" /> Clone for Class
              </button>
            </div>

            {activeRubric.status !== "system" && (
              <button
                type="button"
                onClick={async () => {
                  const dims = (activeRubric.definition?.dimensions ?? []).map((d: any) => {
                    const updatedLevels: Record<string, any> = {};
                    for (const lv of ["1", "2", "3", "4"]) {
                      const k = `${d.key}:${lv}`;
                      updatedLevels[lv] = {
                        ...d.levels[lv],
                        [langKey]: editLevelText[k] ?? d.levels[lv]?.[langKey] ?? d.levels[lv]?.["en-IN"],
                      };
                    }
                    return { key: d.key, levels: updatedLevels };
                  });
                  const bumped = await editRubricVersioned(activeRubric.id, { name: activeRubric.name, dimensions: dims }, role);
                  setSelectedId(bumped.id);
                  setStatusMsg(`Saved new version v${bumped.version} — older child ratings keep v${activeRubric.version}!`);
                  await loadAll();
                }}
                className="flex items-center gap-1 rounded-full bg-emerald-700 px-4 py-1.5 font-semibold text-white"
              >
                <Save className="h-3.5 w-3.5" /> Save Descriptor Edits (New Version)
              </button>
            )}
          </div>

          <div className="overflow-x-auto rounded-[24px] border border-black/[0.08] bg-white p-5 shadow-xs">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-stone-200 text-[11px] uppercase text-[#5C5952]">
                  <th className="p-3">Dimension [S1:p75]</th>
                  <th className="p-3">L1: Needs a lot of support</th>
                  <th className="p-3">L2: Can do with support</th>
                  <th className="p-3">L3: Age-appropriate</th>
                  <th className="p-3">L4: More than expected</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {(activeRubric.definition?.dimensions ?? []).map((dim: any) => (
                  <tr key={dim.key}>
                    <td className="p-3 align-top font-bold text-[#141413]">
                      <div className="capitalize">{dim.key}</div>
                      <div className="mt-1 font-mono-tech text-[10px] font-normal text-[#5C5952]">
                        {dim.system_suggestion_allowed
                          ? "System suggests w/ citation"
                          : "Teacher-only (no cut-off)"}
                      </div>
                    </td>
                    {["1", "2", "3", "4"].map((lv) => {
                      const k = `${dim.key}:${lv}`;
                      const baseTxt = dim.levels?.[lv]?.[langKey] || dim.levels?.[lv]?.["en-IN"] || "";
                      return (
                        <td key={lv} className="p-3 align-top text-[#141413]">
                          {activeRubric.status === "system" ? (
                            <p className="leading-relaxed">{baseTxt}</p>
                          ) : (
                            <textarea
                              rows={3}
                              value={editLevelText[k] ?? baseTxt}
                              onChange={(e) => setEditLevelText({ ...editLevelText, [k]: e.target.value })}
                              className="w-full rounded-lg border border-black/15 bg-[#FAF8F4] p-2 text-xs"
                            />
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
