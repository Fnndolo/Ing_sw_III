import { useQuery } from '@tanstack/react-query';
import { listOrders } from '../../services/dropflow';
import type { Order } from '../../types/api';

export const COURIER_ROUTE_KEY = ['orders', 'courier-route'] as const;

const dayFmt = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' });

export function colombianDay(iso: string | Date): string {
  return dayFmt.format(typeof iso === 'string' ? new Date(iso) : iso);
}

export interface CourierRoute {
  inTransit: Order[];
  pending: Order[];
  deliveredToday: Order[];
  all: Order[];
}

/** The API scopes COURIER tokens to their own assigned orders, so this is "my route". */
export function useCourierRoute() {
  return useQuery({
    queryKey: COURIER_ROUTE_KEY,
    queryFn: async (): Promise<CourierRoute> => {
      const page = await listOrders({ limit: 200 });
      const today = colombianDay(new Date());
      const byOldest = (a: Order, b: Order) => a.created_at.localeCompare(b.created_at);
      return {
        all: page.items,
        inTransit: page.items.filter((o) => o.status === 'IN_TRANSIT').sort(byOldest),
        pending: page.items.filter((o) => o.status === 'CREATED').sort(byOldest),
        deliveredToday: page.items
          .filter((o) => o.status === 'DELIVERED' && colombianDay(o.delivery_proof?.verified_at ?? o.updated_at) === today)
          .sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
      };
    },
    refetchInterval: 30_000,
  });
}
