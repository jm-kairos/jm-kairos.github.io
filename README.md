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

   It resizes each photo (2048px for the lightbox, 1280px and 800px for the gallery), fixes
   rotation, converts to sRGB,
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

**Removing a photo:** delete its original from `_originals/` and run
`python tools/process_photos.py --prune`. Without `--prune` the script never removes published
photos: ones whose original is missing (for example on another computer, where `_originals/` only
holds new shots) are kept and listed in the output. Renaming an original (case or extension) keeps
its title, alt text and position. Originals are re-exported when their size or modification time
changes, and a file that can't be read is skipped without affecting the others.

## Portrait on the About page

The About page has a placeholder frame for a portrait (search for `TODO:` in `about.html`). To add
it, save a 4:5 photo of about 800×1000px as `images/portrait.jpg` (strip its GPS/EXIF data first),
then replace the placeholder `<div>` with the `<img>` shown in the comment.

© João Filipe Mota. All photographs are copyrighted; the site code may be reused freely.
Fonts: Latin Modern (the web version of LaTeX's Computer Modern) by GUST e-foundry, under the GUST Font
License in `fonts/`, plus a Greek-only subset of CMU Serif (Computer Modern Unicode) under the SIL Open
Font License (`fonts/CMU-OFL.txt`). Lightbox: PhotoSwipe (MIT, `js/vendor/photoswipe/LICENSE`).
