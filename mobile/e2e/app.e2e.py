"""
End-to-end test of the web build against a real backend (Playwright, headless Chromium).

    backend:  uvicorn app.main:app --port 8030        (fresh DB, SEED_DEMO_DATA=true)
    app:      EXPO_PUBLIC_API_URL=http://localhost:8030 npx expo export -p web  &&  serve dist with SPA fallback on :8081
    run:      python e2e/app.e2e.py [screenshot_dir]

Checks every screen of every role, the full leasing flow through the UI, Hindi labels, phone/tablet layouts
(no horizontal scrolling), and fails on any JS error, React error or HTTP 5xx.
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8081"
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
IGNORED_5XX = ("/weather",)            # weather needs internet access (Open-Meteo); a 503 there is handled by the UI
results, problems = [], []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    if not cond:
        problems.append(f"{name}: {detail}")


def session(browser, who, width=412):
    ctx = browser.new_context(viewport={"width": width, "height": 900})
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: problems.append(f"[{who}] JS error: {e}"))
    pg.on("console", lambda m: m.type == "error" and "status of 503" not in m.text and "status of 4" not in m.text
          and problems.append(f"[{who}] console: {m.text[:200]}"))
    pg.on("response", lambda r: r.status >= 500 and not any(i in r.url for i in IGNORED_5XX)
          and problems.append(f"[{who}] HTTP {r.status} {r.url}"))
    pg.goto(BASE + "/login")
    pg.wait_for_timeout(1500)
    click(pg, f"{who} demo")
    pg.wait_for_timeout(2500)
    return pg


def visit(pg, path, expect_text, name):
    pg.goto(BASE + path)
    pg.wait_for_timeout(2200)
    body = pg.inner_text("body")
    check(name, expect_text in body, f"'{expect_text}' not on {path}")
    no_hscroll = pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    check(f"{name} (no horizontal scroll)", no_hscroll, path)
    return body


def fill_after(pg, label, value):
    """Fill the input that follows a visible label (hidden screens stay mounted in the navigation stack)."""
    lab = pg.locator(f"text={label} >> visible=true").first
    lab.locator("xpath=following::input[1] | following::textarea[1]").first.fill(value)


def click(pg, text, exact=True, last=False):
    loc = pg.get_by_text(text, exact=exact).locator("visible=true")
    (loc.last if last else loc.first).click()


def shot(pg, name, h=1800):
    pg.set_viewport_size({"width": pg.viewport_size["width"], "height": h})
    pg.wait_for_timeout(600)
    pg.screenshot(path=f"{OUT}/{name}.png")
    pg.set_viewport_size({"width": pg.viewport_size["width"], "height": 900})


with sync_playwright() as p:
    b = p.chromium.launch()

    # ---------------------------------------------------------------- auth screens
    pg = b.new_context(viewport={"width": 412, "height": 900}).new_page()
    pg.goto(BASE + "/farmer")
    pg.wait_for_timeout(1800)
    check("guard: logged-out user sent to login", "/login" in pg.url, pg.url)
    click(pg, "Login", exact=True, last=True)
    pg.wait_for_timeout(800)
    check("login: empty form shows error", "field required" in pg.inner_text("body").lower()
          or "value is not a valid email" in pg.inner_text("body").lower(), pg.inner_text("body")[:200])
    fill_after(pg, "Email", "farmer@demo.in"); fill_after(pg, "Password", "wrong-pass1")
    click(pg, "Login", exact=True, last=True); pg.wait_for_timeout(1200)
    check("login: wrong password message", "Wrong email or password" in pg.inner_text("body"))
    pg.goto(BASE + "/register"); pg.wait_for_timeout(1500)
    fill_after(pg, "Full name", "E2E Owner"); fill_after(pg, "Email", "e2e.owner@test.in")
    fill_after(pg, "Password", "Secret123")
    click(pg, "Landowner (have land)", exact=False)
    click(pg, "Create account", exact=False, last=True); pg.wait_for_timeout(2500)
    check("register: new landowner lands on owner dashboard", "/owner" in pg.url, pg.url)

    # ---------------------------------------------------------------- farmer
    f = session(b, "Farmer")
    check("farmer: redirected to farmer home", "/farmer" in f.url, f.url)
    body = visit(f, "/farmer", "Recommended lands for you", "farmer dashboard")
    check("farmer dashboard shows AI crop on a land", "AI:" in body and "% match" in body)
    shot(f, "e2e_farmer_dashboard")
    visit(f, "/farmer/lands", "Search", "find land")
    click(f, "black", exact=True); click(f, "Search", exact=True, last=True)
    f.wait_for_timeout(1800)
    check("find land: filter returns results", "lands found" in f.inner_text("body"))
    click(f, "map", exact=True); f.wait_for_timeout(1200)
    check("find land: map view renders", f.locator("iframe").count() >= 1)
    visit(f, "/farmer/planner", "Where & when", "planner")
    fill_after(f, "District (optional", "Seh"); f.wait_for_timeout(400); click(f, "SEHORE", exact=False)
    click(f, "rabi", exact=True)
    click(f, "Get AI farm plan", exact=False, last=True); f.wait_for_timeout(4500)
    body = f.inner_text("body")
    check("planner -> plan screen", "/plan" in f.url, f.url)
    for t in ("Expected production", "Fertilizer plan", "Profit sharing", "Owner provides", "Farmer provides",
              "Break-even"):
        check(f"plan shows '{t}'", t in body)
    click(f, "40:60", exact=True); f.wait_for_timeout(300)
    check("plan: switching split updates responsibilities", "Labour" in f.inner_text("body"))
    click(f, "Profit share (cost-adjusted)", exact=False); f.wait_for_timeout(300)
    check("plan: profit-share mode shows settlement", "settlement" in f.inner_text("body"))
    shot(f, "e2e_plan", 3600)
    body = visit(f, "/land/1", "AI for this land", "land detail (farmer)")
    check("land detail: approximate location note", "Approximate area" in body)
    check("land detail: match breakdown", "Match with your profile" in body)
    fill_after(f, "Crop (optional", "gram"); fill_after(f, "Message to owner", "E2E request")
    click(f, "Send request", exact=False); f.wait_for_timeout(2500)
    check("farmer: request sent", "sent to the owner" in f.inner_text("body"))
    visit(f, "/farmer/deals", "Lease requests", "farmer deals")
    check("farmer deals lists the request", "PENDING" in f.inner_text("body"))
    visit(f, "/farmer/profile", "Farming profile", "farmer profile")
    click(f, "Save profile", exact=False); f.wait_for_timeout(1500)
    check("farmer profile saves", "Profile saved" in f.inner_text("body"))
    click(f, "हिंदी", exact=False); f.wait_for_timeout(1500)
    check("Hindi toggle changes tab labels", "प्रोफ़ाइल" in f.inner_text("body"))
    click(f, "English", exact=False); f.wait_for_timeout(1200)
    visit(f, "/complaint", "Report a problem", "complaint screen")
    fill_after(f, "Subject", "E2E complaint"); fill_after(f, "Details", "Testing the complaint flow end to end")
    click(f, "Send", exact=True); f.wait_for_timeout(1500)
    check("complaint sent", "Sent." in f.inner_text("body"))

    # ---------------------------------------------------------------- owner
    o = session(b, "Landowner")
    check("owner: redirected to owner home", "/owner" in o.url, o.url)
    visit(o, "/owner", "My lands", "owner dashboard")
    visit(o, "/owner/lands", "List a new land", "my lands")
    visit(o, "/land-form", "Basic details", "land form")
    fill_after(o, "Title", "E2E test farm"); fill_after(o, "Area (acres)", "3")
    fill_after(o, "State", "Madhya"); o.wait_for_timeout(300); click(o, "Madhya Pradesh", exact=False)
    fill_after(o, "Latitude", "23.25"); fill_after(o, "Longitude", "77.41")
    click(o, "List land", exact=True); o.wait_for_timeout(2500)
    check("owner: land listed", "Land listed" in o.inner_text("body"))
    visit(o, "/owner/requests", "Waiting for your answer", "owner requests")
    click(o, "Mohan Yadav", exact=False); o.wait_for_timeout(3500)
    body = o.inner_text("body")
    check("request detail: farmer info + AI plan", "About the farmer" in body and "AI farm plan for this proposal" in body)
    click(o, "Accept", exact=True); o.wait_for_timeout(3000)
    check("owner accept -> agreement screen", "/agreement/" in o.url, o.url)
    click(o, "Accept agreement", exact=False); o.wait_for_timeout(2000)
    check("owner signed, waiting for farmer", "Waiting for the other party" in o.inner_text("body"))
    ag_url = o.url
    f.goto(ag_url.replace(BASE, BASE)); f.wait_for_timeout(2500)
    click(f, "Accept agreement", exact=False); f.wait_for_timeout(2500)
    check("farmer signed -> ACTIVE", "ACTIVE" in f.inner_text("body"))
    fill_after(f, "Amount ₹", "8000"); fill_after(f, "Note", "seed")
    click(f, "Add (paid by farmer)", exact=False); f.wait_for_timeout(2000)
    check("expense recorded", "Expenses (₹8,000)" in f.inner_text("body"))
    fill_after(f, "Harvest (quintal)", "30"); fill_after(f, "Sale price ₹/q", "5875")
    click(f, "Preview", exact=True); f.wait_for_timeout(1800)
    check("settlement preview adds up", "Owner receives from sale" in f.inner_text("body"))
    shot(f, "e2e_agreement", 2600)
    visit(o, "/owner/deals", "Agreements", "owner agreements")
    visit(o, "/owner/profile", "Landowner details", "owner profile")
    visit(o, "/notifications", "Mark all read", "notifications")

    # ---------------------------------------------------------------- admin
    a = session(b, "Admin")
    check("admin: redirected to admin home", "/admin" in a.url, a.url)
    body = visit(a, "/admin", "Platform overview", "admin dashboard")
    check("admin stats include AI plans", "AI farm plans" in body)
    visit(a, "/admin/users", "Search name / email", "admin users")
    visit(a, "/admin/lands", "E2E test farm", "admin lands")
    visit(a, "/admin/complaints", "E2E complaint", "admin complaints")
    click(a, "Mark resolved", exact=False); a.wait_for_timeout(1500)
    check("admin resolves complaint", "RESOLVED" in a.inner_text("body"))
    for tab, must in (("agreements", "Chana (Gram)"), ("lease requests", "Mohan Yadav"), ("farm plans", "profit ₹"),
                      ("audit logs", "login")):
        a.goto(BASE + "/admin/more"); a.wait_for_timeout(1500)
        click(a, tab); a.wait_for_timeout(1500)
        check(f"admin logs tab '{tab}' shows data", must in a.inner_text("body"), a.inner_text("body")[:200])

    # ---------------------------------------------------------------- role isolation in the UI
    f.goto(BASE + "/admin"); f.wait_for_timeout(1800)
    check("farmer cannot open admin screens", "Platform overview" not in f.inner_text("body"), f.url)
    o.goto(BASE + "/farmer/planner"); o.wait_for_timeout(1800)
    check("owner cannot open farmer screens", "Where & when" not in o.inner_text("body"), o.url)

    # ---------------------------------------------------------------- layouts
    for width in (360, 768, 1280):
        t = session(b, "Farmer", width)
        for path, txt in (("/farmer", "Recommended lands"), ("/plan", "No plan yet"), ("/land/2", "AI for this land")):
            visit(t, path, txt, f"layout {width}px {path}")
        t.close()
    b.close()

passed = sum(ok for _, ok in results)
summary = {"checks": len(results), "passed": passed, "failed": len(results) - passed, "problems": problems}
print(json.dumps(summary, indent=1))
with open(f"{OUT}/e2e_results.json", "w") as fh:
    json.dump({"summary": summary, "checks": results}, fh, indent=1)
sys.exit(0 if not problems else 1)
