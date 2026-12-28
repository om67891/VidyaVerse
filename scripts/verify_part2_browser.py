"""Real Chromium (Playwright) end-to-end localhost verification for VidyaVerse Part 2.

Verifies against http://127.0.0.1:3000 without approving chapters or exposing secrets.
Captures focused screenshots under reports/HISTORY_PART2/screenshots/ and writes
reports/HISTORY_PART2/browser_results.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "reports" / "HISTORY_PART2" / "screenshots"
OUT_JSON = ROOT / "reports" / "HISTORY_PART2" / "browser_results.json"
BASE = "http://127.0.0.1:3000"


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    checks = []
    console_errors = []
    failed_requests = []

    def record(name: str, ok: bool, detail: object = "") -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    with sync_playwright() as p:
        exe_candidates = list((Path.home() / "AppData/Local/ms-playwright").glob("chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"))
        exe_candidates += list((Path.home() / "AppData/Local/ms-playwright").glob("chromium-*/chrome-win64/chrome.exe"))
        exe = str(exe_candidates[0]) if exe_candidates else None
        browser = p.chromium.launch(headless=True, executable_path=exe)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on(
            "response",
            lambda resp: failed_requests.append({"url": resp.url, "status": resp.status})
            if resp.status >= 400 and "/api/auth/me" not in resp.url
            else None,
        )

        # ── B01: Student login & dashboard ───────────────────────────────────
        page.goto(f"{BASE}/login?portal=student", wait_until="networkidle")
        page.fill('input[autocomplete="username"]', "student")
        page.fill('input[autocomplete="current-password"]', "Student@123")
        page.click('button[type="submit"]')
        page.wait_for_url("**/student/dashboard", timeout=15000)
        page.wait_for_selector(".shelf .book", timeout=15000)
        page.wait_for_timeout(600)

        cards = page.locator(".shelf .book").all_inner_texts()
        record("B01_five_subject_cards", len(cards) == 5, [c.replace("\n", " ") for c in cards])
        expected_counts = ["40 chapters", "23 chapters", "14 chapters", "13 chapters", "18 chapters"]
        joined = " | ".join(cards)
        record("B01_exact_chapter_counts", all(ec in joined for ec in expected_counts), expected_counts)
        page.screenshot(path=str(SHOTS / "01_student_dashboard.png"), full_page=False)

        # Check sidebar pseudo-element fade rendered (non-zero rail width + background)
        rail_info = page.evaluate("""() => {
            const el = document.querySelector('.railnav');
            const before = el ? getComputedStyle(el, '::before') : null;
            return {
                width: el ? el.getBoundingClientRect().width : 0,
                beforeHeight: before ? before.height : 'none',
                beforeBg: before ? before.backgroundImage.slice(0, 80) : 'none',
            };
        }""")
        record("B01_sidebar_extended_fade", rail_info["width"] > 150 and "url(" in rail_info["beforeBg"], rail_info)

        # ── B02/B03/B04: History Chapter 1 Movie Player ──────────────────────
        page.goto(f"{BASE}/subjects/history/chapters/history_chapter_01", wait_until="networkidle")
        page.wait_for_selector(".player .stage img", timeout=15000)
        page.wait_for_timeout(500)

        # Header non-clipping check
        clip = page.evaluate("""() => {
            const h1 = document.querySelector('.paper h1');
            const mast = document.querySelector('header.mast');
            return {
                h1Top: h1 ? h1.getBoundingClientRect().top : 0,
                mastBottom: mast ? mast.getBoundingClientRect().bottom : 0,
                h1Text: h1 ? h1.textContent.trim() : '',
            };
        }""")
        record("B03_title_not_clipped_under_header", clip["h1Top"] >= clip["mastBottom"] - 1 and "Maharashtra" in clip["h1Text"], clip)

        body_txt = page.locator(".reading").inner_text()
        record("B03_scene_count_1_of_6", "Scene 1 of 6" in body_txt, "Scene 1 of 6 check")
        auto_checked = page.locator('input[type="checkbox"]').first.is_checked()
        record("B03_autoplay_default_on", auto_checked, auto_checked)

        hi_disabled = page.evaluate("""() => {
            const sel = document.querySelector('select[aria-label="Audio language"]');
            if (!sel) return false;
            const opt = [...sel.options].find(o => o.value === 'hi');
            return opt ? opt.disabled : false;
        }""")
        record("B05_hindi_audio_disabled_honestly", hi_disabled, hi_disabled)

        # Expand transcript & confirm Devanagari Hindi script present
        page.locator("details summary").first.click()
        page.wait_for_timeout(200)
        trans_txt = page.locator(".hindi-script").inner_text()
        has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in trans_txt)
        record("B05_hindi_script_in_transcript", has_devanagari, f"len={len(trans_txt)}")

        # Collapse transcript & scroll back to top for clean chapter screenshot
        page.locator("details summary").first.click()
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / "02_history_ch01_player.png"), full_page=False)

        # Verify Scene 6 navigation (variable count 6)
        thumbs = page.locator(".strip button").count()
        record("B04_ch01_6_thumbnails", thumbs == 6, thumbs)
        page.locator(".strip button").nth(5).click()
        page.wait_for_timeout(300)
        record("B04_ch01_jump_scene_6", "Scene 6 of 6" in page.locator(".reading").inner_text(), "Scene 6 of 6")

        # ── B06: Ask History — explicit chooser, no default, locked composer ─
        page.locator("button.ask").click()
        page.wait_for_selector(".tutor", timeout=10000)
        page.wait_for_selector(".tutor .guides button", timeout=10000)
        page.wait_for_timeout(300)

        pressed_before = page.locator('.tutor .guides button[aria-pressed="true"]').count()
        input_disabled_before = page.locator('.tutor input[aria-label="Ask your tutor"]').is_disabled()
        record("B06_no_persona_preselected", pressed_before == 0, pressed_before)
        record("B06_composer_disabled_until_persona_picked", input_disabled_before, input_disabled_before)
        page.screenshot(path=str(SHOTS / "03_ask_history_persona_chooser.png"), full_page=False)

        # Select Jijamata and confirm input enables (do NOT spam LLM)
        page.locator('.tutor .guides button:has-text("Jijamata")').click()
        page.wait_for_timeout(200)
        input_enabled_after = not page.locator('.tutor input[aria-label="Ask your tutor"]').is_disabled()
        record("B06_composer_enabled_after_selecting_jijamata", input_enabled_after, input_enabled_after)

        # Close Ask History, open Global AI & check neutral guide + live greeting contrast
        page.locator('.tutor button[aria-label="Close chat"]').click()
        page.wait_for_timeout(200)
        page.locator('header.mast button:has-text("Global AI")').click()
        page.wait_for_selector(".tutor", timeout=10000)
        has_history_picker_in_global = page.locator(".tutor .guides").count() > 0
        record("B07_global_ai_no_history_picker", not has_history_picker_in_global, not has_history_picker_in_global)

        # Send local greeting "hii" (zero Groq quota!) & verify high-contrast light-on-dark bubble
        page.fill('.tutor input[aria-label="Ask your tutor"]', "hii")
        page.click('.tutor button[aria-label="Send"]')
        page.wait_for_selector(".tutor .turns article:nth-of-type(2)", timeout=30000)
        page.wait_for_timeout(800)

        contrast = page.evaluate("""() => {
            const arts = [...document.querySelectorAll('.tutor .turns article')];
            const bot = arts.reverse().find(a => !a.classList.contains('mine'));
            if (!bot) return null;
            const p = bot.querySelector('p, span') || bot;
            const ps = getComputedStyle(p);
            const bs = getComputedStyle(bot);
            return { color: ps.color, bg: bs.backgroundColor, text: bot.innerText.slice(0, 140) };
        }""")
        # Verify NOT dark-on-dark (#0f172a = rgb(15, 23, 42))
        not_dark_on_dark = bool(contrast) and contrast["color"] not in ("rgb(15, 23, 42)", "rgb(0, 0, 0)", "rgb(17, 24, 39)")
        record("B07_global_ai_high_contrast_text", not_dark_on_dark, contrast)
        page.screenshot(path=str(SHOTS / "04_global_ai_contrast.png"), full_page=False)
        page.locator('.tutor button[aria-label="Close chat"]').click()

        # ── B05: History Chapter 18 (15 scenes, legacy draft pill + pending) ─
        page.goto(f"{BASE}/subjects/history/chapters/history_chapter_18", wait_until="networkidle")
        page.wait_for_selector(".strip button", timeout=15000)
        ch18_thumbs = page.locator(".strip button").count()
        record("B05_ch18_15_scenes", ch18_thumbs == 15, ch18_thumbs)
        has_legacy_pill = page.locator(".legacy-pill").count() > 0
        record("B05_ch18_s01_legacy_draft_pill", has_legacy_pill, has_legacy_pill)
        page.locator(".strip button").nth(14).click()
        page.wait_for_timeout(300)
        pending_txt = page.locator(".stage").inner_text()
        record("B05_ch18_s15_honest_pending", "illustration pending" in pending_txt.lower(), pending_txt.replace("\n", " ")[:120])
        page.screenshot(path=str(SHOTS / "05_history_ch18_pending.png"), full_page=False)

        # ── B10: Mobile 390x844 overflow check ───────────────────────────────
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{BASE}/subjects/history/chapters/history_chapter_01", wait_until="networkidle")
        page.wait_for_selector(".player .stage", timeout=15000)
        page.wait_for_timeout(400)
        ov1 = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })")
        record("B10_mobile_ch01_no_overflow", ov1["sw"] <= ov1["iw"] + 1, ov1)
        page.screenshot(path=str(SHOTS / "06_mobile_ch01_390x844.png"), full_page=False)

        # ── B11: Sign out & Faculty review honest asset counts (DO NOT approve!)
        page.set_viewport_size({"width": 1440, "height": 900})
        page.click('button[aria-label="Sign out"]')
        page.wait_for_url("**/login**", timeout=15000)
        page.goto(f"{BASE}/login?portal=faculty", wait_until="networkidle")
        page.fill('input[autocomplete="username"]', "faculty")
        page.fill('input[autocomplete="current-password"]', "Faculty@123")
        page.click('button[type="submit"]')
        page.wait_for_url("**/faculty**", timeout=15000)
        page.wait_for_timeout(1200)
        summary = page.locator("summary:has-text('Review chapter tests')")
        if summary.count() > 0:
            summary.first.click()
            page.wait_for_timeout(400)
            page.select_option('select[aria-label="Review chapter"]', "history_chapter_01")
            page.wait_for_timeout(600)
            fac_txt = page.locator("details:has-text('Review chapter tests')").first.inner_text()
            record(
                "B11_faculty_review_honest_asset_counts",
                "6/6 new 16:9" in fac_txt and "EN audio: 6/6" in fac_txt and "HI audio: 0/6" in fac_txt and "10 MCQs" in fac_txt,
                fac_txt.replace("\n", " ")[:220],
            )
            page.screenshot(path=str(SHOTS / "07_faculty_review_assets.png"), full_page=False)
        else:
            record("B11_faculty_review_honest_asset_counts", False, "Review chapter tests summary not found on /faculty")

        browser.close()

    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = len(checks) - passed
    report = {
        "schema_version": "2.0",
        "base_url": BASE,
        "summary": {
            "total": len(checks),
            "passed": passed,
            "failed": failed,
            "console_errors": len(console_errors),
            "failed_requests": len(failed_requests),
        },
        "checks": checks,
        "console_errors": console_errors[:20],
        "failed_requests": failed_requests[:20],
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    if console_errors:
        print("CONSOLE_ERRORS:", console_errors[:5])
    if failed_requests:
        print("FAILED_REQUESTS:", failed_requests[:5])


if __name__ == "__main__":
    main()
