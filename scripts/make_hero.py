"""Compose docs/hero.png (1600x900) from the UI screenshots, for the README and portfolio card."""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "docs", "screenshots")
FONTS = os.path.join(ROOT, "writewise", "assets", "fonts")

W, H = 1600, 900
img = Image.new("RGB", (W, H), "#121317")
d = ImageDraw.Draw(img)
title = ImageFont.truetype(os.path.join(FONTS, "Ubuntu-Medium.ttf"), 64)
sub = ImageFont.truetype(os.path.join(FONTS, "Ubuntu-Regular.ttf"), 28)
d.text((90, 90), "WriteWise", font=title, fill="#ecebf2")
d.text((92, 172), "An AI writing coach that works in every app.", font=sub, fill="#9a9fac")
d.text((92, 212), "Fix it, learn why, or fix it yourself.", font=sub, fill="#9a9fac")


def paste(name, x, y, scale=1.0):
    im = Image.open(os.path.join(SHOTS, name)).convert("RGBA")
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    img.paste(im, (x, y), im)
    return im


paste("midnight-pill.png", 70, 300, 1.25)
paste("midnight-result.png", 70, 360, 1.0)
paste("snow-practice.png", 575, 250, 1.0)
paste("sepia-result.png", 1090, 330, 0.95)
out = os.path.join(ROOT, "docs", "hero.png")
img.save(out, optimize=True)
print(out)
