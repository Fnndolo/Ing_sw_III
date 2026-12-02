import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { fetchPublicTracking } from '../../services/ordersApi';
import type { OrderStatus, PublicTracking } from '../../types/order';

const STEPS: { key: OrderStatus; label: string; caption: string }[] = [
  { key: 'CREATED', label: 'Pedido creado', caption: 'El comercio generó la guía digital.' },
  { key: 'IN_TRANSIT', label: 'En camino', caption: 'El repartidor lleva tu paquete en ruta.' },
  { key: 'DELIVERED', label: 'Entregado', caption: 'Entrega certificada con firma u OTP.' },
];

function stepIndex(status: OrderStatus): number {
  if (status === 'DELIVERED') return 2;
  if (status === 'IN_TRANSIT') return 1;
  return 0;
}

interface PublicTrackingViewProps {
  initialCode?: string;
}

export function PublicTrackingView({ initialCode = '' }: PublicTrackingViewProps) {
  const [query, setQuery] = useState(initialCode);
  const [tracking, setTracking] = useState<PublicTracking | null>(null);
  const [notFound, setNotFound] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(false);

  const lookup = useCallback(async (codeToSearch: string) => {
    const cleaned = codeToSearch.trim().toUpperCase();
    if (!cleaned) return;
    setNotFound(null);
    try {
      const data = await fetchPublicTracking(cleaned);
      setTracking(data);
    } catch {
      setTracking(null);
      setNotFound(`No encontramos ninguna guía registrada con el código ${cleaned}.`);
    }
  }, []);

  useEffect(() => {
    if (initialCode) {
      void lookup(initialCode);
    }
  }, [initialCode, lookup]);

  useEffect(() => {
    if (!autoRefresh || !tracking) return;
    const timer = window.setInterval(() => {
      void lookup(tracking.tracking_code);
    }, 10000);
    return () => window.clearInterval(timer);
  }, [autoRefresh, tracking, lookup]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void lookup(query);
  }

  const currentIdx = tracking ? stepIndex(tracking.status) : -1;

  return (
    <section className="mx-auto max-w-2xl space-y-6">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <h2 className="text-xl font-bold text-white">Rastreo Público en Tiempo Real</h2>
        <p className="mt-1 text-sm text-slate-400">
          Consulta el estado de tu paquete sin crear cuenta ni iniciar sesión.
        </p>

        <form onSubmit={handleSubmit} className="mt-4 flex gap-2">
          <input
            required
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ej. DF-A1B2C3D4"
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 font-mono text-sm uppercase text-white"
          />
          <button
            type="submit"
            className="rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
          >
            Rastrear
          </button>
        </form>
      </div>

      {notFound && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
          {notFound}
        </div>
      )}

      {tracking && (
        <div className="space-y-6 rounded-2xl border border-slate-800 bg-slate-900 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-4">
            <div>
              <p className="font-mono text-lg font-bold text-cyan-300">{tracking.tracking_code}</p>
              <p className="text-sm text-slate-300">{tracking.package_description}</p>
              <p className="text-xs text-slate-400">
                Destino: {tracking.neighborhood ? `${tracking.neighborhood}, ` : ''}
                {tracking.city}
              </p>
            </div>
            <div className="flex flex-col items-end gap-2">
              {tracking.cache_status && (
                <span className="rounded-full bg-slate-800 px-2.5 py-0.5 font-mono text-[11px] text-cyan-300">
                  Redis Cache: {tracking.cache_status}
                </span>
              )}
              <label className="flex items-center gap-2 text-xs text-slate-400">
                <input
                  type="checkbox"
                  checked={autoRefresh}
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                />
                Auto-actualizar cada 10s
              </label>
            </div>
          </div>

          {tracking.status === 'CANCELLED' ? (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
              Este envío fue cancelado por el comercio.
            </div>
          ) : (
            <ol className="space-y-4">
              {STEPS.map((step, index) => {
                const completed = index <= currentIdx;
                return (
                  <li key={step.key} className="flex items-start gap-3">
                    <span
                      className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                        completed
                          ? 'bg-emerald-500 text-slate-950'
                          : 'border border-slate-700 text-slate-500'
                      }`}
                    >
                      {index + 1}
                    </span>
                    <div>
                      <p
                        className={`text-sm font-semibold ${
                          completed ? 'text-white' : 'text-slate-500'
                        }`}
                      >
                        {step.label}
                      </p>
                      <p className="text-xs text-slate-400">{step.caption}</p>
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </div>
      )}
    </section>
  );
}
