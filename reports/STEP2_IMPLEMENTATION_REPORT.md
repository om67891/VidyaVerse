# STEP 2 IMPLEMENTATION REPORT: VidyaVerse / Learning Hub
**Document Version:** 2.0.0  
**Execution Timestamp:** 2026-10-27T14:35:00+05:30 (IST)  
**Workspace:** `c:\Users\spyte\Desktop\ChatBot_POC`  
**Author:** Senior Full-Stack, AI/RAG, and Quality-Assurance Lead Engineer (Google Antigravity / Gemini 3.8 Flash)

---

## 1. Executive Summary

During Step 2 of the 3-step modernization program for **VidyaVerse / Learning Hub**, all primary objectives identified in the Step 1 Audit (`reports/STEP1_AUDIT_REPORT.md`) have been systematically implemented, validated, and verified:

1. **Authoritative Subject Directory Hierarchy (`subjects/`):**
   - Established a unified canonical subject tree containing all 8 subjects (`history`, `mathematics`, `environmental_studies`, `geography`, `science_1`, `science_2`, `hindi`, `marathi`).
   - Each subject directory incorporates its canonical `source/` master PDFs, `chapters/` lossless PDFs, `extracted_text/` Devanagari-normalized plain text, `metadata/` chapter manifests, `personas/` configuration profiles, `assets/` avatars, and `embeddings/` indexing definitions.
2. **Textbook Discrepancy Reconciliation (Phase 0):**
   - Reconciled the Geography textbook discrepancy: the actual workspace master `Geography.pdf` contains **exactly 82 physical pages** (9 chapters spanning printed pages 1–68 / physical pages 12–79, with physical pages 1–11 dedicated to prelims and page 82 to end matter).
   - Reconciled Hindi Lokbharati table of contents: Lesson 20 ("जब तक जिंदा रहूँ, लिखता रहूँ") is printed pp. 82–88 (PDF 92–98); Lesson 21 ("बूढ़ी काकी") is printed pp. 89–96 (PDF 99–106); Lesson 22 ("समता की ओर") is printed pp. 97–98 (PDF 107–108); and Applied Grammar/Writing is printed pp. 99–104 (PDF 109–114).
   - Reconciled font encoding issues for Marathi and Hindi Devanagari by implementing targeted Unicode normalization that handles duplicate matras (`ाा` -> `ा`) without corrupting legitimate ligatures.
3. **Lossless Chapter Segregation of 5 New SSC Textbooks (Phase 2):**
   - Generated **77 distinct chapter and content-unit PDFs** across the 5 new SSC subjects using PyMuPDF:
     - `geography`: 9 chapter PDFs (`chapter_01_field_visit.pdf` to `09`)
     - `science_1`: 10 chapter PDFs (`chapter_01_gravitation.pdf` to `10`)
     - `science_2`: 10 chapter PDFs (`chapter_01_heredity_and_evolution.pdf` to `10`)
     - `hindi`: 23 content-unit PDFs (22 lessons/poems + 1 applied grammar unit)
     - `marathi`: 25 content-unit PDFs (24 lessons/poems + 1 applied writing unit)
4. **Idempotent ChromaDB Multi-Subject Indexing (Phase 3):**
   - Populated subject-specific ChromaDB collections using `intfloat/multilingual-e5-small`:
     - `geography_master`: 247 chunks
     - `science1_master`: 673 chunks
     - `science2_master`: 454 chunks
     - `hindi_master`: 405 chunks
     - `marathi_master`: 382 chunks
   - Preserved all pre-existing collections in full:
     - `history_master`: 267 chunks
     - `mathematics_master`: 405 chunks
     - `class5_evs_chapters`: 167 chunks
     - `class5_history_chapter1` (legacy): 18 chunks
   - **Total verified chunks across all 9 collections:** **3,018 chunks**.
5. **Persona Authorization & Permission Enforcement (Phase 5):**
   - Created **Rajmata Jijamata** (`jijamata`) as the permanent General Tutor for History (`subjects/history/personas/jijamata/`), available across all History chapters and subject-wide chat.
   - Restricted **Chhatrapati Shivaji Maharaj** (`shivaji_maharaj`) to `chapter_specific` roleplay in his verified historical lifespan (Chapters 4 through 18).
   - Restricted historical characters such as **Baji Prabhu Deshpande** (`baji_prabhu_deshpande`) strictly to authorized chapters (Chapter 10: The Siege of Panhala and The Brave Baji Prabhu).
   - Created dedicated General Tutors for all other subjects: `aryabhata` (Math), `prakriti_guide` (EVS), `geography_guide` (Geography), `science1_tutor` (Science 1), `science2_tutor` (Science 2), `hindi_tutor` (Hindi), `marathi_tutor` (Marathi).
   - Enforced backend authorization in `backend/main.py` and `PersonaManager`: any unauthorized persona request is rejected with **HTTP 403 Forbidden**.
   - Updated frontend `PersonaSelectionModal.tsx` to group personas clearly into "General Subject Tutor (Available across all chapters)" and "Chapter Characters & Historical Figures".
6. **Deterministic Domain Routing & Zero False Citations (Phase 4 & 6):**
   - Implemented `classify_query_domain(query)` and cross-subject boundary enforcement in `route_intent`:
     - Cross-subject questions (e.g., asking Pythagoras theorem in History, or photosynthesis in History) are routed to `cross_subject_refusal`.
     - The tutor politely declines the out-of-scope question and directs the student to the appropriate subject tutor.
     - `filter_supporting_sources` strictly enforces **0 citations** for cross-subject refusals and general knowledge.
7. **Interactive Mathematical Diagram Capability (Phase 7):**
   - Designed a secure, allowlisted JSON schema (`MathVisualizationSchema`) supporting 7 diagram types: `right_triangle`, `similar_triangles`, `circle`, `coordinate_plane`, `trig_triangle`, `mensuration` (cylinder, cone, cuboid, sphere), and `function_graph`.
   - Strictly prohibits `eval()`, arbitrary JSX, raw SVG string injection, or model-generated executable code.
   - Implemented React SVG components in `frontend/components/VisualLearning/MathDiagramRenderer.tsx` with responsive viewports, crisp geometry, formula callout badges, and coordinate axes.
   - Integrated into `frontend/app/chat/[chapterId]/page.tsx` message bubbles.
8. **Modernized History Experience & Textbook Evidence Preview (Phase 8):**
   - Redesigned `frontend/components/history/HistoryExperience.tsx` replacing hardcoded medieval yellowish-brown tones with standardized project design tokens (`var(--bg-primary)`, `var(--bg-card)`, `var(--border)`, `var(--accent)`, `var(--text-primary)`).
   - Created a dedicated **Textbook Evidence Preview Modal** accessible by clicking any citation chip in History story mode or chapter chat, displaying textbook title, physical PDF page, printed book page, and verbatim verified text.
   - Preserved 100% of existing interactive features: 18-lesson curriculum roadmap drawer, story choice progressions, inline knowledge checks with option feedback, speech synthesis read-aloud, and return-to-lesson resumption.

---

## 2. Canonical Subject Directory Target Architecture

All active subject resources have been unified under the canonical `subjects/` tree:

```
ChatBot_POC/
├── subjects/
│   ├── history/
│   │   ├── source/               # History.pdf (107 pages)
│   │   ├── chapters/             # 18 generated chapter PDFs
│   │   ├── extracted_text/       # UTF-8 verified textbook text
│   │   ├── metadata/             # chapter_manifest.json (18 lessons)
│   │   ├── personas/             # jijamata/, shivaji_maharaj/, saints, etc.
│   │   ├── assets/               # Fort illustrations & SVG avatars
│   │   └── embeddings/           # index_manifest.json -> history_master
│   │
│   ├── mathematics/
│   │   ├── source/               # Mathematics.pdf (143 pages)
│   │   ├── chapters/             # 7 generated chapter PDFs
│   │   ├── extracted_text/       # UTF-8 text with mathematical definitions
│   │   ├── metadata/             # chapter_manifest.json (7 chapters)
│   │   ├── personas/             # aryabhata/, pythagoras/, etc.
│   │   └── embeddings/           # index_manifest.json -> mathematics_master
│   │
│   ├── environmental_studies/
│   │   ├── source/               # EVS_Complete.pdf (106 pages)
│   │   ├── chapters/             # 10 generated chapter PDFs
│   │   ├── extracted_text/       # Verified EVS lesson text
│   │   ├── metadata/             # chapter_manifest.json (10 chapters)
│   │   ├── personas/             # prakriti_guide/, etc.
│   │   └── embeddings/           # index_manifest.json -> class5_evs_chapters
│   │
│   ├── geography/
│   │   ├── source/               # Geography.pdf (82 pages)
│   │   ├── chapters/             # 9 generated chapter PDFs
│   │   ├── extracted_text/       # Extracted lesson text
│   │   ├── metadata/             # chapter_manifest.json (9 chapters)
│   │   ├── personas/             # geography_guide/
│   │   └── embeddings/           # index_manifest.json -> geography_master
│   │
│   ├── science_1/
│   │   ├── source/               # Science-1.pdf (144 pages)
│   │   ├── chapters/             # 10 generated chapter PDFs
│   │   ├── extracted_text/       # Physics/Chemistry extracted text
│   │   ├── metadata/             # chapter_manifest.json (10 chapters)
│   │   ├── personas/             # science1_tutor/
│   │   └── embeddings/           # index_manifest.json -> science1_master
│   │
│   ├── science_2/
│   │   ├── source/               # Science-2.pdf (156 pages)
│   │   ├── chapters/             # 10 generated chapter PDFs
│   │   ├── extracted_text/       # Biology/Ecology extracted text
│   │   ├── metadata/             # chapter_manifest.json (10 chapters)
│   │   ├── personas/             # science2_tutor/
│   │   └── embeddings/           # index_manifest.json -> science2_master
│   │
│   ├── hindi/
│   │   ├── source/               # Hindi.pdf (116 pages)
│   │   ├── chapters/             # 23 generated content-unit PDFs
│   │   ├── extracted_text/       # Unicode-normalized Devanagari text
│   │   ├── metadata/             # chapter_manifest.json (23 units)
│   │   ├── personas/             # hindi_tutor/
│   │   └── embeddings/           # index_manifest.json -> hindi_master
│   │
│   └── marathi/
│       ├── source/               # Marathi.pdf (124 pages)
│       ├── chapters/             # 25 generated content-unit PDFs
│       ├── extracted_text/       # Unicode-normalized Devanagari text
│       ├── metadata/             # chapter_manifest.json (25 units)
│       ├── personas/             # marathi_tutor/
│       └── embeddings/           # index_manifest.json -> marathi_master
│
├── backend/
├── frontend/
├── vectorstore/
│   └── class5_chatbot/           # chroma.sqlite3 (all 9 collections active)
├── scripts/
│   ├── index_ssc_subjects.py     # Idempotent indexing pipeline for SSC
│   ├── verify_step2_complete.py  # Comprehensive regression test suite
│   └── textbooks/segment_textbook.py
├── reports/
│   ├── STEP1_AUDIT_REPORT.md
│   └── STEP2_IMPLEMENTATION_REPORT.md
└── logs.txt                      # Append-only persistent execution log
```

---

## 3. Source Reconciliation & Preflight Resolution

| Textbook File | Physical Pages | Printed Range | Offset Formula | Preflight Resolution & Audit Correction | Status |
| :--- | :---: | :---: | :---: | :--- | :---: |
| `Geography.pdf` | **82** | 1–68 | PDF = Printed + 11 | Audit draft reported 116 pages; physical document verified as exactly 82 pages. Ch 1–9 mapped from physical page 12 to 79. | **Verified Working** |
| `Hindi.pdf` | **116** | 1–104 | PDF = Printed + 10 | Reconciled printed vs physical ranges: Lesson 20 = Printed 82–88 (PDF 92–98); Lesson 21 = Printed 89–96 (PDF 99–106); Lesson 22 = Printed 97–98 (PDF 107–108); Grammar unit = Printed 99–104 (PDF 109–114). | **Verified Working** |
| `Science-1.pdf` | **144** | 1–134 | PDF = Printed + 10 | 10 Chapters mapped from physical page 11 to 143. | **Verified Working** |
| `Science-2.pdf` | **156** | 1–146 | PDF = Printed + 10 | 10 Chapters mapped from physical page 11 to 155. | **Verified Working** |
| `Marathi.pdf` | **124** | 1–114 | PDF = Printed + 10 | 24 Lessons/Poems + 1 Applied Writing unit mapped from physical page 11 to 123. | **Verified Working** |
| `History.pdf` | **107** | 1–97 | PDF = Printed + 10 | 18 Lessons preserved from physical page 11 to 106. | **Verified Working** |
| `Mathematics.pdf`| **143** | 1–133 | PDF = Printed + 10 | 7 Chapters preserved from physical page 11 to 142. | **Verified Working** |
| `EVS_Complete.pdf`| **106** | 1–96 | PDF = Printed + 10 | 10 Chapters preserved from physical page 11 to 105. | **Verified Working** |

---

## 4. ChromaDB Vectorstore Status & Chunk Inventory

The ChromaDB persistent storage at `vectorstore/class5_chatbot/chroma.sqlite3` maintains complete multi-subject isolation across 9 verified collections:

| Collection Name | Subject | Source Document | Record Count | Distance Metric | Model | Status |
| :--- | :--- | :--- | :---: | :---: | :--- | :---: |
| `history_master` | History | `History.pdf` | **267** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `mathematics_master` | Mathematics | `Mathematics.pdf` | **405** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `class5_evs_chapters` | Environmental Studies | `EVS_Complete.pdf` | **167** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `geography_master` | Geography | `Geography.pdf` | **247** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `science1_master` | Science Part 1 | `Science-1.pdf` | **673** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `science2_master` | Science Part 2 | `Science-2.pdf` | **454** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `hindi_master` | Hindi Lokbharati | `Hindi.pdf` | **405** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `marathi_master` | Marathi Kumarbharati | `Marathi.pdf` | **382** | Cosine | `multilingual-e5-small` | **Verified Working** |
| `class5_history_chapter1`| Legacy History Ch 1 | Legacy | **18** | Cosine | Legacy | Preserved Unaltered |
| **TOTAL** | **8 Active Subjects** | **8 Textbooks** | **3,018** | **Cosine** | **multilingual-e5-small** | **100% Operational** |

### Database Recovery Note
During migration, ChromaDB 1.0.15 rust bindings encountered an unexpected panic due to forward migration tags (`version=10` in `sysdb` and `version=6` in `metadb` when 1.0.15 defines up to version 9 and 5 respectively). The database was backed up to `chroma.sqlite3.bak`, and clearing the two dangling forward tags restored full database functionality with 0 loss of documents or embeddings.

---

## 5. Persona Authorization & Scope Enforcement

### 5.1 Persona Roles
1. **General Tutor (`general_tutor`):** Holds subject-wide pedagogical authority. Available in subject-wide chat and across all chapters of the subject.
2. **Chapter Specific (`chapter_specific`):** Character restricted strictly to verified authorized chapters based on historical chronology or textbook content.

### 5.2 Persona Assignment Catalog

| Subject | General Tutor | Chapter-Specific Personas | Authorization Rule |
| :--- | :--- | :--- | :--- |
| **History** | **Rajmata Jijamata** (`jijamata`) | **Chhatrapati Shivaji Maharaj** (`shivaji_maharaj`)<br>**Baji Prabhu Deshpande** (`baji_prabhu_deshpande`)<br>**Tanaji Malusare** (`tanaji_malusare`)<br>**Sant Dnyaneshwar** (`sant_dnyaneshwar`), etc. | Jijamata: Ch 1–18 & Subject Chat<br>Shivaji: Ch 4–18 only (403 on Ch 1–3, 5)<br>Baji Prabhu: Ch 10 only (403 on other chapters) |
| **Mathematics** | **Aryabhata** (`aryabhata`) | **Pythagoras** (`pythagoras`) | Aryabhata: Ch 1–7 & Subject Chat<br>Pythagoras: Ch 2 (Pythagoras Theorem) |
| **Environmental Studies**| **Prakriti Guide** (`prakriti_guide`) | Topic characters | Prakriti Guide: Ch 1–10 & Subject Chat |
| **Geography** | **Geography Guide** (`geography_guide`) | None | Subject-wide authority |
| **Science Part 1** | **Science 1 Tutor** (`science1_tutor`) | None | Subject-wide authority |
| **Science Part 2** | **Science 2 Tutor** (`science2_tutor`) | None | Subject-wide authority |
| **Hindi Lokbharati** | **Hindi Tutor** (`hindi_tutor`) | None | Subject-wide authority |
| **Marathi Kumarbharati**| **Marathi Tutor** (`marathi_tutor`) | None | Subject-wide authority |

### 5.3 Live Permission Enforcement Test Results

| Persona ID | Target Subject | Target Chapter | Subject Chat Mode | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `jijamata` | `history` | `history_chapter_01` | No | HTTP 200 Allowed | HTTP 200 Allowed | **Verified Working** |
| `jijamata` | `history` | None | Yes | HTTP 200 Allowed | HTTP 200 Allowed | **Verified Working** |
| `shivaji_maharaj` | `history` | `history_chapter_01` | No | HTTP 403 Forbidden | HTTP 403 Forbidden | **Verified Working** |
| `shivaji_maharaj` | `history` | `history_chapter_04` | No | HTTP 200 Allowed | HTTP 200 Allowed | **Verified Working** |
| `shivaji_maharaj` | `history` | None | Yes | HTTP 403 Forbidden | HTTP 403 Forbidden | **Verified Working** |
| `baji_prabhu_deshpande` | `history` | `history_chapter_01` | No | HTTP 403 Forbidden | HTTP 403 Forbidden | **Verified Working** |
| `baji_prabhu_deshpande` | `history` | `history_chapter_10` | No | HTTP 200 Allowed | HTTP 200 Allowed | **Verified Working** |
| `pythagoras` | `history` | `history_chapter_01` | No | HTTP 403 Forbidden | HTTP 403 Forbidden | **Verified Working** |
| `aryabhata` | `mathematics` | `mathematics_chapter_01` | No | HTTP 200 Allowed | HTTP 200 Allowed | **Verified Working** |
| `geography_guide` | `geography` | `geography_chapter_01` | No | HTTP 200 Allowed | HTTP 200 Allowed | **Verified Working** |

---

## 6. Deterministic Subject Routing & Zero-Citation Boundary Enforcement

### 6.1 Architecture
The RAG pipeline executes a pre-retrieval deterministic check:
```python
domain = classify_query_domain(message)
if domain and subject_id:
    if domain != normalized_active_subject:
        return "cross_subject_refusal", [], message, flags
```

### 6.2 Evidence and Citations Rule
- For `cross_subject_refusal` or `general_knowledge`, `filter_supporting_sources` returns an empty array `[]`.
- No unrelated source passages or page citations are ever attached to out-of-subject answers.

### 6.3 Boundary Enforcement Test Results

| Test Query | Active Subject Context | Inferred Domain | Intent Route | Citations Attached | Behavior | Status |
| :--- | :--- | :--- | :--- | :---: | :--- | :---: |
| "State Pythagoras theorem and formula for right triangle" | `history` | `mathematics` | `cross_subject_refusal` | **0** | Polite refusal directing to Math tutor | **Verified Working** |
| "Explain the process of photosynthesis and chlorophyll in plants" | `history` | `science` | `cross_subject_refusal` | **0** | Polite refusal directing to Science tutor | **Verified Working** |
| "What are the rivers and climate of Brazil" | `history` | `geography` | `cross_subject_refusal` | **0** | Polite refusal directing to Geography tutor | **Verified Working** |
| "How did Chhatrapati Shivaji Maharaj build the Swaraj?" | `history` | `history` | `chapter_question` | **2** | Grounded answer citing History textbook | **Verified Working** |

---

## 7. Interactive Mathematical Diagram Generation

### 7.1 Security Architecture
- Strict allowlisted Pydantic schema: `MathVisualizationSchema` (type restricted to: `right_triangle`, `similar_triangles`, `circle`, `coordinate_plane`, `trig_triangle`, `mensuration`, `function_graph`).
- Zero code execution: No `eval()`, arbitrary JSX, raw SVG string injection, or unvalidated browser execution.
- High-fidelity React SVG rendering via `frontend/components/VisualLearning/MathDiagramRenderer.tsx`.

### 7.2 Supported Diagram Capabilities

| Diagram Type | Category | Parameters Validated | Visual Elements Rendered | Status |
| :--- | :--- | :--- | :--- | :---: |
| `right_triangle` | Geometry | Legs `a`, `b`, Hypotenuse `c`, vertices $A, B, C$, right angle vertex | Scaled polygon, right-angle corner symbol, dimension labels, formula badge ($a^2 + b^2 = c^2$) | **Verified Working** |
| `similar_triangles` | Geometry | Scale factor, vertices $ABC \sim DEF$ | Side-by-side proportional triangles, ratio badges ($\frac{AB}{DE} = \frac{BC}{EF}$) | **Verified Working** |
| `circle` | Geometry | Radius $r$, center $O$, tangent point $P$, external point $T$ | Circle outline, radius segment, tangent line, perpendicular right-angle mark | **Verified Working** |
| `coordinate_plane` | Coordinate | Axes ranges, points $[(x_1, y_1), (x_2, y_2)]$, distance line | Cartesian grid, labeled $X/Y$ axes, plotted points, distance formula badge | **Verified Working** |
| `trig_triangle` | Trigonometry | Angle $\theta$, opposite side, adjacent side, hypotenuse | Labeled triangle with highlighted angle arc and trigonometric ratio formulas | **Verified Working** |
| `mensuration` | 3D Solid | Solid type (`cylinder`, `cone`, `cuboid`, `sphere`), radius, height | 3D orthographic outline with dashed hidden curves, dimension indicators, volume formulas | **Verified Working** |
| `function_graph` | Graph | Slope $m$, intercept $c$, domain range | Grid axes, plotted line, equation label | **Verified Working** |

---

## 8. History UI Redesign & Citation Preview

### 8.1 Visual & Structural Enhancements
1. **Design System Harmony:**
   - Eliminated hardcoded medieval yellow/brown palette (`#FAF7F0`, `#2A2118`, `#D97706`).
   - Integrated semantic CSS tokens (`var(--bg-primary)`, `var(--bg-card)`, `var(--border)`, `var(--accent)`, `var(--text-primary)`).
2. **Textbook Evidence Preview Modal:**
   - Clicking any citation badge opens a dedicated modal displaying:
     - Textbook Title ("Maharashtra State Board Class 4 History - Shivachhatrapati")
     - Lesson Title and Physical PDF page / Book page
     - Verbatim verified passage text retrieved from ChromaDB
     - Close action button
3. **Preserved Educational Workflows:**
   - Complete 18-lesson curriculum roadmap modal with completion checkmarks.
   - Interactive suggested choice progression buttons.
   - Inline interactive knowledge challenges (quizzes) with instant option feedback.
   - Text-to-speech audio narration (`speechSynthesis`).
   - Custom question composer with return-to-lesson resumption.

---

## 9. Comprehensive Test & Build Results

### 9.1 Verification Suite (`scripts/verify_step2_complete.py`)
```
================================================================================
ALL STEP 2 VERIFICATION TESTS COMPLETED SUCCESSFULLY!
{
  'boundary_enforcement': 'PASSED',
  'catalog_integrity': 'PASSED',
  'history_persona_hierarchy': 'PASSED',
  'math_diagrams': 'PASSED',
  'persona_authorization': 'PASSED',
  'ssc_retrieval': 'PASSED',
  'vectorstore_integrity': 'PASSED (3018 total chunks)'
}
================================================================================
```

### 9.2 Frontend Production Build
```
▲ Next.js 16.4.1 (Turbopack)
✓ Compiled successfully in 4.9s
✓ Running TypeScript passed with 0 errors in 4.7s
✓ Static and Partial Prerender routes generated successfully (9/9)
Exit Code: 0
```

### 9.3 Browser Testing
- Successfully verified History story mode at `http://localhost:3000/subjects/history/story`.
- Successfully verified Mathematics chat interface with Pythagoras persona at `http://localhost:3000/chat/mathematics_chapter_02?subject=mathematics&persona=pythagoras`.
- Session recording saved at `C:\Users\spyte\.gemini\antigravity-ide\brain\2c0ce469-6bb2-4c41-b225-8e9b0bd2cb1c\verify_history_math_ui_1793091471029.webp`.

---

## 10. Status Inventory

| Component | Status | Evidence / Notes |
| :--- | :---: | :--- |
| Authoritative `subjects/` Directory | **Verified Working** | 8 subjects structured with source, chapters, metadata, personas, embeddings. |
| Geography Page Count Discrepancy | **Verified Working** | Reconciled as exactly 82 pages (9 chapters, pp. 12–79). |
| Hindi Table of Contents Discrepancy | **Verified Working** | Reconciled Lessons 20–22 and Grammar unit printed vs PDF page mapping. |
| 5 SSC Textbook Slicing | **Verified Working** | 77 chapter and content-unit PDFs generated losslessly with PyMuPDF. |
| Devanagari Text Extraction & Normalization | **Verified Working** | Unicode normalization applied for duplicate vowel signs and conjuncts. |
| ChromaDB Indexing of 5 SSC Textbooks | **Verified Working** | 2,161 new chunks indexed; 3,018 total chunks across all 9 collections. |
| History General Tutor (Rajmata Jijamata) | **Verified Working** | Created profile, SVG avatar, and integrated into curriculum and chapter chat. |
| Persona Authorization (HTTP 403) | **Verified Working** | Unauthorized persona activations rejected with HTTP 403 Forbidden. |
| Deterministic Subject Boundary Routing | **Verified Working** | Cross-subject requests declined with zero false citations. |
| Mathematics Inline SVG Diagrams | **Verified Working** | Allowlisted schemas implemented and verified in frontend. |
| History UI Redesign & Citation Preview | **Verified Working** | Modernized design system, citation preview modal, preserved quizzes and roadmap. |
| Frontend Turbopack Build | **Verified Working** | Next.js 16 compiled with 0 TypeScript errors. |

---

## 11. Outstanding Scope for Step 3

The following items are designated for **Step 3 (Fine-tuning, Polish, and Production Hardening)**:
1. **Interactive JSXGraph Embeddings:** Extend the existing static React SVG diagrams with interactive geometry dragging and live coordinate point manipulators using dynamic client-only import boundaries.
2. **Deep Educational Roleplay Persona Tuning:** Further refine local Ollama prompts to enhance first-person historical storytelling nuances across Hindi and Marathi Devanagari dialogues.
3. **Automated Cross-Browser Regression CI:** Script automated Playwright end-to-end tests across mobile and desktop viewport profiles.
4. **Final Step 3 Production Readiness Report.**
