"use client";

import { useEffect, useState } from 'react';
import {
  type AdminCategory, type TxType,
  adminCreateCategory, adminDeleteCategory, adminListCategories, adminUpdateCategory,
} from '@/lib/api';

interface CategoryModalProps {
  category?: AdminCategory;
  onClose: () => void;
  onSaved: () => void;
}

function CategoryModal({ category, onClose, onSaved }: CategoryModalProps) {
  const isEdit = !!category;
  const [form, setForm] = useState({
    name: category?.name ?? '',
    icon: category?.icon ?? '📦',
    color: category?.color ?? '#94a3b8',
    type: category?.type ?? ('chi' as TxType),
  });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSave = async () => {
    if (!form.name.trim()) { setError('Vui lòng nhập tên danh mục.'); return; }
    setSubmitting(true);
    setError('');
    try {
      if (isEdit) {
        await adminUpdateCategory(category.id, { name: form.name, icon: form.icon, color: form.color });
      } else {
        await adminCreateCategory(form);
      }
      onSaved();
      onClose();
    } catch {
      setError('Không thể lưu danh mục. Có thể tên này đã tồn tại cho loại đã chọn.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl w-full max-w-sm border border-slate-100 shadow-xl p-6">
        <h3 className="font-semibold text-lg text-slate-900 mb-4">{isEdit ? 'Sửa danh mục' : 'Thêm danh mục'}</h3>
        <div className="space-y-3">
          <div className="grid grid-cols-[1fr_auto] gap-3">
            <div>
              <label className="block text-xs font-mono uppercase tracking-wide text-slate-400 mb-1">Tên danh mục</label>
              <input type="text" value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                placeholder="VD: Ăn uống"
                className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm focus:outline-none focus:ring-1 focus:ring-emerald-500" />
            </div>
            <div>
              <label className="block text-xs font-mono uppercase tracking-wide text-slate-400 mb-1">Icon</label>
              <input type="text" value={form.icon} onChange={e => setForm(f => ({ ...f, icon: e.target.value }))}
                className="w-16 px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm text-center focus:outline-none focus:ring-1 focus:ring-emerald-500" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-mono uppercase tracking-wide text-slate-400 mb-1">Màu</label>
            <input type="color" value={form.color} onChange={e => setForm(f => ({ ...f, color: e.target.value }))}
              className="w-full h-10 rounded-lg border border-slate-200 bg-white cursor-pointer" />
          </div>
          {!isEdit && (
            <div>
              <label className="block text-xs font-mono uppercase tracking-wide text-slate-400 mb-1">Loại</label>
              <div className="flex rounded-xl overflow-hidden border border-slate-200">
                {(['chi', 'thu'] as const).map(t => (
                  <button key={t} onClick={() => setForm(f => ({ ...f, type: t }))}
                    className={`flex-1 py-2 text-sm font-semibold transition-fast ${form.type === t ? 'bg-emerald-600 text-white' : 'text-slate-500 hover:bg-slate-100'}`}>
                    {t === 'chi' ? 'Chi tiêu' : 'Thu nhập'}
                  </button>
                ))}
              </div>
            </div>
          )}
          {error && <p className="text-red-500 text-xs">{error}</p>}
        </div>
        <div className="flex gap-3 mt-5">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast">Hủy</button>
          <button onClick={handleSave} disabled={submitting}
            className="flex-1 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
            {submitting ? 'Đang lưu...' : isEdit ? 'Cập nhật' : 'Tạo danh mục'}
          </button>
        </div>
      </div>
    </div>
  );
}

function DeleteModal({ category, onClose, onConfirm }: { category: AdminCategory; onClose: () => void; onConfirm: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl w-full max-w-sm border border-slate-100 shadow-xl p-6 text-center">
        <div className="w-12 h-12 rounded-full bg-red-50 flex items-center justify-center mx-auto mb-4">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6" stroke="#ef4444" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
        </div>
        <h3 className="font-semibold text-lg text-slate-900 mb-2">Xóa danh mục?</h3>
        <p className="text-sm text-slate-500 mb-5">
          {category.tx_count > 0
            ? `${category.tx_count} giao dịch đang dùng danh mục này sẽ chuyển sang "Không có danh mục".`
            : 'Hành động này không thể hoàn tác.'}
        </p>
        <div className="flex gap-3">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast">Hủy</button>
          <button onClick={onConfirm} className="flex-1 py-2.5 rounded-xl bg-red-500 text-white text-sm font-semibold hover:bg-red-600 transition-fast">Xóa</button>
        </div>
      </div>
    </div>
  );
}

export default function Categories() {
  const [cats, setCats] = useState<AdminCategory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState<AdminCategory | null>(null);
  const [deleting, setDeleting] = useState<AdminCategory | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      setCats(await adminListCategories());
    } catch {
      setError('Không thể tải danh mục. Vui lòng kiểm tra kết nối tới máy chủ.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, []);

  const filtered = cats.filter(c => !typeFilter || c.type === typeFilter);

  const handleDelete = async () => {
    if (!deleting) return;
    try {
      await adminDeleteCategory(deleting.id);
      setCats(c => c.filter(cat => cat.id !== deleting.id));
    } catch {
      setError('Không thể xóa danh mục. Vui lòng thử lại.');
    } finally {
      setDeleting(null);
    }
  };

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">Danh mục mặc định</h2>
          <p className="text-sm text-slate-500 mt-0.5">Quản lý danh mục giao dịch toàn hệ thống</p>
        </div>
        <div className="flex gap-2 items-center">
          <div className="flex rounded-lg overflow-hidden border border-slate-200 bg-white">
            {[{ v: '', l: 'Tất cả' }, { v: 'chi', l: 'Chi tiêu' }, { v: 'thu', l: 'Thu nhập' }].map(t => (
              <button key={t.v} onClick={() => setTypeFilter(t.v)}
                className={`px-3 py-2 text-xs font-semibold transition-fast ${typeFilter === t.v ? 'bg-emerald-600 text-white' : 'text-slate-500 hover:bg-slate-50'}`}>
                {t.l}
              </button>
            ))}
          </div>
          <button onClick={() => setShowCreate(true)} className="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">
            + Thêm danh mục
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-2xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>
      )}

      {loading ? (
        <div className="py-16 text-center text-slate-400 text-sm">Đang tải danh mục...</div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {filtered.map(c => (
            <div key={c.id} className="bg-white rounded-2xl border border-slate-100 p-4 flex items-center gap-3 hover:bg-slate-50 transition-fast">
              <div className="w-10 h-10 rounded-lg bg-slate-100 flex items-center justify-center text-xl flex-shrink-0">
                {c.icon}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-slate-900 text-sm">{c.name}</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className={`text-xs px-1.5 py-0.5 rounded-full font-mono uppercase tracking-wide ${c.type === 'chi' ? 'bg-red-50 text-red-600' : 'bg-emerald-50 text-emerald-700'}`}>{c.type === 'chi' ? 'Chi' : 'Thu'}</span>
                  <span className="text-xs text-slate-400">{c.tx_count} giao dịch</span>
                </div>
              </div>
              <div className="flex gap-1.5">
                <button onClick={() => setEditing(c)} className="w-7 h-7 rounded-lg bg-slate-100 hover:bg-emerald-50 hover:text-emerald-600 flex items-center justify-center transition-fast text-slate-500">
                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                </button>
                <button onClick={() => setDeleting(c)} className="w-7 h-7 rounded-lg bg-slate-100 hover:bg-red-50 hover:text-red-600 flex items-center justify-center transition-fast text-slate-500">
                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/></svg>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showCreate && <CategoryModal onClose={() => setShowCreate(false)} onSaved={loadData} />}
      {editing && <CategoryModal category={editing} onClose={() => setEditing(null)} onSaved={loadData} />}
      {deleting && <DeleteModal category={deleting} onClose={() => setDeleting(null)} onConfirm={handleDelete} />}
    </div>
  );
}
