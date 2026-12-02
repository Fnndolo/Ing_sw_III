"""Pure-Python QR code adapter built on segno."""

from io import BytesIO

import segno


class SegnoQRGenerator:
    """Generates scannable SVG QR codes for DropFlow waybills."""

    def generate_svg(self, payload: str) -> str:
        qr = segno.make(payload, error="m")
        buffer = BytesIO()
        qr.save(buffer, kind="svg", scale=4, border=2, xmldecl=False)
        return buffer.getvalue().decode("utf-8")

    def generate_data_uri(self, payload: str) -> str:
        qr = segno.make(payload, error="m")
        return str(qr.svg_data_uri(scale=4, border=2))
