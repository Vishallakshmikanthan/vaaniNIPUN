import React, { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, FileCode2, Scale } from "lucide-react";
import { getApiBaseUrl } from "../lib/apiClient";

interface PdfSourceItem {
  filename: string;
  size_kb: number;
  url: string;
}

const CITATION_MAP: Record<string, { code: string; title: string; authority: string; keyPages: string }> = {
  "825047249-nipun-bharat-eng-1.pdf": {
    code: "S1",
    title: "NIPUN Bharat Guidelines for Implementation (300 pp.)",
    authority: "Ministry of Education, Govt. of India",
    keyPages: "pp. 16, 136–138 (SBA Level I–IV), 188, 199–201 (Lakshyas), 204–205 (HPC), 264 (Odisha MLE), 273–279 (ECL1/ECL2)",
  },
  "NIPUNBharat_web.pdf": {
    code: "S2",
    title: "NIPUN Bharat Summary Booklet (24 pp.)",
    authority: "Department of School Education & Literacy, MoE",
    keyPages: "pp. 11–13 (Foundational Literacy Lakshya overview)",
  },
  "NIPUN Bharat Mission Compedium.pdf": {
    code: "S3",
    title: "NIPUN Bharat Best Practices Compendium (106 pp.)",
    authority: "MoE & State SCERTs",
    keyPages: "pp. 28–29 (MP Multigrade), pp. 46–47 (SHIKSHA MP Spot-Check), pp. 51–52 (TN Palli Paarvai), pp. 76–77 (Abhibhavak Baithak PTM)",
  },
  "doc20217531.pdf": {
    code: "S4",
    title: "PIB Official Release on NIPUN Bharat Launch",
    authority: "Press Information Bureau, Govt. of India (05 Jul 2021)",
    keyPages: "Sections 7, 11, 12 (Balvatika–Class 3 scope; Grades 4–5 catch-up support)",
  },
  "2024060288.pdf": {
    code: "S5",
    title: "NIPUN Bharat Implementation Study (2024)",
    authority: "Academic Research Paper",
    keyPages: "Field implementation dynamics & teacher workload analysis",
  },
  "Primary_Education_and_NIPUN_Bharat_Scheme_Strength.pdf": {
    code: "S6",
    title: "Primary Education & NIPUN Bharat Strengths / Bottlenecks",
    authority: "Secondary Research Paper",
    keyPages: "p. 3 (Multigrade classrooms), p. 7 (Behavioral & digital friction)",
  },
  "nipun-bharat-goals-implementation-impact.pdf": {
    code: "S7",
    title: "NIPUN Bharat Goals, Implementation & Impact Overview",
    authority: "Secondary Policy Summary",
    keyPages: "Mission overview & state adoption summary",
  },
};

export const NipunAlignmentHubView: React.FC = () => {
  const [pdfSources, setPdfSources] = useState<PdfSourceItem[]>([]);
  const [schemaPreview, setSchemaPreview] = useState<string>("");

  useEffect(() => {
    const base = getApiBaseUrl();
    fetch(`${base}/v1/nipun/reference`)
      .then((r) => (r.ok && (r.headers.get("content-type") || "").includes("application/json") ? r.json() : null))
      .then((d) => {
        if (d?.pdf_sources) setPdfSources(d.pdf_sources);
      })
      .catch(() => null);

    fetch(`${base}/v1/schemas/reading_observation.v1.json`)
      .then((r) => (r.ok && (r.headers.get("content-type") || "").includes("application/json") ? r.json() : null))
      .then((s) => {
        if (s) setSchemaPreview(JSON.stringify(s, null, 2));
      })
      .catch(() => null);
  }, []);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-[32px] border border-black/[0.08] bg-white p-6 shadow-xs sm:p-8">
        <div className="inline-flex items-center gap-2 rounded-full bg-sky-50 px-3 py-1 font-mono-tech text-[11px] font-semibold uppercase tracking-wider text-sky-900">
          <Scale className="h-3.5 w-3.5" />
          <span>ROUTE /nipun · EVIDENCE-FIRST POLICY ALIGNMENT &amp; OPEN SCHEMA</span>
        </div>
        <h1 className="mt-2 font-editorial text-3xl text-[#141413] sm:text-4xl">
          NIPUN Bharat Alignment, 7 Primary PDFs &amp; Open Schema
        </h1>
        <p className="mt-2 max-w-4xl text-sm leading-relaxed text-[#5C5952]">
          Every stage mode, benchmark band, comprehension step, SBA rubric level, and privacy claim in VaaniNIPUN
          v2 is traceable to page-cited Ministry of Education primary documents stored directly inside this
          repository (`docs/nipun_reference/`). No unverified government API or legal certification is claimed.
        </p>
      </div>

      {/* 5-Stage Official NIPUN Lakshya Table */}
      <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
          [ 1 · FIVE-STAGE FOUNDATIONAL LITERACY CONTINUUM — ZERO ACCURACY GATING (AC-01..AC-06) ]
        </div>
        <h2 className="mt-1 text-xl font-bold text-[#141413]">
          Stage-Exact NIPUN Lakshya Decision Rules
        </h2>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-black/10 font-mono-tech text-[10px] uppercase text-[#6B6860]">
                <th className="py-2.5 pr-4">Stage</th>
                <th className="py-2.5 pr-4">Engine Mode</th>
                <th className="py-2.5 pr-4">WCPM Reference</th>
                <th className="py-2.5 pr-4">Comprehension</th>
                <th className="py-2.5 pr-4">ECL Outcomes</th>
                <th className="py-2.5">Primary Citations</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/[0.06]">
              <tr>
                <td className="py-3 pr-4 font-bold">Balvatika (Age 5–6)</td>
                <td className="py-3 pr-4 font-mono-tech">letter_sound_word_checklist</td>
                <td className="py-3 pr-4 text-emerald-800 font-semibold">None (Untimed Checklist)</td>
                <td className="py-3 pr-4">Oral picture talk</td>
                <td className="py-3 pr-4 font-mono-tech">ECL1-3.4, ECL2-3.3</td>
                <td className="py-3 font-mono-tech text-[#0B6BCB]">S1:p199, S1:p273</td>
              </tr>
              <tr>
                <td className="py-3 pr-4 font-bold">Class 1</td>
                <td className="py-3 pr-4 font-mono-tech">sentence_reading</td>
                <td className="py-3 pr-4 text-emerald-800 font-semibold">None (4–5 Unseen Words/Sent.)</td>
                <td className="py-3 pr-4">Teacher sentence confirmation</td>
                <td className="py-3 pr-4 font-mono-tech">ECL1-4.5, ECL2-4.6</td>
                <td className="py-3 font-mono-tech text-[#0B6BCB]">S1:p200, S1:p275</td>
              </tr>
              <tr>
                <td className="py-3 pr-4 font-bold">Class 2</td>
                <td className="py-3 pr-4 font-mono-tech">orf_band</td>
                <td className="py-3 pr-4 font-semibold">~45–60 WCPM Band (Conflict S1:p16 30–45 noted)</td>
                <td className="py-3 pr-4">3 Oral Qs (Disaggregated)</td>
                <td className="py-3 pr-4 font-mono-tech">ECL1-5.5, ECL2-5.7</td>
                <td className="py-3 font-mono-tech text-[#0B6BCB]">S1:p200, S1:p16, S2:p12</td>
              </tr>
              <tr>
                <td className="py-3 pr-4 font-bold">Class 3</td>
                <td className="py-3 pr-4 font-mono-tech">orf_min_plus_comprehension</td>
                <td className="py-3 pr-4 font-semibold">≥60 WCPM (Unseen 8–10 sentences)</td>
                <td className="py-3 pr-4 font-bold text-[#9A3412]">Mandatory ≥3 of 4 Qs (Teacher-Marked)</td>
                <td className="py-3 pr-4 font-mono-tech">ECL1-6.5c, ECL1-6.6c, ECL2-6.7</td>
                <td className="py-3 font-mono-tech text-[#0B6BCB]">S1:p201, S2:p13, S1:p279</td>
              </tr>
              <tr>
                <td className="py-3 pr-4 font-bold">Classes 4–5 (Catch-Up)</td>
                <td className="py-3 pr-4 font-mono-tech">observation_only</td>
                <td className="py-3 pr-4 text-[#5C5952]">Diagnostic Observation Only (No Pass/Fail)</td>
                <td className="py-3 pr-4">Optional comprehension check</td>
                <td className="py-3 pr-4 font-mono-tech">Remedial FLN Support</td>
                <td className="py-3 font-mono-tech text-[#0B6BCB]">S4:s7</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* 7 Preserved NIPUN PDFs in Repo */}
      <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#6B6860]">
              [ 2 · SEVEN PRIMARY &amp; SECONDARY NIPUN PDFS ARCHIVED IN REPO ]
            </div>
            <h2 className="mt-1 text-xl font-bold text-[#141413]">
              Click Any Source Document to Open Official PDF (`docs/nipun_reference/sources/`)
            </h2>
          </div>
          <span className="rounded-full bg-emerald-50 px-3 py-1 font-mono-tech text-[11px] font-bold text-emerald-900">
            <CheckCircle2 className="mr-1 inline h-3.5 w-3.5" />
            {pdfSources.length || 7} PDFs Preserved in Repo
          </span>
        </div>

        <div className="mt-4 grid gap-3.5 md:grid-cols-2">
          {(pdfSources.length > 0
            ? pdfSources
            : Object.keys(CITATION_MAP).map((fn) => ({
                filename: fn,
                size_kb: 0,
                url: `/v1/nipun/sources/${encodeURIComponent(fn)}`,
              }))
          ).map((item) => {
            const meta = CITATION_MAP[item.filename] || {
              code: "DOC",
              title: item.filename,
              authority: "Archived Reference",
              keyPages: "Referenced in BIBLIOGRAPHY.md",
            };
            return (
              <a
                key={item.filename}
                href={item.url}
                target="_blank"
                rel="noreferrer"
                className="group flex items-start justify-between gap-3 rounded-2xl border border-black/[0.08] bg-[#FAF8F4] p-4 transition hover:border-[#141413] hover:bg-white"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-[#141413] px-2.5 py-0.5 font-mono-tech text-[10px] font-bold text-white">
                      {meta.code}
                    </span>
                    <span className="text-sm font-bold text-[#141413] group-hover:text-[#FF4F1F]">
                      {meta.title}
                    </span>
                  </div>
                  <div className="text-xs font-medium text-[#5C5952]">{meta.authority}</div>
                  <div className="text-[11px] text-[#6B6860]">{meta.keyPages}</div>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-1 font-mono-tech text-[10px] text-[#5C5952]">
                  <ExternalLink className="h-4 w-4 text-[#141413] group-hover:text-[#FF4F1F]" />
                  {item.size_kb > 0 && <span>{item.size_kb} KB</span>}
                </div>
              </a>
            );
          })}
        </div>
      </div>

      {/* Published Open Observation Schema */}
      <div className="rounded-[28px] border border-black/[0.08] bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#0B6BCB]">
              [ 3 · NDEAR-ALIGNED OPEN INTEROPERABILITY CONTRACT (AC-10 / AC-14) ]
            </div>
            <h2 className="mt-1 text-xl font-bold text-[#141413]">
              Published `reading_observation.v1` JSON Schema
            </h2>
            <p className="mt-1 text-xs text-[#5C5952]">
              Neutral open schema so State SCERTs, DIKSHA/Vidya Samiksha Kendra pilots, or offline school tools
              can ingest disaggregated observations once official state mappings are published.
            </p>
          </div>
          <a
            href="/v1/schemas/reading_observation.v1.json"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full bg-[#141413] px-4 py-2 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
          >
            <FileCode2 className="h-4 w-4" />
            <span>Open Raw JSON Schema</span>
          </a>
        </div>

        {schemaPreview && (
          <pre className="mt-4 max-h-72 overflow-auto rounded-2xl bg-[#141413] p-4 font-mono-tech text-[11px] leading-relaxed text-emerald-300">
            {schemaPreview}
          </pre>
        )}
      </div>
    </div>
  );
};
