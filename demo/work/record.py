"""Record the IDRX Payout Agent demo video + screenshots, live from the
deployed app. Pattern: CatchLog demo (Playwright under Xvfb, local
forward proxy for egress, --ignore-certificate-errors).

Flow: title card (2.5s) -> open live app -> get a LIVE quote for
10 USDT -> show payout flow + agent status. Video is recorded natively
by Playwright (one page = one video file).
"""
import os
import sys
import time

sys.path.insert(0, "/home/hatch/.local/lib/python3.12/site-packages")
from playwright.sync_api import sync_playwright

URL = "https://gemmaworks.web.id/idrx-payout-agent/"
W = "/home/hatch/workspace/prize-runs/agents-open-business/demo/work"

TITLE_HTML = (
    "data:text/html,"
    "<body style='margin:0;background:#0c1f16;color:#e8f5ec;display:flex;"
    "flex-direction:column;align-items:center;justify-content:center;"
    "height:100vh;font-family:sans-serif;text-align:center'>"
    "<div style='font-size:56px;font-weight:800'>IDRX Payout Agent</div>"
    "<div style='font-size:26px;color:#35d07f;margin-top:12px'>"
    "Pay Indonesian freelancers in IDRX</div>"
    "<div style='font-size:20px;color:#9db8a6;margin-top:18px'>"
    "USDt &rarr; Textile FX &rarr; IDRX &middot; Celo mainnet &middot; "
    "Agents Open for Business, Track 1</div></body>"
)

errors = []

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path="/home/hatch/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome",
        headless=False,
        proxy={"server": "http://127.0.0.1:18080"},
        args=["--no-sandbox", "--ignore-certificate-errors", "--window-size=1280,720"],
    )
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 720},
        record_video_dir=f"{W}/video",
        record_video_size={"width": 1280, "height": 720},
    )
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text[:150]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {str(e)[:150]}"))

    # Title card (part of the video).
    page.goto(TITLE_HTML)
    time.sleep(2.5)

    # Live app.
    page.goto(URL, wait_until="load", timeout=60000)
    page.wait_for_selector("#quote-btn", timeout=60000)
    time.sleep(2)
    page.screenshot(path=f"{W}/shot-01-landing.png")
    print("landing shot ok", flush=True)

    # Live quote for 10 USDT.
    page.fill("#amount", "10")
    page.click("#quote-btn")
    page.wait_for_selector(".quote-out .big", timeout=60000)
    time.sleep(1)
    print("QUOTE:", page.text_content(".quote-out .big"), flush=True)
    page.screenshot(path=f"{W}/shot-02-quote.png")

    # Payout flow steps.
    page.locator("#flow").scroll_into_view_if_needed()
    time.sleep(1)
    page.screenshot(path=f"{W}/shot-03-flow.png")

    # Agent status.
    page.locator("#status-card").scroll_into_view_if_needed()
    time.sleep(1)
    page.screenshot(path=f"{W}/shot-04-status.png")
    time.sleep(2)

    print("--- errors (%d) ---" % len(errors))
    for e in errors[:10]:
        print(e)
    ctx.close()
    browser.close()
print("RECORD DONE")
