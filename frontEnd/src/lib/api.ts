export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

/** Error raised for any non-2xx API answer, carrying a human-readable Spanish message. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

let authToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}

export function onUnauthorized(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

const FIELD_LABELS: Record<string, string> = {
  recipient_name: 'nombre del destinatario',
  recipient_phone: 'teléfono',
  recipient_email: 'correo',
  street: 'dirección',
  city: 'ciudad',
  neighborhood: 'barrio',
  reference: 'referencia',
  package_description: 'descripción del paquete',
  weight_kg: 'peso',
  email: 'correo',
  password: 'contraseña',
  full_name: 'nombre',
  business_name: 'nombre del comercio',
  tenant_id: 'identificador del comercio',
  phone: 'teléfono',
  otp_code: 'código OTP',
};

function describeDetail(detail: unknown, status: number): string {
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const fields = detail
      .map((item: { loc?: unknown[] }) => {
        const key = Array.isArray(item.loc) ? String(item.loc[item.loc.length - 1]) : '';
        return FIELD_LABELS[key] ?? key;
      })
      .filter(Boolean);
    const unique = [...new Set(fields)];
    return unique.length
      ? `Revisa estos campos: ${unique.join(', ')}.`
      : 'Algunos datos no son válidos.';
  }
  if (status >= 500) return 'El servidor tuvo un problema. Intenta de nuevo en unos segundos.';
  return `La solicitud falló (HTTP ${status}).`;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  query?: Record<string, string | number | undefined | null>;
  signal?: AbortSignal;
  auth?: boolean;
}

export interface ApiResponse<T> {
  data: T;
  headers: Headers;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<ApiResponse<T>> {
  const { method = 'GET', body, query, signal, auth = true } = options;
  const url = new URL(path, API_BASE_URL || window.location.origin);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value));
      }
    }
  }

  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && authToken) headers.Authorization = `Bearer ${authToken}`;

  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(0, 'No hay conexión con el servidor de DropFlow.');
  }

  if (!res.ok) {
    let detail: unknown = null;
    try {
      detail = ((await res.json()) as { detail?: unknown }).detail;
    } catch {
      detail = null;
    }
    if (res.status === 401 && auth && authToken && unauthorizedHandler) {
      unauthorizedHandler();
    }
    throw new ApiError(res.status, describeDetail(detail, res.status));
  }

  const data = res.status === 204 ? (undefined as T) : ((await res.json()) as T);
  return { data, headers: res.headers };
}

export async function apiGet<T>(path: string, options: Omit<RequestOptions, 'method' | 'body'> = {}): Promise<T> {
  return (await apiRequest<T>(path, options)).data;
}

export async function apiSend<T>(
  method: 'POST' | 'PATCH' | 'PUT' | 'DELETE',
  path: string,
  body?: unknown,
  options: Omit<RequestOptions, 'method' | 'body'> = {},
): Promise<T> {
  return (await apiRequest<T>(path, { ...options, method, body })).data;
}

export function errorMessage(err: unknown, fallback = 'Ocurrió un error inesperado.'): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}
