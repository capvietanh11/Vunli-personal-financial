"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Bot, Landmark, Send, Wallet as WalletIcon } from 'lucide-react';
import {
  type BankAccount, type Goal, type SepayAvailableAccount, type Wallet,
  createBankHubLinkToken, getWallet, linkBankAccount, listAvailableSepayAccounts, listBankAccounts, listGoals,
  syncBankHubAccounts, topupWallet, transferWalletToGoal, transferWalletToPerson, unlinkBankAccount,
} from '@/lib/api';
import { useConfirm } from '@/components/ConfirmDialog';

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';
const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(/,/g, ''));
const BANK_ACCOUNTS_POLL_MS = 30_000;

// SePay Bank Hub — self-service hosted iframe flow (each user links THEIR OWN bank
// account). No npm package; SePay only ships a vanilla <script> SDK (see
// developer.sepay.vn/en/bankhub/sdk), so it's loaded on demand instead of imported.
const BANKHUB_SDK_URL = 'https://bankhub.sepay.vn/assets/sdk/1.0.0/bankhub.min.js';

interface BankHubInstance {
  initLink: (hostedLinkUrl: string) => void;
  open: () => void;
  destroy: () => void;
}
interface BankHubConstructor {
  new (opts: {
    mode: 'modal';
    onSuccess: (result: unknown) => void;
    onExit: (result: unknown) => void;
    onOpen?: (data: unknown) => void;
    onExpired: (data: unknown) => void;
  }): BankHubInstance;
}
declare global {
  interface Window { BankHub?: BankHubConstructor }
}

function loadBankHubSdk(): Promise<BankHubConstructor> {
  return new Promise((resolve, reject) => {
    if (window.BankHub) { resolve(window.BankHub); return; }
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${BANKHUB_SDK_URL}"]`);
    const onReady = () => (window.BankHub ? resolve(window.BankHub) : reject(new Error('Bank Hub SDK không khả dụng')));
    if (existing) {
      existing.addEventListener('load', onReady);
      existing.addEventListener('error', () => reject(new Error('Không tải được Bank Hub SDK')));
      return;
    }
    const script = document.createElement('script');
    script.src = BANKHUB_SDK_URL;
    script.async = true;
    script.onload = onReady;
    script.onerror = () => reject(new Error('Không tải được Bank Hub SDK'));
    document.body.appendChild(script);
  });
}

function LinkBankAccountModal({ onClose, onLinked }: { onClose: () => void; onLinked: (acc: BankAccount) => void }) {
  const [available, setAvailable] = useState<SepayAvailableAccount[] | null>(null);
  const [error, setError] = useState('');
  const [linkingId, setLinkingId] = useState<string | null>(null);

  useEffect(() => {
    listAvailableSepayAccounts()
      .then(setAvailable)
      .catch(err => setError(err instanceof Error ? err.message : 'Không tải được danh sách tài khoản từ SePay.'));
  }, []);

  const handleLink = async (acc: SepayAvailableAccount) => {
    setLinkingId(acc.sepay_bank_account_id);
    setError('');
    try {
      const linked = await linkBankAccount(acc.sepay_bank_account_id);
      onLinked(linked);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể liên kết tài khoản này.');
    } finally {
      setLinkingId(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl w-full max-w-sm border border-slate-100 shadow-xl p-6">
        <h3 className="font-semibold text-lg text-slate-900 mb-1">Liên kết tài khoản ngân hàng</h3>
        <p className="text-xs text-slate-400 mb-4">Chọn tài khoản đã thêm vào SePay (my.sepay.vn) để đồng bộ giao dịch tự động vào FinMate.</p>
        {error && <p className="text-red-500 text-xs mb-3">{error}</p>}
        {available === null ? (
          <p className="text-sm text-slate-400 text-center py-4">Đang tải...</p>
        ) : available.length === 0 ? (
          <p className="text-sm text-slate-400 text-center py-4">Không có tài khoản nào khả dụng — thêm tài khoản trong SePay trước, hoặc tài khoản đã được liên kết hết.</p>
        ) : (
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {available.map(acc => (
              <button key={acc.sepay_bank_account_id} onClick={() => handleLink(acc)} disabled={linkingId !== null}
                className="w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl border border-slate-100 hover:border-emerald-300 hover:bg-emerald-50/40 transition-fast text-left disabled:opacity-60">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-900 truncate">{acc.bank_name}</p>
                  <p className="text-xs text-slate-500">{acc.account_number_masked}{acc.account_holder_name ? ` · ${acc.account_holder_name}` : ''}</p>
                </div>
                <span className="text-xs font-semibold text-emerald-600 whitespace-nowrap">
                  {linkingId === acc.sepay_bank_account_id ? 'Đang liên kết...' : 'Liên kết'}
                </span>
              </button>
            ))}
          </div>
        )}
        <button onClick={onClose} className="w-full mt-4 px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast">
          Đóng
        </button>
      </div>
    </div>
  );
}

export default function WalletPage() {
  const router = useRouter();
  const { confirm, ConfirmDialog } = useConfirm();
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [goals, setGoals] = useState<Goal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [bankAccounts, setBankAccounts] = useState<BankAccount[]>([]);
  const [showLinkBank, setShowLinkBank] = useState(false);
  const [bankHubBusy, setBankHubBusy] = useState(false);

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

  const loadBankAccounts = () => {
    listBankAccounts().then(setBankAccounts).catch(() => {});
  };

  useEffect(() => {
    loadData();
    loadBankAccounts();
    // Polling (not WebSocket) so a balance/status change from a real SePay webhook
    // shows up without a manual refresh — same pattern as UserSidebarLayout's notification poll.
    const interval = setInterval(loadBankAccounts, BANK_ACCOUNTS_POLL_MS);
    return () => clearInterval(interval);
  }, []);

  const handleLinkViaBankHub = async () => {
    setBankHubBusy(true);
    setError('');
    try {
      const BankHub = await loadBankHubSdk();
      const { hosted_link_url } = await createBankHubLinkToken();

      const instance = new BankHub({
        mode: 'modal',
        onSuccess: async () => {
          try {
            const accs = await syncBankHubAccounts();
            setBankAccounts(accs);
            setNotice('Đã liên kết tài khoản ngân hàng của bạn thành công.');
          } catch {
            setError('Liên kết thành công nhưng đồng bộ chưa xong — thử tải lại trang.');
          } finally {
            instance.destroy();
            setBankHubBusy(false);
          }
        },
        onExit: () => {
          instance.destroy();
          setBankHubBusy(false);
        },
        onExpired: () => {
          instance.destroy();
          setBankHubBusy(false);
          setError('Phiên liên kết đã hết hạn, vui lòng thử lại.');
        },
      });
      instance.initLink(hosted_link_url);
      instance.open();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể mở luồng liên kết ngân hàng.');
      setBankHubBusy(false);
    }
  };

  const handleUnlinkBank = async (acc: BankAccount) => {
    if (!(await confirm(`Hủy liên kết "${acc.bank_name} ${acc.account_number_masked}"? Giao dịch đã đồng bộ trước đó vẫn được giữ lại.`))) return;
    try {
      await unlinkBankAccount(acc.id);
      setBankAccounts(accs => accs.filter(a => a.id !== acc.id));
    } catch {
      // best-effort — list stays as-is, user can retry
    }
  };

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
        <h2 className="text-xl font-semibold text-slate-900">Ví điện tử</h2>
        <p className="text-sm text-slate-500">Theo dõi số dư, liên kết ngân hàng để tự động đồng bộ giao dịch, hoặc dùng công cụ mô phỏng bên dưới để thử FinMate AI.</p>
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
          <p className="text-[11px] text-slate-400 mt-0.5">Tổng tất cả giao dịch — kể cả giao dịch ngân hàng tự động đồng bộ bên dưới.</p>
        </div>
      </div>

      {/* Linked bank accounts */}
      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
        <div className="flex items-center justify-between mb-1 gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <Landmark className="w-4 h-4 text-blue-600" />
            <h3 className="font-semibold text-slate-900">Ngân hàng liên kết</h3>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => setShowLinkBank(true)}
              className="px-3 py-1.5 rounded-lg border border-slate-200 text-slate-600 text-xs font-semibold hover:bg-slate-50 transition-fast">
              Chọn từ danh sách demo
            </button>
            <button onClick={handleLinkViaBankHub} disabled={bankHubBusy}
              className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
              {bankHubBusy ? 'Đang mở...' : '+ Liên kết ngân hàng của bạn'}
            </button>
          </div>
        </div>
        <p className="text-xs text-slate-400 mb-4">
          Liên kết ngân hàng của chính bạn (điền thông tin + xác nhận OTP ngay trong FinMate, không cần rời khỏi app) để giao dịch chuyển khoản tự động ghi nhận, không cần nhập tay.
        </p>
        {bankAccounts.length === 0 ? (
          <div className="text-center py-6 border border-dashed border-slate-200 rounded-xl">
            <Landmark className="w-6 h-6 text-slate-300 mx-auto mb-2" />
            <p className="text-sm text-slate-500">Chưa liên kết tài khoản ngân hàng nào.</p>
            <p className="text-xs text-slate-400 mt-0.5">Liên kết để giao dịch chuyển khoản thật tự động về đây.</p>
          </div>
        ) : (
          <div className="space-y-2">
            {bankAccounts.map(acc => (
              <div key={acc.id} className="flex items-center gap-3 px-3 py-2.5 rounded-xl border border-slate-100">
                <div className="w-9 h-9 rounded-lg flex items-center justify-center text-lg flex-shrink-0 bg-blue-50">🏦</div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-medium text-slate-900 truncate">{acc.bank_name} {acc.account_number_masked}</p>
                    <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-full whitespace-nowrap ${
                      acc.connection_status === 'connected' ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'
                    }`}>
                      {acc.connection_status === 'connected' ? 'Đã liên kết' : 'Mất kết nối'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {acc.current_balance === null
                      ? 'Chưa có dữ liệu số dư — chờ giao dịch đầu tiên'
                      : acc.balance_source === 'real'
                        ? `Số dư ngân hàng: ${fmt(acc.current_balance)}`
                        : `Số dư ước tính: ${fmt(acc.current_balance)} (ngân hàng không cung cấp số dư thật)`}
                  </p>
                </div>
                <button onClick={() => handleUnlinkBank(acc)} aria-label={`Hủy liên kết ${acc.bank_name}`}
                  className="p-1.5 rounded-lg text-slate-300 hover:text-red-500 hover:bg-red-50 transition-fast">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M18 6L6 18M6 6l12 12" /></svg>
                </button>
              </div>
            ))}
          </div>
        )}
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

      <div>
        <div className="flex items-center gap-2 mb-2">
          <h3 className="text-sm font-semibold text-slate-700">Công cụ mô phỏng ví</h3>
          <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 font-semibold uppercase tracking-wide">Mock — không phải ngân hàng thật</span>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Top up */}
          <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
            <h3 className="font-semibold text-slate-900 text-sm mb-1">Nạp tiền (mock)</h3>
            <p className="text-xs text-slate-400 mb-3">Mô phỏng tiền vào ví — dùng để test AI Agent, không liên quan tài khoản ngân hàng đã liên kết ở trên.</p>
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
      </div>

      <p className="text-center text-[11.5px] text-slate-400">
        Mọi khoản chuyển từ ví đều được ghi nhận là giao dịch — <button onClick={() => router.push('/user/transactions')} className="text-emerald-600 hover:underline">xem lịch sử giao dịch</button>
      </p>

      {showLinkBank && (
        <LinkBankAccountModal
          onClose={() => setShowLinkBank(false)}
          onLinked={acc => setBankAccounts(accs => [...accs, acc])}
        />
      )}
      {ConfirmDialog}
    </div>
  );
}
