"""Browser integration. Only run against the temporary verification SQLite copy."""
import json, time, os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

out = Path("reports/SUBMISSION_PHASE1")
base = "http://127.0.0.1:3000"
assert os.environ.get("PHASE1_TEST_COPY") == "yes"
events = json.loads((out/"browser.json").read_text()) if os.environ.get("CHECK") in ("faculty","extras") else []
def capture(page, name):
    page.wait_for_timeout(380)
    state = page.evaluate("""() => ({overflow:document.documentElement.scrollWidth>innerWidth, broken:[...document.images].filter(i=>i.complete && !i.naturalWidth).map(i=>i.src)})""")
    events.append([name,page.url,state])
    page.screenshot(path=out/"screenshots"/(name+".png"),full_page=True)
    (out/"browser.json").write_text(json.dumps(events,indent=2),encoding="utf8")
    print(name,state,flush=True)

def login(role):
    page = browser.new_page(viewport={"width":1440,"height":900})
    page.set_default_timeout(25000)
    page.on("pageerror",lambda e:events.append(["exception",str(e)[:300]]))
    page.on("response",lambda r:events.append([r.status,r.url]) if r.status>=400 else None)
    page.goto(base+"/login?portal="+role)
    page.get_by_text("Use Demo Account",exact=False).wait_for()
    if role=="student" and os.environ.get("CHECK")!="extras": capture(page,"login")
    page.get_by_text("Use Demo Account",exact=False).click()
    page.locator('button[type="submit"]').click()
    page.wait_for_url("**/"+("faculty" if role=="faculty" else "student/dashboard"))
    return page

def goto(p,path):
    p.goto(base+path)
    p.wait_for_load_state("networkidle")

def send(p,q):
    p.wait_for_timeout(600)
    p.get_by_label("Ask your tutor").fill(q)
    with p.expect_response("**/api/v2/chat",timeout=55000) as pending:
        p.get_by_label("Ask your tutor").press("Enter")
    response=pending.value
    assert response.ok,(response.status,response.text()[:300])
    p.wait_for_timeout(700)
    return response.json()

def student(p):
    p.locator('[aria-label="Textbook shelf"] a').first.wait_for()
    capture(p,"dashboard")
    books=p.locator('[aria-label="Textbook shelf"] a').evaluate_all("els=>els.map(e=>e.pathname)")
    assert len(books)==8
    for path in books:
        goto(p,path)
        p.get_by_label("Search chapters").wait_for()
        capture(p,path.split("/")[-1])
    goto(p,"/subjects/mathematics")
    p.get_by_text("Chat with Entire",exact=False).click()
    p.get_by_text("Start Learning Session").wait_for()
    capture(p,"persona")
    p.get_by_text("Start Learning Session").click()
    p.wait_for_url("**/chat/**")
    expect(p.get_by_label("Ask your tutor")).to_be_visible()
    r=send(p,"Find the hypotenuse if the legs are 6 cm and 8 cm")
    assert r["mode"]=="verified_math",r
    expect(p.get_by_role("img",name="Right triangle",exact=False)).to_be_visible()
    capture(p,"maths")
    p.reload()
    expect(p.get_by_role("img",name="Right triangle",exact=False)).to_be_visible()
    p.get_by_title("Collapse sidebar").click()
    capture(p,"collapsed")
    p.get_by_title("Open conversation history").click()
    r=send(p,"Hello")
    assert r["error_code"]=="GROQ_NOT_CONFIGURED" and not r["citations"]
    capture(p,"unconfigured")
    goto(p,"/subjects/mathematics/chapters/mathematics_chapter_02")
    expect(p.get_by_text("of ",exact=False).first).to_be_visible()
    capture(p,"revision")
    p.locator("#revision button").first.click()
    p.get_by_text("Save flashcard").click()
    p.get_by_text("Number practice").click()
    capture(p,"quiz")
    goto(p,"/chat/history_chapter_04?persona=shivaji_maharaj")
    r=send(p,"What is this chapter about?")
    assert r["citations"],r
    capture(p,"chapter-chat")
    goto(p,"/chat/subject/history?persona=shivaji_maharaj")
    r=send(p,"Show a timeline")
    assert any(b["type"]=="timeline" for b in r["blocks"]),r
    capture(p,"timeline")
    for w,h in [(390,844),(820,1050)]:
        p.set_viewport_size({"width":w,"height":h})
        capture(p,"chat-"+str(w))
        assert p.get_by_label("Send",exact=True).bounding_box()["x"] < w
    p.set_viewport_size({"width":390,"height":844})
    goto(p,"/student/dashboard")
    capture(p,"mobile")

def assessment(f,s):
    capture(f,"faculty")
    goto(f,"/faculty/upload")
    capture(f,"upload")
    goto(f,"/faculty/assessments")
    name="Practice "+str(int(time.time()))
    f.get_by_placeholder("Enter question prompt...").fill("How many sides does a triangle have?")
    f.get_by_placeholder("Option A").fill("Three")
    f.get_by_placeholder("Option B").fill("Four")
    f.get_by_text("Save Question",exact=True).click()
    f.get_by_text("Question saved",exact=False).wait_for()
    f.get_by_role("checkbox",name="How many sides",exact=False).first.check()
    f.locator("select").filter(has=f.locator('option[value="cls_demo_std10"]')).select_option("cls_demo_std10")
    f.get_by_placeholder("Assessment Title").fill(name)
    capture(f,"assessment")
    f.get_by_text("Create & Publish Version",exact=True).click()
    f.get_by_text(name,exact=True).wait_for()
    goto(s,"/student/dashboard")
    s.get_by_text(name,exact=True).locator("../..").get_by_role("link").click()
    s.get_by_text("Three",exact=True).first.click()
    s.get_by_text("Submit Assessment",exact=False).click()
    s.locator("strong").filter(has_text="submitted").wait_for()
    capture(s,"submitted")
    f.get_by_text(name,exact=True).locator("../..").get_by_text("Inspect Submissions").click()
    f.get_by_label("Feedback",exact=True).fill("Correct. Now compare a triangle and a quadrilateral.")
    f.get_by_placeholder("Reason for grading").fill("Verified the answer against the key")
    capture(f,"grade")
    f.get_by_text("Save grades").click()
    f.get_by_text("Release Result").click()
    f.get_by_text("Result verified",exact=False).wait_for()
    s.reload()
    expect(s.get_by_text("Final Score: 2/2",exact=False)).to_be_visible()
    capture(s,"released")
    f.set_viewport_size({"width":390,"height":844})
    goto(f,"/faculty")
    capture(f,"faculty-mobile")

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True)
    s=login("student")
    try:
        if os.environ.get("CHECK")=="extras":
            goto(s,"/chat/subject/geography")
            send(s,"Draw a wind and pressure map")
            s.get_by_label("Land pressure").press("End")
            capture(s,"weather")
            goto(s,"/chat/subject/science_2")
            send(s,"Draw an animal cell diagram")
            capture(s,"cell")
            goto(s,"/chat/subject/history")
            def fixture(route):
                route.fulfill(json=dict(conversation_id="fixture",message_id="fixture",speaker_persona_id="shivaji_maharaj",
                    mode="general_knowledge",model_provider="fixture",status="completed",actions=[],citations=[],
                    blocks=[dict(type="text",payload=dict(markdown="**TEST FIXTURE · Rendering only**\n\n1. स्वराज्य\n2. स्वतंत्रता\n\n| Term | Meaning |\n| --- | --- |\n| Swaraj | Self-rule |\n\n**Equation** c² = a² + b²"))]))
            s.route("**/api/v2/chat",fixture)
            s.route("**/api/v2/conversations/fixture",lambda r:r.fulfill(json=dict(subject_id="history",conversation_id="fixture",persona_id="shivaji_maharaj",messages=[dict(message_id="fixture",role="assistant",content="**TEST FIXTURE · Rendering only**\n\n1. स्वराज्य\n2. स्वतंत्रता\n\n| Term | Meaning |\n| --- | --- |\n| Swaraj | Self-rule |\n\n**Equation** c² = a² + b²")])))
            send(s,"Rendering fixture")
            expect(s.locator("table")).to_be_visible()
            capture(s,"formatted-fixture")
        if "student" in os.environ.get("CHECK","student faculty"): student(s)
        if "faculty" in os.environ.get("CHECK","student faculty"): assessment(login("faculty"),s)
    finally:
        for ctx in browser.contexts:
            for p in ctx.pages:
                print(p.url,p.locator("body").inner_text()[-300:])
        (out/"browser.json").write_text(json.dumps(events,indent=2),encoding="utf8")
        browser.close()
