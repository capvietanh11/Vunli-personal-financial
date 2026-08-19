"use client";

import { useEffect, useState } from 'react';
import { Activity, BellRing, CircleAlert, CircleCheck, RefreshCw } from 'lucide-react';
import { adminGetOpsStatus, type OpsAlert, type OpsStatus } from '@/lib/api';

const tone: Record<OpsAlert['status'], string> = {
  normal: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  warning: 'border-amber-200 bg-amber-50 text-amber-700',
  critical: 'border-red-200 bg-red-50 text-red-700',
  unknown: 'border-slate-200 bg-slate-50 text-slate-500',
};

const formatValue = (alert: OpsAlert) => {
  if (alert.unit === 'status') return alert.value === 1 ? 'Online' : 'Offline';
  if (alert.value === null) return 'Chưa đủ dữ liệu';
  if (alert.unit === 'USD') return `$${alert.value.toLocaleString('en-US')}`;
  return `${alert.value.toLocaleString('vi-VN')} ${alert.unit}`;
};

export default function OpsPage() {
  const [data, setData] = useState<OpsStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try { setData(await adminGetOpsStatus()); }
    catch (e) { setError(e instanceof Error ? e.message : 'Không thể tải trạng thái vận hành'); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-start justify-between gap-4">
        <div><h2 className="text-xl font-semibold text-slate-900">Vận hành & cảnh báo</h2><p className="mt-1 text-sm text-slate-500">Cùng một bộ ngưỡng được dùng cho dashboard và email scheduler.</p></div>
        <button onClick={load} disabled={loading} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"><RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Làm mới</button>
      </div>

      {error && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      <section className="relative overflow-hidden rounded-2xl bg-slate-900 p-6 text-white">
        <div className="absolute -right-12 -top-16 h-48 w-48 rounded-full bg-emerald-500/15 blur-2xl" />
        <div className="relative flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4"><div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10"><Activity className="h-6 w-6 text-emerald-400" /></div><div><p className="text-sm text-slate-400">Trạng thái hiện tại</p><p className="text-2xl font-semibold">{data?.active_count ? `${data.active_count} cảnh báo cần chú ý` : 'Hệ thống ổn định'}</p></div></div>
          <div className={`flex items-center gap-2 rounded-xl px-3 py-2 text-xs ${data?.email_configured ? 'bg-emerald-400/10 text-emerald-300' : 'bg-amber-400/10 text-amber-300'}`}><BellRing className="h-4 w-4" />{data?.email_configured ? 'Email alert đã cấu hình' : 'Chưa cấu hình ADMIN_ALERT_EMAIL'}</div>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {data?.alerts.map(alert => (
          <article key={alert.key} className={`rounded-2xl border p-5 ${tone[alert.status]}`}>
            <div className="flex items-start justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-[0.14em] opacity-70">{alert.status}</p><h3 className="mt-1 font-semibold text-slate-900">{alert.label}</h3></div>{alert.status === 'normal' ? <CircleCheck className="h-5 w-5" /> : <CircleAlert className="h-5 w-5" />}</div>
            <p className="mt-5 text-2xl font-bold text-slate-900">{formatValue(alert)}</p>
            {alert.unit !== 'status' && <p className="mt-1 font-mono text-xs opacity-70">Ngưỡng: {alert.threshold} {alert.unit}</p>}
            <p className="mt-4 text-xs leading-5 opacity-80">{alert.message}</p>
          </article>
        ))}
      </div>

      {!loading && !data && !error && <div className="py-16 text-center text-sm text-slate-400">Không có dữ liệu vận hành.</div>}
    </div>
  );
}
