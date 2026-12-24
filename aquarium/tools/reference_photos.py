"""Gather open reference photographs of an animal or a thing and lay them out as numbered contact sheets, to look at before modelling.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.reference_photos"
    $PY ~/aquarium-ref/kelp --commons "giant kelp underwater" "Macrocystis pyrifera frond" --inat "Macrocystis pyrifera"
    $PY ~/aquarium-ref/kelp --big 3,17,22                 # afterwards: those photographs large on one sheet (big.jpg)

--commons: search words on Wikimedia Commons (20 photographs a search); --inat: a taxon's research-grade observations on iNaturalist,
most voted first (24 a page; --pages N for more). Written to the folder: 000.jpg ..., rows.json (each one's number, title, page, licence
and credit), sheet0.jpg ... (48 a sheet, each with its number). A later run into the same folder adds to it and keeps the numbers.

The folder must be outside the repository: reference photographs never go into git, and this refuses to write there.
The requests carry the search words and a generic client name, nothing else: no name, address, site or project. Put nothing private in
the search words.

Not here: Google, stock sites or anything that needs a key; picking the good ones (look at the sheets); any use of a photograph in
the scene itself. They are for looking at. Check a photograph's licence in rows.json before it leaves the machine.
"""
from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CLIENT = {"User-Agent": "reference-image-lookup/1.0"}
LARGEST = 20_000_000                 # bytes of one photograph
TILE, ACROSS, A_SHEET = (240, 170), 8, 48


def _get(url: str, limit: int = LARGEST) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"not https: {url}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=CLIENT), timeout=25) as r:
        b = r.read(limit + 1)
    if len(b) > limit:
        raise ValueError("too large")
    return b


def commons(words: str) -> list[dict]:
    q = dict(action="query", format="json", generator="search", gsrsearch=words, gsrnamespace=6, gsrlimit=20, prop="imageinfo",
             iiprop="url|extmetadata|size", iiurlwidth=1024)
    out = []
    for p in json.loads(_get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q))).get("query", {}).get("pages", {}).values():
        info = p["imageinfo"][0]
        meta = info.get("extmetadata") or {}
        if p["title"].lower().endswith(("jpg", "jpeg", "png")) and info.get("thumburl"):
            out.append({"source": f"commons: {words}", "title": p["title"], "url": info["thumburl"], "page": info["descriptionurl"],
                        "licence": (meta.get("LicenseShortName") or {}).get("value", ""), "credit": (meta.get("Artist") or {}).get("value", "")[:200]})
    return out


def inat(taxon: str, page: int) -> list[dict]:
    q = dict(taxon_name=taxon, quality_grade="research", photos="true", order_by="votes", per_page=24, page=page)
    out = []
    for o in json.loads(_get("https://api.inaturalist.org/v1/observations?" + urllib.parse.urlencode(q)))["results"]:
        if o.get("photos"):
            ph = o["photos"][0]
            out.append({"source": f"inat: {taxon}", "title": f"iNaturalist {o['id']}", "url": ph["url"].replace("square", "large"), "page": o["uri"],
                        "licence": ph.get("license_code") or "all rights reserved", "credit": (ph.get("attribution") or "")[:200]})
    return out


def outside_repo(folder: str) -> Path:
    out = Path(folder).expanduser().resolve()
    if out == REPO or REPO in out.parents:
        raise SystemExit(f"{out} is inside the repository: reference photographs never go into git. Give a folder outside it.")
    return out


def sheets(out: Path, numbers: list[int], name: str = "sheet", tile=TILE, across=ACROSS, a_sheet=A_SHEET) -> list[Path]:
    from PIL import Image, ImageDraw
    good = []
    for i in numbers:
        try:
            good.append((i, Image.open(out / f"{i:03d}.jpg").convert("RGB")))
        except Exception:               # not a picture after all
            pass
    made = []
    for s in range(0, len(good), a_sheet):
        part = good[s:s + a_sheet]
        sheet = Image.new("RGB", (tile[0] * across, tile[1] * ((len(part) + across - 1) // across)))
        for k, (i, m) in enumerate(part):
            m.thumbnail(tile)
            d = ImageDraw.Draw(m)
            d.rectangle((0, 0, 8 + 7 * len(str(i)), 14), fill=(0, 0, 0))
            d.text((3, 2), str(i), fill=(255, 255, 0))
            sheet.paste(m, ((k % across) * tile[0], (k // across) * tile[1]))
        made.append(out / (f"{name}{s // a_sheet}.jpg" if a_sheet < 10 ** 6 else f"{name}.jpg"))
        sheet.save(made[-1], quality=88)
    return made


def gather(out: Path, searches: list[str], taxa: list[str], pages: int = 1) -> list[dict]:
    jobs = [lambda w=w: commons(w) for w in searches] + [lambda t=t, p=p: inat(t, p) for t in taxa for p in range(1, pages + 1)]
    rows = []
    with ThreadPoolExecutor(4) as ex:
        for f in [ex.submit(j) for j in jobs]:
            try:
                rows += f.result()
            except Exception as e:
                print("a search failed:", e)
    old = json.loads((out / "rows.json").read_text()) if (out / "rows.json").exists() else []       # a later run adds to the folder
    have, start = {r["url"] for r in old}, max([r["n"] for r in old], default=-1) + 1
    rows = [r for r in {r["url"]: r for r in rows}.values() if r["url"] not in have]

    def fetch(i):
        try:
            (out / f"{start + i:03d}.jpg").write_bytes(_get(rows[i]["url"]))
            return True
        except Exception:
            return False
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(fetch, range(len(rows))))
    rows = old + [{"n": start + i, **r} for i, r in enumerate(rows) if got[i]]
    (out / "rows.json").write_text(json.dumps(rows, indent=1))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", help="where the photographs go: outside the repository")
    ap.add_argument("--commons", nargs="*", default=[], metavar="WORDS")
    ap.add_argument("--inat", nargs="*", default=[], metavar="TAXON")
    ap.add_argument("--pages", type=int, default=1, help="of each taxon's observations")
    ap.add_argument("--big", default="", help="numbers, comma separated: lay those out large (2 across) as big.jpg; fetches nothing")
    a = ap.parse_args()
    out = outside_repo(a.folder)
    if a.big:
        print(*sheets(out, [int(x) for x in a.big.split(",")], "big", (960, 640), 2, 10 ** 6))
        return
    if not (a.commons or a.inat):
        raise SystemExit("nothing to look for: give --commons and/or --inat")
    out.mkdir(parents=True, exist_ok=True)
    rows = gather(out, a.commons, a.inat, a.pages)
    made = sheets(out, [r["n"] for r in rows])
    print(f"{len(rows)} photographs in {out}; sheets:", *made)


if __name__ == "__main__":
    main()
