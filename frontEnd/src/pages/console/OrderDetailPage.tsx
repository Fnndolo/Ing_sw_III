import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  KeyRound,
  Link2,
  Mail,
  MapPin,
  MessageCircle,
  Navigation,
  Package,
  PackageX,
  Phone,
  PenLine,
  Printer,
  Truck,
  UserPlus,
  XCircle,
} from 'lucide-react';
import { Card, CardHeader, CopyButton, KeyValue, StatusBadge } from '../../components/common';
import { Button } from '../../components/ui/Button';
import { Avatar, EmptyState, ErrorState, PageLoader, Skeleton } from '../../components/ui/Feedback';
import { Textarea } from '../../components/ui/Form';
import { ConfirmDialog } from '../../components/ui/Overlay';
import { useToast } from '../../components/ui/toast-context';
import { QUERY_KEYS } from '../../layouts/console-context';
import { ApiError, errorMessage } from '../../lib/api';
import { formatDateTime, formatPhone, formatRelative, formatWeight, phoneDigits } from '../../lib/format';
import { STATUS_META, isOpen, mapsUrl, trackingUrl } from '../../lib/orders';
import { getOrder, getProof, updateOrderStatus } from '../../services/dropflow';
import type { Order, OrderStatus } from '../../types/api';
import { AssignCourierDialog } from './components/AssignCourierDialog';
import { OrderTimeline } from './components/OrderTimeline';
import { OtpDialog } from './components/OtpDialog';
import { WaybillDialog } from './components/WaybillDialog';

function ProofCard({ order }: { order: Order }) {
  const proof = useQuery({ queryKey: ['proof', order.id], queryFn: () => getProof(order.id), staleTime: Infinity });
  return (
    <Card>
      <CardHeader title="Prueba de entrega" description="Evidencia certificada en el punto de entrega." />
      <div className="px-5 pb-5 pt-4">
        {proof.isLoading ? (
          <Skeleton className="h-40" />
        ) : proof.isError ? (
          <p className="text-sm text-slate-500">{errorMessage(proof.error)}</p>
        ) : proof.data ? (
          <div className="space-y-4">
            <dl className="grid grid-cols-2 gap-4">
              <KeyValue label="Método">
                {proof.data.method === 'SIGNATURE' ? (
                  <span className="inline-flex items-center gap-1.5 font-medium">
                    <PenLine className="h-4 w-4 text-slate-400" /> Firma digital
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 font-medium">
                    <KeyRound className="h-4 w-4 text-slate-400" /> Código OTP
                  </span>
                )}
              </KeyValue>
              <KeyValue label="Certificada">{formatDateTime(proof.data.verified_at)}</KeyValue>
              <KeyValue label="Repartidor" className="col-span-2">
                {proof.data.courier_name ?? order.delivery_proof?.courier_name ?? proof.data.courier_id}
              </KeyValue>
            </dl>
            {proof.data.signature_data && (
              <figure>
                <div className="overflow-hidden rounded-xl bg-white ring-1 ring-slate-200">
                  <img src={proof.data.signature_data} alt={`Firma de ${order.recipient_name}`} className="mx-auto h-36 w-full object-contain" />
                </div>
                <figcaption className="mt-1.5 text-xs text-slate-500">Firma de {order.recipient_name}</figcaption>
              </figure>
            )}
          </div>
        ) : null}
      </div>
    </Card>
  );
}

export default function OrderDetailPage() {
  const { orderId = '' } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [justCreated, setJustCreated] = useState(Boolean((location.state as { justCreated?: boolean } | null)?.justCreated));
  const [waybillOpen, setWaybillOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [otpOpen, setOtpOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [dispatchConfirm, setDispatchConfirm] = useState(false);
  const [cancelReason, setCancelReason] = useState('');

  const order = useQuery({
    queryKey: QUERY_KEYS.order(orderId),
    queryFn: ({ signal }) => getOrder(orderId, signal),
    refetchInterval: 20_000,
  });

  const statusMutation = useMutation({
    mutationFn: ({ status, note }: { status: OrderStatus; note?: string }) => updateOrderStatus(orderId, status, note),
    onSuccess: (updated) => {
      queryClient.setQueryData(QUERY_KEYS.order(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.orders });
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      setCancelOpen(false);
      setDispatchConfirm(false);
      setCancelReason('');
      toast.success(
        updated.status === 'CANCELLED' ? 'Pedido cancelado' : 'Pedido despachado',
        updated.status === 'CANCELLED' ? 'El cliente verá el envío como cancelado.' : 'El cliente ya puede seguirlo en camino.',
      );
    },
    onError: (err) => toast.error('No se pudo actualizar el pedido', errorMessage(err)),
  });

  if (order.isLoading) return <PageLoader label="Cargando pedido…" />;
  if (order.isError || !order.data) {
    const notFound = order.error instanceof ApiError && order.error.status === 404;
    return notFound ? (
      <EmptyState
        icon={PackageX}
        title="Pedido no encontrado"
        description="El pedido no existe o pertenece a otro comercio."
        action={
          <Button variant="secondary" icon={ArrowLeft} onClick={() => navigate('/app/pedidos')}>
            Volver a pedidos
          </Button>
        }
      />
    ) : (
      <ErrorState message={errorMessage(order.error)} onRetry={() => void order.refetch()} />
    );
  }

  const o = order.data;
  const open = isOpen(o);
  const cancelEvent = o.events.find((e) => e.event_type === 'CANCELLED');

  function copyTrackingLink() {
    void navigator.clipboard?.writeText(trackingUrl(o.tracking_code));
    toast.success('Enlace de rastreo copiado', 'Compártelo con tu cliente.');
  }

  function dispatch() {
    if (!o.assigned_courier_id) setDispatchConfirm(true);
    else statusMutation.mutate({ status: 'IN_TRANSIT' });
  }

  return (
    <>
      <nav className="mb-4 flex items-center gap-2 text-sm text-slate-500" aria-label="Ruta de navegación">
        <Link to="/app/pedidos" className="inline-flex items-center gap-1 hover:text-slate-900">
          <ArrowLeft className="h-4 w-4" /> Pedidos
        </Link>
        <span aria-hidden>/</span>
        <span className="font-mono text-slate-900">{o.tracking_code}</span>
      </nav>

      {justCreated && (
        <div className="mb-6 flex flex-col gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3.5 sm:flex-row sm:items-center">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" aria-hidden />
          <p className="flex-1 text-sm text-emerald-900">
            <span className="font-semibold">Pedido creado.</span> Imprime la guía, pégala en el paquete y comparte el enlace de rastreo con tu cliente.
          </p>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" icon={Link2} onClick={copyTrackingLink}>
              Copiar enlace
            </Button>
            <Button size="sm" icon={Printer} onClick={() => setWaybillOpen(true)}>
              Imprimir guía
            </Button>
          </div>
          <button type="button" onClick={() => setJustCreated(false)} className="text-emerald-700 hover:text-emerald-900" aria-label="Cerrar aviso">
            <XCircle className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="lg:shrink-0">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-mono text-2xl font-bold tracking-tight text-slate-900">{o.tracking_code}</h1>
            <CopyButton value={o.tracking_code} label="Copiar guía" />
            <StatusBadge status={o.status} className="text-[13px]" />
          </div>
          <p className="mt-1 text-sm text-slate-500">
            Creado {formatRelative(o.created_at)} · actualizado {formatRelative(o.updated_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 lg:justify-end">
          {open && (
            <Button variant="ghost-danger" icon={XCircle} onClick={() => setCancelOpen(true)}>
              Cancelar
            </Button>
          )}
          <Button variant="secondary" icon={Printer} onClick={() => setWaybillOpen(true)}>
            Guía
          </Button>
          <Button variant="secondary" icon={Link2} onClick={copyTrackingLink}>
            Copiar enlace
          </Button>
          {open && (
            <Button variant="secondary" icon={UserPlus} onClick={() => setAssignOpen(true)}>
              {o.assigned_courier_id ? 'Reasignar' : 'Asignar'}
            </Button>
          )}
          {open && (
            <Button variant="secondary" icon={KeyRound} onClick={() => setOtpOpen(true)} title="Generar el código OTP de entrega para el cliente">
              OTP
            </Button>
          )}
          {o.status === 'CREATED' && (
            <Button icon={Truck} onClick={dispatch} loading={statusMutation.isPending && !cancelOpen}>
              Despachar
            </Button>
          )}
        </div>
      </div>

      {o.status === 'CANCELLED' && (
        <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <span className="font-semibold">Pedido cancelado</span>
          {cancelEvent?.detail ? ` — Motivo: ${cancelEvent.detail}` : '.'}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title="Seguimiento" description="Cada movimiento queda registrado con fecha, hora y responsable." />
            <div className="px-5 pb-6 pt-5">
              <OrderTimeline events={o.events} />
            </div>
          </Card>
          {o.status === 'DELIVERED' && <ProofCard order={o} />}
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Destinatario" />
            <div className="space-y-3 px-5 pb-5 pt-3">
              <p className="text-base font-semibold text-slate-900">{o.recipient_name}</p>
              <div className="flex flex-wrap gap-2">
                <a href={`tel:${o.recipient_phone}`} className="inline-flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1.5 text-sm text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100">
                  <Phone className="h-3.5 w-3.5" /> {formatPhone(o.recipient_phone)}
                </a>
                <a
                  href={`https://wa.me/${phoneDigits(o.recipient_phone)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-sm text-emerald-700 ring-1 ring-emerald-600/15 hover:bg-emerald-100"
                >
                  <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
                </a>
              </div>
              {o.recipient_email && (
                <a href={`mailto:${o.recipient_email}`} className="flex items-center gap-1.5 text-sm text-slate-600 hover:text-brand-600">
                  <Mail className="h-3.5 w-3.5 text-slate-400" /> {o.recipient_email}
                </a>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Dirección de entrega"
              action={
                <a href={mapsUrl(o)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[13px] font-semibold text-brand-600 hover:text-brand-700">
                  Mapa <ExternalLink className="h-3.5 w-3.5" />
                </a>
              }
            />
            <div className="flex gap-3 px-5 pb-5 pt-3">
              <MapPin className="mt-0.5 h-5 w-5 shrink-0 text-slate-400" />
              <div className="text-sm">
                <p className="font-medium text-slate-900">{o.street}</p>
                <p className="text-slate-600">{[o.neighborhood, o.city].filter(Boolean).join(', ')}</p>
                {o.reference && <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-slate-600 ring-1 ring-slate-200/70">{o.reference}</p>}
              </div>
            </div>
          </Card>

          <Card>
            <CardHeader title="Paquete" />
            <dl className="grid grid-cols-2 gap-4 px-5 pb-5 pt-3">
              <KeyValue label="Contenido" className="col-span-2">
                <span className="flex items-start gap-2">
                  <Package className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" /> {o.package_description}
                </span>
              </KeyValue>
              <KeyValue label="Peso">{formatWeight(o.weight_kg)}</KeyValue>
              <KeyValue label="Estado">{STATUS_META[o.status].label}</KeyValue>
            </dl>
          </Card>

          <Card>
            <CardHeader title="Repartidor" />
            <div className="px-5 pb-5 pt-3">
              {o.assigned_courier_name ? (
                <div className="flex items-center gap-3">
                  <Avatar name={o.assigned_courier_name} />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-slate-900">{o.assigned_courier_name}</p>
                    <p className="text-xs text-slate-500">{o.status === 'DELIVERED' ? 'Entregó este pedido' : 'Asignado a esta entrega'}</p>
                  </div>
                  {o.status === 'IN_TRANSIT' && <Navigation className="h-4 w-4 text-amber-500" aria-label="En ruta" />}
                </div>
              ) : open ? (
                <div className="flex items-center justify-between gap-3">
                  <p className="text-sm text-slate-500">Aún sin repartidor asignado.</p>
                  <Button size="sm" variant="secondary" icon={UserPlus} onClick={() => setAssignOpen(true)}>
                    Asignar
                  </Button>
                </div>
              ) : (
                <p className="text-sm text-slate-500">No se asignó repartidor.</p>
              )}
            </div>
          </Card>
        </div>
      </div>

      <WaybillDialog order={waybillOpen ? o : null} onClose={() => setWaybillOpen(false)} />
      <AssignCourierDialog order={assignOpen ? o : null} onClose={() => setAssignOpen(false)} />
      <OtpDialog order={otpOpen ? o : null} onClose={() => setOtpOpen(false)} />

      <ConfirmDialog
        open={dispatchConfirm}
        onClose={() => setDispatchConfirm(false)}
        onConfirm={() => statusMutation.mutate({ status: 'IN_TRANSIT' })}
        loading={statusMutation.isPending}
        tone="primary"
        title="¿Despachar sin repartidor?"
        description="Este pedido no tiene repartidor asignado, así que no aparecerá en la ruta de nadie. Te recomendamos asignarlo primero."
        confirmLabel="Despachar de todas formas"
      />

      <ConfirmDialog
        open={cancelOpen}
        onClose={() => setCancelOpen(false)}
        onConfirm={() => statusMutation.mutate({ status: 'CANCELLED', note: cancelReason.trim() || undefined })}
        loading={statusMutation.isPending}
        title={`¿Cancelar ${o.tracking_code}?`}
        description="El pedido saldrá de la ruta del repartidor y el cliente verá el envío como cancelado. Esta acción no se puede deshacer."
        confirmLabel="Cancelar pedido"
      >
        <label className="mb-1.5 block text-[13px] font-medium text-slate-700" htmlFor="cancel-reason">
          Motivo <span className="font-normal text-slate-400">(opcional)</span>
        </label>
        <Textarea
          id="cancel-reason"
          rows={2}
          maxLength={200}
          value={cancelReason}
          onChange={(e) => setCancelReason(e.target.value)}
          placeholder="Ej. El cliente desistió de la compra"
        />
      </ConfirmDialog>
    </>
  );
}
