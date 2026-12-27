"""Prepare search batches and render attributed, static instrument technique guides."""
import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, quote_plus, urlsplit

SITES = {"YouTube": "youtube.com/watch", "Shorts": "youtube.com/shorts", "Reels": "instagram.com/reel"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def required(record, field):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError(f"Invalid {field}")
    return value.strip()


def canonical(url):
    """Return display platform, canonical identifier and public link. Strip tracking."""
    u = urlsplit(url)
    host = u.netloc.lower().removeprefix("www.")
    path = u.path.rstrip("/")
    if u.scheme != "https" or "\\" in url:
        raise ValueError("Use direct HTTPS video links")
    if host == "instagram.com" and re.fullmatch(r"/reel/[A-Za-z0-9_-]+", path):
        return "Reels", "ig:" + path, "https://www.instagram.com" + path + "/"
    if host == "youtu.be":
        key, kind = path[1:], "YouTube"
    elif host in ("youtube.com", "m.youtube.com") and path == "/watch":
        ids = parse_qs(u.query).get("v", [])
        key, kind = ids[0] if len(ids) == 1 else "", "YouTube"
    elif host == "youtube.com" and path.startswith("/shorts/"):
        key, kind = path[8:], "Shorts"
    else:
        raise ValueError("Unsupported video URL")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", key):
        raise ValueError("Invalid video ID")
    prefix = "shorts/" if kind == "Shorts" else "watch?v="
    return kind, "yt:" + key, "https://www.youtube.com/" + prefix + key


def searches(term):
    query = quote_plus(term)
    return {"YouTube": "https://www.youtube.com/results?search_query=" + query,
            "Shorts": "https://www.youtube.com/results?search_query=" + query + "+%23shorts",
            "Reels": "https://www.google.com/search?q=site%3Ainstagram.com%2Freel%2F+" + query}


def collect(catalog, terms, videos, today, days=180, listings=False):
    groups = {}
    seen = set()
    if not isinstance(catalog, list) or not catalog or not isinstance(videos, list):
        raise ValueError("Expected a nonempty catalog and a video array")
    for entry in catalog:
        slug = required(entry, "slug")
        if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", slug) or slug in groups:
            raise ValueError(f"Bad or duplicate slug {slug}")
        groups[slug] = dict(slug=slug, name=required(entry, "name"),
                            term=required(terms, slug), clips=[])
        image = entry.get("image")
        if image and re.fullmatch(r"assets/gallery/[a-zA-Z0-9_-]+\.(?:webp|png|jpg|svg)", image):
            groups[slug].update(image=image, credit=entry.get("credit") or "",
                                caption=entry.get("caption") or entry["name"])
    for row in videos:
        slug, state = required(row, "slug"), required(row, "status")
        if slug not in groups or state not in ("candidate", "hold", "listing", "watched"):
            raise ValueError(f"Unknown instrument or state {slug} {state}")
        platform, key, url = canonical(required(row, "url"))
        if (slug, key) in seen:
            raise ValueError(f"Duplicate clip {slug} {key}")
        seen.add((slug, key))
        if state in ("hold", "candidate"):
            continue
        fields = "step title question creator checked"
        if state == "watched":
            fields += " segment notes"
        item = {field: required(row, field) for field in fields.split()}
        age = (today - date.fromisoformat(item["checked"])).days
        if age < 0:
            raise ValueError(f"Future review {slug}")
        if age > days or (state == "listing" and not listings):
            continue
        groups[slug]["clips"].append(dict(item, status=state, platform=platform, url=url))
    return groups


def markdown(value):
    return re.sub(r"([\\\x60*_{}\[\]()#+!|~])", r"\\\1", escape(value))


def packet(group):
    lines = ["# Watch makers · " + markdown(group["name"]), "",
             "Use these demonstrations for context. Follow the written plan and verify the fit on your build.", ""]
    for item in group["clips"]:
        lines += ["## " + markdown(item["step"]) + " · " + markdown(item["title"]), "",
                  markdown(item["creator"]) + " · " + item["platform"] + " · " + item["checked"], ""]
        if item["status"] == "listing":
            lines += ["Discovery link from the listing. Video content unreviewed.", ""]
        else:
            lines += [markdown(item["segment"]) + " · " + markdown(item["notes"]), ""]
        lines += [markdown(item["question"]), "", "<" + item["url"] + ">", ""]
    lines += ["## Find more demonstrations", "", markdown(group["term"]), ""]
    for platform, url in searches(group["term"]).items():
        lines.append(f"- [{platform} search]({url})")
    return "\n".join(lines) + "\n"


def link(label, url):
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)} ↗</a>'


def gallery(group):
    if not group.get("image") or not group["clips"]:
        return ""
    # Only preserve the catalog's source and license links. Escape all other markup.
    pattern = r'<a href="(https://(?:commons\.wikimedia\.org|creativecommons\.org)/[^"<> ]+)">([^<>]+)</a>'
    parts, start = [], 0
    for match in re.finditer(pattern, group["credit"]):
        parts.extend([escape(group["credit"][start:match.start()]), link(match[2], match[1])])
        start = match.end()
    parts.append(escape(group["credit"][start:]))
    return (f'<figure><img loading="lazy" src="{escape(group["image"])}" alt="{escape(group["caption"])}">'
            f'<figcaption>{escape(group["caption"])} {"".join(parts)}</figcaption></figure>')


def render(group):
    slug = group["slug"]
    links = "".join(link(k, v) for k, v in searches(group["term"]).items())
    cards = []
    for row in group["clips"]:
        fields = {k: escape(v) for k, v in row.items()}
        status = ("Listing only · viewing pending" if row["status"] == "listing"
                  else fields["segment"] + " · " + fields["notes"])
        cards.append(f'''<article><div class="eyebrow">{fields["step"]}</div>
<h3>{fields["title"]}</h3><strong>{fields["creator"]}</strong>
<p>{fields["question"]}</p><small>{status} · {fields["checked"]}</small>
{link("▶  Open on " + row["platform"], row["url"])}</article>''')
    return f'''<section id="{slug}" data-count="{len(cards)}"><h2>{escape(group["name"])}</h2>
<div class="grid">{gallery(group)}{"".join(cards)}</div>
<div class="search"><span>Search for <b>{escape(group["term"])}</b></span>{links}</div></section>'''


def build(groups, out):
    target = out / "packets"
    target.mkdir(parents=True, exist_ok=True)
    items = sorted(groups.values(), key=lambda x: (not x["clips"], x["name"].casefold()))
    for group in items:
        path = target / group["slug"]
        path.with_suffix(".md").write_text(packet(group), encoding="utf-8")
        path.with_suffix(".json").write_text(json.dumps(group, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    template = Path(__file__).resolve().parents[1] / "assets/watch.html"
    body = "\n".join(map(render, items))
    (out / "watch.html").write_text(template.read_text(encoding="utf-8").replace("<!--FEEDS-->", body),
                                    encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="command", required=True)
    for cmd in ("queries", "build"):
        sub = subs.add_parser(cmd)
        sub.add_argument("catalog", type=Path)
        sub.add_argument("terms", type=Path)
        sub.add_argument("--slug")
    sub.add_argument("videos", type=Path)
    sub.add_argument("out", type=Path)
    sub.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    sub.add_argument("--days", type=int, default=180)
    sub.add_argument("--listings", action="store_true")
    args = p.parse_args()
    try:
        query = args.command == "queries"
        rows = [] if query else read(args.videos)
        groups = collect(read(args.catalog), read(args.terms), rows, date.today() if query else args.as_of,
                         180 if query else args.days, False if query else args.listings)
        if args.slug:
            groups = {args.slug: groups[args.slug]}
        if query:
            for slug, group in groups.items():
                for site in SITES.values():
                    print(f"{slug}\tsite:{site} {group['term']}")
        else:
            build(groups, args.out)
            count = sum(len(g["clips"]) for g in groups.values())
            print(len(groups), "designs,", count, "links,", sum(r["slug"] in groups for r in rows)-count,
                  "withheld")
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
