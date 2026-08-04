"use client";

import { useState } from 'react';

const ALL_ACCOUNTS = [
  { id: 1, name: 'Nguyễn Minh Anh', email: 'user@finmate.vn', role: 'User', status: 'active', regDate: '15/01/2025' },
  { id: 2, name: 'Trần Thị Bảo', email: 'bao.tran@email.com', role: 'User', status: 'active', regDate: '22/02/2025' },
  { id: 3, name: 'Lê Văn Cường', email: 'cuong.le@email.com', role: 'User', status: 'locked', regDate: '08/03/2025' },
  { id: 4, name: 'Phạm Thu Dung', email: 'dung.pham@email.com', role: 'User', status: 'active', regDate: '14/04/2025' },
  { id: 5, name: 'Hoàng Minh Đức', email: 'duc.hoang@email.com', role: 'User', status: 'active', regDate: '30/05/2025' },
  { id: 6, name: 'Vũ Thị Hà', email: 'ha.vu@email.com', role: 'User', status: 'locked', regDate: '12/06/2025' },
  { id: 7, name: 'Admin', email: 'admin@finmate.vn', role: 'Admin', status: 'active', regDate: '01/01/2025' },
];

function ConfirmModal({ action, name, onClose, onConfirm }: { action: 'lock' | 'unlock'; name: string; onClose: () => void; onConfirm: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-graphite rounded-cards w-full max-w-sm border border-white/10 p-6 text-center">
        <div className={`w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-4 ${action === 'lock' ? 'bg-orchid-bloom/15' : 'bg-success/15'}`}>
          <span className="text-2xl">{action === 'lock' ? '🔒' : '🔓'}</span>
        </div>
        <h3 className="font-display text-lg text-cloud mb-2">
          {action === 'lock' ? 'Khóa tài khoản?' : 'Mở khóa tài khoản?'}
        </h3>
        <p className="text-sm text-ash mb-5">
          {action === 'lock'
            ? `Tài khoản "${name}" sẽ bị khóa và không thể đăng nhập.`
            : `Tài khoản "${name}" sẽ được mở khóa.`}
        </p>
        <div className="flex gap-3">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-white/5 transition-fast">Hủy</button>
          <button onClick={onConfirm} className={`flex-1 py-2.5 rounded-buttons text-sm font-semibold transition-fast ${action === 'lock' ? 'bg-orchid-bloom text-void hover:opacity-90' : 'bg-success text-void hover:opacity-90'}`}>
            {action === 'lock' ? 'Khóa' : 'Mở khóa'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Accounts() {
  const [accounts, setAccounts] = useState(ALL_ACCOUNTS);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [modal, setModal] = useState<{ id: number; action: 'lock' | 'unlock'; name: string } | null>(null);

  const filtered = accounts.filter(a =>
    (!search || a.name.toLowerCase().includes(search.toLowerCase()) || a.email.toLowerCase().includes(search.toLowerCase())) &&
    (!statusFilter || a.status === statusFilter)
  );

  const handleConfirm = () => {
    if (!modal) return;
    setAccounts(a => a.map(acc => acc.id === modal.id ? { ...acc, status: modal.action === 'lock' ? 'locked' : 'active' } : acc));
    setModal(null);
  };

  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-display text-cloud">Quản lý tài khoản</h2>
          <p className="text-sm text-ash mt-0.5">{filtered.length} tài khoản</p>
        </div>
      </div>

      <div className="flex gap-3 flex-wrap">
        <input type="text" placeholder="Tìm tên hoặc email..." value={search} onChange={e => setSearch(e.target.value)}
          className="flex-1 min-w-48 px-4 py-2 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm placeholder:text-fog focus:outline-none focus:ring-2 focus:ring-iris-gleam/50" />
        <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50">
          <option value="">Tất cả trạng thái</option>
          <option value="active">Hoạt động</option>
          <option value="locked">Đã khóa</option>
        </select>
      </div>

      <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-white/10 bg-abyss/50">
                {['Họ tên', 'Email', 'Vai trò', 'Trạng thái', 'Ngày đăng ký', 'Thao tác'].map(h => (
                  <th key={h} className="text-left py-3 px-4 text-xs font-mono uppercase tracking-wide text-fog">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map(acc => (
                <tr key={acc.id} className="border-b border-white/5 hover:bg-white/5 transition-fast">
                  <td className="py-3.5 px-4">
                    <div className="flex items-center gap-2.5">
                      <div className={`w-8 h-8 rounded-full flex items-center justify-center text-void text-xs font-bold flex-shrink-0 ${acc.role === 'Admin' ? 'bg-orchid-bloom' : 'bg-iris-gleam'}`}>
                        {acc.name[0]}
                      </div>
                      <span className="font-medium text-cloud">{acc.name}</span>
                    </div>
                  </td>
                  <td className="py-3.5 px-4 text-ash text-xs font-mono">{acc.email}</td>
                  <td className="py-3.5 px-4">
                    <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${acc.role === 'Admin' ? 'bg-orchid-bloom/15 text-orchid-bloom' : 'bg-periwinkle/15 text-periwinkle'}`}>{acc.role}</span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${acc.status === 'active' ? 'bg-success/15 text-success' : 'bg-white/10 text-fog'}`}>
                      {acc.status === 'active' ? '● Hoạt động' : '○ Đã khóa'}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-xs text-fog">{acc.regDate}</td>
                  <td className="py-3.5 px-4">
                    {acc.role !== 'Admin' && (
                      <button
                        onClick={() => setModal({ id: acc.id, action: acc.status === 'active' ? 'lock' : 'unlock', name: acc.name })}
                        className={`text-xs px-3 py-1.5 rounded-buttons font-medium transition-fast ${acc.status === 'active' ? 'bg-orchid-bloom/15 text-orchid-bloom hover:bg-orchid-bloom/25' : 'bg-success/15 text-success hover:bg-success/25'}`}>
                        {acc.status === 'active' ? '🔒 Khóa' : '🔓 Mở khóa'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {modal && <ConfirmModal action={modal.action} name={modal.name} onClose={() => setModal(null)} onConfirm={handleConfirm} />}
    </div>
  );
}
