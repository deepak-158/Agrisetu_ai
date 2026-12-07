import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { api, setToken } from './api';
import { storage } from './storage';
import { User } from './types';

type AuthState = {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: { name: string; email: string; phone?: string; password: string; role: 'FARMER' | 'LANDOWNER'; language: 'en' | 'hi' }) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  setLanguage: (lang: 'en' | 'hi') => Promise<void>;
};

const Ctx = createContext<AuthState | null>(null);
const KEY = 'agrisetu_token';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const accept = useCallback(async (res: { access_token: string; user: User }) => {
    setToken(res.access_token);
    await storage.set(KEY, res.access_token);
    setUser(res.user);
  }, []);

  useEffect(() => {
    (async () => {
      const t = await storage.get(KEY);
      if (t) {
        setToken(t);
        try {
          setUser(await api<User>('/api/auth/me'));
        } catch {
          setToken(null);
          await storage.remove(KEY);
        }
      }
      setLoading(false);
    })();
  }, []);

  const value = useMemo<AuthState>(() => ({
    user,
    loading,
    login: async (email, password) => accept(await api('/api/auth/login', { body: { email, password } })),
    register: async (data) => accept(await api('/api/auth/register', { body: data })),
    logout: async () => {
      setToken(null);
      await storage.remove(KEY);
      setUser(null);
    },
    refresh: async () => setUser(await api<User>('/api/auth/me')),
    setLanguage: async (language) => setUser(await api<User>('/api/auth/me', { method: 'PATCH', body: { language } })),
  }), [user, loading, accept]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error('useAuth must be used inside AuthProvider');
  return c;
}
