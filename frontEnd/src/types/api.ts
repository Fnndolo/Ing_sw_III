export type OrderStatus = 'CREATED' | 'IN_TRANSIT' | 'DELIVERED' | 'CANCELLED';
export type UserRole = 'ADMIN' | 'COURIER';
export type DeliveryMethod = 'SIGNATURE' | 'OTP';
export type OrderEventType =
  | 'CREATED'
  | 'ASSIGNED'
  | 'IN_TRANSIT'
  | 'DELIVERED'
  | 'CANCELLED'
  | 'OTP_ISSUED';

export interface User {
  id: string;
  tenant_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  phone: string | null;
  is_active: boolean;
  created_at: string;
}

export interface SessionUser extends User {
  business_name: string;
}

export interface SessionResponse {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: SessionUser;
}

export interface MeResponse {
  subject: string;
  tenant_id: string;
  role: UserRole;
  user: SessionUser | null;
}

export interface RegisterPayload {
  business_name: string;
  tenant_id: string;
  full_name: string;
  email: string;
  password: string;
  phone?: string;
}

export interface CreateUserPayload {
  full_name: string;
  email: string;
  password: string;
  phone?: string;
  role?: UserRole;
}

export interface UpdateUserPayload {
  full_name?: string;
  phone?: string;
  is_active?: boolean;
}

export interface OrderEvent {
  id: string;
  event_type: OrderEventType;
  occurred_at: string;
  actor: string | null;
  detail: string;
}

export interface DeliveryProof {
  method: DeliveryMethod;
  courier_id: string;
  courier_name: string | null;
  verified_at: string;
  has_signature: boolean;
}

export interface Order {
  id: string;
  tenant_id: string;
  tracking_code: string;
  status: OrderStatus;
  recipient_name: string;
  recipient_phone: string;
  recipient_email: string | null;
  street: string;
  city: string;
  neighborhood: string;
  reference: string;
  package_description: string;
  weight_kg: number;
  created_at: string;
  updated_at: string;
  assigned_courier_id: string | null;
  assigned_courier_name: string | null;
  delivery_proof: DeliveryProof | null;
  events: OrderEvent[];
}

export interface CreateOrderPayload {
  recipient_name: string;
  recipient_phone: string;
  recipient_email?: string;
  street: string;
  city: string;
  neighborhood?: string;
  reference?: string;
  package_description: string;
  weight_kg: number;
}

export interface OrderListParams {
  status?: OrderStatus;
  q?: string;
  courier_id?: string;
  limit?: number;
  offset?: number;
}

export interface OrderPage {
  items: Order[];
  total: number;
}

export interface ProofDetail {
  method: DeliveryMethod;
  courier_id: string;
  courier_name: string | null;
  verified_at: string;
  signature_data: string | null;
}

export interface Waybill {
  order_id: string;
  tenant_id: string;
  business_name?: string;
  tracking_code: string;
  tracking_url: string;
  recipient_name: string;
  recipient_phone: string;
  delivery_address: string;
  package_description: string;
  weight_kg: number;
  qr_svg: string;
  qr_data_uri: string;
}

export interface IssuedOtp {
  order_id: string;
  tracking_code: string;
  otp_code: string;
  expires_at: string;
}

export interface DailyPoint {
  date: string;
  created: number;
  delivered: number;
}

export interface CourierStat {
  courier_id: string;
  full_name: string;
  is_active: boolean;
  assigned_open: number;
  delivered_total: number;
  delivered_today: number;
}

export interface DashboardStats {
  generated_at: string;
  totals: {
    all: number;
    created: number;
    in_transit: number;
    delivered: number;
    cancelled: number;
  };
  today: { created: number; delivered: number };
  success_rate: number | null;
  avg_delivery_minutes: number | null;
  unassigned_open: number;
  daily: DailyPoint[];
  top_cities: { city: string; count: number }[];
  top_neighborhoods?: { neighborhood: string; count: number }[];
  couriers: CourierStat[];
}

export interface PublicTrackingEvent {
  event_type: OrderEventType;
  occurred_at: string;
}

export interface PublicTracking {
  tracking_code: string;
  status: OrderStatus;
  city: string;
  neighborhood: string;
  package_description: string;
  updated_at: string;
  created_at?: string;
  business_name?: string;
  events?: PublicTrackingEvent[];
  cache_status?: string | null;
}

export interface DependencyHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  detail: string;
}

export interface SystemHealth {
  service: string;
  version: string;
  environment: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  checked_at: string;
  dependencies: DependencyHealth[];
}

export interface BillingSummary {
  tenant_id: string;
  plan: string;
  monthly_fee_cop: number;
  status: string;
}
