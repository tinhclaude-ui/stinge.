"""Phone swipe on Discover: right = Connect, left = Pass, short drags snap back,
vertical drags scroll, buttons still work, desktop has no swipe."""
from playwright.sync_api import sync_playwright
import http.server, threading, functools, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(s, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/index.html"
ok = bad = 0
def check(name, cond, info=""):
    global ok, bad
    if cond: ok += 1; print("  PASS", name)
    else: bad += 1; print("  FAIL", name, "->", info)

def login(pg):
    pg.route("**/js/config.js", lambda r: r.fulfill(status=404, body=""))
    pg.goto(URL); pg.wait_for_timeout(300)
    pg.fill("#code", "DEMO-BOS"); pg.check("#tos"); pg.click("#gateForm button[type=submit]")
    pg.wait_for_timeout(300); pg.click("[data-t=discover]"); pg.wait_for_timeout(200)

def swipe(pg, dx, dy=0, steps=8):
    box = pg.locator("#deck .profile .body").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + 120
    pg.evaluate("""([x,y,dx,dy,n])=>{const el=document.elementFromPoint(x,y);
      const f=(t,cx,cy)=>el.dispatchEvent(new PointerEvent(t,{bubbles:true,pointerId:7,pointerType:'touch',clientX:cx,clientY:cy,isPrimary:true}));
      f('pointerdown',x,y);for(let i=1;i<=n;i++)f('pointermove',x+dx*i/n,y+dy*i/n);f('pointerup',x+dx,y+dy)}""", [x, y, dx, dy, steps])
    pg.wait_for_timeout(450)

name = lambda pg: pg.inner_text("#deck .profile h2")
with sync_playwright() as p:
    b = p.chromium.launch()
    ph = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    pg = ph.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    login(pg)
    check("phone card is swipeable", pg.locator("#deck .profile.swipe").count() == 1)
    check("first-time hint shows", pg.is_visible(".swhint"))
    check("phone shows arrow cues, not big buttons", pg.locator(".acts.arrows").count() == 1 and "Pass" in pg.inner_text("#pass") and "Connect" in pg.inner_text("#like") and pg.get_attribute("#like", "aria-label") == "Connect")
    first = name(pg); used0 = pg.inner_text("#meter")
    swipe(pg, 40)
    check("short drag snaps back", name(pg) == first)
    swipe(pg, 0, 200)
    check("vertical drag doesn't act", name(pg) == first)
    swipe(pg, -200)
    second = name(pg)
    check("swipe left passes to next profile", second != first, second)
    check("pass doesn't use a like", pg.inner_text("#meter") == used0)
    check("hint gone after first swipe", not pg.is_visible(".swhint"))
    check("undo shows after swipe pass", pg.is_visible("#undo"))
    swipe(pg, 220)
    check("swipe right connects (uses a like)", pg.inner_text("#meter") != used0, pg.inner_text("#meter"))
    check("swipe right moves on or matches", pg.is_visible("#overlay") or name(pg) != second)
    if pg.is_visible("#overlay"): pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    if pg.is_visible("#overlay"): pg.click("#overlay button >> nth=-1")
    pg.click("[data-t=discover]"); pg.wait_for_timeout(200)
    n = name(pg); pg.click("#pass"); pg.wait_for_timeout(200)
    check("tapping the Pass arrow still works", name(pg) != n)
    check("no page errors", not errs, errs)
    d = b.new_context(viewport={"width": 1200, "height": 900}).new_page()
    login(d)
    check("desktop keeps regular buttons, no swipe", d.locator("#deck .profile.swipe").count() == 0 and d.locator(".acts.arrows").count() == 0 and d.inner_text("#like") == "Connect")
    b.close()
print(f"{ok} passed, {bad} failed")
