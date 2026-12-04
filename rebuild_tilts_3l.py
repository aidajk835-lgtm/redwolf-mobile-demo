"""Rebuild every long-gun tilt asset with `-3L` as the first guess.

The catalogue photo for a product is `...-1L.jpg`, and the gallery follows the
`-2L / -3L / -4L` suffix pattern. Image 3 is the most reliable flat side profile
in practice, so it is now the priority guess for every long gun.

Order of attempts:
  1. the `-3L` file derived from the current source name (keeps any `a` suffix),
  2. the 3rd entry of the real gallery JSON,
  3. the best scoring image of the four (previous behaviour), so a product whose
     image 3 is missing or unusable still gets a card.
"""
import json
import os
import re
import sys

from PIL import Image
import io

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from expand_catalog import image_ok                     # noqa: E402
from select_profile_images import (                     # noqa: E402
    ROOT, DATA, IMAGE_OVERRIDES, fetch, gallery_urls, make_tilt, score_image,
)

PRODUCTS = DATA


def override_index(p):
    """An explicit per-SKU gallery pick wins over the blanket `-3L` guess."""
    blob = f"{p.get('sku') or ''} {p.get('url') or ''} {p.get('name') or ''}".lower()
    for key, idx in IMAGE_OVERRIDES:
        if key.lower() in blob and idx != 3:
            return idx
    return None

THIRD_RE = re.compile(r'-(\d)L([a-z]?)\.(jpe?g|png)$', re.I)


def third_of(src):
    """Return the `-3L` sibling of a `-1L`/`-2L`/`-4L` source URL, if derivable."""
    m = THIRD_RE.search(src)
    if not m:
        return None
    return src[:m.start()] + '-3L' + m.group(2) + '.' + m.group(3)


def usable(data):
    if not image_ok(data):
        return False
    score, _ = score_image(data)
    return score > -99          # -99 means "not a side profile at all"


def rebuild(p):
    path = os.path.join(ROOT, p['tilt'])
    src = p.get('profile_source') or p.get('src_image') or p.get('image')
    tried = []

    forced = override_index(p)
    if forced:
        try:
            urls = gallery_urls(p['url'], p.get('src_image') or p.get('image'))
            u = urls[forced - 1]
            data = fetch(u)
            if make_tilt(data, path):
                return forced, u, 'override'
        except Exception:
            pass

    # 1. -3L derived from the current source
    cand = third_of(src)
    if cand:
        tried.append(cand)
        try:
            data = fetch(cand)
            if usable(data) and make_tilt(data, path):
                return 3, cand, 'suffix-3L'
        except Exception:
            pass

    # 2. real gallery, 3rd image first
    try:
        urls = gallery_urls(p['url'], p.get('src_image') or p.get('image'))
        if len(urls) >= 3 and urls[2] not in tried:
            tried.append(urls[2])
            try:
                data = fetch(urls[2])
                if usable(data) and make_tilt(data, path):
                    return 3, urls[2], 'gallery-3'
            except Exception:
                pass
        # 3. fall back to the best scored image
        scored = []
        for i, u in enumerate(urls[:4]):
            try:
                b = fetch(u)
                if image_ok(b):
                    scored.append((score_image(b)[0], i + 1, u, b))
            except Exception:
                continue
        if scored:
            score, idx, u, b = max(scored, key=lambda x: x[0])
            if make_tilt(b, path):
                return idx, u, 'scored'
    except Exception as e:
        print('   gallery failed:', e)

    return None, None, 'failed'


def main():
    data = json.load(open(PRODUCTS, encoding='utf-8'))
    products = data['products']
    longs = [p for p in products if p.get('long') and p.get('tilt')]

    only = sys.argv[1:] if len(sys.argv) > 1 else None
    if only:
        longs = [p for p in longs if p['sku'] in only or any(o in p['sku'] for o in only)]

    changed = failed = 0
    for p in longs:
        if p.get('profile_index') == 3 and not only:
            continue
        idx, url, how = rebuild(p)
        if idx is None:
            failed += 1
            print('FAILED', p['sku'], p['name'][:60])
            continue
        p['profile_index'] = idx
        if url:
            p['profile_source'] = url
        changed += 1
        print(f"{p['sku']:<26} -> #{idx} ({how})")

    json.dump(data, open(PRODUCTS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\nrebuilt {changed}, failed {failed}, long guns total {len(longs)}')


if __name__ == '__main__':
    main()
