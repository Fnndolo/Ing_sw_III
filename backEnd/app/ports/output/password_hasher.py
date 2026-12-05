"""Output port for one-way password hashing."""

from typing import Protocol


class PasswordHasherPort(Protocol):
    """Hashes passwords with a per-password salt and verifies them in constant time."""

    def hash(self, password: str) -> str:
        """Return a self-describing hash string (algorithm, parameters, salt, digest)."""
        ...

    def verify(self, password: str, hashed: str) -> bool:
        """Return True only if `password` produces `hashed`; never raises on bad input."""
        ...
