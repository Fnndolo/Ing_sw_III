"""Tenant identifier value object enforcing multitenant invariants."""

import re
from dataclasses import dataclass

_TENANT_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{2,49}$")


@dataclass(frozen=True, slots=True)
class TenantId:
    """Validated identifier for an isolated PyME tenant."""

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().lower()
        if not _TENANT_PATTERN.match(normalized):
            raise ValueError(
                "TenantId must be 3-50 characters using lowercase letters, digits, '-' or '_'."
            )
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value
