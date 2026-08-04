"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-graphite rounded-cards w-full max-w-sm border border-white/10 p-6">
        <h3 className="font-display text-cloud text-lg mb-4">Tạo mục tiêu mới</h3>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Tên mục tiêu</label>
            <input type="text" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="VD: Mua laptop, Du lịch..."
              className="w-full px-3 py-2.5 rounded-inputs border border-white/10 bg-obsidian text-cloud placeholder:text-fog text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50" />
          </div>
          <div>
            <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Số tiền mục tiêu (VND)</label>
            <input type="text" value={form.target} onChange={e => setForm(f => ({ ...f, target: e.target.value }))} placeholder="VD: 20.000.000"
              className="w-full px-3 py-2.5 rounded-inputs border border-white/10 bg-obsidian text-cloud placeholder:text-fog text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50" />
          </div>
          <div>
            <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Hạn hoàn thành</label>
            <input type="date" value={form.deadline} onChange={e => setForm(f => ({ ...f, deadline: e.target.value }))}
              className="w-full px-3 py-2.5 rounded-inputs border border-white/10 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50" />
          </div>
          {error && <p className="text-danger text-xs">{error}</p>}
        </div>
        <div className="flex gap-3 mt-5">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
          <button onClick={handleSave} disabled={submitting}
            className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast disabled:opacity-60">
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
    <div className="p-6 space-y-5 bg-obsidian min-h-full">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-display text-cloud">Mục tiêu tiết kiệm</h2>
            <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-iris-gleam/15 text-iris-gleam font-mono uppercase tracking-wide">Nâng cao</span>
          </div>
          <p className="text-sm text-ash">Theo dõi tiến độ các mục tiêu tài chính</p>
        </div>
        <button onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 px-4 py-2 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="black" strokeWidth="2.5" strokeLinecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          Tạo mục tiêu
        </button>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-cards bg-danger/10 border border-danger/20 text-danger text-sm">{error}</div>
      )}

      {/* AI recommendation */}
      <div className="bg-graphite border border-iris-gleam/20 rounded-cards p-5">
        <div className="flex items-start gap-3">
          <span className="text-xl flex-shrink-0">🤖</span>
          <div>
            <p className="text-sm font-semibold text-cloud mb-1">FinMate AI gợi ý</p>
            <p className="text-sm text-ash leading-relaxed">
              Hỏi FinMate AI để nhận đề xuất tiết kiệm cụ thể dựa trên chi tiêu thực tế của bạn.
            </p>
            <button onClick={() => router.push('/user/ai-chat')} className="mt-2 text-xs font-mono uppercase tracking-wide text-iris-gleam border border-iris-gleam/30 bg-obsidian rounded-buttons px-3 py-1 hover:bg-iris-gleam/10 transition-fast">
              Hỏi FinMate AI thêm
            </button>
          </div>
        </div>
      </div>

      {/* Goal cards */}
      {loading ? (
        <div className="py-20 text-center text-fog text-sm">Đang tải mục tiêu...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {goals.map(g => {
            const pct = g.target_amount ? Math.round((g.saved_amount / g.target_amount) * 100) : 0;
            const remaining = g.target_amount - g.saved_amount;
            return (
              <div key={g.id} className="bg-graphite rounded-cards border border-white/10 p-5 hover:border-white/20 transition-fast">
                <div className="flex items-start justify-between mb-4">
                  <div>
                    <span className="text-3xl block mb-2">{g.icon}</span>
                    <h3 className="font-display text-cloud">{g.name}</h3>
                    <p className="text-xs text-fog mt-0.5">Hạn: {g.deadline ? formatDate(g.deadline) : 'Không có hạn'}</p>
                  </div>
                  <span className="text-xs font-mono px-2 py-1 rounded-pillbuttons bg-success/15 text-success">{pct}%</span>
                </div>

                <div className="w-full bg-steel rounded-full h-3 overflow-hidden mb-3">
                  <div className="h-3 rounded-full transition-all" style={{ width: `${pct}%`, background: pct >= 100 ? 'var(--color-success)' : pct >= 60 ? '#847dff' : 'var(--color-warning)' }} />
                </div>

                <div className="flex justify-between text-sm mb-1">
                  <span className="font-bold text-cloud font-mono">{fmt(g.saved_amount)}</span>
                  <span className="text-fog font-mono">{fmt(g.target_amount)}</span>
                </div>

                {remaining > 0 && (
                  <p className="text-xs text-fog">Còn thiếu: <span className="font-semibold text-danger">{fmt(remaining)}</span></p>
                )}

                <div className="mt-4 p-3 rounded-navitems bg-obsidian border border-white/10">
                  <p className="text-xs text-ash">
                    💡 Cần tiết kiệm <strong className="text-cloud">{fmt(Math.max(Math.ceil(remaining / 5), 0))}/tháng</strong> để đạt mục tiêu
                  </p>
                </div>
              </div>
            );
          })}

          {/* Add new card */}
          <button onClick={() => setShowCreate(true)}
            className="bg-graphite rounded-cards border-2 border-dashed border-white/15 p-5 flex flex-col items-center justify-center gap-3 text-fog hover:border-iris-gleam/40 hover:text-iris-gleam transition-fast min-h-48">
            <div className="w-12 h-12 rounded-full border-2 border-current flex items-center justify-center text-2xl">+</div>
            <p className="text-sm font-medium">Thêm mục tiêu mới</p>
          </button>
        </div>
      )}

      {showCreate && <CreateGoalModal onClose={() => setShowCreate(false)} onSaved={loadData} />}
    </div>
  );
}
