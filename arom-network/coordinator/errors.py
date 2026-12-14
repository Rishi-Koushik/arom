"""Error format (CONTRACT §4): {"error": {"code": "UPPER_SNAKE", "message": "..."}}."""
from __future__ import annotations

from fastapi.responses import JSONResponse


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra


def error_body(code: str, message: str, **extra) -> dict:
    body = {"error": {"code": code, "message": message}}
    body.update(extra)
    return body


def error_response(status: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse(error_body(code, message, **extra), status_code=status)


_STATUS_CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 404: "NOT_FOUND", 405: "BAD_REQUEST",
                 409: "EXISTS", 413: "TOO_LARGE", 501: "NOT_IMPLEMENTED"}


def code_for_status(status: int) -> str:
    return _STATUS_CODES.get(status, "INTERNAL" if status >= 500 else "BAD_REQUEST")
