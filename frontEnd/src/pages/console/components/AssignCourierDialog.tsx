import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, UserPlus } from 'lucide-react';
import { Modal } from '../../../components/ui/Overlay';
import { Button } from '../../../components/ui/Button';
import { Avatar, EmptyState, Skeleton } from '../../../components/ui/Feedback';
import { useToast } from '../../../components/ui/toast-context';
import { QUERY_KEYS } from '../../../layouts/console-context';
import { errorMessage } from '../../../lib/api';
import { cn } from '../../../lib/cn';
import { assignCourier, getDashboardStats, listUsers } from '../../../services/dropflow';
import type { Order } from '../../../types/api';

interface AssignCourierDialogProps {
  order: Pick<Order, 'id' | 'tracking_code' | 'assigned_courier_id' | 'recipient_name' | 'neighborhood' | 'city'> | null;
  onClose: () => void;
}

export function AssignCourierDialog({ order, onClose }: AssignCourierDialogProps) {
  const [selected, setSelected] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const toast = useToast();
  const open = order !== null;

  const couriers = useQuery({ queryKey: QUERY_KEYS.couriers, queryFn: () => listUsers('COURIER'), enabled: open });
  const stats = useQuery({ queryKey: QUERY_KEYS.stats, queryFn: getDashboardStats, enabled: open });
  const load = new Map((stats.data?.couriers ?? []).map((c) => [c.courier_id, c]));
  const active = (couriers.data ?? []).filter((c) => c.is_active);
  const current = selected ?? order?.assigned_courier_id ?? null;

  const mutation = useMutation({
    mutationFn: (courierId: string) => assignCourier(order!.id, courierId),
    onSuccess: (updated) => {
      queryClient.setQueryData(QUERY_KEYS.order(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.orders });
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      toast.success('Repartidor asignado', `${updated.assigned_courier_name ?? 'El repartidor'} verá ${updated.tracking_code} en su ruta.`);
      setSelected(null);
      onClose();
    },
    onError: (err) => toast.error('No se pudo asignar', errorMessage(err)),
  });

  function handleClose() {
    setSelected(null);
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      locked={mutation.isPending}
      title={order?.assigned_courier_id ? 'Reasignar repartidor' : 'Asignar repartidor'}
      description={order ? `${order.tracking_code} · ${order.recipient_name}${order.neighborhood ? ` · ${order.neighborhood}` : ''}` : undefined}
      footer={
        <>
          <Button variant="secondary" onClick={handleClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button
            icon={UserPlus}
            disabled={!current || current === order?.assigned_courier_id}
            loading={mutation.isPending}
            onClick={() => current && mutation.mutate(current)}
          >
            Asignar
          </Button>
        </>
      }
    >
      {couriers.isLoading ? (
        <div className="space-y-2">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : active.length === 0 ? (
        <EmptyState
          compact
          icon={UserPlus}
          title="No hay repartidores activos"
          description="Crea al menos un repartidor para poder asignarle entregas."
          action={
            <Link to="/app/repartidores" onClick={handleClose} className="text-sm font-semibold text-brand-600 hover:text-brand-700">
              Ir a Repartidores →
            </Link>
          }
        />
      ) : (
        <ul className="space-y-2" role="radiogroup" aria-label="Repartidores disponibles">
          {active.map((courier) => {
            const stat = load.get(courier.id);
            const checked = current === courier.id;
            return (
              <li key={courier.id}>
                <button
                  type="button"
                  role="radio"
                  aria-checked={checked}
                  onClick={() => setSelected(courier.id)}
                  className={cn(
                    'flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left ring-1 transition',
                    checked ? 'bg-brand-50/60 ring-2 ring-brand-500' : 'ring-slate-200 hover:bg-slate-50',
                  )}
                >
                  <Avatar name={courier.full_name} />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-slate-900">
                      {courier.full_name}
                      {courier.id === order?.assigned_courier_id && (
                        <span className="ml-2 text-xs font-medium text-slate-500">(actual)</span>
                      )}
                    </p>
                    <p className="text-xs text-slate-500">
                      {stat
                        ? `${stat.assigned_open} entregas abiertas · ${stat.delivered_today} entregadas hoy`
                        : courier.phone ?? courier.email}
                    </p>
                  </div>
                  <span
                    className={cn(
                      'flex h-5 w-5 items-center justify-center rounded-full ring-1',
                      checked ? 'bg-brand-600 text-white ring-brand-600' : 'ring-slate-300',
                    )}
                  >
                    {checked && <Check className="h-3.5 w-3.5" />}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </Modal>
  );
}
