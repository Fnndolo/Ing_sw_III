import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle2, MapPin, MessageCircle, Navigation, Package, Phone, Truck } from 'lucide-react';
import { StatusBadge } from '../../components/common';
import { Button } from '../../components/ui/Button';
import { EmptyState, ErrorState, PageLoader } from '../../components/ui/Feedback';
import { useToast } from '../../components/ui/toast-context';
import { ApiError, errorMessage } from '../../lib/api';
import { formatPhone, formatTime, formatWeight, phoneDigits } from '../../lib/format';
import { mapsUrl, wazeUrl } from '../../lib/orders';
import { deliverOrder, getOrder, updateOrderStatus } from '../../services/dropflow';
import type { Order } from '../../types/api';
import { COURIER_ROUTE_KEY } from './courier-data';
import { DeliverySheet } from './DeliverySheet';

function DeliveredScreen({ order }: { order: Order }) {
  return (
    <div className="flex min-h-[80vh] flex-col items-center justify-center px-6 text-center">
      <span className="flex h-24 w-24 animate-pop items-center justify-center rounded-full bg-emerald-500 text-white shadow-xl shadow-emerald-500/30">
        <CheckCircle2 className="h-12 w-12" />
      </span>
      <h1 className="mt-6 text-2xl font-semibold text-slate-900">Entrega certificada</h1>
      <p className="mt-2 text-slate-500">
        {order.recipient_name} recibió <span className="font-mono">{order.tracking_code}</span>
        {order.delivery_proof && (
          <>
            {' '}
            a las {formatTime(order.delivery_proof.verified_at)} con{' '}
            {order.delivery_proof.method === 'SIGNATURE' ? 'firma digital' : 'código OTP'}.
          </>
        )}
      </p>
      <Link
        to="/repartidor"
        className="mt-8 inline-flex h-14 w-full max-w-xs items-center justify-center rounded-2xl bg-slate-900 text-base font-semibold text-white"
      >
        Siguiente entrega
      </Link>
    </div>
  );
}

export default function CourierOrderPage() {
  const { orderId = '' } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [justDelivered, setJustDelivered] = useState(false);

  const order = useQuery({ queryKey: ['order', orderId], queryFn: ({ signal }) => getOrder(orderId, signal) });

  function store(updated: Order) {
    queryClient.setQueryData(['order', updated.id], updated);
    void queryClient.invalidateQueries({ queryKey: COURIER_ROUTE_KEY });
  }

  const start = useMutation({
    mutationFn: () => updateOrderStatus(orderId, 'IN_TRANSIT'),
    onSuccess: (updated) => {
      store(updated);
      toast.success('Entrega iniciada', 'El cliente ya ve su pedido en camino.');
    },
    onError: (err) => toast.error('No se pudo iniciar la entrega', errorMessage(err)),
  });

  async function deliver(proof: { signature_data?: string; otp_code?: string }) {
    const updated = await deliverOrder(orderId, proof);
    store(updated);
    setSheetOpen(false);
    setJustDelivered(true);
    if ('vibrate' in navigator) navigator.vibrate?.(80);
  }

  if (order.isLoading) return <PageLoader label="Cargando entrega…" />;
  if (order.isError || !order.data) {
    const notFound = order.error instanceof ApiError && order.error.status === 404;
    return (
      <div className="px-4 pt-10">
        {notFound ? (
          <EmptyState
            icon={Package}
            title="Entrega no disponible"
            description="Este pedido no está asignado a ti o ya no existe."
            action={<Button onClick={() => navigate('/repartidor')}>Volver a mi ruta</Button>}
          />
        ) : (
          <ErrorState message={errorMessage(order.error)} onRetry={() => void order.refetch()} />
        )}
      </div>
    );
  }

  const o = order.data;
  if (justDelivered && o.status === 'DELIVERED') return <DeliveredScreen order={o} />;

  return (
    <div>
      <header className="sticky top-0 z-10 flex items-center gap-3 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur">
        <button type="button" onClick={() => navigate(-1)} className="-ml-1 rounded-full p-2 text-slate-600 hover:bg-slate-100" aria-label="Volver">
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div className="min-w-0 flex-1">
          <p className="font-mono text-sm font-semibold text-slate-900">{o.tracking_code}</p>
        </div>
        <StatusBadge status={o.status} />
      </header>

      <div className="space-y-3 px-4 pb-24 pt-4">
        <section className="rounded-2xl bg-white p-4 shadow-card ring-1 ring-slate-200/80">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Destinatario</p>
          <p className="mt-1 text-xl font-semibold text-slate-900">{o.recipient_name}</p>
          <p className="text-sm text-slate-500">{formatPhone(o.recipient_phone)}</p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <a href={`tel:${o.recipient_phone}`} className="flex h-12 items-center justify-center gap-2 rounded-xl bg-slate-100 text-sm font-semibold text-slate-800 active:bg-slate-200">
              <Phone className="h-4 w-4" /> Llamar
            </a>
            <a
              href={`https://wa.me/${phoneDigits(o.recipient_phone)}`}
              target="_blank"
              rel="noreferrer"
              className="flex h-12 items-center justify-center gap-2 rounded-xl bg-emerald-50 text-sm font-semibold text-emerald-700 active:bg-emerald-100"
            >
              <MessageCircle className="h-4 w-4" /> WhatsApp
            </a>
          </div>
        </section>

        <section className="rounded-2xl bg-white p-4 shadow-card ring-1 ring-slate-200/80">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Dirección</p>
          <div className="mt-1 flex gap-2.5">
            <MapPin className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" />
            <div>
              <p className="text-base font-semibold text-slate-900">{o.street}</p>
              <p className="text-sm text-slate-500">{[o.neighborhood, o.city].filter(Boolean).join(', ')}</p>
            </div>
          </div>
          {o.reference && <p className="mt-3 rounded-xl bg-amber-50 px-3 py-2.5 text-sm text-amber-900 ring-1 ring-amber-600/15">{o.reference}</p>}
          <div className="mt-3 grid grid-cols-2 gap-2">
            <a href={mapsUrl(o)} target="_blank" rel="noreferrer" className="flex h-12 items-center justify-center gap-2 rounded-xl bg-slate-100 text-sm font-semibold text-slate-800 active:bg-slate-200">
              <Navigation className="h-4 w-4" /> Google Maps
            </a>
            <a href={wazeUrl(o)} target="_blank" rel="noreferrer" className="flex h-12 items-center justify-center gap-2 rounded-xl bg-sky-50 text-sm font-semibold text-sky-700 active:bg-sky-100">
              <Navigation className="h-4 w-4" /> Waze
            </a>
          </div>
        </section>

        <section className="rounded-2xl bg-white p-4 shadow-card ring-1 ring-slate-200/80">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Paquete</p>
          <div className="mt-1 flex items-start justify-between gap-3">
            <p className="flex items-start gap-2 text-sm text-slate-800">
              <Package className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" /> {o.package_description}
            </p>
            <span className="shrink-0 rounded-lg bg-slate-100 px-2 py-1 text-xs font-semibold text-slate-700">{formatWeight(o.weight_kg)}</span>
          </div>
        </section>

        {o.status === 'DELIVERED' && (
          <section className="flex items-center gap-3 rounded-2xl bg-emerald-50 p-4 text-sm text-emerald-900 ring-1 ring-emerald-600/15">
            <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
            Entregado
            {o.delivery_proof && ` a las ${formatTime(o.delivery_proof.verified_at)} con ${o.delivery_proof.method === 'SIGNATURE' ? 'firma' : 'OTP'}`}.
          </section>
        )}
        {o.status === 'CANCELLED' && (
          <section className="rounded-2xl bg-rose-50 p-4 text-sm text-rose-800 ring-1 ring-rose-600/15">
            El comercio canceló este pedido. No lo entregues.
          </section>
        )}
      </div>

      {(o.status === 'CREATED' || o.status === 'IN_TRANSIT') && (
        <div className="fixed bottom-[84px] left-1/2 z-10 w-full max-w-md -translate-x-1/2 px-4 pb-3">
          {o.status === 'CREATED' ? (
            <Button size="xl" block variant="dark" icon={Truck} loading={start.isPending} onClick={() => start.mutate()}>
              Iniciar entrega
            </Button>
          ) : (
            <Button size="xl" block variant="success" icon={CheckCircle2} onClick={() => setSheetOpen(true)}>
              Confirmar entrega
            </Button>
          )}
        </div>
      )}

      <DeliverySheet order={o} open={sheetOpen} onClose={() => setSheetOpen(false)} onConfirm={deliver} />
    </div>
  );
}
