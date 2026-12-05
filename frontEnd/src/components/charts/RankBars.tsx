import { barPath, useElementWidth } from './useElementWidth';

interface RankBarsProps {
  items: { label: string; value: number }[];
  color?: string;
  valueSuffix?: string;
}

const ROW = 34;
const BAR_H = 10;
const LABEL_W = 112;
const VALUE_W = 40;

/** Single-series horizontal bars: thin marks, value at the tip, no legend (the card title names it). */
export function RankBars({ items, color = '#257de0', valueSuffix = '' }: RankBarsProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>(320);
  const max = Math.max(1, ...items.map((i) => i.value));
  const track = Math.max(width - LABEL_W - VALUE_W, 40);

  return (
    <div ref={ref} className="w-full min-w-0">
      <svg width={width} height={items.length * ROW} className="block w-full" role="img" aria-label={items.map((i) => `${i.label}: ${i.value}`).join(', ')}>
        {items.map((item, idx) => {
          const y = idx * ROW + ROW / 2;
          const w = (item.value / max) * track;
          return (
            <g key={item.label}>
              <title>{`${item.label}: ${item.value}${valueSuffix}`}</title>
              <text x={0} y={y} dy="0.32em" className="fill-slate-700 text-[13px]">
                {item.label.length > 15 ? `${item.label.slice(0, 14)}…` : item.label}
              </text>
              <line x1={LABEL_W} x2={LABEL_W} y1={y - 9} y2={y + 9} stroke="#c2c2c2" strokeWidth={1} shapeRendering="crispEdges" />
              <path d={barPath(LABEL_W, y - BAR_H / 2, Math.max(w, 2), BAR_H)} fill={color} />
              <text x={LABEL_W + Math.max(w, 2) + 8} y={y} dy="0.32em" className="tabular fill-slate-900 text-[12px] font-semibold">
                {item.value}
                {valueSuffix}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
