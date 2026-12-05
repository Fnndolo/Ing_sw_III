import { useQuery } from '@tanstack/react-query';
import { Download, Printer } from 'lucide-react';
import { useAuth } from '../../../auth/auth-context';
import { LogoMark } from '../../../components/common';
import { Button } from '../../../components/ui/Button';
import { ErrorState, Skeleton } from '../../../components/ui/Feedback';
import { Modal } from '../../../components/ui/Overlay';
import { errorMessage } from '../../../lib/api';
import { formatDate, formatPhone, formatWeight } from '../../../lib/format';
import { getWaybill } from '../../../services/dropflow';
import type { Order } from '../../../types/api';

interface WaybillDialogProps {
  order: Pick<Order, 'id' | 'tracking_code' | 'created_at' | 'neighborhood' | 'city' | 'reference'> | null;
  onClose: () => void;
}

export function WaybillDialog({ order, onClose }: WaybillDialogProps) {
  const { user } = useAuth();
  const waybill = useQuery({
    queryKey: ['waybill', order?.id],
    queryFn: () => getWaybill(order!.id),
    enabled: order !== null,
    staleTime: Infinity,
  });
  const data = waybill.data;

  function downloadQr() {
    if (!data) return;
    const blob = new Blob([data.qr_svg], { type: 'image/svg+xml' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${data.tracking_code}-qr.svg`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <Modal
      open={order !== null}
      onClose={onClose}
      title="Guía de envío"
      description="Etiqueta térmica de 100 × 150 mm. Pégala en el paquete antes del despacho."
      footer={
        <>
          <Button variant="secondary" icon={Download} onClick={downloadQr} disabled={!data}>
            Descargar QR
          </Button>
          <Button icon={Printer} onClick={() => window.print()} disabled={!data}>
            Imprimir etiqueta
          </Button>
        </>
      }
    >
      {waybill.isLoading && <Skeleton className="mx-auto aspect-[2/3] w-full max-w-[320px] rounded-lg" />}
      {waybill.isError && <ErrorState message={errorMessage(waybill.error)} onRetry={() => void waybill.refetch()} />}
      {data && order && (
        <div className="flex justify-center">
          <article className="print-area flex aspect-[2/3] w-full max-w-[320px] flex-col overflow-hidden rounded-lg border border-slate-300 bg-white text-slate-900 shadow-card">
            <header className="flex items-center justify-between bg-slate-900 px-4 py-2.5 text-white">
              <span className="flex items-center gap-2">
                <LogoMark className="h-6 w-6" />
                <span className="text-sm font-bold tracking-tight">DropFlow</span>
              </span>
              <span className="text-[10px] font-medium uppercase tracking-widest text-slate-300">Guía de envío</span>
            </header>

            <div className="border-b border-dashed border-slate-300 px-4 py-2">
              <p className="text-[9px] font-semibold uppercase tracking-widest text-slate-500">Remitente</p>
              <p className="truncate text-[13px] font-semibold">{data.business_name ?? user?.business_name ?? data.tenant_id}</p>
            </div>

            <div className="flex items-center gap-3 border-b border-dashed border-slate-300 px-4 py-3">
              <img src={data.qr_data_uri} alt={`Código QR de la guía ${data.tracking_code}`} className="h-[108px] w-[108px] shrink-0" />
              <div className="min-w-0">
                <p className="text-[9px] font-semibold uppercase tracking-widest text-slate-500">Guía</p>
                <p className="font-mono text-lg font-bold leading-tight tracking-tight">{data.tracking_code}</p>
                <p className="mt-1 text-[10px] text-slate-500">Creada el {formatDate(order.created_at)}</p>
                <p className="mt-1.5 text-[10px] leading-snug text-slate-600">Escanea el código para ver el estado del envío.</p>
              </div>
            </div>

            <div className="flex-1 px-4 py-2.5">
              <p className="text-[9px] font-semibold uppercase tracking-widest text-slate-500">Destinatario</p>
              <p className="text-[15px] font-bold leading-tight">{data.recipient_name}</p>
              <p className="mt-0.5 text-[12px] font-medium">{formatPhone(data.recipient_phone)}</p>
              <p className="mt-1.5 text-[12px] leading-snug">{data.delivery_address}</p>
              {order.reference && <p className="mt-1 text-[11px] italic leading-snug text-slate-600">Ref.: {order.reference}</p>}
            </div>

            <footer className="grid grid-cols-[1fr_auto] gap-2 border-t-2 border-slate-900 px-4 py-2">
              <div className="min-w-0">
                <p className="text-[9px] font-semibold uppercase tracking-widest text-slate-500">Contenido</p>
                <p className="truncate text-[11px] font-medium">{data.package_description}</p>
              </div>
              <div className="text-right">
                <p className="text-[9px] font-semibold uppercase tracking-widest text-slate-500">Peso</p>
                <p className="text-[13px] font-bold">{formatWeight(data.weight_kg)}</p>
              </div>
            </footer>
          </article>
        </div>
      )}
    </Modal>
  );
}
