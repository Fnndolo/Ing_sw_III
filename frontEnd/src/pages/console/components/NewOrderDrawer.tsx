import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MapPin, Package, User as UserIcon } from 'lucide-react';
import { Drawer } from '../../../components/ui/Overlay';
import { Button } from '../../../components/ui/Button';
import { Field, Input, Select, Textarea } from '../../../components/ui/Form';
import { useToast } from '../../../components/ui/toast-context';
import { QUERY_KEYS } from '../../../layouts/console-context';
import { errorMessage } from '../../../lib/api';
import { CALI_NEIGHBORHOODS, CITY_SUGGESTIONS } from '../../../lib/orders';
import { assignCourier, createOrder, listUsers } from '../../../services/dropflow';

const EMPTY = {
  recipient_name: '',
  recipient_phone: '',
  recipient_email: '',
  street: '',
  neighborhood: '',
  city: 'Cali',
  reference: '',
  package_description: '',
  weight_kg: '1',
  courier_id: '',
};

type FormState = typeof EMPTY;
type Errors = Partial<Record<keyof FormState, string>>;

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function validate(form: FormState): Errors {
  const errors: Errors = {};
  if (form.recipient_name.trim().length < 2) errors.recipient_name = 'Escribe el nombre de quien recibe.';
  const digits = form.recipient_phone.replace(/\D/g, '');
  if (digits.length < 7 || digits.length > 15) errors.recipient_phone = 'Ingresa un teléfono válido (7 a 15 dígitos).';
  if (form.recipient_email.trim() && !EMAIL.test(form.recipient_email.trim()))
    errors.recipient_email = 'El correo no tiene un formato válido.';
  if (form.street.trim().length < 5) errors.street = 'La dirección debe tener al menos 5 caracteres.';
  if (form.city.trim().length < 2) errors.city = 'Indica la ciudad.';
  if (form.package_description.trim().length < 3) errors.package_description = 'Describe brevemente el paquete.';
  const weight = Number(form.weight_kg.replace(',', '.'));
  if (!Number.isFinite(weight) || weight <= 0 || weight > 100) errors.weight_kg = 'Entre 0,1 y 100 kg.';
  return errors;
}

function SectionTitle({ icon: Icon, children }: { icon: typeof Package; children: string }) {
  return (
    <div className="mb-4 flex items-center gap-2">
      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
        <Icon className="h-4 w-4" />
      </span>
      <h3 className="text-sm font-semibold text-slate-900">{children}</h3>
    </div>
  );
}

export default function NewOrderDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState<FormState>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});
  const [submitted, setSubmitted] = useState(false);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();

  const couriers = useQuery({
    queryKey: QUERY_KEYS.couriers,
    queryFn: () => listUsers('COURIER'),
    enabled: open,
  });
  const activeCouriers = (couriers.data ?? []).filter((c) => c.is_active);

  const mutation = useMutation({
    mutationFn: async (values: FormState) => {
      const order = await createOrder({
        recipient_name: values.recipient_name.trim(),
        recipient_phone: values.recipient_phone.trim(),
        recipient_email: values.recipient_email.trim() || undefined,
        street: values.street.trim(),
        city: values.city.trim(),
        neighborhood: values.neighborhood.trim(),
        reference: values.reference.trim(),
        package_description: values.package_description.trim(),
        weight_kg: Number(values.weight_kg.replace(',', '.')),
      });
      if (!values.courier_id) return { order, assignError: null as string | null };
      try {
        return { order: await assignCourier(order.id, values.courier_id), assignError: null };
      } catch (err) {
        return { order, assignError: errorMessage(err) };
      }
    },
    onSuccess: ({ order, assignError }) => {
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.orders });
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      queryClient.setQueryData(QUERY_KEYS.order(order.id), order);
      toast.success(`Pedido ${order.tracking_code} creado`, 'La guía digital con QR ya está lista para imprimir.');
      if (assignError) toast.error('No se pudo asignar el repartidor', assignError);
      setForm(EMPTY);
      setErrors({});
      setSubmitted(false);
      onClose();
      navigate(`/app/pedidos/${order.id}`, { state: { justCreated: true } });
    },
  });

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    const next = { ...form, [key]: value };
    setForm(next);
    if (submitted) setErrors(validate(next));
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitted(true);
    const found = validate(form);
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    mutation.mutate(form);
  }

  return (
    <Drawer
      open={open}
      onClose={onClose}
      locked={mutation.isPending}
      title="Nuevo pedido"
      description="Registra el despacho y DropFlow genera la guía con código QR."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="new-order-form" loading={mutation.isPending}>
            Crear pedido y guía
          </Button>
        </>
      }
    >
      <form id="new-order-form" onSubmit={handleSubmit} noValidate className="space-y-8">
        {mutation.isError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {errorMessage(mutation.error)}
          </div>
        )}

        <section>
          <SectionTitle icon={UserIcon}>Destinatario</SectionTitle>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Nombre completo" required error={errors.recipient_name} className="sm:col-span-2">
              {(p) => (
                <Input
                  {...p}
                  data-autofocus
                  autoComplete="off"
                  value={form.recipient_name}
                  onChange={(e) => update('recipient_name', e.target.value)}
                  invalid={!!errors.recipient_name}
                  placeholder="Ej. Ana María Gómez"
                />
              )}
            </Field>
            <Field label="Teléfono" required error={errors.recipient_phone}>
              {(p) => (
                <Input
                  {...p}
                  inputMode="tel"
                  value={form.recipient_phone}
                  onChange={(e) => update('recipient_phone', e.target.value)}
                  invalid={!!errors.recipient_phone}
                  placeholder="300 123 4567"
                />
              )}
            </Field>
            <Field label="Correo" optional error={errors.recipient_email}>
              {(p) => (
                <Input
                  {...p}
                  type="email"
                  value={form.recipient_email}
                  onChange={(e) => update('recipient_email', e.target.value)}
                  invalid={!!errors.recipient_email}
                  placeholder="cliente@correo.com"
                />
              )}
            </Field>
          </div>
        </section>

        <section>
          <SectionTitle icon={MapPin}>Dirección de entrega</SectionTitle>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Dirección" required error={errors.street} className="sm:col-span-2">
              {(p) => (
                <Input
                  {...p}
                  value={form.street}
                  onChange={(e) => update('street', e.target.value)}
                  invalid={!!errors.street}
                  placeholder="Calle 5 # 38-20, apto 302"
                />
              )}
            </Field>
            <Field label="Barrio" optional>
              {(p) => (
                <>
                  <Input
                    {...p}
                    list="neighborhood-options"
                    value={form.neighborhood}
                    onChange={(e) => update('neighborhood', e.target.value)}
                    placeholder="San Fernando"
                  />
                  <datalist id="neighborhood-options">
                    {CALI_NEIGHBORHOODS.map((n) => (
                      <option key={n} value={n} />
                    ))}
                  </datalist>
                </>
              )}
            </Field>
            <Field label="Ciudad" required error={errors.city}>
              {(p) => (
                <>
                  <Input
                    {...p}
                    list="city-options"
                    value={form.city}
                    onChange={(e) => update('city', e.target.value)}
                    invalid={!!errors.city}
                  />
                  <datalist id="city-options">
                    {CITY_SUGGESTIONS.map((c) => (
                      <option key={c} value={c} />
                    ))}
                  </datalist>
                </>
              )}
            </Field>
            <Field label="Referencias para el repartidor" optional className="sm:col-span-2">
              {(p) => (
                <Textarea
                  {...p}
                  rows={2}
                  value={form.reference}
                  onChange={(e) => update('reference', e.target.value)}
                  placeholder="Torre 2, portería principal. Casa de rejas blancas…"
                  maxLength={200}
                />
              )}
            </Field>
          </div>
        </section>

        <section>
          <SectionTitle icon={Package}>Paquete y despacho</SectionTitle>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <Field label="Descripción del contenido" required error={errors.package_description} className="sm:col-span-2">
              {(p) => (
                <Input
                  {...p}
                  value={form.package_description}
                  onChange={(e) => update('package_description', e.target.value)}
                  invalid={!!errors.package_description}
                  placeholder="Caja mediana — 2 pares de tenis"
                  maxLength={250}
                />
              )}
            </Field>
            <Field label="Peso (kg)" required error={errors.weight_kg}>
              {(p) => (
                <Input
                  {...p}
                  inputMode="decimal"
                  value={form.weight_kg}
                  onChange={(e) => update('weight_kg', e.target.value)}
                  invalid={!!errors.weight_kg}
                />
              )}
            </Field>
            <Field
              label="Asignar repartidor"
              optional
              className="sm:col-span-3"
              hint={
                couriers.isSuccess && activeCouriers.length === 0
                  ? 'Aún no tienes repartidores activos. Puedes crearlos en la sección Repartidores.'
                  : 'Puedes asignarlo ahora o más tarde desde el detalle del pedido.'
              }
            >
              {(p) => (
                <Select {...p} value={form.courier_id} onChange={(e) => update('courier_id', e.target.value)}>
                  <option value="">Sin asignar por ahora</option>
                  {activeCouriers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
        </section>
      </form>
    </Drawer>
  );
}
