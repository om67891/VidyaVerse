# VidyaVerse

**A textbook companion for Maharashtra State Board students and teachers.**

A student can open a chapter, ask a tutor a question, inspect the supporting page and practise the idea. A teacher can turn the same material into a reviewed assessment, grade submissions and release feedback.

**8 subjects** · **112 chapters** · **English, Hindi and Marathi** · **Student and faculty portals**

[Student walkthrough](#student-walkthrough) · [Faculty walkthrough](#faculty-walkthrough) · [Run locally](#run-locally) · [Architecture](#architecture) · [Verification](#verification)

## Student walkthrough

Each screenshot opens at its original size. The examples use demo accounts and sample coursework.

### 1. Pick up where you left off

The dashboard brings chapter progress, review cards and assigned work together. Open a subject to study independently or choose an assessment from your class.

[![Student dashboard with study progress, review cards and coursework](reports/final/screenshots/dashboard.png)](reports/final/screenshots/dashboard.png)

### 2. Find a chapter

Search by chapter name, start a chapter-specific conversation or explore the whole subject. The scope controls which textbook passages the tutor can retrieve.

[![Mathematics textbook cover and searchable chapter list](reports/final/screenshots/subject.png)](reports/final/screenshots/subject.png)

### 3. Ask a follow-up in character

Try asking Jijabai “Who were your sons?” and then “What about Sambhaji Maharaj?” The tutor should distinguish Shivaji’s elder brother from his son. Historical personas are educational roleplay. Their replies are not quotations.

[![History conversation with Jijabai distinguishing the two Sambhajis](reports/final/screenshots/H02b.png)](reports/final/screenshots/H02b.png)

### 4. Explore a diagram

Ask “Draw angles of 45°, 90° and 120°.” Move a slider, watch the angle classification change and reset the drawing to its starting value.

[![Interactive angle diagrams with separate sliders and reset buttons](reports/final/screenshots/angles.png)](reports/final/screenshots/angles.png)

### 5. Check the reasoning

Ask why the Pythagorean theorem needs a right angle. The worked example keeps the two side lengths fixed and changes the angle. Supported calculations run locally, and a hint request hides the final result.

[![Verified calculation comparing right and non-right triangles](reports/final/screenshots/corrected-pythagoras.png)](reports/final/screenshots/corrected-pythagoras.png)

### 6. Practise and return to the lesson

Chapter practice saves solved questions, offers feedback and lets students save flashcards. History Story Mode adds five or six reading stages per lesson across 18 lessons. Ask a side question and return to the saved stage.

[![Chapter practice with stage navigation and answer feedback](reports/final/screenshots/lesson.png)](reports/final/screenshots/lesson.png)

## Faculty walkthrough

### 1. Manage a classroom

Create a class, manage enrolment, post announcements and check student activity. Use a separate browser profile for the student so the two sessions remain independent.

[![Faculty workspace with classroom management and announcements](reports/final/screenshots/faculty.png)](reports/final/screenshots/faculty.png)

### 2. Review teaching materials

Assign uploaded material to the appropriate class and chapter. Approval controls whether the tutor can retrieve it. Revoke a resource when it should leave the available material.

[![Faculty material upload and review workspace](reports/final/screenshots/upload.png)](reports/final/screenshots/upload.png)

### 3. Review a generated question

Choose a chapter and difficulty, then request a Groq draft. Check the wording, options, answer key, explanation and source page. The form blocks saving until the teacher confirms review.

[![History question draft showing its source and the required teacher review](reports/final/screenshots/draft-review.png)](reports/final/screenshots/draft-review.png)

### 4. Build the question bank

Write questions manually or preview a JSON array of up to 50 two-option MCQs. The importer checks for invalid rows and duplicate prompts in the file and loaded bank. Review each question before saving. Editing creates a revision so past assessments retain the original wording.

[![Question editor with answer choices and revision controls](reports/final/screenshots/edit.png)](reports/final/screenshots/edit.png)

<details>
<summary>Example MCQ import file</summary>

Save this as `questions.json`. The correct option uses a zero-based index.

```json
[
  {
    "prompt_text": "What is 3 × 4?",
    "options": ["7", "12"],
    "correct_index": 1,
    "marks": 2
  }
]
```

</details>

### 5. Publish a timed assessment

Select the class, choose questions, set the duration and publish a version. Chapter quizzes, unit tests and unofficial board-style practice are available. Board-style practice does not predict official examination papers.

[![Assessment builder with class selection, duration and question selection](reports/final/screenshots/assessment.png)](reports/final/screenshots/assessment.png)

### 6. Grade and release

Inspect submitted answers, review marks, record feedback and give a reason for grading changes. Save the grades before releasing results.

[![Teacher grading a submission and preparing feedback for release](reports/final/screenshots/grade.png)](reports/final/screenshots/grade.png)

### 7. See the result as a student

Reopen the completed assessment from the student portal. This example shows the released score of 2/2 and the teacher’s feedback.

[![Student view of the released assessment score and feedback](reports/final/screenshots/released.png)](reports/final/screenshots/released.png)

## Curriculum

| Standard | Installed subjects |
| --- | --- |
| 4 | History |
| 5 | Environmental Studies |
| 10 | Mathematics, Science 1, Science 2, Geography, Hindi and Marathi |

The interface supports subject-wide and chapter-specific tutoring. English, Hindi and Marathi replies are available, though many controls and local lesson prompts remain in English.

## Run locally

### Already set up

From the project root in Windows PowerShell, run the following command with ports 3000 and 8000 free.

```powershell
.\scripts\start_vidyaverse.ps1
```

Open [the login page](http://127.0.0.1:3000/login). Check [backend health](http://127.0.0.1:8000/api/health) and [API documentation](http://127.0.0.1:8000/docs).

| Demo portal | Username | Password |
| --- | --- | --- |
| Student | `student` | `Student@123` |
| Faculty | `faculty` | `Faculty@123` |

These accounts are shared demo fixtures. Keep the servers on loopback and use fictional student data.

### First installation

Use Windows PowerShell, Python 3.12, a current Node.js LTS release and npm. Start in the repository root. The initial install and model download require internet access.

**1. Install the dependencies**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

**2. Configure the backend**

Edit the root `.env` privately. Use the following settings for the demo and enter your own [Groq API key](https://console.groq.com/keys) in the empty field for online tutoring.

```dotenv
ENVIRONMENT=development
ENABLE_DEMO_ACCOUNTS=true
LLM_PROVIDER=groq
GROQ_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=
OFFLINE_STRICT_MODE=false
```

Keep credentials out of Git and frontend variables. The model was verified on Groq’s free tier during testing. Availability and quotas depend on the account. Local practice, supported calculations and diagrams can run without online generation.

**3. Prepare textbook search**

The application loads multilingual E5 from the local model cache. On a fresh machine, cache the model once and build the SQLite and Chroma indexes from the chapter PDFs. Skip these steps when the current index and model are already installed.

```powershell
.\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small', device='cpu')"
.\.venv\Scripts\python.exe -c "from backend.database.migrations import apply_pending_migrations; apply_pending_migrations(); from backend.services.knowledge.ingestion import ingest_subject_chapters_v2; print(ingest_subject_chapters_v2(force=False))"
```

**4. Build and start**

```powershell
npm.cmd --prefix frontend run build
.\scripts\start_vidyaverse.ps1
```

Rebuild after frontend changes. Restart the backend after changing `.env`. The first textbook query can take longer while E5 loads. A configured instance reports Groq ready after a successful provider request.

**5. Stop the servers**

```powershell
Get-NetTCPConnection -State Listen -LocalPort 3000,8000 |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Confirm which processes belong to VidyaVerse, then run `Stop-Process -Id <PID>` for each verified listener.

## Architecture

```mermaid
flowchart TD
    UI[Next.js student and faculty portals] --> API[FastAPI]
    API --> Graph[LangGraph tutor]
    API --> Classes[Classrooms and assessments]
    API --> Story[History lessons]
    Graph --> Search[Scoped textbook search]
    Search --> FTS[SQLite FTS5]
    Search --> Vectors[Chroma and multilingual E5]
    Graph --> Tools[Local calculations and diagram data]
    Graph --> Groq[Groq structured answers]
    Classes --> DB[(SQLite)]
    Story --> DB
    Graph --> DB
```

The conversation graph authorizes each request, routes the question, gathers relevant evidence, prepares an answer, validates the result and saves the turn. The frontend renders typed response blocks. Faculty review remains necessary for generated assessments.

| Directory | Responsibility |
| --- | --- |
| [backend](backend/) | FastAPI routes, access checks, migrations and persistence |
| [backend/services](backend/services/) | LangGraph, Groq gateway, retrieval, tutoring, maths and grading |
| [frontend](frontend/) | Next.js, React, TypeScript and Tailwind CSS |
| [subjects](subjects/) | Subject manifests and chapter material |
| [personas](personas/) | Tutor identities and teaching profiles |
| [scripts](scripts/) | Startup, backup and isolated testing helpers |
| [tests](tests/) | Backend regression and acceptance checks |

## Verification

Run the backend suite against disposable copies of the installed data. The runner disables live Groq calls.

```powershell
.\.venv\Scripts\python.exe scripts/phase1_test.py
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

The integration run passed **34 of 34** backend tests. Focused follow-up runs covered later changes, including History stage recovery and quiz privacy. The production build completed all **16 routes**. Chrome testing covered login, textbook chat, interactive angles, question import, editing, publishing, submission, grading and result release.

See the [verification report](reports/SUBMISSION_FINAL.md) for actual results, corrected mistakes and remaining gaps.

### Known limits

- Textbook citations identify retrieved pages. Check important facts against the source, particularly historical relationships and dates.
- Local calculations and diagrams cover selected problem types. Complex constructions and mathematical notation still need review.
- Speech depends on browser and device support. Scanned pages may require Tesseract, and video processing requires FFmpeg.
- This is a local demonstration with static accounts. It is unsuitable for real student records or public deployment.
