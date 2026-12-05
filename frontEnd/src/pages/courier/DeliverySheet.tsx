import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CheckCircle2, KeyRound, PenLine, X } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { errorMessage } from '../../lib/api';
import { cn } from '../../lib/cn';
import type { Order } from '../../types/api';
import { SignaturePad } from './SignaturePad';

type Mode = 'SIGNATURE' | 'OTP';

interface DeliverySheetProps {
  order: Order;
  open: boolean;
  onClose: () => void;
  onConfirm: (proof: { signature_data?: string; otp_code?: string }) => Promise<void>;
}

function OtpBoxes({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  useEffect(() => {
    inputRef.current?.focus();
  }, []);
  return (
    <div className="relative mx-auto w-fit" onClick={() => inputRef.current?.focus()}>
      <div className="flex gap-3" aria-hidden>
        {[0, 1, 2, 3].map((i) => (
          <span
            key={i}
            className={cn(
              'flex h-16 w-14 items-center justify-center rounded-2xl bg-white font-mono text-3xl font-bold text-slate-900 ring-1',
              i === value.length ? 'ring-2 ring-brand-500' : 'ring-slate-300',
            )}
          >
            {value[i] ?? ''}
          </span>
        ))}
      </div>
      <input
        ref={inputRef}
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={4}
        value={value}
        onChange={(e) => onChange(e.target.value.replace(/\D/g, '').slice(0, 4))}
        aria-label="Código OTP de 4 dígitos"
        className="absolute inset-0 h-full w-full cursor-text opacity-0"
      />
    </div>
  );
}

export function DeliverySheet({ order, open, onClose, onConfirm }: DeliverySheetProps) {
  const [mode, setMode] = useState<Mode>('SIGNATURE');
  const [signature, setSignature] = useState<string | null>(null);
  const [otp, setOtp] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (open) {
      setError(null);
      setOtp('');
      setSignature(null);
    }
  }, [open]);

  if (!open) return null;

  const ready = mode === 'SIGNATURE' ? Boolean(signature) : otp.length === 4;

  async function confirm() {
    setError(null);
    setLoading(true);
    try {
      await onConfirm(mode === 'SIGNATURE' ? { signature_data: signature ?? undefined } : { otp_code: otp });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center">
      <div className="absolute inset-0 animate-fade-in bg-slate-950/50" onClick={() => !loading && onClose()} />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Confirmar entrega"
        className="safe-bottom relative w-full max-w-md animate-sheet-up rounded-t-3xl bg-canvas px-5 pt-3"
      >
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-slate-300" aria-hidden />
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Confirmar entrega</h2>
            <p className="text-sm text-slate-500">
              {order.recipient_name} · <span className="font-mono">{order.tracking_code}</span>
            </p>
          </div>
          <button type="button" onClick={onClose} disabled={loading} className="rounded-full p-2 text-slate-400 hover:bg-slate-200" aria-label="Cerrar">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-1 rounded-xl bg-slate-200/70 p-1" role="tablist" aria-label="Método de verificación">
          {(
            [
              { value: 'SIGNATURE', label: 'Firma', icon: PenLine },
              { value: 'OTP', label: 'Código OTP', icon: KeyRound },
            ] as const
          ).map((tab) => (
            <button
              key={tab.value}
              type="button"
              role="tab"
              aria-selected={mode === tab.value}
              onClick={() => {
                setMode(tab.value);
                setError(null);
              }}
              className={cn(
                'flex h-10 items-center justify-center gap-2 rounded-lg text-sm font-semibold transition',
                mode === tab.value ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500',
              )}
            >
              <tab.icon className="h-4 w-4" /> {tab.label}
            </button>
          ))}
        </div>

        <div className="mt-5 min-h-[250px]">
          {mode === 'SIGNATURE' ? (
            <>
              <p className="mb-3 text-sm text-slate-600">Pide a quien recibe que firme en el recuadro.</p>
              <SignaturePad onChange={setSignature} />
            </>
          ) : (
            <div className="pt-2 text-center">
              <p className="mb-5 text-sm text-slate-600">Pide al destinatario el código de 4 dígitos que le envió el comercio.</p>
              <OtpBoxes value={otp} onChange={setOtp} />
            </div>
          )}
        </div>

        {error && (
          <p role="alert" className="mb-3 rounded-xl bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700 ring-1 ring-rose-600/15">
            {error}
          </p>
        )}

        <Button variant="success" size="xl" block icon={CheckCircle2} disabled={!ready} loading={loading} onClick={() => void confirm()} className="mb-2">
          Certificar entrega
        </Button>
      </div>
    </div>,
    document.body,
  );
}
