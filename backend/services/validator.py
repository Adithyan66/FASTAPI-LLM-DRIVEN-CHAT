from models.schemas import LLMExtraction, Session


HIERARCHY_FIELDS = ["country", "state", "district", "ward"]


def normalize(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip().lower().replace(",", "")


def get_countries(data: dict) -> list[str]:
    return [c["name"] for c in data["countries"]]


def get_states(data: dict, country: str) -> list[str]:
    for c in data["countries"]:
        if c["name"] == country:
            return [s["name"] for s in c["states"]]
    return []


def get_districts(data: dict, country: str, state: str) -> list[str]:
    for c in data["countries"]:
        if c["name"] == country:
            for s in c["states"]:
                if s["name"] == state:
                    return [d["name"] for d in s["districts"]]
    return []


def get_wards(data: dict, country: str, state: str, district: str) -> list[str]:
    for c in data["countries"]:
        if c["name"] == country:
            for s in c["states"]:
                if s["name"] == state:
                    for d in s["districts"]:
                        if d["name"] == district:
                            return [w["name"] for w in d["wards"]]
    return []


def get_users_in_ward(data: dict, country: str, state: str, district: str, ward: str) -> list[str]:
    for c in data["countries"]:
        if c["name"] == country:
            for s in c["states"]:
                if s["name"] == state:
                    for d in s["districts"]:
                        if d["name"] == district:
                            for w in d["wards"]:
                                if w["name"] == ward:
                                    return w["users"]
    return []


def find_ward_globally(data: dict, ward_name: str) -> list[dict]:
    """Search for a ward across all hierarchies. Returns list of full paths."""
    matches = []
    for c in data["countries"]:
        for s in c["states"]:
            for d in s["districts"]:
                for w in d["wards"]:
                    if w["name"] == ward_name:
                        matches.append({
                            "country": c["name"],
                            "state": s["name"],
                            "district": d["name"],
                            "ward": w["name"],
                        })
    return matches


def find_district_globally(data: dict, district_name: str) -> list[dict]:
    matches = []
    for c in data["countries"]:
        for s in c["states"]:
            for d in s["districts"]:
                if d["name"] == district_name:
                    matches.append({
                        "country": c["name"],
                        "state": s["name"],
                        "district": d["name"],
                    })
    return matches


def find_district_in_country(data: dict, country: str, district_name: str) -> list[dict]:
    """Find a district within a specific country (across all states)."""
    matches = []
    for c in data["countries"]:
        if c["name"] == country:
            for s in c["states"]:
                for d in s["districts"]:
                    if d["name"] == district_name:
                        matches.append({
                            "country": c["name"],
                            "state": s["name"],
                            "district": d["name"],
                        })
    return matches


def find_ward_in_country(data: dict, country: str, ward_name: str) -> list[dict]:
    """Find a ward within a specific country (across all states/districts)."""
    matches = []
    for c in data["countries"]:
        if c["name"] == country:
            for s in c["states"]:
                for d in s["districts"]:
                    for w in d["wards"]:
                        if w["name"] == ward_name:
                            matches.append({
                                "country": c["name"],
                                "state": s["name"],
                                "district": d["name"],
                                "ward": w["name"],
                            })
    return matches


def find_ward_in_district(data: dict, country: str, state: str, district: str, ward_name: str) -> bool:
    """Check if a ward exists in a specific district."""
    return ward_name in get_wards(data, country, state, district)


def validate_hierarchy_combination(data: dict, fields: dict) -> tuple[bool, str]:
    """Validate that the provided fields form a valid hierarchy path.
    Only validates the fields that are provided — does NOT require all levels.
    Checks that ALL provided fields can co-exist on at least one valid path.
    Returns (is_valid, error_message)."""
    country = fields.get("country")
    state = fields.get("state")
    district = fields.get("district")
    ward = fields.get("ward")

    # Validate country exists
    if country and country not in get_countries(data):
        return False, f"'{country}' is not a valid country."

    # Validate state
    if state:
        if country:
            if state not in get_states(data, country):
                return False, f"'{state}' is not a valid state in '{country}'."
        else:
            found = any(
                s["name"] == state
                for c in data["countries"]
                for s in c["states"]
            )
            if not found:
                return False, f"'{state}' is not a valid state."

    # Validate district
    if district:
        if country and state:
            if district not in get_districts(data, country, state):
                return False, f"'{district}' is not a valid district in '{state}', '{country}'."
        elif country and not state:
            matches = find_district_in_country(data, country, district)
            if not matches:
                return False, f"'{district}' does not belong to country '{country}'."
        else:
            matches = find_district_globally(data, district)
            if not matches:
                return False, f"'{district}' is not a valid district."

    # Validate ward
    if ward:
        if country and state and district:
            if ward not in get_wards(data, country, state, district):
                return False, f"'{ward}' is not a valid ward in '{district}'."
        elif country and not state and not district:
            matches = find_ward_in_country(data, country, ward)
            if not matches:
                return False, f"'{ward}' does not belong to country '{country}'."
        else:
            matches = find_ward_globally(data, ward)
            if not matches:
                return False, f"'{ward}' is not a valid ward."

    # CROSS-VALIDATION: ensure ALL provided fields co-exist on at least one valid path
    # Enumerate all full paths in data, then check if at least one path
    # matches ALL provided (non-None) fields
    provided = {k: v for k, v in fields.items() if v is not None and k in ("country", "state", "district", "ward")}
    if len(provided) >= 2:
        all_paths = _enumerate_all_paths(data)
        match_found = False
        for path in all_paths:
            if all(path.get(k) == v for k, v in provided.items()):
                match_found = True
                break
        if not match_found:
            vals = ", ".join(f"{k}='{v}'" for k, v in provided.items())
            return False, f"No valid hierarchy path contains all of: {vals}."

    return True, ""


def _enumerate_all_paths(data: dict) -> list[dict]:
    """Enumerate all full hierarchy paths from data.json."""
    paths = []
    for c in data["countries"]:
        for s in c["states"]:
            for d in s["districts"]:
                for w in d["wards"]:
                    paths.append({
                        "country": c["name"],
                        "state": s["name"],
                        "district": d["name"],
                        "ward": w["name"],
                    })
    return paths


def check_conflict_with_session(data: dict, session: Session, extraction: LLMExtraction) -> tuple[bool, str]:
    """Check if new extracted values conflict with locked session values.
    Validates BOTH directions — new values must be consistent with existing session.
    Returns (has_conflict, message)."""
    new_fields = {}
    for field in HIERARCHY_FIELDS + ["name"]:
        val = getattr(extraction, field)
        if val is not None:
            new_fields[field] = val

    if not new_fields:
        return False, ""

    # Check direct conflicts: session value != new value for same field
    for field in HIERARCHY_FIELDS:
        session_val = getattr(session, field)
        new_val = new_fields.get(field)
        if session_val and new_val and session_val != new_val:
            return True, (
                f"Conflict: '{field}' is already set to '{session_val}', "
                f"but you provided '{new_val}'. Use 'change {field} to {new_val}' to update."
            )

    # Build merged view for full hierarchy validation
    merged = {}
    for field in HIERARCHY_FIELDS:
        merged[field] = new_fields.get(field) or getattr(session, field)

    # Only validate non-None fields
    provided = {k: v for k, v in merged.items() if v is not None}
    if provided:
        valid, msg = validate_hierarchy_combination(data, provided)
        if not valid:
            return True, f"Invalid combination: {msg}"

    return False, ""


def validate_new_input(data: dict, session: Session, field: str, value: str) -> tuple[bool, str]:
    """Validate a single new field value against the current session state.
    Performs both downward validation (new value fits existing hierarchy)
    and upward validation (existing values remain valid with new value).
    Returns (is_valid, error_message)."""
    merged = {}
    for f in HIERARCHY_FIELDS:
        merged[f] = getattr(session, f)
    merged[field] = value

    provided = {k: v for k, v in merged.items() if v is not None}
    return validate_hierarchy_combination(data, provided)


def get_context_aware_options(data: dict, session: Session, target_field: str) -> list[str]:
    """Get options for a missing field, filtered by ALL existing session values.

    For each candidate option at the target level, checks whether ALL other
    already-set session fields remain valid when combined with that candidate.
    Only returns candidates that are consistent with the full session state.

    Example: session = {country: india, district: alappuzha, ward: ward2}
    target_field = "state" → returns ["kerala"] (not ["kerala", "tamilnadu"])
    because alappuzha only exists under kerala.
    """
    # Collect all known session values
    known = {}
    for f in HIERARCHY_FIELDS:
        val = getattr(session, f)
        if val:
            known[f] = val

    # Get base candidates — all possible values at target level
    candidates = _get_base_candidates(data, target_field, known)

    # Filter each candidate: it must be consistent with ALL known values
    filtered = []
    for candidate in candidates:
        test = dict(known)
        test[target_field] = candidate
        valid, _ = validate_hierarchy_combination(data, test)
        if valid:
            filtered.append(candidate)

    return filtered


def _get_base_candidates(data: dict, target_field: str, known: dict) -> list[str]:
    """Get the broadest possible candidate list for a target field."""
    if target_field == "country":
        return get_countries(data)

    if target_field == "state":
        country = known.get("country")
        if country:
            return get_states(data, country)
        # All states across all countries
        return [s["name"] for c in data["countries"] for s in c["states"]]

    if target_field == "district":
        country = known.get("country")
        state = known.get("state")
        if country and state:
            return get_districts(data, country, state)
        if country:
            return [
                d["name"]
                for c in data["countries"] if c["name"] == country
                for s in c["states"]
                for d in s["districts"]
            ]
        return [
            d["name"]
            for c in data["countries"]
            for s in c["states"]
            for d in s["districts"]
        ]

    if target_field == "ward":
        country = known.get("country")
        state = known.get("state")
        district = known.get("district")
        if country and state and district:
            return get_wards(data, country, state, district)
        if country:
            return [
                w["name"]
                for c in data["countries"] if c["name"] == country
                for s in c["states"]
                for d in s["districts"]
                for w in d["wards"]
            ]
        return [
            w["name"]
            for c in data["countries"]
            for s in c["states"]
            for d in s["districts"]
            for w in d["wards"]
        ]

    return []
