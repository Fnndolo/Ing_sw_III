import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, MapPinned, QrCode, ShieldCheck } from 'lucide-react';
import { Logo } from '../../components/common';

const POINTS = [
  { icon: QrCode, title: 'Guías con QR en segundos', text: 'Cada pedido sale con etiqueta imprimible y enlace de rastreo.' },
  { icon: MapPinned, title: 'Repartidores conectados', text: 'Ruta del día, navegación y escaneo desde el celular.' },
  { icon: CheckCircle2, title: 'Entregas certificadas', text: 'Firma digital o código OTP como prueba de entrega.' },
  { icon: ShieldCheck, title: 'Datos aislados por comercio', text: 'JWT, roles y Oracle VPD protegen cada consulta.' },
];

export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen bg-white">
      <div className="flex w-full flex-col px-6 py-8 sm:px-10 lg:w-[46%] lg:px-16 xl:px-24">
        <Link to="/" className="w-fit">
          <Logo />
        </Link>
        <div className="flex flex-1 items-center py-10">
          <div className="mx-auto w-full max-w-sm">{children}</div>
        </div>
        <p className="text-xs text-slate-400">© {new Date().getFullYear()} DropFlow · Ingeniería de Software III · UNIAJC</p>
      </div>

      <div className="relative hidden flex-1 overflow-hidden bg-ink-900 lg:flex">
        <div className="absolute inset-0 bg-grid opacity-40" aria-hidden />
        <div className="absolute -right-32 -top-32 h-96 w-96 rounded-full bg-brand-600/30 blur-3xl" aria-hidden />
        <div className="absolute -bottom-40 left-10 h-96 w-96 rounded-full bg-cyan-500/20 blur-3xl" aria-hidden />
        <div className="relative flex flex-1 flex-col justify-center px-14 xl:px-20">
          <p className="text-sm font-semibold uppercase tracking-widest text-brand-300">Última milla para PyMEs</p>
          <h2 className="mt-4 max-w-lg text-4xl font-semibold leading-tight tracking-tight text-white">
            Despacha más, con menos llamadas y cero planillas.
          </h2>
          <ul className="mt-10 grid max-w-xl gap-6">
            {POINTS.map((p) => (
              <li key={p.title} className="flex gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 text-brand-200 ring-1 ring-white/10">
                  <p.icon className="h-5 w-5" />
                </span>
                <div>
                  <p className="font-semibold text-white">{p.title}</p>
                  <p className="text-sm text-slate-400">{p.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
