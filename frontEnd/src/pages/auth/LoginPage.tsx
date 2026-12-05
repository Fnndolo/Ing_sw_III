import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, Bike, Clock, Store } from 'lucide-react';
import { homePathFor, useAuth } from '../../auth/auth-context';
import { Button } from '../../components/ui/Button';
import { Field, Input, PasswordInput } from '../../components/ui/Form';
import { errorMessage } from '../../lib/api';
import { AuthShell } from './AuthShell';

const DEMO_ENABLED = import.meta.env.DEV || import.meta.env.VITE_DEMO_MODE === 'true';
const DEMO_PASSWORD = 'DropFlow2026!';
const DEMO_ACCOUNTS = [
  { label: 'Administrador del comercio', email: 'admin@tiendacali.test', icon: Store },
  { label: 'Repartidor', email: 'carlos.rios@tiendacali.test', icon: Bike },
];

export default function LoginPage() {
  const { user, login, sessionExpired } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (user && !loading) return <Navigate to={homePathFor(user)} replace />;

  async function doLogin(emailValue: string, passwordValue: string) {
    setError(null);
    setLoading(true);
    try {
      const logged = await login(emailValue, passwordValue);
      const home = homePathFor(logged);
      navigate(from && from.startsWith(home) ? from : home, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError('Ingresa tu correo y contraseña.');
      return;
    }
    void doLogin(email, password);
  }

  return (
    <AuthShell>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Inicia sesión</h1>
      <p className="mt-1.5 text-sm text-slate-500">Accede a la consola de tu comercio o a tu ruta de reparto.</p>

      {sessionExpired && !error && (
        <div className="mt-6 flex gap-2.5 rounded-lg bg-amber-50 px-3.5 py-3 text-sm text-amber-900 ring-1 ring-amber-600/20">
          <Clock className="mt-0.5 h-4 w-4 shrink-0" /> Tu sesión expiró. Vuelve a iniciar sesión para continuar.
        </div>
      )}
      {error && (
        <div role="alert" className="mt-6 flex gap-2.5 rounded-lg bg-rose-50 px-3.5 py-3 text-sm text-rose-800 ring-1 ring-rose-600/15">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
        <Field label="Correo electrónico">
          {(p) => (
            <Input
              {...p}
              type="email"
              autoComplete="email"
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="tu@comercio.com"
              inputSize="lg"
            />
          )}
        </Field>
        <Field label="Contraseña">
          {(p) => (
            <PasswordInput
              {...p}
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              inputSize="lg"
            />
          )}
        </Field>
        <Button type="submit" size="lg" block loading={loading} iconRight={ArrowRight}>
          Entrar
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-slate-500">
        ¿Tu comercio aún no usa DropFlow?{' '}
        <Link to="/registro" className="font-semibold text-brand-600 hover:text-brand-700">
          Crea una cuenta
        </Link>
      </p>

      {DEMO_ENABLED && (
        <div className="mt-8 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Cuentas de demostración</p>
          <div className="mt-3 space-y-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                disabled={loading}
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(DEMO_PASSWORD);
                  void doLogin(acc.email, DEMO_PASSWORD);
                }}
                className="flex w-full items-center gap-3 rounded-lg bg-white px-3 py-2.5 text-left ring-1 ring-slate-200 transition hover:ring-brand-400 disabled:opacity-60"
              >
                <acc.icon className="h-4 w-4 text-brand-600" />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium text-slate-900">{acc.label}</span>
                  <span className="block truncate text-xs text-slate-500">{acc.email}</span>
                </span>
                <ArrowRight className="h-4 w-4 text-slate-300" />
              </button>
            ))}
          </div>
          <p className="mt-2.5 text-xs text-slate-500">
            Contraseña: <span className="font-mono">{DEMO_PASSWORD}</span>
          </p>
        </div>
      )}
    </AuthShell>
  );
}
