import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, Clock, MapPin, Package, PackageSearch, Search, Share2, Store, Truck, XCircle, Zap } from 'lucide-react';
import { Logo } from '../../components/common';
import { Button } from '../../components/ui/Button';
import { LiveDot, Skeleton } from '../../components/ui/Feedback';
import { ApiError } from '../../lib/api';
import { cn } from '../../lib/cn';
import { formatDateTime, formatRelative } from '../../lib/format';
import { EVENT_LABELS, STATUS_META, extractTrackingCode } from '../../lib/orders';
import { getPublicTracking } from '../../services/dropflow';
import type { OrderEventType, PublicTracking } from '../../types/api';

const STEPS: { type: OrderEventType; label: string; icon: typeof Package }[] = [
  { type: 'CREATED', label: 'Registrado', icon: Package },
  { type: 'IN_TRANSIT', label: 'En camino', icon: Truck },
  { type: 'DELIVERED', label: 'Entregado', icon: CheckCircle2 },
];

function stepReached(tracking: PublicTracking, index: number): boolean {
  const order = { CREATED: 0, IN_TRANSIT: 1, DELIVERED: 2, CANCELLED: -1 }[tracking.status];
  return order >= index;
}

function eventTime(tracking: PublicTracking, type: OrderEventType): string | null {
  if (type === 'CREATED' && !tracking.events?.length) return tracking.created_at ?? null;
  const found = tracking.events?.find((e) => e.event_type === type);
  return found?.occurred_at ?? null;
}

function SearchBox({ initial = '', large = false }: { initial?: string; large?: boolean }) {
  const [value, setValue] = useState(initial);
  const navigate = useNavigate();
  useEffect(() => setValue(initial), [initial]);

  function submit(event: FormEvent) {
    event.preventDefault();
    const raw = value.trim().toUpperCase();
    if (!raw) return;
    const code = extractTrackingCode(raw) ?? (raw.startsWith('DF-') ? raw : `DF-${raw}`);
    navigate(`/track/${code}`);
  }

  return (
    <form onSubmit={submit} className={cn('flex gap-2', large ? 'flex-col sm:flex-row' : '')} role="search">
      <div className="relative flex-1">
        <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" aria-hidden />
        <input
          value={value}
          onChange={(e) => setValue(e.target.value.toUpperCase())}
          placeholder="DF-XXXXXXXX"
          aria-label="Código de guía"
          autoCapitalize="characters"
          className={cn(
            'w-full rounded-xl border-0 bg-white pl-12 pr-4 font-mono uppercase text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:font-sans placeholder:normal-case placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600',
            large ? 'h-14 text-lg' : 'h-11 text-sm',
          )}
        />
      </div>
      <Button type="submit" size={large ? 'xl' : 'lg'}>
        Rastrear
      </Button>
    </form>
  );
}

function TrackingResult({ tracking }: { tracking: PublicTracking }) {
  const meta = STATUS_META[tracking.status];
  const cancelled = tracking.status === 'CANCELLED';
  const open = tracking.status === 'CREATED' || tracking.status === 'IN_TRANSIT';
  const StatusIcon = cancelled ? XCircle : tracking.status === 'DELIVERED' ? CheckCircle2 : tracking.status === 'IN_TRANSIT' ? Truck : Package;
  const history = [...(tracking.events ?? [])].sort((a, b) => b.occurred_at.localeCompare(a.occurred_at));

  async function share() {
    const url = window.location.href;
    if (navigator.share) {
      await navigator.share({ title: `Envío ${tracking.tracking_code}`, url }).catch(() => undefined);
    } else {
      await navigator.clipboard?.writeText(url);
    }
  }

  return (
    <div className="space-y-4">
      <section className="overflow-hidden rounded-2xl bg-white shadow-card ring-1 ring-slate-200/80">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-6 py-4">
          <div className="min-w-0">
            <p className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Store className="h-3.5 w-3.5" /> Enviado por {tracking.business_name ?? 'un comercio DropFlow'}
            </p>
            <p className="font-mono text-lg font-bold text-slate-900">{tracking.tracking_code}</p>
          </div>
          <button type="button" onClick={() => void share()} className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50">
            <Share2 className="h-4 w-4" /> Compartir
          </button>
        </div>

        <div className="px-6 py-6">
          <div className="flex items-start gap-4">
            <span
              className={cn(
                'flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl',
                cancelled ? 'bg-rose-50 text-rose-600' : tracking.status === 'DELIVERED' ? 'bg-emerald-50 text-emerald-600' : tracking.status === 'IN_TRANSIT' ? 'bg-amber-50 text-amber-600' : 'bg-blue-50 text-blue-600',
              )}
            >
              <StatusIcon className="h-7 w-7" />
            </span>
            <div className="min-w-0">
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{meta.publicTitle}</h1>
              <p className="mt-1 text-slate-500">{meta.publicCaption}</p>
              <p className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                {open && <LiveDot />}
                Actualizado {formatRelative(tracking.updated_at)}
                {open && ' · se actualiza automáticamente'}
              </p>
            </div>
          </div>

          {!cancelled && (
            <ol className="mt-8 grid grid-cols-3">
              {STEPS.map((step, idx) => {
                const reached = stepReached(tracking, idx);
                const current = reached && !stepReached(tracking, idx + 1);
                const time = eventTime(tracking, step.type);
                return (
                  <li key={step.type} className="relative flex flex-col items-center text-center">
                    {idx > 0 && (
                      <span
                        className={cn('absolute right-1/2 top-5 h-1 w-full -translate-y-1/2 rounded-full', reached ? 'bg-emerald-500' : 'bg-slate-200')}
                        aria-hidden
                      />
                    )}
                    <span
                      className={cn(
                        'relative z-10 flex h-10 w-10 items-center justify-center rounded-full ring-4 ring-white',
                        reached ? 'bg-emerald-500 text-white' : 'bg-slate-200 text-slate-400',
                        current && open && 'ring-emerald-100',
                      )}
                    >
                      <step.icon className="h-5 w-5" />
                    </span>
                    <span className={cn('mt-2 text-sm font-semibold', reached ? 'text-slate-900' : 'text-slate-400')}>{step.label}</span>
                    <span className="mt-0.5 text-xs text-slate-500">{reached && time ? formatDateTime(time) : '—'}</span>
                  </li>
                );
              })}
            </ol>
          )}
        </div>

        <dl className="grid grid-cols-1 gap-4 border-t border-slate-100 bg-slate-50/60 px-6 py-5 sm:grid-cols-3">
          <div>
            <dt className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <MapPin className="h-3.5 w-3.5" /> Destino
            </dt>
            <dd className="mt-0.5 text-sm font-medium text-slate-900">{[tracking.neighborhood, tracking.city].filter(Boolean).join(', ')}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Package className="h-3.5 w-3.5" /> Contenido
            </dt>
            <dd className="mt-0.5 text-sm font-medium text-slate-900">{tracking.package_description}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Clock className="h-3.5 w-3.5" /> Última actualización
            </dt>
            <dd className="mt-0.5 text-sm font-medium text-slate-900">{formatDateTime(tracking.updated_at)}</dd>
          </div>
        </dl>
      </section>

      {history.length > 0 && (
        <section className="rounded-2xl bg-white px-6 py-5 shadow-card ring-1 ring-slate-200/80">
          <h2 className="text-sm font-semibold text-slate-900">Historial del envío</h2>
          <ol className="mt-4 space-y-4">
            {history.map((event, idx) => (
              <li key={`${event.event_type}-${event.occurred_at}`} className="flex gap-3">
                <span className={cn('mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full', idx === 0 ? 'bg-brand-600' : 'bg-slate-300')} aria-hidden />
                <div>
                  <p className={cn('text-sm', idx === 0 ? 'font-semibold text-slate-900' : 'text-slate-700')}>{EVENT_LABELS[event.event_type]}</p>
                  <p className="text-xs text-slate-500">{formatDateTime(event.occurred_at)}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      {tracking.cache_status && (
        <p className="flex items-center justify-center gap-1.5 text-[11px] text-slate-400">
          <Zap className="h-3 w-3" />
          {tracking.cache_status === 'HIT' ? 'Respuesta servida desde caché Redis' : 'Respuesta consultada en Oracle y guardada en caché'} (X-Cache: {tracking.cache_status})
        </p>
      )}
    </div>
  );
}

export default function TrackingPage() {
  const { code: rawCode } = useParams();
  const code = rawCode?.toUpperCase() ?? '';

  const tracking = useQuery({
    queryKey: ['public-tracking', code],
    queryFn: ({ signal }) => getPublicTracking(code, signal),
    enabled: Boolean(code),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === 'CREATED' || status === 'IN_TRANSIT' ? 15_000 : false;
    },
  });

  useEffect(() => {
    document.title = code ? `Envío ${code} — DropFlow` : 'Rastrea tu envío — DropFlow';
  }, [code]);

  const notFound = tracking.error instanceof ApiError && (tracking.error.status === 404 || tracking.error.status === 422);

  return (
    <div className="min-h-screen bg-canvas">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-4 sm:px-6">
          <Link to="/">
            <Logo />
          </Link>
          <Link to="/login" className="text-sm font-medium text-slate-600 hover:text-slate-900">
            Soy comercio
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
        {!code ? (
          <div className="py-10 text-center">
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
              <PackageSearch className="h-7 w-7" />
            </span>
            <h1 className="mt-5 text-3xl font-semibold tracking-tight text-slate-900">Rastrea tu envío</h1>
            <p className="mx-auto mt-2 max-w-md text-slate-500">
              Escribe el código de la guía que te compartió la tienda. No necesitas crear una cuenta.
            </p>
            <div className="mx-auto mt-8 max-w-lg text-left">
              <SearchBox large />
            </div>
          </div>
        ) : (
          <>
            <div className="mb-6">
              <SearchBox initial={code} />
            </div>
            {tracking.isLoading && (
              <div className="space-y-4">
                <Skeleton className="h-72 rounded-2xl" />
                <Skeleton className="h-40 rounded-2xl" />
              </div>
            )}
            {tracking.isError &&
              (notFound ? (
                <div className="rounded-2xl bg-white px-6 py-12 text-center shadow-card ring-1 ring-slate-200/80">
                  <PackageSearch className="mx-auto h-10 w-10 text-slate-300" />
                  <h1 className="mt-4 text-lg font-semibold text-slate-900">No encontramos la guía {code}</h1>
                  <p className="mx-auto mt-1 max-w-sm text-sm text-slate-500">
                    Revisa que el código esté completo (DF- y 8 caracteres). Si acabas de comprar, la tienda puede tardar unos minutos en registrarlo.
                  </p>
                </div>
              ) : (
                <div className="rounded-2xl bg-white px-6 py-12 text-center shadow-card ring-1 ring-slate-200/80">
                  <h1 className="text-lg font-semibold text-slate-900">No pudimos consultar el envío</h1>
                  <p className="mt-1 text-sm text-slate-500">Intenta de nuevo en unos segundos.</p>
                  <Button variant="secondary" className="mt-4" onClick={() => void tracking.refetch()}>
                    Reintentar
                  </Button>
                </div>
              ))}
            {tracking.data && <TrackingResult tracking={tracking.data} />}
          </>
        )}
      </main>

      <footer className="pb-10 text-center text-xs text-slate-400">
        Rastreo en tiempo real por <span className="font-semibold text-slate-500">DropFlow</span>
      </footer>
    </div>
  );
}
