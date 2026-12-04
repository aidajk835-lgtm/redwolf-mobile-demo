"""Re-derive gun / handgun / long-gun flags for every product.

The original importer treated anything containing a gun model code as a gun, so
parts that merely *fit* a rifle ("... Gearbox Set for M4 AEG") got a rotated
long-gun card. This re-runs the classifier over data/products.json, clears the
rotated assets for items that turn out to be parts or accessories, and reports
what moved. Assets that are no longer referenced are deleted.

Usage: python reclassify_products.py [--dry-run]
"""
import json
import os
import sys

from select_profile_images import (
    LONG_RE,
    is_gun_product,
    is_handgun_product,
    simplify_name,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, "data", "products.json")


def main():
    dry = "--dry-run" in sys.argv
    data = json.load(open(PRODUCTS, encoding="utf-8"))
    products = data["products"]

    demoted, promoted, newly_long = [], [], []
    freed = []

    for p in products:
        was_gun = bool(p.get("gun"))
        gun = is_gun_product(p["name"])
        pistol = is_handgun_product(p["name"]) if gun else False
        long_gun = gun and not pistol and bool(LONG_RE.search(p["name"]))

        if was_gun and not gun:
            demoted.append(p)
            if p.get("tilt"):
                freed.append(p["tilt"])
            p["tilt"] = None
            p["profile_index"] = None
            p["profile_source"] = None
            # fall back to the live catalogue photo for the square card
            p["image"] = p.get("src_image") or p["image"]
        elif not was_gun and gun:
            promoted.append(p)

        # a long-gun card only makes sense when we actually have a rotated asset
        if long_gun and not p.get("tilt"):
            newly_long.append(p)
            long_gun = False

        p["gun"] = gun
        p["pistol"] = pistol
        p["long"] = long_gun
        p["shortName"] = simplify_name(p["name"])

    still_used = {p["tilt"] for p in products if p.get("tilt")}
    orphans = sorted({f for f in freed if f not in still_used})

    print(f"products: {len(products)}")
    print(f"demoted to part/accessory: {len(demoted)}")
    for p in demoted[:12]:
        print("   -", p["sku"], "|", p["name"][:70])
    print(f"promoted to gun: {len(promoted)}")
    for p in promoted[:8]:
        print("   +", p["sku"], "|", p["name"][:70])
    print(f"gun + long but no tilt asset yet (kept square): {len(newly_long)}")
    print(f"orphan tilt assets to delete: {len(orphans)}")

    if dry:
        print("\ndry run - nothing written")
        return

    json.dump(data, open(PRODUCTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    removed = 0
    for rel in orphans:
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            os.remove(path)
            removed += 1
    print(f"wrote data/products.json, deleted {removed} orphan asset(s)")


if __name__ == "__main__":
    main()
