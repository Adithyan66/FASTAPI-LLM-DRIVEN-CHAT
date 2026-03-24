from models.schemas import ChatResponse, Session


def pending_response(message: str, session: Session, options: list[str] | None = None) -> ChatResponse:
    collected = {k: v for k, v in session.model_dump().items() if v is not None}
    return ChatResponse(
        status="pending",
        message=message,
        options=options,
        collected=collected if collected else None,
    )


def error_response(message: str) -> ChatResponse:
    return ChatResponse(status="error", message=message)


def conflict_response(message: str) -> ChatResponse:
    return ChatResponse(status="conflict", message=message)


def success_response(message: str = "User added successfully.") -> ChatResponse:
    return ChatResponse(status="complete", message=message)
