"""Merge the full live in-stock Best Sellers catalog into the demo.

Existing curated records (manual gallery index overrides, generated profile /
tilt assets) are reused unchanged. Only genuinely new products get new assets.
"""
import hashlib, json, os
from concurrent.futures import ThreadPoolExecutor

from prepare_assets import LONG_RE, fetch, valid_photo
from select_profile_images import (
    is_gun_product, is_handgun_product, simplify_name,
    process as select_profile,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(ROOT, 'data', 'products.json')
CATALOG = os.path.join(os.path.dirname(ROOT), '_redwolf_research', 'catalog_instock.json')


def discount_of(old, price):
    return int(round((old - price) / old * 100)) if old and old > price else None


def make_id(url, used):
    digest = hashlib.md5(url.encode()).hexdigest()
    for n in (10, 12, 14, 16):
        candidate = digest[:n]
        if candidate not in used:
            return candidate
    raise RuntimeError('could not allocate a unique product id')


def bought_of(pid):
    return [20, 50, 100, 200, 500][int(hashlib.md5(pid.encode()).hexdigest(), 16) % 5]


def download_base(p):
    path = os.path.join(ROOT, p['image'])
    if valid_photo(path):
        return True
    return fetch(p['src_image'], path)


def safe_profile(p):
    if not p.get('gun'):
        return p
    try:
        return select_profile(p)
    except Exception as e:
        print('  profile failed:', p['name'][:48], e)
        return p


def main():
    data = json.load(open(PRODUCTS, encoding='utf-8'))
    catalog = json.load(open(CATALOG, encoding='utf-8'))
    live = [c for c in catalog if c['section'] == 'Best Sellers']
    live_urls = {c['url'] for c in live}

    old_products = data['products']
    by_url = {p['url']: p for p in old_products}
    used_ids = {p['id'] for p in old_products}

    products = []
    new_products = []
    reused = 0

    for c in live:
        p = by_url.get(c['url'])
        if p:
            reused += 1
            p['tab'] = 'Best Sellers'
            p['tabs'] = ['Best Sellers']
            p['name'] = c['name']
            p['sku'] = c.get('sku') or p.get('sku')
            p['price'] = c['price']
            p['old'] = c.get('old')
            p['discount'] = discount_of(c.get('old'), c['price'])
            products.append(p)
            continue

        pid = make_id(c['url'], used_ids)
        used_ids.add(pid)
        gun = is_gun_product(c['name'])
        handgun = is_handgun_product(c['name']) if gun else False
        is_long = gun and not handgun and bool(LONG_RE.search(c['name']))
        base = c['image']
        image = f'assets/products/{pid}.jpg'
        p = {
            'id': pid,
            'name': c['name'],
            'shortName': simplify_name(c['name']),
            'url': c['url'],
            'tab': 'Best Sellers',
            'tabs': ['Best Sellers'],
            'price': c['price'],
            'old': c.get('old'),
            'discount': discount_of(c.get('old'), c['price']),
            'image': image,
            'tilt': f'assets/products/{pid}_tilt.png' if is_long else None,
            'long': is_long,
            'pistol': handgun,
            'gun': gun,
            'src_image': base,
            'source3': base.replace('-1L', '-3L') if '-1L' in base else base,
            'bought': bought_of(pid),
            'sku': c.get('sku'),
        }
        products.append(p)
        new_products.append(p)

    # Curated products no longer in the live in-stock list stay available only
    # in the Recommendation feed, so Best Sellers is an exact live reflection.
    for p in old_products:
        if p['url'] in live_urls:
            continue
        if p.get('tab') == 'Best Sellers':
            p['tab'] = 'Recommendation'
        p['tabs'] = [p.get('tab', 'Recommendation')]
        products.append(p)

    print('live best sellers', len(live), 'reused curated', reused, 'new', len(new_products))

    with ThreadPoolExecutor(max_workers=10) as ex:
        ok = list(ex.map(download_base, new_products))
    print('base images ready', sum(1 for x in ok if x), '/', len(new_products))

    with ThreadPoolExecutor(max_workers=8) as ex:
        processed = list(ex.map(safe_profile, new_products))
    # replace new products with the enriched copies
    by_id = {p['id']: p for p in processed}
    products = [by_id.get(p['id'], p) if p in new_products else p for p in products]

    data['products'] = products
    json.dump(data, open(PRODUCTS, 'w', encoding='utf-8'), indent=1)

    from collections import Counter
    print('total products', len(products))
    print('Best Sellers', sum(1 for p in products if 'Best Sellers' in p.get('tabs', [p.get('tab')])))
    print('tabs', Counter(p.get('tab') for p in products))
    print('guns', sum(1 for p in products if p.get('gun')),
          'long tilts', sum(1 for p in products if p.get('tilt')))
    missing = [p['name'][:40] for p in products if 'Best Sellers' in p.get('tabs', []) and not os.path.exists(os.path.join(ROOT, p['tilt'] or p['image']))]
    print('missing best-seller assets', len(missing), missing[:5])


if __name__ == '__main__':
    main()
