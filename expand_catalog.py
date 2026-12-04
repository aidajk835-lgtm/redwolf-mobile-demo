"""Import every unique product from the live category catalog.

The catalog JSON is produced by `_redwolf_research/scrape_instock.py`, which
walks every paginated category page. Existing curated records keep their
local assets and manual image choices; new products reference the live
catalog image, and new long guns get a local 60-degree tilt asset.
"""
import hashlib, io, json, os, re
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from prepare_assets import LONG_RE
from select_profile_images import (
    fetch as fetch_bytes, gallery_urls, is_gun_product, is_handgun_product,
    make_tilt, simplify_name,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, 'data', 'products.json')
CATALOG = os.path.join(os.path.dirname(ROOT), '_redwolf_research', 'catalog_instock.json')
SECTION_ORDER = ['Best Sellers', 'New Arrival', 'SALE', 'Pre-Orders', 'Back in Stock', 'REDWOLF CUSTOM']


def discount_of(old, price):
    return int(round((old - price) / old * 100)) if old and price and old > price else None


def make_id(url, used):
    digest = hashlib.md5(url.encode()).hexdigest()
    for n in (10, 12, 14, 16):
        candidate = digest[:n]
        if candidate not in used:
            return candidate
    raise RuntimeError('could not allocate a unique product id')


def bought_of(pid):
    return [20, 50, 100, 200, 500][int(hashlib.md5(pid.encode()).hexdigest(), 16) % 5]


def source_candidates(base):
    """Try the 3rd gallery image first, then 2nd and 1st, preserving -1La suffixes."""
    out = []
    m = re.search(r'-1L([a-z]?)\.(jpe?g|png)', base, re.I)
    if m:
        for n in ('3', '2'):
            out.append(base[:m.start()] + f'-{n}L{m.group(1)}.' + m.group(2))
    out.append(base)
    return list(dict.fromkeys(out))


def image_ok(data):
    try:
        if len(data) < 5000:
            return False
        im = Image.open(io.BytesIO(data))
        return im.width >= 300 and im.height >= 200
    except Exception:
        return False


def build_tilt(p):
    """Download a usable gallery image and save the rotated PNG for a long gun."""
    path = os.path.join(ROOT, p['tilt'])
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return True
    candidates = source_candidates(p['src_image'])
    for url in candidates:
        try:
            data = fetch_bytes(url)
            if image_ok(data) and make_tilt(data, path):
                p['source3'] = url
                p['profile_index'] = 3 if '-3L' in url else (2 if '-2L' in url else 1)
                return True
        except Exception:
            pass
    # Fallback: read the real gallery JSON from the product page.
    try:
        urls = gallery_urls(p['url'], p['src_image'])
        for idx in (2, 1, 0, 3):
            if idx >= len(urls):
                continue
            try:
                data = fetch_bytes(urls[idx])
                if image_ok(data) and make_tilt(data, path):
                    p['source3'] = urls[idx]
                    p['profile_index'] = idx + 1
                    return True
            except Exception:
                continue
    except Exception:
        pass
    p['tilt'] = None
    return False


def main():
    old_data = json.load(open(PRODUCTS, encoding='utf-8'))
    catalog = json.load(open(CATALOG, encoding='utf-8'))

    by_url = {}
    sections_by_url = {}
    for row in catalog:
        by_url.setdefault(row['url'], row)
        sections_by_url.setdefault(row['url'], set()).add(row['section'])

    old_by_url = {p['url']: p for p in old_data['products']}
    used_ids = {p['id'] for p in old_data['products']}
    products, new_products = [], []
    reused = 0

    for url, row in by_url.items():
        sections = [s for s in SECTION_ORDER if s in sections_by_url[url]]
        canonical = sections[0]
        p = old_by_url.get(url)
        if p:
            reused += 1
            p['tabs'] = sections
            p['tab'] = canonical
            p['name'] = row['name']
            p['sku'] = row.get('sku') or p.get('sku')
            p['price'] = row['price']
            p['old'] = row.get('old')
            p['discount'] = discount_of(row.get('old'), row['price'])
            products.append(p)
            continue

        pid = make_id(url, used_ids)
        used_ids.add(pid)
        gun = is_gun_product(row['name'])
        handgun = is_handgun_product(row['name']) if gun else False
        is_long = gun and not handgun and bool(LONG_RE.search(row['name']))
        p = {
            'id': pid,
            'name': row['name'],
            'shortName': simplify_name(row['name']),
            'url': url,
            'tab': canonical,
            'tabs': sections,
            'price': row['price'],
            'old': row.get('old'),
            'discount': discount_of(row.get('old'), row['price']),
            'image': row['image'],
            'tilt': f'assets/products/{pid}_tilt.png' if is_long else None,
            'long': is_long,
            'pistol': handgun,
            'gun': gun,
            'src_image': row['image'],
            'source3': None,
            'profile_index': None,
            'bought': bought_of(pid),
            'sku': row.get('sku'),
        }
        products.append(p)
        new_products.append(p)

    # Keep previously curated products that are no longer in the live catalog
    # available in Recommendation, but never inside a live category tab.
    live_urls = set(by_url)
    for p in old_data['products']:
        if p['url'] in live_urls:
            continue
        p['tab'] = 'Recommendation'
        p['tabs'] = ['Recommendation']
        products.append(p)

    tilt_jobs = [p for p in new_products if p.get('tilt')]
    print('catalog urls', len(by_url), 'reused', reused, 'new', len(new_products), 'new long tilts', len(tilt_jobs))

    with ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(build_tilt, tilt_jobs))
    print('tilt assets ready', sum(1 for x in results if x), '/', len(tilt_jobs))

    old_data['products'] = products
    json.dump(old_data, open(PRODUCTS, 'w', encoding='utf-8'), indent=1)

    from collections import Counter
    print('total products', len(products))
    for section in SECTION_ORDER:
        print(section, sum(1 for p in products if section in p.get('tabs', [])))
    print('tab field', Counter(p.get('tab') for p in products))
    print('guns', sum(1 for p in products if p.get('gun')),
          'long', sum(1 for p in products if p.get('long')),
          'tilts', sum(1 for p in products if p.get('tilt')))


if __name__ == '__main__':
    main()
