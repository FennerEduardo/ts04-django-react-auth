"""Shared by every aggregate of the service."""


class DomainValidationError(ValueError):
    """Raised when a command or aggregate violates a domain invariant."""


class UnknownCommandError(DomainValidationError):
    """A command the aggregate does not declare: 404 over HTTP."""
