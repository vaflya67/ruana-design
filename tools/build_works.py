"""Rebuild the portfolio grid in index.html (UA) and en/index.html (EN) from data/works.json.

Edit data/works.json (order, captions, titles), then run:  python tools/build_works.py
The grid lives between <!-- WORKS:START --> and <!-- WORKS:END --> in both pages.
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START, END = "<!-- WORKS:START -->", "<!-- WORKS:END -->"

PAGES = [
    # (file, language, prefix for image paths)
    ("index.html", "uk", ""),
    ("en/index.html", "en", "../"),
]


def load_works():
    with open(os.path.join(ROOT, "data", "works.json"), encoding="utf-8") as f:
        works = json.load(f)
    # newest first; projects without a cover image yet are skipped
    works.sort(key=lambda w: w.get("date", ""), reverse=True)
    return [w for w in works if w.get("image") and os.path.exists(os.path.join(ROOT, w["image"]))]


def render(works, lang, prefix):
    e = html.escape
    out = []
    for i, w in enumerate(works):
        title = w.get("title_en", w["title"]) if lang == "en" else w["title"]
        cat = w.get("cat_en" if lang == "en" else "cat_uk") or ("Brand identity" if lang == "en" else "Айдентика")
        alt = f"{title} — {cat}"
        wide = " work--wide" if i % 3 == 0 else ""
        out.append(
            f'          <a href="{e(w["url"])}" target="_blank" rel="noopener noreferrer" class="work reveal{wide}">\n'
            f'            <div class="work__media"><img src="{prefix}{e(w["image"])}" alt="{e(alt)}" loading="lazy" decoding="async"></div>\n'
            f'            <div class="work__info">\n'
            f'              <h3 class="work__name">{e(title)}</h3>\n'
            f'              <p class="work__cat">{e(cat)}</p>\n'
            f'            </div>\n'
            f'          </a>'
        )
    return "\n".join(out)


def main():
    works = load_works()
    for path, lang, prefix in PAGES:
        full = os.path.join(ROOT, path)
        with open(full, encoding="utf-8", newline="") as f:
            text = f.read()
        nl = "\r\n" if "\r\n" in text else "\n"
        block = render(works, lang, prefix).replace("\n", nl)
        pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
        if not pattern.search(text):
            raise SystemExit(f"markers not found in {path}")
        text = pattern.sub(lambda m: START + nl + block + nl + "          " + END, text)
        with open(full, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print(f"{path}: {len(works)} works")


if __name__ == "__main__":
    main()
