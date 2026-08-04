"use client";

import { useEffect, useState } from 'react';
import { type Budget, type Category, createBudget, listBudgets, listCategories } from '@/lib/api';

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';
const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(/,/g, ''));

function statusColor(pct: number) {
  if (pct >= 100) return { bar: 'bg-danger', badge: 'bg-danger/10 text-danger', label: 'Vượt ngân sách' };
  if (pct >= 90) return { bar: 'bg-warning', badge: 'bg-warning/10 text-warning', label: 'Gần vượt' };
  if (pct >= 70) return { bar: 'bg-warning', badge: 'bg-warning/10 text-warning', label: 'Chú ý' };
  return { bar: 'bg-success', badge: 'bg-success/10 text-success', label: 'Tốt' };
}

function CreateBudgetModal({
  categories, period, onClose, onSaved,
}: { categories: Category[]; period: string; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState({ categoryId: '', budget: '' });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const chiCategories = categories.filter(c => c.type === 'chi');

  const handleSave = async () => {
    const amount = parseAmount(form.budget);
    if (!form.categoryId || !amount) { setError('Vui lòng chọn danh mục và nhập ngân sách hợp lệ.'); return; }

    setSubmitting(true);
    try {
      await createBudget({ category_id: Number(form.categoryId), period, limit_amount: amount });
      onSaved();
      onClose();
    } catch {
      setError('Không thể tạo ngân sách. Có thể danh mục này đã có ngân sách trong tháng.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-graphite rounded-cards w-full max-w-sm border border-white/10 p-6">
        <h3 className="font-display text-lg text-cloud mb-4">Tạo ngân sách mới</h3>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Danh mục</label>
            <select value={form.categoryId} onChange={e => setForm(f => ({ ...f, categoryId: e.target.value }))}
              className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam">
              <option value="">Chọn danh mục</option>
              {chiCategories.map(c => <option key={c.id} value={c.id}>{c.icon} {c.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Ngân sách (VND)</label>
            <input type="text" value={form.budget} onChange={e => setForm(f => ({ ...f, budget: e.target.value }))}
              placeholder="VD: 2.000.000"
              className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam" />
          </div>
          {error && <p className="text-danger text-xs">{error}</p>}
        </div>
        <div className="flex gap-3 mt-5">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
          <button onClick={handleSave} disabled={submitting}
            className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast disabled:opacity-60">
            {submitting ? 'Đang tạo...' : 'Tạo ngân sách'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Budget() {
  const [month, setMonth] = useState('2025-08');
  const [budgets, setBudgets] = useState<Budget[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showCreate, setShowCreate] = useState(false);

  const categoryIcon = (categoryId: number) => categories.find(c => c.id === categoryId)?.icon ?? '📦';

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [budgetList, catList] = await Promise.all([listBudgets(month), listCategories()]);
      setBudgets(budgetList);
      setCategories(catList);
    } catch {
      setError('Không thể tải ngân sách. Vui lòng kiểm tra kết nối tới máy chủ.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, [month]);

  const totalBudget = budgets.reduce((s, b) => s + b.limit_amount, 0);
  const totalSpent = budgets.reduce((s, b) => s + b.spent, 0);
  const totalPct = totalBudget ? Math.round((totalSpent / totalBudget) * 100) : 0;
  const nearLimit = budgets.filter(b => b.limit_amount && Math.round((b.spent / b.limit_amount) * 100) >= 90);

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-display text-cloud">Quản lý ngân sách</h2>
          <p className="text-sm text-fog mt-0.5">Theo dõi và kiểm soát chi tiêu theo danh mục</p>
        </div>
        <div className="flex gap-2.5 items-center">
          <input type="month" value={month} onChange={e => setMonth(e.target.value)}
            className="px-3 py-2 rounded-inputs border border-white/15 bg-graphite text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam" />
          <button onClick={() => setShowCreate(true)}
            className="flex items-center gap-2 px-4 py-2 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="black" strokeWidth="2.5" strokeLinecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            Tạo ngân sách
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-cards bg-danger/10 border border-danger/20 text-danger text-sm">{error}</div>
      )}

      {loading ? (
        <div className="py-20 text-center text-fog text-sm">Đang tải ngân sách...</div>
      ) : budgets.length === 0 ? (
        <div className="py-20 text-center bg-graphite rounded-cards border border-white/10">
          <p className="text-cloud font-medium">Chưa có ngân sách nào cho tháng {month}</p>
          <p className="text-fog text-sm mt-1">Bấm &quot;Tạo ngân sách&quot; để bắt đầu</p>
        </div>
      ) : (
        <>
          {/* Overview */}
          <div className="bg-graphite rounded-cards border border-white/10 p-5">
            <div className="flex items-start justify-between mb-3">
              <div>
                <p className="text-sm text-ash">Tổng ngân sách tháng {month.split('-')[1]}</p>
                <p className="text-2xl font-display text-cloud mt-0.5">{fmt(totalSpent)} <span className="text-lg text-fog font-sans font-normal">/ {fmt(totalBudget)}</span></p>
              </div>
              <span className={`text-sm font-bold font-mono px-3 py-1 rounded-pillbuttons ${statusColor(totalPct).badge}`}>{totalPct}% đã dùng</span>
            </div>
            <div className="w-full bg-steel rounded-pillbuttons h-3 overflow-hidden">
              <div className={`h-3 rounded-pillbuttons transition-fast ${statusColor(totalPct).bar}`} style={{ width: `${Math.min(totalPct, 100)}%` }} />
            </div>
            <div className="flex justify-between text-xs text-fog mt-2">
              <span>Đã chi: {fmt(totalSpent)}</span>
              <span>Còn lại: {fmt(totalBudget - totalSpent)}</span>
            </div>
          </div>

          {/* Warning */}
          {nearLimit.length > 0 && (
            <div className="flex items-start gap-3 p-4 rounded-cards bg-graphite border border-warning/30">
              <span className="text-warning text-lg flex-shrink-0">⚠️</span>
              <div>
                <p className="text-sm font-semibold text-cloud">Cảnh báo ngân sách</p>
                <p className="text-xs text-ash mt-0.5">
                  {nearLimit.map((b, i) => (
                    <span key={b.id}>
                      {i > 0 && '. '}
                      <strong className="text-cloud">{b.category_name}</strong> đã dùng {Math.round((b.spent / b.limit_amount) * 100)}%
                    </span>
                  ))}.
                </p>
              </div>
            </div>
          )}

          {/* Budget cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {budgets.map(b => {
              const pct = b.limit_amount ? Math.round((b.spent / b.limit_amount) * 100) : 0;
              const st = statusColor(pct);
              return (
                <div key={b.id} className="bg-graphite rounded-cards border border-white/10 p-5 hover:border-white/20 transition-fast">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2.5">
                      <span className="text-xl">{categoryIcon(b.category_id)}</span>
                      <span className="font-semibold text-cloud text-sm">{b.category_name}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-semibold ${st.badge}`}>{st.label}</span>
                    </div>
                  </div>

                  <div className="w-full bg-steel rounded-pillbuttons h-2.5 overflow-hidden mb-2">
                    <div className={`h-2.5 rounded-pillbuttons transition-fast ${st.bar}`} style={{ width: `${Math.min(pct, 100)}%` }} />
                  </div>

                  <div className="flex justify-between text-xs mt-2">
                    <div>
                      <p className="text-fog">Đã chi</p>
                      <p className="font-bold text-cloud mt-0.5 font-mono">{fmt(b.spent)}</p>
                    </div>
                    <div className="text-center">
                      <p className="text-fog">Tổng</p>
                      <p className="font-semibold text-ash mt-0.5">{pct}%</p>
                    </div>
                    <div className="text-right">
                      <p className="text-fog">Còn lại</p>
                      <p className={`font-bold mt-0.5 font-mono ${b.limit_amount - b.spent < 0 ? 'text-danger' : 'text-success'}`}>{fmt(Math.abs(b.limit_amount - b.spent))}</p>
                    </div>
                  </div>

                  {pct >= 100 && (
                    <div className="mt-3 p-2 rounded-inputs bg-danger/10 border border-danger/30">
                      <p className="text-xs text-danger">⚠️ Đã vượt {fmt(b.spent - b.limit_amount)}</p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </>
      )}

      {showCreate && (
        <CreateBudgetModal categories={categories} period={month} onClose={() => setShowCreate(false)} onSaved={loadData} />
      )}
    </div>
  );
}
