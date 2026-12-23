"""Checks the Listen button on How it works, using a fake speech engine.

Usage (from the repo root): python3 tests/test_listen.py
"""
import http.server, threading, functools, os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/index.html"

# Fake speech: records what would be said, speaks each line in 300 ms.
FAKE = """(()=>{window.__said=[];const q=[];let cur=null,timer=null;
function next(){cur=q.shift();if(!cur)return;window.__said.push(cur.text);cur.onstart&&cur.onstart();timer=setTimeout(()=>{const c=cur;cur=null;c.onend&&c.onend();next()},300)}
window.SpeechSynthesisUtterance=function(t){this.text=t};
Object.defineProperty(window,"speechSynthesis",{configurable:true,value:{getVoices:()=>[{name:"Samantha",lang:"en-US"}],speak(u){q.push(u);if(!cur)next()},cancel(){q.length=0;clearTimeout(timer);cur=null}}});})()"""

passed = failed = 0
def check(name, cond, detail=""):
    global passed, failed
    if cond: passed += 1; print("  PASS", name)
    else: failed += 1; print("  FAIL", name, "->", detail)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 390, "height": 844}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
    pg.goto(BASE); pg.wait_for_timeout(300)
    pg.fill("#code", "DEMO-BOS"); pg.check("#tos"); pg.click("#gateForm button[type=submit]"); pg.wait_for_timeout(300)
    check("Listen button shows on How it works", pg.is_visible("#listenBtn") and "Listen" in pg.inner_text("#listenBtn"))
    pg.click("#listenBtn"); pg.wait_for_timeout(450)
    check("button turns into Stop", "Stop" in pg.inner_text("#listenBtn") and pg.get_attribute("#listenBtn", "aria-pressed") == "true")
    check("step 1 highlighted while read", pg.eval_on_selector_all("#about .steps li", "ls=>ls.map(l=>l.classList.contains('reading'))") == [True, False, False, False, False])
    pg.screenshot(path="/tmp/listen.png")
    pg.wait_for_timeout(1700)
    said = pg.evaluate("window.__said")
    check("reads title then all 5 steps in order", len(said) == 6 and said[0] == "How Pour works." and said[1].startswith("Step 1. Receive an invite.") and said[5].startswith("Step 5. Meet for coffee."), said)
    check("reads the full step text", "meet the people building what's next" in said[1] and "Voila!" in said[5])
    check("says Pour so voices don't stumble on Pourr", all("Pourr" not in x for x in said) and "Someone on Pour thinks" in said[1])
    check("goes back to Listen when done", "Listen" in pg.inner_text("#listenBtn") and not pg.query_selector("#about .steps li.reading"))
    pg.click("#listenBtn"); pg.wait_for_timeout(450); pg.click("#listenBtn"); pg.wait_for_timeout(700)
    check("Stop stops it", len(pg.evaluate("window.__said")) == 8 and "Listen" in pg.inner_text("#listenBtn"))
    pg.click("#listenBtn"); pg.wait_for_timeout(450); pg.click("[data-t=discover]"); pg.wait_for_timeout(700)
    check("leaving the tab stops it", len(pg.evaluate("window.__said")) == 10)
    check("no errors", not errs, errs)
    # Browser with no speech: button stays hidden
    pg2 = b.new_page(); pg2.add_init_script("Object.defineProperty(window,'speechSynthesis',{configurable:true,value:undefined});delete window.speechSynthesis;delete window.SpeechSynthesisUtterance")
    pg2.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
    pg2.goto(BASE); pg2.wait_for_timeout(300)
    pg2.fill("#code", "DEMO-BOS"); pg2.check("#tos"); pg2.click("#gateForm button[type=submit]"); pg2.wait_for_timeout(300)
    check("hidden where speech isn't supported", not pg2.is_visible("#listenBtn"))
srv.shutdown()
print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
