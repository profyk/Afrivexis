"""One error shape for the whole API: {"error": {"code", "message", "fields", "request_id"}}."""
from __future__ import annotations


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: dict[str, str] | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.fields = status, code, message, fields


def not_found(what: str = "This record") -> ApiError:
    # Also used when a record exists but belongs to someone else, so its existence is not revealed.
    return ApiError(404, "not_found", f"{what} was not found.")


def forbidden(message: str = "Your role does not allow this.") -> ApiError:
    return ApiError(403, "not_allowed", message)


def conflict(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


def invalid(field: str, message: str) -> ApiError:
    return ApiError(422, "invalid", message, {field: message})
