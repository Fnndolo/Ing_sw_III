import { useCallback, useEffect, useState } from 'react';
import { deliverOrder, fetchOrders, updateOrderStatus } from '../../services/ordersApi';
import type { Order } from '../../types/order';
import { SignatureCanvas } from './SignatureCanvas';

export function CourierPwaView() {
  const [tenantId, setTenantId] = useState('tienda-cali-01');
  const [courierId, setCourierId] = useState('repartidor-01');
  const [orders, setOrders] = useState<Order[]>([]);
  const [qrInput, setQrInput] = useState('');
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);
  const [proofMode, setProofMode] = useState<'SIGNATURE' | 'OTP'>('SIGNATURE');
  const [signatureData, setSignatureData] = useState<string | null>(null);
  const [otpCode, setOtpCode] = useState('');
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadAssignedOrders = useCallback(async () => {
    try {
      const data = await fetchOrders(tenantId);
      setOrders(data.filter((item) => item.status !== 'CANCELLED'));
    } catch {
      setFeedback('Sin conexión con la API. La PWA mantiene la interfaz disponible offline.');
    }
  }, [tenantId]);

  useEffect(() => {
    void loadAssignedOrders();
  }, [loadAssignedOrders]);

  function handleScanLookup() {
    const cleaned = qrInput.trim().toUpperCase();
    const codeMatch = cleaned.match(/DF-[A-Z0-9]{8}/);
    const targetCode = codeMatch ? codeMatch[0] : cleaned;
    const match = orders.find((o) => o.tracking_code.toUpperCase() === targetCode);
    if (!match) {
      setFeedback(`No se encontró ningún paquete activo con código ${targetCode}.`);
      return;
    }
    setSelectedOrder(match);
    setFeedback(`Paquete ${match.tracking_code} cargado desde código QR.`);
  }

  async function handleStartRoute(order: Order) {
    try {
      const updated = await updateOrderStatus(tenantId, order.id, 'IN_TRANSIT');
      setSelectedOrder(updated);
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)));
      setFeedback(`Pedido ${updated.tracking_code} marcado EN CAMINO.`);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Error al iniciar ruta.');
    }
  }

  async function handleCertifyDelivery() {
    if (!selectedOrder) return;
    setFeedback(null);

    if (proofMode === 'SIGNATURE' && !signatureData) {
      setFeedback('Solicita al cliente que dibuje su firma antes de confirmar.');
      return;
    }
    if (proofMode === 'OTP' && otpCode.trim().length !== 4) {
      setFeedback('Ingresa el código OTP de 4 dígitos provisto por el cliente.');
      return;
    }

    try {
      const delivered = await deliverOrder(tenantId, selectedOrder.id, {
        courier_id: courierId,
        signature_data: proofMode === 'SIGNATURE' ? (signatureData ?? undefined) : undefined,
        otp_code: proofMode === 'OTP' ? otpCode.trim() : undefined,
      });
      setSelectedOrder(delivered);
      setOrders((prev) => prev.map((o) => (o.id === delivered.id ? delivered : o)));
      setOtpCode('');
      setSignatureData(null);
      setFeedback(`Entrega certificada (${proofMode}) para ${delivered.tracking_code}.`);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'No fue posible validar la entrega.');
    }
  }

  function buildMapsUrl(order: Order): string {
    const query = encodeURIComponent(`${order.street}, ${order.neighborhood}, ${order.city}`);
    return `https://www.google.com/maps/search/?api=1&query=${query}`;
  }

  function buildWazeUrl(order: Order): string {
    const query = encodeURIComponent(`${order.street}, ${order.city}`);
    return `https://waze.com/ul?q=${query}`;
  }

  return (
    <section className="mx-auto max-w-2xl space-y-5">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-white">App Repartidor (PWA Táctil)</h2>
            <p className="text-xs text-slate-400">
              Escanea el QR de la guía, navega por GPS y certifica la entrega en sitio.
            </p>
          </div>
          <div className="flex gap-2">
            <input
              value={tenantId}
              onChange={(e) => setTenantId(e.target.value)}
              aria-label="Tenant"
              className="w-36 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-cyan-300"
            />
            <input
              value={courierId}
              onChange={(e) => setCourierId(e.target.value)}
              aria-label="Repartidor"
              className="w-32 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-slate-200"
            />
          </div>
        </div>

        <div className="mt-4 flex gap-2">
          <input
            value={qrInput}
            onChange={(e) => setQrInput(e.target.value)}
            placeholder="Escanea o pega URL QR / código DF-XXXXXXXX"
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3 py-3 text-sm text-white"
          />
          <button
            type="button"
            onClick={handleScanLookup}
            className="rounded-xl bg-cyan-500 px-4 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
          >
            Cargar QR
          </button>
        </div>
      </div>

      {feedback && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-sm text-cyan-200">
          {feedback}
        </div>
      )}

      {selectedOrder ? (
        <div className="space-y-4 rounded-2xl border border-slate-700 bg-slate-900 p-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-mono text-sm font-bold text-cyan-300">
                {selectedOrder.tracking_code}
              </p>
              <h3 className="text-xl font-bold text-white">{selectedOrder.recipient_name}</h3>
              <p className="text-sm text-slate-300">
                {selectedOrder.street}, {selectedOrder.neighborhood} ({selectedOrder.city})
              </p>
              <p className="text-xs text-slate-400">Tel: {selectedOrder.recipient_phone}</p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedOrder(null)}
              className="rounded-lg border border-slate-700 px-3 py-1 text-xs text-slate-300"
            >
              Volver
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <a
              href={buildMapsUrl(selectedOrder)}
              target="_blank"
              rel="noreferrer"
              className="rounded-xl border border-slate-700 bg-slate-950 py-3 text-center text-sm font-semibold text-white hover:bg-slate-800"
            >
              Abrir Google Maps
            </a>
            <a
              href={buildWazeUrl(selectedOrder)}
              target="_blank"
              rel="noreferrer"
              className="rounded-xl border border-slate-700 bg-slate-950 py-3 text-center text-sm font-semibold text-white hover:bg-slate-800"
            >
              Abrir Waze
            </a>
          </div>

          {selectedOrder.status === 'CREATED' && (
            <button
              type="button"
              onClick={() => void handleStartRoute(selectedOrder)}
              className="w-full rounded-xl bg-amber-400 py-3.5 text-sm font-bold text-slate-950 hover:bg-amber-300"
            >
              Iniciar entrega (Marcar EN CAMINO)
            </button>
          )}

          {selectedOrder.status === 'IN_TRANSIT' && (
            <div className="space-y-4 border-t border-slate-800 pt-4">
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setProofMode('SIGNATURE')}
                  className={`rounded-xl py-2.5 text-sm font-semibold ${
                    proofMode === 'SIGNATURE'
                      ? 'bg-cyan-500 text-slate-950'
                      : 'border border-slate-700 text-slate-300'
                  }`}
                >
                  Firma Digital
                </button>
                <button
                  type="button"
                  onClick={() => setProofMode('OTP')}
                  className={`rounded-xl py-2.5 text-sm font-semibold ${
                    proofMode === 'OTP'
                      ? 'bg-cyan-500 text-slate-950'
                      : 'border border-slate-700 text-slate-300'
                  }`}
                >
                  Código OTP (4 dígitos)
                </button>
              </div>

              {proofMode === 'SIGNATURE' ? (
                <SignatureCanvas onChange={setSignatureData} />
              ) : (
                <input
                  inputMode="numeric"
                  maxLength={4}
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 4))}
                  placeholder="Ingresa código OTP (ej. 4821)"
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-center font-mono text-2xl tracking-[0.5em] text-white"
                />
              )}

              <button
                type="button"
                onClick={() => void handleCertifyDelivery()}
                className="w-full rounded-xl bg-emerald-500 py-3.5 text-sm font-bold text-slate-950 hover:bg-emerald-400"
              >
                Certificar entrega completada
              </button>
            </div>
          )}

          {selectedOrder.status === 'DELIVERED' && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-200">
              Entrega certificada exitosamente
              {selectedOrder.delivery_proof
                ? ` mediante ${selectedOrder.delivery_proof.method} (${selectedOrder.delivery_proof.courier_id}).`
                : '.'}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Entregas del comercio ({orders.length})
          </h3>
          {orders.map((order) => (
            <button
              key={order.id}
              type="button"
              onClick={() => setSelectedOrder(order)}
              className="flex w-full items-center justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-left hover:border-cyan-500/50"
            >
              <div>
                <p className="font-mono text-xs font-semibold text-cyan-300">
                  {order.tracking_code}
                </p>
                <p className="font-semibold text-white">{order.recipient_name}</p>
                <p className="text-xs text-slate-400">
                  {order.street}, {order.city}
                </p>
              </div>
              <span className="rounded-full bg-slate-800 px-3 py-1 text-xs font-semibold text-slate-200">
                {order.status}
              </span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
