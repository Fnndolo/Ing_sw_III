import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { onUnauthorized, setAuthToken } from '../lib/api';
import { fetchMe, login as loginRequest, registerMerchant } from '../services/dropflow';
import type { RegisterPayload, SessionResponse, SessionUser } from '../types/api';
import { AuthContext, type AuthState } from './auth-context';

const STORAGE_KEY = 'dropflow.session';

interface StoredSession {
  token: string;
  user: SessionUser;
  expiresAt: number;
}

function readStoredSession(): StoredSession | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredSession;
    if (!parsed.token || !parsed.user || parsed.expiresAt <= Date.now()) {
      window.localStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

function persist(session: StoredSession | null) {
  if (session) window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  else window.localStorage.removeItem(STORAGE_KEY);
}

const initialSession = readStoredSession();
setAuthToken(initialSession?.token ?? null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<StoredSession | null>(initialSession);
  const [sessionExpired, setSessionExpired] = useState(false);

  const applySession = useCallback((response: SessionResponse): SessionUser => {
    const next: StoredSession = {
      token: response.access_token,
      user: response.user,
      expiresAt: Date.now() + response.expires_in * 1000,
    };
    setAuthToken(next.token);
    persist(next);
    setSession(next);
    setSessionExpired(false);
    return next.user;
  }, []);

  const logout = useCallback(
    (reason?: 'expired') => {
      setAuthToken(null);
      persist(null);
      setSession(null);
      setSessionExpired(reason === 'expired');
      queryClient.clear();
    },
    [queryClient],
  );

  // Any 401 from an authenticated call ends the session.
  useEffect(() => {
    onUnauthorized(() => logout('expired'));
    return () => onUnauthorized(null);
  }, [logout]);

  // Expire the session client-side exactly when the JWT does.
  useEffect(() => {
    if (!session) return undefined;
    const remaining = session.expiresAt - Date.now();
    const timer = window.setTimeout(() => logout('expired'), Math.max(remaining, 0));
    return () => window.clearTimeout(timer);
  }, [session, logout]);

  // Refresh the profile in the background (role/name/activation may have changed).
  const sessionToken = session?.token;
  useEffect(() => {
    if (!sessionToken) return;
    let cancelled = false;
    fetchMe()
      .then((me) => {
        if (cancelled || !me.user) return;
        setSession((prev) => {
          if (!prev) return prev;
          const next = { ...prev, user: me.user as SessionUser };
          persist(next);
          return next;
        });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [sessionToken]);

  const value = useMemo<AuthState>(
    () => ({
      user: session?.user ?? null,
      token: session?.token ?? null,
      sessionExpired,
      login: async (email, password) => applySession(await loginRequest(email.trim().toLowerCase(), password)),
      register: async (payload: RegisterPayload) => applySession(await registerMerchant(payload)),
      logout,
    }),
    [session, sessionExpired, applySession, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
