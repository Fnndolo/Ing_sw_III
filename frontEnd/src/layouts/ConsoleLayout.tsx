import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  BookOpen,
  ChevronsUpDown,
  ExternalLink,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Plus,
  Search,
  Settings,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../auth/auth-context';
import { Logo } from '../components/common';
import { Avatar } from '../components/ui/Feedback';
import { Button } from '../components/ui/Button';
import { API_BASE_URL } from '../lib/api';
import { cn } from '../lib/cn';
import { getDashboardStats, getHealth } from '../services/dropflow';
import NewOrderDrawer from '../pages/console/components/NewOrderDrawer';
import { QUERY_KEYS, type ConsoleContext } from './console-context';

const NAV = [
  { to: '/app', label: 'Inicio', icon: LayoutDashboard, end: true },
  { to: '/app/pedidos', label: 'Pedidos', icon: Package, end: false, badge: 'open' as const },
  { to: '/app/repartidores', label: 'Repartidores', icon: Users, end: false },
  { to: '/app/configuracion', label: 'Configuración', icon: Settings, end: false },
];

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth();
  const stats = useQuery({ queryKey: QUERY_KEYS.stats, queryFn: getDashboardStats, refetchInterval: 30_000 });
  const openCount = stats.data ? stats.data.totals.created + stats.data.totals.in_transit : null;

  return (
    <div className="flex h-full flex-col bg-ink-900 text-slate-300">
      <div className="flex h-16 items-center px-5">
        <Link to="/app" onClick={onNavigate}>
          <Logo tone="light" />
        </Link>
      </div>

      <div className="mx-3 mb-4 rounded-xl bg-white/[0.04] px-3 py-2.5 ring-1 ring-white/[0.06]">
        <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">Comercio</p>
        <p className="mt-0.5 truncate text-sm font-semibold text-white">{user?.business_name}</p>
        <p className="truncate font-mono text-[11px] text-slate-500">{user?.tenant_id}</p>
      </div>

      <nav className="flex-1 space-y-0.5 px-3" aria-label="Navegación principal">
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                isActive ? 'bg-white/10 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-slate-100',
              )
            }
          >
            <item.icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
            <span className="flex-1">{item.label}</span>
            {item.badge === 'open' && openCount !== null && openCount > 0 && (
              <span className="tabular rounded-full bg-brand-500/20 px-2 py-0.5 text-[11px] font-semibold text-brand-200">
                {openCount}
              </span>
            )}
          </NavLink>
        ))}

        <div className="pt-6">
          <p className="px-3 pb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">Recursos</p>
          <a
            href="/rastreo"
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-400 hover:bg-white/5 hover:text-slate-100"
          >
            <ExternalLink className="h-[18px] w-[18px]" aria-hidden />
            Rastreo público
          </a>
          <a
            href={`${API_BASE_URL}/docs`}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-400 hover:bg-white/5 hover:text-slate-100"
          >
            <BookOpen className="h-[18px] w-[18px]" aria-hidden />
            Documentación API
          </a>
        </div>
      </nav>

      <div className="border-t border-white/[0.06] p-3">
        <div className="flex items-center gap-3 rounded-lg px-2 py-2">
          <Avatar name={user?.full_name ?? '?'} size="sm" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
            <p className="truncate text-xs text-slate-500">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={() => logout()}
            className="rounded-lg p-2 text-slate-400 hover:bg-white/10 hover:text-white"
            title="Cerrar sesión"
            aria-label="Cerrar sesión"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

function SystemStatus() {
  const health = useQuery({ queryKey: QUERY_KEYS.health, queryFn: getHealth, refetchInterval: 60_000 });
  const status = health.data?.status;
  const tone =
    status === 'healthy' ? 'bg-emerald-500' : status === 'degraded' ? 'bg-amber-500' : health.isError ? 'bg-rose-500' : 'bg-slate-300';
  const label =
    status === 'healthy'
      ? 'Sistemas operativos'
      : status === 'degraded'
        ? 'Servicio degradado'
        : health.isError
          ? 'Sin conexión con la API'
          : 'Verificando…';
  return (
    <Link
      to="/app/configuracion"
      className="hidden items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 lg:inline-flex"
    >
      <span className={cn('h-2 w-2 rounded-full', tone)} aria-hidden />
      {label}
    </Link>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return undefined;
    function onClick(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener('mousedown', onClick);
    return () => document.removeEventListener('mousedown', onClick);
  }, [open]);

  if (!user) return null;
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2 rounded-lg py-1 pl-1 pr-2 hover:bg-slate-100"
        aria-expanded={open}
        aria-haspopup="menu"
      >
        <Avatar name={user.full_name} size="sm" />
        <span className="hidden text-sm font-medium text-slate-700 sm:block">{user.full_name.split(' ')[0]}</span>
        <ChevronsUpDown className="hidden h-3.5 w-3.5 text-slate-400 sm:block" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 mt-2 w-64 animate-slide-up rounded-xl bg-white p-1.5 shadow-pop ring-1 ring-slate-200">
          <div className="px-3 py-2.5">
            <p className="text-sm font-semibold text-slate-900">{user.full_name}</p>
            <p className="truncate text-xs text-slate-500">{user.email}</p>
            <p className="mt-1.5 inline-flex rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
              Administrador · {user.business_name}
            </p>
          </div>
          <div className="my-1 h-px bg-slate-100" />
          <Link
            to="/app/configuracion"
            role="menuitem"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
          >
            <Settings className="h-4 w-4 text-slate-400" /> Configuración
          </Link>
          <button
            type="button"
            role="menuitem"
            onClick={() => logout()}
            className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-rose-600 hover:bg-rose-50"
          >
            <LogOut className="h-4 w-4" /> Cerrar sesión
          </button>
        </div>
      )}
    </div>
  );
}

export default function ConsoleLayout() {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [newOrderOpen, setNewOrderOpen] = useState(false);
  const [search, setSearch] = useState('');
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    setMobileNavOpen(false);
  }, [location.pathname]);

  function handleSearch(event: FormEvent) {
    event.preventDefault();
    const q = search.trim();
    navigate(q ? `/app/pedidos?q=${encodeURIComponent(q)}` : '/app/pedidos');
    setSearch('');
  }

  const context: ConsoleContext = { openNewOrder: () => setNewOrderOpen(true) };

  return (
    <div className="min-h-screen bg-canvas">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 lg:block">
        <Sidebar />
      </aside>

      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 animate-fade-in bg-slate-950/50" onClick={() => setMobileNavOpen(false)} />
          <div className="relative h-full w-72 animate-slide-up">
            <Sidebar onNavigate={() => setMobileNavOpen(false)} />
            <button
              type="button"
              onClick={() => setMobileNavOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-white/10"
              aria-label="Cerrar menú"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200/80 bg-white/85 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            onClick={() => setMobileNavOpen(true)}
            className="-ml-1 rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
            aria-label="Abrir menú"
          >
            <Menu className="h-5 w-5" />
          </button>

          <form onSubmit={handleSearch} className="relative max-w-md flex-1" role="search">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar guía, cliente, teléfono o barrio…"
              aria-label="Buscar pedidos"
              className="h-9 w-full rounded-lg border-0 bg-slate-100/80 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:bg-white focus:ring-2 focus:ring-brand-600"
            />
          </form>

          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            <SystemStatus />
            <Button size="sm" icon={Plus} onClick={() => setNewOrderOpen(true)} className="hidden sm:inline-flex">
              Nuevo pedido
            </Button>
            <button
              type="button"
              onClick={() => setNewOrderOpen(true)}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-white sm:hidden"
              aria-label="Nuevo pedido"
            >
              <Plus className="h-5 w-5" />
            </button>
            <UserMenu />
          </div>
        </header>

        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet context={context} />
        </main>
      </div>

      <NewOrderDrawer open={newOrderOpen} onClose={() => setNewOrderOpen(false)} />
    </div>
  );
}
