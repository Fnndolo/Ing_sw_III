import { createContext, useContext } from 'react';
import type { RegisterPayload, SessionUser } from '../types/api';

export interface AuthState {
  user: SessionUser | null;
  token: string | null;
  login: (email: string, password: string) => Promise<SessionUser>;
  register: (payload: RegisterPayload) => Promise<SessionUser>;
  logout: (reason?: 'expired') => void;
  /** Set when the session ended because the token expired or was rejected. */
  sessionExpired: boolean;
}

export const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>.');
  return ctx;
}

export function homePathFor(user: Pick<SessionUser, 'role'> | null): string {
  if (!user) return '/login';
  return user.role === 'COURIER' ? '/repartidor' : '/app';
}
