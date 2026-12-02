import { useEffect, useState } from 'react';
import type { SystemHealth } from './types/health';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

const MODULES = [
  {
    id: 'admin',
    title: 'Panel de Comercio (PyME)',
    sprint: 'Sprint 1',
    description:
      'Registro de pedidos, generación de guías digitales con código QR y asignación de repartidores por tenant.',
  },
  {
    id: 'courier',
    title: 'Vista Móvil Repartidor (PWA)',
    sprint: 'Sprint 2',
    description:
      'Escáner QR táctil, navegación rápida y validación de entrega mediante firma digital o código OTP.',
  },
  {
    id: 'tracking',
    title: 'Rastreo Público en Tiempo Real',
    sprint: 'Sprint 2',
    description:
      'Seguimiento de paquetes sin inicio de sesión respaldado por Redis Cache-Aside con baja latencia.',
  },
] as const;

export function App() {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    fetch(`${API_BASE_URL}/api/v1/health`, { signal: controller.signal })
      .then((res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return res.json() as Promise<SystemHealth>;
      })
      .then((data) => {
        setHealth(data);
        setError(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setError('API sin conexión local (inicia FastAPI o Docker Compose para verificar estado)');
      });

    return () => controller.abort();
  }, []);

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col gap-8 px-6 py-12">
      <header className="flex flex-col gap-3 border-b border-slate-800 pb-6">
        <span className="w-fit rounded-full bg-cyan-500/15 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-cyan-300">
          DropFlow SaaS · Sprint 0 Base
        </span>
        <h1 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
          Gestión de Última Milla Multitenant para PyMEs
        </h1>
        <p className="max-w-2xl text-sm text-slate-400">
          Frontend SPA en React + TypeScript + Tailwind CSS conectado a la API hexagonal FastAPI con
          persistencia Oracle 21c XE y caché Redis.
        </p>
      </header>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-300">
              Estado del Backend
            </h2>
            <p className="text-xs text-slate-500">{API_BASE_URL}/api/v1/health</p>
          </div>

          {health ? (
            <span className="rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
              {health.service} v{health.version} · {health.status}
            </span>
          ) : (
            <span className="rounded-full bg-amber-500/15 px-3 py-1 text-xs font-semibold text-amber-300">
              {error ?? 'Consultando API...'}
            </span>
          )}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {MODULES.map((mod) => (
          <article
            key={mod.id}
            className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/50 p-5"
          >
            <div className="space-y-2">
              <span className="text-xs font-medium text-cyan-400">{mod.sprint}</span>
              <h3 className="text-lg font-semibold text-white">{mod.title}</h3>
              <p className="text-sm text-slate-400">{mod.description}</p>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}
