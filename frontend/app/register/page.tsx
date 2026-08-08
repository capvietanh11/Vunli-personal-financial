"use client";

import Script from 'next/script';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import {
  requestGoogleRegistrationOtp,
  requestPhoneRegistrationOtp,
  verifyRegistrationOtp,
  type OtpChallenge,
} from '@/lib/api';
import { useAuth } from '@/lib/auth-context';

declare global {
  interface Window {
    google?: {
      accounts: { id: {
        initialize: (options: { client_id: string; callback: (response: { credential: string }) => void }) => void;
        renderButton: (element: HTMLElement, options: Record<string, unknown>) => void;
      }};
    };
  }
}

type Method = 'choose' | 'phone' | 'otp';

export default function RegisterPage() {
  const router = useRouter();
  const { refreshMe } = useAuth();
  const googleButton = useRef<HTMLDivElement>(null);
  const [method, setMethod] = useState<Method>('choose');
  const [challenge, setChallenge] = useState<OtpChallenge | null>(null);
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const googleClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || '';

  const showChallenge = (value: OtpChallenge) => {
    setChallenge(value);
    setOtp(value.debug_otp || '');
    setMethod('otp');
  };

  const initializeGoogle = () => {
    if (!googleClientId || !window.google || !googleButton.current) return;
    googleButton.current.innerHTML = '';
    window.google.accounts.id.initialize({
      client_id: googleClientId,
      callback: async ({ credential }) => {
        setError(''); setLoading(true);
        try { showChallenge(await requestGoogleRegistrationOtp(credential)); }
        catch (err) { setError(err instanceof Error ? err.message : 'Không thể xác thực Google.'); }
        finally { setLoading(false); }
      },
    });
    window.google.accounts.id.renderButton(googleButton.current, {
      type: 'standard', theme: 'outline', size: 'large', text: 'signup_with', width: 350,
    });
  };

  useEffect(() => { initializeGoogle(); }, [googleClientId]);

  const requestPhoneOtp = async (event: React.FormEvent) => {
    event.preventDefault(); setError('');
    if (!fullName.trim() || !phone.trim()) { setError('Vui lòng nhập họ tên và số điện thoại.'); return; }
    setLoading(true);
    try { showChallenge(await requestPhoneRegistrationOtp(fullName.trim(), phone.trim())); }
    catch (err) { setError(err instanceof Error ? err.message : 'Không thể gửi OTP.'); }
    finally { setLoading(false); }
  };

  const verifyOtp = async (event: React.FormEvent) => {
    event.preventDefault(); setError('');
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

  const back = () => { setMethod('choose'); setChallenge(null); setOtp(''); setError(''); };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-gradient-to-br from-slate-50 to-emerald-50">
      <Script src="https://accounts.google.com/gsi/client" strategy="afterInteractive" onLoad={initializeGoogle} />
      <div className="w-full max-w-md">
        <div className="flex items-center gap-2 mb-8 justify-center">
          <div className="w-9 h-9 rounded-lg flex items-center justify-center bg-emerald-600 text-white font-bold">F</div>
          <span className="text-xl font-bold text-slate-900">FinMate</span>
        </div>
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-8">
          <h1 className="text-2xl text-slate-900 mb-1">Tạo tài khoản</h1>
          <p className="text-slate-500 text-sm mb-6">Xác minh an toàn bằng mã OTP</p>

          {method === 'choose' && (
            <div className="space-y-4">
              {googleClientId ? <div ref={googleButton} className="flex justify-center min-h-11" /> : (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-700">
                  Đăng ký Google chưa được cấu hình. Thêm NEXT_PUBLIC_GOOGLE_CLIENT_ID vào frontend/.env.local.
                </div>
              )}
              <div className="flex items-center gap-3 text-xs text-slate-400"><span className="h-px bg-slate-200 flex-1" />HOẶC<span className="h-px bg-slate-200 flex-1" /></div>
              <button onClick={() => setMethod('phone')} className="w-full py-3 rounded-xl border border-slate-200 text-slate-700 font-semibold hover:bg-slate-50">
                ☎ Đăng ký bằng số điện thoại
              </button>
            </div>
          )}

          {method === 'phone' && (
            <form onSubmit={requestPhoneOtp} className="space-y-4">
              <label className="block text-sm font-medium text-slate-600">Họ và tên
                <input value={fullName} onChange={e => setFullName(e.target.value)} placeholder="Nguyễn Văn A" className="mt-1.5 w-full px-4 py-2.5 rounded-lg border border-slate-200 text-slate-900" />
              </label>
              <label className="block text-sm font-medium text-slate-600">Số điện thoại
                <input value={phone} onChange={e => setPhone(e.target.value)} placeholder="0901234567" inputMode="tel" className="mt-1.5 w-full px-4 py-2.5 rounded-lg border border-slate-200 text-slate-900" />
              </label>
              <button disabled={loading} className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-semibold disabled:opacity-60">{loading ? 'Đang gửi...' : 'Gửi mã OTP'}</button>
              <button type="button" onClick={back} className="w-full text-sm text-slate-500">Quay lại</button>
            </form>
          )}

          {method === 'otp' && challenge && (
            <form onSubmit={verifyOtp} className="space-y-4">
              <p className="text-sm text-slate-600">Mã OTP đã được gửi tới <strong>{challenge.destination_hint}</strong>. Mã có hiệu lực {Math.ceil(challenge.expires_in_seconds / 60)} phút.</p>
              {challenge.debug_otp && <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 text-sm text-amber-800">Chế độ development — OTP: <strong className="font-mono">{challenge.debug_otp}</strong></div>}
              <input value={otp} onChange={e => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))} inputMode="numeric" maxLength={6} placeholder="000000" className="w-full text-center tracking-[0.5em] text-xl px-4 py-3 rounded-lg border border-slate-200 text-slate-900" />
              <button disabled={loading} className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-semibold disabled:opacity-60">{loading ? 'Đang xác minh...' : 'Xác nhận OTP'}</button>
              <button type="button" onClick={back} className="w-full text-sm text-slate-500">Chọn cách đăng ký khác</button>
            </form>
          )}

          {error && <div className="mt-4 px-4 py-3 rounded-lg bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>}
          {loading && method === 'choose' && <p className="mt-3 text-center text-sm text-slate-500">Đang xử lý...</p>}
        </div>
        <p className="text-center text-sm text-slate-500 mt-4">Đã có tài khoản? <button onClick={() => router.push('/login')} className="font-semibold text-emerald-600">Đăng nhập</button></p>
      </div>
    </div>
  );
}
