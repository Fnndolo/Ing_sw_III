export type OrderStatus = 'CREATED' | 'IN_TRANSIT' | 'DELIVERED' | 'CANCELLED';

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

export interface Waybill {
  order_id: string;
  tenant_id: string;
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
