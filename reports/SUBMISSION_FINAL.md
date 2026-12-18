# VidyaVerse integration verification · 18 December 2026

The localhost demo uses the existing student and faculty accounts, SQLite and the installed Maharashtra books. The core flows work. Full curriculum coverage and factual reliability remain partial.

## Implementation and evidence

- backend/services/orchestrator.py runs a LangGraph StateGraph with authorize → route → gather → respond → validate → persist. Scope, conversation and persona are checked before retrieval. Local solvers, practice, manifest answers and supported diagrams bypass generation. Response validation and bounded repair precede persistence. The separate History story service uses its own saved sessions.
- backend/config.py, backend/services/models/gateway.py and planner.py, requirements.txt and the ignored local environment configure Groq only. Authenticated model discovery and live generation verified openai/gpt-oss-120b. Strict structured answers and question drafts have separate schemas. See [Groq rate limits](https://console.groq.com/docs/rate-limits) and [structured outputs](https://console.groq.com/docs/structured-outputs).
- backend/services/knowledge/entity_graph.py, tools/math_solver.py, history_service.py, backend/main.py and routers/learning_router.py handle relationships, calculations, reading stages, quiz privacy and resume. The chapter quiz and History story use different progress records.
- backend/routers/assessment_router.py and services/assessment/assessment_service.py validate drafts and archive revised questions in the same transaction as their replacements. Existing assessment references retain the old question.
- frontend/app/faculty/assessments/page.tsx, components/Revision.tsx, chat/UnifiedChatShell.tsx, VisualLearning/DiagramBlockRenderer.tsx, Navbar.tsx, types/index.ts and next.config.ts cover imports, editing, practice, controls, readiness and proxy timeout. Other updates include scripts/start_vidyaverse.ps1, tests/test_phase1.py, README.md, a.ipynb and EXECUTION_STATE.md.

## Test results

The isolated full run passed 34/34 in 47.237 s. Subsequent affected runs passed 8/8, 3/3, 5/5, 3/3 and 2/2 with overlap. The last pair verified all 18 History lessons have at least five distinct stage IDs, answer-key exclusion and restoration after clearing the session cache. Local logs were retained outside Git in SUBMISSION_PHASE1 under regression-final, affected-final, targeted-final, review-final, math-final and story. The complete suite was run once before the follow-up fixes. ESLint produced no diagnostics. The final production build completed TypeScript and 16/16 routes.

The [turn log](final/turns.json) records 54 HTTP chat turns including 35 Groq responses without transport errors, 15 local results, 2 manifest results and 2 upstream errors. One additional [Chrome answer](final/browser-answer.json) used Groq. Counts measure delivery, not correctness. The test copy logged 49,286 input and 9,795 output tokens including drafts and repairs. The last [test snapshot](final/usage.json) reported 55 requests left. Reset windows change.

- Jijabai initially called Shivaji her brother. Retest identified elder Sambhaji Shahaji Bhosale and younger Shivaji, then distinguished her grandson Sambhaji Maharaj. The Soyarabai correction named Jijabai as mother. A later saints answer removed unrelated family details. The incorrect 1627 timeline was replaced with the local 19 February 1630 chronology.
- The generated 60° triangle example incorrectly gave 5.2 cm. The [corrected browser response](final/screenshots/corrected-pythagoras.png) gives √13 cm by the cosine rule. The missing-leg hint withheld 12 cm until requested. The median example now matches its diagram. Gravitation initially drifted to chemistry, then returned F = Gm₁m₂/r². Hindi and Marathi translation retests returned English after a failed Hindi turn and mixed-script Marathi reply.
- Groq initially rejected a draft with HTTP 400. A later draft required a missing example and another failed validation with 502. The [revised Maths draft](final/draft-final.json) is self-contained. Page 47 gives the Pythagoras context and 225 − 180 = 45 verifies QR = 3√5 cm.
- Chrome used a disposable database for the [dashboard](final/screenshots/dashboard.png), [subject](final/screenshots/subject.png), [History](final/screenshots/H02b.png), [Maths](final/screenshots/M01.png), [mobile](final/screenshots/mobile.png), [angle slider](final/screenshots/angles.png), [chapter answer](final/screenshots/lesson.png), duplicate import, [edit](final/screenshots/edit.png), [publish](final/screenshots/assessment.png), [submission](final/screenshots/submitted.png), [grading](final/screenshots/grade.png) and [released 2/2](final/screenshots/released.png). The first History and Maths captures reopened persisted live answers. A screenshot timeout cleared on a fresh Chrome run. [Browser checks](final/browser.json) recorded no page overflow or broken images.

The first cold-start faculty draft reached Groq but the frontend proxy returned HTTP 500 before E5 finished loading and the backend replied. After extending the timeout to 120 seconds, Chrome repeated the cold start with HTTP 200. The [History draft](final/history-draft.json) selected 19 February 1630 and [the teacher review gate](final/screenshots/draft-review.png) blocked saving before review. No question was published on the original database. The latest [quota snapshot](final/restart-usage.json) showed 98 of 100 requests and 7,286 of 8,000 tokens remaining in their respective windows. The restarted backend reported llm_ready true.

## Coverage and remaining limits

| Area | Result | Limits |
|---|---|---|
| Groq and LangGraph | PASS | Availability reflects the last provider request. A fresh process starts unverified. |
| Story and adaptive review | PARTIAL | Five or six stages per History lesson, page excerpts, navigation, local quiz and saved state. Reading prompts are generic and individual passages still need review. Other subjects use revision and recall. |
| Dynamic actions | PARTIAL | Chapter practice opens directly and follow-ups vary by intent. Choices do not model every unexplored objective. |
| Historical validation and citations | PARTIAL | Source IDs are checked against retrieved pages. This does not verify every claim. Some replies lacked citations or slipped into third person. |
| Response formatting and visuals | PARTIAL | Steps, Markdown, adjustable angles and weather, timelines and diagrams work for supported cases. Complex TeX, geometric constructions and map coverage remain limited. |
| Multilingual | PARTIAL | Native-script replies and translation exercised. Local lessons and controls are mainly English. |
| Voice, OCR and media | BLOCKED / NOT RUN | Browser speech depends on device support. Earlier PATH checks lacked Tesseract and FFmpeg. No new end-to-end media test or external generation. |
| Faculty bank and grading | PASS for tested flow | JSON MCQ preview up to 50 rows with individual approval. Duplicate detection uses the loaded bank and current file. No CSV or bulk overwrite. Teacher review remains essential. |
| Board practice | PARTIAL | Unofficial practice only. No complete verified exam blueprint. |
| Accessibility | PARTIAL | Responsive checks and keyboard slider passed. No full screen-reader or WCAG audit. |

## Operation

Run .\scripts\start_vidyaverse.ps1 from PowerShell when ports are free. Open http://127.0.0.1:3000/login and http://127.0.0.1:8000/api/health. See [README](../README.md) for demo accounts and setup. Inspect Get-NetTCPConnection -State Listen -LocalPort 3000,8000 and stop only the verified listener PIDs with Stop-Process -Id. Rotate the shared key in the Groq console, replace GROQ_API_KEY in the ignored root .env and restart the backend. No commits or pushes.
