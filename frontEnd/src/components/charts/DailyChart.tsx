import { useState } from 'react';
import { formatDayLabel, formatWeekday } from '../../lib/format';
import type { DailyPoint } from '../../types/api';
import { columnPath, niceTicks, useElementWidth } from './useElementWidth';

const SERIES = [
  { key: 'created' as const, label: 'Creados', color: '#257de0' },
  { key: 'delivered' as const, label: 'Entregados', color: '#00b894' },
];

const HEIGHT = 240;
const MARGIN = { top: 12, right: 8, bottom: 28, left: 32 };

interface DailyChartProps {
  data: DailyPoint[];
  showTable: boolean;
}

export function DailyChart({ data, showTable }: DailyChartProps) {
  const [containerRef, width] = useElementWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);

  const max = Math.max(1, ...data.flatMap((d) => [d.created, d.delivered]));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1];
  const innerW = Math.max(width - MARGIN.left - MARGIN.right, 50);
  const innerH = HEIGHT - MARGIN.top - MARGIN.bottom;
  const band = innerW / Math.max(data.length, 1);
  const gap = 2;
  const barW = Math.min(14, Math.max(3, (band * 0.62 - gap) / 2));
  const y = (v: number) => MARGIN.top + innerH - (v / top) * innerH;
  // "21 nov" needs ~40px at 11px: thin the labels out on narrow screens instead of overlapping them.
  const labelEvery = Math.max(1, Math.ceil(44 / band));

  const activePoint = active !== null ? data[active] : null;
  const tooltipLeft = active !== null ? MARGIN.left + band * active + band / 2 : 0;
  const flip = tooltipLeft > width - 170;

  if (showTable) {
    return (
      <div className="max-h-[260px] overflow-y-auto scrollbar-thin">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-white text-left text-xs text-slate-500">
            <tr>
              <th className="py-2 font-medium">Día</th>
              <th className="py-2 text-right font-medium">Creados</th>
              <th className="py-2 text-right font-medium">Entregados</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {[...data].reverse().map((d) => (
              <tr key={d.date}>
                <td className="py-1.5 capitalize text-slate-700">{formatWeekday(d.date)}</td>
                <td className="tabular py-1.5 text-right text-slate-900">{d.created}</td>
                <td className="tabular py-1.5 text-right text-slate-900">{d.delivered}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="relative w-full min-w-0" onMouseLeave={() => setActive(null)}>
      <svg
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`Pedidos creados y entregados en los últimos ${data.length} días`}
        className="block w-full overflow-visible"
      >
        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={MARGIN.left}
              x2={width - MARGIN.right}
              y1={y(t)}
              y2={y(t)}
              stroke={t === 0 ? '#c2c2c2' : '#e7e7e7'}
              strokeWidth={1}
              shapeRendering="crispEdges"
            />
            <text x={MARGIN.left - 8} y={y(t)} dy="0.32em" textAnchor="end" className="tabular fill-slate-500 text-[11px]">
              {t}
            </text>
          </g>
        ))}

        {data.map((d, i) => {
          const cx = MARGIN.left + band * i + band / 2;
          const x0 = cx - barW - gap / 2;
          return (
            <g key={d.date}>
              {active === i && (
                <rect x={MARGIN.left + band * i} y={MARGIN.top} width={band} height={innerH} fill="#f1f5f9" />
              )}
              <path d={columnPath(x0, y(d.created), barW, y(0) - y(d.created))} fill={SERIES[0].color} />
              <path
                d={columnPath(x0 + barW + gap, y(d.delivered), barW, y(0) - y(d.delivered))}
                fill={SERIES[1].color}
              />
              {i % labelEvery === (data.length - 1) % labelEvery && (
                <text
                  x={cx}
                  y={HEIGHT - 8}
                  textAnchor="middle"
                  className={i === data.length - 1 ? 'fill-slate-900 text-[11px] font-semibold' : 'fill-slate-500 text-[11px]'}
                >
                  {i === data.length - 1 ? 'Hoy' : formatDayLabel(d.date)}
                </text>
              )}
              <rect
                x={MARGIN.left + band * i}
                y={MARGIN.top}
                width={band}
                height={innerH + 20}
                fill="transparent"
                tabIndex={0}
                aria-label={`${formatWeekday(d.date)}: ${d.created} creados, ${d.delivered} entregados`}
                onMouseEnter={() => setActive(i)}
                onFocus={() => setActive(i)}
                onBlur={() => setActive(null)}
                className="cursor-default outline-none"
              />
            </g>
          );
        })}
      </svg>

      {activePoint && (
        <div
          className="pointer-events-none absolute top-2 z-10 w-40 rounded-lg bg-slate-900 px-3 py-2.5 text-xs text-white shadow-pop"
          style={{ left: flip ? tooltipLeft - 168 : tooltipLeft + 8 }}
        >
          <p className="mb-1.5 font-semibold capitalize">{formatWeekday(activePoint.date)}</p>
          {SERIES.map((s) => (
            <div key={s.key} className="flex items-center justify-between gap-3 py-0.5">
              <span className="flex items-center gap-1.5 text-slate-300">
                <span className="h-2 w-2 rounded-sm" style={{ background: s.color }} />
                {s.label}
              </span>
              <span className="tabular font-semibold">{activePoint[s.key]}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function DailyLegend() {
  return (
    <div className="flex items-center gap-4 text-xs text-slate-600">
      {SERIES.map((s) => (
        <span key={s.key} className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: s.color }} aria-hidden />
          {s.label}
        </span>
      ))}
    </div>
  );
}
