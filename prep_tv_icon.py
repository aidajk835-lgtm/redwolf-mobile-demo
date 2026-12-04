"""Rebuild the REDWOLF TV icon so the play/wolf mark fills the square tile.

The source JPEG is 1920x1920 with a faint blue-grey gradient in the lower
area. A naive white-difference crop therefore grabbed almost the whole frame,
leaving the mark small and visually off-centre. Here we isolate the mark by
chroma/darkness (the gradient is neutral and light, the mark is saturated red
or near-black), centre on its true bounding box, and crop a square that is
slightly smaller than the mark so it fills the tile edge to edge.
"""
from PIL import Image, ImageFilter
import numpy as np
import os

SRC = r"C:\Users\joseph.kee.REDWOLF\.workbuddy\clipboard-images\clipboard-2026-12-04T08-15-40-689Z-711f3365.jpg"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons")
FILL = 1.0       # square side equals the mark's long edge, so the mark is never cropped
# The tile is drawn with border-radius:15px on a 57-78px box, so the rounded
# corner sweeps ~4.4px inwards. Inset the mark by 8% of the tile so the play
# triangle's corners sit inside the curve instead of being clipped by it.
PAD = 0.08
SIZE = 512       # final resolution (downscaled by CSS)


def main():
    im = Image.open(SRC).convert("RGB")
    a = np.asarray(im).astype(np.int16)

    chroma = a.max(axis=2) - a.min(axis=2)          # saturation
    darkness = 255 - a.max(axis=2)                  # how far from white
    mask = (chroma > 40) | (darkness > 60)

    ys, xs = np.where(mask)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    print("mark bbox", (x0, y0, x1, y1), "w", x1 - x0 + 1, "h", y1 - y0 + 1)

    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    long_edge = max(x1 - x0 + 1, y1 - y0 + 1)
    side = (long_edge * FILL) / (1.0 - 2.0 * PAD)
    left, top = cx - side / 2.0, cy - side / 2.0
    box = (int(round(left)), int(round(top)), int(round(left + side)), int(round(top + side)))
    print("crop square", box, "side", int(round(side)))

    # flatten the off-white gradient to pure white so the tile reads as clean white
    m = Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(3))
    canvas = Image.new("RGB", im.size, (255, 255, 255))
    canvas.paste(im, (0, 0), m)

    tile = canvas.crop(box).resize((SIZE, SIZE), Image.LANCZOS)

    # nudge any remaining near-white pixels to true white
    t = np.asarray(tile).astype(np.int16)
    near = t.min(axis=2) > 236
    t[near] = 255
    tile = Image.fromarray(t.astype(np.uint8), "RGB")

    os.makedirs(OUT_DIR, exist_ok=True)
    png = os.path.join(OUT_DIR, "redwolftv_white.png")
    tile.save(png, optimize=True)
    print("saved", png, tile.size)

    jpg = os.path.join(OUT_DIR, "redwolftv_white.jpg")
    tile.save(jpg, quality=94, optimize=True, subsampling=0)
    print("saved", jpg)


if __name__ == "__main__":
    main()
