"""Make web-sized copies of the paintings for the site.

Usage: python3 tools/build_images.py [slug ...]

Reads the original photos (paths below) and writes
assets/works/<slug>-800.jpg and <slug>-1600.jpg. Camera metadata (including
GPS) is dropped; the color profile is kept so colors match the originals.

With no arguments every painting and the social preview are rebuilt. Name
one or more slugs to rebuild only those.

New photos go in import/ (not published: the folder is in .gitignore),
with a line added to WORKS below. Once the web copies exist the photo can be
taken out of import/ again: a painting whose original is missing keeps the
copies it already has.
"""

import os
import sys

from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
PRO = os.path.dirname(SITE)                       # .../professional artist
PORTFOLIO = os.path.join(os.path.dirname(PRO), "portfolio")
IMPORT = os.path.join(SITE, "import")
OUT = os.path.join(SITE, "assets", "works")

WORKS = {
    "uncles-old-house": os.path.join(PORTFOLIO, "Thesis1-uncles_old_house.jpeg"),
    "goojingin-undur": os.path.join(PORTFOLIO, "Thesis2-goojingin_undur.jpeg"),
    "disconnected": os.path.join(PORTFOLIO, "thesis3-connected.jpeg"),
    "the-way-back": os.path.join(PORTFOLIO, "thesis4-the_way_back.jpeg"),
    "palace-grill": os.path.join(PORTFOLIO, "thesis5-palace_grill.jpeg"),
    "reach": os.path.join(PRO, "Munkhjargal_1.jpeg"),
    "flow": os.path.join(PRO, "Munkhjargal_2.jpeg"),
    "expand": os.path.join(PRO, "Munkhjargal_3.jpeg"),
    "climb": os.path.join(PRO, "Munkhjargal_4.jpeg"),
    "settle": os.path.join(PRO, "Munkhjargal_5.jpeg"),
    "narrow": os.path.join(PRO, "small-moments-narrow.jpeg"),
    "after-work": os.path.join(IMPORT, "After Work_11x14_2026.jpeg"),
    "autumn": os.path.join(IMPORT, "Autumn_11x14_2026.jpeg"),
    "heading-back-home": os.path.join(IMPORT, "Heading Back Home_11x14_2026.jpeg"),
    "jupiter": os.path.join(IMPORT, "Jupiter_11x14_2026.jpeg"),
    "our-lady-of-the-holy-family": os.path.join(IMPORT, "Our Lady of the Holy Family_11x14_2026.jpeg"),
    "sunset": os.path.join(IMPORT, "Sunset_11x14_2026.jpeg"),
    "night-lights": os.path.join(IMPORT, "Night Lights_11x14_2026.jpeg"),
}
SIZES = (800, 1600)


def save(im, path, icc):
    im.save(path, "JPEG", quality=84, optimize=True, progressive=True, icc_profile=icc)


def main():
    only = sys.argv[1:]
    unknown = [slug for slug in only if slug not in WORKS]
    if unknown:
        sys.exit(f"No painting with this slug in WORKS: {', '.join(unknown)}")
    os.makedirs(OUT, exist_ok=True)
    for slug, src in WORKS.items():
        if only and slug not in only:
            continue
        if not os.path.exists(src):
            made = all(os.path.exists(os.path.join(OUT, f"{slug}-{size}.jpg")) for size in SIZES)
            if only or not made:
                sys.exit(f"{slug}: original photo not found at {src}")
            print(f"{slug}: original not here, keeping the web copies already made")
            continue
        with Image.open(src) as original:
            icc = original.info.get("icc_profile")
            im = ImageOps.exif_transpose(original).convert("RGB")
        print(f"{slug}: {im.width}x{im.height}")
        for size in SIZES:
            copy = im.copy()
            copy.thumbnail((size, size), Image.LANCZOS)
            save(copy, os.path.join(OUT, f"{slug}-{size}.jpg"), icc)

    if only:
        return

    # Social preview: 1200x630 crop of the home page painting.
    with Image.open(WORKS["uncles-old-house"]) as original:
        icc = original.info.get("icc_profile")
        im = ImageOps.exif_transpose(original).convert("RGB")
    share = ImageOps.fit(im, (1200, 630), Image.LANCZOS, centering=(0.5, 0.45))
    save(share, os.path.join(SITE, "assets", "share.jpg"), icc)


if __name__ == "__main__":
    main()
