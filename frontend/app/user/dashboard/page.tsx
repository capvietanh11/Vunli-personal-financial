"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';

const incomeExpenseData = [
  { month: 'T3', income: 14000000, expense: 9200000 },
  { month: 'T4', income: 15000000, expense: 10500000 },
  { month: 'T5', income: 13500000, expense: 8900000 },
  { month: 'T6', income: 16000000, expense: 11200000 },
  { month: 'T7', income: 15000000, expense: 10200000 },
  { month: 'T8', income: 15000000, expense: 10200000 },
];

const categoryData = [
  { name: 'Ăn uống', value: 3800000, color: '#f59e0b' },
  { name: 'Di chuyển', value: 1200000, color: '#3b82f6' },
  { name: 'Mua sắm', value: 2100000, color: '#8b5cf6' },
  { name: 'Hóa đơn', value: 1500000, color: '#06b6d4' },
  { name: 'Giải trí', value: 900000, color: '#f43f5e' },
  { name: 'Khác', value: 700000, color: '#94a3b8' },
];

const recentTx = [
  { date: '01/08', desc: 'Grab đi làm', cat: 'Di chuyển', type: 'chi', amount: -85000, status: 'hoàn thành' },
  { date: '01/08', desc: 'Lương tháng 8', cat: 'Thu nhập', type: 'thu', amount: 15000000, status: 'hoàn thành' },
  { date: '31/07', desc: 'Bún bò Huế', cat: 'Ăn uống', type: 'chi', amount: -65000, status: 'hoàn thành' },
  { date: '31/07', desc: 'Shopee mua sắm', cat: 'Mua sắm', type: 'chi', amount: -450000, status: 'hoàn thành' },
  { date: '30/07', desc: 'Tiền điện tháng 7', cat: 'Hóa đơn', type: 'chi', amount: -320000, status: 'hoàn thành' },
];

const budgetCards = [
  { cat: 'Ăn uống', spent: 1900000, budget: 2000000, pct: 95, color: '#f59e0b', status: 'warning' },
  { cat: 'Di chuyển', spent: 600000, budget: 1000000, pct: 60, color: '#10b981', status: 'ok' },
  { cat: 'Giải trí', spent: 550000, budget: 500000, pct: 110, color: '#ef4444', status: 'over' },
];

const fmt = (n: number) => (n < 0 ? '-' : '') + Math.abs(n).toLocaleString('vi-VN') + 'đ';

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-white border border-slate-100 rounded-xl shadow-lg p-3 text-xs">
      <p className="font-semibold text-slate-700 mb-2">{label}</p>
      {payload.map((p: any) => (
        <div key={p.name} className="flex items-center gap-2 mb-1">
          <span className="w-2 h-2 rounded-full" style={{ background: p.color }} />
          <span className="text-slate-600">{p.name === 'income' ? 'Thu nhập' : 'Chi tiêu'}:</span>
          <span className="font-semibold text-slate-900">{(p.value / 1e6).toFixed(1)}tr</span>
        </div>
      ))}
    </div>
  );
};

export default function Dashboard() {
  const router = useRouter();

  return (
    <div className="p-6 space-y-6 relative">
      {/* Warning banner */}
      <div className="flex items-center gap-3 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200">
        <span className="text-amber-600 text-lg">⚠️</span>
        <p className="text-sm text-amber-800 font-medium">Bạn đã sử dụng <strong>95% ngân sách Ăn uống</strong> tháng này. Còn lại: 100.000đ.</p>
        <button onClick={() => router.push('/user/budget')} className="ml-auto text-xs font-semibold text-amber-700 border border-amber-300 rounded-lg px-3 py-1 hover:bg-amber-100 transition-colors flex-shrink-0">Xem ngân sách</button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Tổng thu nhập', value: 15000000, icon: '💰', color: '#10b981', bg: '#f0fdf4', border: '#bbf7d0', delta: '+5%' },
          { label: 'Tổng chi tiêu', value: 10200000, icon: '💸', color: '#ef4444', bg: '#fef2f2', border: '#fecaca', delta: '+8%' },
          { label: 'Số dư', value: 4800000, icon: '🏦', color: '#3b82f6', bg: '#eff6ff', border: '#bfdbfe', delta: '' },
          { label: 'Tiết kiệm mục tiêu', value: 2000000, icon: '🎯', color: '#8b5cf6', bg: '#f5f3ff', border: '#ddd6fe', delta: '40%' },
        ].map(c => (
          <div key={c.label} className="bg-white rounded-2xl border p-5 shadow-sm hover:shadow-md transition-shadow" style={{ borderColor: c.border }}>
            <div className="flex items-start justify-between mb-3">
              <span className="text-2xl">{c.icon}</span>
              {c.delta && <span className="text-xs font-semibold px-2 py-0.5 rounded-full" style={{ color: c.color, background: c.bg }}>{c.delta}</span>}
            </div>
            <p className="text-xs text-slate-500 mb-1">{c.label}</p>
            <p className="text-xl font-bold" style={{ color: c.color, fontFamily: 'DM Sans, sans-serif' }}>{fmt(c.value)}</p>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Area chart */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900" style={{ fontFamily: 'DM Sans, sans-serif' }}>Thu nhập và chi tiêu theo thời gian</h3>
            <div className="flex gap-3 text-xs">
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />Thu nhập</span>
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-red-400" />Chi tiêu</span>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={incomeExpenseData}>
              <defs>
                <linearGradient id="incomeGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#10b981" stopOpacity={0.2} />
                  <stop offset="100%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="expenseGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#ef4444" stopOpacity={0.15} />
                  <stop offset="100%" stopColor="#ef4444" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={v => `${v / 1e6}tr`} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <Tooltip content={<CustomTooltip />} />
              <Area type="monotone" dataKey="income" stroke="#10b981" strokeWidth={2} fill="url(#incomeGrad)" dot={false} />
              <Area type="monotone" dataKey="expense" stroke="#ef4444" strokeWidth={2} fill="url(#expenseGrad)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Donut chart */}
        <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-4" style={{ fontFamily: 'DM Sans, sans-serif' }}>Chi tiêu theo danh mục</h3>
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie data={categoryData} cx="50%" cy="50%" innerRadius={50} outerRadius={75} paddingAngle={3} dataKey="value">
                {categoryData.map((c, i) => <Cell key={i} fill={c.color} />)}
              </Pie>
              <Tooltip formatter={(v) => fmt(Number(v))} />
            </PieChart>
          </ResponsiveContainer>
          <div className="grid grid-cols-2 gap-1 mt-2">
            {categoryData.map(c => (
              <div key={c.name} className="flex items-center gap-1.5 text-xs text-slate-600">
                <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: c.color }} />
                <span className="truncate">{c.name}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Budget progress + Recent tx */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Budget */}
        <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900" style={{ fontFamily: 'DM Sans, sans-serif' }}>Ngân sách tháng 8</h3>
            <button onClick={() => router.push('/user/budget')} className="text-xs text-emerald-600 font-medium hover:underline">Xem tất cả</button>
          </div>
          <div className="space-y-4">
            {budgetCards.map(b => (
              <div key={b.cat}>
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-medium text-slate-700">{b.cat}</span>
                  <span className={`font-semibold ${b.status === 'over' ? 'text-red-500' : b.status === 'warning' ? 'text-amber-600' : 'text-slate-500'}`}>{b.pct}%</span>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
                  <div className="h-2 rounded-full transition-all" style={{ width: `${Math.min(b.pct, 100)}%`, background: b.status === 'over' ? '#ef4444' : b.status === 'warning' ? '#f59e0b' : '#10b981' }} />
                </div>
                <div className="flex justify-between text-xs mt-1 text-slate-400">
                  <span>{(b.spent / 1e6).toFixed(1)}tr</span>
                  <span>{(b.budget / 1e6).toFixed(1)}tr</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Recent transactions */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900" style={{ fontFamily: 'DM Sans, sans-serif' }}>Giao dịch gần đây</h3>
            <button onClick={() => router.push('/user/transactions')} className="text-xs text-emerald-600 font-medium hover:underline">Xem tất cả</button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100">
                  {['Ngày', 'Nội dung', 'Danh mục', 'Số tiền', 'Trạng thái'].map(h => (
                    <th key={h} className="text-left py-2 px-3 text-xs font-semibold text-slate-400 first:pl-0 last:pr-0">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {recentTx.map((tx, i) => (
                  <tr key={i} className="border-b border-slate-50 hover:bg-slate-50/50 transition-colors">
                    <td className="py-2.5 px-3 pl-0 text-xs text-slate-400 whitespace-nowrap">{tx.date}</td>
                    <td className="py-2.5 px-3 text-sm font-medium text-slate-900">{tx.desc}</td>
                    <td className="py-2.5 px-3">
                      <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">{tx.cat}</span>
                    </td>
                    <td className={`py-2.5 px-3 text-sm font-semibold font-mono whitespace-nowrap ${tx.amount > 0 ? 'text-emerald-600' : 'text-red-500'}`}>
                      {tx.amount > 0 ? '+' : ''}{fmt(tx.amount)}
                    </td>
                    <td className="py-2.5 px-3 pr-0">
                      <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700">{tx.status}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Action buttons */}
      <div className="flex gap-3 flex-wrap">
        <button onClick={() => router.push('/user/transactions')}
          className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-white text-sm font-semibold shadow-sm hover:shadow-md transition-all hover:opacity-90"
          style={{ background: 'linear-gradient(135deg, #10b981, #059669)' }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          Thêm giao dịch
        </button>
        <button onClick={() => router.push('/user/import-csv')}
          className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-slate-700 text-sm font-semibold bg-white border border-slate-200 shadow-sm hover:shadow-md transition-all hover:border-slate-300">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#64748b" strokeWidth="2" strokeLinecap="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          Import CSV
        </button>
        <button onClick={() => router.push('/user/reports')}
          className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-slate-700 text-sm font-semibold bg-white border border-slate-200 shadow-sm hover:shadow-md transition-all hover:border-slate-300">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#64748b" strokeWidth="2" strokeLinecap="round"><path d="M18 20V10"/><path d="M12 20V4"/><path d="M6 20v-6"/></svg>
          Xem báo cáo
        </button>
      </div>

      {/* Floating AI chat button */}
      <button onClick={() => router.push('/user/ai-chat')}
        className="fixed bottom-6 right-6 flex items-center gap-2.5 px-4 py-3 rounded-2xl text-white text-sm font-semibold shadow-xl hover:shadow-2xl transition-all hover:scale-105 z-50"
        style={{ background: 'linear-gradient(135deg, #8b5cf6, #7c3aed)' }}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>
        Chat với FinMate AI
      </button>
    </div>
  );
}
