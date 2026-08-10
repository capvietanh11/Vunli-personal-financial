"use client";

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import {
  requestGoogleRegistrationOtp,
  requestPhoneRegistrationOtp,
  verifyRegistrationOtp,
  type OtpChallenge,
} from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import GoogleIdentityButton from '@/components/GoogleIdentityButton';

type Method = 'choose' | 'phone' | 'otp';

export default function RegisterPage() {
  const router = useRouter();
  const { refreshMe } = useAuth();
  const [method, setMethod] = useState<Method>('choose');
  const [challenge, setChallenge] = useState<OtpChallenge | null>(null);
  const [form, setForm] = useState({ fullName: '', email: '', phone: '', password: '', confirmPassword: '' });
  const [agree, setAgree] = useState(false);
  const [otp, setOtp] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const update = (field: keyof typeof form) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setForm(current => ({ ...current, [field]: event.target.value }));

  const validate = () => {
    if (!form.fullName.trim()) return 'Vui lòng nhập họ và tên.';
    if (method === 'phone' && form.phone.replace(/\D/g, '').length < 9) return 'Số điện thoại không hợp lệ.';
    if (form.password.length < 6) return 'Mật khẩu phải có ít nhất 6 ký tự.';
    if (form.password !== form.confirmPassword) return 'Mật khẩu xác nhận không khớp.';
    if (!agree) return 'Bạn cần đồng ý với Điều khoản dịch vụ và Chính sách bảo mật.';
    return '';
  };

  const handleGoogleCredential = async (credential: string) => {
    setError('');
    setLoading(true);
    try {
      const result = await requestGoogleRegistrationOtp(credential);
      setChallenge(result);
      setOtp(result.debug_otp || '');
      setMethod('otp');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể đăng ký bằng Google.');
    } finally {
      setLoading(false);
    }
  };

  const requestOtp = async (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    const validationError = validate();
    if (validationError) { setError(validationError); return; }
    setLoading(true);
    try {
      const result = await requestPhoneRegistrationOtp(form.fullName.trim(), form.phone.trim(), form.password);
      setChallenge(result);
      setOtp(result.debug_otp || '');
      setMethod('otp');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể gửi mã OTP.');
    } finally {
      setLoading(false);
    }
  };

  const verifyOtp = async (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    if (!challenge || !/^\d{6}$/.test(otp)) { setError('OTP phải gồm đúng 6 chữ số.'); return; }
    setLoading(true);
    try {
      await verifyRegistrationOtp(challenge.challenge_id, otp);
      await refreshMe();
      router.push('/user/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'OTP không hợp lệ.');
      setLoading(false);
    }
  };

  const backToChoose = () => {
    setMethod('choose'); setChallenge(null); setOtp(''); setError('');
  };

  return (
    <main className="min-h-screen bg-gradient-to-br from-emerald-50 via-white to-sky-50 px-5 py-9">
      <div className="mx-auto w-full max-w-[560px]">
        <div className="mb-8 flex items-center justify-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500 text-xl font-bold text-white shadow-sm">F</div>
          <span className="text-2xl font-bold text-slate-950">FinMate</span>
        </div>

        <section className="rounded-3xl border border-slate-100 bg-white p-7 shadow-lg shadow-slate-200/50 sm:p-10">
          <h1 className="text-3xl font-bold text-slate-950">Tạo tài khoản</h1>
          <p className="mt-1 text-slate-500">
            {method === 'choose' ? 'Chọn phương thức đăng ký phù hợp với bạn' : method === 'otp' ? 'Xác minh tài khoản bằng mã OTP' : 'Miễn phí, không cần thẻ tín dụng'}
          </p>

          {method === 'choose' && (
            <div className="mt-8 space-y-4">
              <GoogleIdentityButton onCredential={handleGoogleCredential} disabled={loading} text="signup_with" />
              <div className="flex items-center gap-4 text-xs font-medium text-slate-400"><span className="h-px flex-1 bg-slate-200" />HOẶC<span className="h-px flex-1 bg-slate-200" /></div>
              <button onClick={() => { setMethod('phone'); setError(''); }} className="flex w-full items-center justify-center gap-3 rounded-2xl border border-slate-200 px-5 py-4 font-semibold text-slate-800 transition hover:border-emerald-300 hover:bg-emerald-50">
                <span aria-hidden>☎</span> Đăng ký bằng số điện thoại
              </button>
            </div>
          )}

          {method === 'phone' && (
            <form onSubmit={requestOtp} className="mt-8 space-y-5">
              <Field label="Họ và tên" value={form.fullName} onChange={update('fullName')} placeholder="Nguyễn Văn A" autoComplete="name" />
              <Field label="Số điện thoại" type="tel" value={form.phone} onChange={update('phone')} placeholder="0901234567" autoComplete="tel" />
              <Field label="Mật khẩu" type="password" value={form.password} onChange={update('password')} placeholder="Tối thiểu 6 ký tự" autoComplete="new-password" />
              <Field label="Xác nhận mật khẩu" type="password" value={form.confirmPassword} onChange={update('confirmPassword')} placeholder="Nhập lại mật khẩu" autoComplete="new-password" />

              <div className="flex gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-emerald-100 text-emerald-600">✓</span>
                <p>Tài khoản sẽ được tạo với vai trò <strong>Người dùng</strong>. Dữ liệu được bảo vệ và chỉ thuộc về tài khoản của bạn.</p>
              </div>

              <label className="flex cursor-pointer items-start gap-3 text-sm text-slate-600">
                <input type="checkbox" checked={agree} onChange={event => setAgree(event.target.checked)} className="mt-1 h-4 w-4 accent-emerald-600" />
                <span>Tôi đồng ý với <span className="font-semibold text-emerald-600">Điều khoản dịch vụ</span> và <span className="font-semibold text-emerald-600">Chính sách bảo mật</span>.</span>
              </label>

              <button disabled={loading} className="w-full rounded-2xl bg-emerald-600 py-3.5 font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-60">
                {loading ? 'Đang gửi mã OTP...' : 'Tạo tài khoản'}
              </button>
              <button type="button" onClick={backToChoose} className="w-full text-sm font-medium text-slate-500 hover:text-slate-800">← Chọn phương thức khác</button>
            </form>
          )}

          {method === 'otp' && challenge && (
            <form onSubmit={verifyOtp} className="mt-8 space-y-5">
              <div className="rounded-2xl border border-emerald-100 bg-emerald-50 p-4 text-sm text-slate-700">
                Mã OTP đã được gửi tới <strong>{challenge.destination_hint}</strong>. Mã có hiệu lực {Math.ceil(challenge.expires_in_seconds / 60)} phút.
              </div>
              {challenge.debug_otp && <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">Chế độ development — OTP: <strong className="font-mono">{challenge.debug_otp}</strong></div>}
              <input aria-label="Mã OTP" value={otp} onChange={event => setOtp(event.target.value.replace(/\D/g, '').slice(0, 6))} inputMode="numeric" maxLength={6} placeholder="000000" autoFocus className="w-full rounded-2xl border border-slate-200 px-4 py-4 text-center text-2xl tracking-[0.45em] text-slate-900 outline-none transition focus:border-emerald-500 focus:ring-4 focus:ring-emerald-100" />
              <button disabled={loading} className="w-full rounded-2xl bg-emerald-600 py-3.5 font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-60">{loading ? 'Đang xác minh...' : 'Xác nhận OTP'}</button>
              <button type="button" onClick={backToChoose} className="w-full text-sm font-medium text-slate-500 hover:text-slate-800">← Đăng ký lại</button>
            </form>
          )}

          {error && <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">{error}</div>}
        </section>

        <p className="mt-6 text-center text-sm text-slate-500">Đã có tài khoản? <button onClick={() => router.push('/login')} className="font-semibold text-emerald-600 hover:text-emerald-700">Đăng nhập</button></p>
      </div>
    </main>
  );
}

function Field({ label, ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="block text-sm font-semibold text-slate-700">
      {label}
      <input {...props} required className="mt-2 w-full rounded-2xl border border-slate-200 px-4 py-3 text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-100" />
    </label>
  );
}
