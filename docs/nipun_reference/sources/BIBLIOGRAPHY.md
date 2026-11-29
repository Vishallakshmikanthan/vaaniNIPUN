# NIPUN Bharat Reference Source Registry (`AC-01`)

This directory is the canonical bibliography and citation registry for VaaniNIPUN. Every benchmark row in `packs/*/benchmarks.json`, every learning-outcome tag (`ECL1` / `ECL2`), and every pedagogical claim in code or documentation must cite a registered `source` ID listed below.

> **Redistribution Notice:** Large third-party PDF files (~66 MB) are excluded from Git via `.gitignore` to respect copyright/redistribution boundaries and keep clones fast. Official download URLs and exact PDF/printed page mappings are recorded below so every citation is independently verifiable.

---

## Registered Sources

| Source ID | Authority Tier | Title & Publisher | Year | Reference / URL | Page Convention |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **`S1`** | **A (Primary Official)** | *NIPUN BHARAT: National Initiative for Proficiency in Reading with Understanding and Numeracy — Guidelines for Implementation*, Department of School Education & Literacy, Ministry of Education, Government of India (332 pp.) | 2021 | `https://www.education.gov.in/sites/upload_files/mhrd/files/nipun_bharat_eng1.pdf` (RIS metadata in `KS29BVI6.ris`) | `printed_page = pdf_page - 2` |
| **`S2`** | **A (Primary Official)** | *NIPUN Bharat Booklet* (`NIPUNBharat_web.pdf`, 33 pp.), Ministry of Education, Government of India | 2021 | Ministry of Education NIPUN Bharat portal (`nipunbharat.education.gov.in`) | `pdf_page` (Lakshya pp.12–13, stress-free SBA p.15, HPC p.16, home language p.5) |
| **`S3`** | **A (Programme) / B (State Results)** | *NIPUN Bharat Mission: Best Practices Compendium* (82 pp.), Central Square Foundation & State PMUs | July 2025 | `centralsquarefoundation.org` (Gujarat VSK pp.55–56, TN Palli Paarvai pp.51–52, Haryana FLN Stack pp.49–50, MP SHIKSHA MP pp.46–47, MP Multigrade pp.28–29, Telangana FLN pp.12–13 & 53–54, Bihar PTM pp.76–77) | `printed_page = pdf_page - 2` |
| **`S4`** | **A (Primary Official)** | *Foundational Literacy and Numeracy: NIPUN Bharat* Ministry Slide Deck (`doc20217531.pdf`, 25 slides), Ministry of Education, Government of India | 2021 | Ministry of Education official presentation deck (Slide 5 fluency, Slide 7 vision, Slide 8 objectives, Slide 11 Lakshyas, Slide 12 assessments, Slide 23 NDEAR monitoring) | `slide` number |
| **`S5`** | **B- (Secondary Summary)** | School-level summary note (`2024060288.pdf`, 2 pp.) | 2024 | Internal reference only — **not** used for primary benchmark rules | `pdf_page` |
| **`S6`** | **B (Peer-Reviewed Secondary)** | Santosh Kumar Yadav, *"Primary Education and NIPUN Bharat Scheme: Strengthening Foundational Literacy and Numeracy for Sustainable Learning Outcomes in India"*, IJVRA Vol. 4, Issue 3, pp. 717–724, ISSN 2984-8903 (CC BY 4.0) | March 2026 | `https://www.ijvra.org/` (ID: `IJVRA2603611`; challenges: teacher shortages/workload, multigrade classrooms, digital divide, reporting fatigue) | `pdf_page` |
| **`S7`** | **C (Vendor Blog)** | iDream Education blog summary (`nipun-bharat-goals-implementation-impact.pdf`, 4 pp.) | — | Vendor marketing — **never** cited for rules or benchmarks | — |
| **`S8`** | **Metadata** | BibTeX/RIS citation record for `S1` (`KS29BVI6.ris`) | 2021 | Stored verbatim in `docs/nipun_reference/sources/KS29BVI6.ris` | — |

## State SCERT Circular Prefix Convention

When a State SCERT or Directorate issues an official state-specific ORF target (`[S1:p188, S1:p199]`), register its circular under:
- ID pattern: `SCERT_<ISO_STATE_CODE>_<YEAR>_<REF>` (for example, `SCERT_UP_2026_FLN01` or `SCERT_TN_2026_EE02`).
- Mandatory fields: `circular_ref`, `effective_date`, `approved_by`, and linked circular notice.
