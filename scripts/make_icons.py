"""Generate build/WriteWise.ico (Windows) and build/WriteWise.icns (macOS) from the app's icon drawing."""
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build")
os.makedirs(OUT, exist_ok=True)


def draw(size):
    s = 4  # supersample for smooth edges
    img = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    S = size * s
    d.rounded_rectangle((S * .03, S * .03, S * .97, S * .97), radius=S * .24, fill=(111, 95, 240))
    k = S / 64
    pts = [(15 * k, 20 * k), (23 * k, 44 * k), (32 * k, 26 * k), (41 * k, 44 * k), (49 * k, 20 * k)]
    d.line(pts, fill="white", width=max(2, int(5 * k)), joint="curve")
    r = 2.5 * k
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill="white")
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    big = draw(1024)
    big.save(os.path.join(OUT, "WriteWise.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                         (128, 128), (256, 256)])
    big.save(os.path.join(OUT, "WriteWise.png"))
    try:
        big.save(os.path.join(OUT, "WriteWise.icns"))
    except Exception as e:  # .icns writing needs Pillow's ICNS plugin (fine on macOS runners)
        print("icns skipped:", e, file=sys.stderr)
    print("icons written to", OUT)
