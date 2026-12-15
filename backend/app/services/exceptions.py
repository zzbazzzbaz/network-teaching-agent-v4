class DomainError(Exception):
    pass


class BadRequestError(DomainError):
    pass


class UnauthorizedError(DomainError):
    pass


class ForbiddenError(DomainError):
    pass


class PasswordChangeRequiredError(DomainError):
    pass


class NotFoundError(DomainError):
    pass


class ConflictError(DomainError):
    pass


class UnprocessableError(DomainError):
    pass


class ExternalServiceError(DomainError):
    pass
