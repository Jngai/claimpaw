"""Application-layer authorization. Prompts are not an access-control boundary."""

from __future__ import annotations


class AccessDeniedError(PermissionError):
    """Raised when a caller attempts to access another owner's record."""


def require_owner(resource_owner_id: str, requester_id: str, resource_label: str) -> None:
    if resource_owner_id != requester_id:
        raise AccessDeniedError(
            f"Access denied for {resource_label}. The requested record is not owned by the current user."
        )
