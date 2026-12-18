from __future__ import annotations

from dataclasses import dataclass


class PermissionDeniedError(PermissionError):
    """Raised when an operation requests an undeclared or disabled mini app permission."""


@dataclass(frozen=True)
class MiniAppPermissions:
    local_read: bool = True
    network_access: bool = False

    def require_local_read(self) -> None:
        if not self.local_read:
            raise PermissionDeniedError("Permission 'local_read' is disabled.")

    def require_network_access(self) -> None:
        if not self.network_access:
            raise PermissionDeniedError("Permission 'network_access' is disabled for offline v1.")
