"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';

export default function RegisterPage() {
  const router = useRouter();
  const { register } = useAuth();
  const [form, setForm] = useState({ fullName: '', email: '', password: '', confirmPassword: '' });
  const [agree, setAgree] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);

  const validate = () => {
    const e: Record<string, string> = {};
    if (!form.fullName.trim()) e.fullName = 'Vui lòng nhập họ và tên.';
    if (!form.email.includes('@')) e.email = 'Email không hợp lệ.';
    if (form.password.length < 6) e.password = 'Mật khẩu tối thiểu 6 ký tự.';
    if (form.password !== form.confirmPassword) e.confirmPassword = 'Mật khẩu xác nhận không khớp.';
    if (!agree) e.agree = 'Bạn cần đồng ý với điều khoản.';
    return e;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs = validate();
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;
    setLoading(true);
    try {
      await register(form.fullName, form.email, form.password);
      setLoading(false);
      setSuccess(true);
      setTimeout(() => router.push('/user/dashboard'), 1500);
    } catch (err) {
      setLoading(false);
      setErrors({ email: err instanceof Error ? err.message : 'Không thể tạo tài khoản. Vui lòng thử lại.' });
    }
  };

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }));

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-gradient-to-br from-slate-50 to-emerald-50">
      <div className="w-full max-w-md">
        <div className="flex items-center gap-2 mb-8 justify-center">
          <div className="w-9 h-9 rounded-lg flex items-center justify-center bg-emerald-600">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
          </div>
          <span className="text-xl font-bold text-slate-900" style={{ fontFamily: 'DM Sans, sans-serif' }}>FinMate</span>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-8">
          <h2 className="font-normal text-2xl text-slate-900 mb-1">Tạo tài khoản</h2>
          <p className="text-slate-500 text-sm mb-6">Miễn phí, không cần thẻ tín dụng</p>

          {success ? (
            <div className="text-center py-8">
              <div className="w-16 h-16 rounded-full bg-emerald-50 flex items-center justify-center mx-auto mb-4">
                <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="#059669" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
              </div>
              <h3 className="font-semibold text-lg text-slate-900 mb-1">Đăng ký thành công!</h3>
              <p className="text-slate-500 text-sm">Đang chuyển đến trang tổng quan...</p>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {[
                { key: 'fullName', label: 'Họ và tên', type: 'text', placeholder: 'Nguyễn Văn A' },
                { key: 'email', label: 'Email', type: 'email', placeholder: 'ten@email.com' },
                { key: 'password', label: 'Mật khẩu', type: 'password', placeholder: '••••••••' },
                { key: 'confirmPassword', label: 'Xác nhận mật khẩu', type: 'password', placeholder: '••••••••' },
              ].map(f => (
                <div key={f.key}>
                  <label className="block text-sm font-medium text-slate-500 mb-1.5">{f.label}</label>
                  <input type={f.type} value={form[f.key as keyof typeof form]}
                    onChange={set(f.key)} placeholder={f.placeholder}
                    className={`w-full px-4 py-2.5 rounded-lg border text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 transition-fast placeholder:text-slate-400 ${errors[f.key] ? 'border-red-300 bg-red-50' : 'border-slate-200 bg-white'}`} />
                  {errors[f.key] && <p className="text-red-500 text-xs mt-1">{errors[f.key]}</p>}
                </div>
              ))}

              <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                <div className="flex items-start gap-2">
                  <div className="w-5 h-5 rounded-full bg-emerald-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                    <svg width="10" height="10" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" fill="#059669"/><path d="M8 12l3 3 5-5" stroke="white" strokeWidth="2" strokeLinecap="round"/></svg>
                  </div>
                  <p className="font-mono text-[11px] uppercase tracking-wide text-slate-400 leading-relaxed">Tài khoản sẽ được tạo với vai trò <span className="text-emerald-600">Người dùng</span>. Dữ liệu được mã hóa và bảo mật tuyệt đối.</p>
                </div>
              </div>

              <label className={`flex items-start gap-2 cursor-pointer ${errors.agree ? 'text-red-500' : 'text-slate-500'}`}>
                <input type="checkbox" checked={agree} onChange={e => setAgree(e.target.checked)} className="mt-0.5 w-4 h-4 accent-emerald-600" />
                <span className="text-sm">Tôi đồng ý với <button type="button" className="font-medium text-emerald-600">Điều khoản dịch vụ</button> và <button type="button" className="font-medium text-emerald-600">Chính sách bảo mật</button></span>
              </label>
              {errors.agree && <p className="text-red-500 text-xs -mt-2">{errors.agree}</p>}

              <button type="submit" disabled={loading}
                className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-semibold text-sm transition-fast hover:bg-emerald-700 disabled:opacity-60">
                {loading ? 'Đang tạo tài khoản...' : 'Tạo tài khoản'}
              </button>
            </form>
          )}
        </div>

        <p className="text-center text-sm text-slate-500 mt-4">
          Đã có tài khoản?{' '}
          <button onClick={() => router.push('/login')} className="font-semibold text-emerald-600">Đăng nhập</button>
        </p>
      </div>
    </div>
  );
}
