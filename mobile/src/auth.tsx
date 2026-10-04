// Auth context (FR-A03, FR-A04; TDD 7.3). The token and the last user are kept in SecureStore, so a
// kill and relaunch opens the app signed in. A 401 on any authenticated call signs out and marks the
// session expired (Login shows "Please log in again").
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { User } from '@shared/types';
import { api, setToken, setUnauthorisedHandler, toApiError, type MePatch, type RegisterBody } from './api';
import { useI18n } from './i18n';
import { useServer } from './server';
import { getStored, KEYS, setStored } from './storage';

export type AuthStatus = 'loading' | 'signedOut' | 'signedIn';

interface AuthState {
  status: AuthStatus;
  user: User | null;
  /** The last session ended with a 401 (expired or revoked token). Cleared on the next login. */
  expired: boolean;
  login: (username: string, password: string) => Promise<User>;
  register: (body: Omit<RegisterBody, 'language'>) => Promise<User>;
  logout: () => Promise<void>;
  /** PATCH /me and keep the cached user in sync (Settings: name, language, default region). */
  updateMe: (patch: MePatch) => Promise<User>;
  /** GET /me (silently ignores network errors). */
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { lang } = useI18n();
  const { url: serverUrl } = useServer();
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [user, setUser] = useState<User | null>(null);
  const [expired, setExpired] = useState(false);
  const langRef = useRef(lang);
  useEffect(() => { langRef.current = lang; }, [lang]);

  const persist = useCallback(async (token: string | null, u: User | null) => {
    setToken(token);
    setUser(u);
    setStatus(token && u ? 'signedIn' : 'signedOut');
    await Promise.all([
      setStored(KEYS.token, token),
      setStored(KEYS.user, u ? JSON.stringify(u) : null),
    ]);
  }, []);

  // Boot: restore the stored session.
  useEffect(() => {
    let alive = true;
    (async () => {
      const [tok, userJson] = await Promise.all([getStored(KEYS.token), getStored(KEYS.user)]);
      if (!alive) return;
      let u: User | null = null;
      try { u = userJson ? (JSON.parse(userJson) as User) : null; } catch { u = null; }
      if (tok && u) {
        setToken(tok);
        setUser(u);
        setStatus('signedIn');
      } else {
        setStatus('signedOut');
      }
    })();
    return () => { alive = false; };
  }, []);

  // Any authenticated 401 ends the session.
  useEffect(() => {
    setUnauthorisedHandler(() => {
      setExpired(true);
      void persist(null, null);
    });
    return () => setUnauthorisedHandler(null);
  }, [persist]);

  const refresh = useCallback(async () => {
    try {
      const u = await api.me();
      setUser(u);
      await setStored(KEYS.user, JSON.stringify(u));
    } catch {
      // 401 is handled by the unauthorised handler; network errors keep the cached user.
    }
  }, []);

  // Validate the restored session once a server is known (expired tokens go back to Login).
  const validated = useRef(false);
  useEffect(() => {
    if (status === 'signedIn' && serverUrl && !validated.current) {
      validated.current = true;
      void refresh();
    }
  }, [status, serverUrl, refresh]);

  /** The language picked on this phone wins: align the profile so diagnoses and KB text use it. */
  const alignLanguage = useCallback(async (u: User): Promise<User> => {
    if (u.language === langRef.current) return u;
    try { return await api.patchMe({ language: langRef.current }); } catch { return u; }
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username.trim().toLowerCase(), password);
    setToken(res.token);
    const u = await alignLanguage(res.user);
    setExpired(false);
    validated.current = true;
    await persist(res.token, u);
    return u;
  }, [alignLanguage, persist]);

  const register = useCallback(async (body: Omit<RegisterBody, 'language'>) => {
    const res = await api.register({ ...body, username: body.username.trim().toLowerCase(), language: langRef.current });
    setExpired(false);
    validated.current = true;
    await persist(res.token, res.user);
    return res.user;
  }, [persist]);

  const logout = useCallback(async () => {
    try { await api.logout(); } catch { /* the local session ends regardless */ }
    setExpired(false);
    validated.current = false;
    await persist(null, null);
  }, [persist]);

  const updateMe = useCallback(async (patch: MePatch) => {
    try {
      const u = await api.patchMe(patch);
      setUser(u);
      await setStored(KEYS.user, JSON.stringify(u));
      return u;
    } catch (e) {
      throw toApiError(e);
    }
  }, []);

  const value = useMemo<AuthState>(() => ({
    status, user, expired, login, register, logout, updateMe, refresh,
  }), [status, user, expired, login, register, logout, updateMe, refresh]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(AuthContext);
  if (!v) throw new Error('useAuth outside AuthProvider');
  return v;
}
