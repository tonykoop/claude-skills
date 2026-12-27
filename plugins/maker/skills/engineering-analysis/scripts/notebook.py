"""Create a self-contained Wolfram study with an independent Python reference table."""
import argparse
import csv
from decimal import Decimal
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil
import tempfile

TEMPLATES = Path(__file__).resolve().parents[1] / "assets" / "wolfram"
HEADER = ["case", "model", "input", "x", "output", "y"]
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


def rows(study):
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
            require(isinstance(points, list) and len(points) >= 2, "Provide at least two observations")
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


def reference(doc):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(HEADER)
    for row in rows(doc):
        for pos in (3, 5):
            row[pos] = format(Decimal(str(row[pos])), "f")
        writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def inventory(folder):
    files = []
    for name, role in (("inputs.json", "study inputs"), ("Study.nb", "notebook"),
                       ("Study.wl", "script"), ("reference.csv", "calculation")):
        path = folder / name
        require(not path.is_symlink(), f"Expected local file {name}")
        files.append(dict(path=name, role=role, origin="calculated" if name == "reference.csv" else "authored",
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    return files


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate key {key}")
            result[key] = value
        return result

    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda token: number(token))


def verify(folder):
    doc = parse((folder / "inputs.json").read_bytes())
    require(reference(doc) == (folder / "reference.csv").read_bytes(), "Reference table differs")
    record = json.loads((folder / "study-files.json").read_text(encoding="utf-8"))
    require(record["revision"] == doc["revision"] and record["files"] == inventory(folder),
            "Revision or file digest differs")


def build(source, out):
    require(not out.exists(), "Choose a new output directory")
    raw = source.read_bytes()
    data = parse(raw)
    result = reference(data)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp) / "study"
        folder.mkdir()
        (folder / "inputs.json").write_bytes(raw)
        (folder / "reference.csv").write_bytes(result)
        for name in ("Study.nb", "Study.wl"):
            shutil.copyfile(TEMPLATES / name, folder / name)
        # Preserve the bytes when a study moves between Windows and Unix via Git.
        (folder / ".gitattributes").write_bytes(
            b"Study.nb -text\nStudy.wl -text\ninputs.json -text\nreference.csv -text\n")
        record = dict(revision=data["revision"], files=inventory(folder))
        (folder / "study-files.json").write_bytes((json.dumps(record, indent=2) + "\n").encode())
        verify(folder)
        folder.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    make = cmd.add_parser("build")
    make.add_argument("source", type=Path)
    make.add_argument("out", type=Path)
    cmd.add_parser("check").add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.source, args.out)
        else:
            verify(args.out)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, ArithmeticError) as exc:
        parser.error(str(exc))
    print("Python reference and file hashes checked. Wolfram execution is separate.")


if __name__ == "__main__":
    main()
