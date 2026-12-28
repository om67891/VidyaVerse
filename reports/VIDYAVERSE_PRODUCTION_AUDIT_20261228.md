# VidyaVerse | Production implementation audit and AI handoff

**Snapshot 28 December 2026 • Windows workspace • Local pilot • Editorial review pending**

This document explains the current system from scratch. It covers the design decisions, implementation, interfaces, content provenance, evidence and work still open. It can be read independently. Running or modifying the software requires the actual working tree and its runtime dependencies. This document contains no private keys, session values, learner records or raw chat transcripts.

## 1. What the project does

VidyaVerse is an English-medium Maharashtra State Board Standard IV learning application. Students open a chapter, study the textbook, ask a tutor and do assessed work. History is the illustrated subject. The other four subjects use textbook pages and subject tutoring. Teachers work in a separate portal with classroom information, content uploads, assessment authoring, grading, feedback, announcements and a new History question review step.

The product changed from a more chat-centred prototype with legacy curricula and slide decks to a chapter-first experience. The student can study without generating an AI answer. The architecture retains FastAPI, Next.js, LangGraph, Groq, local retrieval, persona profiles and the faculty assessment services. No new standalone application was created.

| Dimension | Installed snapshot |
|---|---|
| Curriculum | Five subjects, 108 chapter PDFs, 1,099 Standard IV textbook chunks |
| Illustrated History | 18 lessons × 8 scenes, two optional checks per chapter |
| Media | 144 scene images, 144 small thumbnails, six subject/cover images, 144 local WAVs with timing metadata |
| Graded History | Ten deterministic questions per lesson, 180 candidates. Zero teacher-approved chapter tests in the normal database at audit time |
| AI | Groq model `openai/gpt-oss-120b` tested through the app, multilingual E5 embeddings, local tools and a LangGraph pipeline |
| Evidence | Chrome desktop and mobile samples, authenticated API checks, one full backend run with failures followed by passing targeted reruns, production build and lint |
| Release decision | Suitable for local evaluation. Human review, clean-machine validation, privacy, licensing and deployment controls remain open |

### Handoff boundaries

- Workspace was `C:\Users\spyte\Desktop\ChatBot_POC`. Branch `production` was prepared locally from `4th_standard_syllabus` at `c8209e8` (Features:Slide Added). HEAD remains at that base. There is no commit containing this pilot. Preserve prior branches, stash, local edits, databases and configuration.
- The implementation lives in tracked modifications **and untracked files**. A fresh clone or a patch made solely with `git diff` misses the untracked reader, master content, components, images and scripts. See the inventory below. No commit or push is authorized by this handoff.
- The latest production brief defines the student UX. The earlier deferral of live Groq work was superseded. Free-tier-only usage, minimal redundant calls, demo accounts, preservation of working services and no disclosure of credentials remain important. Technical history in this file is context. A future assistant should follow the owner's current instructions.
- The working tree is authoritative for code. `README.md` covers operating steps, `EXECUTION_STATE.md` is the short resume note and `reports/PRODUCTION_READINESS.md` records the acceptance pass. Older reports may describe different grades, registries or failing baselines.

## 2. Inputs and decisions

The production ZIP was extracted inside the workspace at `.vv-temp/VidyaVerse_Production_Handoff/`. The supplied implementation PDF, text companion, prior branch audit, History scene JSON, storyboard, four visual references and one sample illustration were reviewed. The reference package is local scratch and may be absent on another machine. The approved design references were A Dashboard, B History Subject, C Chapter Experience and D Subject Persona Chat. Their visual language was recreated with interactive components and separate artwork. The pages use the actual catalogue and progress APIs.

| Starting point | Implementation and reason |
|---|---|
| Legacy books, grade-specific demo data and older tests | Default student library uses Standard IV. Kept older records for compatibility. Scoped dashboard work, feedback and announcements to the student's grade after a Grade 10 notice appeared during verification. |
| Existing Standard IV importer | Reused official book definitions and extraction. Added per-chapter PDFs, edition checks and staged manifest replacement. Kept separate local DB and vectors to protect earlier data. |
| Earlier slide deck and fixed ten-slide assumptions | Added an eight-scene reader driven by the supplied master. Kept the existing attempt engine, adapting its eligibility checks to the actual scenes and review state. Ten refers to graded questions. |
| Chapter-oriented chat URLs | Redirected old student entry points to learning pages. Subject chat keeps its scope across chapters. A launch chapter supplies context and analytics attribution. Legacy API paths still exist. |
| Old student shell and chat-first screens | Built a responsive navy/gold learning shell, progress cards, chapter directory, illustrated player and docked or mobile tutor. Reused existing faculty tools and updated Standard IV controls. |
| Previous model and tool stack | Kept the gateway and hybrid retriever, introduced neutral global routing, refined subject context, prompt handling and output filtering. No extra local generative model was downloaded for this version. |
| Only one supplied illustration | Used the supplied scene 1 concept and generated draft illustrations from scene briefs. Narration was generated locally. These substitutions still need teacher and audio review. |

## 3. How a request travels

```text
Browser on 127.0.0.1:3000
  Next.js App Router + auth context + shared API client
  /api/* rewrite -> 127.0.0.1:8000 (FastAPI backend.main:app)
    auth / authorization -> SQLite sessions, enrolments and assignments
    reader -> private History JSON + source PDFs + WAV metadata + progress
    std4 -> quizzes, chapter status, videos and faculty analytics
    learning / faculty / assessments -> classroom work and released results
    v2 chat -> LangGraph -> local tools / retrieval / Groq -> validated blocks
      SQLite FTS5 + Chroma + local embeddings -> source evidence
      conversations, messages, citations and structured blocks -> SQLite
  /learning/*.webp -> Next.js static files
```

`frontend/next.config.ts` rewrites API requests to `BACKEND_INTERNAL_URL` or loopback port 8000. The proxy timeout is 120 seconds to accommodate initial model loading. Use one origin consistently for login and navigation. `frontend/lib/api.ts` manages browser API calls. FastAPI registers the feature routers in `backend/main.py` and applies migrations at startup. A single API worker is the tested setup. Multiple workers would require rechecking memory use, locks and local database behavior.

### Access model

Use the sign-in page and **Use Demo Account** for the student or faculty portal. The API authenticates the selected portal, creates the session and sets cookies. State-changing calls use the CSRF token, normally through the shared client. Protected endpoints use server-side role, ownership and classroom checks. Public registration was removed. Staff and historical user routes and older fixture accounts can still exist. Do not infer a hardened identity system from the two featured demo choices. The demo identities are shared and their activity persists.

## 4. Student and faculty journeys

| Route or surface | Behavior and source |
|---|---|
| `/`, `/login?portal=student`, `/login?portal=faculty` | Entry and demo sign-in. App layout, AuthContext and GlobalSidebar select the active shell. |
| `/student/dashboard` | Start or resume a History scene, inspect subject progress and next assigned work, open Global AI. The hero prioritizes History. |
| `/subjects`, `/subjects/{subjectId}` | Five cards, cover, numbered chapter list, status and subject tutor. |
| `/subjects/{subjectId}/chapters/{chapterId}` | History opens the reader. Other books expose chapter PDF study and subject chat. A valid example is `/subjects/history/chapters/history_chapter_01`. |
| `/student/tests`, `/student/assessments/{assessmentId}` | Filter assigned work, open an attempt and view the released result. |
| `/student/notes`, `/student/news` | Approved indexed teacher files and classroom announcements. |
| `/faculty` | Existing workspace, Standard IV progress panels and chapter test review. |
| `/faculty/upload`, `/faculty/assessments` | Material ingestion, bank questions, version publication, submissions, feedback, grading and release. |
| `/chat/[chapterId]`, `/chat/subject/[subjectId]`, `/subjects/history/story` | Compatibility entry points. Inspect their page files before changing route behavior. |

The primary UI files are `frontend/components/std4/Learning.tsx` (Frame and library), `SlideDeckExperience.tsx` (player), `Tutor.tsx` (chat), `TestReview.tsx` (teacher approval) and `FacultyStd4Panel.tsx` (analytics). Styling is split between `frontend/app/production.css`, `reader.css` and existing application styles. The desktop rail collapses and the tutor sits alongside the lesson. Mobile uses menu controls and a tutor sheet. The History cover uses a specific crop to keep the face visible. The references are design guides. The implemented typography, real titles, spacing and illustrations differ.

## 5. Content pipeline and state transitions

### From textbooks to searchable chapters

1. `backend/services/standard4/importer.py` uses the Standard IV book definitions to locate or download official Balbharati PDFs. The local manifest records source URLs, SHA-256 checksums, edition, book size, chapter boundaries and extraction metadata. The subject ledger below records the installed values.
2. The importer maps printed pages to one-based physical PDF pages, extracts text with PyMuPDF, saves chapter JSON under `data/textbooks/standard-4/extracted_chapters/` and writes split files under `chapters/`. English, Marathi and History have a 10-page offset here. Mathematics and EVS 1 have a 12-page offset. Use the manifest for chapter boundaries.
3. The importer populates curriculum, textbook, source and chunk records, FTS and the vector index. Existing indexed sources can be skipped. A different source checksum triggers an edition guard. Manifest replacement is staged when there are no recorded failures. This does not make the whole import a single atomic operation. Back up before changing editions or reindexing.
4. The primary subject catalogue comes from `catalog.py` and `standard4/catalog_std4.py`. Check physical files, approved source rows and index coverage independently. A chapter title alone cannot establish retrieval readiness. Legacy records remain. The Standard IV textbook retrieval filter uses the `src_std4_` source prefix.
5. Marathi has cache and fallback extraction paths. The current manifest marks zero chapters as OCR-used. That flag does not establish linguistic quality. Check actual Devanagari extraction and relevant citations on any new installation.

### From storyboard to player

The private source is `backend/content/history.json`. The handoff used IDs such as `history_chapter_01_s01`. Each chapter carries its objective, printed pages, ordered scenes and two optional checkpoints. A scene supplies narration, caption segments and a visual brief. Checkpoints contain answer keys in private storage. The lesson endpoint projects only student-facing fields. It returns the status, progress, revision, scenes, optional approved video and check options. It does not send the check keys.

- `backend/services/standard4/reader.py` validates grade, subject, chapter/scene ordering, identifiers, media-path patterns, joined narration and check choices. The master is cached. Restart the API after a content edit. A chapter revision is the first 16 hex characters of SHA-256 over its sorted JSON serialization. Changing chapter content changes the scope of events and approvals. Replacing only the binary media does not change that revision.
- Actual image URLs use `/learning/{sceneId}.webp` and `/learning/{sceneId}-thumb.webp`. These map to `frontend/public/learning/`. Generated chapter sheets were divided into eight scenes and encoded as WebP. The first scene used the supplied concept. The other 143 are generated previews. Six additional images support the library and cover. Retain the final WebP files. The validation script cannot recreate artwork from the briefs.
- `scripts/narrate.ps1` uses Windows System.Speech and Microsoft Zira Desktop at rate −2. It speaks each caption segment to a local WAV, derives cumulative millisecond marks and writes a matching JSON sidecar in `data/narration/`. Existing complete pairs are skipped. For changed narration, archive the old pair first. The master’s nominal audio path is not the served WAV path.
- Runtime validation compares the exact transcript, increasing timing marks, caption count and measured WAV duration within 150 ms of the last mark. Invalid narration falls back to reading. `scripts/validate_learning_assets.py` checks book hashes, split page streams, image decoding and duplicate hashes, narration and quiz consistency. A non-dry run writes `data/production-review.json` with provenance and candidate pages based on token overlap. Suggested evidence is not historical verification. The source option refuses a different existing master.
- The reader uses actual media time and the audio end event. It supports play/pause, replay, speed, caption visibility, fullscreen, thumbnails, previous/next, transcript, optional checks and manual understanding. Opening the tutor pauses audio. Autoplay follows real audio completion and pauses for a check where applicable. Missing assets should preserve text study.

### Progress and chapter tests

`GET /api/reader/catalog` combines the five books with chapter progress. Fetch a lesson first, then send its current revision with the scene. Example progress payload for `POST /api/reader/lesson/history_chapter_01/progress` follows. Replace the illustrative revision and event ID with actual values.

```json
{"scene":"history_chapter_01_s01","version":"revision-from-lesson","done":false,"event":"unique-client-event-id"}
```

A visit alone leaves the scene incomplete. Finishing audio or selecting Mark understood sends a separate completion event. The client queues writes. SQLite deduplicates by student, chapter and event. The service computes the last scene by event order and retains a scene's maximum completion flag per revision. A stale revision or invalid scene returns 409. The summary records up to 90% from scenes, so one of eight is 11.25%. A completed graded chapter attempt records 100% and stores its score separately. Completion does not imply a perfect score. Existing completed summaries can survive a revision change, so inspect both the event history and summary after content revisions.

Checkpoints are optional. Their feedback is evaluated server-side using the question and option IDs. For graded History tests, the reader deterministically selects long words from narration sentences, blanks one word, selects distractors from chapter vocabulary and shuffles using the chapter revision. The teacher sees ten cloze questions, keys and explanations before approving or revoking a version. This tests recall and may produce weak distractors. It requires editorial judgment before publication.

Approval is recorded by chapter and version in `reader_reviews`. It is shared at that scope, without a classroom key. Approval or revocation updates the summary unlock flag immediately. All scenes understood **and** a reviewed version are required for a new test. No chapter reviews were transferred from the test DB. The attempt engine snapshots questions, supports resuming, checks all ten responses and grades server-side. Duplicate submission is idempotent. The active graded chapter lock blocks both AI chat scopes with HTTP 423. Verify lock behavior separately for other assessment types.

### Classroom assessments and video

Faculty can create questions, publish an assessment version to an assigned classroom, inspect submissions, record feedback, grade and release results. Students open assigned work under Tests & Work. The dashboard returns the final score only for released attempts. This flow is separate from the automatic History chapter test. The material reader filters for enrolled students and active classes, indexed and approved Standard IV resources, and confines downloads to the configured uploads directory.

The optional chapter video passes through `youtube_service.py`. The reader requires playback permission, approval and a valid video ID. Tracking has extra verification, region, embedding and child-designation conditions. Video is not required for completion. The review and fallback paths were exercised. No external video was certified as ready for classroom use.

## 6. AI, retrieval and persona behavior

The new tutor sends `POST /api/v2/chat` with the authenticated session, CSRF header, question, language, persona, scope and a unique client message ID. A continuing turn includes its existing conversation ID. Example first subject turn follows.

```json
{
  "text": "Which saints helped people learn in Maharashtra?",
  "language": "en",
  "persona_id": "jijamata",
  "client_message_id": "a2af7817-bc35-4813-a98f-58b6f908a804",
  "scope": {
    "subject_id": "history",
    "standard": 4,
    "scope_type": "subject",
    "launch_chapter_id": "history_chapter_01"
  }
}
```

Global AI uses subject ID `global` and persona `global_guide` with no launch chapter. Both user-facing experiences use the subject conversation API. The global namespace is separate. Keyword rules suggest a subject for retrieval including math, history, English, Marathi and EVS terms. Ambiguous questions may route poorly. A general answer is not automatically textbook-grounded. Subject chat can retrieve across the whole book. The UI chooses a guide at the start, locks it for a thread, offers new chat, earlier conversations, language selection, stop, restored input for retry, suggestions and citations. Existing chapter-scoped API support remains for compatibility.

**Registry.** History picker order is `shivaji_maharaj`, `jijamata`, `shahaji_raje`, `tanaji_malusare`. Baji Prabhu remains available in the registry. The History service default can be Jijamata even where the picker initially selects Shivaji. Other default IDs are `english_tutor`, `marathi_tutor`, `maths_guide` and `evs1_guide`. See `backend/services/persona_manager.py` for aliases and permissions. Old Pythagoras or Aryabhata expectations do not describe the current mathematics guide.

### The real LangGraph execution path

`backend/services/orchestrator.py` builds a sequential StateGraph. Routing and branching occur inside the six steps. These are functions in one backend process.

| Step | Responsibility |
|---|---|
| authorize | Check actor, active quiz, scope, conversation ownership, chapter/subject relationship and persona permissions. |
| route | Determine intent, language and tool plan. Apply deterministic input safety checks before retrieval and generation. |
| gather | Resolve authorized context, attachments where available, math tools, visual specifications and textbook or classroom evidence. |
| respond | Build the layered prompt and choose a deterministic response, a model answer or an explicit fallback. |
| validate | Apply answer and safety checks, role and citation rules, plus targeted History corrections. Remove unsupported grounding claims. |
| persist | Store conversation, messages, structured blocks, citations and attribution, then return the response contract. |

Hybrid retrieval in `backend/services/knowledge/hybrid_retriever.py` combines FTS5 and cosine Chroma search with multilingual E5 embeddings. Chapter-specific paths can use the chapter embedding cache. Reciprocal rank fusion uses k=60 plus similarity and term-overlap bonuses. The gather step requests up to 40 candidates for exact chapters, six for History subject search and five for other subject searches. These are retrieval limits, not a promise of that many verified citations. Approved uploaded resources have their own access filters. The Chroma textbook collection is `vidyaverse_v2_cosine`. Index and query embeddings must stay compatible.

The model gateway is `backend/services/models/gateway.py`. Response handling checks for internal markers and reasoning text. The orchestrator has explicit History relationship corrections, including the sons of Jijamata or Shahaji and the Soyarabai-as-mother misconception. Some answers therefore reflect code-level rules as well as retrieved evidence and model generation. Do not use these examples alone to measure general historical accuracy. Test unseen paraphrases and questions where the evidence is insufficient. The UI consumes response blocks, citations and actions. The older `/api/chat` wrapper in `rag.py` delegates to the orchestrator and uses the actor's grade.

## 7. Storage and configuration

| Location | Contents and handling |
|---|---|
| Root `.env` | Private backend settings. Use `.env.example` as a template. Never copy the developer's credential into a handoff, Git, screenshots or browser code. Rotate the key previously shared in conversation. |
| `data/production.db` | Working SQLite copy. Contains student activity and sessions. Treat as private. |
| `data/std4_vectors/` | Local vector data. Keep paired with the correct DB, model and source set. Older vector paths may still exist in compatibility code. |
| `data/textbooks/standard-4/` | Full PDFs, split chapters, extracted JSON, manifest and any OCR cache. Verify rights before distributing. |
| `data/narration/`, `data/production-review.json` | Locally generated audio pairs and the private editorial queue. These are ignored local outputs. |
| `data/uploads/`, `data/media/` | Uploaded content and media outputs. Do not distribute private records. |
| `.vv-temp/` | Local handoff extraction, before.db backup, test.db, logs, raw diagnostic data and generation scratch. Do not publish or treat as the normal runtime database. |
| `backend/content/history.json` | Server-side chapter source with prompts and checkpoint keys. Keep outside the browser public tree. |
| `frontend/public/learning/` | Public WebP files needed by the player and cards. Include these in any authorized source handoff. |
| `reports/production/` | Real browser evidence from the pilot and disposable test run. Review before sharing externally. |

Migration runner `backend/database/migrations/runner.py` has versions 1–5 applied in the working database. The chain covers product foundation, demo seed, Standard IV syllabus, user gender and the new reader. The first four existed before this reader work. The reader migration adds `reader_events(student,chapter,version,event,scene,done)` keyed by student, chapter and event, and `reader_reviews(chapter,version,teacher,reviewed_at)` keyed by chapter and version. Never use a downgrade as a backup procedure.

| Concern | Main SQLite tables |
|---|---|
| Accounts and classrooms | users, auth_sessions, schools, classrooms, classroom_enrollments, faculty_assignments |
| Curriculum and retrieval | subjects, textbooks, chapters, source_documents, textbook_chunks, page_maps, uploaded_resources |
| Chat and evidence | conversations, messages, attachments, response_blocks, message_citations, action_events |
| Lesson and quiz | reader_events, reader_reviews, chapter_learning_state, chapter_quiz_attempts, lesson_progress |
| Earlier slide features and video | chapter_decks, chapter_slide_progress, chapter_slide_events, chapter_quizzes, chapter_videos, chapter_video_watch, chapter_video_events |
| Graded classroom work | question_bank_items, assessments, assessment_versions, assessment_questions, assessment_attempts, assessment_answers, grade_overrides |
| Communications and operations | teacher_feedback, announcements, audit_logs, provider_usage_logs, rate_limit_buckets, schema_migrations |

Key environment names include `LLM_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_TIMEOUT`, `GROQ_DAILY_TOKEN_BUDGET`, `GROQ_DEMO_RESERVE_PCT`, `EMBEDDING_MODEL_NAME`, `ENABLE_DEMO_ACCOUNTS` and `OFFLINE_STRICT_MODE`. Use the owner's own free-tier Groq account. Model availability can change. `YOUTUBE_API_KEY` and `VAKYAM_*` are optional settings. The actual chapter narration uses local WAVs. Do not silently send student names, grades, private transcripts or files to external providers. Review the full provider payload before real classroom use.

## 8. Start, rebuild, test and recover

### Start an already prepared workspace

Tested on Windows with Python 3.12.1 and Node 22.12.0. In PowerShell at the repository root, check the branch, changes and listeners first. If both services already respond, reuse them. Do not kill unrelated processes.

```powershell
git status -sb
git branch --show-current
Get-NetTCPConnection -LocalPort 3000,8000 -State Listen -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell terminal at the root, use the existing build.

```powershell
Set-Location frontend
npm start -- -H 127.0.0.1 -p 3000
```

Open http://127.0.0.1:3000/login?portal=student or http://127.0.0.1:3000/login?portal=faculty and use the demo button. Check http://127.0.0.1:8000/api/health and http://127.0.0.1:8000/openapi.json. Stop terminal-owned services with Ctrl+C. For background servers, identify the listener PID and verify its command line and workspace before stopping that specific process. During frontend development use `npm run dev` from frontend with the production frontend stopped.

### Prepare a clean local copy

These commands are the documented setup path. A clean machine has not been certified. Obtain the full working source first, including untracked application files. Do not run a new import over a valuable installation. Use a dedicated working copy or backed-up configuration. Inspect requirements and install dependencies only where missing.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm ci --prefix frontend
.\.venv\Scripts\python.exe -m backend.services.standard4.importer
.\scripts\narrate.ps1
.\.venv\Scripts\python.exe scripts\validate_learning_assets.py --dry-run
.\.venv\Scripts\python.exe scripts\validate_learning_assets.py
npm run build --prefix frontend
```

Configure the private environment locally. First-time ingestion needs access to the permitted source books and multilingual embedding model or their caches. Inspect importer failures before continuing. Avoid force flags and legacy seed options on the existing installation. Windows PowerShell needs System.Speech and the named voice. A clean install may require a different reviewed narration workflow. Do not approve questions as a setup shortcut.

### Verification commands

```powershell
.\.venv\Scripts\python.exe scripts\phase1_test.py test_std4_syllabus.Standard4SyllabusEndToEndTest.test_04_slide_progress_unlock_and_video_tracking_rules
.\.venv\Scripts\python.exe scripts\phase1_test.py
npm run lint --prefix frontend
npm run build --prefix frontend
git diff --check
```

The test runner disables Groq, uses offline model settings and copies the database and vector directory to a temporary location. It redirects upload and media paths. Some tests also write reports in the working tree. Review Git status afterwards. The prepared local DB and vector store are prerequisites. Do not treat old browser scripts as fully current. The production Chrome checks used Playwright and adapted earlier steps for the new routes. A permanent complete browser regression suite is still desirable.

### Backup and recovery

Stop application writers first. Preserve the root environment privately and take a consistent backup of the database, any WAL state, vector store, book directory, media, narration and uploads. Keep the matching source revision and generated public art. For a live database use SQLite's backup API rather than copying only the main file while writes are active. Restore into a separate location, verify checksums, run the validator and test login, retrieval, lesson resume and released grades before switching. The scratch before.db predates this reader session and is not a complete current backup.

## 9. Evidence and limitations

Results below distinguish implementation-session evidence from the later read-only audit. The audit checked repository state, the installed manifest and SQLite metadata, local test summaries, public asset counts and the running API schema. It did not run another full suite, generate new model answers or approve content.

| Verification | Observed result |
|---|---|
| Backend regression | 49 tests in 43.185 seconds. Initial run reported nine failures and two errors, one in teardown. Targeted reruns below. No fresh all-green full run is claimed. |
| Frontend | ESLint exit 0. Next production build exit 0 with TypeScript. |
| Installed content | Validator exit 0. All 108 split PDFs matched source page streams, 144 distinct images and 144 timed tracks, zero missing required scene assets. |
| Runtime | 108 frontend chapter URLs returned 200. All 108 authenticated PDF requests returned PDF signatures. All 18 lesson responses held eight scenes with no checkpoint key field. All 294 public WebP requests returned 200. These are HTTP checks, not visual inspection of every chapter. |
| Chrome | Demo portals, sign-out, global chat, tutor panel, dashboard, chapter directory, mobile layouts and student/faculty work. Sampled 1440×900 and 390×844 with no measured horizontal overflow on checked pages. |
| Player | Scenes 1, 4 and 8 in chapters 1, 9 and 16. Playback at 1.25×, replay, previous, fullscreen, captions, tutor pause, optional skip and advance on real audio end. Seeking was used to exercise endings. Reload retained two visited scenes and one understood. |
| Permissions and tests | Unauthenticated catalogue 401, student faculty-review request 403, post-logout request 401. Active graded chapter attempt blocked both chat scopes with 423. Duplicate submit returned existing result. Approval and revocation update unlock status. |
| Assessment workflow | Teacher authored and published a practice question. Student submitted, teacher graded with feedback, released result and student saw 2/2. Disposable DB only. |
| Live AI | Authenticated discovery and 15 Groq answers spanning History, English, math, Marathi, EVS and global questions. First History call 14.25 seconds. Later Groq calls 0.86–1.41 seconds. Local 7 × 8 returned 56 in 0.16 seconds. |
| Retrieval and facts | A chapter 1 question about saints retrieved chapter 2. Tested Shivaji's parents, Jijamata's sons and grandson, Soyarabai, dates, comparisons and avoiding invented personal experiences. Spot checks do not certify unseen questions. Marathi grammar needs review. |
| Local load | 16 simultaneous lesson reads, median about 188 ms, nearest-rank p95 313 ms. Sample working sets around 180 MiB API and 74 MiB Next.js, excluding peak model loading. No production capacity claim. |

### Regression corrections and interpretation

The first selective rerun included eleven checks, of which eight passed, two failed and one errored. The remaining three passed after corrections. Two scope tests passed after the old announcement fix. One reader test passed after approval and revocation handling changed. These runs overlap. Do not add them together as distinct coverage or claim a clean 49/49 run.

| Problem | Correction |
|---|---|
| Old persona, grade and subject-count assumptions | Updated fixtures for the five-subject registry and current guides, checked alias uniqueness, valid math guide use and wrong-subject rejection. |
| Legacy chat returned 500 | Updated the legacy request wrapper to use the actor's grade and recognize current subject IDs. Retested persistence. |
| Retrieval error mock missed cached chapter path | Simulated embedding failure at the actual retrieval dependency and checked explicit degraded behavior. |
| Dashboard work and feedback | Selected the enrolled user's grade rather than a single hardcoded grade. Strengthened seed checks for visible Swaraj work and excluded Grade 10 items. |
| Material upload fixture | Updated grade and classroom to match installed Standard IV resources. |
| Test teardown and review state | Removed test-only reader events before test users, checked immediate unlock, revoke and reapproval. |

The changed tests are listed below. Their passing results validate the updated Standard IV contract. Legacy subject or persona compatibility beyond those tests needs separate evaluation.

## 10. Open issues, troubleshooting and next work

| Symptom or risk | First checks and action |
|---|---|
| A new machine shows missing screens | Confirm that untracked source files and the complete public art directory were supplied. Verify the branch and build. Restart Next after installing new public files. |
| Login works but API calls fail | Verify both ports, the rewrite target, portal, CSRF token and cookies. A 401 means the session may be absent or expired. A 403 may indicate the wrong role, scope or classroom. |
| Empty library or PDF missing | Compare the configured manifest, subject key, split path, DB records and original PDF checksums. Preserve the previous data if the edition differs. |
| Tutor gives weak evidence | Inspect scope and launch chapter, approved chunks, E5 cache, vector and SQLite consistency, retrieval error flags and citation pages. Distinguish model failure from no relevant evidence. |
| Narration missing or incorrect | Check the WAV and sidecar pair, voice installation, transcript, duration and API audio response. Archive stale pairs before regeneration. |
| Test locked | Check the exact chapter revision, all eight understood flags, review state and active attempt. Resume an existing graded attempt instead of clearing its server lock. |
| Old grade visible | Check users.standard, classroom enrolment, active classroom, assessment standard and the dashboard queries in progress_service.py. Keep historical data intact. |
| New test has weak questions | Review each explanation and distractor before approving. A human-authored bank is preferable for high-stakes learning outcomes. Approval is version-wide. |
| Answers or content appear stale after editing | Compare JSON revisions and the active API process. Rebuild changed frontend code, restart the reader backend and test a fresh session on isolated data. |

**Recommended release order**

1. Secure credentials, keep loopback access and verify a clean restore. Obtain the complete working copy. Do not overwrite the original database or distribute raw backups.
2. Review each History claim against the book, especially the last lesson's printed 70–77 range versus the installed split ending at 80. Check names, dates, geography, costumes, image resolution, reading level, pronunciation and captions. Candidate page overlap alone is insufficient. The current voice is American synthetic English. The requested neutral Indian-English quality remains open.
3. Review all 180 cloze questions and 36 checks. Keep lesson approval separate from test approval. Verify progress migration after a revised lesson and correct version-specific invalidation. Confirm role boundaries in a multi-classroom deployment.
4. Test fresh-machine import, Marathi extraction, unavailable network, quota errors, missing assets, interruption during a quiz, cross-session chat history, keyboard navigation, contrast and slow devices. Exercise bulk question import, editing, material approval/revocation, announcements and external video behavior in the browser. Run a final full isolated suite after future fixes.
5. Obtain permission for the intended content distribution, privacy and child-safety review, approved video selections, a real access-control design and deployment safeguards before internet exposure. The current owner requested demo accounts. Do not switch authentication, incur charges, publish content, commit or push without authorization.

### How to resume efficiently

Read the current owner request, this audit and the compact tracker. Run `git status -sb`, inspect the relevant rows of the file map and confirm the live API schema if needed. Reproduce one issue on a disposable database. Change the smallest responsible layer and rerun affected tests. Update the tracker with results and unresolved concerns. Avoid reimporting all books, generating all art, calling the live model repeatedly or resetting Git just to understand the system.

## Appendix A. Installed curriculum and source fingerprints

The following ledger was generated from the installed manifest and the active SQLite copy. The chapter tables use inclusive one-based page numbers. Printed pages are the textbook's own numbering. PDF pages count front matter. The hashes identify the source edition used by this workspace.

History master SHA-256 is `28111fe95ffafa1465b273d6aed18c6d129260ff4251a52c0f8c43560ce27ce9`.

The installed master matches the supplied JSON by parsed value.

| Book key | Edition | Chapters | PDF pages | Chunks | Official PDF |
| --- | --- | --- | --- | --- | --- |
| english | Balbharati 2026 (First Edition) | 40 | 108 | 204 | [Source](https://ebooks.ebalbharati.in/pdfs/403060001.pdf) |
| marathi | Balbharati 2026 (द्वितीय भाषा) | 23 | 92 | 138 | [Source](https://ebooks.ebalbharati.in/pdfs/403000866.pdf) |
| mathematics | Balbharati 2026 | 14 | 140 | 235 | [Source](https://ebooks.ebalbharati.in/pdfs/403060004.pdf) |
| evs1 | Balbharati 2026 | 13 | 164 | 279 | [Source](https://ebooks.ebalbharati.in/pdfs/403000868.pdf) |
| history | Balbharati Shivachhatrapati | 18 | 92 | 243 | [Source](https://ebooks.ebalbharati.in/pdfs/403000869.pdf) |

### English

Source SHA-256 `9b9647bd4b90edbc9d20a25c36907e90a6e567cac9f8625d11b44e57de20645b`

| Chapter ID | Title | Printed | PDF |
| --- | --- | --- | --- |
| `english_chapter_01` | 1.1 Rainbow after Rain | 1–2 | 11–12 |
| `english_chapter_02` | 1.2 Babbling Art | 3–4 | 13–14 |
| `english_chapter_03` | 1.3 Gaju, the Buffalo | 5–7 | 15–17 |
| `english_chapter_04` | 1.4 A Little Raindrop's Story | 8–10 | 18–20 |
| `english_chapter_05` | 1.5 Be a Chef (Part-1) | 11 | 21 |
| `english_chapter_06` | 1.6 The Butterfly | 12–13 | 22–23 |
| `english_chapter_07` | 1.7 The Hungry Dustbin | 14–15 | 24–25 |
| `english_chapter_08` | 1.8 Welcome Speech | 16–17 | 26–27 |
| `english_chapter_09` | 1.9 What's in the Pot? | 18–19 | 28–29 |
| `english_chapter_10` | 1.10 Riddles | 20 | 30 |
| `english_chapter_11` | 2.1 The Sun | 21–22 | 31–32 |
| `english_chapter_12` | 2.2 Siya and Mini | 23–24 | 33–34 |
| `english_chapter_13` | 2.3 An Interview of a Farmer | 25–27 | 35–37 |
| `english_chapter_14` | 2.4 Thank You, Bull! | 28–29 | 38–39 |
| `english_chapter_15` | 2.5 Shekaru - Indian Giant Squirrel | 30–31 | 40–41 |
| `english_chapter_16` | 2.6 My Shadow | 32–33 | 42–43 |
| `english_chapter_17` | 2.7 A Visit to the Rainbow Crayon Factory | 34–37 | 44–47 |
| `english_chapter_18` | 2.8 Chess Master - Divya Deshmukh | 38–39 | 48–49 |
| `english_chapter_19` | 2.9 A Letter to My Friend | 40 | 50 |
| `english_chapter_20` | 2.10 A Glass of Milk | 41–43 | 51–53 |
| `english_chapter_21` | 3.1 I use my Brain | 44–45 | 54–55 |
| `english_chapter_22` | 3.2 Be a Chef (Part-2) | 46–47 | 56–57 |
| `english_chapter_23` | 3.3 Family Trip | 48–50 | 58–60 |
| `english_chapter_24` | 3.4 Holiday …. Oh! No, No | 51–53 | 61–63 |
| `english_chapter_25` | 3.5 The Smart Helpers | 54–56 | 64–66 |
| `english_chapter_26` | 3.6 Grandmother | 57–58 | 67–68 |
| `english_chapter_27` | 3.7 Two Doctors | 59–61 | 69–71 |
| `english_chapter_28` | 3.8 My Dream | 62 | 72 |
| `english_chapter_29` | 3.9 The Story of a Letter | 63–65 | 73–75 |
| `english_chapter_30` | 3.10 Ahilyabai Holkar : A Great Woman Leader | 66–67 | 76–77 |
| `english_chapter_31` | 4.1 She can do, He can do | 68–70 | 78–80 |
| `english_chapter_32` | 4.2 A Scientist with a Curious Mind | 71–73 | 81–83 |
| `english_chapter_33` | 4.3 Sound Knowledge | 74–76 | 84–86 |
| `english_chapter_34` | 4.4 Be a Writer | 77 | 87 |
| `english_chapter_35` | 4.5 The Fruits of Hard Labour | 78 | 88 |
| `english_chapter_36` | 4.6 Garden Walk | 79–80 | 89–90 |
| `english_chapter_37` | 4.7 Football - My Journey on the Field | 81–82 | 91–92 |
| `english_chapter_38` | 4.8 Lohagad - The Pride of Sahyadri | 83–85 | 93–95 |
| `english_chapter_39` | 4.9 Why the Sea is Salty? | 86–92 | 96–102 |
| `english_chapter_40` | 4.10 Chimiaaya's Baskets | 93–96 | 103–106 |

### Marathi

Source SHA-256 `de36170db513f63c3577cee66ae1a1c9955fd82ab4ea54830c913136f15caecb`

| Chapter ID | Title | Printed | PDF |
| --- | --- | --- | --- |
| `marathi_chapter_01` | प्रकाशातले तारे तुम्ही (कविता व माझे गाव) | 1–3 | 11–13 |
| `marathi_chapter_02` | लोभी कुत्रा (चित्रकथा) | 4 | 14 |
| `marathi_chapter_03` | पावसा, पावसा ये! ये! (कविता) | 5–7 | 15–17 |
| `marathi_chapter_04` | पक्की मैत्री | 8–12 | 18–22 |
| `marathi_chapter_05` | माझा रुमाल | 13–14 | 23–24 |
| `marathi_chapter_06` | मुंगीताई (कविता व कोठे काय?) | 15–18 | 25–28 |
| `marathi_chapter_07` | जाऊ फुलांच्या जगात (कविता) | 19–21 | 29–31 |
| `marathi_chapter_08` | मेट्रो प्रवास | 22–23 | 32–33 |
| `marathi_chapter_09` | मायेची पाखर | 24–26 | 34–36 |
| `marathi_chapter_10` | झुईं झुईं झोका (कविता) | 27–31 | 37–41 |
| `marathi_chapter_11` | ऐकावे कोणाचे? | 32–35 | 42–45 |
| `marathi_chapter_12` | आमचा शब्दकोश (व आपले सण-उत्सव) | 36–40 | 46–50 |
| `marathi_chapter_13` | मी पणती (कविता) | 41–43 | 51–53 |
| `marathi_chapter_14` | चतुर बिरबल (व अशी ही मुले) | 44–50 | 54–60 |
| `marathi_chapter_15` | सुंदर जग (कविता) | 51–52 | 61–62 |
| `marathi_chapter_16` | ताडोबाची सहल | 53–55 | 63–65 |
| `marathi_chapter_17` | गार्गीची सुट्टी (व आपले व्यवसाय) | 56–61 | 66–71 |
| `marathi_chapter_18` | हुरडा मेजवानी (कविता) | 62–65 | 72–75 |
| `marathi_chapter_19` | आमचे ग्रंथालय | 66–68 | 76–78 |
| `marathi_chapter_20` | दिनविशेष | 69–70 | 79–80 |
| `marathi_chapter_21` | जिंकू आम्ही लढाई (कविता) | 71–75 | 81–85 |
| `marathi_chapter_22` | धाडसी चिमणी | 76–78 | 86–88 |
| `marathi_chapter_23` | कचरा टाळा. | 79–80 | 89–90 |

### Mathematics

Source SHA-256 `95a9a11845c96aabb1b927733e89a369b15c354c8ca6f2beb1d0c3cc82ae30eb`

| Chapter ID | Title | Printed | PDF |
| --- | --- | --- | --- |
| `mathematics_chapter_01` | Playing with Numbers | 1–17 | 13–29 |
| `mathematics_chapter_02` | Fun with Shapes | 18–26 | 30–38 |
| `mathematics_chapter_03` | Addition and Subtraction | 27–36 | 39–48 |
| `mathematics_chapter_04` | Fractions | 37–42 | 49–54 |
| `mathematics_chapter_05` | Length and Weight | 43–56 | 55–68 |
| `mathematics_chapter_06` | Data Handling | 57–61 | 69–73 |
| `mathematics_chapter_07` | Notion of Maps (Najri Nakasha) | 62–67 | 74–79 |
| `mathematics_chapter_08` | Multiplication | 68–74 | 80–86 |
| `mathematics_chapter_09` | Division | 75–86 | 87–98 |
| `mathematics_chapter_10` | Symmetry | 87–91 | 99–103 |
| `mathematics_chapter_11` | Perimeter and Area | 92–100 | 104–112 |
| `mathematics_chapter_12` | Volume and Capacity | 101–106 | 113–118 |
| `mathematics_chapter_13` | Measurement of Time | 107–109 | 119–121 |
| `mathematics_chapter_14` | Patterns | 110–126 | 122–138 |

### Environmental Studies (EVS 1)

Source SHA-256 `24bf533b6d01220608a6dd69e1db5a6f87684799b0ae7c2d10b7d27f925668ae`

| Chapter ID | Title | Printed | PDF |
| --- | --- | --- | --- |
| `evs1_chapter_01` | Treasure of Nature | 1–14 | 13–26 |
| `evs1_chapter_02` | Our Body | 15–18 | 27–30 |
| `evs1_chapter_03` | Planets and Stars | 19–31 | 31–43 |
| `evs1_chapter_04` | Our Green Companions | 32–42 | 44–54 |
| `evs1_chapter_05` | The Fun of Changing Seasons | 43–51 | 55–63 |
| `evs1_chapter_06` | Food and Shelter | 52–71 | 64–83 |
| `evs1_chapter_07` | Awareness is Safety | 72–85 | 84–97 |
| `evs1_chapter_08` | My Clean Surroundings | 86–93 | 98–105 |
| `evs1_chapter_09` | In the Wonderful World of Animals | 94–105 | 106–117 |
| `evs1_chapter_10` | Let's Learn the Map | 106–114 | 118–126 |
| `evs1_chapter_11` | My Maharashtra | 115–132 | 127–144 |
| `evs1_chapter_12` | Public Life, Transport and Communication | 133–142 | 145–154 |
| `evs1_chapter_13` | Friendship with Energy | 143–150 | 155–162 |

### History (EVS 2)

Source SHA-256 `1a5a39d6fc17aa0798e8b6f3b8905f549ed749b87016cd47645fd0df3146184d`

| Chapter ID | Title | Printed | PDF |
| --- | --- | --- | --- |
| `history_chapter_01` | Maharashtra before Shivaji | 1–2 | 11–12 |
| `history_chapter_02` | Work of the Saints | 3–7 | 13–17 |
| `history_chapter_03` | Maratha Sardars - The Famous House of the Bhonsales | 8–11 | 18–21 |
| `history_chapter_04` | Shivaji's Childhood | 12–16 | 22–26 |
| `history_chapter_05` | Shivaji's Education | 17–20 | 27–30 |
| `history_chapter_06` | The Oath of Swaraj | 21–24 | 31–34 |
| `history_chapter_07` | Swaraj : First Conquest | 25–28 | 35–38 |
| `history_chapter_08` | Defeat of Internal Enemies | 29–31 | 39–41 |
| `history_chapter_09` | Pratapgad makes History | 32–36 | 42–46 |
| `history_chapter_10` | Baji Prabhu and the Memorable Battle of Ghodkhind | 37–41 | 47–51 |
| `history_chapter_11` | The Discomfiture of Shaistakhan | 42–44 | 52–54 |
| `history_chapter_12` | The Siege of Purandar and the Treaty with the Moghul Emperor | 45–49 | 55–59 |
| `history_chapter_13` | Shivaji gives the slip to the Emperor | 50–52 | 60–62 |
| `history_chapter_14` | The Fort is captured but the Lion is dead | 53–56 | 63–66 |
| `history_chapter_15` | A Memorable Ceremony | 57–59 | 67–69 |
| `history_chapter_16` | Campaign in the South | 60–64 | 70–74 |
| `history_chapter_17` | Management of Forts and the Navy | 65–69 | 75–79 |
| `history_chapter_18` | Management of the Welfare State of Swaraj | 70–80 | 80–90 |

### History lesson map

Check positions follow the supplied draft. Durations are summed from the installed WAV headers. Revision is the value used by the reader.

| No. | Objective | Checks after scene | Audio mm:ss | Revision |
| --- | --- | --- | --- | --- |
| 1 | Understand how conflict affected ordinary people and why good government mattered. | 8, 8 | 1:31 | `0f8d4f3596987efa` |
| 2 | Recognize the teachings of Maharashtra's saints and their contribution to society. | 8, 8 | 1:27 | `ffa8e34ec7642435` |
| 3 | Identify the Bhonsale family and understand Shahaji's historical setting. | 8, 8 | 1:28 | `872b25333953143e` |
| 4 | Learn about Shivaji's birth, early influences and childhood surroundings. | 8, 8 | 1:26 | `8b6ddc4e254d45f9` |
| 5 | Explain how Shivaji developed practical knowledge and learned about governance. | 8, 8 | 1:22 | `736f3b4dbb34ff26` |
| 6 | Understand the oath, its meaning and the support needed for self-rule. | 8, 8 | 1:21 | `bdd6784667d7fd63` |
| 7 | Understand the importance of the first forts to the growing Swaraj. | 8, 8 | 1:26 | `daf8f15ac11170c9` |
| 8 | Understand why internal conflict challenged the growth of Swaraj. | 8, 8 | 1:23 | `dfc3bd387cdc3f74` |
| 9 | Explain the historical importance of the Pratapgad encounter. | 8, 8 | 1:18 | `4bb8e64107ba3391` |
| 10 | Understand the roles of Baji Prabhu and Shiva Kashid and the memory of Pavan Khind. | 8, 8 | 1:19 | `60cae5554d7961fc` |
| 11 | Understand the pressure on Swaraj and the significance of Shaistakhan's setback. | 8, 8 | 1:22 | `8315115092044410` |
| 12 | Explain why treaties and difficult decisions were important to Swaraj. | 8, 8 | 1:31 | `773c6e2718bc666c` |
| 13 | Understand Shivaji's visit to Agra, return and the people who supported him. | 8, 8 | 1:19 | `e5be28360430aac0` |
| 14 | Remember Tanaji Malusare's courage and the human cost of recovering Kondana. | 8, 8 | 1:25 | `8525026f1a9ff7a3` |
| 15 | Explain why the coronation and its responsibilities were important. | 8, 8 | 1:19 | `54aa4a951159f1b0` |
| 16 | Understand the southern campaign and connections among Deccan and southern regions. | 8, 8 | 1:29 | `bb017b67c0301b93` |
| 17 | Explain how fort administration and naval protection supported Swaraj. | 8, 8 | 1:27 | `49fff1cd53317d01` |
| 18 | Describe how governance, farming, trade and fairness supported people's welfare. | 8, 8 | 1:30 | `1cadd24d21baab08` |

## Appendix B. Runtime API index

The local FastAPI OpenAPI document exposed 117 distinct paths and 128 operations. Presence in this index establishes route registration only. Some are legacy, internal or privileged. Verify dependencies and request schemas before use. The browser uses relative paths.

### Assessments

| Method | Path | Handler summary |
| --- | --- | --- |
| POST | `/api/faculty/assessments` | Api Create Assessment |
| GET | `/api/faculty/assessments` | Api List Faculty Assessments |
| POST | `/api/faculty/assessments/attempts/{attempt_id}/grade` | Api Grade And Release |
| GET | `/api/faculty/assessments/{assessment_id}/attempts` | Api List Attempts |
| POST | `/api/faculty/assessments/{assessment_id}/publish` | Api Publish Assessment |
| POST | `/api/faculty/question-bank` | Api Create Question |
| GET | `/api/faculty/question-bank` | Api List Questions |
| POST | `/api/faculty/question-bank/draft` | Draft Question |
| POST | `/api/student/assessments/attempts/{attempt_id}/autosave` | Api Student Autosave |
| POST | `/api/student/assessments/attempts/{attempt_id}/submit` | Api Student Submit |
| GET | `/api/student/assessments/{assessment_id}/start` | Api Student Start Attempt |

### Authentication

| Method | Path | Handler summary |
| --- | --- | --- |
| POST | `/api/auth/admin-reset-password` | Admin Reset Password |
| POST | `/api/auth/change-password` | Change Password |
| GET | `/api/auth/demo-config` | Demo Config |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |
| GET | `/api/auth/me` | Me |
| GET | `/api/auth/my-classrooms` | My Classrooms |
| POST | `/api/auth/users` | Admin Create User |

### Canonical v2

| Method | Path | Handler summary |
| --- | --- | --- |
| POST | `/api/v2/chapters/{chapter_id}/preload` | V2 Preload Chapter Embeddings |
| POST | `/api/v2/chat` | V2 Chat |
| POST | `/api/v2/chat/stream` | V2 Chat Stream |
| GET | `/api/v2/conversations` | V2 List Conversations |
| POST | `/api/v2/conversations/import-legacy` | V2 Import Legacy Conversations |
| GET | `/api/v2/conversations/{conversation_id}` | V2 Get Conversation |
| PATCH | `/api/v2/conversations/{conversation_id}` | V2 Rename Conversation |
| DELETE | `/api/v2/conversations/{conversation_id}` | V2 Delete Conversation |
| GET | `/api/v2/subjects/{subject_id}/canonical-persona` | V2 Get Canonical Subject Persona |

### Faculty Workspace

| Method | Path | Handler summary |
| --- | --- | --- |
| POST | `/api/faculty/classrooms` | Api Create Classroom |
| GET | `/api/faculty/classrooms/{classroom_id}/analytics` | Api Classroom Analytics |
| GET | `/api/faculty/classrooms/{classroom_id}/analytics/export` | Api Export Analytics Csv |
| POST | `/api/faculty/classrooms/{classroom_id}/announcements` | Api Post Announcement |
| POST | `/api/faculty/classrooms/{classroom_id}/enroll` | Api Enroll Student |
| POST | `/api/faculty/classrooms/{classroom_id}/feedback` | Api Send Feedback |
| GET | `/api/faculty/classrooms/{classroom_id}/roster` | Api Classroom Roster |
| GET | `/api/faculty/classrooms/{classroom_id}/syllabus` | Api List Syllabus |
| POST | `/api/faculty/classrooms/{classroom_id}/syllabus` | Api Upsert Syllabus |
| POST | `/api/faculty/teaching-assistant` | Api Teaching Assistant |

### Knowledge & Citations

| Method | Path | Handler summary |
| --- | --- | --- |
| GET | `/api/citations/{chunk_id}/preview` | Preview Citation |
| POST | `/api/faculty/uploads/{resource_id}/review` | Review Uploaded Resource |
| GET | `/api/knowledge/facts` | Get Entity Facts |
| POST | `/api/knowledge/ingest` | Trigger V2 Ingestion |

### Learning & Personas

| Method | Path | Handler summary |
| --- | --- | --- |
| GET | `/api/faculty/personas/discover` | Discover Personas |
| GET | `/api/faculty/personas/proposals` | Get Persona Proposals |
| POST | `/api/faculty/personas/proposals/{proposal_id}/review` | Review Proposal |
| POST | `/api/faculty/personas/propose` | Propose Persona |
| GET | `/api/personas/validate` | Validate Persona Scope |
| GET | `/api/student/dashboard` | Student Dashboard |
| POST | `/api/student/flashcards` | Create Flashcard |
| POST | `/api/student/flashcards/{card_id}/review` | Review Flashcard |
| POST | `/api/student/practice` | Save Practice |
| POST | `/api/student/progress` | Save Progress |
| POST | `/api/student/recall` | Recall |
| GET | `/api/student/revision/{chapter_id}` | Get Revision |
| POST | `/api/student/revision/{chapter_id}` | Answer Revision |

### Main app and untagged routes

| Method | Path | Handler summary |
| --- | --- | --- |
| GET | `/api/chapters/{chapter_id}` | Get Chapter Detail |
| POST | `/api/chat` | Chat |
| POST | `/api/conversations` | Create Conversation |
| GET | `/api/conversations` | List Conversations |
| GET | `/api/conversations/{conversation_id}` | Get Conversation |
| PATCH | `/api/conversations/{conversation_id}` | Rename Conversation |
| DELETE | `/api/conversations/{conversation_id}` | Delete Conversation |
| POST | `/api/conversations/{conversation_id}/messages` | Send Message To Conversation |
| GET | `/api/dev/diagnostics` | Dev Diagnostics |
| GET | `/api/dev/llm-status` | Dev Llm Status |
| POST | `/api/faculty/upload` | Upload Faculty Pdf |
| GET | `/api/faculty/uploads` | List Uploaded Resources |
| GET | `/api/faculty/uploads/{resource_id}` | Get Uploaded Resource Status |
| DELETE | `/api/faculty/uploads/{resource_id}` | Delete Uploaded Resource |
| POST | `/api/faculty/uploads/{resource_id}/reindex` | Reindex Uploaded Resource |
| GET | `/api/glossary/{subject_id}` | List Glossary Terms |
| GET | `/api/health` | Health |
| POST | `/api/history/action` | History Action |
| POST | `/api/history/ask` | History Ask |
| POST | `/api/history/index` | History Index Trigger |
| GET | `/api/history/map` | History Learning Map |
| GET | `/api/history/session/start` | Start History Session |
| GET | `/api/history/status` | History Indexing Status |
| POST | `/api/index` | Trigger Index |
| GET | `/api/index/status` | Index Status |
| GET | `/api/learning-map/{subject_id}/{chapter_id}` | Get Chapter Learning Map |
| POST | `/api/llm/provider` | Switch Llm Provider |
| GET | `/api/llm/providers` | List Llm Providers |
| GET | `/api/llm/usage` | Get Llm Usage Summary |
| POST | `/api/math/validate` | Validate Math Calculation |
| GET | `/api/personas` | List Personas |
| GET | `/api/personas/{persona_id}` | Get Persona Details |
| POST | `/api/quiz/validate` | Validate Quiz Answer |
| GET | `/api/quiz/{subject_id}/{chapter_id}` | Get Chapter Quiz |
| GET | `/api/subjects` | List Subjects |
| GET | `/api/subjects/{subject_id}` | Get Subject Detail |
| GET | `/api/subjects/{subject_id}/chapters` | List Chapters |

### Media & Multimodal

| Method | Path | Handler summary |
| --- | --- | --- |
| POST | `/api/attachments/upload` | Api Upload Attachment |
| GET | `/api/attachments/{attachment_id}` | Api Get Attachment |
| GET | `/api/media/assets/{filename}` | Api Serve Generated Asset |
| GET | `/api/media/capabilities` | Api Media Capabilities |
| GET | `/api/media/jobs` | Api List Media Jobs |
| POST | `/api/media/jobs` | Api Enqueue Media Job |
| POST | `/api/media/jobs/{job_id}/cancel` | Api Cancel Media Job |

### Reader

| Method | Path | Handler summary |
| --- | --- | --- |
| GET | `/api/reader/audio/{key}` | Audio |
| GET | `/api/reader/book/{subject}/{cid}` | Book |
| GET | `/api/reader/catalog` | Catalog |
| GET | `/api/reader/lesson/{cid}` | Lesson |
| POST | `/api/reader/lesson/{cid}/check/{qid}/{option}` | Check |
| POST | `/api/reader/lesson/{cid}/progress` | Record |
| GET | `/api/reader/notes` | Notes |
| GET | `/api/reader/notes/{rid}` | Download |
| GET | `/api/reader/review` | Review |
| GET | `/api/reader/review/{cid}` | Preview |
| POST | `/api/reader/review/{cid}/{version}` | Approve |

### Standard IV Syllabus

| Method | Path | Handler summary |
| --- | --- | --- |
| GET | `/api/faculty/std4/progress` | Faculty Std4 Progress |
| GET | `/api/faculty/std4/videos` | Faculty List Std4 Videos |
| GET | `/api/faculty/std4/videos/search` | Faculty Search Std4 Videos |
| POST | `/api/faculty/std4/videos/{chapter_id}` | Faculty Assign Std4 Video |
| POST | `/api/std4/chapters/{chapter_id}/quiz/start` | Start Chapter Quiz |
| POST | `/api/std4/chapters/{chapter_id}/slides/view` | Track Slide View |
| POST | `/api/std4/chapters/{chapter_id}/video/report-broken` | Flag Broken Chapter Video |
| POST | `/api/std4/chapters/{chapter_id}/video/track` | Track Chapter Video Watch |
| POST | `/api/std4/history/whole-book-thread` | Get Or Create Whole Book History Thread |
| GET | `/api/std4/quiz-attempts/{attempt_id}` | Get Chapter Quiz Attempt |
| POST | `/api/std4/quiz-attempts/{attempt_id}/answer` | Save Chapter Quiz Answer |
| POST | `/api/std4/quiz-attempts/{attempt_id}/submit` | Submit Chapter Quiz |
| GET | `/api/std4/subjects` | List Std4 Subjects |
| GET | `/api/std4/subjects/{subject_id}/chapters/{chapter_id}/experience` | Get Chapter Experience |
| GET | `/api/student/chat-lock` | Get Student Chat Lock |

### Text-to-Speech

| Method | Path | Handler summary |
| --- | --- | --- |
| POST | `/api/tts/speak` | Tts Speak |
| GET | `/api/tts/status` | Tts Status |
| GET | `/api/tts/voice-for-persona` | Tts Voice For Persona |

## Appendix C. Working-tree changes and evidence

This is a snapshot against `c8209e808c94418363c76320a943d92872c6f62b`. Counts use Git line statistics for tracked files. The new files section is essential for reconstructing the pilot. No secret values or file contents are included.

44 tracked files with content changes, 425 insertions and 2766 deletions. A line-ending-only status entry can appear for the older submission evidence file.

| Modified file | Added | Removed |
| --- | --- | --- |
| `.env.example` | 11 | 37 |
| `EXECUTION_STATE.md` | 4 | 7 |
| `README.md` | 39 | 213 |
| `backend/config.py` | 2 | 2 |
| `backend/database/migrations/runner.py` | 2 | 2 |
| `backend/main.py` | 4 | 0 |
| `backend/routers/auth_router.py` | 1 | 24 |
| `backend/routers/standard4_router.py` | 2 | 0 |
| `backend/services/catalog.py` | 1 | 1 |
| `backend/services/knowledge/hybrid_retriever.py` | 4 | 4 |
| `backend/services/learning/progress_service.py` | 7 | 3 |
| `backend/services/models/gateway.py` | 1 | 1 |
| `backend/services/orchestrator.py` | 43 | 8 |
| `backend/services/rag.py` | 3 | 1 |
| `backend/services/standard4/analytics_service.py` | 13 | 2 |
| `backend/services/standard4/importer.py` | 18 | 1 |
| `backend/services/standard4/quiz_lock_service.py` | 34 | 18 |
| `backend/services/standard4/youtube_service.py` | 1 | 1 |
| `frontend/app/chat/[chapterId]/page.tsx` | 2 | 49 |
| `frontend/app/chat/subject/[subjectId]/page.tsx` | 2 | 21 |
| `frontend/app/faculty/assessments/page.tsx` | 4 | 7 |
| `frontend/app/faculty/page.tsx` | 2 | 0 |
| `frontend/app/faculty/upload/page.tsx` | 9 | 15 |
| `frontend/app/layout.tsx` | 3 | 1 |
| `frontend/app/login/page.tsx` | 17 | 432 |
| `frontend/app/page.tsx` | 2 | 131 |
| `frontend/app/student/dashboard/page.tsx` | 2 | 312 |
| `frontend/app/student/tests/page.tsx` | 7 | 7 |
| `frontend/app/subjects/[subjectId]/chapters/[chapterId]/page.tsx` | 2 | 300 |
| `frontend/app/subjects/[subjectId]/page.tsx` | 2 | 304 |
| `frontend/app/subjects/history/story/page.tsx` | 2 | 7 |
| `frontend/app/subjects/page.tsx` | 2 | 82 |
| `frontend/components/GlobalSidebar.tsx` | 3 | 1 |
| `frontend/components/std4/FacultyStd4Panel.tsx` | 1 | 1 |
| `frontend/components/std4/SlideDeckExperience.tsx` | 100 | 715 |
| `frontend/types/contracts.ts` | 1 | 1 |
| `logs.txt` | 2 | 0 |
| `tests/test_package_a_gate.py` | 3 | 3 |
| `tests/test_package_b_gate.py` | 1 | 1 |
| `tests/test_package_c_gate.py` | 3 | 3 |
| `tests/test_package_d_gate.py` | 16 | 14 |
| `tests/test_package_final_consolidation.py` | 5 | 3 |
| `tests/test_phase1.py` | 4 | 4 |
| `tests/test_std4_syllabus.py` | 38 | 27 |

### New files and directories

- `backend/content/history.json`
- `backend/database/migrations/m005_reader.py`
- `backend/routers/reader.py`
- `backend/services/standard4/reader.py`
- `frontend/app/production.css`
- `frontend/app/reader.css`
- `frontend/app/student/news/page.tsx`
- `frontend/app/student/notes/page.tsx`
- `frontend/components/std4/Learning.tsx`
- `frontend/components/std4/TestReview.tsx`
- `frontend/components/std4/Tutor.tsx`
- `reports/AUDIT_4TH_STANDARD_SYLLABUS_20261224.md` (pre-existing branch audit, retained)
- `reports/PRODUCTION_READINESS.md`
- `scripts/narrate.ps1`
- `scripts/validate_learning_assets.py`
- `frontend/public/learning/` contains 294 WebPs. The filename patterns are described in section 5.
- `reports/production/` contains 21 PNG screenshots.
- `reports/VIDYAVERSE_PRODUCTION_AUDIT_20261228.md` is this audit.

### Test log summary

| Local log in .vv-temp | Tests | Time | Result |
| --- | --- | --- | --- |
| regression.err | 49 | 43.185s | FAILED (failures=9, errors=2) |
| triage.err | 11 | 45.130s | FAILED (failures=2, errors=1) |
| retry.err | 3 | 0.788s | OK |
| scope.err | 2 | 0.975s | OK |
| reviewtest.err | 1 | 1.056s | OK |

### Screenshot evidence

These links resolve inside the repository. The descriptions remain usable if only this Markdown file is available. The screenshots show different test sessions and can include disposable records.

- [assessment](production/assessment.png) — Question selected and assessment prepared for publication
- [assessments](production/assessments.png) — Faculty assessment workspace
- [dashboard](production/dashboard.png) — Standard IV welcome, first story and five subject cards
- [faculty](production/faculty.png) — Teacher workspace
- [global](production/global.png) — Neutral AI and a local arithmetic answer
- [grade](production/grade.png) — Submission review and feedback before release
- [history](production/history.png) — History cover and 18-chapter list
- [mobile-chat](production/mobile-chat.png) — Narrow-screen subject tutor
- [mobile-dashboard](production/mobile-dashboard.png) — Narrow-screen hero and two-column card layout
- [mobile-history](production/mobile-history.png) — Narrow-screen History cover and chapter directory
- [mobile-subjects](production/mobile-subjects.png) — Narrow-screen library
- [mobile](production/mobile.png) — Narrow-screen lesson player
- [news](production/news.png) — Grade-filtered announcements
- [notes](production/notes.png) — Student material access
- [player](production/player.png) — Narration, captions and scene controls
- [released](production/released.png) — Student view of released result
- [subjects](production/subjects.png) — Subject selection
- [submitted](production/submitted.png) — Submitted student assessment
- [tests](production/tests.png) — Student work and reports
- [tutor](production/tutor.png) — History guides alongside the paused lesson
- [upload](production/upload.png) — Faculty upload workspace

End of audit. Snapshot data can change after further edits, imports, teacher actions or test runs.
