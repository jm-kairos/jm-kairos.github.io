# João Filipe Mota — Street Photography

Personal street-photography portfolio, hosted on GitHub Pages: **<https://jm-kairos.github.io>**

A plain static site (HTML, CSS, a little JavaScript) with no build step and no framework. A small
Python script prepares photos and writes the gallery into `index.html`; GitHub Pages publishes
whatever is on the `main` branch.

> Working on the code, or an AI agent? Read **[AGENTS.md](AGENTS.md)** for the architecture,
> the rules that must not be broken, design decisions and how to verify changes.

## What's on the site

- **Gallery** (`index.html`): photos in justified rows; click one for a full-screen lightbox with
  its title and date. A **Grid · Slideshow** switch shows one photo at a time instead — swipe,
  arrows or keyboard, plays automatically every 5 seconds, with pause and full-screen buttons.
  Light/dark theme toggle.
- **Experiments** (`experiments.html`): digitally edited versions of gallery photos, kept apart
  from the documentary work and labelled with tags (e.g. *dreamcore*).
- **About** (`about.html`): short bio in English and Portuguese, the definition of *kairos*,
  contact links and a placeholder for a portrait.
- **404** (`404.html`): custom "Page not found".

## Requirements

- Python 3.10+ with Pillow: `pip install -r tools/requirements.txt`
- Git, and push access to `jm-kairos/jm-kairos.github.io`
- **On every fresh clone**, set your GitHub noreply address before committing, otherwise your
  personal email ends up in the public history:

  ```sh
  git config user.email "<id>+<username>@users.noreply.github.com"   # from GitHub → Settings → Emails
  ```

## Adding photos

1. Put your exported picks (JPEG/PNG/TIFF/WebP) in `_originals/`. This folder is git-ignored —
   originals never leave your computer.
2. Run the script from the repository root:

   ```sh
   python tools/process_photos.py
   ```

   It resizes each photo (2048px for the lightbox, 1280px and 800px for the gallery), fixes
   rotation, converts to sRGB, **strips all metadata including GPS**, adds new photos to the end of
   `data/photos.json` and rebuilds the gallery.
3. Edit `data/photos.json`: set `title`, `date` (`YYYY-MM-DD`) and `alt` (a short description for
   screen readers), and reorder entries to reorder the gallery. The first photo is also the preview
   image when the site is shared. Run the script again.

   **Edited images** (e.g. the dreamcore version) go on the separate *Experiments* tab: add
   `"section": "experiments"` to their entry. Add `"tags": ["dreamcore"]` (any words) to label an
   image; tags show on the thumbnail and in the lightbox caption.
4. Preview locally, then publish:

   ```sh
   python -m http.server 8000     # open http://localhost:8000
   git add -A
   git commit -m "Add photos"
   git push
   ```

### Script options

| Command | Effect |
|---|---|
| `python tools/process_photos.py` | Export new/changed originals, rebuild the gallery |
| `... --prune` | Also **remove** published photos whose original is no longer in `_originals/` |
| `... --force` | Re-export every original |
| `... --demo` | Recreate 12 grey placeholder photos (removed automatically once real photos exist) |

Without `--prune` the script never removes published photos (only the grey demo placeholders are
cleared automatically): ones whose original is missing — for example on another computer, where
`_originals/` only holds new shots — are kept and listed. Renaming an original keeps its title,
alt text and position as long as only the capitalisation or extension changes
(`DSCF0020.JPG` → `dscf0020.jpeg`); a completely new name is treated as a new photo. If
`_originals/` is empty, only the HTML is rebuilt.

A file that can't be read is skipped and the others are still processed, so **read the output**:
lines starting with `skipped` or `warning` mean a photo was not published.

**Removing a photo:** delete its original from `_originals/`, then run the script with `--prune`.
To remove the very last photo (when `_originals/` would be empty), delete its entry from
`data/photos.json` and its three files in `images/full`, `images/medium` and `images/thumbs`
by hand, then run the script.

## Editing text

Edit the HTML directly; there is no templating, so the header (with the Gallery · Experiments ·
About menu) and footer appear in each of the four pages. Don't edit the gallery block between the
`GALLERY:START` / `GALLERY:END` comments in `index.html` and `experiments.html` — it is regenerated
by the script. Portuguese text uses European Portuguese.

The email address on the About page is deliberately stored reversed (`data-u` / `data-d`) and put
together by `js/contact.js`, which keeps it away from simple spam scrapers (a deterrent, not real
protection). Never write the address in plain text in the HTML.

## Portrait on the About page

The About page has a placeholder frame on the right (search for `TODO:` in `about.html`). To add
the portrait, save a 4:5 photo of about 800×1000px as `images/portrait.jpg` with its GPS/EXIF data
stripped, then replace the placeholder `<div>` with the `<img>` shown in the comment. Check it with
the metadata command in [AGENTS.md](AGENTS.md#verifying-a-change) before pushing.

## Publishing and caching

Every push to `main` is live in about a minute. GitHub Pages lets browsers cache pages for up to
10 minutes, so if you still see the old version, hard-refresh (Ctrl+F5 / Ctrl+Shift+R) or use a
private window. Gallery images, stylesheets and scripts get a new URL whenever they change
(`?v=…`), so visitors never see an old version once the page itself has refreshed. **After editing
any file in `css/` or `js/`, run `python tools/process_photos.py`** so the pages pick up the new
version. If you also edit files on github.com, run `git pull --rebase` before pushing.

**Privacy:** keep "Keep my email addresses private" enabled in GitHub → Settings → Emails, so
commits made on github.com don't publish your email. Commits from this computer already use the
GitHub noreply address (set in this clone's git config; see Requirements for new clones).

## Project layout

```text
index.html, experiments.html,      pages (gallery, edited images,
about.html, 404.html               about, not found)
css/style.css                      all styles
js/                                theme toggle, lightbox setup, email link; vendor/photoswipe
fonts/                             self-hosted fonts and their licenses
data/photos.json                   gallery order, titles, dates, alt text, section, tags
images/full|medium|thumbs/         generated web images (2048 / 1280 / 800px)
tools/process_photos.py            photo pipeline and gallery generator
_originals/                        your full-resolution exports (git-ignored)
```

## Credits and licenses

© João Filipe Mota. All photographs are copyrighted; the site code may be reused freely.
Fonts: Latin Modern (the web version of LaTeX's Computer Modern) by GUST e-foundry, under the GUST
Font License (`fonts/GUST-FONT-LICENSE.txt`), plus a Greek-only subset of CMU Serif (Computer Modern
Unicode) under the SIL Open Font License (`fonts/CMU-OFL.txt`).
Lightbox: PhotoSwipe 5.4.4 (MIT, `js/vendor/photoswipe/LICENSE`).