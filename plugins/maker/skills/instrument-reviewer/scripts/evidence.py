"""Verify relative file paths under a reviewer-selected directory and render coverage."""

import hashlib
from pathlib import Path
import re


def local(root, name):
    root = Path(root).resolve(strict=True)
    if (
        not isinstance(name, str)
        or not name
        or Path(name).is_absolute()
        or ".." in Path(name).parts
        or "\\" in name
    ):
        raise ValueError(f"Unsafe relative path {name!r}")
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Outside evidence root or not a file: {name}")
    return path


def verify(root, sources):
    for key, src in sources.items():
        digest = hashlib.sha256()
        with local(root, src["file"]).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != src["sha256"].lower():
            raise ValueError(f"SHA-256 mismatch for {key}")


def manifest(root, path):
    sources = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        if not match or match[2] in sources:
            raise ValueError("Malformed or repeated manifest entry")
        sources[match[2]] = dict(file=match[2], sha256=match[1])
    if not sources:
        raise ValueError("Empty manifest")
    verify(root, sources)
    return len(sources)


def coverage(doc):
    c = doc["coverage"]
    if not isinstance(c, dict) or set(c) != {"expected", "rows"}:
        raise ValueError("Coverage requires expected and rows")
    expected, rows = c["expected"], c["rows"]
    if (
        not isinstance(expected, list)
        or not expected
        or not all(isinstance(x, str) and x.strip() for x in expected)
        or len(set(expected)) != len(expected)
        or not isinstance(rows, list)
    ):
        raise ValueError("Expected unique coverage items and a row list")
    lines = ["| Item | Depth | Evidence or reason |", "|---|---|---|"]
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k].strip()
            for k in ("item", "depth", "detail")
        ):
            raise ValueError("Incomplete coverage row")
        name = row["item"]
        if name in seen or row["depth"] not in ("full", "sampled", "not checked"):
            raise ValueError(f"Invalid or repeated coverage: {name}")
        seen.add(name)
        lines.append(
            "| "
            + " | ".join(
                " ".join(row[k].split()).replace("|", "&#124;")
                for k in ("item", "depth", "detail")
            )
            + " |"
        )
    if set(expected) != seen:
        raise ValueError(f"Coverage mismatch: {sorted(set(expected) ^ seen)}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("manifest", type=Path)
    args = p.parse_args()
    try:
        print(manifest(args.root, args.manifest), "files verified")
    except (ValueError, OSError) as exc:
        p.error(str(exc))
