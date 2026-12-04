"""Pure jurisdiction predicates. Geometry evidence is supplied in mm."""
import math

REVIEW_STATES = ("Pass", "Fail", "Unable to verify", "Not applicable")


def check_profiles(data):
    if data["schema_version"] != 1:
        raise ValueError("Unsupported accessibility profile schema")
    profiles = {p["id"]: p for p in data["profiles"]}
    ids = {"kmc-nbc206-2024-cat2-r1", "us-doj-ada-2010-r1", "eng-adm-v2-2024-r1"}
    if set(profiles) != ids or len(profiles) != len(data["profiles"]):
        raise ValueError("Expected three distinct profiles")
    statuses = dict(zip(("kmc-nbc206-2024-cat2-r1", "us-doj-ada-2010-r1", "eng-adm-v2-2024-r1"),
                        ("Draft", "Federal reference", "Statutory guidance")))
    for profile_id, p in profiles.items():
        if p.get("status") != statuses[profile_id]:
            raise ValueError("Invalid profile status: " + profile_id)
        validate_limits(p)
        for check in ("door", "ramp"):
            for field in ("source", "clause", "units", "evidence", "exceptions"):
                if not isinstance(p[check].get(field), str) or not p[check][field]:
                    raise ValueError("Missing profile metadata: " + field)
    return profiles


def validate_limits(profile):
    door, ramp = profile["door"]["limits"], profile["ramp"]
    pid = profile.get("basis_profile_id", profile["id"])

    def positive(values, length):
        return (isinstance(values, (list, tuple)) and len(values) == length and
                all(optional_number(v) and v > 0 for v in values))

    def pairs(rows, length):
        return isinstance(rows, list) and len(rows) == length and all(positive(row, 2) for row in rows)

    if pid.startswith("kmc-"):
        valid = (set(door) == {"main", "other"} and positive(tuple(door.values()), 2) and
                 positive([ramp["rise_break"]], 1) and positive(ramp["ratios"], 2))
    elif pid.startswith("us-"):
        valid = (set(door) == {"typical", "deep", "depth_break"} and positive(tuple(door.values()), 3)
                 and positive([ramp["ratio"]], 1) and pairs(ramp["existing_bands"], 2)
                 and ramp["ratio"] > ramp["existing_bands"][0][0] > ramp["existing_bands"][1][0])
    else:
        points, rises = ramp["gradient_points"], ramp["tabulated_rises"]
        valid = (set(door) == {"straight", "turn_1500", "turn_1200", "external_public"}
                 and all(positive(row, 2) for row in door.values()) and pairs(points, 3) and pairs(rises, 3)
                 and all(a[0] < b[0] and a[1] < b[1] for a, b in zip(points, points[1:]))
                 and [row[0] for row in points] == [row[0] for row in rises]
                 and positive([ramp["max_flight_rise"]], 1))
    if not valid:
        raise ValueError("Invalid limit data: " + pid)


def optional_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def comparison(measured, limit, error, minimum):
    gap = measured - limit if minimum else limit - measured
    if error == 0 and math.isclose(measured, limit, rel_tol=0, abs_tol=1e-10):
        return "Pass"
    if gap >= error:
        return "Pass"
    if gap < -error:
        return "Fail"
    return "Unable to verify"


def door_minimum(profile, context, settings, uncertainty):
    limits = profile["door"]["limits"]
    if profile.get("basis_profile_id", profile["id"]).startswith("kmc-"):
        return limits.get(context.get("opening_role"))
    if profile.get("basis_profile_id", profile["id"]).startswith("us-"):
        depth = context.get("opening_depth_mm")
        if context.get("ordinary_projections") is not True or not optional_number(depth) or depth <= 0:
            return None
        boundary = limits["depth_break"] * 25.4
        if uncertainty and abs(depth - boundary) <= uncertainty:
            return None
        return limits["deep" if depth > boundary else "typical"] * 25.4
    row = limits.get(context.get("approach"))
    condition = context.get("building_condition")
    if condition not in ("new", "existing") or settings["work_type"] == "new" and condition != "new":
        return None
    return row[condition == "existing"] if row else None


def england_ratio(points, going):
    for (left, steep), (right, shallow) in zip(points, points[1:]):
        if going <= right:
            return steep + max(0, going - left) * (shallow - steep) / (right - left)
    return points[-1][1]


def ramp_limit(profile, context, settings, rise, run, uncertainty):
    rule = profile["ramp"]
    if profile.get("basis_profile_id", profile["id"]).startswith("kmc-"):
        if context.get("rise_basis_confirmed") is not True:
            return None, None
        boundary = rule["rise_break"]
        if uncertainty and abs(rise - boundary) <= uncertainty:
            return None, None
        return 100 / rule["ratios"][rise > boundary], None
    if profile.get("basis_profile_id", profile["id"]).startswith("us-"):
        ratio = rule["ratio"]
        if (rise + uncertainty) / (run - uncertainty) <= 1 / ratio or settings["work_type"] == "new":
            return 100 / ratio, None
        constraint = context.get("existing_space_constraint")
        if constraint is None:
            return None, None
        if constraint is True:
            if (rise - uncertainty) / (run + uncertainty) <= 1 / ratio < (rise + uncertainty) / (run - uncertainty):
                return None, None
            first, second = rule["existing_bands"]
            ratio, inches = first if rise / run <= 1 / first[0] else second
            boundary = 1 / first[0]
            if uncertainty and (rise - uncertainty) / (run + uncertainty) <= boundary < (rise + uncertainty) / (run - uncertainty):
                return None, None
            return 100 / ratio, (rise, inches * 25.4, uncertainty, "rise (mm)")
        return 100 / ratio, None
    points = rule["gradient_points"]
    if context.get("table_1") is not True:
        return None, None
    max_going = points[-1][0]
    if run + uncertainty > max_going:
        return None, (run, max_going, uncertainty, "going (mm)")
    tabulated_rise = next((limit for going, limit in rule["tabulated_rises"] if run == going), None)
    if uncertainty and any(abs(run - going) <= uncertainty and rise + uncertainty > limit
                           for going, limit in rule["tabulated_rises"] if limit < rule["max_flight_rise"]):
        return None, None
    return 100 / england_ratio(points, run), (rise, tabulated_rise or rule["max_flight_rise"], uncertainty, "rise (mm)")


def evaluate_component(profile, settings, component):
    kind = component["kind"]
    if kind == "turning":
        basis = profile.get("basis_profile_id", profile["id"])
        ada = basis == "us-doj-ada-2010-r1"
        supported = ada and profile["status"] != "Draft"
        limit = 60 * 25.4 if supported else None
        value = component.get("diameter_mm")
        context = component.get("context", {})
        uncertainty = component.get("uncertainty_mm", 0.1)
        state = "Unable to verify"
        action = "Confirm an applicable circular turning-space rule and the available clear envelope."
        if context.get("required_access_scope") is False:
            state, action = "Not applicable", "Excluded by the documented project scope."
        elif (supported and context.get("required_access_scope") is True
              and settings.get("work_type") in {"new", "alteration"}
              and settings.get("building_use") in {"health_post", "non_domestic", "dwelling"}
              and optional_number(value) and value >= 0 and optional_number(uncertainty) and uncertainty >= 0):
            state = comparison(value, limit, uncertainty, True)
            if state == "Fail" and context.get("circular_design_confirmed") is not True:
                state, action = "Unable to verify", "Check whether an allowed T-shaped turning space is provided."
            elif state == "Fail":
                action = "Widen the clear pocket to fit the required circular footprint."
            elif state == "Pass":
                action = "The designated circular footprint fits the measured envelope."
        return {**component, "result": state, "measured": value, "limit": limit, "unit": "mm",
                "clause": "304.3.1" if ada else "", "source": profile["door"]["source"] if ada else "",
                "profile_id": profile["id"], "profile_status": profile["status"], "action": action}
    rule = profile[kind]
    context = component.get("context", {})
    result = {**component, "result": "Unable to verify", "measured": component.get("width_mm"),
              "limit": None, "unit": "mm" if kind == "door" else "%", "clause": rule["clause"],
              "source": rule["source"], "profile_id": profile["id"], "profile_status": profile["status"],
              "action": "Confirm project and component applicability."}
    rise, run = component.get("rise_mm"), component.get("run_mm")
    if kind == "ramp" and optional_number(rise) and optional_number(run) and run > 0 and rise >= 0:
        result["measured"] = 100 * rise / run
    if component.get("candidate_inventory_issue"):
        return dict(result, action=component.get("evidence_issue", "Resolve the model inventory issue."))
    if context.get("required_access_scope") is False:
        return dict(result, result="Not applicable", action="Excluded by the documented project scope.")
    if profile.get("basis_profile_id", profile["id"]).startswith("eng-") and settings.get("building_use") == "dwelling":
        return dict(result, result="Not applicable", action="Volume 2 covers non-domestic projects.")
    if (context.get("required_access_scope") is not True or
            settings.get("building_use") not in {"health_post", "non_domestic", "dwelling"} or
            settings.get("work_type") not in {"new", "alteration"}):
        return result
    if profile.get("basis_profile_id", profile["id"]) == "kmc-nbc206-2024-cat2-r1" and settings["building_use"] != "health_post":
        return dict(result, action="Confirm Kathmandu Category 2 applicability for this use.")
    if not optional_number(result["measured"]):
        return dict(result, action=component.get("evidence_issue") or ("Provide " + rule["evidence"]))
    uncertainty = component.get("uncertainty_mm", 0.1)
    if not optional_number(uncertainty) or uncertainty < 0:
        return dict(result, action="Supply a finite nonnegative measurement uncertainty.")
    result["uncertainty_mm"] = uncertainty
    additional = None
    if kind == "door":
        limit = door_minimum(profile, context, settings, uncertainty)
        error = uncertainty
    else:
        if run <= uncertainty:
            return dict(result, action="Resolve horizontal going within the measurement uncertainty.")
        limit, additional = ramp_limit(profile, context, settings, rise, run, uncertainty)
        error = 100 * (rise + uncertainty) / (run - uncertainty) - result["measured"]
    result.update(limit=limit, measured_uncertainty=error)
    state = comparison(result["measured"], limit, error, kind == "door") if limit is not None else "Unable to verify"
    if kind == "ramp" and limit is not None and profile.get("basis_profile_id", profile["id"]).startswith("eng-"):
        points = rule["gradient_points"]
        upper = 100 * (rise + uncertainty) / (run - uncertainty)
        lower = 100 * max(0, rise - uncertainty) / (run + uncertainty)
        stringent = 100 / england_ratio(points, run + uncertainty)
        permissive = 100 / england_ratio(points, run - uncertainty)
        if upper <= stringent + 1e-10:
            state = "Pass"
        elif lower > permissive + 1e-10:
            state = "Fail"
        else:
            state = "Unable to verify"
    correction = None
    if additional:
        value, threshold, tolerance, label = additional
        secondary = comparison(value, threshold, tolerance, False)
        result["additional_limit"] = {"measurement": label, "measured": value, "limit": threshold, "result": secondary}
        if secondary == "Fail":
            state = secondary
            correction = "Reduce " + label + " to {:.1f} or divide the flight and recheck.".format(threshold)
        elif secondary == "Unable to verify" and state == "Pass":
            state = secondary
    if state == "Fail" and correction is None:
        if kind == "door":
            correction = "Increase the effective clear opening by at least {:.1f} mm.".format(limit - result["measured"] + uncertainty)
        else:
            correction = "Flatten the run to {:.2f}% or less and reassess any going-dependent limits.".format(limit)
    if state == "Unable to verify":
        correction = "Confirm the applicable clause branch or refine the measurement near the limit."
    if profile["status"] == "Draft":
        return dict(result, draft_comparison=state,
                    action="Draft comparison only. Confirm the governing interpretation. " + (correction or ""))
    return dict(result, result=state, action=correction or ("Running slope check met. Review other ramp requirements separately."
                                             if kind == "ramp" else "Measured clear opening check met."))


def component_score(rows):
    counts = {state: sum(row["result"] == state for row in rows) for state in REVIEW_STATES}
    determinate = counts["Pass"] + counts["Fail"]
    applicable = determinate + counts["Unable to verify"]
    return dict(counts, total=len(rows),
                score_pct=round(100 * counts["Pass"] / determinate, 1) if determinate else None,
                coverage_pct=round(100 * determinate / applicable, 1) if applicable else None)
