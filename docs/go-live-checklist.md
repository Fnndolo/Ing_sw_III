# Checklist de Go-Live y Guión de Sustentación — DropFlow (Corte 3 · 40%)

Lista de verificación previa a producción y guión de demostración en vivo para **US-15 (`SCRUM-186`)**.

## 1. Checklist de Hardening y Producción

- [ ] Variables secretas (`JWT_SECRET_KEY`, `ORACLE_PWD`, `GRAFANA_ADMIN_PASSWORD`) definidas fuera del repositorio en `.env` productivo.
- [ ] Puertos de `oracle-xe` (`1521`) y `redis` (`6379`) aislados en red interna Docker (`internal: true` en `docker-compose.prod.yml`).
- [ ] Certificados SSL/TLS montados en `infra/nginx/certs/` con redirección HTTP -> HTTPS y cabeceras HSTS/CSP activas.
- [ ] Migraciones `001_create_multitenant_schema.sql`, `002_performance_indexes.sql` y `003_delivery_proofs.sql` aplicadas en `XEPDB1`.
- [ ] Script `baseDatos/scripts/backup_oracle.sh` programado en `cron` diario.
- [ ] Pipeline CI de GitHub Actions en verde (Ruff, Pytest + BDD >= 80%, ESLint, TypeScript, Vite build, Bandit SAST).
- [ ] Prometheus raspando `/metrics` y dashboard Grafana (`DropFlow — API RED Metrics & Health`) operativo.

## 2. Guión de Demostración en Vivo (Sustentación 40%)

1. **Arquitectura & Calidad:** Mostrar frontera hexagonal protegida por `test_architecture.py`, suite unitaria + BDD Gherkin y pipeline CI en GitHub.
2. **Flujo Comercio (PyME):** Crear un pedido en el Dashboard (`X-Tenant-ID: tienda-cali-01`), generar la guía digital con código QR imprimible y marcar estado `IN_TRANSIT`.
3. **Aislamiento Multitenant & Seguridad:** Cambiar a `tienda-otra` (o enviar JWT con rol `COURIER` a `/api/v1/admin/billing-summary`) demostrando respuestas `404` / `403` y rechazo `401` ante token adulterado.
4. **Rastreo Público + Redis Cache-Aside:** Consultar `/track/DF-XXXXXXXX` dos veces demostrando `X-Cache: MISS` seguido de `X-Cache: HIT`.
5. **App Repartidor (PWA) + OTP/Firma:** Generar OTP en el comercio, cargar el QR en la PWA móvil, certificar entrega con OTP (o firma táctil) y confirmar la invalidación inmediata en el tracking público (`DELIVERED`).
6. **Observabilidad:** Mostrar `/metrics` y paneles RED en Grafana.
