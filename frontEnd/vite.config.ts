import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Docker Desktop on Windows/macOS does not forward file-change events into bind mounts,
// so the dev container opts into polling (VITE_USE_POLLING=true in docker-compose.yml).
const env = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};
const usePolling = env.VITE_USE_POLLING === 'true';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    watch: usePolling ? { usePolling: true, interval: 300 } : undefined,
  },
});
