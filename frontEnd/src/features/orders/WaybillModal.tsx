import type { Waybill } from '../../types/order';

interface WaybillModalProps {
  waybill: Waybill;
  onClose: () => void;
}

export function WaybillModal({ waybill, onClose }: WaybillModalProps) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-white p-6 text-slate-900 shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-slate-500">
              Guía Digital DropFlow
            </p>
            <h3 className="text-xl font-bold">{waybill.tracking_code}</h3>
            <p className="text-xs text-slate-500">Comercio: {waybill.tenant_id}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 print:hidden"
          >
            Cerrar
          </button>
        </div>

        <div className="my-5 flex flex-col items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
          <img
            src={waybill.qr_data_uri}
            alt={`Código QR para guía ${waybill.tracking_code}`}
            className="h-44 w-44"
          />
          <p className="break-all text-center text-[11px] font-mono text-slate-500">
            {waybill.tracking_url}
          </p>
        </div>

        <dl className="space-y-2 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="font-medium text-slate-500">Destinatario</dt>
            <dd className="text-right font-semibold">{waybill.recipient_name}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="font-medium text-slate-500">Teléfono</dt>
            <dd className="text-right">{waybill.recipient_phone}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="font-medium text-slate-500">Dirección</dt>
            <dd className="text-right">{waybill.delivery_address}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="font-medium text-slate-500">Paquete</dt>
            <dd className="text-right">
              {waybill.package_description} ({waybill.weight_kg} kg)
            </dd>
          </div>
        </dl>

        <div className="mt-6 flex justify-end gap-2 print:hidden">
          <button
            type="button"
            onClick={() => window.print()}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
          >
            Imprimir etiqueta
          </button>
        </div>
      </div>
    </div>
  );
}
