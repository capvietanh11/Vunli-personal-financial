"use client";

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';

export default function Home() {
  const router = useRouter();
  const { role, ready } = useAuth();

  useEffect(() => {
    if (!ready) return;
    if (role === 'admin') router.replace('/admin/dashboard');
    else if (role === 'user') router.replace('/user/dashboard');
    else router.replace('/login');
  }, [ready, role, router]);

  return null;
}
