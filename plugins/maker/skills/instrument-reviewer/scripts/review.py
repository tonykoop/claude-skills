"""Validate an authored instrument review and render a revision-aware Markdown handoff."""
import argparse
import json
from pathlib import Path
import re

SEVERITY = ("blocker", "major", "minor")
STATUSES = ("open", "needs-test", "disputed", "resolved")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def content(obj, fields):
    for k in fields:
        require(isinstance(obj.get(k), str) and obj[k].strip(), f"Missing text for {k}")


def validate(doc):
    require(isinstance(doc, dict), "Expected a review object")
    content(doc, ["instrument", "revision", "scope", "limitations", "next_test"])
    require(doc.get("maturity") in ("L0", "L1", "L2", "L3", "L4", "unknown"), "Invalid maturity")
    if doc["maturity"] in ("L2", "L3", "L4"):
        content(doc, ["physical_evidence"])
    require(isinstance(doc.get("sources"), dict) and doc["sources"], "Identify reviewed sources")
    for key, src in doc["sources"].items():
        require(key.strip() and isinstance(src, dict), "Bad source")
        content(src, ["file", "sha256"])
        require(re.fullmatch("[0-9a-fA-F]{64}", src["sha256"]), "Invalid SHA-256")
    require(isinstance(doc.get("findings"), list), "Expected findings list")
    index = {}
    for f in doc["findings"]:
        require(isinstance(f, dict), "Bad finding")
        content(f, ["id", "title", "location", "evidence", "impact", "action", "test"])
        code = f["id"]
        require(re.fullmatch("[A-Za-z0-9_-]+", code) and code not in index,
                f"Invalid or repeated ID {code}")
        require(f.get("severity") in SEVERITY and f.get("status") in STATUSES, f"Bad rating {code}")
        if f["status"] == "resolved":
            content(f, ["retest"])
        index[code] = f
    return index


def render(doc, previous=None):
    current = validate(doc)
    old = validate(previous) if previous is not None else {}
    if previous is not None:
        require(previous["instrument"] == doc["instrument"], "Different instrument identifiers")
    missing = sorted(old.keys() - current.keys())
    lines = [f"# {doc['instrument']} · {doc['revision']}", "",
             f"**Evidence level {doc['maturity']}**", "", doc["scope"], "",
             "## Limits", "", doc["limitations"], ""]
    if doc.get("physical_evidence"):
        lines.extend([doc["physical_evidence"], ""])
    lines.extend(["## Next test", "", doc["next_test"], ""])
    if previous is not None:
        lines.extend([f"## Changes since {previous['revision']}", ""])
        if previous["sources"] == doc["sources"]:
            lines.extend(["Source fingerprints unchanged.", ""])
        for code in missing:
            lines.append(f"- {code} · Unverified this round. Previously {old[code]['status']} — {old[code]['title']}")
        for code, item in current.items():
            if code in old:
                before = old[code]
                change = f"{before['status']} ({before['severity']}) → {item['status']} ({item['severity']})"
                if before["status"] == "resolved" and item["status"] != "resolved":
                    change += " · REOPENED"
                if before["evidence"] != item["evidence"]:
                    change += f". Previous evidence — {before['evidence']}"
            else:
                change = "New finding"
            lines.append(f"- {code} · {change}")
        lines.append("")
    if not current:
        lines.extend(["No findings recorded in this scope. This does not certify the design.", ""])
    order = lambda f: (f["status"] == "resolved", SEVERITY.index(f["severity"]), f["id"])
    for item in sorted(current.values(), key=order):
        lines.extend([f"## {item['id']} · {item['title']}", "",
                      f"**{item['severity'].upper()} · {item['status']}** — {item['location']}", ""])
        for label, key in (("Evidence", "evidence"), ("Consequence", "impact"),
                           ("Revision", "action"), ("Acceptance test", "test"), ("Retest", "retest")):
            if item.get(key):
                lines.extend([f"**{label}**  {item[key]}", ""])
    lines.extend(["## Reviewed files", ""])
    for src in doc["sources"].values():
        lines.append(f"- {src['file']} · SHA-256 `{src['sha256']}`")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("--previous", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        previous = json.loads(args.previous.read_text(encoding="utf-8-sig")) if args.previous else None
        result = render(json.loads(args.ledger.read_text(encoding="utf-8-sig")), previous)
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(result)
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
