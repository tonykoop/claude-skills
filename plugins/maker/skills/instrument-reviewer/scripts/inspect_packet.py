"""Record measurements and source fingerprints without modifying the inputs."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return dict(file=path.name, sha256=digest.hexdigest())


def pdf_pages(path):
    from pypdf import PdfReader
    pages = [page.extract_text() or "" for page in PdfReader(path).pages]
    if not pages:
        raise ValueError("PDF has no pages")
    return pages


def inspect_step(path, pairs=(), sections=(), interfaces=None):
    from geometry import bounds, inventory, pair, section
    rows, shapes = inventory(path)
    data = dict(occurrences=len(rows), invalid=[r["id"] for r in rows if not r["valid"]],
                no_solids=[r["id"] for r in rows if not r["solids"]],
                products=dict(Counter(r["product"] for r in rows)),
                parts=rows, pairs=[], sections=[], errors={})
    for i, (a, b) in enumerate(pairs, 1):
        try:
            if a == b or a not in shapes or b not in shapes:
                raise ValueError("Expected two distinct occurrence IDs")
            if a in data["invalid"] or b in data["invalid"]:
                raise ValueError("Repair or independently inspect invalid shapes before measuring fit")
            result = dict(ids=[a, b], **pair(shapes[a], shapes[b]))
            json.dumps(result, allow_nan=False)
            data["pairs"].append(result)
        except Exception as exc:
            data["errors"][f"pair[{i}]"] = f"{a} {b} — {type(exc).__name__}: {exc}"
    for i, (key, axis, raw) in enumerate(sections, 1):
        try:
            offset = float(raw)
            if key not in shapes or axis not in ("x", "y", "z") or not math.isfinite(offset):
                raise ValueError("Expected an occurrence ID, x/y/z and a finite offset in mm")
            cut = section(shapes[key], axis, offset)
            result = dict(id=key, axis=axis, offset_mm=offset, bounds_mm=bounds(cut))
            json.dumps(result, allow_nan=False)
            data["sections"].append(result)
        except Exception as exc:
            data["errors"][f"section[{i}]"] = f"{key} {axis} {raw} — {type(exc).__name__}: {exc}"
    if interfaces:
        from interfaces import screen
        try:
            rules = json.loads(interfaces.read_text(encoding="utf-8-sig"))
            data["interfaces"] = screen(rows, shapes, rules, pair, data["errors"])
        except (OSError, ValueError) as exc:
            data["errors"]["interfaces"] = str(exc)
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--step", type=Path)
    p.add_argument("--pdf", type=Path)
    p.add_argument("--interfaces", type=Path, help="JSON array of named interface rules")
    p.add_argument("--pair", nargs=2, action="append", default=[], metavar=("A", "B"))
    p.add_argument("--section", nargs=3, action="append", default=[], metavar=("ID", "AXIS", "MM"))
    p.add_argument("--out", type=Path, required=True, help="New JSON file")
    args = p.parse_args()
    if not (args.step or args.pdf) or ((args.pair or args.section or args.interfaces) and not args.step):
        p.error("Supply --step or --pdf. Geometry queries require --step.")
    if args.out.exists():
        p.error("Choose a new output filename")
    report = {"sources": {}, "errors": {}}
    for kind, path in (("step", args.step), ("pdf", args.pdf)):
        if not path:
            continue
        try:
            report["sources"][kind] = fingerprint(path)
            if kind == "pdf":
                pages = pdf_pages(path)
                report["pdf"] = {"pages": pages, "blank_or_scan":
                                 [i for i, page in enumerate(pages, 1) if not page.strip()]}
            else:
                report["step"] = inspect_step(path, args.pair, args.section, args.interfaces)
                if args.interfaces and "interfaces" in report["step"]:
                    report["interface_rules"] = fingerprint(args.interfaces)
                report["errors"].update(report["step"].pop("errors"))
        except Exception as exc:
            report["errors"][kind] = f"{type(exc).__name__}: {exc}"
    payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(payload + "\n")
    for kind, error in report["errors"].items():
        print(kind, error, file=sys.stderr)
    if "step" in report:
        cad = report["step"]
        print(cad["occurrences"], "occurrences,", len(cad["invalid"]), "invalid,",
              len(cad["no_solids"]), "without solids,", len(cad["pairs"]), "pairs checked")
    if "pdf" in report:
        print(len(report["pdf"]["pages"]), "PDF pages,", len(report["pdf"]["blank_or_scan"]),
              "without extracted text")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
