import { useEffect, useState } from 'react';
import { CourierPwaView } from './features/courier/CourierPwaView';
import { OrdersDashboard } from './features/orders/OrdersDashboard';
import { PublicTrackingView } from './features/tracking/PublicTrackingView';
import type { SystemHealth } from './types/health';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

type ActiveTab = 'merchant' | 'courier' | 'tracking';

function detectInitialRoute(): { tab: ActiveTab; trackingCode: string } {
  const match = window.location.pathname.match(/^\/track\/([A-Za-z0-9-]+)$/);
  if (match) {
    return { tab: 'tracking', trackingCode: match[1].toUpperCase() };
  }
  return { tab: 'merchant', trackingCode: '' };
}

export function App() {
  const initial = detectInitialRoute();
  const [activeTab, setActiveTab] = useState<ActiveTab>(initial.tab);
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
        setError('API sin conexión local');
      });

    return () => controller.abort();
  }, []);

  return (
    <main className="mx-auto flex min-h-screen max-w-6xl flex-col gap-6 px-6 py-8">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div className="space-y-1">
          <span className="inline-block rounded-full bg-cyan-500/15 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-cyan-300">
            DropFlow SaaS · Última Milla
          </span>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Plataforma Multitenant de Envíos Locales
          </h1>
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
      </header>

      <nav className="flex flex-wrap gap-2">
        {(
          [
            { id: 'merchant', label: 'Panel Comercio (PyME)' },
            { id: 'courier', label: 'App Repartidor (PWA)' },
            { id: 'tracking', label: 'Tracking Público' },
          ] as const
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
              activeTab === tab.id
                ? 'bg-cyan-500 text-slate-950'
                : 'border border-slate-800 bg-slate-900/60 text-slate-300 hover:bg-slate-800'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {activeTab === 'merchant' && <OrdersDashboard />}
      {activeTab === 'courier' && <CourierPwaView />}
      {activeTab === 'tracking' && <PublicTrackingView initialCode={initial.trackingCode} />}
    </main>
  );
}
