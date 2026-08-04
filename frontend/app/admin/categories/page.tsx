"use client";

import { useState } from 'react';

const defaultCats = [
  { id: 1, name: 'Ăn uống', icon: '🍜', color: '#f59e0b', type: 'chi', count: 247 },
  { id: 2, name: 'Di chuyển', icon: '🚗', color: '#3b82f6', type: 'chi', count: 183 },
  { id: 3, name: 'Mua sắm', icon: '🛍️', color: '#8b5cf6', type: 'chi', count: 156 },
  { id: 4, name: 'Hóa đơn', icon: '💡', color: '#06b6d4', type: 'chi', count: 98 },
  { id: 5, name: 'Giải trí', icon: '🎮', color: '#f43f5e', type: 'chi', count: 74 },
  { id: 6, name: 'Sức khỏe', icon: '🏥', color: '#10b981', type: 'chi', count: 45 },
  { id: 7, name: 'Lương', icon: '💰', color: '#10b981', type: 'thu', count: 89 },
  { id: 8, name: 'Thưởng', icon: '🎁', color: '#f59e0b', type: 'thu', count: 34 },
  { id: 9, name: 'Khác', icon: '📦', color: '#94a3b8', type: 'chi', count: 62 },
];

export default function Categories() {
  const [cats] = useState(defaultCats);
  const [typeFilter, setTypeFilter] = useState('');

  const filtered = cats.filter(c => !typeFilter || c.type === typeFilter);

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-display text-cloud">Danh mục mặc định</h2>
          <p className="text-sm text-ash mt-0.5">Quản lý danh mục giao dịch toàn hệ thống</p>
        </div>
        <div className="flex gap-2 items-center">
          <div className="flex rounded-inputs overflow-hidden border border-white/15 bg-obsidian">
            {[{ v: '', l: 'Tất cả' }, { v: 'chi', l: 'Chi tiêu' }, { v: 'thu', l: 'Thu nhập' }].map(t => (
              <button key={t.v} onClick={() => setTypeFilter(t.v)}
                className={`px-3 py-2 text-xs font-semibold transition-fast ${typeFilter === t.v ? 'bg-iris-gleam text-void' : 'text-ash hover:bg-white/5'}`}>
                {t.l}
              </button>
            ))}
          </div>
          <button className="flex items-center gap-2 px-4 py-2 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
            + Thêm danh mục
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {filtered.map(c => (
          <div key={c.id} className="bg-graphite rounded-cards border border-white/10 p-4 flex items-center gap-3 hover:bg-steel transition-fast">
            <div className="w-10 h-10 rounded-inputs bg-steel flex items-center justify-center text-xl flex-shrink-0">
              {c.icon}
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-semibold text-cloud text-sm">{c.name}</p>
              <div className="flex items-center gap-2 mt-0.5">
                <span className={`text-xs px-1.5 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${c.type === 'chi' ? 'bg-orchid-bloom/15 text-orchid-bloom' : 'bg-success/15 text-success'}`}>{c.type === 'chi' ? 'Chi' : 'Thu'}</span>
                <span className="text-xs text-fog">{c.count} giao dịch</span>
              </div>
            </div>
            <div className="flex gap-1.5">
              <button className="w-7 h-7 rounded-inputs bg-steel hover:bg-iris-gleam/20 hover:text-iris-gleam flex items-center justify-center transition-fast text-ash">
                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              </button>
              <button className="w-7 h-7 rounded-inputs bg-steel hover:bg-orchid-bloom/20 hover:text-orchid-bloom flex items-center justify-center transition-fast text-ash">
                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/></svg>
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
