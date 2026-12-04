"""Re-point an existing product at a specific gallery image and rebuild its asset.

The catalog importer guesses the profile shot from the `-2L` filename pattern,
which is sometimes a rear/three-quarter view. This script applies explicit
per-SKU fixes from `select_profile_images.IMAGE_OVERRIDES` to products that are
already in data/products.json, regenerating the rotated asset and recording
which gallery image was used.

Usage:  python apply_image_overrides.py [SKU ...]
        (no args = apply every override found in the catalog)
"""
import io
import json
import os
import sys

from PIL import Image

from select_profile_images import (
    IMAGE_OVERRIDES,
    fetch,
    gallery_urls,
    is_gun_product,
    is_handgun_product,
    make_tilt,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, "data", "products.json")


def image_ok(data):
    try:
        if len(data) < 5000:
            return False
        im = Image.open(io.BytesIO(data))
        return im.width >= 300 and im.height >= 200
    except Exception:
        return False


def apply_one(p, index):
    urls = gallery_urls(p["url"], p.get("src_image") or p["image"])
    if not urls:
        print("  no gallery urls")
        return False
    if index > len(urls):
        print(f"  gallery only has {len(urls)} images, wanted #{index}")
        return False
    url = urls[index - 1]
    print("  chosen", url.split("/")[-1])
    data = fetch(url)
    if not image_ok(data):
        print("  image too small, aborting")
        return False

    p["profile_index"] = index
    p["profile_source"] = url

    if p.get("tilt"):
        path = os.path.join(ROOT, p["tilt"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if make_tilt(data, path):
            print("  rebuilt", os.path.relpath(path, ROOT), os.path.getsize(path), "bytes")
        else:
            print("  make_tilt failed")
            return False
    elif p.get("gun") and not p.get("pistol"):
        p["id"] = p.get("id") or "tmp"
        p["tilt"] = f"assets/products/{p['id']}_tilt.png"
        path = os.path.join(ROOT, p["tilt"])
        if make_tilt(data, path):
            print("  created", os.path.relpath(path, ROOT))
        else:
            return False
    return True


def main():
    wanted = set(sys.argv[1:])
    data = json.load(open(PRODUCTS, encoding="utf-8"))
    products = data["products"]

    targets = []
    for key, index in IMAGE_OVERRIDES:
        if wanted and key not in wanted:
            continue
        for p in products:
            blob = f"{p.get('sku') or ''} {p.get('url') or ''} {p.get('name') or ''}"
            if key in blob:
                targets.append((p, index, key))
                break

    if not targets:
        print("no matching products")
        return

    changed = 0
    for p, index, key in targets:
        print(f"\n{key} -> gallery #{index}  |  {p['name'][:60]}")
        if apply_one(p, index):
            changed += 1

    if changed:
        json.dump(data, open(PRODUCTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"\nupdated {changed} product(s) in data/products.json")


if __name__ == "__main__":
    main()
