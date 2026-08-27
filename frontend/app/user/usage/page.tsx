"use client";

import { useEffect, useState } from 'react';
import { Bot, CheckCircle2, Clock, CreditCard, DollarSign, Zap, type LucideIcon } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { type UsageSummary, getUsageSummary } from '@/lib/api';

const fmtInt = (n: number) => n.toLocaleString('vi-VN');
// Real AI spend is typically a fraction of a cent per message, so 2 decimals would
// round almost everything down to "$0.00" — show enough precision to stay meaningful,
// same idea as src/services/cost.py rounding to 6 decimals server-side.
const fmtCost = (n: number | null) => (n === null ? '—' : n < 0.01 ? `$${n.toFixed(4)}` : `$${n.toFixed(2)}`);
const dayLabel = (iso: string) => {
  const [, , d] = iso.split('-');
  return String(Number(d));
};
const monthLabel = (period: string) => {
  const [y, m] = period.split('-');
  return `Tháng ${Number(m)}/${y}`;
};

export default function Usage() {
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    getUsageSummary()
      .then(setUsage)
      .catch(() => setError('Không thể tải dữ liệu sử dụng. Vui lòng kiểm tra kết nối tới máy chủ.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-6 text-center text-slate-400 text-sm">Đang tải dữ liệu sử dụng...</div>;
  }

  if (error || !usage) {
    return (
      <div className="p-6">
        <div className="px-4 py-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">{error || 'Không có dữ liệu.'}</div>
      </div>
    );
  }

  const cacheHitRate = usage.prompt_tokens_this_month > 0
    ? Math.round((usage.cached_tokens_this_month / usage.prompt_tokens_this_month) * 100)
    : null;

  const statCards: { label: string; value: string; icon: LucideIcon; color: string }[] = [
    { label: `Lượt gọi AI · ${monthLabel(usage.period)}`, value: fmtInt(usage.calls_this_month), icon: Bot, color: '#10b981' },
    { label: `Chi phí ước tính · ${monthLabel(usage.period)}`, value: fmtCost(usage.cost_usd_this_month), icon: DollarSign, color: '#8b5cf6' },
    { label: 'Tỉ lệ thành công', value: `${usage.success_rate_this_month}%`, icon: CheckCircle2, color: '#059669' },
    {
      label: 'Độ trễ trung bình',
      value: usage.avg_latency_ms_this_month === null
        ? '—'
        : usage.avg_latency_ms_this_month >= 1000
          ? `${(usage.avg_latency_ms_this_month / 1000).toFixed(1)}s`
          : `${usage.avg_latency_ms_this_month}ms`,
      icon: Clock, color: '#f59e0b',
    },
    { label: 'Token đọc từ cache', value: cacheHitRate === null ? '—' : `${cacheHitRate}%`, icon: Zap, color: '#0ea5e9' },
  ];

  const chartData = usage.by_day.map(d => ({ day: dayLabel(d.day), calls: d.calls, tokens: d.tokens }));
  const hasActivity = usage.calls_this_month > 0;

  return (
    <div className="p-6 space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Mức sử dụng AI</h2>
        <p className="text-sm text-slate-500 mt-0.5">Theo dõi số lượt gọi và chi phí ước tính của Vunli AI cho tài khoản của bạn — model đang dùng: <span className="font-mono text-slate-700">{usage.model_name}</span></p>
        <p className="text-xs text-slate-400 mt-1">Mỗi lượt gọi có một phần token cố định (system prompt + danh sách công cụ) không đổi giữa các lượt, nên được nhà cung cấp tự động đọc từ cache và tính phí rẻ hơn — xem tỉ lệ ở thẻ &quot;Token đọc từ cache&quot; bên dưới.</p>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {statCards.map(c => (
          <div key={c.label} className="bg-white rounded-2xl border border-slate-100 p-4 shadow-sm hover-lift transition-fast">
            <div className="w-9 h-9 rounded-lg flex items-center justify-center mb-3" style={{ background: `${c.color}1a` }}>
              <c.icon className="w-5 h-5" style={{ color: c.color }} />
            </div>
            <p className="text-xs text-slate-400">{c.label}</p>
            <p className="text-xl font-bold mt-0.5" style={{ color: c.color }}>{c.value}</p>
          </div>
        ))}
      </div>

      {/* Trend chart */}
      <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm hover-lift transition-fast">
        <h3 className="font-semibold text-slate-900 mb-4">
          Lượt gọi theo ngày — {monthLabel(usage.period)}
        </h3>
        {!hasActivity ? (
          <p className="text-sm text-slate-400 py-10 text-center">Chưa có lượt gọi AI nào trong tháng này.</p>
        ) : (
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={chartData} barCategoryGap="20%">
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
              <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} width={28} />
              <Tooltip formatter={(v, name) => [fmtInt(Number(v)), name === 'calls' ? 'Lượt gọi' : 'Token']} labelFormatter={d => `Ngày ${d}`} />
              <Bar dataKey="calls" name="calls" fill="#10b981" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* All-time footer */}
      <div className="bg-slate-50 border border-slate-100 rounded-2xl p-4 flex items-center justify-between flex-wrap gap-2">
        <p className="text-xs text-slate-500">Từ trước tới nay: <strong className="text-slate-900">{fmtInt(usage.calls_total)}</strong> lượt gọi · <strong className="text-slate-900">{fmtCost(usage.cost_usd_total)}</strong></p>
      </div>

      {/* Billing placeholder — honest "not built yet", not fake data */}
      <div className="bg-white rounded-2xl border border-dashed border-slate-200 p-5 hover-lift transition-fast">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center flex-shrink-0">
            <CreditCard className="w-5 h-5 text-slate-400" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">Gói cước &amp; thanh toán</p>
            <p className="text-sm text-slate-500 mt-1">Vunli hiện chưa thu phí — bạn đang dùng bản miễn phí không giới hạn. Gói cước và thanh toán sẽ được bổ sung sau.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
