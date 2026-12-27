"""Compare STEP bytes conservatively, allowing only two export metadata fields."""

import argparse
import hashlib
import json
from pathlib import Path
import re

# Only complete, single-line records from the supported export format.
STAMP = re.compile(rb"^FILE_NAME\('[^'\r\n]*','(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ?)',")
LABEL = re.compile(rb"^#\d+=NEXT_ASSEMBLY_USAGE_OCCURRENCE\('[^'\r\n]*','([^'\r\n]*)',")


def compare(old, new):
    def digest(data):
        return hashlib.sha256(data).hexdigest()

    if not all(
        x.startswith(b"ISO-10303-21;") and x.rstrip().endswith(b"END-ISO-10303-21;")
        for x in (old, new)
    ):
        raise ValueError("Expected STEP exchange files")
    a, b = old.splitlines(True), new.splitlines(True)
    changes = []
    same = len(a) == len(b)
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x == y:
            continue
        kind = "other"
        for label, pattern in [("timestamp", STAMP), ("occurrence_label", LABEL)]:
            u, v = pattern.match(x), pattern.match(y)
            if (
                u
                and v
                and x[: u.start(1)] == y[: v.start(1)]
                and x[u.end(1) :] == y[v.end(1) :]
            ):
                kind = label
                break
        if kind == "other":
            same = False
        changes.append(dict(line=i, field=kind))
    status = (
        "identical" if old == new else "metadata_only" if same else "inspect_changes"
    )
    return dict(
        status=status,
        sha256=[digest(old), digest(new)],
        line_counts=[len(a), len(b)],
        differences=changes,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("old", type=Path)
    p.add_argument("new", type=Path)
    args = p.parse_args()
    try:
        print(
            json.dumps(compare(args.old.read_bytes(), args.new.read_bytes()), indent=2)
        )
    except (ValueError, OSError) as exc:
        p.error(str(exc))
