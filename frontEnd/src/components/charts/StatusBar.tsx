import { useState } from 'react';
import { STATUS_META, STATUS_ORDER } from '../../lib/orders';
import type { OrderStatus } from '../../types/api';

interface StatusBarProps {
  counts: Record<OrderStatus, number>;
}

/** Tall segmented bar (28px): one whole split by order status, share printed inside when it fits. */
export function StatusBar({ counts }: StatusBarProps) {
  const [hover, setHover] = useState<OrderStatus | null>(null);
  const total = STATUS_ORDER.reduce((sum, s) => sum + counts[s], 0);
  const parts = STATUS_ORDER.filter((s) => counts[s] > 0);

  if (total === 0) {
    return <div className="h-7 rounded bg-slate-100" aria-label="Sin pedidos todavía" />;
  }

  return (
    <div>
      <div
        className="relative flex h-7 gap-[2px]"
        role="img"
        aria-label={STATUS_ORDER.map((s) => `${STATUS_META[s].label}: ${counts[s]}`).join(', ')}
        onMouseLeave={() => setHover(null)}
      >
        {parts.map((status) => {
          const share = counts[status] / total;
          const pct = Math.round(share * 100);
          const textColor = status === 'IN_TRANSIT' ? '#0b0b0b' : '#ffffff';
          return (
            <div
              key={status}
              tabIndex={0}
              onMouseEnter={() => setHover(status)}
              onFocus={() => setHover(status)}
              onBlur={() => setHover(null)}
              className="flex min-w-[4px] items-center overflow-visible rounded px-2 outline-none ring-offset-1 focus-visible:ring-2 focus-visible:ring-brand-500"
              style={{ flexGrow: counts[status], flexBasis: 0, background: STATUS_META[status].color }}
              aria-label={`${STATUS_META[status].label}: ${counts[status]} (${pct}%)`}
            >
              {share >= 0.09 && (
                <span className="tabular text-[11px] font-semibold" style={{ color: textColor }}>
                  {pct}%
                </span>
              )}
            </div>
          );
        })}
        {hover && (
          <div className="pointer-events-none absolute -top-11 left-1/2 z-10 -translate-x-1/2 whitespace-nowrap rounded-lg bg-slate-900 px-3 py-1.5 text-xs text-white shadow-pop">
            <span className="font-semibold">{STATUS_META[hover].label}</span> · {counts[hover]} pedidos (
            {Math.round((counts[hover] / total) * 100)}%)
          </div>
        )}
      </div>

      <ul className="mt-4 grid grid-cols-2 gap-x-6 gap-y-2.5">
        {STATUS_ORDER.map((status) => (
          <li key={status} className="flex items-center justify-between gap-2 text-sm">
            <span className="flex items-center gap-2 text-slate-600">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ background: STATUS_META[status].color }} aria-hidden />
              {STATUS_META[status].label}
            </span>
            <span className="tabular font-semibold text-slate-900">{counts[status]}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
