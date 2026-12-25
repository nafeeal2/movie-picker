"""Collect film and series candidates from English Wikipedia, 2000 onwards.

Reads the per-year categories, drops stub articles, then gets recent page views
as a measure of how well known each title is. Writes to OUT_DIR: candidates.json (titles with
views) and everything.json (all titles, for the lesser-known list, without non-fiction).
Usage: python tools/fetch_titles.py OUT_DIR
"""
import hashlib, json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

YEARS = range(2000, date.today().year + 1)
# category key: (Wikipedia categories, smallest article in bytes worth checking)
CATS = {
    "en": (["{y} American films", "{y} American animated films"], 30000),
    "hi": (["{y} Hindi-language films"], 9000),
    "bn": (["{y} Bengali-language films", "{y} Bangladeshi films"], 2500),
    "tv": (["{y} American television series debuts", "{y} British television series debuts",
            "{y} Canadian television series debuts"], 25000),
}
OUT = Path(sys.argv[1])
CACHE = OUT / "wiki_cache"  # finished requests, so a rerun carries on where it stopped


def api(params):
    params = dict(params, action="query", format="json", formatversion=2, maxlag=5)
    query = urllib.parse.urlencode(params)
    saved = CACHE / (hashlib.sha1(query.encode()).hexdigest() + ".json")
    if saved.exists():
        return json.loads(saved.read_text(encoding="utf-8"))
    for attempt in range(8):
        wait = 5 * (attempt + 1)
        try:
            req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + query,
                                         headers={"User-Agent": "movie-picker-list-builder/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)
            if "error" not in res:
                saved.write_text(json.dumps(res), encoding="utf-8")
                time.sleep(0.1)
                return res
            err = res["error"].get("info")
        except urllib.error.HTTPError as e:
            err = e
            if (e.headers.get("Retry-After") or "").isdigit():
                wait = max(wait, int(e.headers["Retry-After"]))
        except (urllib.error.URLError, TimeoutError) as e:
            err = e
        print(f"  waiting {wait}s: {err}", flush=True)
        time.sleep(wait)
    raise SystemExit(f"Wikipedia request failed: {err}")


def query_all(params):
    cont = {}
    while True:
        res = api({**params, **cont})
        yield from res.get("query", {}).get("pages", [])
        cont = res.get("continue")
        if not cont:
            return


def members(category):
    return [(p["pageid"], p["title"], p.get("length", 0)) for p in query_all(
        dict(generator="categorymembers", gcmtitle="Category:" + category, gcmnamespace=0, gcmlimit=500, prop="info"))]


def details(ids):
    got = {}
    for p in query_all(dict(pageids="|".join(map(str, ids)), prop="pageviews|description", pvipdays=60)):
        d = got.setdefault(p["pageid"], {"views": 0, "about": ""})
        d["views"] = max(d["views"], sum(v or 0 for v in (p.get("pageviews") or {}).values()))
        d["about"] = p.get("description") or d["about"]
    return got


CACHE.mkdir(parents=True, exist_ok=True)
start = time.time()
items, everything = {}, {}
for cat, (names, smallest) in CATS.items():
    for year in YEARS:
        for name in names:
            for pid, title, size in members(name.format(y=year)):
                everything.setdefault((pid, cat), {"id": pid, "article": title, "year": year, "cat": cat})
                if size >= smallest:
                    items.setdefault((pid, cat), {"id": pid, "article": title, "year": year, "cat": cat, "size": size})
    print(cat, sum(k[1] == cat for k in items), f"{time.time() - start:.0f}s", flush=True)

# Delete candidates.json to refresh the view counts of titles already checked.
done = OUT / "candidates.json"
seen = {i["id"]: {"views": i["views"], "about": i["about"]}
        for i in (json.loads(done.read_text(encoding="utf-8")) if done.exists() else [])}
ids = sorted({k[0] for k in items} - seen.keys())
print("checking views for", len(ids), flush=True)
for i in range(0, len(ids), 50):
    seen.update(details(ids[i:i + 50]))
    if i % 2000 == 0:
        print(" ", i, f"{time.time() - start:.0f}s", flush=True)

out = [dict(i, **seen.get(i["id"], {"views": 0, "about": ""})) for i in items.values()]
done.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print(len(out), "candidates,", sum(not i["views"] for i in out), "without views,", f"{time.time() - start:.0f}s")

# Leave out non-fiction, shorts and series that began before 2000, using Wikipedia's own categories.
DECADES = range(2000, YEARS[-1] + 1, 10)
drop = [f"{y} {k}" for y in YEARS for k in ("documentary films", "short films")]
drop += [f"{d}s {c} {k}" for d in DECADES for c in ("American", "British", "Canadian")
         for k in ("reality television series", "documentary television series", "game shows", "television talk shows")]
drop += [f"{d}s {k}" for d in DECADES for k in (
    "American television news shows", "Canadian television news shows", "American cooking television series",
    "American late-night television series")]
drop += [f"{y} {c} television series debuts" for y in range(1985, 2000) for c in ("American", "British")]
drop += ["American short documentary films", "American television news shows", "American television talk shows",
         "BBC television news shows", "BBC television documentaries", "ESPN original programming"]
unwanted = set()
for name in drop:
    found = members(name)
    unwanted.update(pid for pid, _, _ in found)
    if not found:
        print("  empty category:", name, flush=True)
kept = [i for i in everything.values() if i["id"] not in unwanted]
(OUT / "everything.json").write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
print(len(everything), "titles in all,", len(kept), "after leaving out non-fiction,", f"{time.time() - start:.0f}s")
