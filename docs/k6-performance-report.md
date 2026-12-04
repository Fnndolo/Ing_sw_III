# Informe y Guía de Pruebas de Rendimiento K6 — DropFlow (Corte 1)

Este documento estandariza la ejecución y análisis de pruebas de carga y picos sobre los endpoints principales de DropFlow (`US-06` / `SCRUM-142`).

## Objetivos de rendimiento (SLOs)

| Escenario | Usuarios Virtuales (VUs) | Duración | Percentil p95 | Tasa de error |
| :--- | :---: | :---: | :---: | :---: |
| Smoke Test (`smoke_test.js`) | 5 VUs | 20 s | `< 250 ms` | `< 1%` |
| Carga constante (`load_test_orders.js`) | 150 VUs | 5 min | `< 500 ms` | `< 1%` |
| Picos de tráfico (`load_test_orders.js`) | 300 VUs | 2 min | `< 500 ms` | `< 1%` |
| Tracking público con Redis (`Cache Hit`) | 150–300 VUs | 5 min | `< 50 ms` | `< 1%` |

## Ejecución

1. Levantar la API con múltiples workers Uvicorn (en producción/staging):
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
   ```
2. Ejecutar prueba smoke:
   ```bash
   k6 run -e BASE_URL=http://localhost:8000 scripts/k6/smoke_test.js
   ```
3. Ejecutar prueba de carga y picos con salida JSON para evidencia del Corte 1:
   ```bash
   k6 run --out json=k6-results.json -e BASE_URL=http://localhost:8000 scripts/k6/load_test_orders.js
   ```

## Ajuste de concurrencia en FastAPI y Oracle

- **Workers Uvicorn:** Configurable mediante `UVICORN_WORKERS` (recomendado `2 * CPU + 1`, por defecto `2` en contenedor).
- **Pool de conexiones SQLAlchemy / Oracle:** `pool_size=10`, `max_overflow=20`, `pool_pre_ping=True` para tolerar reinicios de red sin sesiones muertas.
- **Descarga de lecturas:** El endpoint `/api/v1/public/track/{tracking_code}` consulta primero Redis (`Cache-Aside`, TTL 300s) evitando golpes repetitivos a Oracle XE 21c.

## Plantilla de resultados (completar tras ejecución en entorno destino)

| Métrica | Valor medido | Umbral objetivo | Resultado |
| :--- | :---: | :---: | :---: |
| Throughput (RPS) | _Pendiente ejecución K6_ | `>= 100 RPS` | — |
| Latencia `p(95)` global | _Pendiente ejecución K6_ | `< 500 ms` | — |
| Latencia `p(95)` tracking público | _Pendiente ejecución K6_ | `< 50 ms` | — |
| Tasa de error HTTP (`http_req_failed`) | _Pendiente ejecución K6_ | `< 1%` | — |
