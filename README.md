# RedWolf Mobile Shop — interactive mobile homepage demo

A mobile-first recreation of the RedWolf Airsoft homepage, styled after the Taobao app.
Static site, no build step, no server required.

## Run locally

Any static server from the repo root, e.g. `python -m http.server 8765`, then open
`http://127.0.0.1:8765/index.html`.

## Hosting

GitHub Pages: Settings → Pages → Source: "Deploy from a branch" → Branch `main`, folder `/ (root)`.

- `.nojekyll` is present so files are served as-is.
- All paths are relative, so the site works from `/<repo-name>/` without changes.

## Structure

- `index.html` — the whole app (inline CSS/JS)
- `data/` — `products.json`, `banners.json`, `icons.json`, `categories.json`
- `assets/` — banners, cropped product images, 60° long-gun `tilt` PNGs, icons
- `*.py` — build/scrape helpers that generated `data/` and `assets/` (not needed to host)

## Notes

- `data/products.json` holds 1,326 unique in-stock products across Best Sellers, New Arrival,
  SALE, Pre-Orders and Back in Stock.
- Product photos are either locally generated crops/rotations or the live RedWolf CDN URLs.
- `?sharecode=` handling exists only for the WorkBuddy-hosted copy; on GitHub Pages it is a no-op.
