"""Turn off the rotated long-gun cards.

Every rifle used to get a `-60 deg` rotated card built from a gallery profile
shot. The rotation was reverted by request: rifle cards now show the original
catalogue photo (`src_image`, i.e. the `-1L` image) upright, exactly like the
pistol cards.

The generated `*_tilt.png` files are left on disk (no longer referenced) so the
change can be undone without re-downloading anything.

Usage: python revert_long_tilts.py [--dry-run]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, "data", "products.json")


def main():
    dry = "--dry-run" in sys.argv
    data = json.load(open(PRODUCTS, encoding="utf-8"))
    products = data["products"]

    changed = 0
    for p in products:
        if not p.get("tilt"):
            continue
        first = p.get("src_image") or p["image"]
        p["tilt"] = None
        p["image"] = first
        p["profile_index"] = 1
        p["profile_source"] = first
        p["profile_metrics"] = None
        changed += 1

    print(f"un-rotated {changed} long-gun card(s); {len(products)} products total")

    if dry:
        print("dry run - nothing written")
        return

    json.dump(data, open(PRODUCTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    used = {p["tilt"] for p in products if p.get("tilt")}
    on_disk = [f for f in os.listdir(os.path.join(ROOT, "assets", "products")) if f.endswith("_tilt.png")]
    print(f"tilt assets kept on disk: {len(on_disk)} (referenced: {len(used)})")


if __name__ == "__main__":
    main()
