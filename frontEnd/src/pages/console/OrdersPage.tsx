import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  Link2,
  MoreHorizontal,
  PackagePlus,
  PackageSearch,
  Printer,
  Search,
  UserPlus,
  X,
} from 'lucide-react';
import { Card, PageHeader, StatusBadge } from '../../components/common';
import { Button } from '../../components/ui/Button';
import { Avatar, EmptyState, ErrorState, Skeleton } from '../../components/ui/Feedback';
import { Segmented, Select } from '../../components/ui/Form';
import { useToast } from '../../components/ui/toast-context';
import { QUERY_KEYS, useConsole } from '../../layouts/console-context';
import { errorMessage } from '../../lib/api';
import { cn } from '../../lib/cn';
import { formatDateTime, formatPhone, formatRelative } from '../../lib/format';
import { STATUS_META, isOpen, trackingUrl } from '../../lib/orders';
import { getDashboardStats, listOrders, listUsers } from '../../services/dropflow';
import type { Order, OrderStatus } from '../../types/api';
import { AssignCourierDialog } from './components/AssignCourierDialog';
import { WaybillDialog } from './components/WaybillDialog';

const PAGE_SIZE = 20;
type StatusFilter = 'ALL' | OrderStatus;

function RowMenu({
  order,
  onWaybill,
  onAssign,
}: {
  order: Order;
  onWaybill: () => void;
  onAssign: () => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();
  const toast = useToast();

  useEffect(() => {
    if (!open) return undefined;
    function onDown(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [open]);

  const items = [
    { label: 'Ver detalle', icon: Eye, action: () => navigate(`/app/pedidos/${order.id}`) },
    { label: 'Imprimir guía', icon: Printer, action: onWaybill },
    ...(isOpen(order)
      ? [{ label: order.assigned_courier_id ? 'Reasignar repartidor' : 'Asignar repartidor', icon: UserPlus, action: onAssign }]
      : []),
    {
      label: 'Copiar enlace de rastreo',
      icon: Link2,
      action: () => {
        void navigator.clipboard?.writeText(trackingUrl(order.tracking_code));
        toast.success('Enlace copiado', 'Compártelo con tu cliente para que siga su envío.');
      },
    },
  ];

  return (
    <div ref={ref} className="relative" onClick={(e) => e.stopPropagation()}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
        aria-label={`Acciones para ${order.tracking_code}`}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <MoreHorizontal className="h-4 w-4" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-56 animate-slide-up rounded-xl bg-white p-1.5 shadow-pop ring-1 ring-slate-200">
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                item.action();
              }}
              className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-50"
            >
              <item.icon className="h-4 w-4 text-slate-400" />
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function CourierCell({ order }: { order: Order }) {
  if (order.assigned_courier_name) {
    return (
      <span className="flex items-center gap-2">
        <Avatar name={order.assigned_courier_name} size="sm" />
        <span className="truncate text-sm text-slate-700">{order.assigned_courier_name}</span>
      </span>
    );
  }
  if (!isOpen(order)) return <span className="text-sm text-slate-400">—</span>;
  return (
    <span className="inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-inset ring-amber-600/20">
      Sin asignar
    </span>
  );
}

function csvCell(value: string | number | null | undefined): string {
  const text = value === null || value === undefined ? '' : String(value);
  return /[";\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export default function OrdersPage() {
  const { openNewOrder } = useConsole();
  const navigate = useNavigate();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const status = (params.get('status') as OrderStatus | null) ?? undefined;
  const q = params.get('q') ?? '';
  const courierId = params.get('repartidor') ?? '';
  const page = Math.max(1, Number(params.get('pagina') ?? '1') || 1);

  const [searchInput, setSearchInput] = useState(q);
  const [waybillOrder, setWaybillOrder] = useState<Order | null>(null);
  const [assignOrder, setAssignOrder] = useState<Order | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => setSearchInput(q), [q]);

  function patchParams(patch: Record<string, string | undefined>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!('pagina' in patch)) next.delete('pagina');
    setParams(next, { replace: true });
  }

  useEffect(() => {
    if (searchInput.trim() === q) return undefined;
    const timer = window.setTimeout(() => patchParams({ q: searchInput.trim() || undefined }), 350);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchInput]);

  const filters = { status, q, courier_id: courierId || undefined };
  const orders = useQuery({
    queryKey: [...QUERY_KEYS.orders, 'list', filters, page],
    queryFn: ({ signal }) => listOrders({ ...filters, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE }, signal),
    placeholderData: keepPreviousData,
    refetchInterval: 30_000,
  });
  const stats = useQuery({ queryKey: QUERY_KEYS.stats, queryFn: getDashboardStats });
  const couriers = useQuery({ queryKey: QUERY_KEYS.couriers, queryFn: () => listUsers('COURIER') });

  const totals = stats.data?.totals;
  const tabs: { value: StatusFilter; label: string; count?: number }[] = [
    { value: 'ALL', label: 'Todos', count: totals?.all },
    { value: 'CREATED', label: STATUS_META.CREATED.label + 's', count: totals?.created },
    { value: 'IN_TRANSIT', label: STATUS_META.IN_TRANSIT.label, count: totals?.in_transit },
    { value: 'DELIVERED', label: STATUS_META.DELIVERED.label + 's', count: totals?.delivered },
    { value: 'CANCELLED', label: STATUS_META.CANCELLED.label + 's', count: totals?.cancelled },
  ];

  const total = orders.data?.total ?? 0;
  const items = orders.data?.items ?? [];
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const from = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const to = Math.min(page * PAGE_SIZE, total);
  const hasFilters = Boolean(status || q || courierId);

  async function exportCsv() {
    setExporting(true);
    try {
      const all: Order[] = [];
      for (let offset = 0; offset < 5000; offset += 200) {
        const chunk = await listOrders({ ...filters, limit: 200, offset });
        all.push(...chunk.items);
        if (chunk.items.length < 200 || all.length >= chunk.total) break;
      }
      const header = ['Guía', 'Estado', 'Destinatario', 'Teléfono', 'Correo', 'Dirección', 'Barrio', 'Ciudad', 'Paquete', 'Peso (kg)', 'Repartidor', 'Creado', 'Actualizado'];
      const rows = all.map((o) => [
        o.tracking_code,
        STATUS_META[o.status].label,
        o.recipient_name,
        o.recipient_phone,
        o.recipient_email,
        o.street,
        o.neighborhood,
        o.city,
        o.package_description,
        String(o.weight_kg).replace('.', ','),
        o.assigned_courier_name,
        formatDateTime(o.created_at),
        formatDateTime(o.updated_at),
      ]);
      const csv = '﻿' + [header, ...rows].map((r) => r.map(csvCell).join(';')).join('\r\n');
      const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = `dropflow-pedidos-${new Date().toISOString().slice(0, 10)}.csv`;
      link.click();
      URL.revokeObjectURL(url);
      toast.success('Exportación lista', `${all.length} pedidos exportados a CSV.`);
    } catch (err) {
      toast.error('No se pudo exportar', errorMessage(err));
    } finally {
      setExporting(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Pedidos"
        description="Gestiona despachos, asigna repartidores y sigue cada entrega."
        actions={
          <>
            <Button variant="secondary" icon={Download} onClick={() => void exportCsv()} loading={exporting} disabled={total === 0}>
              Exportar CSV
            </Button>
            <Button icon={PackagePlus} onClick={openNewOrder}>
              Nuevo pedido
            </Button>
          </>
        }
      />

      <Card>
        <div className="flex flex-col gap-3 border-b border-slate-100 p-3">
          <Segmented<StatusFilter>
            ariaLabel="Filtrar por estado"
            value={status ?? 'ALL'}
            onChange={(v) => patchParams({ status: v === 'ALL' ? undefined : v })}
            options={tabs}
            className="self-start rounded-xl bg-slate-100/80 p-1 max-w-full"
          />
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="relative sm:max-w-md sm:flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Guía, cliente, teléfono, barrio…"
                aria-label="Buscar pedidos"
                className="h-10 w-full rounded-lg border-0 bg-white pl-9 pr-9 text-sm shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600"
              />
              {searchInput && (
                <button
                  type="button"
                  onClick={() => setSearchInput('')}
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-600"
                  aria-label="Limpiar búsqueda"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
            <Select
              aria-label="Filtrar por repartidor"
              value={courierId}
              onChange={(e) => patchParams({ repartidor: e.target.value || undefined })}
              className="sm:w-60"
            >
              <option value="">Todos los repartidores</option>
              {(couriers.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name}
                  {c.is_active ? '' : ' (inactivo)'}
                </option>
              ))}
            </Select>
            {(status || q || courierId) && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  patchParams({ status: undefined, q: undefined, repartidor: undefined });
                }}
                className="inline-flex h-10 items-center gap-1.5 self-start rounded-lg px-3 text-sm font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800 sm:self-auto"
              >
                <X className="h-4 w-4" /> Limpiar filtros
              </button>
            )}
            <p className="text-sm text-slate-500 sm:ml-auto" aria-live="polite">
              {orders.data ? `${orders.data.total.toLocaleString('es-CO')} ${orders.data.total === 1 ? 'pedido' : 'pedidos'}` : ''}
            </p>
          </div>
        </div>

        {orders.isError ? (
          <div className="p-6">
            <ErrorState message={errorMessage(orders.error)} onRetry={() => void orders.refetch()} />
          </div>
        ) : orders.isLoading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 8 }, (_, i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        ) : items.length === 0 ? (
          hasFilters ? (
            <EmptyState
              icon={PackageSearch}
              title="Sin resultados"
              description="Ningún pedido coincide con los filtros. Prueba con otra búsqueda o estado."
              action={
                <Button variant="secondary" onClick={() => setParams({}, { replace: true })}>
                  Quitar filtros
                </Button>
              }
            />
          ) : (
            <EmptyState
              icon={PackagePlus}
              title="Aún no hay pedidos"
              description="Crea tu primer pedido y DropFlow generará su guía con QR."
              action={<Button onClick={openNewOrder}>Crear pedido</Button>}
            />
          )
        ) : (
          <>
            <div className={cn('hidden overflow-x-auto md:block', orders.isPlaceholderData && 'opacity-60')}>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-left text-xs font-medium text-slate-500">
                    <th className="py-3 pl-5 pr-3 font-medium">Guía</th>
                    <th className="px-3 py-3 font-medium">Destinatario</th>
                    <th className="px-3 py-3 font-medium">Destino</th>
                    <th className="px-3 py-3 font-medium">Repartidor</th>
                    <th className="px-3 py-3 font-medium">Estado</th>
                    <th className="px-3 py-3 font-medium">Actualizado</th>
                    <th className="py-3 pl-3 pr-5">
                      <span className="sr-only">Acciones</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((order) => (
                    <tr
                      key={order.id}
                      onClick={() => navigate(`/app/pedidos/${order.id}`)}
                      className="cursor-pointer transition-colors hover:bg-slate-50/80"
                    >
                      <td className="py-3 pl-5 pr-3">
                        <Link
                          to={`/app/pedidos/${order.id}`}
                          onClick={(e) => e.stopPropagation()}
                          className="font-mono text-[13px] font-semibold text-slate-900 hover:text-brand-600"
                        >
                          {order.tracking_code}
                        </Link>
                      </td>
                      <td className="max-w-[200px] px-3 py-3">
                        <p className="truncate font-medium text-slate-900">{order.recipient_name}</p>
                        <p className="text-xs text-slate-500">{formatPhone(order.recipient_phone)}</p>
                      </td>
                      <td className="max-w-[220px] px-3 py-3">
                        <p className="truncate text-slate-700">{order.street}</p>
                        <p className="truncate text-xs text-slate-500">{[order.neighborhood, order.city].filter(Boolean).join(', ')}</p>
                      </td>
                      <td className="max-w-[180px] px-3 py-3">
                        <CourierCell order={order} />
                      </td>
                      <td className="px-3 py-3">
                        <StatusBadge status={order.status} />
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-xs text-slate-500" title={formatDateTime(order.updated_at)}>
                        {formatRelative(order.updated_at)}
                      </td>
                      <td className="py-3 pl-3 pr-5 text-right">
                        <div className="flex items-center justify-end gap-1">
                          {isOpen(order) && !order.assigned_courier_id && (
                            <Button
                              size="xs"
                              variant="secondary"
                              onClick={(e) => {
                                e.stopPropagation();
                                setAssignOrder(order);
                              }}
                            >
                              Asignar
                            </Button>
                          )}
                          <RowMenu order={order} onWaybill={() => setWaybillOrder(order)} onAssign={() => setAssignOrder(order)} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <ul className="divide-y divide-slate-100 md:hidden">
              {items.map((order) => (
                <li key={order.id}>
                  <Link to={`/app/pedidos/${order.id}`} className="block px-4 py-3.5 active:bg-slate-50">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[13px] font-semibold text-slate-900">{order.tracking_code}</span>
                      <StatusBadge status={order.status} />
                    </div>
                    <p className="mt-1 font-medium text-slate-900">{order.recipient_name}</p>
                    <p className="truncate text-xs text-slate-500">
                      {[order.neighborhood, order.city].filter(Boolean).join(', ')} · {formatRelative(order.updated_at)}
                    </p>
                    <div className="mt-2">
                      <CourierCell order={order} />
                    </div>
                  </Link>
                </li>
              ))}
            </ul>

            <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-5 py-3 text-sm">
              <p className="text-slate-500">
                Mostrando <span className="tabular font-medium text-slate-900">{from}</span>–
                <span className="tabular font-medium text-slate-900">{to}</span> de{' '}
                <span className="tabular font-medium text-slate-900">{total}</span>
              </p>
              <div className="flex items-center gap-1">
                <Button
                  size="sm"
                  variant="secondary"
                  icon={ChevronLeft}
                  disabled={page <= 1}
                  onClick={() => patchParams({ pagina: page - 1 > 1 ? String(page - 1) : undefined })}
                >
                  <span className="hidden sm:inline">Anterior</span>
                </Button>
                <span className="tabular px-2 text-xs text-slate-500">
                  {page} / {pageCount}
                </span>
                <Button
                  size="sm"
                  variant="secondary"
                  iconRight={ChevronRight}
                  disabled={page >= pageCount}
                  onClick={() => patchParams({ pagina: String(page + 1) })}
                >
                  <span className="hidden sm:inline">Siguiente</span>
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      <WaybillDialog order={waybillOrder} onClose={() => setWaybillOrder(null)} />
      <AssignCourierDialog order={assignOrder} onClose={() => setAssignOrder(null)} />
    </>
  );
}
