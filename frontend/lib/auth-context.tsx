"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import type { Role } from './types';

const STORAGE_KEY = 'finmate-role';

interface AuthContextValue {
  role: Role | null;
  ready: boolean;
  login: (role: Role) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [role, setRole] = useState<Role | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === 'user' || stored === 'admin') setRole(stored);
    setReady(true);
  }, []);

  const login = (r: Role) => {
    setRole(r);
    window.localStorage.setItem(STORAGE_KEY, r);
  };

  const logout = () => {
    setRole(null);
    window.localStorage.removeItem(STORAGE_KEY);
  };

  return <AuthContext.Provider value={{ role, ready, login, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
