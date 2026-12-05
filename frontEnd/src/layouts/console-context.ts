import { useOutletContext } from 'react-router-dom';

export interface ConsoleContext {
  openNewOrder: () => void;
}

export function useConsole(): ConsoleContext {
  return useOutletContext<ConsoleContext>();
}

export const QUERY_KEYS = {
  stats: ['dashboard-stats'] as const,
  orders: ['orders'] as const,
  order: (id: string) => ['order', id] as const,
  couriers: ['users', 'COURIER'] as const,
  health: ['health'] as const,
  billing: ['billing'] as const,
};
