import { apiGet, apiRequest, apiSend } from '../lib/api';
import type {
  BillingSummary,
  CreateOrderPayload,
  CreateUserPayload,
  DashboardStats,
  IssuedOtp,
  MeResponse,
  Order,
  OrderListParams,
  OrderPage,
  OrderStatus,
  ProofDetail,
  PublicTracking,
  RegisterPayload,
  SessionResponse,
  SystemHealth,
  UpdateUserPayload,
  User,
  UserRole,
  Waybill,
} from '../types/api';

// ---------------------------------------------------------------- Auth
export function login(email: string, password: string): Promise<SessionResponse> {
  return apiSend<SessionResponse>('POST', '/api/v1/auth/login', { email, password }, { auth: false });
}

export function registerMerchant(payload: RegisterPayload): Promise<SessionResponse> {
  return apiSend<SessionResponse>('POST', '/api/v1/auth/register', payload, { auth: false });
}

export function fetchMe(): Promise<MeResponse> {
  return apiGet<MeResponse>('/api/v1/auth/me');
}

// ---------------------------------------------------------------- Orders
export async function listOrders(params: OrderListParams = {}, signal?: AbortSignal): Promise<OrderPage> {
  const { data, headers } = await apiRequest<Order[]>('/api/v1/orders', {
    query: {
      status: params.status,
      q: params.q?.trim() || undefined,
      courier_id: params.courier_id,
      limit: params.limit ?? 20,
      offset: params.offset ?? 0,
    },
    signal,
  });
  const totalHeader = headers.get('X-Total-Count');
  const total = totalHeader !== null ? Number(totalHeader) : data.length;
  return { items: data, total: Number.isFinite(total) ? total : data.length };
}

export function getOrder(orderId: string, signal?: AbortSignal): Promise<Order> {
  return apiGet<Order>(`/api/v1/orders/${orderId}`, { signal });
}

export function createOrder(payload: CreateOrderPayload): Promise<Order> {
  return apiSend<Order>('POST', '/api/v1/orders', payload);
}

export function updateOrderStatus(orderId: string, status: OrderStatus, note?: string): Promise<Order> {
  return apiSend<Order>('PATCH', `/api/v1/orders/${orderId}/status`, { status, note: note || undefined });
}

export function assignCourier(orderId: string, courierId: string): Promise<Order> {
  return apiSend<Order>('POST', `/api/v1/orders/${orderId}/assign`, { courier_id: courierId });
}

export function issueOtp(orderId: string): Promise<IssuedOtp> {
  return apiSend<IssuedOtp>('POST', `/api/v1/orders/${orderId}/otp`);
}

export function deliverOrder(
  orderId: string,
  proof: { signature_data?: string; otp_code?: string },
): Promise<Order> {
  return apiSend<Order>('POST', `/api/v1/orders/${orderId}/deliver`, proof);
}

export function getWaybill(orderId: string): Promise<Waybill> {
  return apiGet<Waybill>(`/api/v1/orders/${orderId}/waybill`);
}

export function getProof(orderId: string): Promise<ProofDetail> {
  return apiGet<ProofDetail>(`/api/v1/orders/${orderId}/proof`);
}

// ---------------------------------------------------------------- Users
export function listUsers(role?: UserRole): Promise<User[]> {
  return apiGet<User[]>('/api/v1/users', { query: { role } });
}

export function createUser(payload: CreateUserPayload): Promise<User> {
  return apiSend<User>('POST', '/api/v1/users', payload);
}

export function updateUser(userId: string, payload: UpdateUserPayload): Promise<User> {
  return apiSend<User>('PATCH', `/api/v1/users/${userId}`, payload);
}

// ---------------------------------------------------------------- Dashboard & system
export function getDashboardStats(): Promise<DashboardStats> {
  return apiGet<DashboardStats>('/api/v1/dashboard/stats');
}

export function getHealth(): Promise<SystemHealth> {
  return apiGet<SystemHealth>('/api/v1/health', { auth: false });
}

export function getBillingSummary(): Promise<BillingSummary> {
  return apiGet<BillingSummary>('/api/v1/admin/billing-summary');
}

// ---------------------------------------------------------------- Public tracking
export async function getPublicTracking(code: string, signal?: AbortSignal): Promise<PublicTracking> {
  const { data, headers } = await apiRequest<PublicTracking>(
    `/api/v1/public/track/${encodeURIComponent(code.trim().toUpperCase())}`,
    { auth: false, signal },
  );
  return { ...data, cache_status: headers.get('X-Cache') };
}
