# language: es
Característica: Flujo integral de despacho, guía QR, entrega OTP y seguridad en DropFlow

  Escenario: Crear un pedido y generar su guía digital con código QR
    Dado que el comercio "tienda-bdd-01" tiene un token JWT con rol "ADMIN"
    Cuando registra un pedido para "Camila Rojas" en "Calle 14 # 50-20"
    Entonces el pedido se crea con estado "CREATED" y un código de rastreo único
    Y al solicitar su guía digital obtiene un código QR SVG válido

  Escenario: Certificar la entrega con código OTP válido y actualizar el tracking público
    Dado que el comercio "tienda-bdd-02" tiene un pedido en estado "IN_TRANSIT"
    Y el comercio emite un código OTP de verificación para ese pedido
    Cuando el repartidor certifica la entrega enviando el código OTP correcto
    Entonces el pedido cambia a estado "DELIVERED" con método de prueba "OTP"
    Y el cliente final consulta el tracking público y observa el estado "DELIVERED"

  Escenario: Rechazar la entrega cuando el código OTP es incorrecto
    Dado que el comercio "tienda-bdd-03" tiene un pedido en estado "IN_TRANSIT"
    Y el comercio emite un código OTP de verificación para ese pedido
    Cuando el repartidor intenta certificar la entrega con un OTP inválido
    Entonces la plataforma rechaza la operación con estado HTTP 400

  Escenario: Bloquear acceso administrativo a un usuario con rol repartidor
    Dado que el comercio "tienda-bdd-04" tiene un token JWT con rol "COURIER"
    Cuando el usuario consulta el resumen de facturación del comercio
    Entonces la plataforma rechaza la operación con estado HTTP 403
