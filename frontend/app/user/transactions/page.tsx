"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  type Category, type Transaction, type TxType,
  createTransaction, deleteTransaction, listCategories, listTransactions, updateTransaction,
} from '@/lib/api';

const fmt = (n: number) => (n < 0 ? '-' : '+') + Math.abs(n).toLocaleString('vi-VN') + 'đ';
const formatDate = (iso: string) => {
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
};
const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(/,/g, ''));
const STATUS_LABEL: Record<string, string> = { hoan_thanh: 'hoàn thành', cho_xu_ly: 'chờ xử lý' };

interface TxModalProps {
  categories: Category[];
  transaction?: Transaction;
  onClose: () => void;
  onSaved: () => void;
}

function TxModal({ categories, transaction, onClose, onSaved }: TxModalProps) {
  const isEdit = !!transaction;
  const [type, setType] = useState<TxType>(transaction?.type ?? 'chi');
  const [form, setForm] = useState({
    amount: transaction ? Math.abs(transaction.amount).toLocaleString('vi-VN') : '',
    desc: transaction?.description ?? '',
    date: transaction?.tx_date ?? '2025-08-01',
    categoryId: transaction?.category_id ? String(transaction.category_id) : '',
    method: transaction?.payment_method ?? '',
    note: transaction?.note ?? '',
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const filteredCategories = categories.filter(c => c.type === type);
  const methods = ['Tiền mặt', 'Thẻ ATM', 'Thẻ tín dụng', 'Chuyển khoản', 'Ví điện tử'];

  const validate = () => {
    const e: Record<string, string> = {};
    if (!form.amount || isNaN(parseAmount(form.amount))) e.amount = 'Số tiền không hợp lệ.';
    if (!form.desc.trim()) e.desc = 'Vui lòng nhập nội dung.';
    if (!form.categoryId) e.categoryId = 'Vui lòng chọn danh mục.';
    return e;
  };

  const handleSave = async () => {
    const e = validate();
    setErrors(e);
    if (Object.keys(e).length > 0) return;

    setSubmitting(true);
    try {
      const rawAmount = Math.abs(parseAmount(form.amount));
      const payload = {
        tx_date: form.date,
        description: form.desc,
        type,
        category_id: Number(form.categoryId),
        amount: type === 'chi' ? -rawAmount : rawAmount,
        payment_method: form.method || null,
        note: form.note || null,
      };
      if (isEdit) {
        await updateTransaction(transaction.id, payload);
      } else {
        await createTransaction(payload);
      }
      setSaved(true);
      setTimeout(() => { onSaved(); onClose(); }, 1000);
    } catch {
      setErrors({ desc: isEdit ? 'Không thể cập nhật giao dịch. Vui lòng thử lại.' : 'Không thể lưu giao dịch. Vui lòng thử lại.' });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-graphite rounded-cards w-full max-w-lg border border-white/10">
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10">
          <h3 className="font-display text-lg text-cloud">{isEdit ? 'Sửa giao dịch' : 'Thêm giao dịch'}</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-buttons bg-steel flex items-center justify-center hover:bg-white/10 transition-fast text-ash text-lg">×</button>
        </div>

        {saved ? (
          <div className="p-8 text-center">
            <div className="w-14 h-14 rounded-full bg-success/10 flex items-center justify-center mx-auto mb-3">
              <svg width="28" height="28" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="#7fd99a" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
            </div>
            <p className="font-semibold text-cloud">{isEdit ? 'Đã cập nhật giao dịch!' : 'Đã lưu giao dịch!'}</p>
          </div>
        ) : (
          <div className="p-6 space-y-4">
            {/* Type toggle */}
            <div className="flex rounded-buttons overflow-hidden border border-white/15">
              {(['chi', 'thu'] as const).map(t => (
                <button key={t} onClick={() => { setType(t); setForm(f => ({ ...f, categoryId: '' })); }}
                  className={`flex-1 py-2.5 text-sm font-semibold transition-fast ${type === t ? (t === 'chi' ? 'bg-danger/80 text-void' : 'bg-success/80 text-void') : 'text-ash hover:bg-steel'}`}>
                  {t === 'chi' ? '💸 Chi tiêu' : '💰 Thu nhập'}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Số tiền <span className="text-danger">*</span></label>
                <input type="text" value={form.amount} onChange={e => setForm(f => ({ ...f, amount: e.target.value }))}
                  placeholder="VD: 150.000"
                  className={`w-full px-3 py-2.5 rounded-inputs border bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam ${errors.amount ? 'border-danger' : 'border-white/15'}`} />
                {errors.amount && <p className="text-danger text-xs mt-1">{errors.amount}</p>}
              </div>
              <div className="col-span-2">
                <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Nội dung <span className="text-danger">*</span></label>
                <input type="text" value={form.desc} onChange={e => setForm(f => ({ ...f, desc: e.target.value }))}
                  placeholder="VD: Bún bò Huế, lương tháng..."
                  className={`w-full px-3 py-2.5 rounded-inputs border bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam ${errors.desc ? 'border-danger' : 'border-white/15'}`} />
                {errors.desc && <p className="text-danger text-xs mt-1">{errors.desc}</p>}
              </div>
              <div>
                <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Ngày giao dịch</label>
                <input type="date" value={form.date} onChange={e => setForm(f => ({ ...f, date: e.target.value }))}
                  className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam" />
              </div>
              <div>
                <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Danh mục <span className="text-danger">*</span></label>
                <select value={form.categoryId} onChange={e => setForm(f => ({ ...f, categoryId: e.target.value }))}
                  className={`w-full px-3 py-2.5 rounded-inputs border bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam ${errors.categoryId ? 'border-danger' : 'border-white/15'}`}>
                  <option value="">Chọn danh mục</option>
                  {filteredCategories.map(c => <option key={c.id} value={c.id}>{c.icon} {c.name}</option>)}
                </select>
                {errors.categoryId && <p className="text-danger text-xs mt-1">{errors.categoryId}</p>}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Phương thức thanh toán</label>
                <select value={form.method} onChange={e => setForm(f => ({ ...f, method: e.target.value }))}
                  className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam">
                  <option value="">Chọn phương thức</option>
                  {methods.map(m => <option key={m}>{m}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-mono uppercase tracking-wide text-fog mb-1">Ghi chú</label>
                <input type="text" value={form.note} onChange={e => setForm(f => ({ ...f, note: e.target.value }))}
                  placeholder="Ghi chú thêm..."
                  className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam" />
              </div>
            </div>
          </div>
        )}

        {!saved && (
          <div className="flex gap-3 px-6 pb-5">
            <button onClick={onClose} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
            <button onClick={handleSave} disabled={submitting}
              className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold transition-fast hover:opacity-90 disabled:opacity-60">
              {submitting ? 'Đang lưu...' : isEdit ? 'Cập nhật giao dịch' : 'Lưu giao dịch'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function DeleteModal({ onClose, onConfirm }: { onClose: () => void; onConfirm: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-graphite rounded-cards w-full max-w-sm border border-white/10 p-6 text-center">
        <div className="w-12 h-12 rounded-full bg-danger/10 flex items-center justify-center mx-auto mb-4">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6" stroke="#e08a8a" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
        </div>
        <h3 className="font-display text-lg text-cloud mb-2">Xóa giao dịch?</h3>
        <p className="text-sm text-ash mb-5">Hành động này không thể hoàn tác. Giao dịch sẽ bị xóa vĩnh viễn.</p>
        <div className="flex gap-3">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
          <button onClick={onConfirm} className="flex-1 py-2.5 rounded-buttons bg-danger/80 text-void text-sm font-semibold hover:bg-danger transition-fast">Xóa</button>
        </div>
      </div>
    </div>
  );
}

export default function Transactions() {
  const router = useRouter();
  const [txList, setTxList] = useState<Transaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [catFilter, setCatFilter] = useState('');
  const [page, setPage] = useState(1);
  const [showAdd, setShowAdd] = useState(false);
  const [editingTx, setEditingTx] = useState<Transaction | null>(null);
  const [deleteId, setDeleteId] = useState<number | null>(null);

  const categoriesById = Object.fromEntries(categories.map(c => [c.id, c]));

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [tx, cats] = await Promise.all([
        listTransactions({ per_page: 500 }),
        listCategories(),
      ]);
      setTxList(tx);
      setCategories(cats);
    } catch {
      setError('Không thể tải giao dịch. Vui lòng kiểm tra kết nối tới máy chủ.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, []);

  const filtered = txList.filter(tx => {
    const catName = tx.category_id ? categoriesById[tx.category_id]?.name : 'Khác';
    return (!search || tx.description.toLowerCase().includes(search.toLowerCase())) &&
      (!typeFilter || tx.type === typeFilter) &&
      (!catFilter || catName === catFilter);
  });

  const perPage = 7;
  const totalPages = Math.ceil(filtered.length / perPage) || 1;
  const paged = filtered.slice((page - 1) * perPage, page * perPage);
  const categoryNames = Array.from(new Set(categories.map(c => c.name)));

  const handleDelete = async () => {
    if (deleteId === null) return;
    try {
      await deleteTransaction(deleteId);
      setTxList(t => t.filter(tx => tx.id !== deleteId));
    } catch {
      setError('Không thể xóa giao dịch. Vui lòng thử lại.');
    } finally {
      setDeleteId(null);
    }
  };

  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-display text-cloud">Giao dịch</h2>
          <p className="text-sm text-fog mt-0.5">{filtered.length} giao dịch</p>
        </div>
        <div className="flex gap-2.5">
          <button onClick={() => setShowAdd(true)}
            className="flex items-center gap-2 px-4 py-2 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="black" strokeWidth="2.5" strokeLinecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            Thêm giao dịch
          </button>
          <button onClick={() => router.push('/user/import-csv')} className="flex items-center gap-2 px-4 py-2 rounded-buttons text-ash text-sm font-semibold bg-transparent border border-white/15 hover:border-white/30 hover:text-cloud transition-fast">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            Import CSV
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-cards bg-danger/10 border border-danger/20 text-danger text-sm">{error}</div>
      )}

      {/* Filters */}
      <div className="flex gap-3 flex-wrap">
        <input type="text" placeholder="Tìm kiếm giao dịch..." value={search} onChange={e => { setSearch(e.target.value); setPage(1); }}
          className="flex-1 min-w-48 px-4 py-2 rounded-inputs border border-white/15 bg-graphite text-cloud text-sm focus:outline-none focus:ring-1 focus:ring-iris-gleam" />
        <select value={typeFilter} onChange={e => { setTypeFilter(e.target.value); setPage(1); }}
          className="px-3 py-2 rounded-inputs border border-white/15 bg-graphite text-sm text-ash focus:outline-none focus:ring-1 focus:ring-iris-gleam">
          <option value="">Tất cả loại</option>
          <option value="thu">Thu nhập</option>
          <option value="chi">Chi tiêu</option>
        </select>
        <select value={catFilter} onChange={e => { setCatFilter(e.target.value); setPage(1); }}
          className="px-3 py-2 rounded-inputs border border-white/15 bg-graphite text-sm text-ash focus:outline-none focus:ring-1 focus:ring-iris-gleam">
          <option value="">Tất cả danh mục</option>
          {categoryNames.map(c => <option key={c}>{c}</option>)}
        </select>
      </div>

      {/* Table */}
      <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
        {loading ? (
          <div className="py-20 text-center text-fog text-sm">Đang tải giao dịch...</div>
        ) : paged.length === 0 ? (
          <div className="py-20 text-center">
            <div className="w-16 h-16 rounded-full bg-steel flex items-center justify-center mx-auto mb-4 text-2xl">💳</div>
            <p className="text-cloud font-medium">Không có giao dịch nào</p>
            <p className="text-fog text-sm mt-1">Thử thay đổi bộ lọc hoặc thêm giao dịch mới</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-white/10 bg-abyss">
                  {['Ngày', 'Nội dung', 'Loại', 'Danh mục', 'Số tiền', 'Trạng thái', 'Thao tác'].map(h => (
                    <th key={h} className="text-left py-3 px-4 text-xs font-mono uppercase tracking-wide font-semibold text-fog">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {paged.map(tx => (
                  <tr key={tx.id} className="border-b border-white/5 hover:bg-steel/40 transition-fast">
                    <td className="py-3.5 px-4 text-xs text-fog whitespace-nowrap">{formatDate(tx.tx_date)}</td>
                    <td className="py-3.5 px-4 font-medium text-cloud">{tx.description}</td>
                    <td className="py-3.5 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-medium ${tx.type === 'thu' ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'}`}>
                        {tx.type === 'thu' ? 'Thu nhập' : 'Chi tiêu'}
                      </span>
                    </td>
                    <td className="py-3.5 px-4">
                      <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-steel text-ash">
                        {tx.category_id ? categoriesById[tx.category_id]?.name ?? 'Khác' : 'Khác'}
                      </span>
                    </td>
                    <td className={`py-3.5 px-4 font-semibold font-mono whitespace-nowrap ${tx.amount > 0 ? 'text-success' : 'text-danger'}`}>
                      {fmt(tx.amount)}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons ${tx.status === 'hoan_thanh' ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'}`}>{STATUS_LABEL[tx.status]}</span>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5">
                        <button onClick={() => setEditingTx(tx)} className="w-7 h-7 rounded-buttons bg-steel hover:bg-iris-gleam/20 hover:text-iris-gleam flex items-center justify-center transition-fast text-ash">
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                        </button>
                        <button onClick={() => setDeleteId(tx.id)} className="w-7 h-7 rounded-buttons bg-steel hover:bg-danger/20 hover:text-danger flex items-center justify-center transition-fast text-ash">
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/></svg>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-white/10">
            <p className="text-xs text-fog">Trang {page} / {totalPages}</p>
            <div className="flex gap-1.5">
              <button disabled={page <= 1} onClick={() => setPage(p => p - 1)}
                className="px-3 py-1.5 text-xs rounded-buttons border border-white/15 text-ash hover:bg-steel disabled:opacity-40 disabled:cursor-not-allowed transition-fast">← Trước</button>
              <button disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}
                className="px-3 py-1.5 text-xs rounded-buttons border border-white/15 text-ash hover:bg-steel disabled:opacity-40 disabled:cursor-not-allowed transition-fast">Sau →</button>
            </div>
          </div>
        )}
      </div>

      {showAdd && <TxModal categories={categories} onClose={() => setShowAdd(false)} onSaved={loadData} />}
      {editingTx && <TxModal categories={categories} transaction={editingTx} onClose={() => setEditingTx(null)} onSaved={loadData} />}
      {deleteId !== null && <DeleteModal onClose={() => setDeleteId(null)} onConfirm={handleDelete} />}
    </div>
  );
}
