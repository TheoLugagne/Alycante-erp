"""Base exceptions for the Alycante framework."""


class AlycanteError(Exception):
    """Base exception for all Alycante errors."""


class ValidationError(AlycanteError):
    """Raised when field or record validation fails."""


class MissingError(AlycanteError):
    """Raised when a requested record does not exist."""


class AccessError(AlycanteError):
    """Raised when the current user lacks model or record permission."""
