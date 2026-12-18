from collections.abc import Iterable
from typing import Any, Literal

ErrorCode = Literal["forbidden", "not_found", "invalid_request", "needs_clarification"]


class ToolError(Exception):
    """A refusal we expect. main.py turns it into the agreed error format."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def error_body(code: ErrorCode, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}


def describe_validation(errors: Iterable[Any]) -> str:
    """Describe problems without repeating submitted values or unknown keys."""
    problems = []
    for error in errors:
        if error["type"] == "extra_forbidden":
            problems.append("Unexpected field.")
        else:
            problems.append(error["msg"])
    return "; ".join(problems)
