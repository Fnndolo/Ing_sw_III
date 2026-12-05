import { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { Route as RouteIcon, ScanLine, UserRound, WifiOff } from 'lucide-react';
import { cn } from '../lib/cn';

function useOnline() {
  const [online, setOnline] = useState(() => navigator.onLine);
  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener('online', up);
    window.addEventListener('offline', down);
    return () => {
      window.removeEventListener('online', up);
      window.removeEventListener('offline', down);
    };
  }, []);
  return online;
}

const TABS = [
  { to: '/repartidor', label: 'Mi ruta', icon: RouteIcon, end: true },
  { to: '/repartidor/escanear', label: 'Escanear', icon: ScanLine, end: false, primary: true },
  { to: '/repartidor/perfil', label: 'Perfil', icon: UserRound, end: false },
];

export default function CourierLayout() {
  const online = useOnline();
  return (
    <div className="min-h-screen bg-slate-200/60">
      <div className="relative mx-auto flex min-h-screen max-w-md flex-col bg-canvas shadow-xl shadow-slate-300/40">
        {!online && (
          <div className="sticky top-0 z-30 flex items-center justify-center gap-2 bg-amber-500 px-4 py-1.5 text-xs font-semibold text-amber-950">
            <WifiOff className="h-3.5 w-3.5" /> Sin conexión — los cambios se enviarán cuando vuelva la señal
          </div>
        )}
        <main className="flex-1 pb-28">
          <Outlet />
        </main>
        <nav
          className="safe-bottom fixed bottom-0 left-1/2 z-20 w-full max-w-md -translate-x-1/2 border-t border-slate-200 bg-white/95 px-6 pt-2 backdrop-blur"
          aria-label="Navegación del repartidor"
        >
          <ul className="flex items-end justify-around">
            {TABS.map((tab) => (
              <li key={tab.to}>
                <NavLink
                  to={tab.to}
                  end={tab.end}
                  className={({ isActive }) =>
                    cn(
                      'flex flex-col items-center gap-1 text-[11px] font-semibold',
                      tab.primary ? '-mt-6' : 'pb-1',
                      isActive ? 'text-brand-600' : 'text-slate-400',
                    )
                  }
                >
                  {tab.primary ? (
                    <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-lg shadow-brand-600/30 ring-4 ring-white">
                      <tab.icon className="h-6 w-6" />
                    </span>
                  ) : (
                    <tab.icon className="h-6 w-6" />
                  )}
                  {tab.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </div>
  );
}
