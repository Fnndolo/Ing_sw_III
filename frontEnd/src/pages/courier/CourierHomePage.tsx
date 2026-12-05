import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, ChevronRight, MapPin, PackageOpen, RefreshCw, ScanLine } from 'lucide-react';
import { useAuth } from '../../auth/auth-context';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/Feedback';
import { errorMessage } from '../../lib/api';
import { cn } from '../../lib/cn';
import { firstName, formatLongDate, formatTime, greeting } from '../../lib/format';
import type { Order } from '../../types/api';
import { useCourierRoute } from './courier-data';

function StopCard({ order, index }: { order: Order; index?: number }) {
  const delivered = order.status === 'DELIVERED';
  return (
    <Link
      to={`/repartidor/pedido/${order.id}`}
      className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-card ring-1 ring-slate-200/80 transition active:scale-[0.99]"
    >
      <span
        className={cn(
          'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-sm font-bold',
          delivered ? 'bg-emerald-50 text-emerald-600' : order.status === 'IN_TRANSIT' ? 'bg-amber-50 text-amber-700' : 'bg-blue-50 text-blue-700',
        )}
      >
        {delivered ? <CheckCircle2 className="h-5 w-5" /> : index}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <p className="truncate font-semibold text-slate-900">{order.recipient_name}</p>
        </div>
        <p className="mt-0.5 flex items-center gap-1 truncate text-sm text-slate-500">
          <MapPin className="h-3.5 w-3.5 shrink-0" />
          {order.neighborhood ? `${order.neighborhood} · ` : ''}
          {order.street}
        </p>
        <p className="mt-1 font-mono text-[11px] text-slate-400">
          {order.tracking_code}
          {delivered && order.delivery_proof && ` · entregado ${formatTime(order.delivery_proof.verified_at)}`}
        </p>
      </div>
      <ChevronRight className="h-5 w-5 shrink-0 text-slate-300" />
    </Link>
  );
}

function Section({ title, count, children }: { title: string; count: number; children: ReactNode }) {
  if (count === 0) return null;
  return (
    <section className="mt-6">
      <h2 className="mb-2.5 flex items-center gap-2 px-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
        {title}
        <span className="tabular rounded-full bg-slate-200/70 px-1.5 text-[11px] text-slate-600">{count}</span>
      </h2>
      <div className="space-y-2.5">{children}</div>
    </section>
  );
}

export default function CourierHomePage() {
  const { user } = useAuth();
  const route = useCourierRoute();
  const data = route.data;
  const open = data ? data.inTransit.length + data.pending.length : 0;
  const done = data?.deliveredToday.length ?? 0;
  const total = open + done;
  const progress = total === 0 ? 0 : Math.round((done / total) * 100);

  return (
    <div className="px-4 pt-6">
      <header className="flex items-start justify-between">
        <div>
          <p className="text-sm text-slate-500">{formatLongDate()}</p>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            {greeting()}, {firstName(user?.full_name ?? '')}
          </h1>
          <p className="text-sm text-slate-500">{user?.business_name}</p>
        </div>
        <button
          type="button"
          onClick={() => void route.refetch()}
          className="rounded-xl bg-white p-2.5 text-slate-500 shadow-card ring-1 ring-slate-200 active:bg-slate-50"
          aria-label="Actualizar ruta"
        >
          <RefreshCw className={cn('h-5 w-5', route.isFetching && 'animate-spin')} />
        </button>
      </header>

      <div className="mt-5 overflow-hidden rounded-2xl bg-ink-900 p-5 text-white shadow-lg">
        <div className="flex items-end justify-between">
          <div>
            <p className="text-sm text-slate-400">Entregas de hoy</p>
            <p className="mt-1 text-4xl font-semibold tracking-tight">
              {done}
              <span className="text-xl text-slate-500"> / {total}</span>
            </p>
          </div>
          <p className="text-sm text-slate-400">
            {open === 0 ? (total > 0 ? '¡Ruta completada!' : 'Sin entregas') : `${open} pendientes`}
          </p>
        </div>
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/10" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full rounded-full bg-emerald-400 transition-all duration-500" style={{ width: `${progress}%` }} />
        </div>
      </div>

      <Link
        to="/repartidor/escanear"
        className="mt-4 flex items-center gap-4 rounded-2xl bg-brand-600 p-4 text-white shadow-lg shadow-brand-600/25 active:bg-brand-700"
      >
        <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-white/15">
          <ScanLine className="h-6 w-6" />
        </span>
        <span className="flex-1">
          <span className="block font-semibold">Escanear guía</span>
          <span className="block text-sm text-brand-100">Apunta la cámara al QR del paquete</span>
        </span>
        <ChevronRight className="h-5 w-5 text-brand-200" />
      </Link>

      {route.isLoading ? (
        <div className="mt-6 space-y-2.5">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-[92px] rounded-2xl" />
          ))}
        </div>
      ) : route.isError ? (
        <div className="mt-6">
          <ErrorState message={errorMessage(route.error)} onRetry={() => void route.refetch()} />
        </div>
      ) : data && data.all.length === 0 ? (
        <div className="mt-6 rounded-2xl bg-white ring-1 ring-slate-200">
          <EmptyState icon={PackageOpen} title="No tienes entregas asignadas" description="Cuando el comercio te asigne pedidos aparecerán aquí automáticamente." />
        </div>
      ) : (
        data && (
          <>
            <Section title="En camino" count={data.inTransit.length}>
              {data.inTransit.map((o, i) => (
                <StopCard key={o.id} order={o} index={i + 1} />
              ))}
            </Section>
            <Section title="Por recoger en tienda" count={data.pending.length}>
              {data.pending.map((o, i) => (
                <StopCard key={o.id} order={o} index={data.inTransit.length + i + 1} />
              ))}
            </Section>
            <Section title="Entregadas hoy" count={data.deliveredToday.length}>
              {data.deliveredToday.map((o) => (
                <StopCard key={o.id} order={o} />
              ))}
            </Section>
            {open === 0 && done > 0 && (
              <div className="mt-6 flex items-center gap-3 rounded-2xl bg-emerald-50 p-4 text-sm text-emerald-900 ring-1 ring-emerald-600/15">
                <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                Completaste todas tus entregas asignadas. ¡Buen trabajo!
              </div>
            )}
          </>
        )
      )}
      <div className="sr-only" aria-live="polite">
        {data ? `${open} entregas pendientes` : ''}
      </div>
    </div>
  );
}
