import { useEffect, useState } from 'react';
import { Building2, Download, LogOut, Mail, Phone, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../auth/auth-context';
import { Avatar } from '../../components/ui/Feedback';
import { Button } from '../../components/ui/Button';
import { formatPhone } from '../../lib/format';
import { useCourierRoute } from './courier-data';

interface InstallPromptEvent extends Event {
  prompt: () => Promise<void>;
}

function useInstallPrompt() {
  const [event, setEvent] = useState<InstallPromptEvent | null>(null);
  useEffect(() => {
    const handler = (e: Event) => {
      e.preventDefault();
      setEvent(e as InstallPromptEvent);
    };
    window.addEventListener('beforeinstallprompt', handler);
    return () => window.removeEventListener('beforeinstallprompt', handler);
  }, []);
  return event;
}

export default function CourierProfilePage() {
  const { user, logout } = useAuth();
  const route = useCourierRoute();
  const installPrompt = useInstallPrompt();
  const standalone = window.matchMedia('(display-mode: standalone)').matches;

  if (!user) return null;
  const deliveredAll = route.data?.all.filter((o) => o.status === 'DELIVERED').length ?? 0;

  return (
    <div className="px-4 pt-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Perfil</h1>

      <section className="mt-5 flex flex-col items-center rounded-2xl bg-white p-6 text-center shadow-card ring-1 ring-slate-200/80">
        <Avatar name={user.full_name} size="lg" className="h-16 w-16 text-xl" />
        <p className="mt-3 text-lg font-semibold text-slate-900">{user.full_name}</p>
        <p className="text-sm text-slate-500">Repartidor</p>
        <div className="mt-5 grid w-full grid-cols-2 divide-x divide-slate-100 rounded-xl bg-slate-50 py-3 ring-1 ring-slate-200/60">
          <div>
            <p className="tabular text-xl font-semibold text-slate-900">{route.data?.deliveredToday.length ?? '—'}</p>
            <p className="text-xs text-slate-500">Entregadas hoy</p>
          </div>
          <div>
            <p className="tabular text-xl font-semibold text-slate-900">{route.data ? deliveredAll : '—'}</p>
            <p className="text-xs text-slate-500">Entregadas en total</p>
          </div>
        </div>
      </section>

      <section className="mt-3 divide-y divide-slate-100 rounded-2xl bg-white shadow-card ring-1 ring-slate-200/80">
        {[
          { icon: Building2, label: 'Comercio', value: user.business_name },
          { icon: Mail, label: 'Correo', value: user.email },
          ...(user.phone ? [{ icon: Phone, label: 'Celular', value: formatPhone(user.phone) }] : []),
        ].map((row) => (
          <div key={row.label} className="flex items-center gap-3 px-4 py-3.5">
            <row.icon className="h-5 w-5 text-slate-400" />
            <div className="min-w-0">
              <p className="text-xs text-slate-500">{row.label}</p>
              <p className="truncate text-sm font-medium text-slate-900">{row.value}</p>
            </div>
          </div>
        ))}
      </section>

      {!standalone && (
        <section className="mt-3 rounded-2xl bg-brand-50 p-4 ring-1 ring-brand-600/10">
          <p className="flex items-center gap-2 text-sm font-semibold text-brand-900">
            <Download className="h-4 w-4" /> Instala DropFlow en tu celular
          </p>
          <p className="mt-1 text-sm text-brand-800/80">
            Ábrela como una app, a pantalla completa y con acceso rápido desde el inicio.
          </p>
          {installPrompt ? (
            <Button size="sm" className="mt-3" onClick={() => void installPrompt.prompt()}>
              Instalar app
            </Button>
          ) : (
            <p className="mt-2 text-xs text-brand-800/70">En el menú del navegador elige «Agregar a la pantalla de inicio».</p>
          )}
        </section>
      )}

      <p className="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-400">
        <ShieldCheck className="h-3.5 w-3.5" /> Solo ves las entregas que te asigna tu comercio.
      </p>

      <Button variant="secondary" size="lg" block icon={LogOut} className="mt-4 text-rose-600" onClick={() => logout()}>
        Cerrar sesión
      </Button>
    </div>
  );
}
