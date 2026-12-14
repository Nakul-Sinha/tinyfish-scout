"""Renders demo.mp4 from real captured terminal runs (video/captures/*.txt).

    python video/make_video.py

Needs Pillow and ffmpeg on PATH. Every terminal scene replays output that the
tools actually printed; nothing on screen is mocked up.
"""

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 30
HERE = Path(__file__).parent
CAPTURES = HERE / "captures"
FONTS = Path("C:/Windows/Fonts")

BG = (13, 17, 23)
PANEL = (22, 27, 34)
BAR = (33, 38, 45)
TEXT = (230, 237, 243)
DIM = (139, 148, 158)
GREEN = (63, 185, 80)
BLUE = (88, 166, 255)
AMBER = (210, 153, 34)

mono = ImageFont.truetype(str(FONTS / "consola.ttf"), 17)
mono_b = ImageFont.truetype(str(FONTS / "consolab.ttf"), 17)
title_f = ImageFont.truetype(str(FONTS / "segoeuib.ttf"), 64)
sub_f = ImageFont.truetype(str(FONTS / "segoeui.ttf"), 28)
small_f = ImageFont.truetype(str(FONTS / "segoeui.ttf"), 22)
cap_f = ImageFont.truetype(str(FONTS / "seguisb.ttf"), 24)

LINE_H = 22
TERM_X, TERM_Y, TERM_W, TERM_H = 60, 40, W - 120, H - 150
MAX_LINES = (TERM_H - 60) // LINE_H
MAX_COLS = (TERM_W - 40) // 9


def centered(draw, y, text, font, fill):
    w = draw.textlength(text, font=font)
    draw.text(((W - w) / 2, y), text, font=font, fill=fill)


def card(lines, seconds):
    """A title card. lines = [(text, font, color, y)]."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for text, font, color, y in lines:
        centered(d, y, text, font, color)
    return [img] * int(seconds * FPS)


def tinyfish_diagram(seconds):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    centered(d, 50, "Architecture", title_f, TEXT)
    rows = [
        (230, [("goal + start URL", 70, 280), ("TinyFish Web Agent", 470, 340), ("answer + sources", 930, 280)], BLUE),
        (430, [("Devpost + MLH", 70, 280), ("filters + LLM picks", 470, 340), ("ranked hackathons", 930, 280)], GREEN),
    ]
    for y, boxes, color in rows:
        for i, (label, x, w) in enumerate(boxes):
            d.rounded_rectangle((x, y, x + w, y + 80), radius=14, outline=color, width=3, fill=PANEL)
            tw = d.textlength(label, font=sub_f)
            d.text((x + w / 2 - tw / 2, y + 20), label, font=sub_f, fill=TEXT)
            if i < 2:
                x0, x1 = x + w + 6, boxes[i + 1][1] - 8
                d.line((x0, y + 40, x1, y + 40), fill=DIM, width=3)
                d.polygon([(x1, y + 33), (x1, y + 47), (x1 + 7, y + 40)], fill=DIM)
    centered(d, 320, "web agent: TinyFish drives a real browser via the run-sse API (live progress + result)", small_f, DIM)
    centered(d, 520, "hackathon radar: TinyFish planned for JS-heavy listing sites", small_f, DIM)
    centered(d, 610, "Proof of concept: TinyFish backend is in the code; live runs start when the organiser key arrives.", small_f, AMBER)
    centered(d, 645, "Runs shown next use the local fallback backend.", small_f, AMBER)
    return [img] * int(seconds * FPS)


def code(path, start, count, caption, seconds=7):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    i = next(n for n, l in enumerate(lines) if l.startswith(start))
    body = [(l, BLUE if l.lstrip().startswith(("def ", "with ", "for ", "if ", "elif ", "return")) else TEXT, False)
            for l in lines[i:i + count]]
    frames, shown = [], []
    for row in body:
        shown.append(row)
        frames += [terminal_frame(Path(path).name, list(shown), caption)] * 2
    return frames + [terminal_frame(Path(path).name, list(shown), caption)] * int(seconds * FPS)


def terminal_frame(title, lines, caption, cursor=False):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((TERM_X, TERM_Y, TERM_X + TERM_W, TERM_Y + TERM_H), radius=12, fill=PANEL)
    d.rounded_rectangle((TERM_X, TERM_Y, TERM_X + TERM_W, TERM_Y + 36), radius=12, fill=BAR)
    d.rectangle((TERM_X, TERM_Y + 24, TERM_X + TERM_W, TERM_Y + 36), fill=BAR)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((TERM_X + 16 + i * 22, TERM_Y + 12, TERM_X + 28 + i * 22, TERM_Y + 24), fill=c)
    d.text((TERM_X + 90, TERM_Y + 9), title, font=mono, fill=DIM)
    visible = lines[-MAX_LINES:]
    for i, (text, color, bold) in enumerate(visible):
        d.text((TERM_X + 20, TERM_Y + 50 + i * LINE_H), text[:MAX_COLS], font=mono_b if bold else mono, fill=color)
    if cursor and visible:
        last = visible[-1][0][:MAX_COLS]
        x = TERM_X + 20 + d.textlength(last, font=mono)
        y = TERM_Y + 50 + (len(visible) - 1) * LINE_H
        d.rectangle((x + 2, y + 2, x + 11, y + 19), fill=TEXT)
    centered(d, H - 85, caption, cap_f, TEXT)
    return img


def colour(line):
    s = line.strip()
    if s.startswith("->"):
        return AMBER
    if s.startswith("why:"):
        return GREEN
    if s.startswith("http") or s.startswith('"http'):
        return BLUE
    return TEXT


def terminal(command, capture, caption, title="tinyfish-scout", hold=3.0):
    output = (CAPTURES / capture).read_text(encoding="utf-8").replace("\ufffd", "'").splitlines()
    frames, typed = [], ""
    prompt = "$ "
    for ch in command:  # type the command
        typed += ch
        frames += [terminal_frame(title, [(prompt + typed, GREEN, True)], caption, cursor=True)] * 1
    frames += [terminal_frame(title, [(prompt + typed, GREEN, True)], caption)] * int(0.4 * FPS)
    shown = [(prompt + typed, GREEN, True)]
    per_line = max(1, int(FPS / 14))
    for line in output:  # stream the output
        shown.append((line.rstrip(), colour(line), False))
        frames += [terminal_frame(title, list(shown), caption)] * per_line
    frames += [terminal_frame(title, list(shown), caption)] * int(hold * FPS)
    return frames


def main():
    scenes = [
        card([
            ("tinyfish-scout", title_f, TEXT, 220),
            ("A web agent + hackathon radar, built for TinyFish", sub_f, DIM, 320),
            ("Proof of concept  ·  TinyFish integration ready, live runs pending organiser API key", small_f, BLUE, 390),
        ], 4),
        tinyfish_diagram(8),
        code(
            Path(__file__).parent.parent / "scout.py", "def run_tinyfish", 23,
            "The TinyFish backend: stream progress events, return the COMPLETE result",
        ),
        terminal(
            'python scout.py "What are the titles of the top 3 stories right now?" --url https://news.ycombinator.com',
            "scout_hn.txt",
            "Prototype run (local fallback backend): titles matched the live page",
        ),
        card([
            ("Hackathon Radar", title_f, TEXT, 230),
            ("Devpost JSON API + MLH season page, merged and deduped", sub_f, DIM, 330),
            ("running events sorted by deadline, upcoming ones by start date", small_f, BLUE, 400),
        ], 3),
        terminal("python radar.py --online --limit 5", "t2_online.txt", "Mode filter: online events only"),
        terminal('python radar.py --query ontario --limit 5', "t3_location.txt", "Location filter: in-person events in Ontario"),
        terminal(
            'python radar.py --online --ask "AI or machine learning hackathons with a cash prize" --limit 8',
            "ask_cash.txt",
            "The local LLM picks events for a free-form request and says why",
            hold=4,
        ),
        terminal(
            'python radar.py --online --ask "I am a first-year student and a beginner, which hackathons suit me?" --limit 6',
            "t6_profile.txt",
            "Profile-style request, answered by the same LLM step",
            hold=4,
        ),
        card([
            ("github.com/Nakul-Sinha/tinyfish-scout", sub_f, TEXT, 260),
            ("scout.py  ·  radar.py  ·  demo.ipynb", small_f, DIM, 320),
            ("Next: switch to  --backend tinyfish  and record live runs once the key arrives", small_f, BLUE, 380),
        ], 3.5),
    ]
    out = HERE / "demo.mp4"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)],
        stdin=subprocess.PIPE,
    )
    total = 0
    for scene in scenes:
        for frame in scene:
            ff.stdin.write(frame.tobytes())
            total += 1
    ff.stdin.close()
    ff.wait()
    print(f"wrote {out} ({total / FPS:.1f}s)")


if __name__ == "__main__":
    main()
