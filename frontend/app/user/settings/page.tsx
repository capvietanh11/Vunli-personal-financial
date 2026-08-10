"use client";

import { useEffect, useState } from 'react';
import { type AuthUser, apiChangePassword, apiGetMe, apiUpdateProfile } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';

export default function Settings() {
  const { refreshMe } = useAuth();
  const [me, setMe] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [profileForm, setProfileForm] = useState({ full_name: '', email: '', phone: '' });
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState('');
  const [profileSaved, setProfileSaved] = useState(false);

  const [pwForm, setPwForm] = useState({ current: '', next: '', confirm: '' });
  const [pwSaving, setPwSaving] = useState(false);
  const [pwError, setPwError] = useState('');
  const [pwSaved, setPwSaved] = useState(false);

  const [notifPrefs, setNotifPrefs] = useState({ budgetAlerts: true, weeklyReports: true, aiSuggestions: true });

  useEffect(() => {
    apiGetMe()
      .then(user => {
        setMe(user);
        setProfileForm({ full_name: user.full_name, email: user.email ?? '', phone: user.phone ?? '' });
      })
      .catch(() => setError('Không thể tải thông tin tài khoản.'))
      .finally(() => setLoading(false));
  }, []);

  const handleSaveProfile = async () => {
    setProfileError('');
    setProfileSaved(false);
    if (!profileForm.full_name.trim()) { setProfileError('Vui lòng nhập họ và tên.'); return; }
    if (profileForm.email && !profileForm.email.includes('@')) { setProfileError('Email không hợp lệ.'); return; }

    setProfileSaving(true);
    try {
      const updated = await apiUpdateProfile({
        full_name: profileForm.full_name,
        email: profileForm.email || undefined,
        phone: profileForm.phone || undefined,
      });
      setMe(updated);
      setProfileSaved(true);
      await refreshMe();
      setTimeout(() => setProfileSaved(false), 2500);
    } catch (err) {
      setProfileError(err instanceof Error ? err.message : 'Không thể lưu thay đổi.');
    } finally {
      setProfileSaving(false);
    }
  };

  const handleChangePassword = async () => {
    setPwError('');
    setPwSaved(false);
    if (pwForm.next.length < 6) { setPwError('Mật khẩu mới tối thiểu 6 ký tự.'); return; }
    if (pwForm.next !== pwForm.confirm) { setPwError('Mật khẩu xác nhận không khớp.'); return; }

    setPwSaving(true);
    try {
      await apiChangePassword(pwForm.current, pwForm.next);
      setPwForm({ current: '', next: '', confirm: '' });
      setPwSaved(true);
      setTimeout(() => setPwSaved(false), 2500);
    } catch (err) {
      setPwError(err instanceof Error ? err.message : 'Không thể đổi mật khẩu.');
    } finally {
      setPwSaving(false);
    }
  };

  if (loading) {
    return <div className="p-6 text-center text-slate-400 text-sm">Đang tải cài đặt...</div>;
  }

  return (
    <div className="p-6 space-y-5 max-w-2xl">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Cài đặt</h2>
        <p className="text-sm text-slate-500 mt-0.5">Quản lý thông tin tài khoản và tùy chỉnh ứng dụng</p>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-2xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>
      )}

      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
        <h3 className="font-semibold text-slate-900 mb-4">Thông tin cá nhân</h3>
        <div className="flex items-center gap-4 mb-5">
          <div className="w-16 h-16 rounded-2xl flex items-center justify-center text-white text-2xl font-bold" style={{ background: 'linear-gradient(135deg, #10b981, #059669)' }}>
            {profileForm.full_name ? profileForm.full_name[0] : '?'}
          </div>
          <div>
            <p className="font-semibold text-slate-900">{me?.full_name}</p>
            <p className="text-sm text-slate-500">{me?.email}</p>
            <span className="text-xs text-slate-400 mt-1 block">{me?.role === 'admin' ? 'Quản trị viên' : 'Người dùng'}</span>
          </div>
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Họ và tên</label>
            <input type="text" value={profileForm.full_name} onChange={e => setProfileForm(f => ({ ...f, full_name: e.target.value }))}
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Email</label>
            <input type="email" value={profileForm.email} onChange={e => setProfileForm(f => ({ ...f, email: e.target.value }))}
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Số điện thoại</label>
            <input type="text" value={profileForm.phone} onChange={e => setProfileForm(f => ({ ...f, phone: e.target.value }))}
              placeholder="VD: 0901234567"
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          </div>
          {profileError && <p className="text-red-500 text-xs">{profileError}</p>}
          {profileSaved && <p className="text-emerald-600 text-xs">Đã lưu thay đổi!</p>}
          <button onClick={handleSaveProfile} disabled={profileSaving}
            className="px-5 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
            {profileSaving ? 'Đang lưu...' : 'Lưu thay đổi'}
          </button>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
        <h3 className="font-semibold text-slate-900 mb-4">Bảo mật</h3>
        {me?.auth_provider === 'google' ? (
          <div className="rounded-xl border border-emerald-100 bg-emerald-50/70 p-4">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm">
                <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">
                  <path fill="#4285F4" d="M21.6 12.2c0-.7-.1-1.4-.2-2H12v3.9h5.4a4.6 4.6 0 0 1-2 3v2.6h3.3c1.9-1.8 2.9-4.4 2.9-7.5Z" />
                  <path fill="#34A853" d="M12 22c2.7 0 5-.9 6.7-2.3l-3.3-2.6c-.9.6-2.1 1-3.4 1a5.9 5.9 0 0 1-5.5-4.1H3.1v2.6A10 10 0 0 0 12 22Z" />
                  <path fill="#FBBC05" d="M6.5 14a6 6 0 0 1 0-3.9V7.4H3.1a10 10 0 0 0 0 9.2L6.5 14Z" />
                  <path fill="#EA4335" d="M12 5.9c1.5 0 2.9.5 4 1.5l3-3A10 10 0 0 0 3.1 7.4l3.4 2.7A5.9 5.9 0 0 1 12 5.9Z" />
                </svg>
              </div>
              <div>
                <p className="font-semibold text-slate-900">Tài khoản được bảo vệ bởi Google</p>
                <p className="mt-1 text-sm leading-6 text-slate-600">
                  Bạn đăng nhập FinMate bằng Google. FinMate không lưu mật khẩu Google, vì vậy mật khẩu không thể thay đổi tại đây.
                </p>
                <a
                  href="https://myaccount.google.com/security"
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex items-center gap-2 rounded-lg border border-emerald-200 bg-white px-4 py-2 text-sm font-semibold text-emerald-700 hover:bg-emerald-50"
                >
                  Quản lý bảo mật Google <span aria-hidden="true">↗</span>
                </a>
              </div>
            </div>
          </div>
        ) : (
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Mật khẩu hiện tại</label>
            <input type="password" value={pwForm.current} onChange={e => setPwForm(f => ({ ...f, current: e.target.value }))} placeholder="••••••••"
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 placeholder:text-slate-400" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Mật khẩu mới</label>
            <input type="password" value={pwForm.next} onChange={e => setPwForm(f => ({ ...f, next: e.target.value }))} placeholder="••••••••"
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 placeholder:text-slate-400" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Xác nhận mật khẩu mới</label>
            <input type="password" value={pwForm.confirm} onChange={e => setPwForm(f => ({ ...f, confirm: e.target.value }))} placeholder="••••••••"
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 placeholder:text-slate-400" />
          </div>
          {pwError && <p className="text-red-500 text-xs">{pwError}</p>}
          {pwSaved && <p className="text-emerald-600 text-xs">Đã đổi mật khẩu!</p>}
          <button onClick={handleChangePassword} disabled={pwSaving || !pwForm.current || !pwForm.next}
            className="px-5 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast disabled:opacity-50">
            {pwSaving ? 'Đang đổi...' : 'Đổi mật khẩu'}
          </button>
        </div>
        )}
      </div>

      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
        <h3 className="font-semibold text-slate-900 mb-1">Thông báo</h3>
        <p className="text-xs text-slate-400 mb-4">Tùy chọn hiển thị trên trình duyệt này — chưa đồng bộ qua email/thiết bị khác.</p>
        {[
          { key: 'budgetAlerts' as const, label: 'Cảnh báo vượt ngân sách', desc: 'Thông báo khi chi tiêu vượt quá ngân sách' },
          { key: 'weeklyReports' as const, label: 'Báo cáo tuần', desc: 'Nhận báo cáo tổng hợp hàng tuần' },
          { key: 'aiSuggestions' as const, label: 'Đề xuất từ FinMate AI', desc: 'Nhận gợi ý tiết kiệm từ AI' },
        ].map(n => (
          <div key={n.key} className="flex items-center justify-between py-3 border-b border-slate-100 last:border-0">
            <div>
              <p className="text-sm font-medium text-slate-900">{n.label}</p>
              <p className="text-xs text-slate-500 mt-0.5">{n.desc}</p>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input type="checkbox" checked={notifPrefs[n.key]} onChange={e => setNotifPrefs(p => ({ ...p, [n.key]: e.target.checked }))} className="sr-only peer" />
              <div className="w-9 h-5 bg-slate-200 peer-focus:ring-2 peer-focus:ring-emerald-500/40 rounded-full peer peer-checked:bg-emerald-600 after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:after:translate-x-4" />
            </label>
          </div>
        ))}
      </div>
    </div>
  );
}
