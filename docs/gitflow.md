# Estrategia de Ramas (GitFlow) y Protección — DropFlow

Este documento define el flujo de colaboración en Git y las reglas de protección configuradas en GitHub para el repositorio `david206614/Ing_sw_III`.

## Ramas principales

| Rama | Propósito | Regla de integración |
| :--- | :--- | :--- |
| `main` | Código estable, listo para evaluación de corte y despliegue. | Solo mediante Pull Request desde `desarrollo` o `hotfix/*` con CI en verde. |
| `desarrollo` | Rama de integración del sprint actual. | Solo mediante Pull Request desde `feature/*` con CI en verde. |
| `feature/<ticket>-<nombre>` | Desarrollo de una historia de usuario o tarea (ej. `feature/SCRUM-131-pedidos`). | Nace de `desarrollo` y vuelve a `desarrollo`. |
| `hotfix/<ticket>-<nombre>` | Corrección urgente sobre `main`. | Nace de `main` y se fusiona en `main` y `desarrollo`. |

## Reglas recomendadas de protección en GitHub

1. **Ramas protegidas:** `main` y `desarrollo`.
2. **Require a pull request before merging:** mínimo 1 aprobación de compañero del equipo.
3. **Require status checks to pass before merging:**
   - `Backend Lint & Tests (Python 3.11)`
   - `Frontend Lint, Typecheck & Build (Node 20)`
   - `SAST & Dependency Audit`
4. **Block force pushes** y **Restrict deletions** habilitados.

## Convención de commits

Se utiliza **Conventional Commits** agrupando código, pruebas y documentación en unidades de trabajo revisables:

```text
<tipo>(<alcance>): <descripción breve en imperativo>
```

Ejemplos válidos:
- `feat(backend): add hexagonal health check and domain value objects`
- `chore(devops): add docker compose stack for api, web, oracle and redis`
- `ci(github): add backend, frontend and SAST workflows`
