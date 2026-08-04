"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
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
    { label: 'Demo User', email: 'user@finmate.vn', password: 'user123', role: 'user' as Role },
    { label: 'Demo Admin', email: 'admin@finmate.vn', password: 'admin123', role: 'admin' as Role },
  ];

  const handleLogin = (role: Role) => {
    login(role);
    router.push(role === 'admin' ? '/admin/dashboard' : '/user/dashboard');
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email || !password) { setError('Vui lòng nhập đầy đủ thông tin.'); return; }
    setLoading(true);
    setTimeout(() => {
      const found = demoAccounts.find(a => a.email === email && a.password === password);
      if (found) {
        handleLogin(found.role);
      } else {
        setError('Email hoặc mật khẩu không đúng.');
        setLoading(false);
      }
    }, 800);
  };

  return (
    <div className="min-h-screen flex bg-obsidian">
      {/* Left panel */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between p-12 bg-abyss border-r border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-iris-gleam flex items-center justify-center">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
          </div>
          <span className="font-display text-xl text-pure">FinMate</span>
        </div>
        <div>
          <div className="mb-8">
            <div className="w-16 h-1 bg-iris-gleam/50 mb-8 rounded-full" />
            <h1 className="font-display font-normal text-4xl text-cloud leading-tight mb-4">
              Quản lý tài chính<br />thông minh hơn.
            </h1>
            <p className="text-ash text-lg leading-relaxed">
              FinMate sử dụng AI để phân tích chi tiêu, đề xuất ngân sách và giúp bạn đạt mục tiêu tiết kiệm.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            {[
              { icon: '📊', label: 'Báo cáo thông minh', desc: 'Phân tích chi tiêu tự động' },
              { icon: '🤖', label: 'FinMate AI', desc: 'Trợ lý tài chính 24/7' },
              { icon: '🎯', label: 'Mục tiêu tiết kiệm', desc: 'Theo dõi tiến độ dễ dàng' },
              { icon: '🔒', label: 'Bảo mật cao', desc: 'Mã hóa dữ liệu tuyệt đối' },
            ].map(item => (
              <div key={item.label} className="bg-white/5 rounded-cards p-4 border border-white/10">
                <div className="text-2xl mb-2">{item.icon}</div>
                <div className="text-cloud font-semibold text-sm">{item.label}</div>
                <div className="text-fog text-xs mt-1">{item.desc}</div>
              </div>
            ))}
          </div>
        </div>
        <p className="font-mono text-[10px] uppercase tracking-wider text-fog">© 2025 FinMate. Bảo lưu mọi quyền.</p>
      </div>

      {/* Right panel */}
      <div className="flex-1 flex items-center justify-center p-6 lg:p-12">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <div className="w-8 h-8 rounded-lg flex items-center justify-center bg-iris-gleam">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
            </div>
            <span className="font-display text-lg text-pure">FinMate</span>
          </div>

          <div className="bg-graphite rounded-cards p-8 border border-white/10">
            <div className="mb-8">
              <h2 className="font-display font-normal text-2xl text-cloud mb-1">Đăng nhập</h2>
              <p className="text-ash text-sm">Trợ lý tài chính cá nhân thông minh</p>
            </div>

            {/* Demo accounts */}
            <div className="mb-6 p-4 rounded-cards border border-white/10 bg-white/5">
              <p className="font-mono text-[10px] font-medium text-iris-gleam mb-3 uppercase tracking-wider">Tài khoản thử nghiệm</p>
              <div className="flex gap-2 flex-wrap">
                {demoAccounts.map(acc => (
                  <button key={acc.email} type="button" onClick={() => { setEmail(acc.email); setPassword(acc.password); }}
                    className="text-xs px-3 py-1.5 rounded-buttons border border-white/15 bg-transparent text-ash font-medium hover:text-cloud hover:bg-white/10 transition-fast">
                    {acc.label}: {acc.email}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-ash mb-1.5">Email</label>
                <input type="email" value={email} onChange={e => setEmail(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-pure text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam focus:border-transparent transition-fast placeholder:text-fog"
                  placeholder="ten@email.com" />
              </div>
              <div>
                <label className="block text-sm font-medium text-ash mb-1.5">Mật khẩu</label>
                <input type="password" value={password} onChange={e => setPassword(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-pure text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam focus:border-transparent transition-fast placeholder:text-fog"
                  placeholder="••••••••" />
              </div>

              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)}
                    className="w-4 h-4 rounded border-white/20 accent-iris-gleam" />
                  <span className="text-sm text-ash">Ghi nhớ đăng nhập</span>
                </label>
                <button type="button" className="text-sm font-medium text-iris-gleam">Quên mật khẩu?</button>
              </div>

              {error && (
                <div className="px-4 py-3 rounded-inputs bg-orchid-bloom/10 border border-orchid-bloom/30 text-orchid-bloom text-sm flex items-center gap-2">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="2"/><path d="M12 8v4M12 16h.01" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
                  {error}
                </div>
              )}

              <button type="submit" disabled={loading}
                className="w-full py-2.5 rounded-buttons bg-pure text-void font-semibold text-sm transition-fast hover:opacity-90 disabled:opacity-60">
                {loading ? (
                  <span className="flex items-center justify-center gap-2">
                    <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" className="opacity-25"/><path d="M4 12a8 8 0 018-8V0C5.4 0 0 5.4 0 12h4z" fill="currentColor" className="opacity-75"/></svg>
                    Đang đăng nhập...
                  </span>
                ) : 'Đăng nhập'}
              </button>
            </form>
          </div>

          <p className="text-center text-sm text-ash mt-6">
            Chưa có tài khoản?{' '}
            <button onClick={() => router.push('/register')} className="font-semibold text-iris-gleam">Đăng ký</button>
          </p>
        </div>
      </div>
    </div>
  );
}
