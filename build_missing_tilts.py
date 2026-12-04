"""Build 60-degree assets for long guns that do not have one yet.

Every gallery image is scored for "flat left profile" quality and the best one
wins, instead of guessing from the -1L/-2L/-3L filename. Then the product is
flagged as a long gun so it gets the tall rotated card.
"""
import io
import json
import os

from PIL import Image

from select_profile_images import (
    LONG_RE,
    fetch,
    gallery_urls,
    is_gun_product,
    is_handgun_product,
    make_tilt,
    score_image,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, "data", "products.json")


def usable(data):
    try:
        if len(data) < 5000:
            return False
        im = Image.open(io.BytesIO(data))
        return im.width >= 300 and im.height >= 200
    except Exception:
        return False


def main():
    data = json.load(open(PRODUCTS, encoding="utf-8"))
    todo = [p for p in data["products"]
            if is_gun_product(p["name"]) and not is_handgun_product(p["name"])
            and LONG_RE.search(p["name"]) and not p.get("tilt")]
    print(f"{len(todo)} long guns without a rotated asset")

    done = 0
    for p in todo:
        urls = gallery_urls(p["url"], p.get("src_image") or p["image"])
        best = None
        for i, u in enumerate(urls, 1):
            try:
                d = fetch(u)
            except Exception:
                continue
            if not usable(d):
                continue
            s, metrics = score_image(d)
            if best is None or s > best[0]:
                best = (s, i, u, d, metrics)
        if not best or best[0] < 0:
            print("  skip", p["sku"], "- no usable gallery image")
            continue
        s, idx, u, d, metrics = best
        rel = f"assets/products/{p['id']}_tilt.png"
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not make_tilt(d, path):
            print("  skip", p["sku"], "- tilt failed")
            continue
        p["tilt"] = rel
        p["profile_index"] = idx
        p["profile_source"] = u
        p["long"] = True
        done += 1
        print(f"  {p['sku']:<22} img #{idx} score {s:<7} {p['name'][:52]}")

    json.dump(data, open(PRODUCTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"built {done} asset(s)")


if __name__ == "__main__":
    main()
