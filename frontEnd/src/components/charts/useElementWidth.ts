import { useEffect, useState } from 'react';

/**
 * Tracks the rendered width of an element so SVG charts can be laid out in real pixels.
 * Returns a callback ref, so it keeps working when the measured node is unmounted and remounted.
 */
export function useElementWidth<T extends HTMLElement>(fallback = 600) {
  const [node, setNode] = useState<T | null>(null);
  const [width, setWidth] = useState(fallback);

  useEffect(() => {
    if (!node) return undefined;
    setWidth(node.clientWidth || fallback);
    const observer = new ResizeObserver((entries) => {
      const next = entries[0]?.contentRect.width;
      if (next) setWidth(next);
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, [node, fallback]);

  return [setNode, width] as const;
}

/** Clean axis ticks (steps of 1, 2 or 5 x 10^n) covering [0, max]. */
export function niceTicks(max: number, target = 4): number[] {
  if (max <= 0) return [0, 1];
  const raw = max / target;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? magnitude * 10;
  const ticks: number[] = [];
  for (let v = 0; v <= max + step * 0.999; v += step) ticks.push(Math.round(v));
  if (ticks[ticks.length - 1] < max) ticks.push(ticks[ticks.length - 1] + step);
  return ticks;
}

/** Column path with 4px rounded data-end and a square baseline end. */
export function columnPath(x: number, y: number, w: number, h: number, radius = 4): string {
  if (h <= 0) return '';
  const r = Math.min(radius, w / 2, h);
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
}

/** Horizontal bar path with rounded right end, square at the baseline (left). */
export function barPath(x: number, y: number, w: number, h: number, radius = 4): string {
  if (w <= 0) return '';
  const r = Math.min(radius, h / 2, w);
  return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
}
