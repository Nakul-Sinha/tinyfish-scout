"""Renders demo.mp4: a Hackathon Radar walkthrough built from real UI captures.

    python video/record_ui.py http://localhost:8787   # capture the frames first
    python video/make_video.py

Needs Pillow and ffmpeg on PATH. The UI scenes are screenshots of the real app
taken by record_ui.py; only the title, architecture and closing cards are drawn.
"""

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1280, 720, 30
HERE = Path(__file__).parent
UI = HERE / "captures" / "ui"
FONTS = Path("C:/Windows/Fonts")

TEXT = (238, 241, 244)
DIM = (169, 178, 188)
BLUE = (127, 176, 255)
GREEN = (95, 211, 148)
AMBER = (222, 170, 90)
PANEL = (16, 20, 26)

title_f = ImageFont.truetype(str(FONTS / "segoeuib.ttf"), 64)
sub_f = ImageFont.truetype(str(FONTS / "segoeui.ttf"), 28)
small_f = ImageFont.truetype(str(FONTS / "segoeui.ttf"), 22)
cap_f = ImageFont.truetype(str(FONTS / "seguisb.ttf"), 26)


def backdrop():
    """The app's own background photo, blurred and darkened, behind every card."""
    img = Image.open(HERE.parent / "web" / "bg.jpg").convert("RGB")
    scale = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)))
    img = img.crop(((img.width - W) // 2, (img.height - H) // 2, (img.width + W) // 2, (img.height + H) // 2))
    img = img.filter(ImageFilter.GaussianBlur(6))
    return Image.blend(img, Image.new("RGB", (W, H), (8, 11, 15)), 0.72)


BACK = backdrop()


def centered(draw, y, text, font, fill):
    w = draw.textlength(text, font=font)
    draw.text(((W - w) / 2, y), text, font=font, fill=fill)


def card(lines, seconds):
    img = BACK.copy()
    d = ImageDraw.Draw(img)
    for text, font, color, y in lines:
        centered(d, y, text, font, color)
    return [img] * int(seconds * FPS)


def boxes_row(d, y, boxes, color):
    for i, (label, x, w) in enumerate(boxes):
        d.rounded_rectangle((x, y, x + w, y + 76), radius=14, outline=color, width=3, fill=PANEL)
        tw = d.textlength(label, font=sub_f)
        d.text((x + w / 2 - tw / 2, y + 19), label, font=sub_f, fill=TEXT)
        if i < len(boxes) - 1:
            x0, x1 = x + w + 6, boxes[i + 1][1] - 8
            d.line((x0, y + 38, x1, y + 38), fill=DIM, width=3)
            d.polygon([(x1, y + 31), (x1, y + 45), (x1 + 7, y + 38)], fill=DIM)


def architecture(seconds):
    img = BACK.copy()
    d = ImageDraw.Draw(img)
    centered(d, 44, "How it works", title_f, TEXT)
    boxes_row(d, 190, [("Devpost + MLH", 70, 280), ("merge, dedupe, sort", 450, 380), ("web app + CLI", 930, 280)], GREEN)
    centered(d, 282, "Hackathon Radar: one list you can search by place or theme, filter by mode, status and dates, and sort by prize", small_f, DIM)
    boxes_row(d, 400, [("goal + start URL", 70, 280), ("TinyFish Web Agent", 450, 380), ("answer + sources", 930, 280)], BLUE)
    centered(d, 492, "Scout (extra feature): TinyFish drives a real browser for any web goal; planned for JS-heavy listing sites", small_f, DIM)
    centered(d, 600, "Proof of concept: the TinyFish backend is in the code; live TinyFish runs start when the organiser key arrives.", small_f, AMBER)
    return [img] * int(seconds * FPS)


def captioned(path, caption):
    img = Image.open(path).convert("RGB").resize((W, H))
    if caption:
        band = Image.new("RGBA", (W, 64), (8, 11, 15, 215))
        img.paste(band, (0, H - 64), band)
        d = ImageDraw.Draw(img)
        centered(d, H - 50, caption, cap_f, TEXT)
    return img


def ui_walkthrough():
    frames = []
    for f in json.loads((UI / "frames.json").read_text(encoding="utf-8")):
        frames += [captioned(UI / f["file"], f["caption"])] * max(1, round(f["seconds"] * FPS))
    return frames


def main():
    scenes = [
        card([
            ("Hackathon Radar", title_f, TEXT, 220),
            ("Every open and upcoming hackathon, one searchable list", sub_f, DIM, 320),
            ("Built for TinyFish  ·  proof of concept", small_f, BLUE, 390),
        ], 3.5),
        ui_walkthrough(),
        architecture(7),
        card([
            ("hackathon-radar-iota.vercel.app", sub_f, TEXT, 250),
            ("Hackathon Radar web app  ·  radar.py CLI  ·  Scout web agent", small_f, DIM, 310),
            ("Next: live TinyFish runs once the organiser key arrives", small_f, BLUE, 370),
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
