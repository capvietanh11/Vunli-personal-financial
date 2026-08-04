"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';

const monthlyData = [
  { month: 'T3', income: 14000000, expense: 9200000 },
  { month: 'T4', income: 15000000, expense: 10500000 },
  { month: 'T5', income: 13500000, expense: 8900000 },
  { month: 'T6', income: 16000000, expense: 11200000 },
  { month: 'T7', income: 15000000, expense: 9800000 },
  { month: 'T8', income: 15000000, expense: 10200000 },
];

const catData = [
  { name: 'Ăn uống', value: 3800000, prev: 3100000, color: '#f59e0b' },
  { name: 'Di chuyển', value: 1200000, prev: 1100000, color: '#3b82f6' },
  { name: 'Mua sắm', value: 2100000, prev: 1400000, color: '#8b5cf6' },
  { name: 'Hóa đơn', value: 1500000, prev: 1500000, color: '#06b6d4' },
  { name: 'Giải trí', value: 900000, prev: 800000, color: '#f43f5e' },
  { name: 'Khác', value: 700000, prev: 600000, color: '#94a3b8' },
];

const topTx = [
  { desc: 'Shopee mua sắm', cat: 'Mua sắm', amount: 1200000 },
  { desc: 'Tiền thuê nhà', cat: 'Hóa đơn', amount: 800000 },
  { desc: 'Grab Food', cat: 'Ăn uống', amount: 650000 },
  { desc: 'Gym tháng 8', cat: 'Sức khỏe', amount: 500000 },
  { desc: 'Netflix', cat: 'Giải trí', amount: 179000 },
];

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';

export default function Reports() {
  const router = useRouter();
  const [period, setPeriod] = useState<'week' | 'month' | 'custom'>('month');

  const thisMonth = monthlyData[5];
  const prevMonth = monthlyData[4];
  const expenseChange = Math.round(((thisMonth.expense - prevMonth.expense) / prevMonth.expense) * 100);

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900" style={{ fontFamily: 'DM Sans, sans-serif' }}>Báo cáo tài chính</h2>
          <p className="text-sm text-slate-400 mt-0.5">Phân tích thu chi theo thời gian</p>
        </div>
        <div className="flex gap-2.5 items-center flex-wrap">
          <div className="flex rounded-xl overflow-hidden border border-slate-200 bg-white">
            {(['week', 'month', 'custom'] as const).map(p => (
              <button key={p} onClick={() => setPeriod(p)}
                className={`px-3 py-2 text-xs font-semibold transition-all ${period === p ? 'bg-emerald-500 text-white' : 'text-slate-500 hover:bg-slate-50'}`}>
                {p === 'week' ? 'Tuần' : p === 'month' ? 'Tháng' : 'Tùy chỉnh'}
              </button>
            ))}
          </div>
          <button className="flex items-center gap-2 px-4 py-2 rounded-xl text-slate-700 text-sm font-semibold bg-white border border-slate-200 hover:border-slate-300 transition-all">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#64748b" strokeWidth="2" strokeLinecap="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            Xuất báo cáo
          </button>
        </div>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Thu nhập T8', value: 15000000, prev: 15000000, color: '#10b981', icon: '💰' },
          { label: 'Chi tiêu T8', value: 10200000, prev: 9800000, color: '#ef4444', icon: '💸' },
          { label: 'Tiết kiệm T8', value: 4800000, prev: 5200000, color: '#3b82f6', icon: '🏦' },
          { label: 'Tỉ lệ tiết kiệm', value: 32, prev: 35, color: '#8b5cf6', icon: '📊', pct: true },
        ].map(c => {
          const chg = Math.round(((c.value - c.prev) / c.prev) * 100);
          return (
            <div key={c.label} className="bg-white rounded-2xl border border-slate-100 p-4 shadow-sm">
              <div className="flex items-center justify-between mb-2">
                <span className="text-lg">{c.icon}</span>
                <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${chg >= 0 ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-600'}`}>
                  {chg >= 0 ? '+' : ''}{chg}%
                </span>
              </div>
              <p className="text-xs text-slate-400">{c.label}</p>
              <p className="text-lg font-bold mt-0.5" style={{ color: c.color, fontFamily: 'DM Sans, sans-serif' }}>
                {c.pct ? `${c.value}%` : fmt(c.value)}
              </p>
            </div>
          );
        })}
      </div>

      {/* AI Insight */}
      <div className="bg-gradient-to-r from-violet-50 to-purple-50 border border-violet-200 rounded-2xl p-5">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-violet-100 flex items-center justify-center flex-shrink-0 text-lg">🤖</div>
          <div className="flex-1">
            <p className="text-sm font-bold text-violet-900 mb-1">Nhận xét từ FinMate AI</p>
            <p className="text-sm text-violet-800 leading-relaxed">
              Chi tiêu tháng này tăng <strong>{expenseChange}%</strong> so với tháng trước, chủ yếu do <strong>Mua sắm tăng 700.000đ</strong>.
              Nếu duy trì tốc độ chi tiêu hiện tại, bạn dự kiến tiết kiệm được <strong>4.800.000đ</strong> cuối tháng.
            </p>
            <button onClick={() => router.push('/user/ai-chat')} className="mt-3 text-xs font-semibold text-violet-700 border border-violet-300 bg-white rounded-lg px-3 py-1.5 hover:bg-violet-50 transition-colors">
              💬 Hỏi FinMate AI để biết thêm
            </button>
          </div>
        </div>
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-4" style={{ fontFamily: 'DM Sans, sans-serif' }}>Thu nhập vs Chi tiêu</h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={monthlyData} barCategoryGap="30%">
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={v => `${v / 1e6}tr`} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <Tooltip formatter={(v) => fmt(Number(v))} />
              <Bar dataKey="income" name="Thu nhập" fill="#10b981" radius={[4, 4, 0, 0]} />
              <Bar dataKey="expense" name="Chi tiêu" fill="#f87171" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-4" style={{ fontFamily: 'DM Sans, sans-serif' }}>Chi tiêu theo danh mục</h3>
          <ResponsiveContainer width="100%" height={160}>
            <PieChart>
              <Pie data={catData} cx="50%" cy="50%" outerRadius={65} dataKey="value" paddingAngle={3}>
                {catData.map((c, i) => <Cell key={i} fill={c.color} />)}
              </Pie>
              <Tooltip formatter={(v) => fmt(Number(v))} />
            </PieChart>
          </ResponsiveContainer>
          <div className="grid grid-cols-2 gap-1 mt-2">
            {catData.map(c => (
              <div key={c.name} className="flex items-center justify-between text-xs p-1.5 rounded-lg hover:bg-slate-50">
                <span className="flex items-center gap-1.5 text-slate-600"><span className="w-2 h-2 rounded-full" style={{ background: c.color }} />{c.name}</span>
                <span className="font-mono font-semibold text-slate-700">{(c.value / 1e6).toFixed(1)}tr</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Top transactions + Category comparison */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-4" style={{ fontFamily: 'DM Sans, sans-serif' }}>Giao dịch lớn nhất</h3>
          <div className="space-y-3">
            {topTx.map((t, i) => (
              <div key={i} className="flex items-center gap-3">
                <span className="w-6 h-6 rounded-full bg-slate-100 text-slate-500 text-xs flex items-center justify-center font-bold flex-shrink-0">{i + 1}</span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-slate-900 truncate">{t.desc}</p>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-500">{t.cat}</span>
                </div>
                <span className="text-sm font-bold text-red-500 font-mono flex-shrink-0">{fmt(t.amount)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-4" style={{ fontFamily: 'DM Sans, sans-serif' }}>So sánh với tháng trước</h3>
          <div className="space-y-3">
            {catData.map(c => {
              const delta = c.value - c.prev;
              const deltaPct = Math.round((delta / c.prev) * 100);
              return (
                <div key={c.name} className="flex items-center gap-3">
                  <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: c.color }} />
                  <span className="text-sm text-slate-700 flex-1">{c.name}</span>
                  <span className="text-xs font-mono text-slate-500">{fmt(c.prev)} → {fmt(c.value)}</span>
                  <span className={`text-xs font-bold px-2 py-0.5 rounded-full flex-shrink-0 ${delta > 0 ? 'bg-red-100 text-red-600' : 'bg-emerald-100 text-emerald-700'}`}>
                    {delta > 0 ? '+' : ''}{deltaPct}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
