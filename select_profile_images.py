"""Pick the best left-profile gallery image (1-4) for each product.

Heuristic: left-facing flat profile = wide bounding box, low vertical drift,
more visual mass on the right (stock) than the left (barrel).
Pistols prefer image 3 as requested, with the same detector as fallback.
"""
import json, os, re, io, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, 'data', 'products.json')
UA = {'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile Safari/604.1'}

PISTOL_RE = re.compile(r'pistol|hi.?capa|1911|glock|p38|mk23|usp|m9|beretta|revolver|python|model gun', re.I)
MAGAZINE_RE = re.compile(r'magazines?', re.I)
GUN_RE = re.compile(r'pistol|rifle|smg|sbr|model gun|sniper|shotgun|revolver|grenade launcher|machine gun|lmg|bullpup|carbine|pdw|\bvks\b|barret|\bsrs\b|\bdmr\b|\bm4\b|\bak\d+|hk\d+', re.I)
NON_GUN_RE = re.compile(r'magazine|vest|loader|rail|kit|adaptor|pouch|battery|holster|mask|glove|helmet|apparel|optic|speed loader|\bbb\b', re.I)
# Component / spare-part nouns. A product whose name is *about* one of these is an
# accessory, even when the name cites a gun model it fits ("... for Tokyo Marui M4 AEG").
PART_RE = re.compile(r'''
    gearbox|gear\ box|engine|nozzle|hop.?up|bucking|piston|cylinder|tappet|mosfet
  |\bmotor\b|spring\ guide|\bspring\b|inner\ barrel|outer\ barrel|barrel
  |suppressor|silencer|handguard|hand\ guard|\brail\b|\bmount\b|\bsling\b
  |trigger|selector|charging\ handle|buffer\ tube|\breceiver\b|\bvalve\b
  |magazine|\bmag\b|loader|seal|gasket|o-?\s*ring|\bscrew\b|\bpin\b|shim|bushing
  |magwell|sear|slide|\bhammer\b|strut|latch|\bcover\b|\bbolt\b|gear\ set
  |\bstock\b|\bbuffer\b|\barm\b|bipod|cartridge|\bshells?\b|tripod|\bcase\b|tracer
  |rifle\s?scope|rifle\s?cope|\bscope\b|\bgrip\b|forend|safety|\bsafty\b|\brod\b|\bplate\b|\blight\b
  |kit|spare|\bparts?\b|adaptor|adapter|pouch|battery|holster|optic|\bscope\b
''', re.I | re.X)
# Whole-gun nouns. Only these, found outside parentheses and before any
# "for ..." compatibility clause, mean the listing is a firearm.
WHOLE_GUN_RE = re.compile(r'''
    \brifles?\b|\bpistols?\b|\bsmg\b|\bsbr\b|model\ gun|\bsniper\b|\bshotgun\b
  |\brevolver\b|grenade\ launcher|machine\ gun|\blmg\b|bullpup|\bcarbine\b|\bpdw\b
  |\bgbb\b|\bgbbr\b|\baeg\b|airsoft\ gun
''', re.I | re.X)
LONG_RE = re.compile(r'rifle|smg|sniper|shotgun|grenade launcher|machine gun|lmg|bullpup|carbine|pdw|bren|thompson|groza|p90|mp5|mp7|scar|hk416|ak74|m4|ar-?15|vks|barret|srs|mws|sbr|dmr|\b416\b', re.I)
# User rule (2026-12-04): a listing with "tracer" in the descriptive part of its
# name is ~90% an accessory/other, not a firearm. Applied to the *head* only, so
# "5KU Shotgun Blaster Tracer" is 'other' while "MCX GBBR w/ Tracer" stays a gun.
TRACER_RE = re.compile(r'tracer', re.I)
IMAGE_OVERRIDES = [
    ('NOVH-SSP1-GBB', 2),
    ('ACT-4580750660106', 2),
    ('STR-MX-03', 3),
    ('DE-GBB-G108A-02-8.5-TAN', 3),
    ('DE-GBB-G108A-02-8.5-BK', 3),
    ('GHK-GBB-MK12-V3', 3),
    # image 1 is the only clean flat left-facing profile; image 3 is a receiver close-up
    ('AG-LT-MK1GBB', 1),
    # image 1 is left-facing and clean; image 3 is a right-facing 3/4 view
    ('RWAGUM-GR-01-0004', 1),
    # image 3 is a tight crop (stock only, no muzzle); image 4 shows the whole rifle
    ('SAL-GBB-S001-3E-SB-DE', 4),
]


def _head(name):
    """The part of a product name that describes the product itself.

    Drops parenthetical qualifiers, any fitment tail after "for ..." / "w/ ...",
    and any " - variant" tail once a firearm noun has already appeared. So
    "ARES HPA Engine Gearbox Set V2 for Tokyo Marui / Ares M4 AEG Series (Gen 2)"
    reduces to "ARES HPA Engine Gearbox Set V2" - the M4 is only a compatibility note.
    """
    base = re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', name)
    base = re.split(r'\s+(?:for|with)\s+|\s+w/\s*', base, maxsplit=1, flags=re.I)[0]
    head, sep, tail = base.partition(' - ')
    if sep and WHOLE_GUN_RE.search(head):
        base = head
    return re.sub(r'\s+', ' ', base).strip()


def _last_match(rx, text):
    last = None
    for m in rx.finditer(text):
        last = m.end()
    return last


def is_gun_product(name):
    """True only when the listing is a whole firearm, not a part that fits one.

    Compares where the firearm noun and the component noun appear: whichever comes
    later in the name is what the product actually is. "... GBB Hop Up Set" is a
    part, "... GBB Airsoft Rifle" is a rifle, and "... Spring Airsoft Pistol" is a
    pistol despite the word "spring".
    """
    head = _head(name)
    if not head:
        return False
    # "tracer" in the product's own description almost always means a tracer unit,
    # tracer BBs or a tracer-equipped suppressor - never the whole gun.
    if TRACER_RE.search(head):
        return False
    # checked against the head only: "Pistol w/ Conversion Kit" is still a pistol
    if NON_GUN_RE.search(head):
        return False
    gun_at = _last_match(WHOLE_GUN_RE, head)
    part_at = _last_match(PART_RE, head)
    if gun_at is None and part_at is None:
        return bool(GUN_RE.search(head))
    if part_at is None:
        return True
    if gun_at is None:
        return False
    return gun_at > part_at


def is_handgun_product(name):
    return is_gun_product(name) and bool(PISTOL_RE.search(name))


def simplify_name(name):
    n = re.sub(r'\s+', ' ', name).strip()
    n = re.sub(r'\bAirsoft\b', ' ', n, flags=re.I)
    n = re.sub(r'\s+', ' ', n).strip()
    n = re.sub(r'\b(?:Green Gas|Gas|GBB) Pistols?\b', 'GBB', n, flags=re.I)
    n = re.sub(r'\bCO2 Pistols?\b', 'CO2', n, flags=re.I)
    n = re.sub(r'\b(?:Green Gas|Gas|GBB|GBBR) Rifles?\b', 'GBBR', n, flags=re.I)
    n = re.sub(r'\b(?:AEG|Electric) Rifles?\b', 'AEG', n, flags=re.I)
    n = re.sub(r'\b(?:Green Gas|Gas) Magazines?\b', 'MAG', n, flags=re.I)
    n = re.sub(r'\bMagazines?\b', 'MAG', n, flags=re.I)
    n = re.sub(r'\bRifles?\b', ' ', n, flags=re.I)
    n = re.sub(r'\bPistols?\b', ' ', n, flags=re.I)
    n = re.sub(r'\s+', ' ', n).strip()
    n = re.sub(r'\s+([,)])', r'\1', n)
    n = re.sub(r'\s+-\s+', ' - ', n)
    return n.strip(' -,')


def fetch(url, timeout=35):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read()


def gallery_urls(product_url, src_image):
    urls = []
    try:
        page = fetch(product_url).decode('utf-8', 'ignore')
        for u in re.findall(r'"full":"([^"]+)"', page):
            u = u.replace('\\/', '/')
            if u.startswith('https://www.redwolfairsoft.com/media/catalog/product/') and u not in urls:
                urls.append(u)
            if len(urls) >= 4:
                break
    except Exception as e:
        print('  gallery page failed', product_url, e)
    if not urls and '-1L' in src_image:
        urls = [src_image.replace('-1L', f'-{i}L') for i in range(1, 5)]
    return urls[:4]


def score_image(data, handgun=False):
    """Score flat left-profile likelihood and reject steep/downward views.

    Metrics: bounding aspect ratio, top-axis slope, muzzle direction and silhouette fill.
    Handguns use right-vs-left visual mass for direction; long guns use edge thickness
    (thin muzzle end vs thicker stock/grip end).
    """
    im = Image.open(io.BytesIO(data)).convert('RGB')
    if im.width < 300 or im.height < 200:
        return -99, [0, 0, 0, 0]
    a = np.asarray(im).astype(np.int16)
    mask = a.min(axis=2) < 235
    ys, xs = np.where(mask)
    if len(xs) < 100:
        return -99, [0, 0, 0, 0]
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    w, h = x1 - x0 + 1, y1 - y0 + 1
    ar = w / h
    pts = []
    counts = []
    for x in range(x0, x1 + 1):
        yy = np.where(mask[:, x])[0]
        yy = yy[yy <= y0 + int(h * 0.32)]
        if len(yy):
            pts.append((x - x0, yy.mean()))
        counts.append(mask[:, x].sum())
    if len(pts) < 10:
        return -99, [0, 0, 0, 0]
    cx = np.array([p[0] for p in pts], dtype=float)
    cy = np.array([p[1] for p in pts], dtype=float)
    top_slope = np.polyfit(cx / (w - 1), cy, 1)[0] / h
    cnt = np.array(counts, dtype=float)
    half = w // 2
    left, right = cnt[:half].sum(), cnt[half:].sum()
    rl = (right - left) / (right + left) if (right + left) else 0
    edge_n = max(3, int(w * 0.06))
    left_edge, right_edge = cnt[:edge_n].mean(), cnt[-edge_n:].mean()
    edge_dir = (right_edge - left_edge) / (right_edge + left_edge) if (right_edge + left_edge) else 0
    direction = rl if handgun else edge_dir
    fill = float(mask[y0:y1 + 1, x0:x1 + 1].mean())
    metrics = [round(float(ar), 2), round(float(top_slope), 3), round(float(direction), 3), round(fill, 3)]
    if ar < 1.05 or abs(top_slope) > 0.24:
        return -99, metrics
    score = 0.8 * ar + 1.5 * direction - 2.5 * abs(top_slope) - 4.0 * max(0, fill - 0.48)
    return round(float(score), 3), metrics


def make_tilt(data, path):
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if min(r, g, b) > 240:
                px[x, y] = (r, g, b, 0)
    rot = im.rotate(-60, expand=True, resample=Image.BICUBIC)
    bbox = rot.getbbox()
    if not bbox:
        return False
    rot = rot.crop(bbox)
    if rot.height > 430:
        rot = rot.resize((max(1, int(rot.width * 430 / rot.height)), 430), Image.LANCZOS)
    rot.save(path, optimize=True)
    return True


def process(p):
    name = p['name']
    src = p.get('src_image', p['image'])
    old, price = p.get('old'), p.get('price')
    p['shortName'] = simplify_name(name)
    p['discount'] = int(round((old - price) / old * 100)) if old and price and old > price else None
    gun = is_gun_product(name)
    handgun = is_handgun_product(name) if gun else False
    is_long = gun and not handgun and bool(LONG_RE.search(name))
    if not gun:
        first = f"assets/products/{p['id']}.jpg"
        first_path = os.path.join(ROOT, first)
        if not os.path.exists(first_path):
            try:
                open(first_path, 'wb').write(fetch(src))
            except Exception:
                first = p['image']
        p.update({'image': first, 'tilt': None, 'long': False, 'pistol': False,
                  'gun': False, 'profile_index': 1, 'profile_source': src,
                  'profile_metrics': None})
        return p
    urls = gallery_urls(p['url'], src)
    downloaded = []
    for u in urls:
        try:
            b = fetch(u)
            im = Image.open(io.BytesIO(b))
            if im.width >= 300 and im.height >= 200:
                downloaded.append((u, b))
        except Exception:
            continue
    if not downloaded:
        p.update({'long': is_long, 'pistol': handgun, 'gun': True,
                  'tilt': None, 'profile_index': 1, 'profile_source': src})
        return p
    scored = [(score_image(b, handgun), i, u, b) for i, (u, b) in enumerate(downloaded)]
    chosen = max(scored, key=lambda x: x[0][0])
    for key, idx in IMAGE_OVERRIDES:
        if key.lower() in src.lower() or key.lower() in name.lower():
            matches = [s for s in scored if s[1] == idx - 1]
            if matches:
                chosen = matches[0]
            break
    (score, metrics), chosen_i, chosen_u, chosen_b = chosen
    pid = p['id']
    profile_path = f'assets/products/{pid}_profile.jpg'
    im = Image.open(io.BytesIO(chosen_b)).convert('RGB')
    if im.width > 720:
        im = im.resize((720, int(im.height * 720 / im.width)), Image.LANCZOS)
    im.save(os.path.join(ROOT, profile_path), quality=88, optimize=True)
    tilt_path = None
    if is_long:
        tilt_path = f'assets/products/{pid}_tilt.png'
        if not make_tilt(chosen_b, os.path.join(ROOT, tilt_path)):
            tilt_path = None
    p.update({'image': profile_path, 'tilt': tilt_path, 'long': is_long,
              'pistol': handgun, 'gun': True, 'profile_index': chosen_i + 1,
              'profile_source': chosen_u, 'profile_metrics': metrics,
              'source3': chosen_u})
    return p


def main():
    d = json.load(open(DATA, encoding='utf-8'))
    with ThreadPoolExecutor(max_workers=8) as ex:
        items = list(ex.map(process, d['products']))
    d['products'] = items
    json.dump(d, open(DATA, 'w', encoding='utf-8'), indent=1)
    from collections import Counter
    print('products', len(items), 'guns', sum(1 for p in items if p.get('gun')),
          'long', sum(1 for p in items if p['long']),
          'handgun tilt', sum(1 for p in items if p.get('pistol') and p['tilt']),
          'non-gun', sum(1 for p in items if not p.get('gun')),
          'profile indexes', Counter(p.get('profile_index') for p in items))
    for p in items:
        if any(k in (p['name'] + ' ' + p.get('profile_source', '')) for k in
               ['Authority Elite MWS SBR', 'NOVH-SSP1-GBB', 'STR-MX-03',
                'DE-GBB-G108A-02-8.5-BK', 'ACT-4580750660106', 'PANTAC']):
            print('FLAGGED:', p['name'][:52], '-> image', p.get('profile_index'),
                  p.get('profile_metrics'), 'long', p['long'], 'tilt', bool(p['tilt']))


if __name__ == '__main__':
    main()
