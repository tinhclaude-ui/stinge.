"""Clicks through coffee chats in the offline demo, as a founder and as an investor.

Usage (from the repo root): python3 tests/test_coffee_demo.py
"""
import http.server, threading, functools, os, sys, datetime
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/index.html"
NEXT = datetime.date.today().year + 1

passed = failed = 0
def check(name, cond, detail=""):
    global passed, failed
    if cond: passed += 1; print("  PASS", name)
    else: failed += 1; print("  FAIL", name, "->", detail)

def run(b, role):
    print(f"As {'an' if role == 'investor' else 'a'} {role}")
    pg = b.new_page(viewport={"width": 1100, "height": 950}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    # Count chime notes: wrap the browser's audio so the test can see sounds start.
    pg.add_init_script("""(()=>{window.__notes=0;const A=window.AudioContext;window.AudioContext=class extends A{createOscillator(){const o=super.createOscillator();const st=o.start.bind(o);o.start=(...a)=>{window.__notes++;return st(...a)};return o}createBufferSource(){const b=super.createBufferSource();const st=b.start.bind(b);b.start=(...a)=>{window.__sips=(window.__sips||0)+1;return st(...a)};return b}}})()""")
    pg.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
    pg.goto(BASE); pg.wait_for_timeout(300)
    pg.fill("#code", "DEMO-BOS")
    if role == "investor": pg.check("#ri"); pg.check("#acc")
    pg.check("#tos"); pg.click("#gateForm button[type=submit]"); pg.wait_for_timeout(300)
    check("lands on How it works", pg.get_attribute("[data-t=about]", "aria-selected") == "true" and pg.is_visible("#about"))
    check("How it works is the first tab", pg.eval_on_selector_all("nav.tabs button", "bs=>bs[0].dataset.t") == "about")
    pg.click("[data-t=discover]"); pg.wait_for_timeout(150)
    # Report from Discover
    first = pg.inner_text(".profile h2")
    pg.click("#repCard"); pg.wait_for_timeout(100)
    check("report pop-up opens", pg.is_visible("#repPop") and "Tell us what happened" in pg.inner_text("#repPop"))
    labels = pg.eval_on_selector_all("#rpWhy button", "bs=>bs.map(b=>b.textContent)")
    check("report reasons listed", all(x in labels for x in ["Harassment", "Inappropriate language", "False information", "Fake profile", "Scam or asked for money", "Spam", "Something else"]), labels)
    pg.click("#rpForm button[type=submit]")
    check("must pick a reason", "Pick what happened" in pg.inner_text("#rpMsg") and pg.is_visible("#repPop"))
    pg.click("#rpCancel"); check("cancel closes it", not pg.is_visible("#repPop") and pg.inner_text(".profile h2") == first)
    pg.click("#repCard"); pg.click("#rpWhy [data-v=inappropriate_language]"); pg.fill("#rpTxt", "Test report")
    pg.click("#rpForm button[type=submit]"); pg.wait_for_timeout(150)
    check("report sent and that profile is hidden", not pg.is_visible("#repPop") and pg.inner_text(".profile h2") != first and "Thanks for telling us" in pg.inner_text("#toast"))
    for _ in range(9):
        pg.click("#like"); pg.wait_for_timeout(150)
        if pg.is_visible("#overlay"): break
    check("got a match", pg.is_visible("#overlay"))
    check("match plays the chime", pg.evaluate("window.__notes") >= 4, pg.evaluate("window.__notes"))
    check("no slurp on a match", not pg.evaluate("window.__sips"))
    pg.evaluate("window.__notes=0")
    pg.click("#ovGo"); pg.wait_for_timeout(200)
    t = pg.inner_text("#chat")
    check("coffee locked before chatting", "almost there" in t and not pg.is_visible("#cForm"))
    pg.click("#repBtn"); check("report from chat shows Also unmatch", pg.is_visible("#rpUnm"))
    pg.click("#rpWhy [data-v=harassment]"); pg.click("#rpForm button[type=submit]"); pg.wait_for_timeout(150)
    check("report without unmatch keeps the chat", pg.is_visible("#sText") and "Our team will review it" in pg.inner_text("#toast"))
    for m in ["Hi there, thanks so much for the like!", "Would love to hear what you look for.", "Happy to share more details anytime."]:
        pg.fill("#sText", m); pg.click("#sForm button"); pg.wait_for_timeout(1500)
    check("coffee unlocks after 3 real messages each", pg.is_visible("#cForm"))

    # Bad dates are caught
    def setd(mo, da, yr, hr, mi):
        for i, v in zip(["#cMo", "#cDa", "#cYr", "#cHr", "#cMi"], [mo, da, yr, hr, mi]): pg.fill(i, v)
    pg.click("#cForm button[type=submit]"); check("empty date refused", "Fill in" in pg.inner_text("#cErr"))
    setd("02", "30", str(NEXT), "10", "00"); pg.click("#cForm button[type=submit]")
    check("Feb 30 refused", "doesn't exist" in pg.inner_text("#cErr"))
    for i in ["#cMo", "#cDa", "#cYr", "#cHr", "#cMi"]: pg.fill(i, "")
    pg.click("#cMo"); pg.keyboard.type("1/1/2020")
    check("past date pops up right away", pg.is_visible("#cPast") and "This date has passed already. Did you mean another date?" in pg.inner_text("#cPast"), pg.inner_text("#cPast"))
    check("date boxes turn red", "bad" in pg.get_attribute("#cForm .dt", "class"))
    pg.keyboard.type("1000"); pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(100)
    check("past date can't be sent", pg.is_visible("#cForm") and pg.is_visible("#cPast") and "Coffee chat requested" not in pg.inner_text("#chat"))
    pg.fill("#cYr", str(NEXT)); pg.dispatch_event("#cYr", "input")
    check("pop-up goes away once fixed", not pg.is_visible("#cPast") and "bad" not in pg.get_attribute("#cForm .dt", "class"))
    t = datetime.date.today()
    setd(f"{t.month:02d}", f"{t.day:02d}", str(t.year), "12", "01"); pg.select_option("#cAp", "AM")
    check("earlier today says the time has passed", "This time has passed already" in pg.inner_text("#cPast"), pg.inner_text("#cPast"))
    setd("13", "01", str(NEXT), "10", "00"); pg.click("#cForm button[type=submit]")
    check("month 13 refused", "doesn't look right" in pg.inner_text("#cErr"))

    # Typing jumps box to box
    for i in ["#cMo", "#cDa", "#cYr", "#cHr", "#cMi"]: pg.fill(i, "")
    pg.click("#cMo"); pg.keyboard.type(f"3/14/{NEXT}0230")
    check("typing jumps to the next box", pg.evaluate("document.activeElement.id") == "cAp" and pg.input_value("#cMo") == "03")

    # Request, then auto-accept
    pg.select_option("#cWhere", "coworking"); pg.select_option("#cAp", "PM")
    pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(200)
    t = pg.inner_text("#chat")
    check("request shows place and time", "Coffee chat requested" in t and "coworking" in t.lower() and "Mar 14" in t and "2:30" in t, t[-250:])
    check("Matches list says requested while waiting", "Coffee chat requested" in pg.inner_text("#mlist"))
    pg.wait_for_timeout(4300)
    check("accepted after a few seconds", "said yes" in pg.inner_text("#chat") and "accepted your coffee chat" in pg.inner_text("#toast"))
    check("Matches list says set once accepted", "Coffee chat set" in pg.inner_text("#mlist"))
    check("accepted box turns coffee-colored", "yes" in pg.get_attribute("#chat .coffee", "class"))
    check("slurp played when accepted", (pg.evaluate("window.__sips") or 0) >= 1, pg.evaluate("window.__sips"))
    check("no chime when accepted", pg.evaluate("window.__notes") <= 1, pg.evaluate("window.__notes"))
    check("confetti shows", pg.query_selector("#confetti") is not None)
    pg.screenshot(path="/tmp/celebrate.png")
    pg.wait_for_timeout(3000)
    check("confetti clears itself", pg.query_selector("#confetti") is None)

    # Reschedule
    pg.click("[data-rs]"); pg.wait_for_timeout(100)
    check("reschedule form prefilled", pg.input_value("#cMo") == "03" and pg.input_value("#cDa") == "14" and pg.input_value("#cHr") == "02" and pg.input_value("#cAp") == "PM")
    pg.click("#cForm button[type=submit]"); check("same time refused", "same time" in pg.inner_text("#cErr"))
    pg.click("#rsKeep"); check("keep plan goes back", "said yes" in pg.inner_text("#chat"))
    pg.click("[data-rs]"); pg.fill("#cDa", "15"); pg.select_option("#cWhere", "video"); pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(200)
    t = pg.inner_text("#chat")
    check("new time sent, waiting again", "Coffee chat requested" in t and "Mar 15" in t and "Video call" in t)
    pg.wait_for_timeout(4300); check("re-accepted", "said yes" in pg.inner_text("#chat"))

    # Leaving and coming back keeps it
    pg.click("[data-t=discover]"); pg.click("[data-t=matches]"); pg.wait_for_timeout(100)
    pg.click("#mlist button"); pg.wait_for_timeout(100)
    check("still set after switching tabs", "said yes" in pg.inner_text("#chat") and "Mar 15" in pg.inner_text("#chat"))

    # Cancel
    pg.click("[data-cx]"); check("first tap asks again", "Tap again" in pg.inner_text("[data-cx]") and "said yes" in pg.inner_text("#chat"))
    pg.click("[data-cx]"); pg.wait_for_timeout(150)
    check("cancelled, can ask again", pg.is_visible("#cForm") and "cancelled" in pg.inner_text("#toast").lower())

    # Cancel while still waiting stops the auto-accept
    setd("04", "01", str(NEXT), "09", "00"); pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(150)
    pg.click("[data-cx]"); pg.click("[data-cx]"); pg.wait_for_timeout(4500)
    check("cancelled request is not accepted later", pg.is_visible("#cForm") and "said yes" not in pg.inner_text("#chat"))

    # Unmatch with an open coffee chat
    setd("04", "02", str(NEXT), "09", "00"); pg.click("#cForm button[type=submit]"); pg.wait_for_timeout(4500)
    pg.click("#unmBtn"); pg.click("#unmYes"); pg.wait_for_timeout(200)
    check("unmatch removes the match and its coffee chat", "said yes" not in pg.inner_text("#tab-matches" if pg.query_selector("#tab-matches") else "#matches"))
    check("no errors", not errs, errs)

with sync_playwright() as p:
    b = p.chromium.launch()
    run(b, "founder"); run(b, "investor")
srv.shutdown()
print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
