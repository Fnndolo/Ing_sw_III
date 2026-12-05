import type { Order, OrderEventType, OrderStatus } from '../types/api';

export interface StatusMeta {
  label: string;
  /** Identity color shared by badges and charts (validated CVD-safe palette). */
  color: string;
  badge: string;
  dot: string;
  publicTitle: string;
  publicCaption: string;
}

export const STATUS_META: Record<OrderStatus, StatusMeta> = {
  CREATED: {
    label: 'Creado',
    color: '#257de0',
    badge: 'bg-blue-50 text-blue-700 ring-blue-600/15',
    dot: 'bg-status-created',
    publicTitle: 'Pedido registrado',
    publicCaption: 'El comercio está preparando tu paquete.',
  },
  IN_TRANSIT: {
    label: 'En camino',
    color: '#f2a600',
    badge: 'bg-amber-50 text-amber-800 ring-amber-600/20',
    dot: 'bg-status-transit',
    publicTitle: 'Tu pedido va en camino',
    publicCaption: 'Un repartidor lleva tu paquete hacia la dirección de entrega.',
  },
  DELIVERED: {
    label: 'Entregado',
    color: '#00b894',
    badge: 'bg-emerald-50 text-emerald-700 ring-emerald-600/15',
    dot: 'bg-status-delivered',
    publicTitle: 'Pedido entregado',
    publicCaption: 'La entrega quedó certificada con firma o código de verificación.',
  },
  CANCELLED: {
    label: 'Cancelado',
    color: '#ec4647',
    badge: 'bg-rose-50 text-rose-700 ring-rose-600/15',
    dot: 'bg-status-cancelled',
    publicTitle: 'Envío cancelado',
    publicCaption: 'El comercio canceló este envío. Comunícate con la tienda para más detalles.',
  },
};

export const STATUS_ORDER: OrderStatus[] = ['CREATED', 'IN_TRANSIT', 'DELIVERED', 'CANCELLED'];

export const EVENT_LABELS: Record<OrderEventType, string> = {
  CREATED: 'Pedido creado',
  ASSIGNED: 'Repartidor asignado',
  IN_TRANSIT: 'Despachado — en camino',
  DELIVERED: 'Entregado',
  CANCELLED: 'Cancelado',
  OTP_ISSUED: 'Código OTP generado',
};

export function isOpen(order: Pick<Order, 'status'>): boolean {
  return order.status === 'CREATED' || order.status === 'IN_TRANSIT';
}

export function fullAddress(order: Pick<Order, 'street' | 'neighborhood' | 'city'>): string {
  return [order.street, order.neighborhood, order.city].filter(Boolean).join(', ');
}

export function mapsUrl(order: Pick<Order, 'street' | 'neighborhood' | 'city'>): string {
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${fullAddress(order)}, Colombia`)}`;
}

export function wazeUrl(order: Pick<Order, 'street' | 'city'>): string {
  return `https://waze.com/ul?q=${encodeURIComponent(`${order.street}, ${order.city}`)}&navigate=yes`;
}

export function trackingUrl(code: string): string {
  return `${window.location.origin}/track/${code}`;
}

const TRACKING_IN_TEXT = /DF-[A-Z0-9]{8}/;

/** Extracts a DF-XXXXXXXX code from a raw QR payload (full URL or bare code). */
export function extractTrackingCode(raw: string): string | null {
  const match = raw.trim().toUpperCase().match(TRACKING_IN_TEXT);
  return match ? match[0] : null;
}

export const CITY_SUGGESTIONS = ['Cali', 'Jamundí', 'Palmira', 'Yumbo', 'Candelaria', 'Buga', 'Tuluá'];

export const CALI_NEIGHBORHOODS = [
  'Granada',
  'San Fernando',
  'El Peñón',
  'Ciudad Jardín',
  'Pance',
  'Limonar',
  'Tequendama',
  'San Antonio',
  'Versalles',
  'Santa Mónica',
  'El Ingenio',
  'Valle del Lili',
  'Capri',
  'La Flora',
  'Chipichape',
  'Alameda',
  'Junín',
  'Meléndez',
  'Caney',
  'Normandía',
];
