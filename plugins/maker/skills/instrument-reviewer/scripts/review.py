"""Validate an authored instrument review and render a revision-aware Markdown handoff."""
import argparse
import json
from pathlib import Path
import re

from evidence import coverage, verify

SEVERITY = ("blocker", "major", "minor")
STATUSES = ("open", "needs-test", "disputed", "resolved")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def content(obj, fields):
    for k in fields:
        require(isinstance(obj.get(k), str) and obj[k].strip(), f"Missing text for {k}")


def validate(doc, legacy=False):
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
    if "coverage" in doc:
        coverage(doc)
    index = {}
    for f in doc["findings"]:
        require(isinstance(f, dict), "Bad finding")
        content(f, ["id", "title", "location", "evidence", "impact", "action", "test"])
        code = f["id"]
        require(re.fullmatch("[A-Za-z0-9_-]+", code) and code not in index,
                f"Invalid or repeated ID {code}")
        require(f.get("severity") in SEVERITY and f.get("status") in STATUSES, f"Bad rating {code}")
        if "basis" in f:
            require(f["basis"] in ("measured", "calculated", "conflict", "unverified", "owner"),
                    f"Bad evidence basis {code}")
        if "source_ids" in f:
            ids = f["source_ids"]
            require(isinstance(ids, list) and ids and all(isinstance(i, str) and i in doc["sources"] for i in ids),
                    f"Unknown or empty source_ids for {code}")
        if f["status"] == "resolved":
            content(f, ["retest"])
            if not legacy:
                content(f, ["retest_source"])
                require(f["retest_source"] in doc["sources"], f"Unknown retest_source for {code}")
        index[code] = f
    return index


def fingerprints(doc):
    # Renaming a file or relabelling a source does not change the evidence.
    return {src["sha256"].lower() for src in doc["sources"].values()}


def closure_flags(item, before, doc, previous, pending):
    if item["status"] != "resolved":
        return []
    flags = []
    cited = doc["sources"][item["retest_source"]]["sha256"].lower()
    prior_sources = fingerprints(previous)
    if not before or before["status"] != "resolved" or pending:
        if cited in prior_sources:
            flags.append("Closure without new source content. Verify independent retest evidence.")
    if before and (pending or fingerprints(doc) != prior_sources) and before.get("retest"):
        normalize = lambda s: " ".join(s.casefold().split())
        if normalize(before["retest"]) == normalize(item["retest"]):
            flags.append("Retest reused after source changes. Repeat the check on this revision.")
    return flags


def assess(doc, history):
    """Replay oldest first. Omitted findings retain their last observation and criteria."""
    seen, baseline, pending = {}, {}, {}
    previous = None
    for revision in [*history, doc]:
        items = validate(revision, legacy=revision is not doc)
        require(revision["instrument"] == doc["instrument"], "Different instrument identifiers")
        for code, item in items.items():
            before = seen.get(code)
            if item["status"] != "resolved":
                baseline.setdefault(code, item)
                pending.pop(code, None)
            else:
                if previous is None or "retest_source" not in item:
                    flags = ["Unverified historical closure. Supply the open baseline or a fresh retest."]
                else:
                    content(item, ["retest_source"])
                    require(item["retest_source"] in revision["sources"], f"Unknown retest_source for {code}")
                    flags = closure_flags(item, before, revision, previous, code in pending)
                    if before is None:
                        flags.append("No open baseline for this ID. Supply its original test.")
                if code in baseline:
                    first = baseline[code]
                    if SEVERITY.index(item["severity"]) > SEVERITY.index(first["severity"]):
                        flags.append(f"Severity lowered at closure. Check the original {first['severity']} criteria.")
                    if item["test"] != first["test"]:
                        flags.append("Acceptance test changed. Reconcile with the original test.")
                if flags:
                    pending[code] = flags
                else:
                    pending.pop(code, None)
            seen[code] = item
        for code in seen.keys() - items.keys():
            pending[code] = ["Missing from revision"]
        previous = revision
    return pending, {k: v for k, v in seen.items() if k not in items}


def report(doc, history):
    current = validate(doc)
    previous = history[-1] if history else None
    old = validate(previous, legacy=True) if history else {}
    flagged, missing = assess(doc, history)
    lines = [f"# {doc['instrument']} · {doc['revision']}", "",
             f"**Evidence level {doc['maturity']}**", "", doc["scope"], "",
             "## Limits", "", doc["limitations"], ""]
    if doc.get("physical_evidence"):
        lines.extend([doc["physical_evidence"], ""])
    lines.extend(["## Next test", "", doc["next_test"], ""])
    if previous is not None:
        lines.extend([f"## Changes since {previous['revision']}", ""])
        sources, prior_sources = fingerprints(doc), fingerprints(previous)
        if sources == prior_sources:
            lines.extend(["Source fingerprints unchanged.", ""])
        for code, last in sorted(missing.items()):
            lines.append(f"- {code} · Unverified this round. Last recorded as {last['status']} — {last['title']}")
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
            flags = flagged.get(code, [])
            if flags:
                change += " · **CLOSURE NEEDS REVIEW**"
            lines.append(f"- {code} · {change}")
            for flag in flags:
                lines.append(f"  - {flag}")
        lines.append("")
    if not current:
        lines.extend(["No findings recorded in this scope. This does not certify the design.", ""])
    def order(f):
        if f["id"] in flagged:
            return (False, -1, f["id"])
        return (f["status"] == "resolved", SEVERITY.index(f["severity"]), f["id"])

    for item in sorted(current.values(), key=order):
        state = "closure needs review" if item["id"] in flagged else item["status"]
        if not history and item["id"] in flagged:
            lines.extend(["**CLOSURE NEEDS REVIEW**", *flagged[item["id"]], ""])
        lines.extend([f"## {item['id']} · {item['title']}", "",
                      f"**{item['severity'].upper()} · {state}** — {item['location']}", ""])
        if "basis" in item:
            lines.extend([f"**Basis**  {item['basis']}", ""])
        if "source_ids" in item:
            lines.extend(["**Sources**  " + ", ".join(doc["sources"][k]["file"] for k in item["source_ids"]), ""])
        for label, key in (("Evidence", "evidence"), ("Consequence", "impact"),
                           ("Revision", "action"), ("Acceptance test", "test"), ("Retest", "retest")):
            if item.get(key):
                lines.extend([f"**{label}**  {item[key]}", ""])
        if item["status"] == "resolved":
            lines.extend([f"**Retest source**  {doc['sources'][item['retest_source']]['file']}", ""])
    lines.extend(["## Reviewed files", ""])
    for src in doc["sources"].values():
        lines.append(f"- {src['file']} · SHA-256 `{src['sha256']}`")
    return "\n".join(lines) + "\n", bool(flagged or missing)


def render(doc, previous=None):
    return report(doc, [previous] if previous is not None else [])[0]


def author_handoff(doc, history):
    flagged, missing = assess(doc, history)
    lines = [f"# Revision request · {doc['instrument']} · {doc['revision']}", "",
             "Return a frozen revision, changed parts, new risks and test evidence by ID.",
             "The independent reviewer decides closure.", "", doc["next_test"], ""]
    for code in sorted(missing):
        lines.extend([f"- {code} · Restore the missing finding and its original test.", ""])
    for item in sorted(doc["findings"], key=lambda f: SEVERITY.index(f["severity"])):
        code = item["id"]
        if item["status"] == "resolved" and code not in flagged:
            continue
        original = next((f for d in history for f in d["findings"]
                         if f["id"] == code and f["status"] != "resolved"), item)
        lines.extend([f"## {code} · {item['severity']} · {item['title']}", "",
                      item["location"], "",
                      "**Status**  " + ("closure needs review" if code in flagged else item["status"]), "",
                      *flagged.get(code, []), "**Evidence**  " + item["evidence"], "",
                      "**Requested change**  " + item["action"], "",
                      "**Acceptance**  " + original["test"], ""])
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, epilog="Use new output paths. Existing files are never overwritten.")
    p.add_argument("ledger", type=Path)
    p.add_argument("--previous", type=Path, action="append", default=[], help="Repeat oldest first")
    p.add_argument("--strict", action="store_true", help="Exit 3 on suspect closures or omitted IDs")
    p.add_argument("--root", type=Path, help="Rehash all current ledger sources under this directory")
    p.add_argument("--verified", action="store_true",
                   help="Require --root, basis and source_ids on every finding and enforce strict history")
    p.add_argument("--coverage-out", type=Path)
    p.add_argument("--author-out", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        history = [json.loads(path.read_text(encoding="utf-8-sig")) for path in args.previous]
        doc = json.loads(args.ledger.read_text(encoding="utf-8-sig"))
        result, pending = report(doc, history)
        if args.verified:
            require(args.root, "--verified requires --root")
            for item in doc["findings"]:
                require("basis" in item and "source_ids" in item,
                        f"Missing basis or source_ids for {item['id']}")
                if item["status"] == "resolved":
                    require(item["retest_source"] in item["source_ids"],
                            f"Retest source missing from source_ids for {item['id']}")
        if args.root:
            verify(args.root, doc["sources"])
        outputs = [(args.out, result)]
        if args.coverage_out:
            require("coverage" in doc, "Missing coverage")
            outputs.append((args.coverage_out, coverage(doc)))
        if args.author_out:
            outputs.append((args.author_out, author_handoff(doc, history)))
        require(len({path.resolve() for path, _ in outputs}) == len(outputs), "Repeated output path")
        for path, _ in outputs:
            require(not path.exists() and path.parent.is_dir(), f"Unavailable output path {path}")
        for path, text in outputs:
            with path.open("x", encoding="utf-8") as stream:
                stream.write(text)
        if (args.strict or args.verified) and pending:
            raise SystemExit(3)
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
