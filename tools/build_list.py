"""Turn the files from fetch_titles.py into titles.js and titles-more.js for the page.

titles.js has the most viewed titles of every year, so each year has something to pick.
titles-more.js has the lesser-known rest.
Usage: python tools/build_list.py OUT_DIR   (the folder given to fetch_titles.py)
"""
import json, re, sys
from pathlib import Path

# category: (most titles to keep per year, fewest page views in 60 days)
KEEP = {"en": (150, 2000), "hi": (100, 600), "bn": (60, 60), "tv": (100, 2000)}
NOT_WANTED = re.compile(r"documentar|short film|film series|franchise|upcoming|unreleased|web series|"
                        r"reality|game show|quiz|talk show|discussion|news|award|concert|pornographic|telenovela|"
                        r"sport(s|ing) (program|show|tele|talk|news)|football|wrestling|disambiguation|"
                        r"\(19\d\d", re.I)  # the last one is a series that began before 2000
# Lesser-known titles often have no description to go by, so spot broadcasts and non-fiction by name.
NOT_WANTED_TITLE = re.compile(r"\b(WWE|WWF|NFL|MLB|NBA|NHL|NASCAR|UFC|ESPN|MTV News|pregame)\b|Championship Wrestling|"
                              r"\bNews (at|now|today|tonight|live|hour)\b|\b(ABC|BBC|CBS|CNN|Fox|ITV|NBC|Sky) News\b|"
                              r"(Baseball|Football|Basketball|Hockey|Soccer|Golf) on |Night (Baseball|Football|Basketball)|"
                              r"A? Documentary( Film)?$|\bLive (at|in) |\((book|franchise|documentary|Anthologies|Overwatch)\)$", re.I)
NOT_WANTED_EN = re.compile(r"\b(Indian|Hindi|Bengali|Bangladeshi)\b", re.I)
SUFFIX = re.compile(r"\s*\((?=[^)]*\b(film|movie|TV|serial|series|miniseries|show|sitcom|cartoon|season|programme|program)\b)[^)]*\)$", re.I)

items = json.loads((Path(sys.argv[1]) / "candidates.json").read_text(encoding="utf-8"))
everything = json.loads((Path(sys.argv[1]) / "everything.json").read_text(encoding="utf-8"))
about = {i["id"]: i["about"] for i in items}
for i in everything:
    i["about"] = about.get(i["id"], "")
by_id = {}
for i in everything + items:
    by_id.setdefault(i["id"], {})[i["cat"]] = i


def home(i):
    """The one category for an article that Wikipedia lists under several."""
    cats = by_id[i["id"]]
    if "bn" in cats and re.search(r"Bengali|Bangla", i["about"]):
        return "bn"
    if "hi" in cats and re.search(r"Indian|Hindi|Bollywood", i["about"]):
        return "hi"
    return next(c for c in ("en", "hi", "bn", "tv") if c in cats)


def unwanted(i, title):
    return (home(i) != i["cat"] or i["article"].startswith("List of ")
            or NOT_WANTED.search(i["about"] + " " + i["article"][len(title):])
            or (i["cat"] != "tv" and re.search(r"\b(TV|television) series", i["about"]))
            or (i["cat"] in ("en", "tv") and NOT_WANTED_EN.search(i["about"])))


def save(filename, name, titles):
    lines = ",\n".join(f"{json.dumps(c)}: [\n" + ",\n".join(json.dumps(t, ensure_ascii=False) for t in ts) + "\n]"
                       for c, ts in titles.items())
    Path(__file__).parent.parent.joinpath(filename).write_text(
        f"// Made by tools/build_list.py from English Wikipedia.\nconst {name} = {{\n{lines}\n}};\n", encoding="utf-8")


result = {}
for cat, (most, fewest) in KEEP.items():
    years, used = {}, set()
    for i in sorted((i for i in items if i["cat"] == cat), key=lambda i: -i["views"]):
        title = SUFFIX.sub("", i["article"])
        if i["views"] < fewest or unwanted(i, title) or (title, i["year"]) in used:
            continue
        kept = years.setdefault(i["year"], [])
        if len(kept) < most:
            kept.append([title, i["year"]])
            used.add((title, i["year"]))
    result[cat] = [t for y in sorted(years) for t in sorted(years[y])]
    print(cat, len(result[cat]), "titles; per year:", {y: len(years[y]) for y in sorted(years)})

save("titles.js", "TITLES", result)

more = {}
for cat in KEEP:
    known, rest = {tuple(t) for t in result[cat]}, set()
    for i in everything:
        title = SUFFIX.sub("", i["article"])
        if i["cat"] == cat and not unwanted(i, title) and not NOT_WANTED_TITLE.search(title) and (title, i["year"]) not in known:
            rest.add((title, i["year"]))
    more[cat] = sorted(rest, key=lambda t: (t[1], t[0]))
    print(cat, len(more[cat]), "lesser-known titles")
save("titles-more.js", "MORE_TITLES", more)
