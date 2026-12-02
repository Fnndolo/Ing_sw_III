"""Output port for QR code generation used in digital waybills."""

from typing import Protocol


class QRGeneratorPort(Protocol):
    """Generates machine-readable QR graphics from a payload URL."""

    def generate_svg(self, payload: str) -> str:
        """Return inline SVG XML for the given payload."""
        ...

    def generate_data_uri(self, payload: str) -> str:
        """Return an SVG data URI suitable for <img> tags."""
        ...
