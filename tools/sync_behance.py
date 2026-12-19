"""Pull new projects from Anna's Behance RSS feed into data/works.json, download covers as WebP,
then rebuild the portfolio grid. Run by .github/workflows/behance-sync.yml (daily) or by hand.

New projects get a generic caption ("Айдентика" / "Brand identity"); edit data/works.json to refine it.
"""
import base64
import io
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER = "nutarusina"
FEED = f"https://www.behance.net/feeds/user?username={USER}"
DATA = os.path.join(ROOT, "data", "works.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
WIDTH = 1400


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def project_id(link):
    m = re.search(r"/gallery/(\d+)/", link)
    return m.group(1) if m else None


def nice_title(raw):
    # "BRASA / Design identity" -> "BRASA"
    return raw.split("/")[0].strip() or raw.strip()


def cover_image(cover_url):
    """Behance cover URLs encode the crop in base64 (crop,w,h,x,y). Take the original upload and
    apply that crop for a sharp cover; fall back to the 808px cover if anything fails."""
    m = re.search(r"/projects/[^/]+/([^/]+?)\.([A-Za-z0-9_=-]+)\.(png|jpg|jpeg|gif|webp)$", cover_url)
    if m:
        try:
            spec = base64.b64decode(m.group(2) + "==").decode()
            _, w, h, x, y = spec.split(",")
            w, h, x, y = map(int, (w, h, x, y))
            original = re.sub(r"/projects/[^/]+/", "/projects/original/", cover_url)
            im = Image.open(io.BytesIO(get(original)))
            im = im.crop((x, y, x + w, y + h))
            return im
        except Exception as exc:  # noqa: BLE001
            print(f"  original+crop failed ({exc}); using 808px cover", file=sys.stderr)
    big = re.sub(r"/projects/[^/]+/", "/projects/808/", cover_url)
    return Image.open(io.BytesIO(get(big)))


def save_webp(im, pid):
    im = im.convert("RGB")
    if im.width > WIDTH:
        im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
    rel = f"images/works/{pid}.webp"
    im.save(os.path.join(ROOT, rel), "WEBP", quality=82, method=6)
    return rel


def main():
    with open(DATA, encoding="utf-8") as f:
        works = json.load(f)
    by_id = {w["id"]: w for w in works}

    root = ET.fromstring(get(FEED))
    changed = False
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        pid = project_id(link)
        if not pid:
            continue
        desc = item.findtext("description") or ""
        m = re.search(r"src='([^']+)'", desc)
        cover = m.group(1) if m else None
        entry = by_id.get(pid)
        if entry is None:
            date = parsedate_to_datetime(item.findtext("pubDate").strip()).date().isoformat()
            entry = {
                "id": pid,
                "title": nice_title(item.findtext("title") or pid),
                "url": link,
                "date": date,
                "image": "",
                "cat_uk": "",
                "cat_en": "",
            }
            works.append(entry)
            by_id[pid] = entry
            print(f"new project: {entry['title']} ({pid})")
            changed = True
        if cover and not (entry.get("image") and os.path.exists(os.path.join(ROOT, entry["image"]))):
            print(f"  downloading cover for {entry['title']}")
            entry["image"] = save_webp(cover_image(cover), pid)
            changed = True

    if changed:
        works.sort(key=lambda w: w.get("date", ""), reverse=True)
        with open(DATA, "w", encoding="utf-8") as f:
            json.dump(works, f, ensure_ascii=False, indent=2)
            f.write("\n")
    else:
        print("no new projects")

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_works
    build_works.main()


if __name__ == "__main__":
    main()
