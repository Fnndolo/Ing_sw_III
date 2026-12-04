import type {
  CreateOrderPayload,
  IssuedOtp,
  Order,
  OrderStatus,
  PublicTracking,
  Waybill,
} from '../types/order';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchOrders(tenantId: string): Promise<Order[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/orders`, {
    headers: { 'X-Tenant-ID': tenantId },
  });
  return parseJson<Order[]>(res);
}

export async function createOrder(tenantId: string, payload: CreateOrderPayload): Promise<Order> {
  const res = await fetch(`${API_BASE_URL}/api/v1/orders`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant-ID': tenantId,
    },
    body: JSON.stringify(payload),
  });
  return parseJson<Order>(res);
}

export async function updateOrderStatus(
  tenantId: string,
  orderId: string,
  status: OrderStatus,
): Promise<Order> {
  const res = await fetch(`${API_BASE_URL}/api/v1/orders/${orderId}/status`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant-ID': tenantId,
    },
    body: JSON.stringify({ status }),
  });
  return parseJson<Order>(res);
}

export async function fetchWaybill(tenantId: string, orderId: string): Promise<Waybill> {
  const res = await fetch(`${API_BASE_URL}/api/v1/orders/${orderId}/waybill`, {
    headers: { 'X-Tenant-ID': tenantId },
  });
  return parseJson<Waybill>(res);
}

export async function issueOrderOtp(tenantId: string, orderId: string): Promise<IssuedOtp> {
  const res = await fetch(`${API_BASE_URL}/api/v1/orders/${orderId}/otp`, {
    method: 'POST',
    headers: { 'X-Tenant-ID': tenantId },
  });
  return parseJson<IssuedOtp>(res);
}

export async function deliverOrder(
  tenantId: string,
  orderId: string,
  payload: { signature_data?: string; otp_code?: string; courier_id?: string },
): Promise<Order> {
  const res = await fetch(`${API_BASE_URL}/api/v1/orders/${orderId}/deliver`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant-ID': tenantId,
    },
    body: JSON.stringify(payload),
  });
  return parseJson<Order>(res);
}

export async function fetchPublicTracking(trackingCode: string): Promise<PublicTracking> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/public/track/${encodeURIComponent(trackingCode.trim().toUpperCase())}`,
  );
  const data = await parseJson<PublicTracking>(res);
  return {
    ...data,
    cache_status: res.headers.get('X-Cache') ?? undefined,
  };
}
