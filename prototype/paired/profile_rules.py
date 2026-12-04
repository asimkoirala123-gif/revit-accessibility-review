"""Pure, source-linked dimensional comparisons for the controlled entrance."""

from math import isfinite

NBC = "https://ebps.kathmandu.gov.np/UploadFiles/NBC206Amended.pdf"
ADA = "https://www.access-board.gov/ada/chapter/ch04/"
ADA_LEVEL = "https://www.access-board.gov/ada/chapter/ch03/#303-changes-in-level"
CHOICES = {"nepal": "Nepal · NBC 206:2024 Category 2 (draft)",
           "usa": "United States · 2010 ADA (new construction)",
           "compare": "Compare Nepal NBC and U.S. ADA"}
CHECKS = (
    ("ramp_running_slope_pct", "Ramp running slope", "ramp"),
    ("ramp_clear_width_mm", "Ramp clear deck width", "ramp"),
    ("top_landing_depth_mm", "Top landing depth", "landing"),
    ("main_door_clear_width_mm", "Main-door clear opening", "open_leaf"),
    ("threshold_height_mm", "Door threshold", "sill"),
)
MANUAL = (
    "Confirm governing code, building classification, accessible route and required entrances.",
    "Verify bottom landing, landing width and slopes, ramp cross slope, handrails and edge protection.",
    "Check door maneuvering space, hardware, opening force and clear height.",
    "Review surface slip resistance, route continuity, wayfinding and use with disabled people.",
)


def rules(profile, rise, square):
    if profile == "nepal":
        ratio = (8 if rise < 449.9 else 12 if rise > 450.1 else None) if rise is not None else None
        return [(100 / ratio if ratio else None, "§5.2 A", NBC), (1000, "§5.2 A", NBC),
                (1200, "§5.2 A", NBC), (900, "§5.2 B", NBC), (12, "§5.2 B", NBC)]
    if profile != "usa":
        raise ValueError("Unknown reference profile")
    return [(100 / 12, "§405.2", ADA), (915, "§405.5", ADA),
            (1525, "§405.7.3", ADA), (815, "§404.2.3", ADA),
            (6.4 if square else 13, "§404.2.5 + §303.2–303.3", ADA)]


def measure_profile(data, profile, square):
    rise, run = data["ramp_rise_mm"], data["ramp_run_mm"]
    measured = {row["check"]: row for row in data["findings"]}
    rows = []
    for (key, label, role), (limit, clause, source) in zip(CHECKS, rules(profile, rise, square)):
        raw = measured[key]
        value, unit = raw["measured"], raw["unit"]
        maximum = key in ("ramp_running_slope_pct", "threshold_height_mm")
        margin = None if value is None or limit is None else (limit - value if maximum else value - limit)
        state = "Unable to verify"
        if margin is not None and isfinite(margin):
            if margin >= raw["margin"]:
                state = "Pass"
            elif margin < -raw["margin"]:
                state = "Fail"
        # Non-square geometry above 6.4 mm needs a bevel measurement before passing.
        if key == "threshold_height_mm" and profile == "usa" and not square and (
                value is not None and value >= 6.4 - raw["margin"] and state == "Pass"):
            state = "Unable to verify"
        if state == "Pass":
            action = "No dimensional change for this check."
        elif state == "Unable to verify":
            action = "Verify the geometry or applicable rule before assigning a verdict."
        elif key == "ramp_running_slope_pct":
            target_run = rise * 100 / limit
            action = "At this rise, extend the horizontal run to at least {:,.0f} mm (+{:,.0f} mm).".format(
                target_run, target_run - run)
        elif key == "threshold_height_mm":
            action = "Lower the {}sill by at least {:g} mm to {:g} mm or install a flush transition.".format(
                "square-edged " if square else "", round(-margin, 2), limit)
        else:
            verb = {"ramp_clear_width_mm": "Widen the clear ramp deck", "top_landing_depth_mm": "Extend the top landing",
                    "main_door_clear_width_mm": "Widen the clear opening measured at 90°"}[key]
            action = "{} by at least {:g} mm to {:g} mm.".format(verb, round(-margin, 2), limit)
        rows.append({"check": key, "label": label, "role": role, "result": state, "measured": value,
                     "limit": limit, "unit": unit, "comparison": "max" if maximum else "min",
                     "element_ids": raw["element_ids"], "action": action, "clause": clause, "source": source})
    total = len(rows)
    passed = sum(row["result"] == "Pass" for row in rows)
    failed = sum(row["result"] == "Fail" for row in rows)
    return {"id": profile, "name": CHOICES[profile], "findings": rows, "passed": passed, "failed": failed,
            "unable": total - passed - failed, "total": total, "score_pct": round(100 * passed / total),
            "manual_review": MANUAL,
            "status": "Dimensional barriers found" if failed else
                      "No failures in measured dimensions" if passed == total else "Measurements incomplete"}
