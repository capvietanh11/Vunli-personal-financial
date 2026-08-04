"use client";

import { useState } from 'react';

const demoSets = [
  { id: 1, name: 'Demo User cơ bản', desc: '3 tháng giao dịch, ngân sách đơn giản', txCount: 87, users: 1, size: '12KB' },
  { id: 2, name: 'Demo Full-featured', desc: '6 tháng, đầy đủ mục tiêu + OCR + AI logs', txCount: 342, users: 3, size: '48KB' },
  { id: 3, name: 'Demo Stress test', desc: 'Dữ liệu lớn để kiểm thử hiệu năng', txCount: 2100, users: 10, size: '310KB' },
];

export default function DemoData() {
  const [loading, setLoading] = useState<number | null>(null);
  const [done, setDone] = useState<Set<number>>(new Set());
  const [confirmReset, setConfirmReset] = useState(false);

  const loadDemo = (id: number) => {
    setLoading(id);
    setTimeout(() => {
      setLoading(null);
      setDone(prev => new Set(prev).add(id));
    }, 1800);
  };

  return (
    <div className="p-6 space-y-5">
      <div>
        <h2 className="text-xl font-display text-cloud">Dữ liệu demo</h2>
        <p className="text-sm text-ash mt-0.5">Quản lý và nạp bộ dữ liệu mẫu cho môi trường thử nghiệm</p>
      </div>

      <div className="bg-warning/10 border border-warning/25 rounded-inputs p-4 flex items-start gap-2">
        <span className="text-warning flex-shrink-0">⚠️</span>
        <p className="text-sm text-ash">
          <strong className="text-cloud">Chỉ dùng trong môi trường demo.</strong> Nạp dữ liệu sẽ ghi đè lên các tài khoản demo hiện có. Không ảnh hưởng đến tài khoản người dùng thực.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {demoSets.map(ds => (
          <div key={ds.id} className={`bg-graphite rounded-cards border p-5 transition-fast ${done.has(ds.id) ? 'border-success/30' : 'border-white/10'}`}>
            <div className="flex items-start justify-between mb-3">
              <div>
                <h3 className="font-display text-cloud text-base">{ds.name}</h3>
                <p className="text-xs text-ash mt-0.5">{ds.desc}</p>
              </div>
              {done.has(ds.id) && (
                <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-success/15 text-success font-mono uppercase tracking-wide flex-shrink-0">✓ Đã nạp</span>
              )}
            </div>
            <div className="flex gap-3 text-xs text-ash mb-4">
              <span>💳 {ds.txCount.toLocaleString()} giao dịch</span>
              <span>👤 {ds.users} user</span>
              <span>📦 {ds.size}</span>
            </div>
            <button
              onClick={() => loadDemo(ds.id)}
              disabled={loading !== null}
              className={`w-full py-2 rounded-buttons text-sm font-semibold transition-fast disabled:opacity-50 ${done.has(ds.id) ? 'border border-success/30 text-success hover:bg-success/10' : 'bg-pure text-void hover:opacity-90'}`}>
              {loading === ds.id ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="animate-spin w-3.5 h-3.5" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" className="opacity-25"/><path d="M4 12a8 8 0 018-8V0C5.4 0 0 5.4 0 12h4z" fill="currentColor" className="opacity-75"/></svg>
                  Đang nạp...
                </span>
              ) : done.has(ds.id) ? 'Nạp lại' : 'Nạp dữ liệu'}
            </button>
          </div>
        ))}
      </div>

      <div className="bg-graphite rounded-cards border border-white/10 p-5">
        <h3 className="font-display text-cloud text-base mb-3">Thao tác khác</h3>
        <div className="flex gap-3 flex-wrap">
          <button className="flex items-center gap-2 px-4 py-2 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-white/5 transition-fast">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            Xuất dữ liệu demo
          </button>
          <button onClick={() => setConfirmReset(true)} className="flex items-center gap-2 px-4 py-2 rounded-buttons border border-orchid-bloom/30 text-sm font-semibold text-orchid-bloom hover:bg-orchid-bloom/10 transition-fast">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/></svg>
            Xóa toàn bộ dữ liệu demo
          </button>
        </div>
      </div>

      {confirmReset && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="bg-graphite rounded-cards w-full max-w-sm border border-white/10 p-6 text-center">
            <div className="w-12 h-12 rounded-full bg-orchid-bloom/15 flex items-center justify-center mx-auto mb-4 text-2xl">🗑️</div>
            <h3 className="font-display text-lg text-cloud mb-2">Xóa toàn bộ dữ liệu demo?</h3>
            <p className="text-sm text-ash mb-5">Hành động này không thể hoàn tác. Tất cả dữ liệu mẫu sẽ bị xóa vĩnh viễn.</p>
            <div className="flex gap-3">
              <button onClick={() => setConfirmReset(false)} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-white/5 transition-fast">Hủy</button>
              <button onClick={() => { setDone(new Set()); setConfirmReset(false); }} className="flex-1 py-2.5 rounded-buttons bg-orchid-bloom text-void text-sm font-semibold hover:opacity-90 transition-fast">Xóa</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
