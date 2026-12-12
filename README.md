# João Filipe Mota — Street Photography

Static photo gallery hosted on GitHub Pages: <https://jm-kairos.github.io>

Plain HTML/CSS with [PhotoSwipe](https://photoswipe.com/) for the lightbox. There is no build step on
GitHub; a local Python script prepares the photos and writes the gallery into `index.html`.

## Adding photos

1. Put your exported picks (JPEG/PNG/TIFF/WebP) in `_originals/`. This folder is git-ignored.
2. Run the script from the repository root:

   ```sh
   pip install -r tools/requirements.txt   # first time only
   python tools/process_photos.py
   ```

   It resizes each photo (2048px full, 800px thumbnail), fixes rotation, converts to sRGB,
   **strips all metadata including GPS**, adds new photos to `data/photos.json` and rebuilds the
   gallery. The first real run also removes the grey demo photos.
3. Edit `data/photos.json`: set `title`, `date` (`YYYY-MM-DD`) and `alt` (a short description for
   screen readers), and reorder entries to reorder the gallery. Run the script again.
4. Preview locally, then publish:

   ```sh
   python -m http.server        # open http://localhost:8000
   git add -A
   git commit -m "Add photos"
   git push
   ```

   The site updates about a minute after the push. GitHub Pages lets browsers cache pages for up
   to 10 minutes, so if you still see the old version, hard-refresh (Ctrl+F5 / Ctrl+Shift+R) or
   open it in a private window.

Other options: `--force` re-exports every original, `--demo` recreates the placeholder photos.
If `_originals/` is empty (e.g. on another computer), the script only rebuilds the HTML from
`data/photos.json` and never deletes anything.

## Placeholders to replace

Search the project for `TODO:` — tagline, description, About bio, email and Instagram.

## Custom domain (later)

Only do this once you own the domain; a `CNAME` file for a domain you don't control breaks the site.

1. Verify the domain under GitHub → Settings → Pages → Verified domains.
2. At the registrar, add apex `A` records `185.199.108.153`, `185.199.109.153`, `185.199.110.153`,
   `185.199.111.153`, `AAAA` records `2606:50c0:8000::153`, `2606:50c0:8001::153`,
   `2606:50c0:8002::153`, `2606:50c0:8003::153`, and a `www` `CNAME` to `jm-kairos.github.io`.
3. Set the domain in the repo's Settings → Pages (this creates the `CNAME` file), then tick
   **Enforce HTTPS**.
4. Update `SITE_URL` in `tools/process_photos.py` and the canonical/`og:` URLs in the HTML pages.

© João Filipe Mota. All photographs are copyrighted; the site code may be reused freely.
Fonts: Latin Modern (the web version of LaTeX's Computer Modern) by GUST e-foundry, under the GUST Font
License in `fonts/`. Lightbox: PhotoSwipe (MIT, `js/vendor/photoswipe/LICENSE`).
