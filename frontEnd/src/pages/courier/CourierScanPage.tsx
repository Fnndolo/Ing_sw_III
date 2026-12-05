import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import jsQR from 'jsqr';
import { AlertCircle, Camera, CameraOff, Keyboard, Search } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Form';
import { Spinner } from '../../components/ui/Feedback';
import { errorMessage } from '../../lib/api';
import { extractTrackingCode } from '../../lib/orders';
import { listOrders } from '../../services/dropflow';

type CameraState = 'starting' | 'scanning' | 'denied' | 'unsupported' | 'insecure' | 'error';

function useQrScanner(onCode: (raw: string) => void, paused: boolean) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [state, setState] = useState<CameraState>('starting');
  const onCodeRef = useRef(onCode);
  onCodeRef.current = onCode;
  const pausedRef = useRef(paused);
  pausedRef.current = paused;

  useEffect(() => {
    let stream: MediaStream | null = null;
    let frame = 0;
    let cancelled = false;

    if (!window.isSecureContext) {
      setState('insecure');
      return undefined;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setState('unsupported');
      return undefined;
    }

    const tick = () => {
      if (cancelled) return;
      const video = videoRef.current;
      const canvas = canvasRef.current;
      if (video && canvas && video.readyState === video.HAVE_ENOUGH_DATA && !pausedRef.current) {
        const scale = Math.min(1, 640 / video.videoWidth);
        canvas.width = Math.floor(video.videoWidth * scale);
        canvas.height = Math.floor(video.videoHeight * scale);
        const ctx = canvas.getContext('2d', { willReadFrequently: true });
        if (ctx) {
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
          const result = jsQR(image.data, image.width, image.height, { inversionAttempts: 'dontInvert' });
          if (result?.data) onCodeRef.current(result.data);
        }
      }
      frame = requestAnimationFrame(tick);
    };

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false })
      .then(async (media) => {
        if (cancelled) {
          media.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = media;
        const video = videoRef.current;
        if (!video) return;
        video.srcObject = media;
        await video.play();
        setState('scanning');
        frame = requestAnimationFrame(tick);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const name = err instanceof DOMException ? err.name : '';
        setState(name === 'NotAllowedError' || name === 'SecurityError' ? 'denied' : 'error');
      });

    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  return { videoRef, canvasRef, state };
}

const CAMERA_MESSAGES: Partial<Record<CameraState, string>> = {
  denied: 'No hay permiso para usar la cámara. Actívalo en la configuración del navegador o escribe el código.',
  unsupported: 'Este navegador no permite usar la cámara. Escribe el código de la guía.',
  insecure: 'La cámara solo funciona con HTTPS (o en localhost). Escribe el código de la guía mientras tanto.',
  error: 'No se pudo abrir la cámara. Escribe el código de la guía.',
};

export default function CourierScanPage() {
  const navigate = useNavigate();
  const [manual, setManual] = useState('');
  const [lookup, setLookup] = useState<{ code: string; status: 'searching' | 'error'; message?: string } | null>(null);
  const busy = lookup?.status === 'searching';

  const resolve = useCallback(
    async (raw: string) => {
      const code = extractTrackingCode(raw);
      if (!code) {
        setLookup({ code: raw, status: 'error', message: 'Ese código no es una guía de DropFlow (formato DF-XXXXXXXX).' });
        return;
      }
      setLookup({ code, status: 'searching' });
      if ('vibrate' in navigator) navigator.vibrate?.(40);
      try {
        const page = await listOrders({ q: code, limit: 5 });
        const match = page.items.find((o) => o.tracking_code === code);
        if (match) {
          navigate(`/repartidor/pedido/${match.id}`);
        } else {
          setLookup({ code, status: 'error', message: `La guía ${code} no está asignada a ti. Verifica con el comercio.` });
        }
      } catch (err) {
        setLookup({ code, status: 'error', message: errorMessage(err) });
      }
    },
    [navigate],
  );

  const lastScan = useRef<{ value: string; at: number } | null>(null);
  const onScan = useCallback(
    (raw: string) => {
      const now = Date.now();
      if (lastScan.current && lastScan.current.value === raw && now - lastScan.current.at < 4000) return;
      lastScan.current = { value: raw, at: now };
      void resolve(raw);
    },
    [resolve],
  );

  const { videoRef, canvasRef, state } = useQrScanner(onScan, busy);
  const cameraMessage = CAMERA_MESSAGES[state];

  function submitManual(event: FormEvent) {
    event.preventDefault();
    const value = manual.trim().toUpperCase();
    if (!value) return;
    void resolve(value.startsWith('DF-') ? value : `DF-${value}`);
  }

  return (
    <div className="px-4 pt-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Escanear guía</h1>
      <p className="text-sm text-slate-500">Apunta al código QR de la etiqueta del paquete.</p>

      <div className="relative mt-5 aspect-square overflow-hidden rounded-3xl bg-ink-900">
        <video ref={videoRef} playsInline muted className="h-full w-full object-cover" />
        <canvas ref={canvasRef} className="hidden" />
        {state === 'scanning' && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <div className="relative h-3/5 w-3/5">
              {['left-0 top-0 border-l-4 border-t-4 rounded-tl-2xl', 'right-0 top-0 border-r-4 border-t-4 rounded-tr-2xl', 'bottom-0 left-0 border-b-4 border-l-4 rounded-bl-2xl', 'bottom-0 right-0 border-b-4 border-r-4 rounded-br-2xl'].map(
                (pos) => (
                  <span key={pos} className={`absolute h-8 w-8 border-white ${pos}`} />
                ),
              )}
              <span className="absolute inset-x-2 h-0.5 animate-scan-line rounded-full bg-cyan-400 shadow-[0_0_12px_2px_rgba(34,211,238,0.7)]" />
            </div>
          </div>
        )}
        {state === 'starting' && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-sm text-slate-400">
            <Camera className="h-8 w-8" /> Abriendo cámara…
          </div>
        )}
        {cameraMessage && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 px-8 text-center text-sm text-slate-300">
            <CameraOff className="h-8 w-8 text-slate-500" />
            {cameraMessage}
          </div>
        )}
        {busy && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-ink-900/70 text-sm font-medium text-white backdrop-blur-sm">
            <Spinner className="h-7 w-7" /> Buscando {lookup?.code}…
          </div>
        )}
      </div>

      {lookup?.status === 'error' && (
        <div role="alert" className="mt-4 flex gap-2.5 rounded-2xl bg-rose-50 p-4 text-sm text-rose-800 ring-1 ring-rose-600/15">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> {lookup.message}
        </div>
      )}

      <form onSubmit={submitManual} className="mt-6">
        <label htmlFor="manual-code" className="mb-2 flex items-center gap-2 text-sm font-medium text-slate-700">
          <Keyboard className="h-4 w-4 text-slate-400" /> ¿No lee el código? Escríbelo
        </label>
        <div className="flex gap-2">
          <Input
            id="manual-code"
            inputSize="lg"
            value={manual}
            onChange={(e) => setManual(e.target.value.toUpperCase())}
            placeholder="DF-XXXXXXXX"
            autoCapitalize="characters"
            className="font-mono uppercase"
          />
          <Button type="submit" size="lg" icon={Search} disabled={!manual.trim() || busy} aria-label="Buscar guía" />
        </div>
      </form>
    </div>
  );
}
