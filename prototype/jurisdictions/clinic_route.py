"""Evidence for the tagged, in-place medical-dental clinic development pair."""
CLINIC_ROUTE_ID = "UD.Clinic.MainRoute.v1"


def clinic_route_evidence(doc):
    parts = {}
    for element in DB.FilteredElementCollector(doc).OfClass(DB.DirectShape):
        if element.ApplicationId == CLINIC_ROUTE_ID:
            parts.setdefault(element.ApplicationDataId, []).append(element)
    if not parts:
        return []
    results = []
    for key, location, kind, roles, axis in (
        ("entry", "East public entrance", "door", ("entry/leaf", "entry/stop"), 1),
        ("ramp", "East public entrance approach", "ramp", ("ramp",), None),
        ("turn", "Central waiting turning pocket", "turning", ("turn/low", "turn/high"), 1),
        ("admin", "Patient administration doorway", "door", ("admin/leaf", "admin/stop"), 0),
        ("reception", "Reception consult doorway", "door", ("reception/leaf", "reception/stop"), 1),
    ):
        elements = [parts[role][0] for role in roles if len(parts.get(role, ())) == 1]
        bounds = [numeric_bounds(bounding_corners(element, DB.Transform.Identity)) for element in elements]
        row = {"key": "clinic/" + key, "location": location, "kind": kind,
               "element_ids": [str(e.Id) for e in elements], "unique_ids": [e.UniqueId for e in elements],
               "bounds_internal": numeric_bounds([p for e in elements for p in bounding_corners(e, DB.Transform.Identity)]),
               "source_model": doc.PathName, "link_instance_path": [], "plan_elevation_internal": 0.0,
               "context": {"required_access_scope": True, "circular_design_confirmed": True,
                           "opening_role": "main" if key == "entry" else "other",
                           "approach": "external_public" if key == "entry" else "straight",
                           "ordinary_projections": True, "building_condition": "new",
                           "rise_basis_confirmed": True, "table_1": True, "existing_space_constraint": False}}
        try:
            if len(elements) != len(roles) or any(b is None for b in bounds):
                raise ValueError("Restore the unique tagged physical components for this check.")
            if kind == "ramp":
                flights = straight_ramp_flights(elements[0], DB.Transform.Identity)
                if len(flights) != 1:
                    raise ValueError("Confirm exactly one ramp flight for this route.")
                row.update(flights[0])
            else:
                left, right = sorted(bounds, key=lambda b: b[0][axis])
                across = 1 - axis
                lo, hi = max(left[0][across], right[0][across]), min(left[1][across], right[1][across])
                gap = right[0][axis] - left[1][axis]
                if hi <= lo or gap <= 0:
                    raise ValueError("Confirm opposing faces and a positive clear gap in the designated location.")
                if kind == "turning":
                    row["diameter_mm"] = mm(min(gap, hi - lo))
                    row["turning_center_internal_xy"] = [(lo + hi) / 2, (right[0][axis] + left[1][axis]) / 2]
                else:
                    witness = [[(lo + hi) / 2, edge] for edge in (left[1][axis], right[0][axis])]
                    row["door_witness_internal_xy"] = witness if axis == 1 else [point[::-1] for point in witness]
                    row["width_mm"] = mm(gap)
                    row["context"]["opening_depth_mm"] = mm(hi - lo)
        except ValueError as error:
            row["evidence_issue"] = str(error)
        results.append(row)
    return results
