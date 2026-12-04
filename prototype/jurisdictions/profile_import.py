"""Data-only profile imports. Existing jurisdiction semantics remain explicit."""
import hashlib
import json
from copy import deepcopy


def load_review_profiles(bundled, directory):
    profiles = check_profiles(bundled)
    errors = []
    if not directory.is_dir():
        return profiles, errors
    for path in sorted(directory.glob("*.json")):
        try:
            with path.open("rb") as stream:
                raw = stream.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError("Profile imports may be up to 1 MiB.")
            data = json.loads(raw.decode("utf-8-sig"))
            if data.get("schema_version") != 1 or not isinstance(data.get("profiles"), list):
                raise ValueError("Expected schema_version 1 and a profiles list.")
            additions = {}
            for item in data["profiles"]:
                pid = item["id"]
                if pid in profiles or pid in additions:
                    raise ValueError("Duplicate profile ID: " + pid)
                if (not isinstance(pid, str) or not pid or len(pid) > 120 or
                        any(not (c.isalnum() or c in "-_") for c in pid)):
                    raise ValueError("Profile ID must use letters, digits, hyphens or underscores.")
                base = profiles.get(item.get("basis_profile_id"))
                if base is None or base.get("basis_profile_id"):
                    raise ValueError("Select one of the bundled profiles as the evaluator basis.")
                if item.get("status") != "Draft":
                    raise ValueError("Imported profiles must have Draft status.")
                for field in ("jurisdiction", "edition", "authority", "applicability"):
                    if not isinstance(item.get(field), str) or not item[field].strip():
                        raise ValueError("Missing profile metadata: " + field)
                candidate = deepcopy(item)
                for kind in ("door", "ramp"):
                    for field in ("source", "clause", "units", "evidence", "exceptions"):
                        if not isinstance(candidate[kind].get(field), str) or not candidate[kind][field].strip():
                            raise ValueError("Missing rule metadata: " + field)
                    if candidate[kind]["units"] != base[kind]["units"]:
                        raise ValueError("Imported rule units must match the evaluator basis.")
                validate_limits(candidate)
                candidate["import_source"] = {"file": path.name, "sha256": hashlib.sha256(raw).hexdigest()}
                additions[pid] = candidate
            profiles.update(additions)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
            errors.append("{}: {}".format(path.name, error))
    return profiles, errors
