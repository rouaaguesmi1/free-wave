"""Domain errors and their HTTP mapping.

Engines raise these typed errors. The API layer turns them into a stable JSON shape:
``{"error": {"code": "...", "message": "..."}}``. Unexpected errors are logged with a
stack trace and returned as a generic 500, so internals never leak to the client.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("freewave")


class FreeWaveError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(FreeWaveError):
    status_code = 404
    code = "not_found"


class UnsupportedMediaError(FreeWaveError):
    status_code = 415
    code = "unsupported_media"


class PayloadTooLargeError(FreeWaveError):
    status_code = 413
    code = "payload_too_large"


class AnalysisRequiredError(FreeWaveError):
    status_code = 409
    code = "analysis_required"


class InsufficientStorageError(FreeWaveError):
    status_code = 507
    code = "insufficient_storage"


class EngineUnavailableError(FreeWaveError):
    status_code = 501
    code = "engine_unavailable"


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(FreeWaveError)
    async def _domain(_: Request, exc: FreeWaveError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}}
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": [str(p) for p in err.get("loc", [])], "message": err.get("msg", "")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "validation_error", "message": "Invalid request", "details": details}},
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500, content={"error": {"code": "internal_error", "message": "Internal server error"}}
        )
