"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { apiGetMe, apiLogin, apiLogout, apiRegister } from './api';
import type { Role } from './types';

interface AuthContextValue {
  role: Role | null;
  fullName: string | null;
  ready: boolean;
  login: (email: string, password: string) => Promise<Role>;
  register: (fullName: string, email: string, password: string) => Promise<Role>;
  logout: () => void;
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [role, setRole] = useState<Role | null>(null);
  const [fullName, setFullName] = useState<string | null>(null);
  const [ready, setReady] = useState(false);

  const refreshMe = async () => {
    try {
      const me = await apiGetMe();
      setRole(me.role);
      setFullName(me.full_name);
    } catch {
      setRole(null);
      setFullName(null);
    }
  };

  useEffect(() => {
    refreshMe().finally(() => setReady(true));
  }, []);

  const login = async (email: string, password: string) => {
    const user = await apiLogin(email, password);
    setRole(user.role);
    setFullName(user.full_name);
    return user.role;
  };

  const register = async (fullNameInput: string, email: string, password: string) => {
    const user = await apiRegister(fullNameInput, email, password);
    setRole(user.role);
    setFullName(user.full_name);
    return user.role;
  };

  const logout = () => {
    setRole(null);
    setFullName(null);
    apiLogout().catch(() => {});
  };

  return (
    <AuthContext.Provider value={{ role, fullName, ready, login, register, logout, refreshMe }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
