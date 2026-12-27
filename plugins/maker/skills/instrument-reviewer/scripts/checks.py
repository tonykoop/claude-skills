"""Run a reviewer-authored JSON array of shop and acoustic checks. SI except *_mm."""

import argparse
import json
import math
from pathlib import Path


def number(x):
    if type(x) not in (float, int) or not math.isfinite(x):
        raise ValueError("Expected a finite number")
    return x


def positive(x):
    if number(x) <= 0:
        raise ValueError("Expected a positive value")
    return x


def nonnegative(x):
    if number(x) < 0:
        raise ValueError("Expected a nonnegative value")
    return x


def vector(v):
    if not isinstance(v, list) or len(v) != 3:
        raise ValueError("Expected three components")
    return list(map(number, v))


def margin(value, **extra):
    return dict(margin_mm=value, shortfall=value < 0, **extra)


def stock(available_mm, cuts_mm, kerf_mm, saw_cuts, waste_mm):
    if type(saw_cuts) is not int or saw_cuts < 0 or not cuts_mm:
        raise ValueError("Specify cuts and an integer saw count")
    used = (
        sum(map(positive, cuts_mm))
        + nonnegative(kerf_mm) * saw_cuts
        + nonnegative(waste_mm)
    )
    return margin(positive(available_mm) - used, required_mm=used)


def segment(sides, outer_radius_mm, inner_radius_mm, inner_flat_mm, outer_flat_mm):
    if (
        type(sides) is not int
        or sides < 3
        or positive(inner_radius_mm) >= positive(outer_radius_mm)
    ):
        raise ValueError("Invalid regular sector")
    inner = inner_radius_mm * math.cos(math.pi / sides) - nonnegative(inner_flat_mm)
    outer = positive(outer_flat_mm) - outer_radius_mm
    return margin(min(inner, outer), inner_corner_mm=inner, outer_center_mm=outer)


def bore(hole_mm, shaft_mm, offset_mm):
    return margin((positive(hole_mm) - positive(shaft_mm)) / 2 - nonnegative(offset_mm))


def travel(required_mm, available_mm):
    return margin(nonnegative(available_mm) - positive(required_mm))


def fastener(length_mm, stack_mm, engagement_mm, depth_mm=None):
    reach = positive(length_mm) - nonnegative(stack_mm)
    limits = [reach - positive(engagement_mm)]
    if depth_mm is not None:
        limits.append(positive(depth_mm) - reach)
    return margin(min(limits), reach_mm=reach)


def string(length_m, frequency_hz, kg_per_m):
    return dict(
        tension_N=positive(kg_per_m)
        * (2 * positive(length_m) * positive(frequency_hz)) ** 2
    )


def membrane(radius_m, tension_N_per_m, kg_per_m2):
    return dict(
        frequency_hz=2.4048255577
        / (2 * math.pi * positive(radius_m))
        * math.sqrt(positive(tension_N_per_m) / positive(kg_per_m2))
    )


def column(effective_length_m, speed_m_s, ends):
    factor = {"open-open": 2, "closed-open": 4}[ends]
    return dict(
        frequency_hz=positive(speed_m_s) / (factor * positive(effective_length_m))
    )


def beam(length_m, thickness_m, modulus_Pa, density_kg_m3, support):
    beta = {"cantilever": 1.87510407, "free-free": 4.73004074}[support]
    return dict(
        frequency_hz=beta**2
        * positive(thickness_m)
        / (2 * math.pi * positive(length_m) ** 2)
        * math.sqrt(positive(modulus_Pa) / (12 * positive(density_kg_m3)))
    )


def loads(forces, origin_mm):
    origin = vector(origin_mm)
    total, moment, flags = [0.0] * 3, [0.0] * 3, []
    if not forces:
        raise ValueError("No forces")
    for i, item in enumerate(forces):
        if not isinstance(item, dict) or set(item) - {
            "N",
            "at_mm",
            "gap_mm",
            "expected",
        }:
            raise ValueError("Invalid force fields")
        f = vector(item["N"])
        r = [a - b for a, b in zip(vector(item["at_mm"]), origin)]
        for j in range(3):
            a, b = (j + 1) % 3, (j + 2) % 3
            total[j] += f[j]
            moment[j] += (r[a] * f[b] - r[b] * f[a]) / 1000
        if nonnegative(item.get("gap_mm", 0)) > 0 and math.hypot(*f):
            flags.append([i, "loaded across open gap"])
        if (
            "expected" in item
            and sum(x * y for x, y in zip(vector(item["expected"]), f)) <= 0
        ):
            flags.append([i, "no positive force along expected direction"])
    return dict(resultant_N=total, moment_Nm=moment, flags=flags)


CHECKS = {
    fn.__name__: fn
    for fn in (
        stock,
        segment,
        bore,
        travel,
        fastener,
        string,
        membrane,
        column,
        beam,
        loads,
    )
}


def run(spec):
    if not isinstance(spec, list) or not spec:
        raise ValueError("Expected a nonempty check list")
    results = {}
    for row in spec:
        key = row["id"]
        if not isinstance(key, str) or not key.strip() or key in results:
            raise ValueError("Missing or duplicate check ID")
        results[key] = CHECKS[row["kind"]](**row["inputs"])
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec", type=Path)
    args = p.parse_args()
    try:
        print(
            json.dumps(
                run(json.loads(args.spec.read_text(encoding="utf-8-sig"))),
                indent=2,
                allow_nan=False,
            )
        )
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
