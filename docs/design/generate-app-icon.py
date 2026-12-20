#!/usr/bin/env python3
"""Generate the Timekpr Remote app icon (clock design) at all required sizes.

Design (from the provided reference image):
- white face, thick red ring
- purple tick marks at 12/3/6/9
- light-gray "echo" hands behind black hour/minute hands at 10:10

Outputs (default: ./app-icon-out/ next to this script, or pass a directory
as the first argument):
- master.png (1024, for review)
- legacy/<dpi>/ic_launcher.png + ic_launcher_round.png (48/72/96/144/192)
- adaptive/<dpi>/ic_launcher_foreground.png (108/162/216/324/432, safe zone)

Requires Python 3 + Pillow. After regenerating, copy the PNGs into
client/android/app/src/main/res/mipmap-*/ and rebuild.
"""
import math
import sys
import os
from PIL import Image, ImageDraw

RED = (229, 57, 53, 255)        # ring
PURPLE = (123, 31, 162, 255)    # cardinal ticks
INK = (26, 26, 26, 255)         # hands
ECHO = (189, 189, 189, 150)     # ghost hands behind
FACE = (255, 255, 255, 255)

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "app-icon-out")  # or pass a dir as argv[1]
SS = 4  # supersampling factor


def pt(cx, cy, r, deg):
    """Point at clock-angle deg (clockwise from 12) and radius r."""
    a = math.radians(deg)
    return (cx + r * math.sin(a), cy - r * math.cos(a))


def thick_line(draw, p1, p2, width, fill):
    """Line with rounded caps."""
    draw.line([p1, p2], fill=fill, width=int(round(width)))
    r = width / 2
    for p in (p1, p2):
        draw.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=fill)


def render_clock(size, r_out_ratio):
    """Render the clock on a transparent square canvas of `size` px.
    r_out_ratio: outer ring radius as fraction of canvas size."""
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = S / 2
    R = r_out_ratio * S

    ring_w = 0.095 * R
    r_in = R - ring_w

    # ring + face
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=RED)
    d.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=FACE)

    # cardinal ticks (12/3/6/9), just inside the ring
    tick_w = 0.042 * R
    for deg in (0, 90, 180, 270):
        thick_line(d, pt(cx, cy, 0.885 * R, deg), pt(cx, cy, 0.76 * R, deg), tick_w, PURPLE)

    # echo hands (slightly behind, lighter) then real hands at 10:10
    for deg, length, width, color in (
        (50, 0.60 * R, 0.058 * R, ECHO),    # echo minute
        (295, 0.40 * R, 0.070 * R, ECHO),   # echo hour
        (60, 0.625 * R, 0.073 * R, INK),    # minute -> 2
        (305, 0.42 * R, 0.0875 * R, INK),   # hour -> 10
    ):
        thick_line(d, (cx, cy), pt(cx, cy, length, deg), width, color)

    # center cap
    cr = 0.0375 * R
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=INK)

    return img.resize((size, size), Image.LANCZOS)


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    print("wrote", path, img.size)


def main():
    # master for review
    save(render_clock(1024, 0.48), f"{OUT}/master.png")

    # legacy launcher icons: square + round (art is circular either way)
    for dpi, px in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
        icon = render_clock(px, 0.48)
        save(icon, f"{OUT}/legacy/{dpi}/ic_launcher.png")
        save(icon, f"{OUT}/legacy/{dpi}/ic_launcher_round.png")

    # adaptive icon foreground: 108dp canvas, clock within the 66dp safe zone
    for dpi, px in (("mdpi", 108), ("hdpi", 162), ("xhdpi", 216), ("xxhdpi", 324), ("xxxhdpi", 432)):
        save(render_clock(px, 0.333), f"{OUT}/adaptive/{dpi}/ic_launcher_foreground.png")


if __name__ == "__main__":
    main()
