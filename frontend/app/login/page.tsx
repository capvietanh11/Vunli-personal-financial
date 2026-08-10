"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { BarChart3, Bot, ShieldCheck, Target, type LucideIcon } from 'lucide-react';
import { useAuth } from '@/lib/auth-context';
import type { Role } from '@/lib/types';

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const demoAccounts = [
    { label: 'Demo User', email: 'user@finmate.vn', password: 'user123' },
    { label: 'Demo Admin', email: 'admin@finmate.vn', password: 'admin123' },
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email || !password) { setError('Vui lòng nhập đầy đủ thông tin.'); return; }
    setLoading(true);
    try {
      const role: Role = await login(email, password);
      router.push(role === 'admin' ? '/admin/dashboard' : '/user/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Email hoặc mật khẩu không đúng.');
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Left panel */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between p-12 text-white" style={{ background: 'linear-gradient(135deg, #10b981, #059669)' }}>
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-white/15 flex items-center justify-center">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
          </div>
          <span className="text-xl font-bold" style={{ fontFamily: 'DM Sans, sans-serif' }}>FinMate</span>
        </div>
        <div>
          <div className="mb-8">
            <div className="w-16 h-1 bg-white/40 mb-8 rounded-full" />
            <h1 className="font-normal text-4xl leading-tight mb-4">
              Quản lý tài chính<br />thông minh hơn.
            </h1>
            <p className="text-white/80 text-lg leading-relaxed">
              FinMate sử dụng AI để phân tích chi tiêu, đề xuất ngân sách và giúp bạn đạt mục tiêu tiết kiệm.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            {([
              { icon: BarChart3, label: 'Báo cáo thông minh', desc: 'Phân tích chi tiêu tự động' },
              { icon: Bot, label: 'FinMate AI', desc: 'Trợ lý tài chính 24/7' },
              { icon: Target, label: 'Mục tiêu tiết kiệm', desc: 'Theo dõi tiến độ dễ dàng' },
              { icon: ShieldCheck, label: 'Bảo mật cao', desc: 'Mã hóa dữ liệu tuyệt đối' },
            ] as { icon: LucideIcon; label: string; desc: string }[]).map(item => (
              <div key={item.label} className="bg-white/10 rounded-2xl p-4 border border-white/20">
                <item.icon className="w-6 h-6 mb-2" />
                <div className="font-semibold text-sm">{item.label}</div>
                <div className="text-white/70 text-xs mt-1">{item.desc}</div>
              </div>
            ))}
          </div>
        </div>
        <p className="font-mono text-[10px] uppercase tracking-wider text-white/60">© 2025 FinMate. Bảo lưu mọi quyền.</p>
      </div>

      {/* Right panel */}
      <div className="flex-1 flex items-center justify-center p-6 lg:p-12">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <div className="w-8 h-8 rounded-lg flex items-center justify-center bg-emerald-600">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
            </div>
            <span className="text-lg font-bold text-slate-900" style={{ fontFamily: 'DM Sans, sans-serif' }}>FinMate</span>
          </div>

          <div className="bg-white rounded-2xl p-8 border border-slate-100 shadow-sm">
            <div className="mb-8">
              <h2 className="font-normal text-2xl text-slate-900 mb-1">Đăng nhập</h2>
              <p className="text-slate-500 text-sm">Trợ lý tài chính cá nhân thông minh</p>
            </div>

            {/* Demo accounts */}
            <div className="mb-6 p-4 rounded-2xl border border-slate-100 bg-slate-50">
              <p className="font-mono text-[10px] font-medium text-emerald-600 mb-3 uppercase tracking-wider">Tài khoản thử nghiệm</p>
              <div className="flex gap-2 flex-wrap">
                {demoAccounts.map(acc => (
                  <button key={acc.email} type="button" onClick={() => { setEmail(acc.email); setPassword(acc.password); }}
                    className="text-xs px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-500 font-medium hover:text-slate-900 hover:bg-slate-100 transition-fast">
                    {acc.label}: {acc.email}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-slate-500 mb-1.5">Email</label>
                <input type="email" value={email} onChange={e => setEmail(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 transition-fast placeholder:text-slate-400"
                  placeholder="ten@email.com" />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-500 mb-1.5">Mật khẩu</label>
                <input type="password" value={password} onChange={e => setPassword(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 transition-fast placeholder:text-slate-400"
                  placeholder="••••••••" />
              </div>

              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)}
                    className="w-4 h-4 rounded border-slate-300 accent-emerald-600" />
                  <span className="text-sm text-slate-500">Ghi nhớ đăng nhập</span>
                </label>
                <button type="button" className="text-sm font-medium text-emerald-600">Quên mật khẩu?</button>
              </div>

              {error && (
                <div className="px-4 py-3 rounded-lg bg-red-50 border border-red-200 text-red-600 text-sm flex items-center gap-2">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="2"/><path d="M12 8v4M12 16h.01" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
                  {error}
                </div>
              )}

              <button type="submit" disabled={loading}
                className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-semibold text-sm transition-fast hover:bg-emerald-700 disabled:opacity-60">
                {loading ? (
                  <span className="flex items-center justify-center gap-2">
                    <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" className="opacity-25"/><path d="M4 12a8 8 0 018-8V0C5.4 0 0 5.4 0 12h4z" fill="currentColor" className="opacity-75"/></svg>
                    Đang đăng nhập...
                  </span>
                ) : 'Đăng nhập'}
              </button>
            </form>
          </div>

          <p className="text-center text-sm text-slate-500 mt-6">
            Chưa có tài khoản?{' '}
            <button onClick={() => router.push('/register')} className="font-semibold text-emerald-600">Đăng ký</button>
          </p>
        </div>
      </div>
    </div>
  );
}
