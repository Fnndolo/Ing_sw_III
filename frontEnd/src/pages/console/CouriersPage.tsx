import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, KeyRound, Mail, Phone, Power, Smartphone, UserPlus, Users, Wand2 } from 'lucide-react';
import { Card, CopyButton, PageHeader } from '../../components/common';
import { Button } from '../../components/ui/Button';
import { Avatar, Badge, EmptyState, ErrorState, Skeleton } from '../../components/ui/Feedback';
import { Field, Input, PasswordInput } from '../../components/ui/Form';
import { ConfirmDialog, Modal } from '../../components/ui/Overlay';
import { useToast } from '../../components/ui/toast-context';
import { QUERY_KEYS } from '../../layouts/console-context';
import { errorMessage } from '../../lib/api';
import { formatDate, formatPhone } from '../../lib/format';
import { generatePassword, passwordProblem } from '../../lib/password';
import { createUser, getDashboardStats, listUsers, updateUser } from '../../services/dropflow';
import type { User } from '../../types/api';

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

interface Credentials {
  name: string;
  email: string;
  password: string;
}

function NewCourierDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState({ full_name: '', email: '', phone: '', password: generatePassword() });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [created, setCreated] = useState<Credentials | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      createUser({
        full_name: form.full_name.trim(),
        email: form.email.trim().toLowerCase(),
        phone: form.phone.trim() || undefined,
        password: form.password,
        role: 'COURIER',
      }),
    onSuccess: (user) => {
      void queryClient.invalidateQueries({ queryKey: ['users'] });
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      setCreated({ name: user.full_name, email: user.email, password: form.password });
    },
  });

  function close() {
    setForm({ full_name: '', email: '', phone: '', password: generatePassword() });
    setErrors({});
    setCreated(null);
    mutation.reset();
    onClose();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (form.full_name.trim().length < 2) found.full_name = 'Escribe el nombre completo.';
    if (!EMAIL.test(form.email.trim())) found.email = 'Ingresa un correo válido.';
    if (form.phone.trim() && form.phone.replace(/\D/g, '').length < 7) found.phone = 'Teléfono no válido.';
    const passwordError = passwordProblem(form.password);
    if (passwordError) found.password = passwordError;
    setErrors(found);
    if (Object.keys(found).length === 0) mutation.mutate();
  }

  const appUrl = `${window.location.origin}/repartidor`;
  const shareText = created
    ? `Hola ${created.name.split(' ')[0]}, ya tienes acceso a DropFlow.\nApp: ${appUrl}\nCorreo: ${created.email}\nContraseña: ${created.password}`
    : '';

  return (
    <Modal
      open={open}
      onClose={close}
      locked={mutation.isPending}
      title={created ? 'Repartidor creado' : 'Nuevo repartidor'}
      description={created ? undefined : 'Tendrá acceso a la app móvil con las entregas que le asignes.'}
      footer={
        created ? (
          <Button onClick={close}>Listo</Button>
        ) : (
          <>
            <Button variant="secondary" onClick={close} disabled={mutation.isPending}>
              Cancelar
            </Button>
            <Button type="submit" form="new-courier-form" icon={UserPlus} loading={mutation.isPending}>
              Crear repartidor
            </Button>
          </>
        )
      }
    >
      {created ? (
        <div>
          <div className="flex items-center gap-3 rounded-xl bg-emerald-50 px-4 py-3 ring-1 ring-emerald-600/15">
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            <p className="text-sm text-emerald-900">
              <span className="font-semibold">{created.name}</span> ya puede iniciar sesión desde su celular.
            </p>
          </div>
          <p className="mt-5 text-sm font-medium text-slate-700">Comparte estos datos de acceso</p>
          <dl className="mt-2 divide-y divide-slate-100 rounded-xl ring-1 ring-slate-200">
            {[
              { label: 'App', value: appUrl, icon: Smartphone },
              { label: 'Correo', value: created.email, icon: Mail },
              { label: 'Contraseña', value: created.password, icon: KeyRound },
            ].map((row) => (
              <div key={row.label} className="flex items-center gap-3 px-4 py-2.5">
                <row.icon className="h-4 w-4 shrink-0 text-slate-400" />
                <dt className="w-24 text-xs text-slate-500">{row.label}</dt>
                <dd className="min-w-0 flex-1 truncate font-mono text-[13px] text-slate-900">{row.value}</dd>
                <CopyButton value={row.value} />
              </div>
            ))}
          </dl>
          <div className="mt-4 flex flex-wrap gap-2">
            <CopyButton
              value={shareText}
              label="Copiar todo"
              className="rounded-lg px-3 py-2 text-sm font-semibold text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
            >
              Copiar todo
            </CopyButton>
          </div>
          <p className="mt-4 text-xs text-slate-500">Por seguridad, la contraseña no se vuelve a mostrar después de cerrar esta ventana.</p>
        </div>
      ) : (
        <form id="new-courier-form" onSubmit={submit} noValidate className="space-y-4">
          {mutation.isError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{errorMessage(mutation.error)}</div>
          )}
          <Field label="Nombre completo" required error={errors.full_name}>
            {(p) => (
              <Input
                {...p}
                data-autofocus
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                invalid={!!errors.full_name}
                placeholder="Carlos Ríos"
              />
            )}
          </Field>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Correo" required error={errors.email}>
              {(p) => (
                <Input
                  {...p}
                  type="email"
                  autoComplete="off"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  invalid={!!errors.email}
                  placeholder="carlos@tucomercio.com"
                />
              )}
            </Field>
            <Field label="Celular" optional error={errors.phone}>
              {(p) => (
                <Input
                  {...p}
                  inputMode="tel"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  invalid={!!errors.phone}
                  placeholder="300 123 4567"
                />
              )}
            </Field>
          </div>
          <Field label="Contraseña temporal" required error={errors.password} hint="Generada automáticamente; puedes cambiarla.">
            {(p) => (
              <div className="flex gap-2">
                <div className="flex-1">
                  <PasswordInput
                    {...p}
                    autoComplete="new-password"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    invalid={!!errors.password}
                  />
                </div>
                <Button variant="secondary" icon={Wand2} onClick={() => setForm({ ...form, password: generatePassword() })}>
                  Generar
                </Button>
              </div>
            )}
          </Field>
        </form>
      )}
    </Modal>
  );
}

export default function CouriersPage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [newOpen, setNewOpen] = useState(false);
  const [toggleTarget, setToggleTarget] = useState<User | null>(null);

  const couriers = useQuery({ queryKey: QUERY_KEYS.couriers, queryFn: () => listUsers('COURIER') });
  const stats = useQuery({ queryKey: QUERY_KEYS.stats, queryFn: getDashboardStats });
  const statMap = new Map((stats.data?.couriers ?? []).map((c) => [c.courier_id, c]));

  const toggle = useMutation({
    mutationFn: (user: User) => updateUser(user.id, { is_active: !user.is_active }),
    onSuccess: (user) => {
      void queryClient.invalidateQueries({ queryKey: ['users'] });
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      setToggleTarget(null);
      toast.success(user.is_active ? 'Repartidor activado' : 'Repartidor desactivado', user.is_active ? `${user.full_name} ya puede iniciar sesión.` : `${user.full_name} ya no podrá iniciar sesión.`);
    },
    onError: (err) => toast.error('No se pudo actualizar', errorMessage(err)),
  });

  const list = [...(couriers.data ?? [])].sort((a, b) => Number(b.is_active) - Number(a.is_active) || a.full_name.localeCompare(b.full_name));
  const activeCount = list.filter((c) => c.is_active).length;

  return (
    <>
      <PageHeader
        title="Repartidores"
        description={
          couriers.data ? `${activeCount} activos de ${list.length}. Cada uno ve solo las entregas que le asignas.` : 'Tu equipo de reparto.'
        }
        actions={
          <Button icon={UserPlus} onClick={() => setNewOpen(true)}>
            Nuevo repartidor
          </Button>
        }
      />

      {couriers.isError ? (
        <ErrorState message={errorMessage(couriers.error)} onRetry={() => void couriers.refetch()} />
      ) : couriers.isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-48 rounded-xl" />
          ))}
        </div>
      ) : list.length === 0 ? (
        <Card>
          <EmptyState
            icon={Users}
            title="Aún no tienes repartidores"
            description="Crea el primero; recibirá sus datos de acceso para la app móvil."
            action={
              <Button icon={UserPlus} onClick={() => setNewOpen(true)}>
                Nuevo repartidor
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {list.map((courier) => {
            const stat = statMap.get(courier.id);
            return (
              <Card key={courier.id} className={courier.is_active ? 'p-5' : 'p-5 opacity-75'}>
                <div className="flex items-start gap-3">
                  <Avatar name={courier.full_name} size="lg" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <p className="truncate font-semibold text-slate-900">{courier.full_name}</p>
                    </div>
                    <div className="mt-1">
                      {courier.is_active ? <Badge tone="success">Activo</Badge> : <Badge tone="neutral">Inactivo</Badge>}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setToggleTarget(courier)}
                    className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    title={courier.is_active ? 'Desactivar' : 'Activar'}
                    aria-label={courier.is_active ? `Desactivar a ${courier.full_name}` : `Activar a ${courier.full_name}`}
                  >
                    <Power className="h-4 w-4" />
                  </button>
                </div>

                <div className="mt-4 space-y-1.5 text-sm">
                  <p className="flex items-center gap-2 truncate text-slate-600">
                    <Mail className="h-3.5 w-3.5 shrink-0 text-slate-400" /> {courier.email}
                  </p>
                  {courier.phone && (
                    <a href={`tel:${courier.phone}`} className="flex items-center gap-2 text-slate-600 hover:text-brand-600">
                      <Phone className="h-3.5 w-3.5 text-slate-400" /> {formatPhone(courier.phone)}
                    </a>
                  )}
                </div>

                <dl className="mt-4 grid grid-cols-3 divide-x divide-slate-100 rounded-xl bg-slate-50 py-3 text-center ring-1 ring-slate-200/60">
                  <div>
                    <dt className="text-[11px] text-slate-500">Abiertas</dt>
                    <dd className="tabular mt-0.5 text-lg font-semibold text-slate-900">{stat?.assigned_open ?? 0}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-slate-500">Hoy</dt>
                    <dd className="tabular mt-0.5 text-lg font-semibold text-slate-900">{stat?.delivered_today ?? 0}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-slate-500">Total</dt>
                    <dd className="tabular mt-0.5 text-lg font-semibold text-slate-900">{stat?.delivered_total ?? 0}</dd>
                  </div>
                </dl>
                <p className="mt-3 text-xs text-slate-400">Desde el {formatDate(courier.created_at)}</p>
              </Card>
            );
          })}
        </div>
      )}

      <NewCourierDialog open={newOpen} onClose={() => setNewOpen(false)} />

      <ConfirmDialog
        open={toggleTarget !== null}
        onClose={() => setToggleTarget(null)}
        onConfirm={() => toggleTarget && toggle.mutate(toggleTarget)}
        loading={toggle.isPending}
        tone={toggleTarget?.is_active ? 'danger' : 'primary'}
        title={toggleTarget?.is_active ? `¿Desactivar a ${toggleTarget.full_name}?` : `¿Activar a ${toggleTarget?.full_name ?? ''}?`}
        description={
          toggleTarget?.is_active
            ? 'No podrá iniciar sesión ni recibir nuevas asignaciones. Sus entregas abiertas siguen asignadas hasta que las reasignes.'
            : 'Podrá iniciar sesión de nuevo y recibir entregas.'
        }
        confirmLabel={toggleTarget?.is_active ? 'Desactivar' : 'Activar'}
      />
    </>
  );
}
