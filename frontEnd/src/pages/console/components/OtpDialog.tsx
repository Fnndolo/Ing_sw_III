import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { KeyRound, MessageCircle, RefreshCw } from 'lucide-react';
import { CopyButton } from '../../../components/common';
import { Button } from '../../../components/ui/Button';
import { ErrorState, Spinner } from '../../../components/ui/Feedback';
import { Modal } from '../../../components/ui/Overlay';
import { QUERY_KEYS } from '../../../layouts/console-context';
import { errorMessage } from '../../../lib/api';
import { firstName, formatTime, phoneDigits } from '../../../lib/format';
import { trackingUrl } from '../../../lib/orders';
import { issueOtp } from '../../../services/dropflow';
import type { IssuedOtp, Order } from '../../../types/api';

function useCountdown(target: string | undefined) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!target) return undefined;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [target]);
  if (!target) return null;
  const remaining = Math.max(0, Math.floor((new Date(target).getTime() - now) / 1000));
  return { remaining, label: `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, '0')}` };
}

interface OtpDialogProps {
  order: Order | null;
  onClose: () => void;
}

export function OtpDialog({ order, onClose }: OtpDialogProps) {
  const queryClient = useQueryClient();
  const [issued, setIssued] = useState<IssuedOtp | null>(null);
  const mutation = useMutation({
    mutationFn: (orderId: string) => issueOtp(orderId),
    onSuccess: (data) => {
      setIssued(data);
      void queryClient.invalidateQueries({ queryKey: QUERY_KEYS.order(data.order_id) });
    },
  });
  const countdown = useCountdown(issued?.expires_at);
  const { mutate, reset } = mutation;
  const orderId = order?.id;

  useEffect(() => {
    if (orderId) {
      setIssued(null);
      mutate(orderId);
    } else {
      reset();
    }
  }, [orderId, mutate, reset]);

  const message =
    order && issued
      ? `Hola ${firstName(order.recipient_name)}, tu pedido ${order.tracking_code} va en camino. ` +
        `Cuando llegue el repartidor, dale este código para confirmar la entrega: ${issued.otp_code}. ` +
        `Rastrea tu envío aquí: ${trackingUrl(order.tracking_code)}`
      : '';
  const expired = countdown?.remaining === 0;

  return (
    <Modal
      open={order !== null}
      onClose={onClose}
      size="sm"
      title="Código de entrega (OTP)"
      description={order ? `${order.tracking_code} · ${order.recipient_name}` : undefined}
      footer={
        <>
          <Button variant="secondary" icon={RefreshCw} onClick={() => order && mutate(order.id)} disabled={mutation.isPending}>
            Generar otro
          </Button>
          {order && issued && (
            <a
              href={`https://wa.me/${phoneDigits(order.recipient_phone)}?text=${encodeURIComponent(message)}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-emerald-600 px-4 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700"
            >
              <MessageCircle className="h-4 w-4" /> Enviar por WhatsApp
            </a>
          )}
        </>
      }
    >
      {mutation.isPending && (
        <div className="flex flex-col items-center gap-3 py-8 text-sm text-slate-500">
          <Spinner className="h-6 w-6 text-brand-600" /> Generando código seguro…
        </div>
      )}
      {mutation.isError && <ErrorState message={errorMessage(mutation.error)} />}
      {issued && !mutation.isPending && (
        <div className="text-center">
          <div className="mx-auto mb-4 flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 text-brand-600">
            <KeyRound className="h-5 w-5" />
          </div>
          <p className="text-sm text-slate-600">Comparte este código solo con el destinatario.</p>
          <div className="mt-4 flex items-center justify-center gap-2" aria-label={`Código ${issued.otp_code.split('').join(' ')}`}>
            {issued.otp_code.split('').map((digit, idx) => (
              <span
                key={idx}
                className="flex h-16 w-14 items-center justify-center rounded-xl bg-slate-50 font-mono text-3xl font-bold text-slate-900 ring-1 ring-slate-200"
              >
                {digit}
              </span>
            ))}
            <CopyButton value={issued.otp_code} label="Copiar código" className="ml-1" />
          </div>
          <p className={expired ? 'mt-4 text-sm font-medium text-rose-600' : 'mt-4 text-sm text-slate-500'}>
            {expired
              ? 'El código expiró. Genera uno nuevo.'
              : `Vence a las ${formatTime(issued.expires_at)} · quedan ${countdown?.label ?? ''}`}
          </p>
          <p className="mt-4 rounded-lg bg-slate-50 px-4 py-3 text-left text-xs leading-relaxed text-slate-600 ring-1 ring-slate-200/70">
            El repartidor pedirá este código al entregar el paquete. Generar uno nuevo invalida el anterior.
          </p>
        </div>
      )}
    </Modal>
  );
}
