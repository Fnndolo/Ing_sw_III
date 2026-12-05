import { useState, type ComponentType, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  MapPinned,
  Package,
  PackagePlus,
  Printer,
  Table2,
  BarChart3,
  Truck,
  UserPlus,
  Users,
} from 'lucide-react';
import { useAuth } from '../../auth/auth-context';
import { Card, CardHeader, PageHeader, StatusBadge } from '../../components/common';
import { DailyChart, DailyLegend } from '../../components/charts/DailyChart';
import { RankBars } from '../../components/charts/RankBars';
import { Sparkline } from '../../components/charts/Sparkline';
import { StatusBar } from '../../components/charts/StatusBar';
import { Button, ButtonLink } from '../../components/ui/Button';
import { Avatar, EmptyState, ErrorState, Skeleton } from '../../components/ui/Feedback';
import { QUERY_KEYS, useConsole } from '../../layouts/console-context';
import { errorMessage } from '../../lib/api';
import { firstName, formatDuration, formatLongDate, formatNumber, formatPercent, formatRelative, greeting } from '../../lib/format';
import { getDashboardStats, listOrders } from '../../services/dropflow';
import type { DashboardStats, Order } from '../../types/api';
import { AssignCourierDialog } from './components/AssignCourierDialog';

interface StatTileProps {
  label: string;
  value: string;
  icon: ComponentType<{ className?: string }>;
  hint: ReactNode;
  trend?: number[];
}

function StatTile({ label, value, icon: Icon, hint, trend }: StatTileProps) {
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between">
        <p className="text-[13px] font-medium text-slate-500">{label}</p>
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-50 text-slate-500 ring-1 ring-slate-200/70">
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div className="mt-3 flex items-end justify-between gap-2">
        <p className="text-3xl font-semibold tracking-tight text-slate-900">{value}</p>
        {trend && <Sparkline values={trend} className="mb-1" />}
      </div>
      <p className="mt-1.5 text-[13px] text-slate-500">{hint}</p>
    </Card>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-[136px] rounded-xl" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Skeleton className="h-[340px] rounded-xl xl:col-span-2" />
        <Skeleton className="h-[340px] rounded-xl" />
      </div>
    </div>
  );
}

function Onboarding() {
  const { openNewOrder } = useConsole();
  const steps = [
    {
      icon: PackagePlus,
      title: 'Crea tu primer pedido',
      text: 'Registra destinatario, dirección y paquete. DropFlow genera la guía con QR al instante.',
      action: <Button size="sm" onClick={openNewOrder}>Crear pedido</Button>,
    },
    {
      icon: UserPlus,
      title: 'Agrega a tus repartidores',
      text: 'Cada repartidor entra desde su celular y ve solo las entregas que le asignes.',
      action: (
        <ButtonLink size="sm" variant="secondary" to="/app/repartidores">
          Agregar repartidores
        </ButtonLink>
      ),
    },
    {
      icon: Printer,
      title: 'Imprime la guía y comparte el rastreo',
      text: 'Pega la etiqueta en el paquete; tu cliente sigue el envío en tiempo real sin crear cuenta.',
      action: null,
    },
  ];
  return (
    <Card className="overflow-hidden">
      <div className="border-b border-slate-100 bg-gradient-to-r from-brand-50 to-white px-6 py-5">
        <h2 className="text-lg font-semibold text-slate-900">Pon en marcha tu operación de entregas</h2>
        <p className="mt-1 text-sm text-slate-600">Tres pasos y tu comercio queda despachando con trazabilidad completa.</p>
      </div>
      <ol className="grid grid-cols-1 gap-px bg-slate-100 md:grid-cols-3">
        {steps.map((step, idx) => (
          <li key={step.title} className="flex flex-col bg-white p-6">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
                <step.icon className="h-[18px] w-[18px]" />
              </span>
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Paso {idx + 1}</span>
            </div>
            <h3 className="mt-4 text-sm font-semibold text-slate-900">{step.title}</h3>
            <p className="mt-1 flex-1 text-sm text-slate-500">{step.text}</p>
            {step.action && <div className="mt-4">{step.action}</div>}
          </li>
        ))}
      </ol>
    </Card>
  );
}

function NeedsAttention({ onAssign }: { onAssign: (order: Order) => void }) {
  const open = useQuery({
    queryKey: [...QUERY_KEYS.orders, 'needs-attention'],
    queryFn: async () => {
      const [created, transit] = await Promise.all([
        listOrders({ status: 'CREATED', limit: 100 }),
        listOrders({ status: 'IN_TRANSIT', limit: 100 }),
      ]);
      return [...created.items, ...transit.items]
        .filter((o) => !o.assigned_courier_id)
        .sort((a, b) => a.created_at.localeCompare(b.created_at));
    },
    refetchInterval: 30_000,
  });
  const items = open.data ?? [];

  return (
    <Card>
      <CardHeader
        title="Requieren atención"
        description="Pedidos abiertos sin repartidor asignado, del más antiguo al más reciente."
        action={
          items.length > 0 && (
            <span className="tabular rounded-full bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-amber-600/20">
              {items.length}
            </span>
          )
        }
      />
      <div className="px-2 pb-2 pt-3">
        {open.isLoading ? (
          <div className="space-y-2 px-3 pb-3">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <EmptyState compact icon={CheckCircle2} title="Todo asignado" description="Cada pedido abierto ya tiene repartidor." />
        ) : (
          <ul className="divide-y divide-slate-100">
            {items.slice(0, 5).map((order) => (
              <li key={order.id} className="flex items-center gap-3 rounded-lg px-3 py-2.5 hover:bg-slate-50">
                <div className="min-w-0 flex-1">
                  <Link to={`/app/pedidos/${order.id}`} className="font-mono text-[13px] font-semibold text-slate-900 hover:text-brand-600">
                    {order.tracking_code}
                  </Link>
                  <p className="truncate text-xs text-slate-500">
                    {order.recipient_name} · {order.neighborhood || order.city} · {formatRelative(order.created_at)}
                  </p>
                </div>
                <StatusBadge status={order.status} className="hidden sm:inline-flex" />
                <Button size="xs" variant="secondary" icon={UserPlus} onClick={() => onAssign(order)}>
                  Asignar
                </Button>
              </li>
            ))}
          </ul>
        )}
        {items.length > 5 && (
          <Link
            to="/app/pedidos?status=CREATED"
            className="mx-3 mb-2 mt-1 flex items-center gap-1 text-[13px] font-semibold text-brand-600 hover:text-brand-700"
          >
            Ver los {items.length} pedidos <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
    </Card>
  );
}

function CouriersToday({ stats }: { stats: DashboardStats }) {
  const couriers = [...stats.couriers].sort((a, b) => b.delivered_today - a.delivered_today || b.assigned_open - a.assigned_open);
  return (
    <Card>
      <CardHeader
        title="Repartidores hoy"
        description="Carga abierta y entregas certificadas en el día."
        action={
          <Link to="/app/repartidores" className="text-[13px] font-semibold text-brand-600 hover:text-brand-700">
            Gestionar
          </Link>
        }
      />
      <div className="px-5 pb-4 pt-2">
        {couriers.length === 0 ? (
          <EmptyState compact icon={Users} title="Sin repartidores" description="Agrega repartidores para asignarles entregas." />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="py-2 font-medium">Repartidor</th>
                <th className="py-2 text-right font-medium">Abiertas</th>
                <th className="py-2 text-right font-medium">Hoy</th>
                <th className="hidden py-2 text-right font-medium sm:table-cell">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {couriers.map((c) => (
                <tr key={c.courier_id}>
                  <td className="py-2.5">
                    <div className="flex items-center gap-2.5">
                      <Avatar name={c.full_name} size="sm" />
                      <span className="font-medium text-slate-800">{c.full_name}</span>
                      {!c.is_active && <span className="text-xs text-slate-400">(inactivo)</span>}
                    </div>
                  </td>
                  <td className="tabular py-2.5 text-right text-slate-700">{c.assigned_open}</td>
                  <td className="tabular py-2.5 text-right font-semibold text-slate-900">{c.delivered_today}</td>
                  <td className="tabular hidden py-2.5 text-right text-slate-500 sm:table-cell">{c.delivered_total}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Card>
  );
}

function RecentOrders() {
  const recent = useQuery({
    queryKey: [...QUERY_KEYS.orders, 'recent'],
    queryFn: () => listOrders({ limit: 6 }),
    refetchInterval: 30_000,
  });
  return (
    <Card>
      <CardHeader
        title="Actividad reciente"
        action={
          <Link to="/app/pedidos" className="text-[13px] font-semibold text-brand-600 hover:text-brand-700">
            Ver todos
          </Link>
        }
      />
      <ul className="mt-2 divide-y divide-slate-100 px-2 pb-2">
        {recent.isLoading
          ? [0, 1, 2, 3].map((i) => (
              <li key={i} className="px-3 py-3">
                <Skeleton className="h-9" />
              </li>
            ))
          : (recent.data?.items ?? []).map((order) => (
              <li key={order.id}>
                <Link to={`/app/pedidos/${order.id}`} className="flex items-center gap-3 rounded-lg px-3 py-2.5 hover:bg-slate-50">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-50 text-slate-500 ring-1 ring-slate-200/70">
                    <Package className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">{order.recipient_name}</p>
                    <p className="truncate text-xs text-slate-500">
                      <span className="font-mono">{order.tracking_code}</span> · {formatRelative(order.updated_at)}
                    </p>
                  </div>
                  <StatusBadge status={order.status} />
                </Link>
              </li>
            ))}
      </ul>
    </Card>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { openNewOrder } = useConsole();
  const [showTable, setShowTable] = useState(false);
  const [assignTarget, setAssignTarget] = useState<Order | null>(null);
  const stats = useQuery({ queryKey: QUERY_KEYS.stats, queryFn: getDashboardStats, refetchInterval: 30_000 });

  const header = (
    <PageHeader
      eyebrow={formatLongDate()}
      title={`${greeting()}, ${firstName(user?.full_name ?? '')}`}
      description={`Así va la operación de ${user?.business_name ?? 'tu comercio'}.`}
      actions={
        <>
          <ButtonLink to="/app/pedidos" variant="secondary" icon={Package}>
            Ver pedidos
          </ButtonLink>
          <Button icon={PackagePlus} onClick={openNewOrder}>
            Nuevo pedido
          </Button>
        </>
      }
    />
  );

  if (stats.isLoading) {
    return (
      <>
        {header}
        <DashboardSkeleton />
      </>
    );
  }
  if (stats.isError || !stats.data) {
    return (
      <>
        {header}
        <ErrorState message={errorMessage(stats.error)} onRetry={() => void stats.refetch()} />
      </>
    );
  }

  const s = stats.data;
  const neighborhoods = s.top_neighborhoods ?? [];
  const zones =
    neighborhoods.length >= 2
      ? { byNeighborhood: true, items: neighborhoods.map((n) => ({ label: n.neighborhood, value: n.count })) }
      : { byNeighborhood: false, items: s.top_cities.map((c) => ({ label: c.city, value: c.count })) };
  const counts = {
    CREATED: s.totals.created,
    IN_TRANSIT: s.totals.in_transit,
    DELIVERED: s.totals.delivered,
    CANCELLED: s.totals.cancelled,
  };

  return (
    <>
      {header}

      {s.totals.all === 0 ? (
        <Onboarding />
      ) : (
        <div className="space-y-6">
          {s.unassigned_open > 0 && (
            <div className="flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 sm:flex-row sm:items-center">
              <AlertTriangle className="h-5 w-5 shrink-0 text-amber-600" aria-hidden />
              <p className="flex-1 text-sm text-amber-900">
                <span className="font-semibold">
                  {s.unassigned_open} {s.unassigned_open === 1 ? 'pedido abierto no tiene' : 'pedidos abiertos no tienen'} repartidor.
                </span>{' '}
                Asígnalos para que aparezcan en la ruta del día.
              </p>
              <a href="#atencion" className="text-sm font-semibold text-amber-900 underline-offset-2 hover:underline">
                Revisar
              </a>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile
              label="Pedidos creados hoy"
              value={formatNumber(s.today.created)}
              icon={PackagePlus}
              hint={`${formatNumber(s.totals.all)} pedidos en total`}
              trend={s.daily.map((d) => d.created)}
            />
            <StatTile
              label="En camino"
              value={formatNumber(s.totals.in_transit)}
              icon={Truck}
              hint={`${formatNumber(s.totals.created)} por despachar`}
            />
            <StatTile
              label="Entregados hoy"
              value={formatNumber(s.today.delivered)}
              icon={CheckCircle2}
              hint={`${formatNumber(s.totals.delivered)} entregas certificadas`}
              trend={s.daily.map((d) => d.delivered)}
            />
            <StatTile
              label="Entregas exitosas"
              value={formatPercent(s.success_rate)}
              icon={Clock}
              hint={`Tiempo promedio de entrega: ${formatDuration(s.avg_delivery_minutes)}`}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader
                title="Pedidos creados y entregados"
                description={`Últimos ${s.daily.length} días`}
                action={
                  <div className="flex items-center gap-4">
                    {!showTable && <DailyLegend />}
                    <button
                      type="button"
                      onClick={() => setShowTable((v) => !v)}
                      className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-slate-500 ring-1 ring-slate-200 hover:bg-slate-50"
                    >
                      {showTable ? <BarChart3 className="h-3.5 w-3.5" /> : <Table2 className="h-3.5 w-3.5" />}
                      {showTable ? 'Gráfica' : 'Tabla'}
                    </button>
                  </div>
                }
              />
              <div className="px-5 pb-5 pt-4">
                <DailyChart data={s.daily} showTable={showTable} />
              </div>
            </Card>

            <Card>
              <CardHeader title="Estado de los pedidos" description={`${formatNumber(s.totals.all)} pedidos registrados`} />
              <div className="px-5 pb-5 pt-12">
                <StatusBar counts={counts} />
              </div>
              <div className="mx-5 mb-5 grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/60">
                <div>
                  <p className="text-xs text-slate-500">Tasa de éxito</p>
                  <p className="mt-0.5 text-lg font-semibold text-slate-900">{formatPercent(s.success_rate)}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Entrega promedio</p>
                  <p className="mt-0.5 text-lg font-semibold text-slate-900">{formatDuration(s.avg_delivery_minutes)}</p>
                </div>
              </div>
            </Card>
          </div>

          <div id="atencion" className="grid grid-cols-1 scroll-mt-24 gap-6 xl:grid-cols-2">
            <NeedsAttention onAssign={setAssignTarget} />
            <CouriersToday stats={s} />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <RecentOrders />
            <Card>
              <CardHeader
                title={zones.byNeighborhood ? 'Barrios con más pedidos' : 'Ciudades con más pedidos'}
                description="Dónde se concentra la demanda de entregas"
              />
              <div className="px-5 pb-5 pt-4">
                {zones.items.length === 0 ? (
                  <EmptyState compact icon={MapPinned} title="Sin datos aún" />
                ) : (
                  <RankBars items={zones.items} />
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      <AssignCourierDialog order={assignTarget} onClose={() => setAssignTarget(null)} />
    </>
  );
}
