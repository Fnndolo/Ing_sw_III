import { CheckCircle2, CircleDot, KeyRound, PackagePlus, Truck, UserPlus, XCircle } from 'lucide-react';
import { cn } from '../../../lib/cn';
import { formatDateTime, formatRelative } from '../../../lib/format';
import { EVENT_LABELS } from '../../../lib/orders';
import type { OrderEvent, OrderEventType } from '../../../types/api';

const ICONS: Record<OrderEventType, typeof CircleDot> = {
  CREATED: PackagePlus,
  ASSIGNED: UserPlus,
  IN_TRANSIT: Truck,
  DELIVERED: CheckCircle2,
  CANCELLED: XCircle,
  OTP_ISSUED: KeyRound,
};

const TONES: Record<OrderEventType, string> = {
  CREATED: 'bg-blue-50 text-blue-600 ring-blue-600/15',
  ASSIGNED: 'bg-violet-50 text-violet-600 ring-violet-600/15',
  IN_TRANSIT: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  DELIVERED: 'bg-emerald-50 text-emerald-600 ring-emerald-600/15',
  CANCELLED: 'bg-rose-50 text-rose-600 ring-rose-600/15',
  OTP_ISSUED: 'bg-slate-100 text-slate-600 ring-slate-500/15',
};

export function OrderTimeline({ events }: { events: OrderEvent[] }) {
  const sorted = [...events].sort((a, b) => b.occurred_at.localeCompare(a.occurred_at));
  if (sorted.length === 0) {
    return <p className="text-sm text-slate-500">Este pedido aún no registra movimientos.</p>;
  }
  return (
    <ol className="relative">
      {sorted.map((event, idx) => {
        const Icon = ICONS[event.event_type] ?? CircleDot;
        const last = idx === sorted.length - 1;
        return (
          <li key={event.id} className="relative flex gap-4 pb-6 last:pb-0">
            {!last && <span className="absolute left-4 top-9 h-[calc(100%-2.25rem)] w-px bg-slate-200" aria-hidden />}
            <span className={cn('relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full ring-1', TONES[event.event_type])}>
              <Icon className="h-4 w-4" />
            </span>
            <div className="min-w-0 flex-1 pt-1">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <p className="text-sm font-semibold text-slate-900">{EVENT_LABELS[event.event_type] ?? event.event_type}</p>
                <time dateTime={event.occurred_at} title={formatDateTime(event.occurred_at)} className="text-xs text-slate-500">
                  {formatDateTime(event.occurred_at)} · {formatRelative(event.occurred_at)}
                </time>
              </div>
              {(event.detail || event.actor) && (
                <p className="mt-0.5 text-sm text-slate-600">
                  {event.detail}
                  {event.detail && event.actor ? ' · ' : ''}
                  {event.actor && <span className="text-slate-500">por {event.actor}</span>}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
