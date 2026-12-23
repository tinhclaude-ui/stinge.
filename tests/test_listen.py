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
    pg.route("**/sounds/how-it-works.mp3", lambda r: r.fulfill(status=404, body=""))
    print("Recording missing: the device voice reads it")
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
    print("With the recording")
    pg3 = b.new_page(viewport={"width": 390, "height": 844}); errs3 = []
    pg3.on("pageerror", lambda e: errs3.append(str(e)))
    pg3.add_init_script(FAKE + ";(()=>{const A=window.Audio;window.Audio=function(src){const a=new A(src);window.__aud=a;return a}})()")
    pg3.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
    pg3.goto(BASE); pg3.wait_for_timeout(300)
    pg3.fill("#code", "DEMO-BOS"); pg3.check("#tos"); pg3.click("#gateForm button[type=submit]"); pg3.wait_for_timeout(300)
    pg3.click("#listenBtn"); pg3.wait_for_timeout(1200)
    check("recording plays (not the device voice)", pg3.evaluate("window.__aud && !window.__aud.paused && window.__aud.src.endsWith('sounds/how-it-works.mp3')") and pg3.evaluate("window.__said.length") == 0)
    check("recording is about 49 seconds", 47 < pg3.evaluate("window.__aud.duration") < 50, pg3.evaluate("window.__aud.duration"))
    def at(t):
        # the test server can't seek inside audio, so fake the playback position
        pg3.evaluate(f"Object.defineProperty(window.__aud,'currentTime',{{configurable:true,get:()=>{t},set:()=>{{}}}});window.__aud.dispatchEvent(new Event('timeupdate'))"); pg3.wait_for_timeout(80)
        return pg3.eval_on_selector_all("#about .steps li", "ls=>ls.findIndex(l=>l.classList.contains('reading'))")
    seq = [at(0.5), at(5), at(15), at(25), at(34), at(42)]
    pg3.evaluate("delete window.__aud.currentTime")
    check("highlight follows the recording", seq == [-1, 0, 1, 2, 3, 4], seq)
    pg3.click("#listenBtn"); pg3.wait_for_timeout(100)
    check("Stop pauses the recording", pg3.evaluate("window.__aud.paused") and "Listen" in pg3.inner_text("#listenBtn") and not pg3.query_selector("#about .steps li.reading"))
    pg3.click("#listenBtn"); pg3.wait_for_timeout(300); pg3.click("[data-t=discover]"); pg3.wait_for_timeout(100)
    check("leaving the tab stops the recording", pg3.evaluate("window.__aud.paused"))
    pg3.click("[data-t=about]"); pg3.click("#listenBtn"); pg3.wait_for_timeout(300)
    check("starts over from the beginning", pg3.evaluate("window.__aud.currentTime") < 2)
    pg3.evaluate("window.__aud.dispatchEvent(new Event('ended'))"); pg3.wait_for_timeout(100)
    check("button resets when it finishes", "Listen" in pg3.inner_text("#listenBtn"))
    check("no errors", not errs3, errs3)
    # Browser with no speech: button stays hidden
    pg2 = b.new_page(); pg2.add_init_script("Object.defineProperty(window,'speechSynthesis',{configurable:true,value:undefined});delete window.speechSynthesis;delete window.SpeechSynthesisUtterance")
    pg2.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
    pg2.goto(BASE); pg2.wait_for_timeout(300)
    pg2.fill("#code", "DEMO-BOS"); pg2.check("#tos"); pg2.click("#gateForm button[type=submit]"); pg2.wait_for_timeout(300)
    check("still offered without device speech (the recording works anywhere)", pg2.is_visible("#listenBtn"))
srv.shutdown()
print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
