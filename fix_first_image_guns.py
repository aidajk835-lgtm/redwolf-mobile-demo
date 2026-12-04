"""Rebuild the tilt card for products whose gallery image 1 is the only usable
left-facing profile, dropping stray logo marks from the source photo.

`make_tilt()` crops to the bounding box of everything that is not white, so a
supplier photo with brand logos printed along the bottom edge (Lancer Tactical,
Angry Gun, ...) drags those logos into the rotated card. Here the source is cut
down to its dominant connected components first (anything smaller than 10% of
the largest blob - i.e. logo marks - is discarded), then the same -60 deg
rotation is applied.

Usage: python fix_first_image_guns.py
"""
import io
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

from select_profile_images import fetch, gallery_urls

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, "data", "products.json")

TARGETS = {
    # sku -> (gallery index to use, keep only the biggest blob?)
    # AG-LT-MK1GBB image 1 also has a loose spare magazine laid beside the rifle;
    # other tiles show the gun alone, so only the rifle blob is kept.
    "AG-LT-MK1GBB": (1, True),
    "RWAGUM-GR-01-0004": (1, False),
}

DROP_BELOW = 0.10   # components smaller than 10% of the largest are logo marks


def keep_dominant(im, drop_below=DROP_BELOW, gun_only=False):
    """Return `im` cropped to its big blobs, with small marks erased."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba).copy()
    rgb = arr[:, :, :3]
    mask = rgb.min(axis=2) <= 240
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    if n <= 1:
        return rgba
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    biggest = sizes.max()
    if gun_only:
        keep = [int(np.argmax(sizes)) + 1]
    else:
        keep = [i + 1 for i, s in enumerate(sizes) if s >= biggest * drop_below]
    keep_mask = np.isin(lab, keep)
    arr[~keep_mask] = (255, 255, 255, 0)          # wipe logos / dust
    out = Image.fromarray(arr, "RGBA")
    ys, xs = np.where(keep_mask)
    return out.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def make_tilt_clean(data, path, gun_only=False):
    im = Image.open(io.BytesIO(data))
    im = keep_dominant(im, gun_only=gun_only)
    rot = im.rotate(-60, expand=True, resample=Image.BICUBIC)
    bbox = rot.getbbox()
    if not bbox:
        return False
    rot = rot.crop(bbox)
    if rot.height > 430:
        rot = rot.resize((max(1, int(rot.width * 430 / rot.height)), 430), Image.LANCZOS)
    rot.save(path, optimize=True)
    return True


def main():
    data = json.load(open(PRODUCTS, encoding="utf-8"))
    products = data["products"]
    for p in products:
        target = TARGETS.get(p.get("sku"))
        if not target:
            continue
        idx, gun_only = target
        if not p.get("tilt"):
            print("no tilt asset for", p["sku"], "- skipped")
            continue
        urls = gallery_urls(p["url"], p.get("src_image") or p["image"])
        if len(urls) < idx:
            print("gallery too short for", p["sku"], len(urls))
            continue
        url = urls[idx - 1]
        print(f'{p["sku"]} -> #{idx} {url.split("/")[-1]}')
        blob = fetch(url)
        path = os.path.join(ROOT, p["tilt"])
        if make_tilt_clean(blob, path, gun_only=gun_only):
            p["profile_index"] = idx
            p["profile_source"] = url
            print("   rebuilt", p["tilt"], os.path.getsize(path), "bytes")
        else:
            print("   FAILED")
    json.dump(data, open(PRODUCTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
