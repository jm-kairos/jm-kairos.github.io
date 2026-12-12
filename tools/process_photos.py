#!/usr/bin/env python3
"""Prepare photos for the gallery and regenerate the gallery HTML.

Usage (from the repository root):
    python tools/process_photos.py           # process _originals/, rebuild index.html
    python tools/process_photos.py --demo    # (re)create 12 grey placeholder photos
    python tools/process_photos.py --force   # re-export every original

For each image in _originals/ the script:
  * reads the capture date from EXIF (before stripping it),
  * fixes rotation and converts to sRGB,
  * writes images/full/<name>.jpg (2048px, lightbox), images/medium/<name>.jpg (1280px,
    high-density screens) and images/thumbs/<name>.jpg (800px, gallery),
  * strips ALL metadata (GPS, camera serial, ...) except the sRGB colour profile,
  * adds new photos to the end of data/photos.json, keeping titles/order you edited,
  * re-exports an original when its size or modification time changes,
  * rewrites the gallery block in index.html and the og:image preview.

Photos whose original is no longer in _originals/ are kept and reported; pass
--prune to remove them from the gallery. Demo placeholders are removed as soon
as real originals are processed.

data/photos.json is the file to edit by hand: change titles, dates and alt text,
and reorder entries to reorder the gallery. Then run the script again.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

try:
    from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps
except ImportError:
    sys.exit("Pillow is required: pip install -r tools/requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
ORIGINALS = ROOT / "_originals"
FULL_DIR = ROOT / "images" / "full"
MEDIUM_DIR = ROOT / "images" / "medium"
THUMB_DIR = ROOT / "images" / "thumbs"
DATA_FILE = ROOT / "data" / "photos.json"
INDEX_FILE = ROOT / "index.html"
EXPERIMENTS_FILE = ROOT / "experiments.html"
ABOUT_FILE = ROOT / "about.html"

SITE_URL = "https://jm-kairos.github.io"

FULL_SIZE = 2048     # lightbox
MEDIUM_SIZE = 1280   # gallery tiles on high-density screens
THUMB_SIZE = 800     # gallery tiles
JPEG_QUALITY = 82
EAGER_COUNT = 4  # first N thumbnails load immediately; the rest lazily
INPUT_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}

START_MARK = "<!-- GALLERY:START"
END_MARK = "<!-- GALLERY:END -->"
EXPERIMENTS = "experiments"  # value of an entry's "section" key for edited images (experiments.html)

EXIF_IFD = 0x8769
TAG_DATETIME_ORIGINAL = 36867
TAG_DATETIME = 306

SRGB_PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
# LittleCMS stamps the creation time into the ICC header (bytes 24-35); pin it so re-exports are
# byte-identical and don't show up as changed files in git. The profile ID (84-99) is unset (zero).
_icc = bytearray(SRGB_PROFILE.tobytes())
_icc[24:36] = bytes.fromhex("07ea00010001000000000000")  # 2026-01-01 00:00:00
SRGB_BYTES = bytes(_icc)


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "photo"


def capture_date(img: Image.Image) -> str:
    exif = img.getexif()
    raw = exif.get_ifd(EXIF_IFD).get(TAG_DATETIME_ORIGINAL) or exif.get(TAG_DATETIME)
    if isinstance(raw, bytes):
        raw = raw.decode(errors="ignore")
    m = re.match(r"(\d{4}):(\d{2}):(\d{2})", str(raw or ""))
    return f"{m[1]}-{m[2]}-{m[3]}" if m else ""


def to_clean_srgb(img: Image.Image) -> Image.Image:
    """Return an upright RGB image in sRGB with no metadata attached."""
    img = ImageOps.exif_transpose(img)
    icc = img.info.get("icc_profile")

    # 16-bit / float greyscale: scale to 8 bits (a plain convert() clips everything to white).
    if img.mode.startswith("I;16"):
        img = img.convert("I")
    if img.mode in ("I", "F"):
        hi = img.getextrema()[1] or 1
        if img.mode == "I":
            full = 65535 if hi > 255 else 255
        else:
            full = 1.0 if hi <= 1 else hi
        img = img.point(lambda v: v * (255 / full)).convert("L")

    # Single-colour transparency (palette/greyscale/RGB PNGs) has no alpha band of its own.
    if "transparency" in img.info:
        img = img.convert("RGBA")

    if img.mode not in ("RGB", "L", "CMYK"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.getchannel("A"))
            img = bg

    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            img = ImageCms.profileToProfile(img, src, SRGB_PROFILE, outputMode="RGB")
        except (ImageCms.PyCMSError, OSError):
            img = img.convert("RGB")
    else:
        img = img.convert("RGB")

    img.info.clear()
    return img


def save_jpeg(img: Image.Image, path: Path, max_size: int) -> tuple[int, int]:
    out = img.copy()
    out.thumbnail((max_size, max_size), Image.LANCZOS)
    out.info.clear()
    path.parent.mkdir(parents=True, exist_ok=True)
    # No exif/xmp arguments are passed, so no metadata is written; only the sRGB profile.
    out.save(
        path,
        "JPEG",
        quality=JPEG_QUALITY,
        optimize=True,
        progressive=True,
        subsampling="4:2:0",
        icc_profile=SRGB_BYTES,
    )
    return out.size


def export(img: Image.Image, filename: str) -> tuple[int, int]:
    width, height = save_jpeg(img, FULL_DIR / filename, FULL_SIZE)
    save_jpeg(img, MEDIUM_DIR / filename, MEDIUM_SIZE)
    save_jpeg(img, THUMB_DIR / filename, THUMB_SIZE)
    return width, height


def remove_outputs(filename: str) -> None:
    for folder in (FULL_DIR, MEDIUM_DIR, THUMB_DIR):
        (folder / filename).unlink(missing_ok=True)


def outputs_exist(filename: str) -> bool:
    return all((folder / filename).exists() for folder in (FULL_DIR, MEDIUM_DIR, THUMB_DIR))


def write_atomic(path: Path, text: str) -> None:
    """Write via a temporary file so an interrupted run never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def load_entries() -> list[dict]:
    if not DATA_FILE.exists():
        return []
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def save_entries(entries: list[dict]) -> None:
    write_atomic(DATA_FILE, json.dumps(entries, ensure_ascii=False, indent=2) + "\n")


def unique_name(stem: str, taken: set[str]) -> str:
    name = f"{stem}.jpg"
    n = 2
    while name in taken:
        name = f"{stem}-{n}.jpg"
        n += 1
    taken.add(name)
    return name


def source_stamp(path: Path) -> list[int]:
    st = path.stat()
    return [st.st_size, st.st_mtime_ns]


def process_originals(entries: list[dict], force: bool, prune: bool) -> tuple[list[dict], list[dict]]:
    """Export new/changed originals. Returns (entries to keep, entries whose files to delete)."""
    originals = sorted(
        p for p in ORIGINALS.glob("*") if p.is_file() and p.suffix.lower() in INPUT_EXTS
    )
    if not originals:
        print(f"No photos in {ORIGINALS.relative_to(ROOT)}/ - skipping processing and clean-up.")
        return entries, []

    # Match case-insensitively: Windows treats DSCF0020.JPG and dscf0020.jpg as the same file.
    present = {p.name.casefold() for p in originals}
    by_source = {e["source"].casefold(): e for e in entries if e.get("source")}
    missing = [e for e in entries if e.get("source") and e["source"].casefold() not in present]
    missing_by_file = {e["file"]: e for e in missing}

    # Real photos replace the demo placeholders.
    removed = [e for e in entries if e.get("demo")]
    taken = {e["file"] for e in entries}
    entries = [e for e in entries if not e.get("demo")]

    new_entries = []
    for src in originals:
        entry = by_source.get(src.name.casefold())
        if entry is None:
            # A renamed original (e.g. new extension) that slugs to an existing photo keeps its entry.
            entry = missing_by_file.pop(f"{slugify(src.stem)}.jpg", None)
            if entry is not None:
                missing.remove(entry)
                print(f"  renamed  {entry['source']} -> {src.name}")
                entry["source"] = src.name

        stamp = source_stamp(src)
        stale = (
            force
            or entry is None
            or entry.get("source_stamp") != stamp
            or not outputs_exist(entry["file"])
        )
        if not stale:
            continue

        try:
            with Image.open(src) as raw:
                taken_on = capture_date(raw)
                img = to_clean_srgb(raw)
            if entry is None:
                entry = {
                    "file": unique_name(slugify(src.stem), taken),
                    "source": src.name,
                    "title": "",
                    "date": taken_on,
                    "alt": "",
                }
                entry["width"], entry["height"] = export(img, entry["file"])
                new_entries.append(entry)
            else:
                entry["width"], entry["height"] = export(img, entry["file"])
                if not entry.get("date"):
                    entry["date"] = taken_on
            entry["source_stamp"] = stamp
        except Exception as exc:  # one unreadable or oversized file must not abort the run
            print(f"  skipped  {src.name}: {type(exc).__name__}: {exc}")
            continue

        print(f"  exported {src.name} -> {entry['file']} ({entry['width']}x{entry['height']})")

    if missing:
        if prune:
            removed += missing
            entries = [e for e in entries if all(e is not m for m in missing)]
        else:
            names = ", ".join(e["source"] for e in missing)
            print(f"  kept     {len(missing)} photo(s) whose original is not in _originals/: {names}")
            print("           run with --prune to remove them from the gallery.")

    new_entries.sort(key=lambda e: (e["date"] or "9999", e["source"]))
    return entries + new_entries, removed


DEMO_RATIOS = [(3, 2), (2, 3), (1, 1), (16, 9), (4, 5), (3, 2),
               (2, 3), (3, 2), (5, 4), (9, 16), (3, 2), (4, 3)]


def demo_entries(entries: list[dict]) -> list[dict]:
    for e in entries:
        if e.get("demo"):
            remove_outputs(e["file"])
    entries = [e for e in entries if not e.get("demo")]

    try:
        font_cache: dict[int, ImageFont.ImageFont] = {}
        ImageFont.load_default(size=10)
    except TypeError:
        font_cache = None  # very old Pillow: fixed-size bitmap font only

    demos = []
    for i, (rw, rh) in enumerate(DEMO_RATIOS, start=1):
        scale = FULL_SIZE / max(rw, rh)
        size = (round(rw * scale), round(rh * scale))
        lo, hi = 70 + (i * 7) % 50, 150 + (i * 11) % 60
        grey = Image.linear_gradient("L").resize(size).point(lambda v: lo + v * (hi - lo) // 255)
        img = Image.merge("RGB", (grey, grey, grey))

        title = f"Untitled {i:02d}"
        draw = ImageDraw.Draw(img)
        px = size[1] // 14
        if font_cache is not None:
            font = font_cache.setdefault(px, ImageFont.load_default(size=px))
        else:
            font = ImageFont.load_default()
        draw.text((size[0] / 2, size[1] / 2), f"{title}\n{rw}:{rh}", fill=(235, 235, 235),
                  font=font, anchor="mm", align="center")

        filename = f"untitled-{i:02d}.jpg"
        width, height = export(img, filename)
        demos.append({
            "file": filename,
            "source": None,
            "demo": True,
            "title": title,
            "date": date(2026, (i - 1) % 12 + 1, 1 + (i * 5) % 27).isoformat(),
            "alt": f"Grey placeholder image, {rw}:{rh}",
            "width": width,
            "height": height,
        })
        print(f"  demo     {filename} ({width}x{height})")
    return demos + entries


def versioned(folder: str, path: Path) -> str:
    """URL with a short content hash, so an edited photo gets a new URL and no browser or CDN
    can keep serving a stale copy (GitHub Pages caches files for 10 minutes)."""
    digest = hashlib.sha1(path.read_bytes()).hexdigest()[:8]
    return f"images/{folder}/{html.escape(path.name)}?v={digest}"


def gallery_html(entries: list[dict], eager: bool = True, indent: str = "      ") -> str:
    lines = []
    for e in entries:
        thumb = THUMB_DIR / e["file"]
        full = FULL_DIR / e["file"]
        if not thumb.exists() or not full.exists():
            print(f"  warning  missing image files for {e['file']}, left out of the gallery")
            continue
        with Image.open(thumb) as t:
            tw, th = t.size
        thumb_url = versioned("thumbs", thumb)
        srcset = f"{thumb_url} {tw}w"
        medium = MEDIUM_DIR / e["file"]
        if medium.exists():
            with Image.open(medium) as m:
                srcset += f", {versioned('medium', medium)} {m.size[0]}w"
        title = e.get("title") or ""
        alt = e.get("alt") or title or "Untitled photograph"
        tags = [str(t).strip() for t in e.get("tags") or [] if str(t).strip()]
        n = len(lines)
        if not eager:
            loading = 'loading="eager" fetchpriority="high"' if n == 0 else 'loading="lazy"'
        else:
            loading = 'loading="eager" fetchpriority="high"' if n == 0 else (
                'loading="eager"' if n < EAGER_COUNT else 'loading="lazy"')
        ar = e["width"] / e["height"]
        # Tile width is ar x row height, where the row height is clamp(130px, 22vw, 320px) in style.css.
        sizes = f"(min-width: 1455px) {ar * 320:.0f}px, (min-width: 591px) {ar * 22:.1f}vw, {ar * 130:.0f}px"
        a = html.escape
        i = indent
        tag_attr = f' data-tags="{a(" ".join(tags))}"' if tags else ""
        chips = "".join(f'<span class="tag">{a(t)}</span>' for t in tags)
        tag_html = f'\n{i}  <span class="tags">{chips}</span>' if tags else ""
        lines.append(
            f'{i}<a href="{versioned("full", full)}" data-pswp-width="{e["width"]}" '
            f'data-pswp-height="{e["height"]}" data-title="{a(title)}" '
            f'data-date="{a(e.get("date") or "")}"{tag_attr} style="--ar:{ar:.4f}">\n'
            f'{i}  <img src="{thumb_url}" '
            f'srcset="{srcset}" sizes="{sizes}" '
            f'width="{tw}" height="{th}" {loading} decoding="async" alt="{a(alt)}">'
            f"{tag_html}\n"
            f"{i}</a>"
        )
    if not lines:
        lines.append(f'{indent}<p class="gallery-empty">'
                     f'{"Photos coming soon." if eager else "Nothing here yet."}</p>')
    return "\n".join(lines)


def replace_block(page: str, start_mark: str, end_mark: str, block: str, nl: str, name: str) -> str:
    start = page.find(start_mark)
    end = page.find(end_mark)
    if start < 0 or end < start:
        sys.exit(f"Markers {start_mark!r} not found in {name}")
    start = page.index("-->", start) + 3
    return page[:start] + nl + block.replace("\n", nl) + nl + page[end:]


def og_for(entry: dict) -> dict[str, str]:
    return {
        "og:image": f"{SITE_URL}/images/full/{entry['file']}",
        "og:image:width": str(entry["width"]),
        "og:image:height": str(entry["height"]),
    }


def rewrite(path: Path, transform) -> None:
    with path.open(encoding="utf-8", newline="") as f:
        page = f.read()
    nl = "\r\n" if "\r\n" in page else "\n"
    updated = transform(page, nl)
    if updated != page:
        write_atomic(path, updated)


def version_assets(page: str) -> str:
    """Add a content hash to local CSS/JS references (href="css/style.css?v=…"), so returning
    visitors never combine new HTML with a stale cached stylesheet or script."""
    def repl(m):
        path = ROOT / m[3]
        if not path.exists():
            return m[0]
        digest = hashlib.sha1(path.read_bytes()).hexdigest()[:8]
        return f'{m[1]}="{m[2]}{m[3]}?v={digest}"'
    return re.sub(r'(href|src)="(/?)((?:css|js)/[^"?#]+\.(?:css|js))(?:\?v=[0-9a-f]+)?"', repl, page)


def update_index(entries: list[dict]) -> None:
    """Rewrite the gallery on index.html and experiments.html, the og:image previews, and the
    versioned CSS/JS links on every page."""
    main_entries = [e for e in entries if e.get("section") != EXPERIMENTS]
    exp_entries = [e for e in entries if e.get("section") == EXPERIMENTS]
    main_shown = [e for e in main_entries if (FULL_DIR / e["file"]).exists()]
    exp_shown = [e for e in exp_entries if (FULL_DIR / e["file"]).exists()]

    def index(page, nl):
        page = replace_block(page, START_MARK, END_MARK, gallery_html(main_entries), nl, INDEX_FILE.name)
        return set_og(page, og_for(main_shown[0])) if main_shown else page

    def experiments(page, nl):
        page = replace_block(page, START_MARK, END_MARK, gallery_html(exp_entries, eager=False), nl,
                             EXPERIMENTS_FILE.name)
        first = (exp_shown or main_shown or [None])[0]
        return set_og(page, og_for(first)) if first else page

    rewrite(INDEX_FILE, index)
    if EXPERIMENTS_FILE.exists():
        rewrite(EXPERIMENTS_FILE, experiments)
    elif exp_entries:
        print(f"  warning  {EXPERIMENTS_FILE.name} is missing; experiments entries are not shown")
    if ABOUT_FILE.exists() and main_shown:
        rewrite(ABOUT_FILE, lambda page, nl: set_og(page, og_for(main_shown[0])))
    for page_file in (INDEX_FILE, EXPERIMENTS_FILE, ABOUT_FILE, ROOT / "404.html"):
        if page_file.exists():
            rewrite(page_file, lambda page, nl: version_assets(page))


def set_og(page: str, og: dict[str, str]) -> str:
    """Update the content of existing <meta property="og:..."> tags; tags that are absent are left out."""
    for prop, value in og.items():
        page = re.sub(rf'(<meta property="{re.escape(prop)}" content=")[^"]*(")',
                      lambda m: m[1] + html.escape(value) + m[2], page)
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--demo", action="store_true", help="(re)create 12 placeholder photos")
    parser.add_argument("--force", action="store_true", help="re-export every original")
    parser.add_argument("--prune", action="store_true",
                        help="remove photos whose original is no longer in _originals/")
    args = parser.parse_args()

    entries = load_entries()
    if args.demo:
        entries = demo_entries(entries)
        removed: list[dict] = []
    else:
        entries, removed = process_originals(entries, args.force, args.prune)

    save_entries(entries)
    update_index(entries)

    # Delete files only after the JSON and HTML no longer reference them.
    still_used = {e["file"] for e in entries}
    for e in removed:
        if e["file"] not in still_used:
            remove_outputs(e["file"])
            print(f"  removed  {e['file']}")

    print(f"Gallery updated: {len(entries)} photo(s). Edit data/photos.json for titles and order.")


if __name__ == "__main__":
    main()
