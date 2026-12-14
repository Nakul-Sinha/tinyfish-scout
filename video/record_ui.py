"""Captures a real session on the live Hackathon Radar site, frame by frame.

    python video/record_ui.py [url]

Drives the deployed page with Playwright (system Chrome), screenshots it after
every keystroke and click, and writes video/captures/ui/NNNN.png plus
ui/frames.json ({"file", "seconds", "caption"} per frame) for make_video.py.
"""

import json
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://hackathon-radar-iota.vercel.app"
OUT = Path(__file__).parent / "captures" / "ui"
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    frames = []
    caption = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)

        def shot(seconds):
            name = f"{len(frames):04d}.png"
            page.screenshot(path=str(OUT / name))
            frames.append({"file": name, "seconds": seconds, "caption": caption})

        def say(text):
            nonlocal caption
            caption = text

        def type_into(selector, text):
            page.click(selector)
            for ch in text:
                page.keyboard.type(ch)
                shot(0.09)

        def count():
            return page.locator("#count").inner_text()

        page.goto(URL)
        page.wait_for_function("document.querySelector('#count').textContent.includes(' of ')", timeout=90000)
        page.wait_for_timeout(1500)  # let the background photo finish loading

        say(f"Hackathon Radar: {count().split(' of ')[1]} from Devpost and MLH in one list")
        shot(3.0)
        for y in (160, 320, 480):
            page.mouse.wheel(0, 160)
            page.wait_for_timeout(250)
            shot(0.5)
        page.evaluate("window.scrollTo(0, 0)")
        shot(1.0)

        say("Search by place: in-person events in Ontario")
        type_into("#q", "ontario")
        say(f"Search by place: {count().split(' of ')[0]} in-person events in Ontario")
        shot(3.0)

        say("Interests + mode: online machine-learning hackathons")
        page.fill("#q", "")
        page.select_option("#mode", "online")
        shot(0.8)
        type_into("#q", "machine learning")
        say(f"Interests + mode: {count().split(' of ')[0]} online machine-learning hackathons")
        shot(3.0)

        say("Sort by the biggest cash prize")
        page.fill("#q", "")
        page.select_option("#mode", "")
        page.select_option("#sort", "prize")
        page.dispatch_event("#sort", "input")
        shot(3.5)

        say("Time window: upcoming events in January 2027")
        page.select_option("#sort", "date")
        page.fill("#from", "2027-01-01")
        page.fill("#to", "2027-01-31")
        page.dispatch_event("#to", "input")
        page.select_option("#status", "upcoming")
        page.dispatch_event("#status", "input")
        say(f"Time window: {count().split(' of ')[0]} upcoming events in January 2027")
        shot(3.5)

        say("Each card links straight to the event's own page")
        page.hover(".card h2 a >> nth=0")
        shot(3.0)

        page.click("#reset")
        page.evaluate("try { localStorage.clear() } catch {}")
        browser.close()

    (OUT / "frames.json").write_text(json.dumps(frames, indent=1), encoding="utf-8")
    print(f"{len(frames)} frames, {sum(f['seconds'] for f in frames):.1f}s")
    for f in frames:
        if f["seconds"] >= 3:
            print(f"{f['file']}  {f['caption']}")


if __name__ == "__main__":
    main()
