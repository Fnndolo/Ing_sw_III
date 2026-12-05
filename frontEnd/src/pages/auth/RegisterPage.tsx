import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight } from 'lucide-react';
import { homePathFor, useAuth } from '../../auth/auth-context';
import { Button } from '../../components/ui/Button';
import { Field, Input, PasswordInput } from '../../components/ui/Form';
import { useToast } from '../../components/ui/toast-context';
import { errorMessage } from '../../lib/api';
import { cn } from '../../lib/cn';
import { slugify } from '../../lib/format';
import { passwordProblem } from '../../lib/password';
import { AuthShell } from './AuthShell';

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const TENANT = /^[a-z0-9][a-z0-9_-]{2,49}$/;

function passwordStrength(pw: string): { score: number; label: string } {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (pw.length >= 12) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) score += 1;
  return { score, label: ['Muy débil', 'Débil', 'Aceptable', 'Buena', 'Fuerte'][score] };
}

export default function RegisterPage() {
  const { user, register } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [form, setForm] = useState({ business_name: '', tenant_id: '', full_name: '', email: '', phone: '', password: '' });
  const [tenantTouched, setTenantTouched] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (user && !loading) return <Navigate to={homePathFor(user)} replace />;

  const strength = passwordStrength(form.password);

  function update(key: keyof typeof form, value: string) {
    setForm((prev) => {
      const next = { ...prev, [key]: value };
      if (key === 'business_name' && !tenantTouched) next.tenant_id = slugify(value);
      return next;
    });
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (form.business_name.trim().length < 2) found.business_name = 'Escribe el nombre de tu comercio.';
    if (!TENANT.test(form.tenant_id)) found.tenant_id = 'Entre 3 y 50 caracteres: minúsculas, números, guiones.';
    if (form.full_name.trim().length < 2) found.full_name = 'Escribe tu nombre.';
    if (!EMAIL.test(form.email.trim())) found.email = 'Ingresa un correo válido.';
    const passwordError = passwordProblem(form.password);
    if (passwordError) found.password = passwordError;
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setError(null);
    setLoading(true);
    try {
      const created = await register({
        business_name: form.business_name.trim(),
        tenant_id: form.tenant_id,
        full_name: form.full_name.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
        phone: form.phone.trim() || undefined,
      });
      toast.success(`¡Bienvenido a DropFlow, ${created.full_name.split(' ')[0]}!`, 'Tu comercio ya está listo para despachar.');
      navigate(homePathFor(created), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
      setLoading(false);
    }
  }

  return (
    <AuthShell>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Crea la cuenta de tu comercio</h1>
      <p className="mt-1.5 text-sm text-slate-500">Empieza a despachar hoy. Sin tarjeta de crédito.</p>

      {error && (
        <div role="alert" className="mt-6 flex gap-2.5 rounded-lg bg-rose-50 px-3.5 py-3 text-sm text-rose-800 ring-1 ring-rose-600/15">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
        <Field label="Nombre del comercio" error={errors.business_name}>
          {(p) => (
            <Input
              {...p}
              autoFocus
              value={form.business_name}
              onChange={(e) => update('business_name', e.target.value)}
              invalid={!!errors.business_name}
              placeholder="Calzado del Sur"
            />
          )}
        </Field>
        <Field label="Identificador del comercio" error={errors.tenant_id} hint="Se usa para aislar tus datos. No se puede cambiar después.">
          {(p) => (
            <Input
              {...p}
              value={form.tenant_id}
              onChange={(e) => {
                setTenantTouched(true);
                update('tenant_id', e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, ''));
              }}
              invalid={!!errors.tenant_id}
              className="font-mono"
              placeholder="calzado-del-sur"
            />
          )}
        </Field>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Tu nombre" error={errors.full_name}>
            {(p) => (
              <Input
                {...p}
                autoComplete="name"
                value={form.full_name}
                onChange={(e) => update('full_name', e.target.value)}
                invalid={!!errors.full_name}
                placeholder="Laura Pérez"
              />
            )}
          </Field>
          <Field label="Celular" optional>
            {(p) => <Input {...p} inputMode="tel" autoComplete="tel" value={form.phone} onChange={(e) => update('phone', e.target.value)} placeholder="300 123 4567" />}
          </Field>
        </div>
        <Field label="Correo electrónico" error={errors.email}>
          {(p) => (
            <Input
              {...p}
              type="email"
              autoComplete="email"
              value={form.email}
              onChange={(e) => update('email', e.target.value)}
              invalid={!!errors.email}
              placeholder="tu@comercio.com"
            />
          )}
        </Field>
        <Field label="Contraseña" error={errors.password}>
          {(p) => (
            <div>
              <PasswordInput
                {...p}
                autoComplete="new-password"
                value={form.password}
                onChange={(e) => update('password', e.target.value)}
                invalid={!!errors.password}
                placeholder="Mínimo 8, con letras y números"
              />
              {form.password && (
                <div className="mt-2 flex items-center gap-2">
                  <div className="flex flex-1 gap-1" aria-hidden>
                    {[0, 1, 2, 3].map((i) => (
                      <span
                        key={i}
                        className={cn(
                          'h-1 flex-1 rounded-full',
                          i < strength.score
                            ? strength.score <= 1
                              ? 'bg-rose-500'
                              : strength.score === 2
                                ? 'bg-amber-500'
                                : 'bg-emerald-500'
                            : 'bg-slate-200',
                        )}
                      />
                    ))}
                  </div>
                  <span className="text-xs text-slate-500">{strength.label}</span>
                </div>
              )}
            </div>
          )}
        </Field>
        <Button type="submit" size="lg" block loading={loading} iconRight={ArrowRight}>
          Crear cuenta
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-slate-500">
        ¿Ya tienes cuenta?{' '}
        <Link to="/login" className="font-semibold text-brand-600 hover:text-brand-700">
          Inicia sesión
        </Link>
      </p>
    </AuthShell>
  );
}
