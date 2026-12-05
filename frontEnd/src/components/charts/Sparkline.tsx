interface SparklineProps {
  values: number[];
  className?: string;
}

/** 12-point trend in the de-emphasis hue with the current period in the accent. */
export function Sparkline({ values, className }: SparklineProps) {
  const points = values.slice(-12);
  if (points.length < 2) return null;
  const w = 96;
  const h = 28;
  const max = Math.max(1, ...points);
  const step = w / (points.length - 1);
  const coords = points.map((v, i) => [i * step, h - 3 - (v / max) * (h - 6)] as const);
  const path = coords.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const [lx, ly] = coords[coords.length - 1];
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className={className} aria-hidden>
      <path d={path} fill="none" stroke="#cbd5e1" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={lx} cy={ly} r={4} fill="#4f46e5" stroke="#ffffff" strokeWidth={2} />
    </svg>
  );
}
