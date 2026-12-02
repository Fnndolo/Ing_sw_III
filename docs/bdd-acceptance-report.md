# Informe de Pruebas de Aceptación BDD (Gherkin) — DropFlow (Corte 2)

Documentación viva y trazabilidad de aceptación de negocio para **US-13 (`SCRUM-176`)**.

## Escenarios automatizados (`backEnd/tests/bdd/features/despacho_completo.feature`)

| # | Escenario Gherkin | Historia cubierta | Resultado esperado |
| :-: | :--- | :---: | :--- |
| 1 | Crear un pedido y generar su guía digital con código QR | `US-04`, `US-05` | HTTP `201`, código `DF-XXXXXXXX` y QR SVG válido |
| 2 | Certificar la entrega con OTP válido y actualizar tracking público | `US-08`, `US-11`, `US-14` | Estado `DELIVERED`, prueba `OTP` e invalidación de caché |
| 3 | Rechazar la entrega cuando el código OTP es incorrecto | `US-11` | HTTP `400 Bad Request` |
| 4 | Bloquear acceso administrativo a un usuario con rol repartidor | `US-12` | HTTP `403 Forbidden` |

## Comando de ejecución

```bash
cd backEnd
uv run pytest tests/bdd -v
```
