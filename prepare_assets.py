"""Prepare real RedWolf assets for the mobile UI demo (no API keys required)."""
import json, os, re, hashlib, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from select_profile_images import is_gun_product, is_handgun_product

ROOT = os.path.dirname(os.path.abspath(__file__))
RESEARCH = os.path.join(os.path.dirname(ROOT), '_redwolf_research')
DATA = os.path.join(ROOT, 'data')
ASSETS = os.path.join(ROOT, 'assets')
os.makedirs(DATA, exist_ok=True)
os.makedirs(os.path.join(ASSETS, 'banners'), exist_ok=True)
os.makedirs(os.path.join(ASSETS, 'products'), exist_ok=True)
os.makedirs(os.path.join(ASSETS, 'icons'), exist_ok=True)

UA = {'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile Safari/604.1'}

BANNERS = [
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/c/y/cybermonday_mobile_1.jpeg','https://www.redwolfairsoft.com/shop-all-airsoft-deals/all-deals'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/u/s/us_shoppers_mobile.jpeg','https://www.redwolfairsoft.com/shop-all-airsoft-deals/all-deals'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/o/t/ot14-mobile_-_v3.jpeg','https://www.redwolfairsoft.com/ares-ots-14-groza-bullpup-gbb-airsoft-rifle.html'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/b/r/bren_mobile_1.jpeg','https://www.redwolfairsoft.com/viva-arms-bren-brno-enfield-airsoft-aeg-light-machine-gun-mk2-full-cnc.html'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/v/f/vfc_vanta9_mobile.jpeg','https://www.redwolfairsoft.com/vfc-stark-arms-fi-vanta-9-gbb-airsoft-pistol-licensed-by-fowler-industries.html'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/v/f/vfc_groza_mobile2.jpeg','https://www.redwolfairsoft.com/vfc-ots-14-gorza-gbbr-airsoft.html'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/p/p/ppks_mobile4.jpeg','https://www.redwolfairsoft.com/brand/umarex.html?model=1154&platform=941&stock_availability=1261'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/s/k/sky_marshall_mobile_buynow_2.jpg','https://www.redwolfairsoft.com/'),
 ('https://www.redwolfairsoft.com/media/sparsh/banner/image/n/i/nighhawk_mobile2026_greenhawk.jpeg','https://www.redwolfairsoft.com/brand/rwa.html?brand=710&model=967&originating_armory=1104'),
]

ICONS = [
 ('REDWOLF TV','assets/source/redwolftv_white.jpg','https://www.youtube.com/@redwolfairsoft/videos'),
 ('ELECTRIC AIRSOFT RIFLE','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/AEG2c_1.jpeg','https://www.redwolfairsoft.com/guns/airsoft-rifles/electric-rifles'),
 ('AIRSOFT GAS RIFLE','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/GBBR2.jpeg','https://www.redwolfairsoft.com/guns/airsoft-rifles/gas-rifles'),
 ('AIRSOFT GAS PISTOL','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/GBB2c2.jpeg','https://www.redwolfairsoft.com/guns/airsoft-pistols/gas-blowback-pistols'),
 ('AIRSOFT CO2 PISTOL','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/CO22.jpeg','https://www.redwolfairsoft.com/guns/co2-airsoft-guns'),
 ('AIRSOFT REVOLVER','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/revolver2.jpeg','https://www.redwolfairsoft.com/guns/airsoft-revolvers'),
 ('AIRSOFT SNIPER RIFLE','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/sniper2c.jpeg','https://www.redwolfairsoft.com/guns/airsoft-snipers'),
 ('AIRSOFT SHOTGUN','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/shotgun2c.jpeg','https://www.redwolfairsoft.com/guns/airsoft-shotguns'),
 ('AIRSOFT GRENADE LAUNCHER','https://www.redwolfairsoft.com/media/wysiwyg/cat_2026_july/noframe/grenade2c.jpeg','https://www.redwolfairsoft.com/airsoft-accessories/grenade-launcher'),
]

LONG_RE = re.compile(r'rifle|smg|sniper|shotgun|grenade launcher|machine gun|lmg|bullpup|carbine|pdw|bren|thompson|groza|p90|mp5|mp7|scar|hk416|ak74|m4|ar-?15|vks|barret|srs', re.I)
MAGAZINE_RE = re.compile(r'magazines?', re.I)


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


def fetch(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return True
    try:
        req = urllib.request.Request(url, headers=UA)
        data = urllib.request.urlopen(req, timeout=35).read()
        if len(data) < 500:
            return False
        with open(path, 'wb') as f:
            f.write(data)
        return True
    except Exception as e:
        print('  download failed', url, e)
        return False


def valid_photo(path):
    try:
        if os.path.getsize(path) < 5000:
            return False
        im = Image.open(path)
        return im.width >= 300 and im.height >= 200
    except Exception:
        return False


def gallery_third(product_url):
    """Read the real gallery JSON from the live product page when the derived -3L is a placeholder."""
    try:
        req = urllib.request.Request(product_url, headers=UA)
        page = urllib.request.urlopen(req, timeout=35).read().decode('utf-8', 'ignore')
        urls = re.findall(r'"full":"(https:\\/\\/www\.redwolfairsoft\.com\\/media\\/catalog\\/product\\/[^"]+?)"', page)
        urls = [u.replace('\\/', '/') for u in urls]
        for key in ('-3L', '-2L', '-1L'):
            for u in urls:
                if key in u:
                    return u
    except Exception as e:
        print('  gallery lookup failed', product_url, e)
    return None


def tilt_image(src, dst):
    """Remove white background, rotate 60 deg clockwise, crop tight, save PNG."""
    try:
        im = Image.open(src).convert('RGBA')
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
        max_h = 430
        if rot.height > max_h:
            w = int(rot.width * max_h / rot.height)
            rot = rot.resize((w, max_h), Image.LANCZOS)
        rot.save(dst, optimize=True)
        return True
    except Exception as e:
        print('  tilt failed', src, e)
        return False


def square_icon(src, dst):
    try:
        im = Image.open(src).convert('RGB')
        w, h = im.size
        s = min(w, h)
        im = im.crop(((w - s)//2, (h - s)//2, (w + s)//2, (h + s)//2)).resize((320, 320), Image.LANCZOS)
        im.save(dst, quality=88)
        return True
    except Exception as e:
        print('  icon failed', src, e)
        return False


def main():
    raw = json.load(open(os.path.join(RESEARCH, 'products_all.json'), encoding='utf-8'))
    tab_sections = {
        'Best Sellers': ['BEST SELLERS'],
        'New Arrival': ['New Arrivals', 'NEW ARRIVALS'],
        'SALE': ['SALE'],
        'Pre-Orders': ['PRE-ORDERS'],
        'Back in Stock': ['BACK IN STOCK'],
        'Recommendation': ['BEST SELLERS', 'New Arrivals', 'SALE', 'REDWOLF CUSTOM'],
    }
    used = set()
    products = []
    for tab, secs in tab_sections.items():
        pool = [p for p in raw if p['section'] in secs and p['url'] not in used]
        pool = pool[:20]
        for p in pool:
            used.add(p['url'])
            pid = hashlib.md5(p['url'].encode()).hexdigest()[:10]
            gun = is_gun_product(p['name'])
            handgun = is_handgun_product(p['name']) if gun else False
            is_long = gun and not handgun and bool(LONG_RE.search(p['name']))
            base = p['image']
            third = base.replace('-1L', '-3L') if '-1L' in base else base
            img_path = f'assets/products/{pid}.jpg'
            tilt_path = f'assets/products/{pid}_tilt.png' if is_long else None
            old, price = p.get('old'), p['price']
            products.append({
                'id': pid, 'name': p['name'], 'shortName': simplify_name(p['name']),
                'url': p['url'], 'tab': tab,
                'price': price, 'old': old,
                'discount': int(round((old - price) / old * 100)) if old and old > price else None,
                'image': img_path, 'tilt': tilt_path, 'long': is_long,
                'pistol': handgun, 'gun': gun,
                'src_image': base,
                'source3': third if is_long else None,
                'bought': [20, 50, 100, 200, 500][int(hashlib.md5(pid.encode()).hexdigest(), 16) % 5],
            })
    # download product images in parallel
    def dl_product(p):
        src = p['src_image']
        ok = fetch(src, os.path.join(ROOT, p['image']))
        if p['tilt'] and ok:
            tfile = os.path.join(ROOT, p['tilt'])
            tsrc_file = tfile + '.src'
            fetch(p['source3'], tsrc_file)
            if not valid_photo(tsrc_file):
                alt = gallery_third(p['url'])
                if alt:
                    if os.path.exists(tsrc_file):
                        os.remove(tsrc_file)
                    fetch(alt, tsrc_file)
            if not valid_photo(tsrc_file):
                if os.path.exists(tsrc_file):
                    os.remove(tsrc_file)
                fetch(src, tsrc_file)
            tilt_image(tsrc_file, tfile)
            if os.path.exists(tsrc_file):
                os.remove(tsrc_file)
    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(dl_product, products))
    # banners
    bm = []
    for i, (url, link) in enumerate(BANNERS, 1):
        path = f'assets/banners/banner{i:02d}.jpg'
        if fetch(url, os.path.join(ROOT, path)):
            bm.append({'image': path, 'link': link})
    # icons
    ic = []
    for i, (label, url, link) in enumerate(ICONS, 1):
        if url.startswith('assets/'):
            src = os.path.join(ROOT, url)
            path = f'assets/icons/{os.path.basename(url)}'
            if os.path.exists(src) and square_icon(src, os.path.join(ROOT, path)):
                ic.append({'label': label, 'image': path, 'link': link})
            continue
        path = f'assets/icons/icon{i:02d}.jpg'
        temp = os.path.join(ROOT, path + '.src')
        if fetch(url, temp):
            square_icon(temp, os.path.join(ROOT, path))
            os.remove(temp)
            ic.append({'label': label, 'image': path, 'link': link})
    json.dump({'products': products}, open(os.path.join(DATA, 'products.json'), 'w', encoding='utf-8'), indent=1)
    json.dump({'banners': bm}, open(os.path.join(DATA, 'banners.json'), 'w', encoding='utf-8'), indent=1)
    json.dump({'icons': ic}, open(os.path.join(DATA, 'icons.json'), 'w', encoding='utf-8'), indent=1)
    json.dump(json.load(open(os.path.join(RESEARCH, 'categories.json'), encoding='utf-8')),
              open(os.path.join(DATA, 'categories.json'), 'w', encoding='utf-8'), indent=1)
    print('products', len(products), 'long', sum(1 for p in products if p['long']), 'banners', len(bm), 'icons', len(ic))


if __name__ == '__main__':
    main()
