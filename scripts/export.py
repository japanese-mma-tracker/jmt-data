"""Build data.json for the JAPANESE MMA TRACKER web app from an export of the app's database.

usage: python3 scripts/export.py <export dir> data.json

<export dir> is what ArtifactData list/get with out_dir writes:
  events/*.json, fighters/*.json (with wiki / wikiEn: the fighter's Wikipedia pages, and sherdog: the Sherdog page when one of them is missing), results/*.json, meta/info.json,
  and (each may be missing)
  videos/*.json, news/*.json (the news tab: facts the update checked, in our own words) and
  channels/*.json (the YouTube channels whose new videos mma-from.jp adds to the data it serves).
Each file is one document; its file name (without .json) is the document id.
The script refuses to write when the export looks broken, so a bad run never replaces good data.
"""
import json
import os
import re
import sys

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def rows(src, name):
    d = os.path.join(src, name)
    if not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            doc = json.load(open(os.path.join(d, f), encoding="utf-8"))
            if not isinstance(doc, dict):
                raise SystemExit(f"{name}/{f}: not an object")
            out.append(dict({"id": f[:-5]}, **{k: v for k, v in doc.items() if k != "id"}))
    return out


def order(x):
    v = x.get("order")
    return (v if isinstance(v, (int, float)) else 0, x["id"])


def check(data):
    problems = []
    if len(data["events"]) < 3:
        problems.append("events: fewer than 3")
    if len(data["fighters"]) < 3:
        problems.append("fighters: fewer than 3")
    for e in data["events"]:
        if not isinstance(e.get("title"), str) or not e["title"]:
            problems.append(f"event {e['id']}: no title")
        if e.get("dateJst") is not None and not DATE.match(str(e["dateJst"])):
            problems.append(f"event {e['id']}: bad dateJst {e.get('dateJst')!r}")
        if e.get("category") not in ("abroad", "rizin", "notable", "domestic"):
            problems.append(f"event {e['id']}: bad category {e.get('category')!r}")
        if not isinstance(e.get("bouts", []), list):
            problems.append(f"event {e['id']}: bouts is not a list")
    for f in data["fighters"]:
        if not isinstance(f.get("name"), str) or not f["name"]:
            problems.append(f"fighter {f['id']}: no name")
    if not isinstance(data["meta"].get("updated"), str) or not DATE.match(data["meta"]["updated"]):
        problems.append("meta.updated is not YYYY-MM-DD")
    return problems


NEWS_KINDS = ("booking", "change", "event", "topic", "result")
NEWS_MAX = 150


def news_rows(src):
    """The newest news items that are well formed; a broken item is left out (and named) instead of stopping the export."""
    keep = []
    for n in rows(src, "news"):
        why = None
        if not isinstance(n.get("title"), str) or not n["title"].strip():
            why = "no title"
        elif not DATE.match(str(n.get("date", ""))):
            why = f"bad date {n.get('date')!r}"
        elif n.get("kind") not in NEWS_KINDS:
            why = f"bad kind {n.get('kind')!r}"
        elif n.get("source") is not None and not (isinstance(n["source"], dict) and str(n["source"].get("url", "")).startswith("https://")):
            why = "bad source"
        if why:
            print(f"news {n['id']}: left out ({why})", file=sys.stderr)
            continue
        keep.append(n)
    keep.sort(key=lambda n: (n["date"], str(n.get("at") or ""), n["id"]), reverse=True)
    return keep[:NEWS_MAX]


LINKS = {"wiki": re.compile(r"^https://ja\.wikipedia\.org/wiki/[^\s\"'<>]+$"), "wikiEn": re.compile(r"^https://en\.wikipedia\.org/wiki/[^\s\"'<>]+$"),
         "sherdog": re.compile(r"^https://www\.sherdog\.com/fighter/[A-Za-z0-9%'.-]+-\d+$")}


def fighter_rows(src):
    """The fighters; a link that is not a plain https link to that site is left out (and named), the fighter stays:
    wiki (Japanese Wikipedia), wikiEn (English Wikipedia), sherdog (the Sherdog page, for a fighter without one of them)."""
    out = []
    for f in sorted(rows(src, "fighters"), key=order):
        for k, ok in LINKS.items():
            if k in f and not (isinstance(f[k], str) and ok.match(f[k])):
                print(f"fighter {f['id']}: {k} left out ({f[k]!r})", file=sys.stderr)
                del f[k]
        out.append(f)
    return out


def channel_rows(src):
    ok = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
    return sorted([c for c in rows(src, "channels") if ok.match(str(c.get("channelId", ""))) and isinstance(c.get("name"), str)], key=order)


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    meta = json.load(open(os.path.join(src, "meta", "info.json"), encoding="utf-8"))
    data = {
        "events": sorted(rows(src, "events"), key=order),
        "fighters": fighter_rows(src),
        "results": sorted(rows(src, "results"), key=order, reverse=True),
        "videos": rows(src, "videos"),
        "news": news_rows(src),
        "channels": channel_rows(src),
        "meta": meta,
    }
    problems = check(data)
    if problems:
        raise SystemExit("not written:\n  " + "\n  ".join(problems))
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"wrote {dst}: {len(data['events'])} events, {len(data['fighters'])} fighters, {len(data['results'])} results, "
          f"{len(data['news'])} news, {len(data['channels'])} channels, updated {meta['updated']}")


if __name__ == "__main__":
    main()
