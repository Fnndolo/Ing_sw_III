# DropFlow — SaaS Multitenant de Última Milla para PyMEs

Plataforma web SaaS multitenant desarrollada para la asignatura **Ingeniería de Software III (FI303290)** — Institución Universitaria Antonio José Camacho.

DropFlow digitaliza los despachos locales de pequeñas y medianas empresas mediante gestión centralizada de pedidos, guías digitales con código QR, aplicación móvil PWA para repartidores (con validación por firma digital u OTP) y rastreo público en tiempo real sin inicio de sesión.

## Qué incluye la plataforma

| Experiencia | Ruta | Quién la usa | Funciones |
| :--- | :--- | :--- | :--- |
| Sitio y registro | `/`, `/registro`, `/login` | Comercios | Presentación del producto, alta de un comercio nuevo (crea su tenant y su cuenta de administrador) e inicio de sesión por rol. |
| Consola del comercio | `/app` | Rol `ADMIN` | Panel con indicadores del día, tendencia de 14 días, estado de los pedidos, carga por repartidor y barrios con más demanda. Pedidos con filtros, búsqueda, paginación y exportación CSV. Detalle con línea de tiempo auditada, asignación de repartidor, despacho, cancelación con motivo, guía imprimible 100×150 mm con QR, código OTP compartible por WhatsApp y prueba de entrega con firma. Gestión de repartidores (alta con contraseña temporal, activar/desactivar). |
| App del repartidor (PWA) | `/repartidor` | Rol `COURIER` | Ruta del día con progreso, escaneo del QR de la guía con la cámara, llamada/WhatsApp al destinatario, navegación con Google Maps o Waze y certificación de la entrega con firma digital o código OTP. Instalable en el celular. |
| Rastreo público | `/track/DF-XXXXXXXX` | Cliente final | Estado en tiempo real, pasos con hora, historial y enlace para compartir; sin crear cuenta. Respuestas servidas desde Redis (cache-aside). |

Cada comercio solo ve sus datos: el JWT lleva el `tenant_id` y, en la base de datos, Oracle VPD filtra cada consulta por comercio. Un repartidor solo ve las entregas que le asignan.

## Arquitectura del repositorio

```text
Ing_sw_III/
├── backEnd/                 # API FastAPI bajo Arquitectura Hexagonal (Ports & Adapters)
│   ├── app/
│   │   ├── domain/          # Entidades y Value Objects (Python puro, sin frameworks)
│   │   ├── ports/           # Contratos de entrada (use cases) y salida (repos, cache)
│   │   ├── application/     # Casos de uso del dominio
│   │   └── adapters/        # FastAPI routers, persistencia Oracle/Memoria, Redis
│   └── tests/               # Pruebas unitarias, de arquitectura y de integración
├── frontEnd/                # SPA + PWA en React 19 + TypeScript + Tailwind CSS (React Router, TanStack Query)
├── baseDatos/               # Scripts DDL multitenant Oracle 21c XE y migraciones
├── docs/                    # Documentación técnica, GitFlow y diagramas
├── docker-compose.yml       # Orquestación local: API, Web, Oracle XE 21c y Redis
└── .github/workflows/       # Pipelines CI/CD con GitHub Actions
```

### Arquitectura Hexagonal (Backend)

```mermaid
flowchart TD
    API["Adapters: FastAPI REST"] --> IN["Ports: Input (Use Cases)"]
    IN --> APP["Application: Use Cases"]
    APP --> DOM["Domain: Entities & Value Objects (Pure Python)"]
    APP --> OUT["Ports: Output (Interfaces)"]
    ORA["Adapters: Oracle / Memory / Redis"] -.->|implementa| OUT
```

La capa `app/domain/` no puede importar `fastapi`, `pydantic`, `sqlalchemy`, `oracledb`, `redis` ni `app.adapters`. Esta regla se valida automáticamente en `backEnd/tests/unit/test_architecture.py`.

## Inicio rápido

### Opción 1: Contenedores con Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

- Backend API (OpenAPI/Swagger): `http://localhost:8000/docs`
- Frontend SPA: `http://localhost:5173`
- Redis: `localhost:6379`
- Oracle XE 21c: `localhost:1521/XEPDB1`

En Docker la API persiste en Oracle (`STORAGE_BACKEND=oracle`). Al arrancar, Oracle XE aplica
automáticamente las migraciones pendientes y los tenants semilla (la imagen pesa ~15 GB; la
primera descarga es lenta).
Detalles, modelo VPD y verificación en vivo: [`docs/oracle-integration.md`](docs/oracle-integration.md).
Contrato de la API v1 (autenticación, usuarios, pedidos, métricas): [`docs/api-v1.md`](docs/api-v1.md).

#### Cuentas demo

Al iniciar, `backEnd/scripts/seed_demo.py` carga un comercio de ejemplo con unas tres semanas de
pedidos (es idempotente: no duplica datos si ya existen). Contraseña de todas las cuentas: `DropFlow2026!`

| Correo | Rol | Entra a |
| :--- | :--- | :--- |
| `admin@tiendacali.test` | Administradora de *Tienda Cali Centro* | `/app` |
| `carlos.rios@tiendacali.test` | Repartidor | `/repartidor` |
| `maria.lopez@tiendacali.test` | Repartidora | `/repartidor` |
| `andres.mejia@tiendacali.test` | Repartidor desactivado (no puede entrar) | — |
| `admin@otratienda.test` | Administradora de otro comercio (prueba de aislamiento) | `/app` |

En modo desarrollo la pantalla de inicio de sesión muestra estas cuentas para entrar con un clic.
Para volver a la base limpia con solo los datos demo: `docker compose down -v && docker compose up --build`.

#### Recorrido sugerido para una demostración

1. Entra como `admin@tiendacali.test` y revisa el panel de inicio.
2. Crea un pedido con **Nuevo pedido**, asígnalo a Carlos Ríos e imprime la guía.
3. Pulsa **Despachar** y copia el enlace de rastreo.
4. En otra ventana (o en el celular), entra como `carlos.rios@tiendacali.test`. Abre el pedido desde la ruta del día o escaneando el QR y certifica la entrega con firma.
5. Abre el enlace de rastreo: el cliente ve el pedido entregado con su historial. En la consola, el detalle muestra la prueba de entrega con la firma.
6. Repite con **OTP**: el comercio genera el código y lo comparte por WhatsApp; el repartidor lo digita para certificar.

> La cámara del celular solo funciona en `localhost` o con HTTPS. Desde otro dispositivo en la red
> local usa el ingreso manual del código de la guía.

### Opción 2: Ejecución local sin Docker

**Backend (Python + uv):**
```bash
cd backEnd
uv sync --extra dev
uv run pytest
uv run uvicorn app.main:app --reload
```

**Frontend (Node + Vite):**
```bash
cd frontEnd
npm install
npm run lint
npm run build
npm run dev
```

## Convenciones de código y commits

- **Ramas (GitFlow):** Ver [docs/gitflow.md](docs/gitflow.md).
  - `main`: versión estable y desplegable.
  - `desarrollo`: rama de integración de sprints.
  - `feature/<ticket>-<descripcion>`: ramas de funcionalidad.
- **Commits:** Conventional Commits (`feat`, `fix`, `chore`, `ci`, `docs`, `test`, `refactor`) por unidad de trabajo verificable.
- **Calidad:** `ruff` + `pytest` (cobertura mínima 80 %) + `bandit` en backend; `eslint` + `tsc -b` + `vite build` en frontend.
