"""Exceptions for Apa Canal 2000."""

class ApaCanalError(Exception):
    """Base exception."""

class LoginError(ApaCanalError):
    """Login failed."""

class SessionExpired(ApaCanalError):
    """Session expired."""

class ApiError(ApaCanalError):
    """Unexpected API error."""