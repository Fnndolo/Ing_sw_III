import { useQuery } from '@tanstack/react-query';
import { BookOpen, Building2, CreditCard, Database, ExternalLink, Server, ShieldCheck, UserCircle2, Zap } from 'lucide-react';
import { useAuth } from '../../auth/auth-context';
import { Card, CardHeader, CopyButton, KeyValue, PageHeader } from '../../components/common';
import { Avatar, Badge, Skeleton } from '../../components/ui/Feedback';
import { QUERY_KEYS } from '../../layouts/console-context';
import { API_BASE_URL, errorMessage } from '../../lib/api';
import { cn } from '../../lib/cn';
import { formatCop, formatDateTime } from '../../lib/format';
import { getBillingSummary, getHealth } from '../../services/dropflow';

const DEP_LABELS: Record<string, { label: string; icon: typeof Database }> = {
  'oracle-xe': { label: 'Oracle Database 21c XE', icon: Database },
  oracle: { label: 'Oracle Database 21c XE', icon: Database },
  redis: { label: 'Redis (caché de rastreo)', icon: Zap },
};

export default function SettingsPage() {
  const { user } = useAuth();
  const billing = useQuery({ queryKey: QUERY_KEYS.billing, queryFn: getBillingSummary });
  const health = useQuery({ queryKey: QUERY_KEYS.health, queryFn: getHealth, refetchInterval: 30_000 });

  if (!user) return null;
  const trackingExample = `${window.location.origin}/track/DF-XXXXXXXX`;

  return (
    <>
      <PageHeader title="Configuración" description="Datos del comercio, tu cuenta y el estado de la plataforma." />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Comercio" description="Tus datos y pedidos están aislados de los demás comercios." />
          <div className="flex items-start gap-4 px-5 pb-5 pt-4">
            <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-brand-600/10">
              <Building2 className="h-6 w-6" />
            </span>
            <dl className="grid grid-cols-1 flex-1 gap-4 sm:grid-cols-2">
              <KeyValue label="Nombre">{user.business_name}</KeyValue>
              <KeyValue label="Identificador">
                <span className="inline-flex items-center gap-1 font-mono text-[13px]">
                  {user.tenant_id} <CopyButton value={user.tenant_id} />
                </span>
              </KeyValue>
            </dl>
          </div>
        </Card>

        <Card>
          <CardHeader title="Tu cuenta" />
          <div className="flex items-start gap-4 px-5 pb-5 pt-4">
            <Avatar name={user.full_name} size="lg" />
            <dl className="grid grid-cols-1 flex-1 gap-4 sm:grid-cols-2">
              <KeyValue label="Nombre">{user.full_name}</KeyValue>
              <KeyValue label="Rol">
                <Badge tone="brand">
                  <UserCircle2 className="h-3 w-3" /> Administrador
                </Badge>
              </KeyValue>
              <KeyValue label="Correo" className="sm:col-span-2">
                {user.email}
              </KeyValue>
            </dl>
          </div>
        </Card>

        <Card>
          <CardHeader title="Plan" />
          <div className="px-5 pb-5 pt-4">
            {billing.isLoading ? (
              <Skeleton className="h-16" />
            ) : billing.isError ? (
              <p className="text-sm text-slate-500">{errorMessage(billing.error)}</p>
            ) : billing.data ? (
              <div className="flex items-center gap-4">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-900 text-white">
                  <CreditCard className="h-6 w-6" />
                </span>
                <div className="flex-1">
                  <p className="font-semibold text-slate-900">{billing.data.plan}</p>
                  <p className="text-sm text-slate-500">{formatCop(billing.data.monthly_fee_cop)} / mes</p>
                </div>
                <Badge tone={billing.data.status === 'ACTIVE' ? 'success' : 'warning'}>
                  {billing.data.status === 'ACTIVE' ? 'Activo' : billing.data.status}
                </Badge>
              </div>
            ) : null}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Estado de la plataforma"
            description={health.data ? `Verificado ${formatDateTime(health.data.checked_at)}` : undefined}
            action={
              health.data && (
                <Badge tone={health.data.status === 'healthy' ? 'success' : health.data.status === 'degraded' ? 'warning' : 'danger'}>
                  {health.data.status === 'healthy' ? 'Operativo' : health.data.status === 'degraded' ? 'Degradado' : 'Caído'}
                </Badge>
              )
            }
          />
          <ul className="space-y-2 px-5 pb-5 pt-4">
            {health.isLoading && <Skeleton className="h-24" />}
            {health.isError && <li className="text-sm text-rose-600">No hay conexión con la API ({errorMessage(health.error)}).</li>}
            {health.data && (
              <li className="flex items-center gap-3 rounded-lg bg-slate-50 px-3 py-2.5 ring-1 ring-slate-200/60">
                <Server className="h-4 w-4 text-slate-400" />
                <span className="flex-1 text-sm text-slate-700">
                  {health.data.service} <span className="text-slate-400">v{health.data.version}</span>
                </span>
                <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden />
                <span className="text-xs text-slate-500">{health.data.environment}</span>
              </li>
            )}
            {health.data?.dependencies.map((dep) => {
              const meta = DEP_LABELS[dep.name.toLowerCase()] ?? { label: dep.name, icon: Server };
              return (
                <li key={dep.name} className="flex items-center gap-3 rounded-lg bg-slate-50 px-3 py-2.5 ring-1 ring-slate-200/60">
                  <meta.icon className="h-4 w-4 text-slate-400" />
                  <span className="flex-1 text-sm text-slate-700">{meta.label}</span>
                  <span
                    className={cn(
                      'h-2 w-2 rounded-full',
                      dep.status === 'healthy' ? 'bg-emerald-500' : dep.status === 'degraded' ? 'bg-amber-500' : 'bg-rose-500',
                    )}
                    aria-hidden
                  />
                  <span className="text-xs text-slate-500">{dep.status === 'healthy' ? 'Operativo' : dep.detail || dep.status}</span>
                </li>
              );
            })}
          </ul>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Integración y seguridad" />
          <div className="grid grid-cols-1 gap-6 px-5 pb-5 pt-4 md:grid-cols-3">
            <div>
              <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <BookOpen className="h-4 w-4 text-slate-400" /> API REST
              </p>
              <p className="mt-1 text-sm text-slate-500">Documentación OpenAPI interactiva de todos los endpoints.</p>
              <a
                href={`${API_BASE_URL}/docs`}
                target="_blank"
                rel="noreferrer"
                className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-brand-600 hover:text-brand-700"
              >
                Abrir documentación <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
            <div>
              <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <ExternalLink className="h-4 w-4 text-slate-400" /> Rastreo público
              </p>
              <p className="mt-1 text-sm text-slate-500">Cada guía tiene un enlace público que tu cliente abre sin crear cuenta:</p>
              <p className="mt-2 truncate rounded-md bg-slate-50 px-2 py-1 font-mono text-xs text-slate-600 ring-1 ring-slate-200">{trackingExample}</p>
            </div>
            <div>
              <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <ShieldCheck className="h-4 w-4 text-slate-400" /> Aislamiento de datos
              </p>
              <p className="mt-1 text-sm text-slate-500">
                Sesiones con JWT firmado y control de acceso por rol. En la base de datos, Oracle VPD filtra cada consulta por comercio.
              </p>
            </div>
          </div>
        </Card>
      </div>
    </>
  );
}
