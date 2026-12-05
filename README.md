# DropFlow — SaaS Multitenant de Última Milla para PyMEs

Plataforma web SaaS multitenant desarrollada para la asignatura **Ingeniería de Software III (FI303290)** — Institución Universitaria Antonio José Camacho.

DropFlow digitaliza los despachos locales de pequeñas y medianas empresas mediante gestión centralizada de pedidos, guías digitales con código QR, aplicación móvil PWA para repartidores (con validación por firma digital u OTP) y rastreo público en tiempo real sin inicio de sesión.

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
├── frontEnd/                # SPA + PWA en React + TypeScript + Tailwind CSS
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
- **Calidad:** `ruff` + `pytest` en backend; `eslint` + `tsc --noEmit` en frontend.
