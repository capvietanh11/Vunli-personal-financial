"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Bot, Send, Wallet as WalletIcon } from 'lucide-react';
import {
  type Goal, type Wallet, getWallet, listGoals, topupWallet, transferWalletToGoal, transferWalletToPerson,
} from '@/lib/api';

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';
const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(/,/g, ''));

export default function WalletPage() {
  const router = useRouter();
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [goals, setGoals] = useState<Goal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [topupAmount, setTopupAmount] = useState('');
  const [topupBusy, setTopupBusy] = useState(false);

  const [goalId, setGoalId] = useState<number | ''>('');
  const [goalAmount, setGoalAmount] = useState('');
  const [goalNote, setGoalNote] = useState('');
  const [goalBusy, setGoalBusy] = useState(false);

  const [recipient, setRecipient] = useState('');
  const [personAmount, setPersonAmount] = useState('');
  const [personNote, setPersonNote] = useState('');
  const [personBusy, setPersonBusy] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [w, g] = await Promise.all([getWallet(), listGoals()]);
      setWallet(w);
      setGoals(g);
    } catch {
      setError('Không thể tải dữ liệu ví. Vui lòng kiểm tra kết nối tới máy chủ.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, []);

  const handleTopup = async () => {
    const amount = parseAmount(topupAmount);
    if (!amount || amount <= 0) { setError('Vui lòng nhập số tiền nạp hợp lệ.'); return; }
    setTopupBusy(true);
    setError('');
    try {
      const w = await topupWallet(amount);
      setWallet(w);
      setTopupAmount('');
      setNotice(`Đã nạp ${fmt(amount)} vào ví (mock).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể nạp tiền vào ví.');
    } finally {
      setTopupBusy(false);
    }
  };

  const handleTransferToGoal = async () => {
    const amount = parseAmount(goalAmount);
    if (!goalId) { setError('Vui lòng chọn mục tiêu cần chuyển tiền.'); return; }
    if (!amount || amount <= 0) { setError('Vui lòng nhập số tiền chuyển hợp lệ.'); return; }
    setGoalBusy(true);
    setError('');
    try {
      const w = await transferWalletToGoal(Number(goalId), amount, goalNote || undefined);
      setWallet(w);
      const g = goals.find(x => x.id === goalId);
      setNotice(`Đã chuyển ${fmt(amount)} từ ví vào mục tiêu "${g?.name ?? ''}".`);
      setGoalAmount('');
      setGoalNote('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể chuyển tiền vào mục tiêu.');
    } finally {
      setGoalBusy(false);
    }
  };

  const handleTransferToPerson = async () => {
    const amount = parseAmount(personAmount);
    if (!recipient.trim()) { setError('Vui lòng nhập tên người nhận.'); return; }
    if (!amount || amount <= 0) { setError('Vui lòng nhập số tiền chuyển hợp lệ.'); return; }
    setPersonBusy(true);
    setError('');
    try {
      const w = await transferWalletToPerson(recipient.trim(), amount, personNote || undefined);
      setWallet(w);
      setNotice(`Đã chuyển ${fmt(amount)} từ ví cho ${recipient.trim()}.`);
      setRecipient('');
      setPersonAmount('');
      setPersonNote('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể chuyển tiền cho người nhận.');
    } finally {
      setPersonBusy(false);
    }
  };

  if (loading) {
    return <div className="p-6 text-center text-slate-400 text-sm">Đang tải ví điện tử...</div>;
  }

  return (
    <div className="p-6 space-y-5 max-w-4xl">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <h2 className="text-xl font-semibold text-slate-900">Ví điện tử</h2>
          <span className="text-xs px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 font-semibold uppercase tracking-wide">Mock — chưa kết nối ví thật</span>
        </div>
        <p className="text-sm text-slate-500">Nạp tiền mô phỏng, chuyển vào mục tiêu tiết kiệm, hoặc chuyển cho người khác.</p>
      </div>

      {error && <div className="px-4 py-3 rounded-xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>}
      {notice && <div className="px-4 py-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm">{notice}</div>}

      {/* Balance */}
      <div className="bg-white border border-slate-100 shadow-sm rounded-2xl p-6 flex items-center gap-4">
        <div className="w-14 h-14 rounded-full bg-emerald-50 flex items-center justify-center flex-shrink-0">
          <WalletIcon className="w-7 h-7 text-emerald-600" />
        </div>
        <div>
          <p className="text-xs text-slate-500 font-medium mb-0.5">Số dư ví hiện tại</p>
          <p className="text-3xl font-extrabold tracking-tight text-slate-900 font-mono">{fmt(wallet?.balance ?? 0)}</p>
        </div>
      </div>

      {/* Ask agent */}
      <div className="bg-white border border-emerald-100 rounded-2xl shadow-sm p-5">
        <div className="flex items-start gap-3">
          <Bot className="w-5 h-5 text-emerald-600 flex-shrink-0" />
          <div>
            <p className="text-sm font-semibold text-slate-900 mb-1">Chuyển tiền qua FinMate AI</p>
            <p className="text-sm text-slate-500 leading-relaxed">
              Bạn cũng có thể nhắn thẳng trong chat, ví dụ &quot;chuyển 500k từ ví vào quỹ mua laptop&quot; — agent sẽ
              tạo đề xuất chờ bạn phê duyệt, không tự động chuyển.
            </p>
            <button onClick={() => router.push('/user/ai-chat')} className="mt-2 text-xs font-semibold uppercase tracking-wide text-emerald-700 border border-emerald-200 bg-emerald-50 rounded-xl px-3 py-1 hover:bg-emerald-100 transition-fast">
              Mở FinMate AI
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Top up */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
          <h3 className="font-semibold text-slate-900 text-sm mb-1">Nạp tiền (mock)</h3>
          <p className="text-xs text-slate-400 mb-3">Mô phỏng tiền vào ví — không kết nối ngân hàng thật.</p>
          <input type="text" value={topupAmount} onChange={e => setTopupAmount(e.target.value)} placeholder="VD: 1.000.000"
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <button onClick={handleTopup} disabled={topupBusy}
            className="mt-3 w-full py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
            {topupBusy ? 'Đang nạp...' : 'Nạp tiền'}
          </button>
        </div>

        {/* Transfer to goal */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
          <h3 className="font-semibold text-slate-900 text-sm mb-1">Chuyển vào mục tiêu</h3>
          <p className="text-xs text-slate-400 mb-3">Trừ ví, cộng vào tiến độ mục tiêu tiết kiệm.</p>
          <select value={goalId} onChange={e => setGoalId(e.target.value ? Number(e.target.value) : '')}
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 text-sm mb-2 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500">
            <option value="">Chọn mục tiêu...</option>
            {goals.map(g => <option key={g.id} value={g.id}>{g.icon} {g.name}</option>)}
          </select>
          <input type="text" value={goalAmount} onChange={e => setGoalAmount(e.target.value)} placeholder="Số tiền, VD: 500.000"
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm mb-2 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <input type="text" value={goalNote} onChange={e => setGoalNote(e.target.value)} placeholder="Ghi chú (tùy chọn)"
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <button onClick={handleTransferToGoal} disabled={goalBusy || goals.length === 0}
            className="mt-3 w-full flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
            <Send className="w-3.5 h-3.5" />{goalBusy ? 'Đang chuyển...' : 'Chuyển vào mục tiêu'}
          </button>
          {goals.length === 0 && <p className="text-[11px] text-slate-400 mt-1.5">Chưa có mục tiêu tiết kiệm nào.</p>}
        </div>

        {/* Transfer to person */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
          <h3 className="font-semibold text-slate-900 text-sm mb-1">Chuyển cho người khác</h3>
          <p className="text-xs text-slate-400 mb-3">Trừ ví, ghi nhận thành một khoản chi (mock).</p>
          <input type="text" value={recipient} onChange={e => setRecipient(e.target.value)} placeholder="Tên người nhận"
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm mb-2 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <input type="text" value={personAmount} onChange={e => setPersonAmount(e.target.value)} placeholder="Số tiền, VD: 200.000"
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm mb-2 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <input type="text" value={personNote} onChange={e => setPersonNote(e.target.value)} placeholder="Ghi chú (tùy chọn)"
            className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <button onClick={handleTransferToPerson} disabled={personBusy}
            className="mt-3 w-full flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
            <Send className="w-3.5 h-3.5" />{personBusy ? 'Đang chuyển...' : 'Chuyển tiền'}
          </button>
        </div>
      </div>

      <p className="text-center text-[11.5px] text-slate-400">
        Mọi khoản chuyển từ ví đều được ghi nhận là giao dịch — <button onClick={() => router.push('/user/transactions')} className="text-emerald-600 hover:underline">xem lịch sử giao dịch</button>
      </p>
    </div>
  );
}
