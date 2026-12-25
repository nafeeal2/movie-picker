"""Turn candidates.json from fetch_titles.py into titles.js for the page.

Keeps the most viewed titles of every year, so each year has something to pick.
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
NOT_WANTED_EN = re.compile(r"\b(Indian|Hindi|Bengali|Bangladeshi)\b", re.I)
SUFFIX = re.compile(r"\s*\((?=[^)]*\b(film|movie|TV|serial|series|miniseries|show|sitcom|cartoon|season|programme|program)\b)[^)]*\)$", re.I)

items = json.loads((Path(sys.argv[1]) / "candidates.json").read_text(encoding="utf-8"))
by_id = {}
for i in items:
    by_id.setdefault(i["id"], {})[i["cat"]] = i


def home(i):
    """The one category for an article that Wikipedia lists under several."""
    cats = by_id[i["id"]]
    if "bn" in cats and re.search(r"Bengali|Bangla", i["about"]):
        return "bn"
    if "hi" in cats and re.search(r"Indian|Hindi|Bollywood", i["about"]):
        return "hi"
    return next(c for c in ("en", "hi", "bn", "tv") if c in cats)


result = {}
for cat, (most, fewest) in KEEP.items():
    years, used = {}, set()
    for i in sorted((i for i in items if i["cat"] == cat), key=lambda i: -i["views"]):
        title = SUFFIX.sub("", i["article"])
        if (home(i) != cat or i["article"].startswith("List of ") or i["views"] < fewest or NOT_WANTED.search(i["about"] + " " + i["article"][len(title):])
                or (cat != "tv" and re.search(r"\b(TV|television) series", i["about"]))
                or (cat in ("en", "tv") and NOT_WANTED_EN.search(i["about"])) or (title, i["year"]) in used):
            continue
        kept = years.setdefault(i["year"], [])
        if len(kept) < most:
            kept.append([title, i["year"]])
            used.add((title, i["year"]))
    result[cat] = [t for y in sorted(years) for t in sorted(years[y])]
    print(cat, len(result[cat]), "titles; per year:", {y: len(years[y]) for y in sorted(years)})

lines = ",\n".join(f"{json.dumps(c)}: [\n" + ",\n".join(json.dumps(t, ensure_ascii=False) for t in ts) + "\n]"
                   for c, ts in result.items())
Path(__file__).parent.parent.joinpath("titles.js").write_text(
    "// Made by tools/build_list.py from English Wikipedia.\nconst TITLES = {\n" + lines + "\n};\n", encoding="utf-8")
