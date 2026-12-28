# VidyaVerse Part 1 → Part 2 Handoff (`history`, Standard IV)

Date: 2026-12-28
Branch: `production` (base `c8209e8`; **not committed, not pushed**)

## What Part 1 Delivered (Ready for Part 2 Movie Player UI)

1. **Canonical Content Package (`content/history/`)**
   - `content/history/manifest.json` — 18 chapters, 171 scenes, 180 textbook-grounded non-cloze MCQs, exact counts, SHA-256 provenance, balanced A/B/C/D key distribution (`A=43, B=40, C=44, D=53`).
   - `content/history/source_ledger.json` — dual-hash comparison of `data/textbooks/standard-4/history.pdf` vs `History/History.pdf` (textually equivalent across all 18 chapter bodies; printed pp. `1–80` = PDF pp. `11–90`, offset `10`), 80 page evidence entries including Ch 18 supplements (`p. 78 Adnya-patra`, `p. 79 Jinji`, `p. 80 Bhavanidevi`).
   - `content/history/character_bible.json` — 36 period-respectful consistent character designs/age variants (distinguishing `shivaji_infant/child/adolescent/adult`, `jijabai_young/mature/elder`, and `sambhaji_child` son of Shivaji).
   - `content/history/chapters/history_chapter_01..18/{chapter,scene_YY,quiz,video,qa}.json` — complete bilingual EN beats + natural Unicode Devanagari HI narration, `alt_text`, `objective_ids`, `evidence_ids`, `character_ids`, real `chapter_videos` DB status (zero invented IDs).
   - `content/history/prompts/history_chapter_XX_sYY.txt` — 171 private structured illustration prompts (never exposed by public API).
   - `backend/content/history.json` — deterministically generated backward-compatible adapter output (`build_history_part1.py` idempotent, verified identical SHA-256 across consecutive runs).

2. **English Narration Audio & Exact Measured Beat Timings (`data/narration/`)**
   - **171 / 171** `en-IN` WAV tracks (`Microsoft Heera`, Windows WinRT OneCore, rate `0.94`, `16 kHz` mono 16-bit PCM, **`67.0` total minutes**, `0` validation errors).
   - **171 / 171** `.en.timing.json` files with exact measured `start_ms` / `end_ms` per beat (`timing_source: "measured_per_beat_pcm_concat"`, `320 ms` pauses between beats).
   - **Captions stay English** for both EN and HI playback.

3. **Native 16:9 Scene Artwork**
   - **6 / 171 generated** (`history_chapter_01`, scenes `01..06`): native `1344×756` (exact `16:9`), zero baked-in text, calm lower-left caption safe area, raw JPGs archived in `data/raw_artwork/history/history_chapter_01/`, optimized WebPs + `320×180` thumbs in `frontend/public/lesson-assets/history/history_chapter_01/`, contact sheet saved.
   - **165 / 171 missing (`BLOCKED_CAPACITY`)**: `image-generator` (`gemini-nano-banana-3`) returned `HTTP 503 UNAVAILABLE` during Ch 2 waves. All 171 structured prompts remain archived for clean resumable generation once model capacity returns.

4. **Minimal Additive Reader Adapter (Backward Compatible)**
   - `backend/services/standard4/reader.py`:
     - Prefers `/lesson-assets/history/{cid}/[thumbs/]scene_YY.webp` (falls back to legacy `/learning/`).
     - Prefers `data/narration/{sid}.en.wav` + `.en.timing.json` (falls back to legacy `.wav/.json`).
     - `questions(c)` serves the 10 authored non-cloze textbook MCQs from `content/history/chapters/{cid}/quiz.json`.
   - `backend/routers/reader.py`:
     - `/api/reader/audio/{key}` accepts `history_chapter_XX_sYY` and `.en` with strict regex + `is_relative_to` traversal guard.
     - `/api/reader/lesson/{cid}` adds `narration_hi`, `alt_text`, `objective_ids`, `evidence_ids`, `timing_en`, `audio_hi` (`status: "blocked_no_hindi_voice"`), `review_status`, `quiz_count`, `captions_language: "en-IN"`.
     - Explicit allowlist excludes private `prompt_file`, `correct_option_id`, `correct_index`, `explanation`, and `feedback` before submission.
     - `/api/reader/lesson/{cid}/check/{qid}/{option}` grades server-side using `feedback` / `explanation`.
   - **20 / 20 smoke tests PASS** (`scripts/smoke_test_reader.py`).

5. **RAG Fixes & Deterministic Probes**
   - Fixed `backend/services/knowledge/hybrid_retriever.py`:
     1. Expanded Hindi Devanagari / Marathi cross-lingual `term_map` across all 18 chapters.
     2. Added proper EN/HI stopword filter + Std-scope guard in relaxed `LIKE` retry.
     3. Strictly verified `entity_facts` `evidence_chunk_id` against approved `src_std4_` chunks in SQL.
   - **44 / 44 deterministic probes PASS** (`36/36` EN + HI positive probes across all 18 chapters + `8/8` negative/scope/security/integrity checks; `reports/HISTORY_PART1/rag_probes.json`).
   - Confirmed real per-chapter `source_id` pattern in `data/production.db`: `src_std4_history_chapter_01..18` (`243` unique chunks across `18` chapters). Legacy duplicates `src_history_chapter_01..18` are cleanly excluded by the `substr(source_id,1,9)='src_std4_'` filter.

## API Contract for Part 2 Movie Player UI

- `GET /api/reader/lesson/{chapter_id}` returns:
  - `scenes[i].image` / `thumb` (`string | null` — render clean empty/pending card when `null`, never fabricate)
  - `scenes[i].audio` (`/api/reader/audio/{sid}.en` or `null`)
  - `scenes[i].timing_en` (`{ duration_ms, cues: [{beat_id, start_ms, end_ms}], ends, voice, language, timing_source } | null`)
  - `scenes[i].narration_hi` (complete Unicode Devanagari script)
  - `scenes[i].audio_hi` (`{ status: "blocked_no_hindi_voice", language: "hi-IN", url: null }` — disable HI audio toggle cleanly with honest tooltip)
  - `scenes[i].captions` (`string[]` aligned 1:1 with `timing_en.cues`)
  - `checks[]` (`{ id, after_scene, question, options }` — no answer keys!)
  - `video` (`{ id, title, channel } | null` — currently `null` for all 18 chapters pending teacher selection)
- **Progress:** `POST /api/reader/lesson/{cid}/progress` (unchanged contract; `version` matches `revision(c)`).
- **Check:** `POST /api/reader/lesson/{cid}/check/{qid}/{option}` (unchanged; returns `{ correct, feedback }`).

## Remaining External Blockers & Human Reviews (Do NOT Auto-Complete)

1. **165 / 171 scene illustrations** (`BLOCKED_CAPACITY` — re-run small batches using `content/history/prompts/{sid}.txt` when `gemini-nano-banana-3` capacity returns, then optimize WebP + thumbs and re-run `scripts/build_history_part1.py` + `scripts/generate_part1_reports.py`).
2. **171 / 171 Hindi (`hi-IN`) audio tracks** (`BLOCKED_NO_HINDI_VOICE` — install a real `hi-IN` voice or configure `VAKYAM_API_KEY` / authorized Hindi TTS; never substitute English voice).
3. **18 / 18 YouTube chapter videos** (`PENDING_TEACHER_SELECTION` — `YOUTUBE_API_KEY` unset; keep `tracking_allowed=0` unless `made_for_kids == 'false'`).
4. **18 / 18 teacher editorial approvals** (`reader_reviews` untouched, zero chapters auto-approved).
5. **Credential rotation** noted in `EXECUTION_STATE.md` remains pending operator action.
