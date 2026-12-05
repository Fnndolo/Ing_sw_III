"""Single mapping from domain errors to HTTP responses for every router."""

import re
from collections.abc import Callable

from fastapi import HTTPException, status

from app.application.use_cases.auth import (
    EMAIL_TAKEN,
    INACTIVE_ACCOUNT,
    INVALID_CREDENTIALS,
    TENANT_TAKEN,
)
from app.domain.exceptions import (
    CourierUnavailableError,
    DomainError,
    EmailAlreadyRegisteredError,
    InactiveAccountError,
    InvalidCourierError,
    InvalidCredentialsError,
    InvalidDeliveryProofError,
    InvalidStateTransitionError,
    InvalidTokenError,
    OrderNotFoundError,
    PermissionDeniedError,
    SelfDeactivationError,
    TenantAccessDeniedError,
    TenantAlreadyExistsError,
    UnknownTenantError,
    UserNotFoundError,
)

_STATUS_BY_ERROR: tuple[tuple[type[Exception], int], ...] = (
    (OrderNotFoundError, status.HTTP_404_NOT_FOUND),
    (UserNotFoundError, status.HTTP_404_NOT_FOUND),
    (InvalidStateTransitionError, status.HTTP_409_CONFLICT),
    (CourierUnavailableError, status.HTTP_409_CONFLICT),
    (SelfDeactivationError, status.HTTP_409_CONFLICT),
    (EmailAlreadyRegisteredError, status.HTTP_409_CONFLICT),
    (TenantAlreadyExistsError, status.HTTP_409_CONFLICT),
    (InvalidDeliveryProofError, status.HTTP_400_BAD_REQUEST),  # includes OTPExpiredError
    (InvalidCredentialsError, status.HTTP_401_UNAUTHORIZED),
    (InvalidTokenError, status.HTTP_401_UNAUTHORIZED),
    (InactiveAccountError, status.HTTP_403_FORBIDDEN),
    (PermissionDeniedError, status.HTTP_403_FORBIDDEN),
    (TenantAccessDeniedError, status.HTTP_403_FORBIDDEN),
    (UnknownTenantError, status.HTTP_403_FORBIDDEN),
    (InvalidCourierError, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (ValueError, status.HTTP_422_UNPROCESSABLE_CONTENT),
)

# Messages shown to end users regardless of which layer raised the error.
_FIXED_DETAIL: dict[type[Exception], str] = {
    EmailAlreadyRegisteredError: EMAIL_TAKEN,
    TenantAlreadyExistsError: TENANT_TAKEN,
    InvalidCredentialsError: INVALID_CREDENTIALS,
    InactiveAccountError: INACTIVE_ACCOUNT,
}

HANDLED_ERRORS = (DomainError, ValueError)

_STATUS_ES = {
    "CREATED": "creado",
    "IN_TRANSIT": "en camino",
    "DELIVERED": "entregado",
    "CANCELLED": "cancelado",
}


def _status_es(match: re.Match[str], group: int) -> str:
    return _STATUS_ES.get(match.group(group), match.group(group))


# The domain keeps its own (English) invariant messages; this adapter is where they become
# the Spanish text shown to merchants, couriers and customers. Unlisted messages pass through.
_SPANISH_DETAIL: tuple[tuple[re.Pattern[str], Callable[[re.Match[str]], str]], ...] = (
    (
        re.compile(r"Invalid delivery OTP code\."),
        lambda _m: "El código OTP no es correcto. Verifícalo con el destinatario.",
    ),
    (
        re.compile(r"Delivery OTP has expired\."),
        lambda _m: "El código OTP venció. Pide al comercio que genere uno nuevo.",
    ),
    (
        re.compile(r"No active delivery OTP has been issued for this order\."),
        lambda _m: "Este pedido no tiene un código OTP activo. Pide al comercio que lo genere.",
    ),
    (
        re.compile(r"Digital signature payload is empty or too short to be valid\."),
        lambda _m: "La firma está vacía o es muy corta. Pide al destinatario que firme de nuevo.",
    ),
    (
        re.compile(r"Delivery requires either 'signature_data' or 'otp_code'\."),
        lambda _m: "Para certificar la entrega se necesita la firma o el código OTP.",
    ),
    (
        re.compile(r"Order '.*' not found for tenant '.*'\."),
        lambda _m: "El pedido no existe o no está disponible para tu cuenta.",
    ),
    (
        re.compile(r"Tracking code '.*' not found\."),
        lambda _m: "No encontramos un envío con esa guía.",
    ),
    (
        re.compile(r"Cannot transition order from (\w+) to (\w+)\."),
        lambda m: f"El pedido está {_status_es(m, 1)} y no puede pasar a {_status_es(m, 2)}.",
    ),
    (
        re.compile(r"Cannot assign a courier to an order in (\w+) state\."),
        lambda m: f"No se puede asignar repartidor a un pedido {_status_es(m, 1)}.",
    ),
    (
        re.compile(r"Cannot issue OTP for order in (\w+) state\."),
        lambda m: f"Solo se genera código OTP para pedidos abiertos; este está {_status_es(m, 1)}.",
    ),
    (
        re.compile(r"Invalid or tampered authentication token\."),
        lambda _m: "Tu sesión no es válida. Inicia sesión de nuevo.",
    ),
    (
        re.compile(r"Recipient full_name must have at least 2 characters\."),
        lambda _m: "El nombre del destinatario debe tener al menos 2 caracteres.",
    ),
    (
        re.compile(r"Recipient phone must have at least 7 characters\."),
        lambda _m: "El teléfono del destinatario debe tener al menos 7 dígitos.",
    ),
    (
        re.compile(r"Address street must have at least 5 characters\."),
        lambda _m: "La dirección debe tener al menos 5 caracteres.",
    ),
    (
        re.compile(r"Address city must have at least 2 characters\."),
        lambda _m: "La ciudad debe tener al menos 2 caracteres.",
    ),
    (
        re.compile(r"package_description must have at least 3 characters\."),
        lambda _m: "La descripción del paquete debe tener al menos 3 caracteres.",
    ),
    (
        re.compile(r"weight_kg must be between 0 and 100 kg\."),
        lambda _m: "El peso debe estar entre 0 y 100 kg.",
    ),
    (
        re.compile(r"OTPCode must be exactly 4 numeric digits\."),
        lambda _m: "El código OTP debe tener exactamente 4 dígitos.",
    ),
    (
        re.compile(r"TrackingCode must follow the format DF-XXXXXXXX\."),
        lambda _m: "La guía debe tener el formato DF-XXXXXXXX.",
    ),
)


def user_facing_detail(message: str) -> str:
    """Spanish wording for a known domain message; any other message is returned unchanged."""
    for pattern, render in _SPANISH_DETAIL:
        match = pattern.fullmatch(message)
        if match:
            return render(match)
    return message


def to_http_error(exc: Exception) -> HTTPException:
    """Translate a domain/validation error into the HTTPException the API returns."""
    for error_type, status_code in _STATUS_BY_ERROR:
        if isinstance(exc, error_type):
            return HTTPException(
                status_code=status_code,
                detail=_FIXED_DETAIL.get(error_type, user_facing_detail(str(exc))),
            )
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail=user_facing_detail(str(exc))
    )
