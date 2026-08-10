"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Bot, Lightbulb } from 'lucide-react';
import { type Goal, createGoal, listGoals } from '@/lib/api';

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';
const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(/,/g, ''));
const formatDate = (iso: string) => {
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
};

function CreateGoalModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState({ name: '', target: '', deadline: '' });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSave = async () => {
    const target = parseAmount(form.target);
    if (!form.name.trim() || !target) { setError('Vui lòng nhập tên và số tiền mục tiêu hợp lệ.'); return; }

    setSubmitting(true);
    try {
      await createGoal({ name: form.name, target_amount: target, deadline: form.deadline || null });
      onSaved();
      onClose();
    } catch {
      setError('Không thể tạo mục tiêu. Vui lòng thử lại.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl w-full max-w-sm border border-slate-100 shadow-xl p-6">
        <h3 className="font-semibold text-slate-900 text-lg mb-4">Tạo mục tiêu mới</h3>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">Tên mục tiêu</label>
            <input type="text" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="VD: Mua laptop, Du lịch..."
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">Số tiền mục tiêu (VND)</label>
            <input type="text" value={form.target} onChange={e => setForm(f => ({ ...f, target: e.target.value }))} placeholder="VD: 20.000.000"
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">Hạn hoàn thành</label>
            <input type="date" value={form.deadline} onChange={e => setForm(f => ({ ...f, deadline: e.target.value }))}
              className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          </div>
          {error && <p className="text-red-500 text-xs">{error}</p>}
        </div>
        <div className="flex gap-3 mt-5">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast">Hủy</button>
          <button onClick={handleSave} disabled={submitting}
            className="flex-1 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
            {submitting ? 'Đang tạo...' : 'Tạo mục tiêu'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Goals() {
  const router = useRouter();
  const [goals, setGoals] = useState<Goal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showCreate, setShowCreate] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      setGoals(await listGoals());
    } catch {
      setError('Không thể tải mục tiêu. Vui lòng kiểm tra kết nối tới máy chủ.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, []);

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-semibold text-slate-900">Mục tiêu tiết kiệm</h2>
            <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-semibold uppercase tracking-wide">Nâng cao</span>
          </div>
          <p className="text-sm text-slate-500">Theo dõi tiến độ các mục tiêu tài chính</p>
        </div>
        <button onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          Tạo mục tiêu
        </button>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>
      )}

      {/* AI recommendation */}
      <div className="bg-white border border-emerald-100 rounded-2xl shadow-sm p-5">
        <div className="flex items-start gap-3">
          <Bot className="w-5 h-5 text-emerald-600 flex-shrink-0" />
          <div>
            <p className="text-sm font-semibold text-slate-900 mb-1">FinMate AI gợi ý</p>
            <p className="text-sm text-slate-500 leading-relaxed">
              Hỏi FinMate AI để nhận đề xuất tiết kiệm cụ thể dựa trên chi tiêu thực tế của bạn.
            </p>
            <button onClick={() => router.push('/user/ai-chat')} className="mt-2 text-xs font-semibold uppercase tracking-wide text-emerald-700 border border-emerald-200 bg-emerald-50 rounded-xl px-3 py-1 hover:bg-emerald-100 transition-fast">
              Hỏi FinMate AI thêm
            </button>
          </div>
        </div>
      </div>

      {/* Goal cards */}
      {loading ? (
        <div className="py-20 text-center text-slate-400 text-sm">Đang tải mục tiêu...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {goals.map(g => {
            const pct = g.target_amount ? Math.round((g.saved_amount / g.target_amount) * 100) : 0;
            const remaining = g.target_amount - g.saved_amount;
            return (
              <div key={g.id} className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 hover:border-emerald-200 transition-fast">
                <div className="flex items-start justify-between mb-4">
                  <div>
                    <span className="text-3xl block mb-2">{g.icon}</span>
                    <h3 className="font-semibold text-slate-900">{g.name}</h3>
                    <p className="text-xs text-slate-400 mt-0.5">Hạn: {g.deadline ? formatDate(g.deadline) : 'Không có hạn'}</p>
                  </div>
                  <span className="text-xs font-semibold px-2 py-1 rounded-full bg-emerald-50 text-emerald-700">{pct}%</span>
                </div>

                <div className="w-full bg-slate-100 rounded-full h-3 overflow-hidden mb-3">
                  <div className="h-3 rounded-full transition-all" style={{ width: `${pct}%`, background: pct >= 100 ? 'var(--color-success)' : pct >= 60 ? 'var(--color-primary-dark)' : 'var(--color-warning)' }} />
                </div>

                <div className="flex justify-between text-sm mb-1">
                  <span className="font-bold text-slate-900 font-mono">{fmt(g.saved_amount)}</span>
                  <span className="text-slate-400 font-mono">{fmt(g.target_amount)}</span>
                </div>

                {remaining > 0 && (
                  <p className="text-xs text-slate-400">Còn thiếu: <span className="font-semibold text-red-500">{fmt(remaining)}</span></p>
                )}

                <div className="mt-4 p-3 rounded-lg bg-slate-50 border border-slate-100 flex items-start gap-1.5">
                  <Lightbulb className="w-3.5 h-3.5 text-slate-400 flex-shrink-0 mt-0.5" />
                  <p className="text-xs text-slate-500">
                    Cần tiết kiệm <strong className="text-slate-900">{fmt(Math.max(Math.ceil(remaining / 5), 0))}/tháng</strong> để đạt mục tiêu
                  </p>
                </div>
              </div>
            );
          })}

          {/* Add new card */}
          <button onClick={() => setShowCreate(true)}
            className="bg-white rounded-2xl border-2 border-dashed border-slate-200 p-5 flex flex-col items-center justify-center gap-3 text-slate-400 hover:border-emerald-300 hover:text-emerald-600 transition-fast min-h-48">
            <div className="w-12 h-12 rounded-full border-2 border-current flex items-center justify-center text-2xl">+</div>
            <p className="text-sm font-medium">Thêm mục tiêu mới</p>
          </button>
        </div>
      )}

      {showCreate && <CreateGoalModal onClose={() => setShowCreate(false)} onSaved={loadData} />}
    </div>
  );
}
