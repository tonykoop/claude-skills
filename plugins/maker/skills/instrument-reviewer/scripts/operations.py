"""Sample named STEP occurrences at explicit poses in a common shop coordinate system."""

import argparse
import json
import math
from pathlib import Path
from hashlib import sha256
from checks import vector, number, nonnegative


def place(shape, pose):
    from OCP.gp import gp_Ax1, gp_Pnt, gp_Dir, gp_Trsf, gp_Vec
    from OCP.TopLoc import TopLoc_Location

    if not isinstance(pose, dict) or set(pose) - {
        "axis",
        "pivot_mm",
        "degrees",
        "move_mm",
    }:
        raise ValueError("Unknown placement field")
    tr = gp_Trsf()
    if set(pose) & {"axis", "pivot_mm", "degrees"}:
        axis = vector(pose["axis"])
        if math.hypot(*axis) == 0:
            raise ValueError("Zero rotation axis")
        tr.SetRotation(
            gp_Ax1(gp_Pnt(*vector(pose["pivot_mm"])), gp_Dir(*axis)),
            math.radians(number(pose["degrees"])),
        )
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(*vector(pose.get("move_mm", [0, 0, 0]))))
    return shape.Moved(TopLoc_Location(shift.Multiplied(tr)))


def measure(a, b, intent, limit_mm=0):
    from geometry import pair, volume, BRepCheck_Analyzer
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

    nonnegative(limit_mm)
    if intent == "stock":
        if limit_mm:
            raise ValueError("Include waste in the required shape")
        op = BRepAlgoAPI_Cut(a, b)
        if (
            not op.IsDone()
            or op.Shape().IsNull()
            or not BRepCheck_Analyzer(op.Shape()).IsValid()
        ):
            raise ValueError("Stock subtraction failed")
        missing = volume(op.Shape())
        return dict(missing_mm3=missing, flag=missing > 0)
    result = pair(a, b)
    if result["common_mm3"] is None:
        raise ValueError("Need solid occurrences")
    gap = result["gap_mm"]
    overlap = result["common_mm3"] > 0
    if intent == "clearance":
        result["flag"] = overlap or gap <= 0 or gap < limit_mm
    elif intent == "contact":
        result["flag"] = overlap or gap > limit_mm
    else:
        raise ValueError("Use stock, contact or clearance")
    return result


def run(spec, root):
    from geometry import inventory

    if (
        not isinstance(spec, dict)
        or not isinstance(spec.get("models"), dict)
        or not isinstance(spec.get("steps"), list)
        or set(spec) != {"models", "steps"}
        or not spec["models"]
        or not spec["steps"]
    ):
        raise ValueError("Supply models and ordered steps")
    parts, hashes = {}, {}
    for name, file in spec["models"].items():
        path = (root / file).resolve()
        hashes[name] = sha256(path.read_bytes()).hexdigest()
        rows, shapes = inventory(path)
        for row in rows:
            if row["valid"] and row["solids"] == 1:
                parts[name + ":" + row["id"]] = shapes[row["id"]]
    results = []
    for step in spec["steps"]:
        if (
            not isinstance(step, dict)
            or not isinstance(step.get("id"), str)
            or not isinstance(step.get("poses"), list)
            or set(step) - {"id", "a", "b", "intent", "limit_mm", "poses"}
            or not step.get("id")
            or not step.get("poses")
        ):
            raise ValueError("Specify a named operation with at least one pose")
        if step["a"] == step["b"] or any(r["id"] == step["id"] for r in results):
            raise ValueError("Use separate instances and unique operation IDs")
        samples = []
        for pose in step["poses"]:
            if not isinstance(pose, dict) or set(pose) - {"a", "b"}:
                raise ValueError("Pose expects a and/or b")
            a, b = [place(parts[step[k]], pose.get(k, {})) for k in ("a", "b")]
            samples.append(measure(a, b, step["intent"], step.get("limit_mm", 0)))
        results.append(dict(**step, samples=samples))
    return dict(model_sha256=hashes, steps=results, scope="Discrete samples only")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec", type=Path)
    args = p.parse_args()
    try:
        print(
            json.dumps(
                run(json.loads(args.spec.read_text(encoding="utf8")), args.spec.parent),
                indent=2,
                allow_nan=False,
            )
        )
    except (
        ImportError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        OSError,
        ArithmeticError,
    ) as exc:
        p.error(str(exc))
