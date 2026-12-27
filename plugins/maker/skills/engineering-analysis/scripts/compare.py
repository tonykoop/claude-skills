"""Run controlled first-order comparison studies. SI internally. See references/studies.md."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys


def positive(obj, key):
    x = float(obj[key])
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"Expected positive finite {key}")
    return x


def study(data):
    if not data or set(data) - {"bar", "ring", "string"}:
        raise ValueError("Specify one or more of bar, ring and string")
    for family in ("bar", "ring", "string"):
        if family not in data:
            continue
        spec = data[family]
        if len(spec["options"]) < 2:
            raise ValueError(f"Need two {family} options")
        for i, opt in enumerate(spec["options"]):
            if not opt["basis"].strip():
                raise ValueError("Specify source or assumption")
            rho = positive(opt, "kg_m3")
            if family == "string":
                d = positive(spec, "diameter_mm")
                mu = rho * math.pi * (d / 2000)**2
                tension = (2 * positive(spec, "scale_mm") / 1000 * positive(spec, "hz"))**2 * mu
                if not i:
                    reference = tension
                values = dict(g_per_m=mu*1000, tension_N=tension,
                              equal_tension_diameter_mm=d * math.sqrt(reference/tension))
            else:
                e = positive(opt, "GPa") * 1e9
                if family == "bar":
                    b, h, length = (positive(spec, k) / 1000 for k in ("width_mm", "depth_mm", "length_mm"))
                    area = b*h
                    inertia = b*h**3/12
                else:
                    d = positive(spec, "rod_mm") / 1000
                    length = math.pi * positive(spec, "mean_diameter_mm") / 1000
                    area, inertia = math.pi*d**2/4, math.pi*d**4/64
                if not i:
                    reference = e/rho if family == "bar" else e
                values = dict(mass_g=1000*rho*area*length, EI_Nm2=e*inertia)
                if family == "bar":
                    values["relative_flexural_frequency"] = math.sqrt(e/rho/reference)
                else:
                    ratio = (reference/e)**0.25
                    values.update(equal_EI_rod_mm=d*1000*ratio,
                                  equal_EI_mass_g=values["mass_g"]*ratio**2)
            for name, value in values.items():
                yield family, opt["name"], name, f"{value:.7g}", opt["basis"]


def flute(records, speed):
    c = positive({"speed": speed}, "speed")
    for r in records:
        length = positive(r, "sounding_length_embouchure_to_foot_fired_in")
        end = positive(r, "end_correction_total_in")
        f = c/(2*(length+end)*0.0254)
        target = positive(r, "fundamental_hz")
        shift = 1200*math.log2((length+end)/(length+end+1/25.4))
        yield r["instrument_id"], target, round(f, 4), round(1200*math.log2(f/target), 3), round(shift, 3)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--study", type=Path)
    group.add_argument("--flute", type=Path)
    p.add_argument("--speed", type=float, default=344.2, help="Assumed m/s")
    args = p.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.study:
        results = list(study(json.loads(args.study.read_text(encoding="utf-8-sig"))))
        writer.writerow(["family", "option", "quantity", "value", "basis"])
    else:
        with args.flute.open(encoding="utf-8-sig", newline="") as f:
            results = list(flute(csv.DictReader(f), args.speed))
        writer.writerow(["instrument", "target_Hz", "calculated_Hz", "error_cents", "plus_1mm_cents"])
    writer.writerows(results)


if __name__ == "__main__":
    main()
