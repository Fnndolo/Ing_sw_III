"""E-mail address value object used as the global login identifier."""

import re
from dataclasses import dataclass

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True, slots=True)
class EmailAddress:
    """Normalized (trimmed, lowercase) and syntactically valid e-mail address."""

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().lower()
        if len(normalized) > 150 or not _EMAIL_PATTERN.match(normalized):
            raise ValueError("Email must be a valid address of at most 150 characters.")
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value
