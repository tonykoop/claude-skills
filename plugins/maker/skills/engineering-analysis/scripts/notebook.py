"""Build, revise or check a study with a Python reference table and optional Wolfram notebook."""
import argparse
import csv
from decimal import Decimal
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import tempfile

TEMPLATES = Path(__file__).resolve().parents[1] / "assets" / "wolfram"
HEADER = ["case", "model", "input", "x", "output", "y"]
ROLES = {"inputs.json": "study inputs", "Study.nb": "notebook",
         "Study.wl": "script", "reference.csv": "calculation"}
MODELS = {
    "head01": ("diameter_mm tension_N_m density_kg_m2", "mode01_Hz"),
    "head11": ("diameter_mm tension_N_m density_kg_m2", "mode11_Hz"),
    "ring_mass": ("mean_mm rod_mm density_kg_m3", "mass_g"),
    "rod_EI": ("rod_mm modulus_GPa", "EI_Nm2"),
    "bar_EI": ("width_mm depth_mm modulus_GPa", "EI_Nm2"),
    "string_tension": ("scale_mm pitch_Hz linear_g_m", "tension_N"),
    "open_tube": ("effective_mm sound_m_s", "frequency_Hz"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(obj, key):
    value = obj[key]
    require(isinstance(value, str) and value.strip() and value.isprintable(), f"Invalid {key}")
    return value


def number(x):
    require(type(x) in (float, int) and math.isfinite(x), f"Expected a finite number, got {x!r}")
    return x


def predict(model, p):
    if model in ("head01", "head11"):
        zero = 2.404825557695773 if model == "head01" else 3.831705970207512
        return zero * math.sqrt(p["tension_N_m"]/p["density_kg_m2"]) / (math.pi*p["diameter_mm"]/1000)
    if model == "ring_mass":
        return math.pi**2 * p["mean_mm"] * p["rod_mm"]**2 * p["density_kg_m3"] / 4e6
    if model == "rod_EI":
        return math.pi * p["modulus_GPa"] * p["rod_mm"]**4 / 64000
    if model == "bar_EI":
        return p["modulus_GPa"] * p["width_mm"] * p["depth_mm"]**3 / 12000
    if model == "string_tension":
        return (2*p["scale_mm"]/1000*p["pitch_Hz"])**2 * p["linear_g_m"]/1000
    if model == "open_tube":
        return 500*p["sound_m_s"]/p["effective_mm"]
    raise ValueError(f"Unknown model {model}")


def rows(study, table_only=False):
    for key in ("title", "revision", "question", "limits"):
        label(study, key)
    require(isinstance(study["cases"], list) and study["cases"], "Provide study cases")
    seen = set()
    for case in study["cases"]:
        key, model = label(case, "id"), label(case, "model")
        require(re.fullmatch("[A-Za-z][A-Za-z0-9_-]*", key) and key not in seen, "Bad or duplicate ID")
        seen.add(key)
        label(case, "basis")
        if model == "series":
            x, y = label(case, "input"), label(case, "output")
            require(all(re.fullmatch("[A-Za-z][A-Za-z0-9_]*", k) for k in (x, y)),
                    "Use plain column names with units")
            points = case["points"]
            require(isinstance(points, list) and points, "Provide observations")
            require(table_only or len(points) >= 2, "Use --table-only for a single observation")
            for point in points:
                require(isinstance(point, list) and len(point) == 2, "Expected [x,y]")
                yield [key, model, x, number(point[0]), y, number(point[1])]
            continue
        require(model in MODELS, f"Unknown model {model}")
        inputs, output = MODELS[model]
        p, vary = case["parameters"], label(case, "vary")
        require(isinstance(p, dict) and set(p) == set(inputs.split()) and vary in p,
                f"{key} requires {inputs} and a matching vary field")
        require(all(number(v) > 0 for v in p.values()), "Parameters must be positive")
        lo, hi = number(case["low"]), number(case["high"])
        require(0 < lo < p[vary] < hi, f"{key} requires 0 < low < nominal < high")
        for x in (lo, p[vary], hi):
            trial = {**p, vary: x}
            if model == "ring_mass":
                require(trial["rod_mm"] < trial["mean_mm"], "Invalid ring section")
            yield [key, model, vary, x, output, number(predict(model, trial))]


def reference(doc, table_only=False):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(HEADER)
    for row in rows(doc, table_only):
        for pos in (3, 5):
            row[pos] = format(Decimal(str(row[pos])), "f")
        writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def read_file(path):
    require(not path.is_symlink() and path.is_file(), f"Expected local file {path.name}")
    return path.read_bytes()


def inventory(files):
    return [dict(path=name, role=role, origin="calculated" if name == "reference.csv" else "authored",
                 sha256=hashlib.sha256(files[name]).hexdigest())
            for name, role in ROLES.items() if name in files]


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate key {key}")
            result[key] = value
        return result

    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda token: number(token))


def parent_id(record):
    # Older inventories may have passed through Git line-ending conversion.
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    return dict(revision=record["revision"], inventory_sha256=hashlib.sha256(canonical).hexdigest())


def snapshot(folder, allow_saved_notebook=False):
    record = parse(read_file(folder / "study-files.json"))
    require(isinstance(record, dict) and record.get("format", "wolfram") in ("wolfram", "table"),
            "Invalid study format")
    table = record.get("format") == "table"
    files = {}
    for name, role in ROLES.items():
        path = folder / name
        if table and role in ("notebook", "script"):
            require(not path.exists() and not path.is_symlink(), f"Unexpected {name} in table study")
        else:
            files[name] = read_file(path)
    doc = parse(files["inputs.json"])
    require(reference(doc, table) == files["reference.csv"], "Reference table differs")
    actual = inventory(files)
    require(record["revision"] == doc["revision"] and isinstance(record["files"], list)
            and len(record["files"]) == len(actual), "Revision or file digest differs")
    for saved, current in zip(record["files"], actual):
        if allow_saved_notebook and current["path"] == "Study.nb":
            require(re.fullmatch("[0-9a-f]{64}", saved["sha256"]), "Invalid notebook digest")
            current["sha256"] = saved["sha256"]
        require(saved == current, f"File digest differs for {current['path']}")
    if "parent" in record:
        parent = record["parent"]
        require(label(parent, "revision").strip() != doc["revision"].strip()
                and re.fullmatch("[0-9a-f]{64}", parent["inventory_sha256"]), "Invalid parent")
    return record, files


def verify(folder, parent=None):
    record, _ = snapshot(folder)
    if parent is not None:
        previous, _ = snapshot(parent)
        require(record.get("parent") == parent_id(previous), "Parent inventory differs")


def write_study(raw, out, wolfram, parent=None):
    require(not out.exists() and not out.is_symlink(), "Choose a new output directory")
    data = parse(raw)
    files = {"inputs.json": raw, "reference.csv": reference(data, table_only=not wolfram)}
    if wolfram:
        require(wolfram["Study.nb"].strip(), "Empty notebook")
        files.update(wolfram)
    record = dict(revision=data["revision"], files=inventory(files))
    if not wolfram:
        record["format"] = "table"
    if parent:
        record["parent"] = parent_id(parent)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp) / "study"
        folder.mkdir()
        for name, contents in files.items():
            (folder / name).write_bytes(contents)
        # Preserve the bytes when a study moves between Windows and Unix via Git.
        (folder / ".gitattributes").write_bytes("".join(f"{name} -text\n" for name in files).encode())
        (folder / "study-files.json").write_bytes((json.dumps(record, indent=2) + "\n").encode())
        verify(folder)
        folder.rename(out)


def build(source, out, table_only=False):
    wolfram = {} if table_only else {name: read_file(TEMPLATES / name) for name in ("Study.nb", "Study.wl")}
    write_study(read_file(source), out, wolfram)


def revise(folder, out, revision, notebook=None, inputs=None):
    require(not out.resolve().is_relative_to(folder.resolve()), "Choose a new output outside the study")
    previous, files = snapshot(folder, allow_saved_notebook=notebook is None)
    require("Study.nb" in files, "Use build --table-only for a new table")
    require(revision.strip() and revision.strip() != previous["revision"].strip(), "Choose a new revision")
    doc = parse(read_file(inputs) if inputs else files["inputs.json"])
    require(doc["revision"] in (previous["revision"], revision), "Unexpected input revision")
    doc["revision"] = revision
    if notebook:
        require(notebook.suffix.lower() == ".nb", "Choose a saved .nb file")
    wolfram = {"Study.nb": read_file(notebook) if notebook else files["Study.nb"],
               "Study.wl": files["Study.wl"]}
    write_study((json.dumps(doc, indent=2, allow_nan=False) + "\n").encode(), out, wolfram, previous)
    if notebook is None and inventory(files) != previous["files"]:
        print("Captured an in-place save. The source still fails check until you restore its original "
              "Study.nb from backup.", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    make = cmd.add_parser("build")
    make.add_argument("source", type=Path)
    make.add_argument("out", type=Path)
    make.add_argument("--table-only", action="store_true", help="Omit both Wolfram files")
    edit = cmd.add_parser("revise", help="Capture a saved notebook in a new study folder")
    edit.add_argument("folder", type=Path, help="Existing study with its original inventory")
    edit.add_argument("out", type=Path)
    edit.add_argument("--revision", required=True)
    edit.add_argument("--notebook", type=Path, help="Use a Save As copy instead of Study.nb")
    edit.add_argument("--inputs", type=Path, help="Use a separate edited input JSON")
    check = cmd.add_parser("check")
    check.add_argument("out", type=Path)
    check.add_argument("--parent", type=Path, help="Also verify the original parent and its link")
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.source, args.out, args.table_only)
        elif args.command == "revise":
            revise(args.folder, args.out, args.revision, args.notebook, args.inputs)
        else:
            verify(args.out, args.parent)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, ArithmeticError) as exc:
        parser.error(str(exc))
    print("Python reference and file hashes checked. No Wolfram code was executed.")


if __name__ == "__main__":
    main()
