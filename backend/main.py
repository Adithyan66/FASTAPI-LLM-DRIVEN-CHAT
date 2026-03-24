from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from models.schemas import ChatRequest, ChatResponse, Session
from services.llm_service import extract_fields
from services.state_manager import (
    load_data,
    load_session,
    save_session,
    reset_session,
    add_user_to_data,
)
from services.validator import (
    HIERARCHY_FIELDS,
    validate_hierarchy_combination,
    check_conflict_with_session,
    get_context_aware_options,
    get_users_in_ward,
)
from services.response_builder import (
    pending_response,
    error_response,
    conflict_response,
    success_response,
)

app = FastAPI(title="LLM Chat Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_next_missing_field(session: Session) -> tuple[str | None, list[str] | None]:
    """Return the next missing field in hierarchy order with context-aware options.

    Suggestions are filtered using ALL existing session values (not just parent fields).
    Example: session = {country: india, district: alappuzha, ward: ward2}
    → state suggestions = ["kerala"] (not ["kerala", "tamilnadu"])
    """
    data = load_data()

    for field in HIERARCHY_FIELDS:
        if not getattr(session, field):
            options = get_context_aware_options(data, session, field)
            return field, options

    if not session.name:
        return "name", None

    return None, None


def handle_greeting() -> ChatResponse:
    return ChatResponse(
        status="pending",
        message="How can I help you?",
    )


def handle_add_user(extraction, session: Session, data: dict, raw_message: str = "") -> ChatResponse:
    # Collect new fields from extraction
    new_fields = {}
    for field in HIERARCHY_FIELDS + ["name"]:
        val = getattr(extraction, field)
        if val is not None:
            new_fields[field] = val

    # NAME HANDLING: If the system is waiting for a name and the LLM didn't
    # extract anything useful, treat the raw message as the name input.
    next_field, _ = get_next_missing_field(session)
    if next_field == "name" and "name" not in new_fields:
        # No hierarchy fields extracted either — standalone input = name
        has_hierarchy_input = any(f in new_fields for f in HIERARCHY_FIELDS)
        if not has_hierarchy_input and raw_message.strip():
            normalized_name = raw_message.strip().lower().replace(",", "")
            new_fields["name"] = normalized_name
            extraction.name = normalized_name

    # If no new fields provided, just ask for the next step
    if not new_fields:
        field, options = get_next_missing_field(session)
        if field == "name":
            return pending_response("Please provide the user's name.", session)
        if field:
            return pending_response(f"Please select a {field}.", session, options=options)
        # Session already complete — shouldn't happen, but handle gracefully
        return handle_complete_session(session, data)

    # Separate name from hierarchy fields — name is ALWAYS independent of hierarchy
    name_input = new_fields.pop("name", None)

    # ALWAYS store name immediately if provided — never discard due to hierarchy failure
    if name_input and not session.name:
        session.name = name_input

    # Validate and apply hierarchy fields independently
    hierarchy_errors = []
    if new_fields:
        # Check direct conflicts with locked session values
        for field in HIERARCHY_FIELDS:
            new_val = new_fields.get(field)
            session_val = getattr(session, field)
            if new_val and session_val and new_val != session_val:
                hierarchy_errors.append(
                    f"Conflict: '{field}' is already set to '{session_val}', "
                    f"but you provided '{new_val}'. Use 'change {field} to {new_val}' to update."
                )
                del new_fields[field]

        # Validate each new hierarchy field independently against current session
        # Accept valid fields, reject invalid ones
        accepted = {}
        for field in HIERARCHY_FIELDS:
            val = new_fields.get(field)
            if not val or getattr(session, field):
                continue
            # Build test: current session + already accepted fields + this candidate
            test = {}
            for f in HIERARCHY_FIELDS:
                test[f] = accepted.get(f) or getattr(session, f)
            test[field] = val
            test_provided = {k: v for k, v in test.items() if v is not None}
            valid, msg = validate_hierarchy_combination(data, test_provided)
            if valid:
                accepted[field] = val
            else:
                hierarchy_errors.append(f"Invalid {field} '{val}': {msg}")

        # Apply accepted hierarchy fields to session
        for field, val in accepted.items():
            setattr(session, field, val)

    save_session(session)

    # Build action feedback for what was just accepted
    action_parts = []
    if name_input and session.name == name_input:
        action_parts.append(f"Name set to '{name_input}'.")
    if new_fields:
        for field in HIERARCHY_FIELDS:
            val = new_fields.get(field)
            if val and getattr(session, field) == val:
                action_parts.append(f"{field.capitalize()} set to '{val}'.")
    action_msg = " ".join(action_parts)

    # If there were hierarchy errors, report them (but name + valid fields are already saved)
    if hierarchy_errors:
        error_msg = "; ".join(hierarchy_errors)
        if not error_msg.endswith("."):
            error_msg += "."
        next_f, options = get_next_missing_field(session)
        next_step = ""
        if next_f == "name":
            next_step = " Please provide the user's name."
        elif next_f:
            next_step = f" Please select a {next_f}."
        full_msg = f"{action_msg} {error_msg}{next_step}".strip() if action_msg else f"{error_msg}{next_step}".strip()
        collected = {k: v for k, v in session.model_dump().items() if v is not None}
        return ChatResponse(
            status="error",
            message=full_msg,
            options=options,
            collected=collected if collected else None,
        )

    # Check if session is complete
    if all(getattr(session, f) for f in HIERARCHY_FIELDS + ["name"]):
        return handle_complete_session(session, data)

    # DUAL MESSAGE: action feedback + next step instruction
    next_f, options = get_next_missing_field(session)
    if next_f == "name":
        next_step = "Please provide the user's name."
    elif next_f:
        next_step = f"Please select a {next_f}."
    else:
        next_step = ""

    message = f"{action_msg} {next_step}".strip() if action_msg else next_step
    return pending_response(message, session, options=options)


def handle_change_field(extraction, session: Session, data: dict) -> ChatResponse:
    field = extraction.change_field
    value = extraction.change_value

    if not field or not value:
        return error_response(
            "Please specify which field to change and the new value. "
            "Example: 'change ward to ward2'."
        )

    if field not in HIERARCHY_FIELDS + ["name"]:
        return error_response(
            f"'{field}' is not a valid field. "
            f"Valid fields: {', '.join(HIERARCHY_FIELDS + ['name'])}."
        )

    if field == "name":
        # Validate duplicate if ward is set
        if session.country and session.state and session.district and session.ward:
            users = get_users_in_ward(
                data, session.country, session.state, session.district, session.ward
            )
            if value in users:
                return error_response(f"User '{value}' already exists in '{session.ward}'.")
        session.name = value
        save_session(session)
        next_f, options = get_next_missing_field(session)
        if not next_f:
            return handle_complete_session(session, data)
        action_msg = f"Name changed to '{value}'."
        if next_f == "name":
            next_step = "Please provide the user's name."
        else:
            next_step = f"Please select a {next_f}."
        return pending_response(f"{action_msg} {next_step}", session, options=options)

    # For hierarchy fields, validate within current hierarchy
    field_index = HIERARCHY_FIELDS.index(field)

    # Build parent context from session
    parent_context = {}
    for i in range(field_index):
        parent_field = HIERARCHY_FIELDS[i]
        parent_val = getattr(session, parent_field)
        if not parent_val:
            return error_response(
                f"Cannot change '{field}' because '{parent_field}' is not set yet."
            )
        parent_context[parent_field] = parent_val

    parent_context[field] = value
    valid, msg = validate_hierarchy_combination(data, parent_context)
    if not valid:
        return error_response(f"Cannot change {field} to '{value}': {msg}")

    # Apply change and reset dependent hierarchy fields below (cascading reset)
    # Name is NEVER reset — it is independent of hierarchy
    setattr(session, field, value)
    had_dependents = False
    for i in range(field_index + 1, len(HIERARCHY_FIELDS)):
        if getattr(session, HIERARCHY_FIELDS[i]):
            had_dependents = True
        setattr(session, HIERARCHY_FIELDS[i], None)
    save_session(session)

    # DUAL MESSAGE: action feedback + next step
    action_msg = f"Changed '{field}' to '{value}'."
    if had_dependents:
        action_msg += " Dependent fields have been reset."

    next_f, options = get_next_missing_field(session)
    if not next_f:
        return handle_complete_session(session, data)
    if next_f == "name":
        next_step = "Please provide the user's name."
    else:
        next_step = f"Please select a {next_f}."
    return pending_response(f"{action_msg} {next_step}", session, options=options)


def handle_complete_session(session: Session, data: dict) -> ChatResponse:
    """Final validation and save when all fields are collected."""
    final = {f: getattr(session, f) for f in HIERARCHY_FIELDS}
    valid, msg = validate_hierarchy_combination(data, final)
    if not valid:
        return error_response(f"Final validation failed: {msg}")

    users = get_users_in_ward(
        data, session.country, session.state, session.district, session.ward
    )
    if session.name in users:
        session.name = None
        save_session(session)
        return error_response(
            f"User already exists in '{session.ward}'. Please provide a different name."
        )

    add_user_to_data(session)
    reset_session()
    return success_response()


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    data = load_data()
    session = load_session()

    # Extract fields using LLM
    extraction = extract_fields(request.message)

    # CASE 1: Greeting
    if extraction.intent == "greeting":
        return handle_greeting()

    # CASE 2: Change field
    if extraction.intent == "change_field":
        return handle_change_field(extraction, session, data)

    # CASE 3: Add user (explicit) or unknown (treat as flow continuation)
    # If intent is "unknown" but session has data, treat as continuation
    if extraction.intent == "unknown":
        extraction.intent = "add_user"

    return handle_add_user(extraction, session, data, raw_message=request.message)


@app.post("/reset")
async def reset():
    reset_session()
    return {"status": "ok", "message": "Session reset."}


@app.get("/session")
async def get_session():
    session = load_session()
    return session.model_dump()
