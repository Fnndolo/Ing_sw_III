import { Compass } from 'lucide-react';
import { homePathFor, useAuth } from '../auth/auth-context';
import { Logo } from '../components/common';
import { ButtonLink } from '../components/ui/Button';

export default function NotFoundPage() {
  const { user } = useAuth();
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-6 text-center">
      <Logo />
      <span className="mt-12 flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-slate-400 shadow-card ring-1 ring-slate-200">
        <Compass className="h-7 w-7" />
      </span>
      <p className="mt-6 text-sm font-semibold text-brand-600">Error 404</p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">Esta página no existe</h1>
      <p className="mt-2 max-w-sm text-slate-500">Puede que el enlace esté incompleto o que la página se haya movido.</p>
      <div className="mt-8 flex gap-3">
        <ButtonLink to={user ? homePathFor(user) : '/'}>{user ? 'Ir a mi panel' : 'Ir al inicio'}</ButtonLink>
        <ButtonLink to="/rastreo" variant="secondary">
          Rastrear un envío
        </ButtonLink>
      </div>
    </div>
  );
}
