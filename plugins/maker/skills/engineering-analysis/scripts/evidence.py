"""Audit a local v0.1 manifest. No code execution, unpacking, network or automatic approval."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

AXES = "model_fit input_quality verification reproducibility validation uncertainty applicability".split()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def text(obj, keys):
    for key in keys.split():
        check(isinstance(obj.get(key), str) and obj[key].strip(), f"Missing text for {key}")


def table(rows, key="id"):
    check(isinstance(rows, list), f"Expected list indexed by {key}")
    out = {}
    for row in rows:
        text(row, key)
        check(row[key] not in out, f"Duplicate {key}: {row[key]}")
        out[row[key]] = row
    return out


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def verify_files(root, records):
    seen = set()
    for name, item in records.items():
        text(item, "origin role sha256")
        parts = name.split("/")
        check(not any(p in ("", ".", "..") for p in parts) and ":" not in name and "\\" not in name,
              f"Unsafe path {name}")
        path = root.joinpath(*parts).resolve()
        check(path.is_relative_to(root) and path.is_file() and path not in seen, f"Invalid path {name}")
        seen.add(path)
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        check(digest == item["sha256"], f"SHA-256 mismatch {name}")


def evaluate(rule, result):
    check(rule["unit"] == result["unit"], "Acceptance unit mismatch")
    check(number(rule["limit"]) and rule["sense"] in ("at_least", "at_most"), "Invalid limit")
    check(type(rule["set_before_solving"]) is bool, "Declare criterion timing")
    value = result["value"]
    outcome = rule["outcome"]
    check(outcome in ("met", "not_met", "undetermined"), "Unknown outcome")
    if result.get("singular") or value is None:
        check(outcome == "undetermined", "Unresolved peak or range must remain undetermined")
    elif outcome != "undetermined":
        meets = value >= rule["limit"] if rule["sense"] == "at_least" else value <= rule["limit"]
        check(meets == (outcome == "met"), "Contradictory acceptance result")
    return outcome if rule["set_before_solving"] else f"exploratory ({outcome})"


def audit(root):
    root = root.resolve()
    doc = json.loads((root / "manifest.json").read_text(encoding="utf-8-sig"))
    check(doc["schema_version"] == "0.1", "Expected schema_version 0.1")
    design = doc["design"]
    text(design, "name revision configuration units readiness")
    files = table(doc["files"], "path")
    verify_files(root, files)
    geo = {r["sha256"] for r in files.values() if r["role"] == "geometry"}
    check(isinstance(design["geometry_sha256"], list) and set(design["geometry_sha256"]) <= geo,
          "Unlisted design geometry")
    refs = {k: table(doc[k]) for k in ("materials", "assumptions")}
    for mat in refs["materials"].values():
        text(mat, "name symmetry")
        if mat["symmetry"] == "orthotropic":
            text(mat, "axes")
        for prop in mat["properties"].values():
            text(prop, "unit basis source")
            check(number(prop["value"]), "Invalid material property")
    for assumption in refs["assumptions"].values():
        text(assumption, "statement effect status")
    cases = table(doc["analyses"])
    check(cases, "No analyses")
    rows = []
    for key, a in cases.items():
        text(a, "question method model")
        check(a["geometry_sha256"] in design["geometry_sha256"], f"{key}: stale geometry reference")
        for kind in refs:
            check(isinstance(a[kind], list) and set(a[kind]) <= refs[kind].keys(), f"{key}: unknown {kind}")
        text(a["solver"], "name version access")
        text(a["provenance"], "origin")
        script = a["provenance"].get("script")
        if script:
            check(script in files, f"{key}: missing script")
        check(a["mesh"] is None or isinstance(a["mesh"], dict), f"{key}: invalid mesh")
        for field in ("boundary_conditions", "convergence"):
            check(isinstance(a[field], list), f"{key}: expected {field} list")
        mesh = a["mesh"] or {}
        deck = mesh.get("input_file")
        if deck:
            check(deck in files and files[deck]["role"] == "solver input", f"{key}: missing solver input")
        if "id" in mesh:
            text(mesh, "id")
        scores = a["credibility"]
        check(isinstance(scores.get("reasons"), dict) and scores["reasons"] and
              all(isinstance(v, str) and v.strip() for v in scores["reasons"].values()),
              f"{key}: missing reasons")
        for axis in AXES:
            check(type(scores[axis]) is int and 0 <= scores[axis] <= 4, f"{key}: bad {axis}")
        grade = scores["overall"]
        check(grade in ("E0", "E1", "E2", "E3", "E4", "E5"), "Unknown grade")
        results = table(a["results"], "name")
        check(results, f"{key}: empty results")
        tests = table(a["acceptance"], "quantity")
        check(tests.keys() <= results.keys(), f"{key}: unknown criterion quantity")
        for name, result in results.items():
            text(result, "unit")
            check(type(result.get("singular", False)) is bool, f"{key}: singular must be Boolean")
            v = result["value"]
            if v is None:
                check(number(result["low"]) and number(result["high"]) and result["low"] <= result["high"],
                      f"{key}: invalid interval")
            else:
                check(number(v), f"{key}: nonfinite value")
            source = result.get("file")
            if source:
                check(source in files, f"{key}: unlisted result")
            outcome = evaluate(tests[name], result) if name in tests else "no criterion"
            # A listed deck does not establish that it produced every reported result.
            ceiling = 2 if source or script else 1
            same_mesh = bool(mesh.get("id")) and mesh["id"] == result.get("mesh_id")
            if (deck and same_mesh and a["boundary_conditions"] and source and files[source]["role"] == "result"
                    and a["solver"]["access"] != "hosted_closed"):
                ceiling = 3
            if result.get("singular"):
                ceiling = min(ceiling, 2)
                outcome = "undetermined (singular)"
            rows.append(dict(case=key, quantity=name, claimed_case_grade=grade,
                             mesh_match=same_mesh if deck else None,
                             packet_ceiling=f"E{min(int(grade[1]), ceiling)}", outcome=outcome))
    return dict(revision=design["revision"], files_verified=len(files), analyses=len(cases),
                limits="Structural screen only. Match each mesh, frame, unit and result before assigning grades.",
                claims=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(audit(args.directory), indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError) as e:
        print(f"Evidence error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
