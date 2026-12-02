"""Public tracking code value object for DropFlow shipments."""

import re
import secrets
from dataclasses import dataclass

_TRACKING_PATTERN = re.compile(r"^DF-[A-Z0-9]{8}$")
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


@dataclass(frozen=True, slots=True)
class TrackingCode:
    """Non-sequential public tracking code used in QR waybills and public lookup."""

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().upper()
        if not _TRACKING_PATTERN.match(normalized):
            raise ValueError("TrackingCode must follow the format DF-XXXXXXXX.")
        object.__setattr__(self, "value", normalized)

    @classmethod
    def generate(cls) -> "TrackingCode":
        """Generate a cryptographically random non-sequential tracking code."""
        suffix = "".join(secrets.choice(_ALPHABET) for _ in range(8))
        return cls(f"DF-{suffix}")

    def __str__(self) -> str:
        return self.value
