"""Stable domain exceptions."""
class DomainError(ValueError):
    code = "DOMAIN_ERROR"

class ValidationError(DomainError):
    code = "VALIDATION_ERROR"

class EntityNotFoundError(DomainError):
    code = "ENTITY_NOT_FOUND"

class LockedTrackError(DomainError):
    code = "TRACK_LOCKED"

class UnsupportedOperationError(DomainError):
    code = "UNSUPPORTED_OPERATION"
