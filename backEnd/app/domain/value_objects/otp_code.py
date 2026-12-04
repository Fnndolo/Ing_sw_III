"""4-digit cryptographic OTP value object for delivery verification."""

import re
import secrets
from dataclasses import dataclass

_OTP_PATTERN = re.compile(r"^\d{4}$")


@dataclass(frozen=True, slots=True)
class OTPCode:
    """Four-digit one-time verification code given by the end customer."""

    value: str

    def __post_init__(self) -> None:
        cleaned = self.value.strip()
        if not _OTP_PATTERN.match(cleaned):
            raise ValueError("OTPCode must be exactly 4 numeric digits.")
        object.__setattr__(self, "value", cleaned)

    @classmethod
    def generate(cls) -> "OTPCode":
        """Generate a cryptographically random 4-digit OTP."""
        return cls(f"{secrets.randbelow(10000):04d}")

    def matches(self, candidate: str) -> bool:
        """Compare candidate OTP using constant-time comparison."""
        return secrets.compare_digest(self.value, candidate.strip())

    def __str__(self) -> str:
        return self.value
