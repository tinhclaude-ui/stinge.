"""Clicks through the page's live mode against tests/mock-api.js (no Supabase).

Usage (from the repo root): python3 tests/test_live_ui.py
Needs: Python with Playwright and Chromium.
"""
import http.server, threading, functools, os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOCK = open(os.path.join(ROOT, "tests", "mock-api.js")).read()
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/index.html"

passed = failed = 0
def check(name, cond, detail=""):
    global passed, failed
    if cond: passed += 1; print("  PASS", name)
    else: failed += 1; print("  FAIL", name, "->", detail)

with sync_playwright() as p:
    b = p.chromium.launch()
    def page(qs="", mock=True, clock=False):
        pg = b.new_page(viewport={"width": 1100, "height": 950})
        if clock: pg.clock.install()
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/supabase.js", lambda r: r.fulfill(status=200, content_type="text/javascript", body="window.supabase={createClient(){return {}}}"))
        if mock == "real-config":
            pg.route("**/js/api.js", lambda r: r.fulfill(status=200, content_type="text/javascript", body=MOCK))
        elif mock:
            pg.route("**/js/api.js", lambda r: r.fulfill(status=200, content_type="text/javascript", body=MOCK))
            pg.route("**/js/config.js", lambda r: r.fulfill(status=200, content_type="text/javascript", body='window.STINGE_CONFIG={url:"https://example.supabase.co",anonKey:"test",live:true};'))
        else: pg.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
        pg.goto(BASE + qs); pg.wait_for_timeout(400)
        return pg, errs

    print("Offline demo still works without a config")
    pg, errs = page(mock=False)
    check("demo gate shows the DEMO-BOS hint", pg.is_visible("text=Use the code DEMO-BOS"))
    check("no sign-in form in demo", not pg.is_visible("#signForm"))
    check("no errors", not errs, errs)

    print("Repo's config.js (live: false) gives everyone the demo")
    pg, errs = page(mock="real-config")
    check("demo gate with DEMO-BOS", pg.is_visible("text=Use the code DEMO-BOS"))
    check("no email sign-in", not pg.is_visible("#signForm"))
    check("no extra screening: only the code box", not pg.is_visible("#tos") and not pg.is_visible("#rf") and not pg.is_visible("#acc"))
    pg.fill("#code", "WRONG"); pg.click("#gateForm button[type=submit]"); pg.wait_for_timeout(100)
    check("wrong code still refused", "DEMO-BOS" in pg.inner_text("#gateErr") and not pg.is_visible("#app"))
    pg.fill("#code", "demo-bos"); pg.press("#code", "Enter"); pg.wait_for_timeout(300)
    check("DEMO-BOS (any case, Enter key) goes straight in", pg.is_visible("#app") and pg.is_visible("#roleSel"))
    check("starts as founder", pg.input_value("#roleSel") == "founder")
    check("no errors", not errs, errs)

    print("Signed out")
    pg, errs = page("?signedin=0", clock=True)
    check("email sign-in form shows", pg.is_visible("#signForm"))
    pg.fill("#sEmail", "nope"); pg.click("#signForm button[type=submit]"); check("bad email rejected", "valid email" in pg.inner_text("#signMsg"))
    pg.fill("#sEmail", "tinh@example.com"); pg.click("#signForm button[type=submit]"); pg.wait_for_timeout(100)
    check("link sent message", "Check your email" in pg.inner_text("#signMsg"))
    check("Didn't get an email? row shows", pg.is_visible("#resendRow") and "Didn't get an email?" in pg.inner_text("#resendRow"))
    check("Resend waits 60s first", pg.is_disabled("#resendBtn") and "60s" in pg.inner_text("#resendWait"))
    check("Resend is blue", pg.eval_on_selector("#resendBtn", "e=>getComputedStyle(e).color") != "")
    pg.clock.run_for(61000); pg.wait_for_timeout(50)
    check("Resend enabled after a minute", not pg.is_disabled("#resendBtn"))
    pg.click("#resendBtn"); pg.wait_for_timeout(100)
    check("resend sends a new link", "New link sent" in pg.inner_text("#signMsg") and pg.is_disabled("#resendBtn"))
    check("no errors", not errs, errs)

    print("Signed in, no profile yet (joining)")
    pg, errs = page("?profile=0")
    check("join form shows with name field", pg.is_visible("#gateForm") and pg.is_visible("#jName"))
    check("demo hint hidden", not pg.is_visible("text=Use the code DEMO-BOS"))
    pg.fill("#jName", "Tinh Nguyen"); pg.fill("#code", "WRONG-1"); pg.check("#tos"); pg.click("#gateForm button[type=submit]"); pg.wait_for_timeout(150)
    check("server error shown", "not valid" in pg.inner_text("#gateErr"), pg.inner_text("#gateErr"))
    pg.fill("#code", "STG-JOIN1234"); pg.click("#gateForm button[type=submit]"); pg.wait_for_timeout(500)
    check("joined and app opened", pg.is_visible("#app") and not pg.is_visible("#gate"))
    check("no errors", not errs, errs)

    print("Signed in as a founder (admin)")
    pg, errs = page()
    check("app opens", pg.is_visible("#app"))
    check("role picker hidden", not pg.is_visible("#roleSel"))
    check("meter from server", pg.inner_text("#meter").startswith("10 of 10"))
    check("first real investor shown", pg.inner_text(".profile h2") == "Real Angel One", pg.inner_text(".profile h2"))
    check("admin reset visible (from database)", pg.is_visible("#resetProf"))
    pg.click("#like"); pg.wait_for_timeout(300)
    check("mutual like -> match pop-up", pg.is_visible("#overlay"))
    check("meter counts down", pg.inner_text("#meter").startswith("9 of 10"))
    pg.click("#ovGo"); pg.wait_for_timeout(300)
    check("chat opens for the match", pg.inner_text("#chat h2") == "Real Angel One")
    for t in ["Hi! Thanks for the like, we are building Stinge.", "We have 20 founders signed up for the pilot.", "Would love your take on our investor side."]:
        pg.fill("#sText", t); pg.click("#sForm button"); pg.wait_for_timeout(200)
    check("messages appear (mine and theirs)", len(pg.query_selector_all("#msgs .msg")) == 6, len(pg.query_selector_all("#msgs .msg")))
    check("coffee unlocked", pg.is_visible("#cForm"))
    pg.select_option("#cWhere", "video"); pg.click("#cMo"); pg.keyboard.type("1/5/20271030"); pg.click("#cForm button"); pg.wait_for_timeout(250)
    check("coffee request shows as waiting", "Coffee chat requested" in pg.inner_text("#chat"))
    pg.click("[data-rs]"); pg.wait_for_timeout(100)
    check("reschedule form is prefilled", pg.input_value("#cMo") == "01" and pg.input_value("#cDa") == "05" and pg.input_value("#cWhere") == "video")
    pg.fill("#cDa", "07"); pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(300)
    cs = pg.evaluate("window.__mock.coffee.map(c=>c.status)")
    check("reschedule cancels old, sends new", cs == ["cancelled", "pending"], cs)
    check("new time shown", "Jan 7" in pg.inner_text("#chat"))
    pg.evaluate("window.__mock.coffee[1].requested_by='u-inv1'")
    pg.click("[data-t=discover]"); pg.click("[data-t=matches]"); pg.evaluate("window.__test_m=1")
    pg.fill("#sText", "Checking in about the coffee chat time."); pg.click("#sForm button"); pg.wait_for_timeout(300)
    check("their request shows Accept and Suggest another time", pg.is_visible("[data-cf=accepted]") and pg.is_visible("[data-rs]"))
    pg.click("[data-rs]"); check("form says Suggest another time", "Suggest another time" in pg.inner_text("#cForm"))
    pg.fill("#cDa", "09"); pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(300)
    cs = pg.evaluate("window.__mock.coffee.map(c=>c.status)")
    check("suggesting declines theirs and sends mine", cs[1:] == ["declined", "pending"], cs)
    pg.click("[data-cx]"); check("cancel asks for a second tap", pg.evaluate("window.__mock.coffee[2].status") == "pending")
    pg.click("[data-cx]"); pg.wait_for_timeout(300)
    check("cancel works", pg.evaluate("window.__mock.coffee[2].status") == "cancelled" and pg.is_visible("#cForm"))
    pg.click("#unmBtn"); pg.click("#unmRep"); pg.click("#repWhy [data-v=spam]"); pg.fill("#repTxt", "Test report"); pg.click("#repForm button[type=submit]"); pg.wait_for_timeout(300)
    check("unmatch + report sent", pg.evaluate("window.__mock.reports.length") == 1 and pg.evaluate("window.__mock.matches[0].ended") is True)
    check("match gone", pg.inner_text("#mCount") == "")
    pg.click("[data-t=invites]")
    check("used invite is green", "given" in (pg.get_attribute("#codes div >> nth=1", "class") or ""))
    pg.click("[data-t=settings]"); pg.wait_for_timeout(300)
    check("signed in as email shown", pg.inner_text("#liveEmail") == "tinh@example.com")
    check("password box hidden", not pg.is_visible("#pwForm"))
    check("admin sees live report", "Spam" in pg.inner_text("#repList"), pg.inner_text("#repList"))
    pg.fill("#pf_raise", "2000000"); pg.click("#pfSave"); pg.wait_for_timeout(150)
    check("demo-side check still catches a $2M raise", "between $50 and $1M" in pg.inner_text("#pfMsg"))
    pg.fill("#pf_raise", "150000"); pg.click("#pfSave"); pg.wait_for_timeout(150)
    check("startup saved to server", pg.evaluate("window.__mock.startup.raise_amount") == 150000)
    pg.fill("#pp_title", "Founder & CEO"); pg.click("#ppForm button[type=submit]"); pg.wait_for_timeout(150)
    check("profile saved to server", pg.evaluate("window.__mock.me.title") == "Founder & CEO")
    pg.click("[data-t=discover]"); pg.click("#resetProf"); pg.click("#resetProf"); pg.wait_for_timeout(400)
    check("admin reset clears swipes on server", pg.evaluate("window.__mock.swipes.length") == 0 and pg.inner_text("#meter").startswith("10 of 10"))
    pg.click("[data-t=settings]"); pg.click("#signOut"); pg.wait_for_timeout(500)
    check("sign out returns to email sign-in", pg.is_visible("#signForm"))
    check("no errors", not errs, errs)

srv.shutdown()
print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
