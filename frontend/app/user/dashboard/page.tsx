"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  type Budget, type Category, type Goal, type RecurringTransaction, type Transaction,
  confirmRecurringTransaction, dismissRecurringTransaction, listBudgets, listCategories,
  listGoals, listRecurringTransactions, listTransactions,
} from '@/lib/api';
import { groupByMonth, groupExpensesByCategory, pctChange } from '@/lib/analytics';

const fmt = (n: number) => (n < 0 ? '-' : '') + Math.abs(n).toLocaleString('vi-VN') + 'đ';
const fmtCompact = (n: number) => {
  const abs = Math.abs(n);
  const sign = n < 0 ? '-' : '';
  if (abs >= 1_000_000) return `${sign}${(abs / 1_000_000).toFixed(2)}tr`;
  if (abs >= 1_000) return `${sign}${(abs / 1_000).toFixed(1)}k`;
  return `${sign}${abs}đ`;
};
const monthLabel = (ym: string) => {
  const [y, m] = ym.split('-');
  return `Tháng ${Number(m)}/${y}`;
};
const formatShortDate = (iso: string) => {
  const [, m, d] = iso.split('-');
  return `${d}/${m}`;
};
const freqLabel = (f: RecurringTransaction['frequency']) => f === 'monthly' ? 'Hàng tháng' : f === 'quarterly' ? 'Hàng quý' : 'Hàng năm';
const currentPeriod = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
};

// ---- deterministic city-skyline silhouette (no external image, seeded so SSR/CSR match) ----
function seededRand(seed: number) {
  let s = seed;
  return () => { s = (s * 9301 + 49297) % 233280; return s / 233280; };
}
interface Bldg { x: number; y: number; w: number; h: number; windows: { x: number; y: number; warm: boolean; op: number }[] }
function buildSkyline(baseY: number, minH: number, maxH: number, minW: number, maxW: number, seed: number, gap: number): Bldg[] {
  const rnd = seededRand(seed);
  const out: Bldg[] = [];
  let x = -20;
  while (x < 1230) {
    const w = minW + rnd() * (maxW - minW);
    const h = minH + rnd() * (maxH - minH);
    const windows: Bldg['windows'] = [];
    const count = Math.floor(rnd() * 10) + 4;
    for (let i = 0; i < count; i++) {
      if (rnd() > 0.42) continue;
      windows.push({ x: x + 6 + rnd() * (w - 12), y: baseY - h + 10 + rnd() * (h - 20), warm: rnd() > 0.5, op: 0.35 + rnd() * 0.5 });
    }
    out.push({ x, y: baseY - h, w, h: h + 40, windows });
    x += w + gap * (0.6 + rnd() * 0.8);
  }
  return out;
}
const SKY_BACK = buildSkyline(300, 70, 190, 40, 90, 7, 14);
const SKY_FRONT = buildSkyline(320, 40, 130, 30, 70, 42, 10);

function Skyline() {
  return (
    <svg className="absolute inset-0 w-full h-full" viewBox="0 0 1200 420" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      <defs>
        <linearGradient id="dashSky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1a2436" />
          <stop offset="45%" stopColor="#141c2b" />
          <stop offset="100%" stopColor="#0b0f14" />
        </linearGradient>
        <linearGradient id="dashGlowBlue" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#5876c2" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#5876c2" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="dashGlowGreen" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1cae7c" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#1cae7c" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect width="1200" height="420" fill="url(#dashSky)" />
      <ellipse cx="260" cy="120" rx="420" ry="180" fill="url(#dashGlowGreen)" />
      <ellipse cx="900" cy="150" rx="380" ry="170" fill="url(#dashGlowBlue)" />
      <g fill="#1b2431" opacity="0.8">
        {SKY_BACK.map((b, i) => (
          <g key={i}>
            <rect x={b.x} y={b.y} width={b.w} height={b.h} />
            {b.windows.map((w, j) => <rect key={j} x={w.x} y={w.y} width={3.5} height={5} fill={w.warm ? '#e8c96b' : '#8fb8d8'} opacity={w.op} />)}
          </g>
        ))}
      </g>
      <g fill="#101722">
        {SKY_FRONT.map((b, i) => (
          <g key={i}>
            <rect x={b.x} y={b.y} width={b.w} height={b.h} />
            {b.windows.map((w, j) => <rect key={j} x={w.x} y={w.y} width={3.5} height={5} fill={w.warm ? '#e8c96b' : '#8fb8d8'} opacity={w.op} />)}
          </g>
        ))}
      </g>
    </svg>
  );
}

// ---- icons ----
const ic = { width: 15, height: 15, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const };
function WalletIcon() { return <svg {...ic}><rect x="3" y="6" width="18" height="13" rx="2.5" /><path d="M3 10h18" /><path d="M16 14.2h2.2" /></svg>; }
function TrendUpIcon() { return <svg {...ic}><path d="M12 19V5M5 12l7-7 7 7" /></svg>; }
function PieIcon() { return <svg {...ic}><path d="M21 12A9 9 0 1 1 12 3" /><path d="M21 12 12 12 12 3a9 9 0 0 1 9 9Z" /></svg>; }
function TargetIcon() { return <svg {...ic}><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="3" /></svg>; }
function ChartIcon() { return <svg {...ic}><path d="M4 19V9M11 19V4M18 19v-6" /></svg>; }
function CheckCircleIcon() { return <svg {...ic}><circle cx="12" cy="12" r="8" /><path d="m9 12 2 2 4-4" /></svg>; }
function ImportIcon() { return <svg {...ic}><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" /><polyline points="7,10 12,15 17,10" /><line x1="12" y1="15" x2="12" y2="3" /></svg>; }
function ChevronDownIcon() { return <svg {...ic} strokeWidth={2}><path d="m6 9 6 6 6-6" /></svg>; }
function ArrowUpIcon() { return <svg {...ic} strokeWidth={2.4}><path d="M12 19V5M5 12l7-7 7 7" /></svg>; }
function ArrowDownIcon() { return <svg {...ic} strokeWidth={2.4}><path d="M12 5v14M5 12l7 7 7-7" /></svg>; }
function ChatIcon() { return <svg {...ic}><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" /></svg>; }
function RepeatIcon() { return <svg {...ic}><path d="M17 2l4 4-4 4" /><path d="M3 11V9a4 4 0 014-4h14" /><path d="M7 22l-4-4 4-4" /><path d="M21 13v2a4 4 0 01-4 4H3" /></svg>; }

function RecurringCard({
  items, onConfirm, onDismiss,
}: {
  items: RecurringTransaction[];
  onConfirm: (id: number) => void;
  onDismiss: (id: number) => void;
}) {
  const pending = items.filter(r => r.status === 'pending_confirmation');
  const confirmed = items
    .filter(r => r.status === 'confirmed')
    .sort((a, b) => a.next_expected_date.localeCompare(b.next_expected_date));

  return (
    <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px]">
      <div className="flex items-center justify-between mb-3">
        <span className="text-[13.5px] font-semibold text-slate-900 flex items-center gap-2 text-slate-400"><RepeatIcon /><span className="text-slate-900">Giao dịch định kỳ</span></span>
        {pending.length > 0 && (
          <span className="text-[11px] font-bold px-2.5 py-[3px] rounded-full text-amber-600 bg-amber-50">{pending.length} chờ xác nhận</span>
        )}
      </div>

      {pending.length > 0 && (
        <div className="space-y-2 mb-3">
          {pending.map(r => (
            <div key={r.id} className="flex items-center justify-between gap-3 p-2.5 rounded-xl bg-amber-50/60 border border-amber-100">
              <div className="min-w-0">
                <p className="text-[12.5px] font-semibold text-slate-900 truncate">{r.description}</p>
                <p className="text-[11px] text-slate-500">{freqLabel(r.frequency)} · {r.occurrence_count} lần phát hiện · {fmt(r.amount)}</p>
              </div>
              <div className="flex items-center gap-1.5 flex-shrink-0">
                <button onClick={() => onConfirm(r.id)} title="Xác nhận"
                  className="w-7 h-7 rounded-lg bg-emerald-600 text-white flex items-center justify-center hover:bg-emerald-700 transition-fast">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><path d="M20 6L9 17l-5-5" /></svg>
                </button>
                <button onClick={() => onDismiss(r.id)} title="Bỏ qua"
                  className="w-7 h-7 rounded-lg bg-slate-100 text-slate-400 flex items-center justify-center hover:bg-slate-200 transition-fast">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M18 6 6 18M6 6l12 12" /></svg>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {confirmed.length > 0 && (
        <div className={`space-y-1.5 ${pending.length > 0 ? 'pt-3 border-t border-slate-100' : ''}`}>
          {confirmed.slice(0, 5).map(r => (
            <div key={r.id} className="flex items-center justify-between text-[12px] gap-2">
              <span className="text-slate-600 truncate">{r.description}</span>
              <span className="text-slate-400 flex-shrink-0">{fmt(r.amount)} · sắp tới {formatShortDate(r.next_expected_date)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function Dashboard() {
  const router = useRouter();
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [budgets, setBudgets] = useState<Budget[]>([]);
  const [goals, setGoals] = useState<Goal[]>([]);
  const [recurring, setRecurring] = useState<RecurringTransaction[]>([]);
  const [period, setPeriod] = useState(currentPeriod);
  const [showPeriodMenu, setShowPeriodMenu] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      setLoading(true);
      setError('');
      try {
        const [tx, cats, goalList, recurringList] = await Promise.all([
          listTransactions({ per_page: 500 }),
          listCategories(),
          listGoals(),
          listRecurringTransactions(),
        ]);
        setTransactions(tx);
        setCategories(cats);
        setGoals(goalList);
        setRecurring(recurringList.filter(r => r.status !== 'dismissed'));
        const newestTransactionPeriod = tx
          .map(item => item.tx_date.slice(0, 7))
          .sort((a, b) => b.localeCompare(a))[0];
        if (newestTransactionPeriod) setPeriod(newestTransactionPeriod);
      } catch {
        setError('Không thể tải dữ liệu tổng quan. Vui lòng kiểm tra kết nối tới máy chủ.');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  useEffect(() => {
    listBudgets(period).then(setBudgets).catch(() => setBudgets([]));
  }, [period]);

  const handleConfirmRecurring = async (id: number) => {
    try {
      const updated = await confirmRecurringTransaction(id);
      setRecurring(prev => prev.map(r => r.id === id ? updated : r));
    } catch {
      // best-effort — item stays pending in the UI if the request fails
    }
  };

  const handleDismissRecurring = async (id: number) => {
    try {
      await dismissRecurringTransaction(id);
      setRecurring(prev => prev.filter(r => r.id !== id));
    } catch {
      // best-effort — item stays visible if the request fails
    }
  };

  const monthBuckets = groupByMonth(transactions);
  const availablePeriods = monthBuckets.map(b => b.month).reverse();

  const currentMonthTx = transactions.filter(tx => tx.tx_date.startsWith(period));
  const totalIncome = currentMonthTx.filter(tx => tx.amount > 0).reduce((s, tx) => s + tx.amount, 0);
  const totalExpense = currentMonthTx.filter(tx => tx.amount < 0).reduce((s, tx) => s + Math.abs(tx.amount), 0);
  const balance = totalIncome - totalExpense;
  const savingsRate = totalIncome ? Math.round((balance / totalIncome) * 100) : 0;
  const ringPct = Math.max(0, Math.min(100, savingsRate));

  const currentIdx = monthBuckets.findIndex(b => b.month === period);
  const prevBucket = currentIdx > 0 ? monthBuckets[currentIdx - 1] : null;
  const incomeDelta = prevBucket ? pctChange(totalIncome, prevBucket.income) : null;

  const categoryData = groupExpensesByCategory(transactions, categories, period);
  const topValue = categoryData[0]?.value ?? 0;
  const spendingRows = categoryData.slice(0, 3);

  const top3 = categoryData.slice(0, 3);
  const top3Sum = top3.reduce((s, c) => s + c.value, 0);
  const otherShare = Math.max(totalExpense - top3Sum, 0);
  const existingOtherIdx = top3.findIndex(c => c.name === 'Khác');
  const segments =
    existingOtherIdx >= 0
      ? top3.map((c, i) => (i === existingOtherIdx ? { name: c.name, value: c.value + otherShare, color: c.color } : { name: c.name, value: c.value, color: c.color }))
      : [
          ...top3.map(c => ({ name: c.name, value: c.value, color: c.color })),
          ...(otherShare > 0 ? [{ name: 'Khác', value: otherShare, color: '#94a3b8' }] : []),
        ];

  const incomeSeries = monthBuckets.slice(-3);

  const budgetHealth = budgets.map(b => ({ ...b, pct: b.limit_amount ? Math.round((b.spent / b.limit_amount) * 100) : 0 }));
  const onTrackCount = budgetHealth.filter(b => b.pct <= 100).length;
  const healthScore = budgetHealth.length ? Math.round((onTrackCount / budgetHealth.length) * 100) : null;
  const avgUsedPct = budgetHealth.length ? Math.round(budgetHealth.reduce((s, b) => s + b.pct, 0) / budgetHealth.length) : 0;
  const healthTier = healthScore === null ? null : healthScore >= 80 ? 'Tốt' : healthScore >= 60 ? 'Ổn' : 'Cần chú ý';

  const avgIncome = monthBuckets.length ? Math.round(monthBuckets.reduce((s, b) => s + b.income, 0) / monthBuckets.length) : 0;
  const avgExpense = monthBuckets.length ? Math.round(monthBuckets.reduce((s, b) => s + b.expense, 0) / monthBuckets.length) : 0;
  const maxFlow = Math.max(totalIncome, totalExpense, 1);

  if (loading) {
    return <div className="p-6 text-center text-slate-400 text-sm">Đang tải dữ liệu tổng quan...</div>;
  }

  return (
    <div className="p-6 space-y-5">
      {error && (
        <div className="px-4 py-3 rounded-xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>
      )}

      {/* HERO */}
      <section className="relative rounded-[20px] overflow-hidden border border-white/[0.07] min-h-[220px] flex flex-col">
        <Skyline />
        <div className="absolute inset-0" style={{ background: 'radial-gradient(120% 90% at 50% -10%, rgba(11,15,20,0.15) 0%, rgba(11,15,20,0.55) 55%, rgba(11,15,20,0.86) 100%), linear-gradient(180deg, rgba(11,15,20,0.35) 0%, rgba(11,15,20,0.1) 30%, rgba(11,15,20,0.78) 100%)' }} />
        <div className="relative z-10 flex-1 flex flex-col items-center justify-center text-center px-6 py-10 gap-2">
          <p className="text-white text-2xl sm:text-[26px] font-semibold tracking-tight text-balance">Chào bạn, cần giúp gì không? 👋</p>
          <p className="text-white/70 text-[15px]">Hỏi FinMate AI bất cứ điều gì về tài chính của bạn</p>
          <button onClick={() => router.push('/user/ai-chat')}
            className="mt-3 flex items-center gap-2 px-5 py-2.5 rounded-full bg-white/10 border border-white/20 backdrop-blur-md text-white/80 text-[12.5px] hover:bg-white/[0.16] hover:text-white transition-colors">
            <ChatIcon />
            VD: "Tháng này tôi chi tiêu nhiều nhất vào đâu?"
          </button>
        </div>
      </section>

      {/* TOOLBAR */}
      <div className="flex items-center gap-2.5 flex-wrap">
        <div className="relative">
          <button onClick={() => setShowPeriodMenu(v => !v)}
            className="flex items-center gap-2 h-[38px] px-3.5 rounded-[10px] border border-slate-200 bg-white text-slate-500 text-[12.5px] font-medium hover:text-slate-900 hover:border-slate-300 transition-colors">
            {monthLabel(period)}
            <ChevronDownIcon />
          </button>
          {showPeriodMenu && (
            <div className="absolute left-0 top-full mt-1.5 z-20 min-w-[160px] rounded-xl border border-slate-100 bg-white shadow-xl py-1.5">
              {(availablePeriods.length ? availablePeriods : [period]).map(p => (
                <button key={p} onClick={() => { setPeriod(p); setShowPeriodMenu(false); }}
                  className={`w-full text-left px-3.5 py-2 text-[12.5px] transition-colors ${p === period ? 'text-emerald-600 font-semibold' : 'text-slate-500 hover:text-slate-900'}`}>
                  {monthLabel(p)}
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="flex-1" />
        <button onClick={() => router.push('/user/transactions')}
          className="h-[38px] px-4 rounded-[10px] bg-white border border-slate-200 text-slate-700 text-[12.5px] font-semibold flex items-center gap-2 hover:border-slate-300 transition-colors">
          <ArrowUpIcon /> Thêm giao dịch
        </button>
        <button onClick={() => router.push('/user/import-csv')}
          className="h-[38px] px-4 rounded-[10px] bg-white border border-slate-200 text-slate-700 text-[12.5px] font-semibold flex items-center gap-2 hover:border-slate-300 transition-colors">
          <ImportIcon /> Import CSV
        </button>
        <button onClick={() => router.push('/user/reports')}
          className="h-[38px] px-4 rounded-[10px] bg-emerald-600 text-white text-[12.5px] font-semibold flex items-center gap-2 hover:bg-emerald-700 transition-all">
          <ChartIcon /> Xem báo cáo
        </button>
      </div>

      {/* TOP CARD ROW */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-[1.12fr_1fr_1.12fr_0.86fr] gap-[18px] items-stretch">

        {/* Spending */}
        <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px] flex flex-col min-w-0">
          <div className="flex items-center gap-2.5 mb-4">
            <div className="w-[30px] h-[30px] rounded-[9px] bg-emerald-50 text-emerald-600 flex items-center justify-center flex-shrink-0"><WalletIcon /></div>
            <span className="text-[13.5px] font-semibold text-slate-900">Chi tiêu</span>
          </div>
          {spendingRows.length === 0 ? (
            <p className="text-slate-400 text-[12.5px] mb-4">Chưa có chi tiêu trong {monthLabel(period).toLowerCase()}.</p>
          ) : (
            <div className="flex flex-col gap-[11px] mb-4">
              {spendingRows.map(c => {
                const pct = topValue ? Math.round((c.value / topValue) * 100) : 0;
                return (
                  <div key={c.name}>
                    <div className="flex justify-between text-[12px] text-slate-500 mb-[5px]">
                      <span>{c.name}</span><b className="text-slate-900 font-medium">{fmtCompact(c.value)}</b>
                    </div>
                    <div className="h-[6px] rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full rounded-full bg-emerald-500" style={{ width: `${pct}%` }} title={`${c.name} — ${fmt(c.value)}`} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          <div className="text-[26px] font-bold text-slate-900 tracking-tight">{fmt(totalExpense)}</div>
          <div className="mt-auto pt-3.5">
            <button onClick={() => router.push('/user/transactions')} className="text-[11.5px] font-semibold text-slate-500 hover:text-slate-900 transition-colors">
              Xem tất cả giao dịch →
            </button>
          </div>
        </div>

        {/* Income */}
        <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px] flex flex-col min-w-0">
          <div className="flex items-center gap-2.5 mb-4">
            <div className="w-[30px] h-[30px] rounded-[9px] bg-emerald-50 text-emerald-700 flex items-center justify-center flex-shrink-0"><TrendUpIcon /></div>
            <span className="text-[13.5px] font-semibold text-slate-900">Thu nhập</span>
            <span className="ml-auto text-[10.5px] font-semibold uppercase tracking-wide text-slate-400 bg-slate-50 border border-slate-200 px-2.5 py-1 rounded-full whitespace-nowrap">{incomeSeries.length} tháng</span>
          </div>
          {incomeSeries.length === 0 ? (
            <p className="text-slate-400 text-[12.5px] mb-4">Chưa có dữ liệu thu nhập.</p>
          ) : (
            <div className="flex items-end gap-2.5 h-[78px] mb-3.5 px-0.5">
              {incomeSeries.map((b, i) => {
                const maxIncome = Math.max(...incomeSeries.map(x => x.income), 1);
                const h = Math.max(6, Math.round((b.income / maxIncome) * 100));
                const emph = i === incomeSeries.length - 1;
                return (
                  <div key={b.month} className="flex flex-col items-center gap-1.5 flex-1 h-full justify-end">
                    <span className={`text-[10.5px] font-semibold ${emph ? 'text-emerald-600' : 'text-slate-400'}`}>{fmtCompact(b.income)}</span>
                    <div className={`w-full max-w-[26px] rounded-t-[4px] rounded-b-[2px] ${emph ? 'bg-emerald-500' : 'bg-slate-100'}`} style={{ height: `${h}%` }} title={`${monthLabel(b.month)} — ${fmt(b.income)}`} />
                  </div>
                );
              })}
            </div>
          )}
          <div className="flex items-center gap-2.5">
            <span className="text-[26px] font-bold text-slate-900 tracking-tight">{fmtCompact(totalIncome)}</span>
            {incomeDelta !== null && (
              <span className={`inline-flex items-center gap-1 text-[11px] font-bold px-2 py-[3px] rounded-full ${incomeDelta >= 0 ? 'text-emerald-600 bg-emerald-50' : 'text-amber-600 bg-amber-50'}`}>
                {incomeDelta >= 0 ? <ArrowUpIcon /> : <ArrowDownIcon />}{Math.abs(incomeDelta)}%
              </span>
            )}
          </div>
          <div className="mt-auto pt-2 text-[11.5px] text-slate-400">so với tháng trước</div>
        </div>

        {/* Budget split (was Portfolio) */}
        <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px] flex flex-col min-w-0">
          <div className="flex items-center gap-2.5 mb-4">
            <div className="w-[30px] h-[30px] rounded-[9px] bg-blue-50 text-blue-600 flex items-center justify-center flex-shrink-0"><PieIcon /></div>
            <span className="text-[13.5px] font-semibold text-slate-900">Phân bổ chi tiêu</span>
            <span className="ml-auto text-[10.5px] font-semibold uppercase tracking-wide text-slate-400 bg-slate-50 border border-slate-200 px-2.5 py-1 rounded-full whitespace-nowrap">{monthLabel(period).split(' ')[1]}</span>
          </div>
          {segments.length === 0 ? (
            <p className="text-slate-400 text-[12.5px] mb-4">Chưa có chi tiêu để phân bổ.</p>
          ) : (
            <>
              <div className="flex h-[10px] rounded-full overflow-hidden gap-[2px] bg-slate-100 mb-3.5" role="img" aria-label="Phân bổ chi tiêu theo danh mục">
                {segments.map(s => (
                  <span key={s.name} style={{ width: `${totalExpense ? (s.value / totalExpense) * 100 : 0}%`, background: s.color }} title={`${s.name} — ${totalExpense ? Math.round((s.value / totalExpense) * 100) : 0}%`} />
                ))}
              </div>
              <div className="flex flex-col gap-[7px] mb-4">
                {segments.map(s => (
                  <div key={s.name} className="flex items-center gap-2 text-[12px] text-slate-500">
                    <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: s.color }} />
                    {s.name}
                    <b className="ml-auto text-slate-900 font-semibold">{totalExpense ? Math.round((s.value / totalExpense) * 100) : 0}%</b>
                  </div>
                ))}
              </div>
            </>
          )}
          <div className="text-[22px] font-bold text-slate-900 tracking-tight">
            {top3[0] ? top3[0].name : '—'} <span className="text-blue-600">{top3[0] && totalExpense ? Math.round((top3[0].value / totalExpense) * 100) : 0}%</span>
          </div>
          <div className="mt-auto pt-2 text-[11.5px] text-slate-400">danh mục chi tiêu nhiều nhất</div>
        </div>

        {/* Savings rate ring (was Growth) */}
        <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px] flex flex-col items-center text-center min-w-0">
          <div className="flex items-center gap-2.5 mb-4 w-full">
            <div className="w-[30px] h-[30px] rounded-[9px] bg-emerald-50 text-emerald-600 flex items-center justify-center flex-shrink-0"><TargetIcon /></div>
            <span className="text-[13.5px] font-semibold text-slate-900">Tỷ lệ tiết kiệm</span>
          </div>
          <div className="relative w-[128px] h-[128px] my-1 mb-3.5">
            <svg viewBox="0 0 148 148" className="w-full h-full -rotate-90">
              <defs>
                <linearGradient id="savingsRingGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#10b981" />
                  <stop offset="100%" stopColor="#f59e0b" />
                </linearGradient>
              </defs>
              <circle cx="74" cy="74" r="62" fill="none" stroke="#e2e8f0" strokeWidth="12" />
              <circle cx="74" cy="74" r="62" fill="none" stroke="url(#savingsRingGrad)" strokeWidth="12" strokeLinecap="round"
                strokeDasharray="389.6" strokeDashoffset={389.6 - (389.6 * ringPct) / 100} />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-[26px] font-extrabold tracking-tight text-slate-900">{savingsRate}%</span>
              <span className="text-[9.5px] text-slate-400 uppercase tracking-wide mt-0.5">Tiết kiệm</span>
            </div>
          </div>
          <div className="flex items-center justify-center gap-4 mb-3">
            <span className="flex items-center gap-1.5 text-[12px] text-slate-500"><span className="w-2 h-2 rounded-full bg-emerald-500" />Đã tiết kiệm</span>
            <span className="flex items-center gap-1.5 text-[12px] text-slate-500"><span className="w-2 h-2 rounded-full bg-amber-500" />Đã chi tiêu</span>
          </div>
          <p className="text-[12.5px] font-semibold text-slate-900">
            {savingsRate >= 20 ? 'Tiết kiệm tốt' : savingsRate >= 0 ? 'Thu chi cân bằng' : 'Đang bội chi'}
          </p>
          <p className="text-[11px] text-slate-400 mt-0.5">Chỉ số sức khỏe tài chính tổng thể</p>
        </div>
      </div>

      {/* BOTTOM CARD ROW */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-[18px]">

        {/* Budget health score (was Wealth Score) */}
        <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px] flex flex-col min-w-0">
          <div className="flex items-start justify-between mb-1">
            <div>
              <span className="text-[13.5px] font-semibold text-slate-900 block mb-2">Điểm sức khỏe ngân sách</span>
              <div className="flex items-baseline gap-2">
                <span className="text-[30px] font-extrabold tracking-tight text-slate-900">{healthScore ?? '—'}</span>
                {healthTier && (
                  <span className={`text-[11px] font-bold px-2.5 py-[3px] rounded-full ${healthTier === 'Tốt' ? 'text-emerald-600 bg-emerald-50' : healthTier === 'Ổn' ? 'text-amber-600 bg-amber-50' : 'text-red-600 bg-red-50'}`}>
                    {healthTier}
                  </span>
                )}
              </div>
            </div>
            <span className="text-[11.5px] text-slate-400 mt-1">{onTrackCount}/{budgetHealth.length} trong hạn mức</span>
          </div>

          {budgetHealth.length === 0 ? (
            <p className="text-slate-400 text-[12.5px] my-6">Chưa có ngân sách nào cho {monthLabel(period).toLowerCase()}.</p>
          ) : (
            <div className="flex items-end gap-1.5 h-[54px] my-[18px]" role="img" aria-label="Mức sử dụng ngân sách theo danh mục">
              {budgetHealth.map(b => {
                const healthy = b.pct < 90;
                const barH = Math.max(8, 100 - Math.min(b.pct, 100));
                return (
                  <div key={b.id} className={`flex-1 rounded-t-[4px] rounded-b-[2px] ${healthy ? 'bg-emerald-500' : 'bg-slate-100'}`}
                    style={{ height: `${barH}%` }} title={`${b.category_name} — đã dùng ${b.pct}%`} />
                );
              })}
            </div>
          )}

          <div className="flex gap-6 pt-3.5 border-t border-slate-100">
            <div className="flex items-center gap-2">
              <div className="w-[26px] h-[26px] rounded-lg bg-slate-50 text-slate-400 flex items-center justify-center flex-shrink-0"><ChartIcon /></div>
              <div className="flex flex-col"><span className="text-[13px] font-bold text-slate-900">{avgUsedPct}%</span><span className="text-[10.5px] text-slate-400">Trung bình đã dùng</span></div>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-[26px] h-[26px] rounded-lg bg-slate-50 text-slate-400 flex items-center justify-center flex-shrink-0"><CheckCircleIcon /></div>
              <div className="flex flex-col"><span className="text-[13px] font-bold text-slate-900">{onTrackCount}/{budgetHealth.length || 0}</span><span className="text-[10.5px] text-slate-400">Ngân sách trong hạn mức</span></div>
            </div>
          </div>
        </div>

        {/* Cash flow */}
        <div className="bg-white border border-slate-100 shadow-sm rounded-[20px] p-[18px] flex flex-col min-w-0">
          <div className="flex items-start justify-between mb-1">
            <div>
              <span className="text-[13.5px] font-semibold text-slate-900 block mb-2">Dòng tiền</span>
              <div className="flex items-baseline gap-2">
                <span className={`text-[30px] font-extrabold tracking-tight ${balance >= 0 ? 'text-slate-900' : 'text-red-600'}`}>{fmt(balance)}</span>
                <span className={`text-[11px] font-bold px-2.5 py-[3px] rounded-full ${balance >= 0 ? 'text-emerald-600 bg-emerald-50' : 'text-red-600 bg-red-50'}`}>
                  {balance >= 0 ? 'Dương' : 'Âm'}
                </span>
              </div>
            </div>
            <span className="text-[11.5px] text-slate-400 mt-1">Chênh lệch thu – chi</span>
          </div>

          <div className="flex flex-col gap-3.5 my-[18px]">
            <div>
              <div className="flex justify-between text-[12px] mb-1.5">
                <span className="flex items-center gap-1.5 text-slate-500 font-semibold"><ArrowUpIcon />Thu</span>
                <span className="text-slate-900 font-bold">{fmtCompact(totalIncome)}</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 overflow-hidden"><div className="h-full rounded-full bg-emerald-600" style={{ width: `${(totalIncome / maxFlow) * 100}%` }} /></div>
            </div>
            <div>
              <div className="flex justify-between text-[12px] mb-1.5">
                <span className="flex items-center gap-1.5 text-slate-500 font-semibold"><ArrowDownIcon />Chi</span>
                <span className="text-slate-900 font-bold">{fmtCompact(totalExpense)}</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 overflow-hidden"><div className="h-full rounded-full bg-amber-500" style={{ width: `${(totalExpense / maxFlow) * 100}%` }} /></div>
            </div>
          </div>

          <div className="flex gap-6 pt-3.5 border-t border-slate-100">
            <div className="flex items-center gap-2">
              <div className="w-[26px] h-[26px] rounded-lg bg-slate-50 text-slate-400 flex items-center justify-center flex-shrink-0"><TrendUpIcon /></div>
              <div className="flex flex-col"><span className="text-[13px] font-bold text-slate-900">{fmtCompact(avgIncome)}</span><span className="text-[10.5px] text-slate-400">TB thu nhập/tháng</span></div>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-[26px] h-[26px] rounded-lg bg-slate-50 text-slate-400 flex items-center justify-center flex-shrink-0"><WalletIcon /></div>
              <div className="flex flex-col"><span className="text-[13px] font-bold text-slate-900">{fmtCompact(avgExpense)}</span><span className="text-[10.5px] text-slate-400">TB chi tiêu/tháng</span></div>
            </div>
          </div>
        </div>
      </div>

      {recurring.length > 0 && (
        <RecurringCard items={recurring} onConfirm={handleConfirmRecurring} onDismiss={handleDismissRecurring} />
      )}

      {goals.length > 0 && (
        <p className="text-center text-[11.5px] text-slate-400">
          Bạn đang theo dõi {goals.length} mục tiêu tiết kiệm — <button onClick={() => router.push('/user/goals')} className="text-emerald-600 hover:underline">xem chi tiết</button>
        </p>
      )}
    </div>
  );
}
