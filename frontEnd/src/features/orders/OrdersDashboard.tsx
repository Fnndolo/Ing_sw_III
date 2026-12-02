import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  createOrder,
  fetchOrders,
  fetchWaybill,
  issueOrderOtp,
  updateOrderStatus,
} from '../../services/ordersApi';
import type { Order, OrderStatus, Waybill } from '../../types/order';
import { WaybillModal } from './WaybillModal';

const STATUS_BADGE: Record<OrderStatus, string> = {
  CREATED: 'bg-sky-500/15 text-sky-300',
  IN_TRANSIT: 'bg-amber-500/15 text-amber-300',
  DELIVERED: 'bg-emerald-500/15 text-emerald-300',
  CANCELLED: 'bg-rose-500/15 text-rose-300',
};

const INITIAL_FORM = {
  recipient_name: '',
  recipient_phone: '',
  recipient_email: '',
  street: '',
  city: 'Cali',
  neighborhood: '',
  reference: '',
  package_description: '',
  weight_kg: '1.0',
};

export function OrdersDashboard() {
  const [tenantId, setTenantId] = useState('tienda-cali-01');
  const [orders, setOrders] = useState<Order[]>([]);
  const [form, setForm] = useState(INITIAL_FORM);
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [activeWaybill, setActiveWaybill] = useState<Waybill | null>(null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchOrders(tenantId);
      setOrders(data);
      setFeedback(null);
    } catch {
      setFeedback('No fue posible cargar los pedidos. Verifica que el backend FastAPI esté activo.');
    } finally {
      setLoading(false);
    }
  }, [tenantId]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedback(null);
    try {
      const created = await createOrder(tenantId, {
        recipient_name: form.recipient_name,
        recipient_phone: form.recipient_phone,
        recipient_email: form.recipient_email || undefined,
        street: form.street,
        city: form.city,
        neighborhood: form.neighborhood,
        reference: form.reference,
        package_description: form.package_description,
        weight_kg: Number(form.weight_kg),
      });
      setOrders((prev) => [created, ...prev]);
      setForm(INITIAL_FORM);
      setFeedback(`Pedido ${created.tracking_code} creado correctamente.`);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Error al crear el pedido.');
    }
  }

  async function handleStatusChange(orderId: string, nextStatus: OrderStatus) {
    try {
      const updated = await updateOrderStatus(tenantId, orderId, nextStatus);
      setOrders((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'No se pudo actualizar el estado.');
    }
  }

  async function handleOpenWaybill(orderId: string) {
    try {
      const waybill = await fetchWaybill(tenantId, orderId);
      setActiveWaybill(waybill);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'No se pudo generar la guía QR.');
    }
  }

  async function handleIssueOtp(orderId: string) {
    try {
      const issued = await issueOrderOtp(tenantId, orderId);
      setFeedback(
        `OTP generado para ${issued.tracking_code}: ${issued.otp_code} (entregar este código al cliente final).`,
      );
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'No se pudo generar el código OTP.');
    }
  }

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div>
          <h2 className="text-lg font-semibold text-white">Panel de Pedidos — Comercio PyME</h2>
          <p className="text-xs text-slate-400">
            Aislamiento multitenant activo mediante cabecera <code>X-Tenant-ID</code>.
          </p>
        </div>
        <label className="flex items-center gap-2 text-xs text-slate-300">
          <span>Tenant activo:</span>
          <input
            value={tenantId}
            onChange={(e) => setTenantId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-cyan-300 focus:border-cyan-500 focus:outline-none"
          />
        </label>
      </div>

      {feedback && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-sm text-cyan-200">
          {feedback}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="grid gap-4 rounded-xl border border-slate-800 bg-slate-900/50 p-5 md:grid-cols-2"
      >
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300 md:col-span-2">
          Registrar nuevo despacho
        </h3>
        <input
          required
          minLength={2}
          placeholder="Nombre del destinatario"
          value={form.recipient_name}
          onChange={(e) => setForm({ ...form, recipient_name: e.target.value })}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
        />
        <input
          required
          minLength={7}
          placeholder="Teléfono de contacto"
          value={form.recipient_phone}
          onChange={(e) => setForm({ ...form, recipient_phone: e.target.value })}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
        />
        <input
          required
          minLength={5}
          placeholder="Dirección de entrega (ej. Cra 5 # 12-34)"
          value={form.street}
          onChange={(e) => setForm({ ...form, street: e.target.value })}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
        />
        <div className="grid grid-cols-2 gap-2">
          <input
            required
            placeholder="Ciudad"
            value={form.city}
            onChange={(e) => setForm({ ...form, city: e.target.value })}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <input
            placeholder="Barrio"
            value={form.neighborhood}
            onChange={(e) => setForm({ ...form, neighborhood: e.target.value })}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <input
          required
          minLength={3}
          placeholder="Descripción del paquete"
          value={form.package_description}
          onChange={(e) => setForm({ ...form, package_description: e.target.value })}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
        />
        <div className="flex gap-2">
          <input
            required
            type="number"
            min="0.1"
            max="100"
            step="0.1"
            placeholder="Peso (kg)"
            value={form.weight_kg}
            onChange={(e) => setForm({ ...form, weight_kg: e.target.value })}
            className="w-28 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <button
            type="submit"
            className="flex-1 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
          >
            Crear pedido y guía
          </button>
        </div>
      </form>

      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/50">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Guía</th>
              <th className="px-4 py-3">Destinatario</th>
              <th className="px-4 py-3">Destino</th>
              <th className="px-4 py-3">Estado</th>
              <th className="px-4 py-3 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {loading ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  Cargando pedidos...
                </td>
              </tr>
            ) : orders.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  No hay pedidos registrados para este comercio.
                </td>
              </tr>
            ) : (
              orders.map((order) => (
                <tr key={order.id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-3 font-mono font-semibold text-cyan-300">
                    {order.tracking_code}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-white">{order.recipient_name}</div>
                    <div className="text-xs text-slate-400">{order.recipient_phone}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-300">
                    {order.street}, {order.city}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${STATUS_BADGE[order.status]}`}
                    >
                      {order.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => void handleOpenWaybill(order.id)}
                        className="rounded-md border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-800"
                      >
                        Guía QR
                      </button>
                      {order.status === 'CREATED' && (
                        <button
                          type="button"
                          onClick={() => void handleStatusChange(order.id, 'IN_TRANSIT')}
                          className="rounded-md bg-amber-500/20 px-2.5 py-1 text-xs font-medium text-amber-300 hover:bg-amber-500/30"
                        >
                          Despachar
                        </button>
                      )}
                      {order.status === 'IN_TRANSIT' && (
                        <>
                          <button
                            type="button"
                            onClick={() => void handleIssueOtp(order.id)}
                            className="rounded-md bg-cyan-500/20 px-2.5 py-1 text-xs font-medium text-cyan-300 hover:bg-cyan-500/30"
                          >
                            Generar OTP
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleStatusChange(order.id, 'DELIVERED')}
                            className="rounded-md bg-emerald-500/20 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-emerald-500/30"
                          >
                            Entregar
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {activeWaybill && (
        <WaybillModal waybill={activeWaybill} onClose={() => setActiveWaybill(null)} />
      )}
    </section>
  );
}
