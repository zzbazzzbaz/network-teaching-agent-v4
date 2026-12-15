from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.services.exceptions import (
    BadRequestError,
    ConflictError,
    DomainError,
    ExternalServiceError,
    ForbiddenError,
    NotFoundError,
    PasswordChangeRequiredError,
    UnauthorizedError,
    UnprocessableError,
)

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    BadRequestError: status.HTTP_400_BAD_REQUEST,
    UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
    PasswordChangeRequiredError: status.HTTP_403_FORBIDDEN,
    ForbiddenError: status.HTTP_403_FORBIDDEN,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    UnprocessableError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ExternalServiceError: status.HTTP_502_BAD_GATEWAY,
}


async def handle_domain_error(request: Request, exc: Exception) -> JSONResponse:
    code = next(
        (
            status_code
            for err_type, status_code in STATUS_BY_ERROR.items()
            if isinstance(exc, err_type)
        ),
        status.HTTP_400_BAD_REQUEST,
    )
    payload: dict[str, str] = {"detail": str(exc)}
    if isinstance(exc, PasswordChangeRequiredError):
        payload["code"] = "PASSWORD_CHANGE_REQUIRED"
    return JSONResponse(status_code=code, content=payload)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, handle_domain_error)
