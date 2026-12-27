"""Screen named sets of placed parts, then measure candidates with the STEP kernel."""
import json
import math


def screen(rows, shapes, rules, measure, errors):
    results = []
    if not isinstance(rules, list) or not rules:
        raise ValueError("Supply a nonempty array of interface rules")
    for i, rule in enumerate(rules, 1):
        key = f"interface[{i}]"
        try:
            group, intent, margin = rule["group"], rule["intent"], rule["margin_mm"]
            if not isinstance(group, str) or not group or intent not in (
                    "clearance", "contact", "press", "stock", "display", "unknown"):
                raise ValueError("Specify an assembly group and interface intent")
            if type(margin) not in (float, int) or not math.isfinite(margin) or margin < 0:
                raise ValueError("Expected a nonnegative finite margin_mm")

            def select(names):
                if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
                    raise ValueError("Expected a list of product names")
                selected = [r for r in rows if group in r["path"][:-1] and r["product"] in names]
                missing = set(names) - {r["product"] for r in selected}
                if missing:
                    raise ValueError(f"Missing products in {group}: {sorted(missing)}")
                return selected

            left, right = select(rule["left"]), select(rule["right"])
            summary = dict(group=group, intent=intent, margin_mm=margin, rule=i,
                           left=len(left), right=len(right), excluded=0, candidates=0, measurements=[])
            results.append(summary)
            seen = set()
            for a in left:
                for b in right:
                    ids = (a["id"], b["id"])
                    if ids[0] == ids[1] or ids[::-1] in seen:
                        continue
                    seen.add(ids)
                    try:
                        x, y = a["bounds_mm"], b["bounds_mm"]
                        if not x or not y or not all(math.isfinite(v) for v in x + y):
                            raise ValueError("Unavailable bounds")
                        if any(max(x[j], y[j]) > min(x[j+3], y[j+3]) + margin for j in range(3)):
                            summary["excluded"] += 1
                            continue
                        summary["candidates"] += 1
                        if not all(r["valid"] and r["solids"] for r in (a, b)):
                            raise ValueError("Invalid or non-solid candidate")
                        result = dict(ids=list(ids), **measure(shapes[ids[0]], shapes[ids[1]]))
                        json.dumps(result, allow_nan=False)
                        summary["measurements"].append(result)
                    except Exception as exc:
                        errors[f"{key} {ids}"] = str(exc)
            if not summary["candidates"]:
                errors[key] = "No nearby pairs. Confirm selection, assembly state and margin."
        except Exception as exc:
            errors[key] = str(exc)
    return results
