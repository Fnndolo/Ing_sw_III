import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  Bike,
  Check,
  CheckCircle2,
  Database,
  KeyRound,
  MapPinned,
  Menu,
  PackageCheck,
  PenLine,
  QrCode,
  ScanLine,
  Search,
  ShieldCheck,
  Smartphone,
  Store,
  Truck,
  UserRound,
  X,
  Zap,
} from 'lucide-react';
import { useAuth, homePathFor } from '../../auth/auth-context';
import { Logo, StatusBadge } from '../../components/common';
import { ButtonLink } from '../../components/ui/Button';
import { cn } from '../../lib/cn';
import { extractTrackingCode } from '../../lib/orders';

const FEATURES = [
  { icon: QrCode, title: 'Guías digitales con QR', text: 'Cada pedido genera una etiqueta térmica imprimible con código QR único y enlace de rastreo.' },
  { icon: Bike, title: 'App para repartidores', text: 'Ruta del día, escáner de guías con la cámara, navegación con Maps o Waze y llamada al cliente.' },
  { icon: PenLine, title: 'Prueba de entrega', text: 'La entrega se certifica con firma digital en pantalla o con un código OTP de 4 dígitos.' },
  { icon: MapPinned, title: 'Rastreo público en tiempo real', text: 'Tu cliente sigue el envío desde el enlace o el QR, sin descargar apps ni crear cuentas.' },
  { icon: BarChart3, title: 'Indicadores de operación', text: 'Pedidos del día, tasa de éxito, tiempo promedio de entrega y desempeño de cada repartidor.' },
  { icon: ShieldCheck, title: 'Seguridad multitenant', text: 'Sesiones JWT, roles y aislamiento por comercio a nivel de base de datos con Oracle VPD.' },
];

const STEPS = [
  { icon: Store, title: 'Registra el pedido', text: 'Captura destinatario, dirección y paquete en segundos.' },
  { icon: QrCode, title: 'Imprime la guía', text: 'Pega la etiqueta con QR y asigna un repartidor.' },
  { icon: Truck, title: 'El repartidor entrega', text: 'Escanea, navega y llega a la dirección correcta.' },
  { icon: PackageCheck, title: 'Entrega certificada', text: 'Firma u OTP, y tu cliente lo ve al instante.' },
];

const PLANS = [
  {
    name: 'Emprendedor',
    price: '$0',
    period: 'para siempre',
    text: 'Para empezar a ordenar tus despachos.',
    features: ['Hasta 50 envíos al mes', '1 repartidor', 'Guías con QR y rastreo público'],
    cta: 'Empezar gratis',
    highlight: false,
  },
  {
    name: 'PyME Pro',
    price: '$89.000',
    period: 'COP / mes',
    text: 'Para comercios que despachan todos los días.',
    features: ['Envíos ilimitados', 'Repartidores ilimitados', 'Firma digital y OTP', 'Indicadores y exportación CSV'],
    cta: 'Probar PyME Pro',
    highlight: true,
  },
  {
    name: 'Empresa',
    price: 'A la medida',
    period: '',
    text: 'Para operaciones con varias sedes.',
    features: ['Todo lo de PyME Pro', 'Integración por API REST', 'Acompañamiento en la implementación'],
    cta: 'Hablemos',
    highlight: false,
  },
];

const STACK = [
  { icon: Database, label: 'Oracle Database 21c' },
  { icon: Zap, label: 'Caché Redis' },
  { icon: ShieldCheck, label: 'JWT + RBAC' },
  { icon: Smartphone, label: 'PWA instalable' },
  { icon: BarChart3, label: 'Prometheus + Grafana' },
];

function TrackForm() {
  const [value, setValue] = useState('');
  const navigate = useNavigate();
  function submit(event: FormEvent) {
    event.preventDefault();
    const raw = value.trim().toUpperCase();
    if (!raw) return;
    navigate(`/track/${extractTrackingCode(raw) ?? (raw.startsWith('DF-') ? raw : `DF-${raw}`)}`);
  }
  return (
    <form onSubmit={submit} className="flex max-w-md gap-2" role="search">
      <div className="relative flex-1">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
        <input
          value={value}
          onChange={(e) => setValue(e.target.value.toUpperCase())}
          placeholder="¿Tienes una guía? DF-XXXXXXXX"
          aria-label="Código de guía para rastrear"
          className="h-11 w-full rounded-xl border-0 bg-white pl-9 pr-3 font-mono text-sm uppercase shadow-sm ring-1 ring-inset ring-slate-300 placeholder:font-sans placeholder:normal-case placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600"
        />
      </div>
      <button type="submit" className="h-11 rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white hover:bg-slate-800">
        Rastrear
      </button>
    </form>
  );
}

function ProductMock() {
  const rows = [
    { code: 'DF-7KQ2M9XA', name: 'Ana María Gómez', zone: 'San Fernando', status: 'IN_TRANSIT' as const },
    { code: 'DF-P4H8N2TC', name: 'Julián Castaño', zone: 'Ciudad Jardín', status: 'DELIVERED' as const },
    { code: 'DF-Z9W3R6LD', name: 'Valentina Ruiz', zone: 'Granada', status: 'CREATED' as const },
  ];
  return (
    <div className="relative">
      <div className="absolute -inset-6 rounded-[2rem] bg-gradient-to-tr from-brand-200/50 via-cyan-100/40 to-transparent blur-2xl" aria-hidden />
      <div className="relative overflow-hidden rounded-2xl bg-white shadow-2xl shadow-slate-900/10 ring-1 ring-slate-200">
        <div className="flex items-center gap-1.5 border-b border-slate-100 bg-slate-50 px-4 py-2.5">
          <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
          <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
          <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
          <span className="ml-3 rounded-md bg-white px-3 py-0.5 text-[11px] text-slate-400 ring-1 ring-slate-200">app.dropflow.co/app</span>
        </div>
        <div className="grid grid-cols-3 gap-3 p-4">
          {[
            { label: 'Creados hoy', value: '18' },
            { label: 'En camino', value: '7' },
            { label: 'Entregas exitosas', value: '96,4%' },
          ].map((k) => (
            <div key={k.label} className="rounded-xl p-3 ring-1 ring-slate-200/80">
              <p className="text-[10px] text-slate-500">{k.label}</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">{k.value}</p>
            </div>
          ))}
        </div>
        <div className="px-4">
          <div className="flex h-24 items-end gap-1.5 rounded-xl px-3 pb-3 pt-4 ring-1 ring-slate-200/80" aria-hidden>
            {[40, 55, 35, 70, 60, 80, 65, 90, 75, 85, 95, 70].map((h, i) => (
              <div key={i} className="flex h-full flex-1 items-end gap-0.5">
                <span className="flex-1 rounded-t-[3px] bg-status-created" style={{ height: `${h}%` }} />
                <span className="flex-1 rounded-t-[3px] bg-status-delivered" style={{ height: `${h * 0.85}%` }} />
              </div>
            ))}
          </div>
        </div>
        <ul className="divide-y divide-slate-100 p-4">
          {rows.map((r) => (
            <li key={r.code} className="flex items-center gap-3 py-2.5">
              <span className="font-mono text-[11px] font-semibold text-slate-900">{r.code}</span>
              <span className="min-w-0 flex-1 truncate text-xs text-slate-600">
                {r.name} · {r.zone}
              </span>
              <StatusBadge status={r.status} />
            </li>
          ))}
        </ul>
      </div>

      <div className="absolute -bottom-10 -left-8 hidden w-64 rounded-2xl bg-white p-4 shadow-xl shadow-slate-900/10 ring-1 ring-slate-200 sm:block">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-500 text-white">
            <CheckCircle2 className="h-5 w-5" />
          </span>
          <div>
            <p className="text-sm font-semibold text-slate-900">Entrega certificada</p>
            <p className="text-xs text-slate-500">Firma digital · 10:42 a. m.</p>
          </div>
        </div>
      </div>
      <div className="absolute -right-4 -top-6 hidden w-52 rounded-2xl bg-ink-900 p-4 text-white shadow-xl sm:block">
        <p className="flex items-center gap-1.5 text-[11px] text-slate-400">
          <ScanLine className="h-3.5 w-3.5" /> App repartidor
        </p>
        <p className="mt-1 text-sm font-semibold">5 de 8 entregas</p>
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
          <div className="h-full w-[62%] rounded-full bg-emerald-400" />
        </div>
      </div>
    </div>
  );
}

export default function LandingPage() {
  const { user } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const links = [
    { href: '#funciones', label: 'Funciones' },
    { href: '#como-funciona', label: 'Cómo funciona' },
    { href: '#planes', label: 'Planes' },
  ];

  return (
    <div className="min-h-screen overflow-x-hidden bg-white">
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-8 px-4 sm:px-6">
          <Link to="/">
            <Logo />
          </Link>
          <nav className="hidden items-center gap-6 md:flex" aria-label="Secciones">
            {links.map((l) => (
              <a key={l.href} href={l.href} className="text-sm font-medium text-slate-600 hover:text-slate-900">
                {l.label}
              </a>
            ))}
            <Link to="/rastreo" className="text-sm font-medium text-slate-600 hover:text-slate-900">
              Rastrear envío
            </Link>
          </nav>
          <div className="ml-auto hidden items-center gap-2 md:flex">
            {user ? (
              <ButtonLink to={homePathFor(user)} iconRight={ArrowRight}>
                Ir a mi panel
              </ButtonLink>
            ) : (
              <>
                <ButtonLink to="/login" variant="ghost">
                  Iniciar sesión
                </ButtonLink>
                <ButtonLink to="/registro">Crear cuenta</ButtonLink>
              </>
            )}
          </div>
          <button
            type="button"
            className="ml-auto rounded-lg p-2 text-slate-600 md:hidden"
            onClick={() => setMenuOpen((v) => !v)}
            aria-label="Menú"
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
        {menuOpen && (
          <div className="space-y-1 border-t border-slate-100 px-4 py-3 md:hidden">
            {links.map((l) => (
              <a key={l.href} href={l.href} onClick={() => setMenuOpen(false)} className="block rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
                {l.label}
              </a>
            ))}
            <Link to="/rastreo" className="block rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
              Rastrear envío
            </Link>
            <div className="grid grid-cols-2 gap-2 pt-2">
              <ButtonLink to="/login" variant="secondary">
                Iniciar sesión
              </ButtonLink>
              <ButtonLink to="/registro">Crear cuenta</ButtonLink>
            </div>
          </div>
        )}
      </header>

      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-grid [mask-image:linear-gradient(to_bottom,white,transparent)]" aria-hidden />
        <div className="relative mx-auto grid max-w-6xl grid-cols-1 items-center gap-16 px-4 pb-24 pt-16 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-24">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 ring-1 ring-brand-600/15">
              <Truck className="h-3.5 w-3.5" /> Plataforma de última milla para PyMEs
            </span>
            <h1 className="mt-6 text-4xl font-semibold leading-[1.1] tracking-tight text-slate-900 sm:text-5xl lg:text-[3.4rem]">
              La última milla de tu negocio, <span className="text-brand-600">bajo control.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-slate-600">
              DropFlow digitaliza tus despachos locales: pedidos, guías con QR, una app para tus repartidores, entregas certificadas y
              rastreo en tiempo real para tus clientes.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <ButtonLink to="/registro" size="lg" iconRight={ArrowRight}>
                Crear cuenta gratis
              </ButtonLink>
              <ButtonLink to="/login" size="lg" variant="secondary">
                Ver la demo
              </ButtonLink>
            </div>
            <div className="mt-10">
              <TrackForm />
            </div>
          </div>
          <ProductMock />
        </div>
      </section>

      <section className="border-y border-slate-100 bg-slate-50/70">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-center gap-x-10 gap-y-4 px-4 py-6 sm:px-6">
          <span className="text-xs font-semibold uppercase tracking-widest text-slate-400">Construido sobre</span>
          {STACK.map((s) => (
            <span key={s.label} className="inline-flex items-center gap-2 text-sm font-medium text-slate-600">
              <s.icon className="h-4 w-4 text-slate-400" /> {s.label}
            </span>
          ))}
        </div>
      </section>

      <section id="funciones" className="scroll-mt-20 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold uppercase tracking-widest text-brand-600">Funciones</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Todo lo que pasa entre tu bodega y la puerta del cliente</h2>
            <p className="mt-4 text-lg text-slate-600">Sin hojas de cálculo, sin llamadas para preguntar «¿dónde va mi pedido?».</p>
          </div>
          <div className="mt-14 grid grid-cols-1 gap-px overflow-hidden rounded-2xl bg-slate-200 ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.title} className="bg-white p-7">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-brand-600/10">
                  <f.icon className="h-5 w-5" />
                </span>
                <h3 className="mt-5 font-semibold text-slate-900">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{f.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="como-funciona" className="scroll-mt-20 bg-ink-900 py-24 text-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <p className="text-sm font-semibold uppercase tracking-widest text-brand-300">Cómo funciona</p>
          <h2 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">De la venta a la entrega certificada en cuatro pasos</h2>
          <ol className="mt-14 grid grid-cols-1 gap-8 md:grid-cols-4">
            {STEPS.map((s, idx) => (
              <li key={s.title} className="relative">
                {idx < STEPS.length - 1 && <span className="absolute left-14 right-0 top-6 hidden h-px bg-white/15 md:block" aria-hidden />}
                <span className="relative flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10 text-brand-200 ring-1 ring-white/15">
                  <s.icon className="h-6 w-6" />
                </span>
                <p className="mt-5 text-xs font-semibold text-slate-500">PASO {idx + 1}</p>
                <h3 className="mt-1 font-semibold">{s.title}</h3>
                <p className="mt-1.5 text-sm text-slate-400">{s.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="py-24">
        <div className="mx-auto grid grid-cols-1 max-w-6xl gap-6 px-4 sm:px-6 lg:grid-cols-3">
          {[
            {
              icon: Store,
              title: 'Para el comercio',
              items: ['Consola web con indicadores', 'Asignación de repartidores', 'Historial y prueba de cada entrega', 'Exportación a CSV'],
            },
            {
              icon: Bike,
              title: 'Para el repartidor',
              items: ['Ruta del día en el celular', 'Escáner QR con la cámara', 'Maps, Waze, llamada y WhatsApp', 'Firma u OTP en sitio'],
            },
            {
              icon: UserRound,
              title: 'Para tu cliente',
              items: ['Enlace de rastreo sin registro', 'Estado en tiempo real', 'Código OTP para recibir', 'Historial del envío'],
            },
          ].map((col) => (
            <div key={col.title} className="rounded-2xl p-7 ring-1 ring-slate-200">
              <col.icon className="h-6 w-6 text-brand-600" />
              <h3 className="mt-4 text-lg font-semibold text-slate-900">{col.title}</h3>
              <ul className="mt-4 space-y-2.5">
                {col.items.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-sm text-slate-600">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" /> {item}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      <section id="planes" className="scroll-mt-20 border-t border-slate-100 bg-slate-50/70 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-sm font-semibold uppercase tracking-widest text-brand-600">Planes</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Precios pensados para PyMEs</h2>
            <p className="mt-4 text-lg text-slate-600">Empieza gratis y crece cuando tu operación lo necesite.</p>
          </div>
          <div className="mx-auto mt-14 grid grid-cols-1 max-w-5xl gap-6 lg:grid-cols-3">
            {PLANS.map((plan) => (
              <div
                key={plan.name}
                className={cn(
                  'relative flex flex-col rounded-2xl bg-white p-7',
                  plan.highlight ? 'shadow-xl shadow-brand-600/10 ring-2 ring-brand-600' : 'ring-1 ring-slate-200',
                )}
              >
                {plan.highlight && (
                  <span className="absolute -top-3 left-7 rounded-full bg-brand-600 px-3 py-0.5 text-xs font-semibold text-white">Más elegido</span>
                )}
                <h3 className="font-semibold text-slate-900">{plan.name}</h3>
                <p className="mt-1 text-sm text-slate-500">{plan.text}</p>
                <p className="mt-6">
                  <span className="text-4xl font-semibold tracking-tight text-slate-900">{plan.price}</span>
                  {plan.period && <span className="ml-1.5 text-sm text-slate-500">{plan.period}</span>}
                </p>
                <ul className="mt-6 flex-1 space-y-2.5">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-start gap-2.5 text-sm text-slate-600">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" /> {f}
                    </li>
                  ))}
                </ul>
                <ButtonLink to="/registro" variant={plan.highlight ? 'primary' : 'secondary'} block className="mt-8">
                  {plan.cta}
                </ButtonLink>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="relative overflow-hidden rounded-3xl bg-brand-600 px-8 py-14 text-center sm:px-16">
            <div className="absolute inset-0 bg-grid opacity-20" aria-hidden />
            <div className="relative">
              <KeyRound className="mx-auto h-8 w-8 text-brand-200" />
              <h2 className="mt-4 text-3xl font-semibold tracking-tight text-white sm:text-4xl">Tus clientes merecen saber dónde va su pedido</h2>
              <p className="mx-auto mt-4 max-w-xl text-lg text-brand-100">Crea tu cuenta, registra tu primer pedido y compártele el enlace de rastreo hoy mismo.</p>
              <div className="mt-8 flex flex-wrap justify-center gap-3">
                <ButtonLink to="/registro" size="lg" variant="secondary" iconRight={ArrowRight}>
                  Crear cuenta gratis
                </ButtonLink>
                <ButtonLink to="/rastreo" size="lg" variant="ghost" className="text-white hover:bg-white/10 hover:text-white">
                  Rastrear un envío
                </ButtonLink>
              </div>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-100">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 py-8 text-sm text-slate-500 sm:flex-row sm:px-6">
          <Logo />
          <p className="text-center">Proyecto académico · Ingeniería de Software III · Institución Universitaria Antonio José Camacho</p>
        </div>
      </footer>
    </div>
  );
}
