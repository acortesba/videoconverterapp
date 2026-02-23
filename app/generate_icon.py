"""
generate_icon.py — Generates app_icon.ico and app_icon.png inside the app/ folder.
Run once: python generate_icon.py
Requires: pip install Pillow
"""
import sys
import subprocess
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "-q"])
    from PIL import Image, ImageDraw, ImageFont

from pathlib import Path

HERE = Path(__file__).parent


def make_icon_image(size=256):
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = size // 2, size // 2
    r = int(size * 0.47)

    # Deep navy gradient background circle
    for i in range(r, 0, -1):
        t = 1 - (i / r)
        c = tuple(int(a + (b - a) * t) for a, b in zip((5, 10, 14), (13, 23, 31)))
        draw.ellipse([cx - i, cy - i, cx + i, cy + i], fill=(*c, 255))

    # Cyan glow ring
    for rw in range(6, 0, -1):
        draw.ellipse([cx - r + rw, cy - r + rw, cx + r - rw, cy + r - rw],
                     outline=(34, 211, 238, int(160 * rw / 6)), width=1)

    sq     = int(size * 0.27)
    corner = max(4, size // 32)
    lx = int(cx - size * 0.20)
    rx = int(cx + size * 0.20)
    sy = cy - sq // 2

    # Left box (teal) — source
    draw.rounded_rectangle([lx - sq // 2, sy, lx + sq // 2, sy + sq],
                            radius=corner, fill=(20, 184, 166, 230))

    # Right box (cyan) — target
    draw.rounded_rectangle([rx - sq // 2, sy, rx + sq // 2, sy + sq],
                            radius=corner, fill=(34, 211, 238, 230))

    # Arrow shaft gradient (green → cyan)
    shaft_h  = max(4, size // 20)
    ax_start = lx + sq // 2 + 2
    ax_end   = rx - sq // 2 - int(size * 0.06)
    for step in range(max(ax_end - ax_start, 1)):
        t   = step / max(ax_end - ax_start, 1)
        rr  = int(26 + (34 - 26) * t)
        gg  = int(239 + (211 - 239) * t)
        bb  = int(168 + (238 - 168) * t)
        x   = ax_start + step
        draw.rectangle([x, cy - shaft_h // 2, x + 1, cy + shaft_h // 2],
                       fill=(rr, gg, bb, 255))

    # Arrow head
    ah = int(size * 0.18)
    tip = (rx - sq // 2 + 4, cy)
    draw.polygon([(tip[0] - ah, cy - ah // 2),
                  (tip[0] - ah, cy + ah // 2),
                  tip],
                 fill=(26, 239, 168, 255))

    # Labels
    fs = max(10, size // 13)
    dark = (5, 10, 14, 255)
    try:
        font = ImageFont.truetype("arialbd.ttf", fs)
        draw.text((lx, cy), "ANY", font=font, fill=dark, anchor="mm")
        draw.text((rx, cy), "ANY", font=font, fill=dark, anchor="mm")
    except Exception:
        pass

    return img


def main():
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs  = [make_icon_image(s) for s in sizes]

    dst_png = HERE / "app_icon.png"
    dst_ico = HERE / "app_icon.ico"

    imgs[-1].save(dst_png, format="PNG")
    print(f"✓ {dst_png}")

    imgs[0].save(dst_ico, format="ICO",
                 sizes=[(s, s) for s in sizes],
                 append_images=imgs[1:])
    print(f"✓ {dst_ico}")


if __name__ == "__main__":
    main()
