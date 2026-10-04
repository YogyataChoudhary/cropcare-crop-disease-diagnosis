// Server address (FR-A01, FR-A06). Saved in SecureStore; the default comes from mobile/.env
// (EXPO_PUBLIC_API_URL, written by `make mobile-env`) and only pre-fills the field.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { normaliseServerUrl, setBaseUrl } from './api';
import { getStored, KEYS, setStored } from './storage';

/** Pre-fill for the Server address field (A1). */
export const DEFAULT_SERVER_URL = normaliseServerUrl(process.env.EXPO_PUBLIC_API_URL ?? '');

interface ServerState {
  ready: boolean;
  /** Saved and checked address, or null on first launch. */
  url: string | null;
  save: (url: string) => Promise<void>;
}

const ServerContext = createContext<ServerState | null>(null);

export function ServerProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getStored(KEYS.server).then((v) => {
      if (!alive) return;
      const u = v ? normaliseServerUrl(v) : null;
      setBaseUrl(u);
      setUrl(u);
      setReady(true);
    });
    return () => { alive = false; };
  }, []);

  const save = useCallback(async (next: string) => {
    const u = normaliseServerUrl(next);
    setBaseUrl(u);
    setUrl(u);
    await setStored(KEYS.server, u);
  }, []);

  const value = useMemo(() => ({ ready, url, save }), [ready, url, save]);
  return <ServerContext.Provider value={value}>{children}</ServerContext.Provider>;
}

export function useServer(): ServerState {
  const v = useContext(ServerContext);
  if (!v) throw new Error('useServer outside ServerProvider');
  return v;
}
