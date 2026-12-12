# AGENTS.md — working on this repository

Guide for AI agents and developers. The user-facing guide is [README.md](README.md); read it
first for the everyday workflow. This file covers architecture, invariants, decisions and how to
verify changes.

**Site:** street-photography portfolio of João Filipe Mota — <https://jm-kairos.github.io>
**Repo:** `jm-kairos/jm-kairos.github.io` (public). GitHub Pages serves branch `main`, folder `/`,
classic (non-Actions) build, HTTPS enforced. Every push to `main` is live in ~1 minute.

## Architecture in one paragraph

Hand-written static HTML/CSS/JS with **no build step and no framework**. `.nojekyll` disables
Jekyll, so files are served exactly as committed. The only tooling is a local Python script,
[tools/process_photos.py](tools/process_photos.py), that turns the owner's exported photos into
web images and **writes the gallery markup directly into `index.html`** between marker comments.
The gallery is therefore plain HTML (works without JS, indexable); JavaScript only adds the
lightbox, the theme toggle and the email link.

## Repository map

| Path | Purpose |
|---|---|
| `index.html` | Home / gallery. Gallery block between `<!-- GALLERY:START` and `<!-- GALLERY:END -->` is **generated** |
| `about.html` | Bio (English, then Portuguese below an ornamental divider), *kairos* definition, contact, portrait placeholder |
| `404.html` | Custom 404, served by Pages for any missing URL → **uses absolute paths** (`/css/...`) |
| `css/style.css` | All styles: theme variables, justified gallery, About layout, LaTeX-style typography |
| `js/theme.js` | Light/dark toggle, `localStorage` persistence, `theme-color` sync, bfcache/cross-tab sync |
| `js/gallery.js` | ES module: PhotoSwipe lightbox init, "Title · 11 Dec 2026" caption, lazy-loads PhotoSwipe CSS |
| `js/contact.js` | Assembles the obfuscated email link on the About page |
| `js/vendor/photoswipe/` | Vendored PhotoSwipe **5.4.4** (MIT). Do not edit; replace wholesale to upgrade |
| `fonts/` | Self-hosted woff2: Latin Modern regular/italic/bold + Greek-only CMU Serif subset, with licenses |
| `data/photos.json` | Gallery source of truth (order, titles, dates, alt text). Hand-edited + script-maintained |
| `images/full/` | 2048px long edge — lightbox |
| `images/medium/` | 1280px — gallery `srcset` tier for high-density screens |
| `images/thumbs/` | 800px — gallery default |
| `tools/process_photos.py` | Photo pipeline + gallery/OG generator (Pillow) |
| `_originals/` | Owner's full-resolution exports. **Git-ignored; never commit** |
| `favicon.svg`, `favicon.ico`, `apple-touch-icon.png` | Icons (the PNG/ICO are renders of the SVG design) |
| `robots.txt`, `sitemap.xml` | Crawling; update `sitemap.xml` if pages are added |

## Invariants — do not break these

1. **Never hand-edit generated parts.** The gallery block in `index.html`, the `og:image`,
   `og:image:width`, `og:image:height` meta tags in `index.html`, and `og:image` in `about.html` are
   rewritten by the script. Change `data/photos.json` or the script instead, then run it.
2. **Published images must carry no metadata** (no EXIF, GPS, XMP, IPTC, camera serial). Only an
   sRGB ICC profile is embedded. Any new image path (e.g. the portrait) must be stripped too.
3. **`_originals/` is never committed** and the script must never delete published photos unless
   `--prune` is passed. Missing originals are normal (e.g. working from another computer).
4. **The email address must never appear in plain text** in HTML or in commits. It is stored
   reversed in `data-u`/`data-d` on `.js-email` in `about.html` and assembled by `js/contact.js`
   (with a `[at]`/`[dot]` `<noscript>` fallback). The owner's `git config user.email` in this repo
   is the GitHub noreply address `226866738+jm-kairos@users.noreply.github.com`; keep it that way.
5. **No third-party requests.** Fonts, scripts and styles are self-hosted on purpose (privacy,
   GDPR, speed). Do not add CDNs, Google Fonts, analytics or trackers.
6. **Theme bootstrap is duplicated** as an inline `<script>` in the `<head>` of `index.html`,
   `about.html` and `404.html` (it must run before first paint to avoid a theme flash). If you
   change it, change all three. Its colours, `BAR_COLOURS` in `theme.js`, the `theme-color` meta
   tags and `--bg` in `style.css` must stay in sync (`#fafaf8` light, `#0e0e0e` dark).
7. **`sizes` is tied to the CSS row height.** The gallery row height is
   `--row-h: clamp(130px, 22vw, 320px)` in `style.css`; `gallery_html()` in the script emits
   `sizes="(min-width: 1455px) {ar*320}px, (min-width: 591px) {ar*22}vw, {ar*130}px"`
   (1455 = 320/0.22, 591 = 130/0.22). Change both together.
8. **Shared header/footer are copied** into all three pages (no templating). Keep them consistent.
9. **Portuguese text is European Portuguese** (`lang="pt-PT"`), e.g. "câmara", "seleção", "contacto".

## Photo pipeline (`tools/process_photos.py`)

Run from the repo root: `python tools/process_photos.py [--prune] [--force] [--demo]`
(Pillow ≥ 10.1; `pip install -r tools/requirements.txt`).

- Scans `_originals/` (`.jpg .jpeg .png .tif .tiff .webp`). If it is empty/missing, only the HTML
  is rebuilt from `photos.json` — nothing is exported or deleted.
- Per original: read EXIF capture date → `exif_transpose` → handle 16-bit/float greyscale and
  single-colour transparency → convert to sRGB via the embedded ICC profile → clear `info` →
  save `full`, `medium`, `thumbs` as progressive JPEG q82 with only the sRGB profile.
- The sRGB profile's creation date is pinned so **re-exports are byte-identical** (no git noise).
- Re-export happens when `source_stamp` (`[size, mtime_ns]` of the original) changes, outputs are
  missing, or `--force`.
- Matching originals ↔ entries is **case-insensitive** on `source`; a renamed original whose slug
  equals an orphaned entry's `file` adopts that entry (keeps title/alt/order).
- Demo entries (`"demo": true`, from `--demo`) are removed automatically once real originals exist.
- Errors on one file are caught and reported; the run continues. Deletions happen only after
  `photos.json` and `index.html` are written; both are written atomically (temp file + replace).
- `index.html` line endings (CRLF/LF) are preserved; `.gitattributes` normalises to LF in git.

### `data/photos.json` schema (array, order = gallery order)

| Key | Set by | Meaning |
|---|---|---|
| `file` | script | Output filename (slug of the original, `.jpg`), shared by full/medium/thumbs |
| `source` | script | Original filename in `_originals/` (`null` for demo entries) |
| `title` | **owner** | Lightbox caption title (currently placeholders "Untitled 01–03") |
| `date` | script, owner may edit | `YYYY-MM-DD`, from EXIF `DateTimeOriginal`; only filled if empty |
| `alt` | **owner** | Alt text for screen readers; falls back to title, then "Untitled photograph" |
| `width`, `height` | script | Dimensions of the `full` image |
| `source_stamp` | script | `[size, mtime_ns]` of the original, for change detection |
| `demo` | script | Present and `true` only on placeholder entries |

The first entry is the LCP image (`fetchpriority="high"`) and the Open Graph preview image; the
first `EAGER_COUNT` (4) thumbnails load eagerly, the rest lazily.

## Front-end notes

- **Typography:** Latin Modern (web Computer Modern) — the owner chose a LaTeX look. Regular is
  preloaded; italic/bold load on demand. Latin Modern has **no Greek and no true small caps**;
  Greek falls back to `fonts/cmu-serif-greek.woff2` via `unicode-range` under the same family name.
  Do **not** subset/modify the Latin Modern files (GUST Font License asks modified fonts to be
  renamed). Before using new symbols, check glyph coverage with fontTools.
- **Gallery layout:** flex rows; each `<a>` has `style="--ar:<w/h>"`, `flex-grow: var(--ar)`,
  `flex-basis: calc(var(--ar) * var(--row-h))`, plus a `::after` filler so the last row isn't
  stretched. No cropping.
- **Lightbox:** PhotoSwipe v5 via `PhotoSwipeLightbox` (`gallery: "#gallery"`, `children: "a"`);
  links carry `data-pswp-width/height`, `data-title`, `data-date`. Caption element registered on
  `uiRegister`; dialog gets `aria-label="Photo viewer"` and `aria-modal` on `afterInit`.
- **Theme toggle** is rendered `hidden` and revealed by `theme.js`; `.theme-toggle[hidden]` uses
  `visibility: hidden` (not `display: none`) to reserve space and avoid layout shift.
- **About page:** grid of `.prose` (text) + `.portrait` (right column, sticky; moves above the text
  below 860px). The portrait is a placeholder until the owner supplies a photo — see the `TODO:` in
  `about.html`. Justified text only above 560px. The divider "Em português" and the jump link
  "Ler em português ↓" lead to `#pt`.
- Home has a visually hidden `<h1>` (weight 400 so it doesn't trigger the bold font download).

## Owner decisions (don't undo without asking)

- No custom domain for now; the URL is `jm-kairos.github.io` (no `CNAME` file).
- Contact heading is English only ("Contact"); no "Sobre" heading above the Portuguese bio.
- Home tagline is the Cartier-Bresson quote; meta description is "Street photography by João Filipe Mota."
- Bios are short and mention the master's in Mathematics and the camera ("xm5").
- Email is shown (obfuscated) plus Instagram `@joaofsmota`.

## Verifying a change

1. `python tools/process_photos.py` — must finish without errors; `git status` should show only
   intended changes (re-exports are deterministic).
2. Preview: `python -m http.server 8765` from the repo root, open `http://127.0.0.1:8765/`
   (ES modules don't work over `file://`). Check both themes, a phone width (~390px), the lightbox
   (caption, arrows, Esc) and the About page.
3. HTML validation (the reply must contain an empty `"messages":[]` list):
   `curl -s -H "Content-Type: text/html; charset=utf-8" --data-binary @index.html "https://validator.w3.org/nu/?out=json"`
   (repeat for `about.html`, `404.html`).
4. Privacy checks: no plain email in the pages — `git grep -n "gmail.com" -- "*.html"` must print
   nothing — and images have no metadata:
   `python -c "from PIL import Image;import glob;print([p for p in glob.glob('images/*/*.jpg') if Image.open(p).getexif() or b'Exif' in open(p,'rb').read()])"` → `[]`.
5. Optional: Lighthouse (`npx lighthouse <url>`); last audit scored 99–100 everywhere, CLS 0.

## Deploying

- `git fetch` first — the owner sometimes edits files directly on github.com; rebase on
  `origin/main` before pushing, and check the push actually succeeded.
- After pushing, wait for the Pages build:
  `gh api repos/jm-kairos/jm-kairos.github.io/pages/builds/latest` (status `built`, `commit` = HEAD).
- Pages sends `Cache-Control: max-age=600`; browsers may show the old version for up to 10 min
  (hard refresh). Response headers (cache, CSP, etc.) cannot be configured on GitHub Pages.

## Known open items

- Photo titles are placeholders ("Untitled 01–03"); alt texts are real descriptions.
- Portrait placeholder on the About page awaits a photo (`images/portrait.jpg`, 4:5, stripped).
- On 3× phones the first (full-width) landscape tile picks the 800w image and is slightly soft —
  accepted trade-off for mobile data.
