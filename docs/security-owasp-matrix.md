# Matriz de Seguridad OWASP Top 10 & Pruebas de Aislamiento — DropFlow

Documento de verificación de seguridad para **US-12 (`SCRUM-171`)** — Corte 2.

## Controles implementados frente a OWASP API / Top 10

| Riesgo OWASP | Control en DropFlow | Evidencia / Prueba |
| :--- | :--- | :--- |
| **A01: Broken Access Control** | JWT HS256 firmado con claims `tenant_id` y `role` (`ADMIN`, `COURIER`). Si `X-Tenant-ID` difiere del `tenant_id` del token, la API responde `403 Forbidden`. Rutas administrativas exigen rol `ADMIN`. | `test_security_jwt_rbac.py` + `test_multitenant_isolation.py` |
| **A02: Cryptographic Failures** | Secretos JWT cargados vía variables de entorno (`JWT_SECRET_KEY`), tokens firmados con expiración obligatoria (`exp`), SSL/TLS en Nginx (`docker-compose.prod.yml`) con HSTS. | `jwt_token_service.py`, `infra/nginx/nginx.conf` |
| **A03: Injection (SQLi)** | Consultas parametrizadas SQLAlchemy ORM + validación estricta de `TenantId` con regex (`^[a-z0-9][a-z0-9_-]{2,49}$`) que rechaza `tenant;DROP` o `../etc` + política VPD/RLS en Oracle 21c XE. | `test_domain_value_objects.py`, `oracle_order_repository.py` |
| **A05: Security Misconfiguration** | Contenedor FastAPI ejecutando bajo usuario no root (`dropflow`), cabeceras `X-Content-Type-Options`, `X-Frame-Options`, `CSP` y ocultación de puertos Oracle/Redis en red interna. | `backEnd/Dockerfile`, `docker-compose.prod.yml` |
| **A06: Vulnerable Components** | Dependabot semanal (`.github/dependabot.yml`) + escaneo SAST Bandit y Snyk en `.github/workflows/ci.yml`. | `.github/workflows/ci.yml` |

## Ejecución de escaneo dinámico con OWASP ZAP

```bash
docker run --rm --network ing_sw_iii_dropflow-net \
  -v "$(pwd)/scripts/security:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autorun /zap/wrk/zap_baseline.yml
```
