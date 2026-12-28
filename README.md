# VidyaVerse — Textbook-Grounded Cinematic Learning & AI Tutoring Platform

![Next.js](https://img.shields.io/badge/Frontend-Next.js%2016.5%20%7C%20TypeScript-0b1324?logo=next.js&logoColor=f4bc66)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.12-111e30?logo=fastapi&logoColor=55d9ba)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-17263b?logoColor=f4bc66)
![ChromaDB](https://img.shields.io/badge/RAG-E5%20Multilingual%20%2B%20FTS5%20%2B%20ChromaDB-111e30?logoColor=55d9ba)
![Branch](https://img.shields.io/badge/Branch-production%20(Std%20IV%20Pilot)-f4bc66?labelColor=0b1324)

**VidyaVerse** is a chapter-first, textbook-grounded educational AI platform built as a **Standard IV Maharashtra State Board (Balbharati) prototype**. It transforms static school textbooks into an interactive dark-navy and gold learning library combining an illustrated, beat-synchronized **History story player**, **locked persona-driven AI tutoring**, an independent **Global AI assistant**, **hybrid multilingual RAG with page-level citations**, **server-authoritative assessments**, and a **Faculty review workspace**.

> **Honest Pilot Status:** Engineering, RAG v2 (`44/44`), generalized multimedia lessons (History `Ch 1–18`, Mathematics `Ch 1–2`, English `Ch 1–2`), and real-browser verification (`14/14` PASS) are verified locally on `http://127.0.0.1:3000` (frontend) and `http://127.0.0.1:8000` (backend). Media and classroom approval gates remain partially complete (`13/171` new native 16:9 History scene illustrations, `195/195` EN-IN narration tracks generated locally across History/Math/English, `0/195` Hindi audio tracks due to missing local `hi-IN` TTS voice, `0/18` approved YouTube IDs, `0/22` teacher editorial approvals). See [Current Limitations & Future Scope](#10-current-limitations-and-future-scope) for full details.

---

## 1. Project Overview

### The Problem
Most AI homework tools suffer from three core issues in K–12 classrooms:
- **Ungrounded answers & hallucinations:** General chatbots invent dates, family relationships, or out-of-syllabus explanations without pointing back to the actual textbook page.
- **Passive PDF walls:** Standard digital textbooks fail to engage young learners (ages 9–10), especially in narrative subjects like History.
- **Weak teacher oversight & safety:** Classroom deployments require role-based boundaries, active quiz locks, child-safe guardrails, and human review before releasing tests or third-party videos.

### The VidyaVerse Solution
VidyaVerse unifies five Standard IV subjects (**108 chapters total**: English 40, Marathi 23, Mathematics 14, EVS 1 13, History 18) under a single **FastAPI + Next.js + LangGraph** architecture:
- **Movie-first History experience:** 18 chapters authored into **171 scenes**, **171 English + 171 Unicode Devanagari Hindi narration scripts**, **513 measured millisecond caption cues**, and **180 textbook-grounded 4-option non-cloze MCQs**.
- **Strict hybrid RAG:** Every tutor answer runs over approved Balbharati textbook chunks using **multilingual E5 dense embeddings + SQLite FTS5 keyword search + Reciprocal Rank Fusion (RRF)** with exact `printed_page` / `physical_page` citations.
- **Safe, bounded AI interaction:** Child-safe input/output guardrails, explicit persona choice and thread locking, zero silent LLM fallbacks, and honest `QUOTA_EXHAUSTED` / missing-evidence handling.

---

## 2. Key Features

### Student Dashboard & Dynamic "Continue Learning"
Reflects the student's actual most-recently-visited subject and chapter via server-persisted `POST /api/reader/visit` and `/api/reader/catalog` (no hardcoded History fallback). Features all five Standard IV subject cards with accurate chapter counts, completion progress bars, and a smooth subject-aware sidebar illustration gradient fade.

![Student Dashboard with dynamic Continue Learning banner, smooth sidebar fade, and five Standard IV subject cards](docs/screenshots/student-dashboard.png)

### Subject Library & Chapter Directory
Provides a cohesive textbook library across all five Standard IV subjects (**108 chapters**). History chapters open directly into the illustrated story player; English, Marathi, Mathematics, and EVS 1 retain their authorized textbook PDF readers and dedicated subject-wide tutors.

![History Subject Library showing the cover art and 18 textbook chapters](docs/screenshots/subject-library.png)

### Cinematic History Story Player
Built around a single generation-token playback state machine (`loading → ready / autoplay_blocked → playing ↔ paused → advancing → story_finished; media_error → read_mode`) with **auto-advance enabled by default**, exact beat-synchronized English captions derived from `HTMLMediaElement.currentTime` and `timing_en.cues`, `0.75×–1.5×` pitch-preserved playback speed, seekbar, fullscreen, expandable EN/HI transcript drawer, horizontal-only thumbnail scrolling, and an honestly disabled `HI audio (pending)` option until genuine Hindi audio is available.

![History Chapter 1 illustrated story player with compact lower-left caption, Ask History button, auto-play enabled, and seekbar](docs/screenshots/history-story-player.png)

### Generalized Interactive Multimedia Learning (Mathematics & English Ch 1–2)
The same shared `<Reader />` multimedia player adapts seamlessly by subject and scene type without duplicating player logic. **Mathematics** renders deterministic interactive SVG/React diagrams (Place Value, Expanded Form, Number Line, Maharashtra Peak Altitudes bar comparison, Even/Odd & 1,089 trick, interactive **Angle Explorer** slider, 2D Shapes, 3D Euler Table `V + F − E = 2`, Prism vs Pyramid, Concentric Circles). **English** delivers original child-friendly Theme Cards, Vocabulary & Pronunciation cards, Rhyming Pairs, Grammar Banks, revealable Comprehension Checks, and Colour Mixing science. Marathi and EVS 1 remain intact as PDF readers.

![Mathematics Chapter 2 interactive Angle Explorer showing 125-degree obtuse angle with slider, presets, EN audio, and captions](docs/screenshots/math-interactive.png)

![English Chapter 1 Vocabulary and Pronunciation cards inside the shared multimedia player with EN audio and Ask English tutor button](docs/screenshots/english-multimedia.png)

![History Chapter 2 newly generated native 16:9 hand-painted storybook illustrations (scenes 1-7) inside the cinematic player](docs/screenshots/history-ch2-illustrated.png)

### Honest Partial-Content Fallback State
Chapters awaiting new native 16:9 illustrations clearly display a neutral **`ILLUSTRATION PENDING · READING MODE`** stage (and older `/learning/` pilot strips carry an explicit **`Legacy draft art`** pill). Missing artwork never blocks narration playback, transcript reading, or progress tracking, and is never counted toward new production art.

![History Chapter 18 Scene 15 showing honest Illustration Pending reading mode](docs/screenshots/chapter-pending-state.png)

### Persona-Based AI Tutor (`Ask History`)
Opens as a subject-wide History tutor across all 18 chapters (with launch chapter as contextual hint). **Zero silent default persona:** students must explicitly pick one of the four approved historical guides (`shivaji_maharaj`, `jijamata`, `shahaji_raje`, `tanaji_malusare`). The composer stays disabled until chosen, and once a thread begins the guide is locked for the full conversation. Switching personas requires starting a **New chat**.

![Ask History side panel showing explicit four-persona chooser with disabled composer prior to selection](docs/screenshots/persona-ai-tutor.png)

### Independent Global AI Assistant
Accessible from the top-right header on every student route (`subject_id="global"`, `persona_id="global_guide"`). Uses a neutral Standard IV voice with no historical persona picker, maintains its own isolated conversation history, applies high-contrast dark-theme Markdown (`rgb(243, 236, 217)` cream text on `rgb(27, 45, 67)` navy — `>11:1` contrast), and guarantees bounded 45-second abort/retry handling.

![Global AI neutral assistant rendering readable high-contrast off-white text on dark navy](docs/screenshots/global-ai-assistant.png)

### Chapter Assessment & Quiz Engine
Every History chapter includes **10 authored textbook-grounded, non-cloze 4-option MCQs** (**180 total**, balanced key distribution `A=43 / B=40 / C=44 / D=53`). Answer keys and explanations remain strictly server-side until submission. Active graded chapter tests trigger a server-enforced **HTTP 423 chat lock** across both Global AI and subject tutors.

![Student Tests and Work page showing demo Swaraj Foundations Quiz result card](docs/screenshots/chapter-assessment.png)

### Faculty Workspace & Chapter Test Review
Teachers manage classrooms, syllabus pacing, notes upload/approval/revocation, announcements, assessments, analytics CSV export, and optional YouTube chapter video mapping. The **History · Review chapter tests** panel displays exact per-chapter asset readiness (`6/6 new 16:9 · EN audio: 6/6 · HI audio: 0/6 (pending) · Quiz bank: 10 MCQs`), revision hashes, source pages, and server-side approve/revoke controls without ever auto-approving drafts.

![Faculty Workspace with readable dark-theme History chapter test review panel and honest asset counts](docs/screenshots/faculty-workspace.png)

### Responsive Mobile Experience
Verified at `390×844` with zero horizontal overflow (`scrollWidth = 390`, `innerWidth = 390`), clean mobile drawer navigation, readable below-stage caption layout, touch-friendly controls, and accessible slide-over tutor panels.

![Mobile 390x844 responsive view of History Chapter 1 with zero horizontal overflow](docs/screenshots/mobile-experience.png)

---

## 3. System Architecture

```mermaid
flowchart LR
    subgraph Client["Next.js 16.5 Frontend (127.0.0.1:3000)"]
        UI["Student & Faculty App Router UI\n(Dashboard, Library, Movie Player, Review)"]
        TUT["Tutor & Global AI Dock\n(Persona Lock + Dark RichMarkdown)"]
        API_PROXY["Same-Origin /api Proxy\n(proxyTimeout: 120s)"]
    end

    subgraph Backend["FastAPI Backend (127.0.0.1:8000)"]
        AUTH["Auth, Session, CSRF & RBAC\n(Argon2 + Quiz Lock 423)"]
        READER["Reader & Std IV Routers\n(/api/reader/*, /api/std4/*)"]
        ORCH["Canonical LangGraph Orchestrator\n(UnifiedOrchestrator)"]
        GUARD["Child-Safe Guardrails\n(Input + Output Safety)"]
        GW["ModelGateway\n(Groq openai/gpt-oss-120b)"]
    end

    subgraph Knowledge["Hybrid RAG & Storage"]
        E5["intfloat/multilingual-e5-small\n(Query/Passage Prefix)"]
        CHROMA["ChromaDB Cosine Store\n(data/std4_vectors)"]
        SQLITE["SQLite + FTS5\n(data/production.db)"]
        CONTENT["Canonical Story Package\n(content/history/ + backend/content/)"]
        AUDIO["Local Narration Assets\n(data/narration/*.en.wav + timing JSON)"]
    end

    UI --> API_PROXY
    TUT --> API_PROXY
    API_PROXY --> AUTH
    AUTH --> READER
    AUTH --> ORCH
    READER --> CONTENT
    READER --> AUDIO
    READER --> SQLITE
    ORCH --> GUARD
    ORCH --> E5
    E5 --> CHROMA
    ORCH --> SQLITE
    ORCH --> GW
    GW -->|"JSON / Verified Citations"| ORCH
    ORCH -->|"Persist Turn & Citations"| SQLITE
```

---

## 4. Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Next.js `16.5.1` (App Router, Turbopack), React, TypeScript, Tailwind CSS, Lucide Icons, custom `production.css` & `reader.css`, dependency-free `RichMarkdown` renderer |
| **Backend** | Python `3.12`, FastAPI, Uvicorn, Pydantic v2, Argon2 password hashing, session/CSRF middleware, strict RBAC & path-traversal guards |
| **AI / Orchestration** | LangGraph `StateGraph` (`UnifiedOrchestrator`), Groq API (`openai/gpt-oss-120b`, OpenAI-compatible gateway, zero silent fallback), deterministic `SymPy` math solver |
| **Retrieval / RAG** | `intfloat/multilingual-e5-small` embeddings, ChromaDB (`hnsw:space=cosine`), SQLite FTS5 keyword index, Reciprocal Rank Fusion (RRF), `ChapterEmbeddingCache`, cross-lingual EN/HI/MR term expansion |
| **Databases** | SQLite (`data/production.db`, migrations `001..005_reader`) with `chapter_learning_state`, `reader_events`, `reader_reviews`, `chapter_videos`, `textbook_chunks`, `conversations`, `messages` |
| **Media & Assets** | Hand-painted 16:9 WebP illustrations + `320×180` thumbnails (`Pillow`), Windows WinRT OneCore TTS (`Microsoft Heera en-IN`, `16 kHz` mono 16-bit PCM WAV + measured beat timing sidecars), `youtube-nocookie.com` click-to-load embeds (when approved) |
| **Verification** | Playwright (Chromium `1243`), `tsc --noEmit`, ESLint, `next build`, custom Python RAG probe & API smoke suites |

---

## 5. RAG Pipeline

1. **Authoritative Ingestion:** Balbharati Standard IV PDFs (`108` chapters across 5 subjects, **`1,099` Std IV chunks**; History = **`18` chapters / `243` unique chunks**, dual-hash verified with front-matter offset `10`: printed pp. `1–80` = PDF pp. `11–90`). Legacy duplicate `src_history_*` rows are strictly excluded via `substr(source_id, 1, 9) = 'src_std4_'`.
2. **Cross-Lingual Query Expansion:** Normalizes English, Devanagari Hindi, Marathi, and Romanized terms across all 18 History chapters (e.g., saints, forts, treaties, officers, *Adnya-patra*, environmental rules).
3. **Hybrid Retrieval & RRF Fusion:** Combines exact full-chapter cosine scoring (via `ChapterEmbeddingCache`) or subject-wide ChromaDB HNSW search with SQLite FTS5 BM25 keyword results. Relaxed `LIKE` retry applies EN/HI stopword filtering and strict `standard` scoping.
4. **Persona & Scope Authorization:** Enforces student ownership, classroom/grade boundaries, active quiz lock (`HTTP 423`), locked persona ID per conversation, and SQL verification of every returned `entity_fact["evidence_chunk_id"]` against approved `src_std4_` chunks.
5. **Safety & Citation Verification:** Input/output guardrails block instruction-override/secret-extraction attempts before invoking Groq. Citations preserve `printed_page` and `physical_page` mappings; failed or quota-limited calls return `error_code="QUOTA_EXHAUSTED"` with zero fabricated citations.

---

## 6. Project Structure

```text
ChatBot_POC/
├── backend/
│   ├── main.py                         # FastAPI app entry & router mounting
│   ├── config.py                       # Environment-driven configuration (Groq, RAG, DB)
│   ├── content/history.json            # Deterministic backward-compatible reader master
│   ├── database/migrations/            # SQLite schema migrations (incl. m005_reader.py)
│   ├── routers/                        # reader.py, standard4_router.py, auth_router.py, ...
│   └── services/
│       ├── orchestrator.py             # Canonical LangGraph tutoring pipeline
│       ├── models/gateway.py           # Groq ModelGateway (no silent fallback)
│       ├── knowledge/hybrid_retriever.py # E5 + FTS5 + RRF + std4 scope & entity guards
│       ├── safety/content_guardrail.py # Child-safe input/output safety checks
│       └── standard4/                  # reader.py, youtube_service.py, quiz_lock_service.py
├── content/history/
│   ├── manifest.json                   # 18 ch, 171 scenes, 180 MCQs, checksums
│   ├── character_bible.json            # 36 consistent historical character designs
│   ├── source_ledger.json              # Dual-hash PDF ledger & 80 page evidence entries
│   ├── chapters/history_chapter_01..18/# chapter, scene_YY, quiz, video, qa JSONs
│   └── prompts/                        # 171 private archived illustration prompts
├── docs/screenshots/                   # Curated README verification screenshots
├── frontend/
│   ├── app/                            # Next.js App Router pages, production.css, reader.css
│   ├── components/
│   │   ├── RichMarkdown.tsx            # Safe Markdown renderer (light & dark modes)
│   │   └── std4/                       # Learning.tsx, SlideDeckExperience.tsx, Tutor.tsx, TestReview.tsx
│   └── public/
│       ├── learning/                   # Subject covers & legacy pilot fallback art
│       └── lesson-assets/history/      # Native 16:9 Ch 01 WebPs + 320x180 thumbnails
├── reports/
│   ├── HISTORY_PART1/                  # Content inventory, PDF ledger, raw RAG & Groq baselines
│   └── HISTORY_PART2/                  # VERIFICATION.md, rag_probes_v2, groq_checks_v2, browser results
├── scripts/
│   ├── build_history_part1.py          # Deterministic canonical content builder (idempotent)
│   ├── build_history_source_ledger.py  # Dual-hash PDF comparison & ledger generator
│   ├── narrate_en_in_winrt.ps1         # Local WinRT Microsoft Heera EN-IN WAV synthesizer
│   ├── history_part1_data/             # Chapters 01-06, 07-12, 13-18 authored modules
│   ├── smoke_test_reader.py            # 20-check reader API & privacy smoke test
│   ├── run_history_rag_probes_v2.py    # 44-probe compound + adversarial RAG suite
│   ├── run_curated_groq_checks.py      # Quota-aware live Groq verification harness
│   └── verify_part2_browser.py         # Real Chromium Playwright E2E verifier
├── .env.example                        # Safe environment template (no secrets)
├── EXECUTION_STATE.md                  # Compact project checkpoint
└── README.md
```

---

## 7. Installation and Setup

### Prerequisites
- **Python 3.12** with virtual environment (`.venv`)
- **Node.js 20+** and `npm`
- **Windows** (for regenerating `en-IN` narration via built-in WinRT OneCore `Microsoft Heera`)
- A local **Groq API key** in `.env` (free tier supported; never commit `.env`)

### 1. Configure Environment
Copy `.env.example` to `.env` and populate your private local keys:

```env
LLM_PROVIDER=groq
GROQ_API_KEY=<your-groq-api-key>
GROQ_MODEL=openai/gpt-oss-120b
GROQ_BASE_URL=https://api.groq.com/openai/v1
EMBEDDING_MODEL_NAME=intfloat/multilingual-e5-small
ENABLE_LLM_FALLBACK=false
```

> **Note:** Private `.env`, `frontend/.env.local`, `data/production.db`, `data/std4_vectors/`, `data/narration/`, `data/raw_artwork/`, and `.vv-temp/` are intentionally excluded by `.gitignore`.

### 2. Regenerate Local English Narration Assets (Optional, ~51s on Windows)
All 171 English narration WAVs (`~122.7 MiB` uncompressed PCM, kept out of Git history to avoid repo bloat) can be regenerated deterministically from `content/history/`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\narrate_en_in_winrt.ps1
python scripts/build_history_part1.py
```

### 3. Start Backend & Frontend (Loopback)

```powershell
# Terminal 1 — FastAPI backend (127.0.0.1:8000)
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Next.js production frontend (127.0.0.1:3000)
cd frontend
npm install
npm run build
node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3000
```

Verify health: `http://127.0.0.1:8000/api/health` and open `http://127.0.0.1:3000`.

---

## 8. Demo Accounts

VidyaVerse runs in **prototype demo mode** with predefined synthetic accounts (loopback only; do **not** expose publicly without replacing authentication and rotating credentials):

| Portal | URL | Username | Password | Role |
| --- | --- | --- | --- | --- |
| **Student** | `http://127.0.0.1:3000/login?portal=student` | `student` | `Student@123` | `student` |
| **Faculty** | `http://127.0.0.1:3000/login?portal=faculty` | `faculty` | `Faculty@123` | `faculty` |

---

## 9. Testing and Verification

All tests were executed against the actual repository on `2026-12-28` (mutations isolated on disposable SQLite copies; raw Part 1 reports preserved intact):

| Suite / Check | Result | Status |
| --- | --- | --- |
| Content QA (`content/{history,mathematics,english}`) | `22` multimedia chapters (`18` History, `2` Math, `2` English), **`220/220` valid non-cloze MCQs**, `0` issues | **PASS** |
| EN-IN narration WAV validation (`data/narration/*.en.wav`) | **`195/195`** valid `16 kHz` mono PCM (`171` History + `12` Math + `12` English, `0` errors) | **PASS** |
| TypeScript & ESLint (`frontend/`) | `tsc --noEmit`: `0` errors · `eslint`: `0` errors, `0` warnings | **PASS** |
| Next.js production build | `19/19` static routes prerendered cleanly | **PASS** |
| Reader API & privacy smoke (`scripts/smoke_test_reader.py`) | **`20/20`** (auth, traversal guard, zero key/prompt leakage, WAV stream, grading) | **PASS** |
| Isolated-DB full chapter quiz workflow (`mathematics_chapter_01`) | **`13/13`** (locked pre-approval, fixture teacher review, HTTP `423` chat lock, autosave, `10/10` grading, DB persist, unlock; `production.db` untouched) | **PASS** |
| Strengthened RAG v2 (`rag_probes_v2.json`) | **`44/44`** (`36/36` compound EN+HI + `8/8` negative/adversarial, **`0` failed**) | **PASS** |
| `G09` citation recovery unit tests (`orchestrator.py`) | Recovered `EV_1 (p. 51)` when inline marker omitted; OOS `[]`; greeting `[]` | **PASS** |
| Spaced live Groq checks (`groq_checks_v2.json`, `openai/gpt-oss-120b`) | **`5` grounded PASS** (`G01, G02, G03, G07, G11`), `7` `BLOCKED_QUOTA` (`QUOTA_EXHAUSTED`), `0` transport FAIL | **PARTIAL / BLOCKED** |
| Chrome Playwright E2E (`reports/FINAL_EXPANSION/browser_verification.json`) | **`14/14` PASS**, **`0` console errors**, **`0` server 5xx** (fresh scenes, Ch 2 art, Ch 18 legacy pill, Math/English interactivity, Faculty contrast, mobile) | **PASS** |
| Mobile responsiveness (`390×844`) | Zero horizontal overflow on interactive Math Ch 2 & History Ch 1 | **PASS** |

---

## 10. Current Limitations and Future Scope

This repository represents a **local technical demo-ready pilot**, not yet a fully illustrated or teacher-approved classroom release:

1. **Scene Artwork (`13/171` new native 16:9):** Chapter 1 (`s01..s06`) and Chapter 2 (`s01..s07`, `1344×756` WebP + thumbs, `0` duplicates) are complete and committed. The remaining **`158/171`** scenes are blocked by upstream `gemini-nano-banana-3` quota exhaustion (`HTTP 429 RESOURCE_EXHAUSTED`, resets in ~27 min). All 171 structured prompts remain archived in `content/history/prompts/` for resumable generation.
2. **Hindi Narration Audio (`0/195` audio, `195/195` scripts ready):** Natural Unicode Devanagari scripts are complete across History (171), Math Ch 1–2 (12), and English Ch 1–2 (12), but no local `hi-IN` TTS voice is installed and `VAKYAM_API_KEY` is unset. English speech is never substituted for Hindi; the player honestly disables `HI audio (pending)`.
3. **Excluded Large Local Assets:** `data/narration/` (`195` EN-IN WAV files kept out of Git; Playwright's bundled `ffmpeg` lacks audio encoders), `data/production.db`, `data/std4_vectors/`, `data/raw_artwork/`, and `data/backups/` are excluded via `.gitignore` (`data/`). Use `scripts/narrate_en_in_winrt.ps1` (`-ContentRoot content\history|mathematics|english`) to regenerate EN narration locally.
4. **Teacher Approvals & YouTube Mapping:** `0/22` chapters approved in `reader_reviews` and `0/18` approved YouTube video IDs (`YOUTUBE_API_KEY` unset; `tracking_allowed=0` while `made_for_kids='unknown'`).
5. **Groq Free-Tier Quota:** Spaced burst checks passed `5/12` grounded calls (`G01, G02, G03, G07, G11`) while `7/12` hit `QUOTA_EXHAUSTED`. Re-run `scripts/run_curated_groq_checks.py` once TPM resets.
6. **Security:** Rotate any previously disclosed `.env` keys before external deployment.

---

*Built with care for authentic, safe, textbook-grounded Indian school learning.*
