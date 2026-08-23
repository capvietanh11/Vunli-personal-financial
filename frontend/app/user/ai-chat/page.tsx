"use client";

import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Bot, Check, Mic, Paperclip, Target, ThumbsDown, ThumbsUp, Volume2, VolumeX } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import {
  type BudgetCard, type Category, type ChartData, type CsvImportConfirmRow, type CsvImportPreview,
  type DashboardSummary, type GoalSimulation, type OcrScanResult, type Proposal,
  type TransactionDetail, type TransactionListData, type UserInputRequest,
  type WebCitation, apiGetMe, approveProposal, clearChatHistory, confirmCsvImport, confirmOcrScan, getProposal,
  listCategories, listChatHistory, previewCsvImport, previewOcrScan, rejectProposal, sendChatMessage,
  setMessageFeedback,
} from '@/lib/api';
import { useConfirm } from '@/components/ConfirmDialog';

// Web Speech API isn't in TypeScript's default DOM lib — minimal shape for what we
// actually use (Chrome/Edge only; feature-detected at runtime, never assumed present).
interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: { results: { [i: number]: { [j: number]: { transcript: string } }; length: number } }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}
interface WindowWithSpeech extends Window {
  webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  SpeechRecognition?: new () => SpeechRecognitionLike;
}

interface Message {
  id: number;
  role: 'user' | 'ai';
  text: string;
  messageId?: number;
  feedback?: 'up' | 'down';
  proposalId?: number;
  proposalStatus?: 'approved' | 'rejected';
  userInputRequest?: UserInputRequest;
  chartData?: ChartData;
  dashboardData?: DashboardSummary;
  budgetCard?: BudgetCard;
  goalSimulation?: GoalSimulation;
  transactionList?: TransactionListData;
  transactionDetail?: TransactionDetail;
  suggestedReplies?: string[];
  citations?: WebCitation[];
  ocrResult?: OcrScanResult;
  csvPreview?: CsvImportPreview;
}

const fmtVnd = (n: number) => n.toLocaleString('vi-VN') + 'đ';

const faviconUrl = (url: string) => {
  try {
    return `https://www.google.com/s2/favicons?sz=32&domain=${new URL(url).hostname}`;
  } catch {
    return null;
  }
};

const citationKey = (c: WebCitation) => `${c.title}-${c.url}`;

const TIER_LABEL: Record<WebCitation['source_tier'], string> = {
  official: 'Chính thức', academic: 'Học thuật', nonprofit: 'Phi lợi nhuận',
  standard: 'Web', internal: 'Tài liệu nội bộ',
};

function SourcesPanel({ citations, collapsed, onToggle }: { citations: WebCitation[]; collapsed: boolean; onToggle: () => void }) {
  if (collapsed) {
    return (
      <button onClick={onToggle} title="Mở bảng nguồn tham khảo"
        className="w-11 flex-shrink-0 border-l border-slate-100 bg-white flex flex-col items-center pt-4 gap-1.5 hover:bg-slate-50 transition-fast">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
        <span className="text-[10px] font-bold text-slate-400">{citations.length}</span>
      </button>
    );
  }

  return (
    <div className="w-72 flex-shrink-0 border-l border-slate-100 bg-white flex flex-col">
      <div className="p-4 border-b border-slate-100 flex items-center justify-between flex-shrink-0">
        <span className="text-sm font-semibold text-slate-900">Nguồn tham khảo</span>
        <button onClick={onToggle} title="Thu gọn" className="text-slate-400 hover:text-slate-600 transition-fast">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 18l6-6-6-6" /></svg>
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {citations.map(c => {
          const favicon = c.url ? faviconUrl(c.url) : null;
          const content = (
            <>
              <div className="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center flex-shrink-0 overflow-hidden">
                {favicon ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={favicon} alt="" className="w-5 h-5" />
                ) : (
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-slate-400"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" /><polyline points="14 2 14 8 20 8" /></svg>
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-[12.5px] font-medium text-slate-900 truncate">{c.title}</p>
                <p className="text-[11px] text-slate-400 truncate">{TIER_LABEL[c.source_tier]}{c.url ? ` · ${new URL(c.url).hostname.replace('www.', '')}` : ''}</p>
              </div>
            </>
          );
          const rowClass = "flex items-center gap-2.5 rounded-xl border border-slate-200 bg-white p-2 shadow-sm transition-fast";
          return c.url ? (
            <a key={citationKey(c)} href={c.url} target="_blank" rel="noreferrer" title={c.cited_text ?? c.title}
              className={`${rowClass} hover:border-emerald-300 hover:shadow`}>
              {content}
            </a>
          ) : (
            <div key={citationKey(c)} title={c.cited_text ?? c.title} className={rowClass}>
              {content}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function MiniChart({ chart }: { chart: ChartData }) {
  if (chart.chart_type === 'pie') {
    return (
      <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[340px]">
        <p className="text-xs font-semibold text-slate-900 mb-2">{chart.title}</p>
        <ResponsiveContainer width="100%" height={160}>
          <PieChart>
            <Pie data={chart.data} cx="50%" cy="50%" outerRadius={65} dataKey="value" nameKey="label" paddingAngle={3}>
              {chart.data.map((d, i) => <Cell key={i} fill={d.color ?? '#94a3b8'} stroke="none" />)}
            </Pie>
            <Tooltip formatter={(v) => fmtVnd(Number(v))} />
          </PieChart>
        </ResponsiveContainer>
        <div className="grid grid-cols-2 gap-1 mt-1">
          {chart.data.map(d => (
            <div key={d.label} className="flex items-center justify-between text-xs p-1 rounded-lg gap-1.5">
              <span className="flex items-center gap-1.5 text-slate-600 truncate">
                <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: d.color ?? '#94a3b8' }} />
                {d.label}
              </span>
              <span className="font-mono font-semibold text-slate-700 flex-shrink-0">{fmtVnd(d.value ?? 0)}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (chart.chart_type === 'line') {
    return (
      <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[380px]">
        <p className="text-xs font-semibold text-slate-900 mb-2">{chart.title}</p>
        <ResponsiveContainer width="100%" height={180}>
          <LineChart data={chart.data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
            <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
            <YAxis tickFormatter={v => `${Number(v) / 1e6}tr`} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} width={36} />
            <Tooltip formatter={(v) => fmtVnd(Number(v))} />
            <Line type="monotone" dataKey="value" name="Giá trị" stroke="#10b981" strokeWidth={2} dot={{ r: 3, fill: '#10b981', strokeWidth: 0 }} activeDot={{ r: 5 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }

  const isGoalChart = chart.data.some(d => d.target !== null && d.target !== undefined);
  const isFlowChart = !isGoalChart && chart.data.some(d => d.income !== null || d.expense !== null);
  const barData = isGoalChart
    ? chart.data.map(d => ({ ...d, remaining: Math.max((d.target ?? 0) - (d.value ?? 0), 0) }))
    : chart.data;

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[380px]">
      <div className="flex items-center justify-between mb-2">
        <p className="text-xs font-semibold text-slate-900">{chart.title}</p>
        <div className="flex items-center gap-3">
          {isGoalChart ? (
            <>
              <span className="flex items-center gap-1 text-[10px] text-slate-500"><span className="w-2 h-2 rounded-full bg-emerald-500" />Đã tiết kiệm</span>
              <span className="flex items-center gap-1 text-[10px] text-slate-500"><span className="w-2 h-2 rounded-full bg-slate-200" />Còn thiếu</span>
            </>
          ) : isFlowChart ? (
            <>
              <span className="flex items-center gap-1 text-[10px] text-slate-500"><span className="w-2 h-2 rounded-full bg-emerald-500" />Thu nhập</span>
              <span className="flex items-center gap-1 text-[10px] text-slate-500"><span className="w-2 h-2 rounded-full bg-red-400" />Chi tiêu</span>
            </>
          ) : null}
        </div>
      </div>
      <ResponsiveContainer width="100%" height={180}>
        <BarChart data={barData} barCategoryGap="30%">
          <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={v => `${Number(v) / 1e6}tr`} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} width={36} />
          <Tooltip formatter={(v) => fmtVnd(Number(v))} />
          {isGoalChart ? (
            <>
              <Bar dataKey="value" name="Đã tiết kiệm" stackId="goal" fill="#10b981" />
              <Bar dataKey="remaining" name="Còn thiếu" stackId="goal" fill="#e2e8f0" radius={[4, 4, 0, 0]} />
            </>
          ) : isFlowChart ? (
            <>
              <Bar dataKey="income" name="Thu nhập" fill="#10b981" radius={[4, 4, 0, 0]} />
              <Bar dataKey="expense" name="Chi tiêu" fill="#f87171" radius={[4, 4, 0, 0]} />
            </>
          ) : (
            <Bar dataKey="value" name="Giá trị" fill="#10b981" radius={[4, 4, 0, 0]} />
          )}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function MiniDashboard({ data }: { data: DashboardSummary }) {
  const overBudget = data.budget.over_limit > 0;
  const goalsPct = data.goals.total_target > 0 ? Math.round((data.goals.total_saved / data.goals.total_target) * 100) : null;

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[380px]">
      <p className="text-xs font-semibold text-slate-900 mb-3">Tổng quan tháng {data.period}</p>
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-xl bg-emerald-50 p-2.5">
          <p className="text-[10px] text-emerald-700 font-medium mb-0.5">Thu nhập</p>
          <p className="text-sm font-bold text-emerald-700 font-mono">{fmtVnd(data.income)}</p>
        </div>
        <div className="rounded-xl bg-red-50 p-2.5">
          <p className="text-[10px] text-red-600 font-medium mb-0.5">Chi tiêu</p>
          <p className="text-sm font-bold text-red-600 font-mono">{fmtVnd(data.expense)}</p>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Số dư</p>
          <p className={`text-sm font-bold font-mono ${data.balance >= 0 ? 'text-slate-900' : 'text-red-600'}`}>{fmtVnd(data.balance)}</p>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Tỉ lệ tiết kiệm</p>
          <p className="text-sm font-bold text-slate-900 font-mono">{data.savings_rate !== null ? `${data.savings_rate}%` : '—'}</p>
        </div>
      </div>
      {(data.top_category || data.budget.total > 0 || data.goals.count > 0) && (
        <div className="mt-2.5 pt-2.5 border-t border-slate-100 space-y-1.5 text-xs text-slate-600">
          {data.top_category && (
            <div className="flex items-center justify-between gap-2">
              <span className="flex-shrink-0">Chi nhiều nhất</span>
              <span className="font-medium text-slate-800 truncate">{data.top_category.name} · {fmtVnd(data.top_category.amount)}</span>
            </div>
          )}
          {data.budget.total > 0 && (
            <div className="flex items-center justify-between gap-2">
              <span className="flex-shrink-0">Ngân sách</span>
              <span className={`font-medium ${overBudget ? 'text-red-600' : 'text-slate-800'}`}>
                {overBudget ? `${data.budget.over_limit}/${data.budget.total} vượt hạn mức` : `${data.budget.total} danh mục trong tầm kiểm soát`}
              </span>
            </div>
          )}
          {data.goals.count > 0 && (
            <div className="flex items-center justify-between gap-2">
              <span className="flex-shrink-0">Mục tiêu tiết kiệm</span>
              <span className="font-medium text-slate-800">{data.goals.count} mục tiêu · {goalsPct}%</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function MiniBudgetCard({ card }: { card: BudgetCard }) {
  const overLimit = card.remaining < 0;
  const pct = card.limit > 0 ? Math.min(100, Math.round((card.spent / card.limit) * 100)) : 0;

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[320px]">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full flex items-center justify-center text-lg flex-shrink-0" style={{ background: `${card.color}1a` }}>
          {card.icon || '💰'}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-slate-900 truncate">{card.category}</p>
          <p className="text-xs text-slate-500">Đã chi {fmtVnd(card.spent)}/{fmtVnd(card.limit)}</p>
        </div>
      </div>
      <div className="mt-2 h-1.5 rounded-full bg-slate-100 overflow-hidden">
        <div className={`h-full rounded-full ${overLimit ? 'bg-red-500' : 'bg-emerald-500'}`} style={{ width: `${pct}%` }} />
      </div>
      <div className="mt-3 grid grid-cols-2 gap-2">
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Còn lại</p>
          <p className={`text-sm font-bold font-mono ${overLimit ? 'text-red-600' : 'text-slate-900'}`}>{fmtVnd(card.remaining)}</p>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Chi cho</p>
          <p className="text-sm font-bold text-slate-900 font-mono">{card.days_left} ngày nữa</p>
        </div>
      </div>
    </div>
  );
}

function MiniGoalSimulation({ data }: { data: GoalSimulation }) {
  const positive = data.extra_monthly_savings >= 0;

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[380px]">
      <p className="text-xs font-semibold text-slate-900 mb-2">Mô phỏng what-if</p>
      <div className="grid grid-cols-2 gap-2 mb-3">
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Số dư hiện tại</p>
          <p className="text-sm font-bold text-slate-900 font-mono">{fmtVnd(data.current_net)}/th</p>
        </div>
        <div className={`rounded-xl p-2.5 ${positive ? 'bg-emerald-50' : 'bg-red-50'}`}>
          <p className={`text-[10px] font-medium mb-0.5 ${positive ? 'text-emerald-700' : 'text-red-600'}`}>Số dư mới</p>
          <p className={`text-sm font-bold font-mono ${positive ? 'text-emerald-700' : 'text-red-600'}`}>{fmtVnd(data.new_net)}/th</p>
        </div>
      </div>
      {data.projections.length > 0 && (
        <div className="space-y-3">
          {data.projections.map((p, i) => {
            const pct = p.target_amount > 0 ? Math.min(100, Math.round((p.saved_amount / p.target_amount) * 100)) : 0;
            return (
              <div key={p.goal_name} className={i > 0 ? 'pt-3 border-t border-slate-100' : ''}>
                <div className="flex items-center justify-between mb-1.5 gap-2">
                  <span className="text-xs font-medium text-slate-800 truncate flex items-center gap-1.5">
                    <span>{p.icon}</span>{p.goal_name}
                  </span>
                  <span className="text-[10px] text-slate-500 flex-shrink-0">
                    {p.months_needed !== null ? `~${p.months_needed} tháng nữa` : 'chưa rút ngắn được'}
                  </span>
                </div>
                <ResponsiveContainer width="100%" height={70}>
                  <BarChart data={p.timeline} barCategoryGap="20%">
                    <XAxis dataKey="month" tick={{ fontSize: 9, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <Tooltip formatter={(v) => fmtVnd(Number(v))} />
                    <Bar dataKey="projected_saved" fill="#10b981" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
                <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden mt-1.5">
                  <div className="h-full rounded-full bg-emerald-500" style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function MiniTransactionList({ data, onPick }: { data: TransactionListData; onPick: (text: string) => void }) {
  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[420px]">
      <p className="text-xs font-semibold text-slate-900 mb-2">Danh sách giao dịch</p>
      <div className="space-y-1">
        {data.transactions.map(tx => (
          <button key={tx.code} onClick={() => onPick(`Xem chi tiết giao dịch ${tx.code}`)}
            className="w-full flex items-center gap-2.5 p-2 rounded-xl hover:bg-slate-50 transition-fast text-left">
            <span className="flex-shrink-0 px-1.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-[10px] font-mono font-bold">{tx.code}</span>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-slate-900 truncate">{tx.description}</p>
              <p className="text-[10px] text-slate-400">{tx.tx_date} · {tx.category_name ?? 'Khác'}</p>
            </div>
            <span className={`text-xs font-mono font-semibold flex-shrink-0 ${tx.type === 'thu' ? 'text-emerald-600' : 'text-slate-700'}`}>
              {tx.type === 'thu' ? '+' : ''}{fmtVnd(tx.amount)}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

const TX_SOURCE_LABEL: Record<string, string> = { manual: 'Nhập tay', csv_import: 'Import CSV', ocr: 'OCR hóa đơn', ai_agent: 'AI agent' };

function MiniTransactionDetail({ data }: { data: TransactionDetail }) {
  const isIncome = data.type === 'thu';
  const statusLabel = data.status === 'hoan_thanh' ? 'Hoàn thành' : 'Chờ xử lý';

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[380px]">
      <div className="flex items-center justify-between mb-3">
        <span className="px-1.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-[10px] font-mono font-bold">{data.code}</span>
        <span className="text-[10px] text-slate-400">{statusLabel}</span>
      </div>
      <p className="text-sm font-semibold text-slate-900">{data.description}</p>
      <p className={`text-lg font-bold font-mono mt-1 ${isIncome ? 'text-emerald-600' : 'text-slate-900'}`}>
        {isIncome ? '+' : ''}{fmtVnd(data.amount)}
      </p>
      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Ngày</p>
          <p className="font-semibold text-slate-900">{data.tx_date}</p>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Danh mục</p>
          <p className="font-semibold text-slate-900 truncate">{data.category_name ?? 'Khác'}</p>
        </div>
        {data.payment_method && (
          <div className="rounded-xl bg-slate-50 p-2.5">
            <p className="text-[10px] text-slate-500 font-medium mb-0.5">Phương thức</p>
            <p className="font-semibold text-slate-900 truncate">{data.payment_method}</p>
          </div>
        )}
        <div className="rounded-xl bg-slate-50 p-2.5">
          <p className="text-[10px] text-slate-500 font-medium mb-0.5">Nguồn</p>
          <p className="font-semibold text-slate-900 truncate">{TX_SOURCE_LABEL[data.source] ?? data.source}</p>
        </div>
      </div>
      {data.note && <p className="text-xs text-slate-500 mt-2 italic">Ghi chú: {data.note}</p>}
    </div>
  );
}

const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(/,/g, ''));
const todayIso = () => new Date().toISOString().slice(0, 10);

function MiniOcrConfirm({ result, categories }: { result: OcrScanResult; categories: Category[] }) {
  const [form, setForm] = useState({
    description: result.description || '',
    tx_date: result.tx_date || todayIso(),
    amount: result.amount ? result.amount.toLocaleString('vi-VN') : '',
    category_id: result.suggested_category_id,
  });
  const [stage, setStage] = useState<'review' | 'saving' | 'done'>('review');
  const [error, setError] = useState('');

  const handleConfirm = async () => {
    const amount = parseAmount(form.amount);
    if (!form.description.trim() || !amount) { setError('Vui lòng nhập đầy đủ mô tả và số tiền.'); return; }
    setStage('saving');
    setError('');
    try {
      await confirmOcrScan({ tx_date: form.tx_date, description: form.description.trim(), type: 'chi', amount, category_id: form.category_id });
      setStage('done');
    } catch {
      setError('Không thể lưu giao dịch. Vui lòng thử lại.');
      setStage('review');
    }
  };

  if (stage === 'done') {
    return (
      <div className="mt-2 flex items-center gap-2 bg-emerald-50 border border-emerald-200 rounded-2xl p-3 w-full max-w-[360px]">
        <Check className="w-4 h-4 text-emerald-600 flex-shrink-0" />
        <p className="text-sm text-emerald-700 font-medium">Đã lưu giao dịch &quot;{form.description}&quot; ({fmtVnd(parseAmount(form.amount))}).</p>
      </div>
    );
  }

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[360px]">
      <p className="text-xs font-semibold text-slate-900 mb-3">Thông tin nhận dạng từ hóa đơn</p>
      <div className="space-y-2">
        <input type="text" value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))}
          placeholder="Mô tả giao dịch"
          className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
        <div className="grid grid-cols-2 gap-2">
          <input type="date" value={form.tx_date} onChange={e => setForm(f => ({ ...f, tx_date: e.target.value }))}
            className="px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
          <input type="text" value={form.amount} onChange={e => setForm(f => ({ ...f, amount: e.target.value }))}
            placeholder="Số tiền"
            className="px-3 py-2 rounded-lg border border-slate-200 text-sm text-right font-mono focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500" />
        </div>
        <select value={form.category_id ?? ''} onChange={e => setForm(f => ({ ...f, category_id: e.target.value ? Number(e.target.value) : null }))}
          className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500">
          <option value="">Chọn danh mục</option>
          {categories.map(c => <option key={c.id} value={c.id}>{c.icon} {c.name}</option>)}
        </select>
      </div>
      {error && <p className="text-xs text-red-500 mt-2">{error}</p>}
      <button onClick={handleConfirm} disabled={stage === 'saving'}
        className="w-full mt-3 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
        {stage === 'saving' ? 'Đang lưu...' : 'Xác nhận lưu'}
      </button>
    </div>
  );
}

function MiniCsvConfirm({ preview }: { preview: CsvImportPreview }) {
  const [stage, setStage] = useState<'review' | 'saving' | 'done'>('review');
  const [error, setError] = useState('');
  const [imported, setImported] = useState(0);
  const [recurringDetected, setRecurringDetected] = useState(0);
  const validRows = preview.rows.filter(r => r.valid);

  const handleConfirm = async () => {
    setStage('saving');
    setError('');
    try {
      const rows: CsvImportConfirmRow[] = validRows.map(r => ({
        tx_date: r.tx_date!, description: r.description!, type: r.type!, amount: r.amount!,
        category_id: r.matched_category_id ?? r.suggested_category_id ?? null,
      }));
      const result = await confirmCsvImport(rows);
      setImported(result.imported);
      setRecurringDetected(result.recurring_detected);
      setStage('done');
    } catch {
      setError('Không thể import file. Vui lòng thử lại.');
      setStage('review');
    }
  };

  if (stage === 'done') {
    return (
      <div className="mt-2 flex flex-col gap-1.5 bg-emerald-50 border border-emerald-200 rounded-2xl p-3 w-full max-w-[360px]">
        <div className="flex items-center gap-2">
          <Check className="w-4 h-4 text-emerald-600 flex-shrink-0" />
          <p className="text-sm text-emerald-700 font-medium">Đã import {imported} giao dịch thành công.</p>
        </div>
        {recurringDetected > 0 && (
          <p className="text-xs text-emerald-700 pl-6">
            Phát hiện {recurringDetected} giao dịch định kỳ mới — xem và xác nhận ở thẻ &quot;Giao dịch định kỳ&quot; trên Tổng quan.
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[360px]">
      <p className="text-xs font-semibold text-slate-900 mb-3">Xem trước file sao kê</p>
      <div className="grid grid-cols-3 gap-2 mb-3">
        <div className="text-center p-2 rounded-lg bg-slate-50"><p className="text-lg font-bold text-slate-900">{preview.total}</p><p className="text-[10px] text-slate-400">Tổng dòng</p></div>
        <div className="text-center p-2 rounded-lg bg-emerald-50"><p className="text-lg font-bold text-emerald-600">{preview.valid_count}</p><p className="text-[10px] text-slate-400">Hợp lệ</p></div>
        <div className="text-center p-2 rounded-lg bg-red-50"><p className="text-lg font-bold text-red-500">{preview.invalid_count}</p><p className="text-[10px] text-slate-400">Lỗi</p></div>
      </div>
      {validRows.length > 0 && (
        <div className="max-h-40 overflow-y-auto space-y-1 mb-3">
          {validRows.slice(0, 5).map(r => (
            <div key={r.row_number} className="flex justify-between gap-2 text-xs px-2 py-1.5 rounded-lg bg-slate-50">
              <span className="truncate text-slate-600">{r.description}</span>
              <span className="font-mono font-medium text-slate-800 flex-shrink-0">{fmtVnd(Math.abs(r.amount ?? 0))}</span>
            </div>
          ))}
          {validRows.length > 5 && <p className="text-[11px] text-slate-400 text-center pt-1">+ {validRows.length - 5} giao dịch khác</p>}
        </div>
      )}
      {error && <p className="text-xs text-red-500 mb-2">{error}</p>}
      <button onClick={handleConfirm} disabled={stage === 'saving' || validRows.length === 0}
        className="w-full py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">
        {stage === 'saving' ? 'Đang import...' : `Xác nhận import ${validRows.length} giao dịch`}
      </button>
    </div>
  );
}

function SuggestionChips({ suggestions, onPick }: { suggestions: string[]; onPick: (text: string) => void }) {
  return (
    <div className="mt-2 flex flex-col items-end gap-1.5">
      {suggestions.map(s => (
        <button key={s} onClick={() => onPick(s)}
          className="px-3 py-1.5 rounded-full border border-emerald-200 bg-emerald-50 text-xs font-medium text-emerald-700 hover:bg-emerald-100 transition-fast">
          {s}
        </button>
      ))}
    </div>
  );
}

const WEEKDAY_LABELS_VI = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];

function toIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function MiniDatePicker({ onSelect }: { onSelect: (isoDate: string) => void }) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const [viewDate, setViewDate] = useState(new Date(today.getFullYear(), today.getMonth(), 1));
  const [selected, setSelected] = useState<Date | null>(null);

  const year = viewDate.getFullYear();
  const month = viewDate.getMonth();
  const firstDayOfWeek = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const daysInPrevMonth = new Date(year, month, 0).getDate();

  const cells: { day: number; inMonth: boolean; date: Date }[] = [];
  for (let i = firstDayOfWeek - 1; i >= 0; i--) {
    cells.push({ day: daysInPrevMonth - i, inMonth: false, date: new Date(year, month - 1, daysInPrevMonth - i) });
  }
  for (let d = 1; d <= daysInMonth; d++) {
    cells.push({ day: d, inMonth: true, date: new Date(year, month, d) });
  }
  let trailing = 1;
  while (cells.length % 7 !== 0) {
    cells.push({ day: trailing, inMonth: false, date: new Date(year, month + 1, trailing) });
    trailing++;
  }

  return (
    <div className="mt-2 bg-white border border-slate-100 rounded-2xl shadow-sm p-4 w-full max-w-[300px]">
      <div className="flex items-center justify-between mb-3">
        <button type="button" onClick={() => setViewDate(new Date(year, month - 1, 1))}
          className="w-7 h-7 rounded-lg hover:bg-slate-50 flex items-center justify-center text-slate-400 hover:text-slate-700 transition-fast">‹</button>
        <span className="text-sm font-semibold text-slate-900">Tháng {month + 1}/{year}</span>
        <button type="button" onClick={() => setViewDate(new Date(year, month + 1, 1))}
          className="w-7 h-7 rounded-lg hover:bg-slate-50 flex items-center justify-center text-slate-400 hover:text-slate-700 transition-fast">›</button>
      </div>
      <div className="grid grid-cols-7 gap-1 mb-1">
        {WEEKDAY_LABELS_VI.map(w => (
          <div key={w} className="text-center text-[10px] font-semibold text-slate-400 py-1">{w}</div>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {cells.map((c, i) => {
          const disabled = !c.inMonth || c.date < today;
          const isSelected = selected !== null && c.date.toDateString() === selected.toDateString();
          return (
            <button key={i} type="button" disabled={disabled} onClick={() => setSelected(c.date)}
              className={`h-8 rounded-full text-xs flex items-center justify-center transition-fast ${
                isSelected
                  ? 'bg-emerald-600 text-white font-semibold'
                  : disabled
                    ? 'text-slate-300 cursor-not-allowed'
                    : 'text-slate-700 hover:bg-emerald-50'
              }`}>
              {c.day}
            </button>
          );
        })}
      </div>
      <button type="button" disabled={!selected} onClick={() => selected && onSelect(toIsoDate(selected))}
        className="mt-3 w-full py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-40 disabled:hover:bg-emerald-600">
        Chọn ngày
      </button>
    </div>
  );
}

function MiniChoiceInput({ options, onSelect }: { options: string[]; onSelect: (choice: string) => void }) {
  return (
    <div className="mt-2 flex flex-wrap gap-2">
      {options.map(opt => (
        <button key={opt} type="button" onClick={() => onSelect(opt)}
          className="px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm text-slate-700 hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-700 transition-fast">
          {opt}
        </button>
      ))}
    </div>
  );
}

function MiniAmountInput({ onSubmit }: { onSubmit: (text: string) => void }) {
  const [value, setValue] = useState('');
  const digits = value.replace(/[^\d]/g, '');
  const amount = digits ? Number(digits) : 0;

  return (
    <div className="mt-2 flex gap-2">
      <input type="text" inputMode="numeric" value={value} onChange={e => setValue(e.target.value)}
        placeholder="Nhập số tiền (VND)"
        className="flex-1 px-3.5 py-2 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 transition-fast" />
      <button type="button" disabled={!amount} onClick={() => onSubmit(`${amount.toLocaleString('vi-VN')}đ`)}
        className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-40">
        Gửi
      </button>
    </div>
  );
}

function MiniConfirmInput({ onAnswer }: { onAnswer: (answer: string) => void }) {
  return (
    <div className="mt-2 flex gap-2">
      <button type="button" onClick={() => onAnswer('Đồng ý')}
        className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">
        Đồng ý
      </button>
      <button type="button" onClick={() => onAnswer('Không')}
        className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast">
        Không
      </button>
    </div>
  );
}

function MiniUserInput({ req, onAnswer }: { req: UserInputRequest; onAnswer: (text: string) => void }) {
  switch (req.input_type) {
    case 'date':
      return <MiniDatePicker onSelect={iso => onAnswer(`Ngày đã chọn: ${iso}`)} />;
    case 'choice':
      return <MiniChoiceInput options={req.options ?? []} onSelect={onAnswer} />;
    case 'amount':
      return <MiniAmountInput onSubmit={onAnswer} />;
    case 'confirm':
      return <MiniConfirmInput onAnswer={onAnswer} />;
  }
}

interface HITLModalProps {
  proposalId: number;
  onClose: () => void;
  onResolved: (approval: 'approved' | 'rejected') => void;
}

function HITLModal({ proposalId, onClose, onResolved }: HITLModalProps) {
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deciding, setDeciding] = useState(false);

  useEffect(() => {
    setLoading(true);
    setProposal(null);
    setError('');
    getProposal(proposalId)
      .then(fetched => {
        setProposal(fetched);
        // Covers reopening a proposal already resolved earlier (e.g. after a page
        // reload, where the chat message's local state doesn't know the outcome yet).
        if (fetched.approval === 'approved' || fetched.approval === 'rejected') {
          onResolved(fetched.approval);
        }
      })
      .catch(() => setError('Không thể tải đề xuất. Vui lòng thử lại.'))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [proposalId]);

  const decide = async (approve: boolean) => {
    setDeciding(true);
    try {
      const updated = approve ? await approveProposal(proposalId) : await rejectProposal(proposalId);
      setProposal(updated);
      onResolved(updated.approval as 'approved' | 'rejected');
    } catch {
      setError('Không thể xử lý đề xuất. Vui lòng thử lại.');
    } finally {
      setDeciding(false);
    }
  };

  if (loading) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-white rounded-2xl w-full max-w-md border border-slate-100 shadow-xl p-8 text-center text-slate-500 text-sm">
          Đang tải đề xuất...
        </div>
      </div>
    );
  }

  if (error && !proposal) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-white rounded-2xl w-full max-w-md border border-slate-100 shadow-xl p-8 text-center">
          <p className="text-red-500 text-sm mb-4">{error}</p>
          <button onClick={onClose} className="px-6 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">Đóng</button>
        </div>
      </div>
    );
  }

  if (!proposal) return null;

  if (proposal.approval !== 'pending') {
    const approved = proposal.approval === 'approved';
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-white rounded-2xl w-full max-w-md border border-slate-100 shadow-xl p-8 text-center">
          <div className={`w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-4 ${approved ? 'bg-emerald-50' : 'bg-red-50'}`}>
            {approved
              ? <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="#10b981" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
              : <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M18 6L6 18M6 6l12 12" stroke="#ef4444" strokeWidth="2.5" strokeLinecap="round"/></svg>
            }
          </div>
          <h3 className="font-semibold text-xl text-slate-900 mb-2">
            {approved ? 'Đã phê duyệt!' : 'Đã từ chối!'}
          </h3>
          <p className="text-sm text-slate-500 mb-6">
            {approved
              ? 'Đề xuất đã được áp dụng và lưu vào nhật ký.'
              : 'Đề xuất đã bị từ chối. Dữ liệu không thay đổi.'}
          </p>
          <button onClick={onClose} className="px-6 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">Đóng</button>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl w-full max-w-md border border-slate-100 shadow-xl">
        <div className="px-6 py-4 border-b border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center"><Bot className="w-4 h-4 text-emerald-600" /></div>
            <h3 className="font-semibold text-slate-900">Xác nhận đề xuất của Vunli AI</h3>
          </div>
        </div>

        <div className="p-6 space-y-4">
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-100">
            <p className="text-xs font-mono text-slate-400 uppercase tracking-wide mb-2">Hành động đề xuất</p>
            <p className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
              <Target className="w-4 h-4 text-emerald-600 flex-shrink-0" />
              {proposal.action}{proposal.category_name ? `: ${proposal.category_name}` : ''}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-center">
              <p className="text-xs text-slate-400 mb-1">Giá trị hiện tại</p>
              <p className="font-semibold text-red-500">{proposal.old_value ?? '—'}</p>
            </div>
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-center">
              <p className="text-xs text-slate-400 mb-1">Giá trị đề xuất</p>
              <p className="font-semibold text-emerald-600">{proposal.new_value ?? '—'}</p>
            </div>
          </div>

          {error && <p className="text-red-500 text-xs">{error}</p>}

          <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-50 border border-amber-200">
            <AlertTriangle className="w-4 h-4 text-amber-500 flex-shrink-0" />
            <p className="text-xs text-slate-500">Dữ liệu chỉ thay đổi sau khi bạn phê duyệt. Vunli AI không tự động thực hiện thay đổi.</p>
          </div>
        </div>

        <div className="flex gap-3 px-6 pb-5">
          <button onClick={() => decide(false)} disabled={deciding} className="flex-1 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast disabled:opacity-60">Từ chối</button>
          <button onClick={() => decide(true)} disabled={deciding} className="flex-1 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60 flex items-center justify-center gap-1.5">
            <Check className="w-4 h-4" />Phê duyệt
          </button>
        </div>
      </div>
    </div>
  );
}

function renderAiText(text: string) {
  return text.split('\n').map((line, i) => {
    if (!line.trim()) return <div key={i} className="h-1" />;
    const parts = line.split(/\*\*(.*?)\*\*/g);
    return (
      <p key={i} className="text-sm text-slate-500 leading-relaxed">
        {parts.map((part, j) => j % 2 === 1 ? <strong key={j} className="text-slate-900">{part}</strong> : part)}
      </p>
    );
  });
}

const WELCOME_MESSAGE: Message = {
  id: 0,
  role: 'ai',
  text: 'Xin chào! Tôi là **Vunli AI**, trợ lý tài chính thông minh của bạn. Tôi có thể giúp bạn phân tích chi tiêu, theo dõi ngân sách và đề xuất cách tiết kiệm. Hỏi tôi bất cứ điều gì!\n\n📎 Mẹo: bấm nút ghim cạnh ô nhập để đính kèm ảnh hóa đơn (mình tự đọc bằng OCR) hoặc file sao kê CSV/Excel/TXT ngay tại đây.',
};

const CHAT_DRAFT_STORAGE_KEY = 'finmate:chatDraft';

export default function AiChat() {
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  // Lazy-initialized from sessionStorage (never during SSR) so an unsent draft survives
  // navigating away to another page and back — the component fully unmounts on route
  // change, which would otherwise silently drop whatever the user was mid-typing.
  const [input, setInput] = useState(() =>
    typeof window === 'undefined' ? '' : sessionStorage.getItem(CHAT_DRAFT_STORAGE_KEY) ?? ''
  );
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [allCitations, setAllCitations] = useState<WebCitation[]>([]);
  const [sourcesCollapsed, setSourcesCollapsed] = useState(false);
  const [activeProposalId, setActiveProposalId] = useState<number | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [userFirstName, setUserFirstName] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const [speechSupported, setSpeechSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceMode, setVoiceMode] = useState(false);
  const [ttsSupported, setTtsSupported] = useState(false);
  const { confirm, ConfirmDialog } = useConfirm();

  useEffect(() => {
    sessionStorage.setItem(CHAT_DRAFT_STORAGE_KEY, input);
  }, [input]);

  useEffect(() => {
    listCategories('chi').then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    apiGetMe()
      .then(me => setUserFirstName(me.full_name.trim().split(/\s+/).pop() ?? ''))
      .catch(() => {});
  }, []);

  useEffect(() => {
    // Chrome/Edge only — Firefox and Safari don't implement this, so the mic button
    // only ever renders when it will actually work.
    const SpeechRecognitionCtor = (window as WindowWithSpeech).webkitSpeechRecognition
      || (window as WindowWithSpeech).SpeechRecognition;
    if (!SpeechRecognitionCtor) return;

    const recognition = new SpeechRecognitionCtor();
    recognition.lang = 'vi-VN';
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      let transcript = '';
      for (let i = 0; i < event.results.length; i++) transcript += event.results[i][0].transcript;
      setInput(transcript);
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => setListening(false);

    recognitionRef.current = recognition;
    setSpeechSupported(true);
  }, []);

  const toggleListening = () => {
    const recognition = recognitionRef.current;
    if (!recognition) return;
    if (listening) {
      recognition.stop();
      setListening(false);
      return;
    }
    setInput('');
    setListening(true);
    recognition.start();
  };

  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    setTtsSupported(true);
    // Voices load asynchronously on many mobile browsers — getVoices() returns []
    // until "voiceschanged" fires. Warming it up here means by the time the user
    // actually taps to listen, a matching voice is more likely already available.
    window.speechSynthesis.getVoices();
    window.speechSynthesis.addEventListener('voiceschanged', () => window.speechSynthesis.getVoices());
  }, []);

  const speakText = (text: string) => {
    if (!ttsSupported) return;
    const clean = text
      .replace(/```[\s\S]*?```/g, '') // code blocks aren't useful spoken aloud
      .replace(/[*_~`#>]/g, '') // markdown emphasis/heading/quote markers
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1') // [text](url) -> text
      .replace(/\n{2,}/g, '. ') // paragraph breaks -> a spoken pause
      .trim();
    if (!clean) return;
    window.speechSynthesis.cancel(); // don't overlap with a still-speaking previous reply
    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.lang = 'vi-VN';
    // Explicit voice pick — some mobile browsers stay silent if the requested lang
    // has no matching voice yet resolved, even though .lang alone "looks" set.
    const viVoice = window.speechSynthesis.getVoices().find(v => v.lang?.toLowerCase().startsWith('vi'));
    if (viVoice) utterance.voice = viVoice;
    window.speechSynthesis.speak(utterance);
  };

  const toggleVoiceMode = () => {
    setVoiceMode(v => {
      const next = !v;
      if (!next) window.speechSynthesis?.cancel();
      return next;
    });
  };

  useEffect(() => {
    listChatHistory()
      .then(rows => {
        if (rows.length > 0) {
          setMessages(rows.map(r => ({
            id: r.id, role: r.role, text: r.content, proposalId: r.proposal_id ?? undefined,
            messageId: r.id, feedback: r.feedback ?? undefined,
          })));
        }
      })
      .catch(() => {})
      .finally(() => setHistoryLoading(false));
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading, historyLoading]);

  const markProposalResolved = (proposalId: number, approval: 'approved' | 'rejected') => {
    setMessages(m => m.map(x => x.proposalId === proposalId ? { ...x, proposalStatus: approval } : x));
  };

  const handleClearHistory = async () => {
    if (!(await confirm('Xóa toàn bộ lịch sử trò chuyện với Vunli AI?'))) return;
    try {
      await clearChatHistory();
    } catch {
      // best-effort — still reset the visible thread even if the request fails
    }
    setMessages([WELCOME_MESSAGE]);
  };

  const handleFeedback = async (msg: Message, value: 'up' | 'down') => {
    if (msg.messageId === undefined) return;
    const previous = msg.feedback;
    const next = previous === value ? undefined : value;
    setMessages(m => m.map(x => x.id === msg.id ? { ...x, feedback: next } : x));
    try {
      await setMessageFeedback(msg.messageId, next ?? null);
    } catch {
      setMessages(m => m.map(x => x.id === msg.id ? { ...x, feedback: previous } : x));
    }
  };

  const sendMessage = async (text: string) => {
    if (!text.trim() || loading) return;
    const userMsg: Message = { id: Date.now(), role: 'user', text };
    setMessages(m => [...m, userMsg]);
    setInput('');
    setLoading(true);
    try {
      const { response, message_id, proposal_ids, user_input_request, chart_data, dashboard_data, budget_card, goal_simulation, transaction_list, transaction_detail, suggested_replies, citations } = await sendChatMessage(text);
      const aiMsg: Message = {
        id: Date.now() + 1,
        role: 'ai',
        text: response,
        messageId: message_id ?? undefined,
        proposalId: proposal_ids.length > 0 ? proposal_ids[0] : undefined,
        userInputRequest: user_input_request ?? undefined,
        chartData: chart_data ?? undefined,
        dashboardData: dashboard_data ?? undefined,
        budgetCard: budget_card ?? undefined,
        goalSimulation: goal_simulation ?? undefined,
        transactionList: transaction_list ?? undefined,
        transactionDetail: transaction_detail ?? undefined,
        suggestedReplies: suggested_replies.length > 0 ? suggested_replies : undefined,
        citations: citations.length > 0 ? citations : undefined,
      };
      setMessages(m => [...m, aiMsg]);
      // Sources panel reflects this answer only — replace, don't accumulate across turns.
      setAllCitations(citations);
      if (voiceMode) speakText(response);
    } catch {
      const errMsg: Message = {
        id: Date.now() + 1,
        role: 'ai',
        text: 'Xin lỗi, Vunli AI hiện không thể phản hồi. Vui lòng kiểm tra kết nối tới máy chủ và thử lại.',
      };
      setMessages(m => [...m, errMsg]);
      if (voiceMode) speakText(errMsg.text);
    } finally {
      setLoading(false);
    }
  };

  const handleFileSelected = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = ''; // allow re-selecting the same file later
    if (!file || loading) return;

    const isStatement = /\.(csv|xlsx|xls|txt)$/i.test(file.name);
    const isImage = file.type.startsWith('image/');
    if (!isStatement && !isImage) {
      setMessages(m => [...m, {
        id: Date.now(), role: 'ai',
        text: 'Chỉ hỗ trợ ảnh hóa đơn (JPG/PNG/WEBP) hoặc file sao kê CSV/Excel/TXT (.csv, .xlsx, .txt).',
      }]);
      return;
    }

    setMessages(m => [...m, { id: Date.now(), role: 'user', text: `Đã đính kèm: ${file.name}` }]);
    setLoading(true);
    try {
      if (isImage) {
        const result = await previewOcrScan(file);
        setMessages(m => [...m, result.is_receipt ? {
          id: Date.now() + 1, role: 'ai',
          text: 'Mình đã đọc được thông tin từ hóa đơn, bạn kiểm tra lại trước khi lưu nhé:',
          ocrResult: result,
        } : {
          id: Date.now() + 1, role: 'ai',
          text: 'Ảnh này có vẻ không phải là hóa đơn/biên lai thanh toán, mình không nhận dạng được giao dịch nào — bạn thử chụp/tải lại đúng ảnh hóa đơn nhé.',
        }]);
      } else {
        const preview = await previewCsvImport(file);
        setMessages(m => [...m, {
          id: Date.now() + 1, role: 'ai',
          text: `Mình đã đọc file, có ${preview.valid_count}/${preview.total} dòng hợp lệ. Bạn xem qua rồi xác nhận nhé:`,
          csvPreview: preview,
        }]);
      }
    } catch (err) {
      setMessages(m => [...m, {
        id: Date.now() + 1, role: 'ai',
        text: err instanceof Error ? err.message : 'Không thể đọc file. Vui lòng thử lại.',
      }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-full bg-slate-50">
    <div className="flex flex-col flex-1 min-w-0">
      <div className="p-5 border-b border-slate-100 bg-white flex items-center gap-3 flex-shrink-0">
        <div className="w-9 h-9 rounded-lg bg-emerald-50 flex items-center justify-center"><Bot className="w-5 h-5 text-emerald-600" /></div>
        <div className="flex-1">
          <h2 className="font-semibold text-slate-900">Vunli AI</h2>
          <p className="text-xs text-emerald-600 font-mono uppercase tracking-wide">● Đang hoạt động</p>
        </div>
        {ttsSupported && (
          <button onClick={toggleVoiceMode} title={voiceMode ? 'Tắt chế độ giọng nói — AI thôi đọc câu trả lời' : 'Bật chế độ giọng nói — AI tự đọc câu trả lời'}
            className={`text-xs font-semibold flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg transition-fast ${voiceMode ? 'text-emerald-700 bg-emerald-50 hover:bg-emerald-100' : 'text-slate-400 hover:text-slate-700 hover:bg-slate-100'}`}>
            {voiceMode ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
            Giọng nói
          </button>
        )}
        <button onClick={handleClearHistory} title="Xóa cuộc trò chuyện"
          className="text-xs font-semibold text-slate-400 hover:text-red-500 flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg hover:bg-red-50 transition-fast">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3,6 5,6 21,6"/><path d="M19,6v14a2,2 0 01-2,2H7a2,2 0 01-2-2V6m3,0V4a2,2 0 012-2h4a2,2 0 012,2v2"/></svg>
          Xóa
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {historyLoading && (
          <div className="text-center text-slate-400 text-sm py-8">Đang tải cuộc trò chuyện...</div>
        )}
        {!historyLoading && messages.map(msg => (
          <div key={msg.id} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {msg.role === 'ai' && (
              <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center flex-shrink-0 mt-0.5"><Bot className="w-4 h-4 text-emerald-600" /></div>
            )}
            <div className={`max-w-2xl ${msg.role === 'user' ? 'max-w-md' : ''}`}>
              <div className={`px-4 py-3 rounded-2xl ${msg.role === 'user' ? 'bg-emerald-600 text-white rounded-tr-md' : 'bg-white border border-slate-100 rounded-tl-md'}`}>
                {msg.role === 'ai' ? (
                  <div className="space-y-1">{renderAiText(msg.text)}</div>
                ) : (
                  <p className="text-sm text-white">{msg.text}</p>
                )}
              </div>
              {msg.role === 'ai' && (
                <p className="text-xs text-slate-400 mt-1 px-1 flex items-center gap-1">
                  <AlertTriangle className="w-3 h-3 flex-shrink-0" />
                  Thông tin mang tính hỗ trợ quản lý chi tiêu, không phải tư vấn đầu tư.
                </p>
              )}
              {msg.role === 'ai' && (ttsSupported || msg.messageId !== undefined) && (
                <div className="flex items-center gap-1 mt-1 px-1">
                  {ttsSupported && (
                    <button onClick={() => speakText(msg.text)} aria-label="Nghe câu trả lời này"
                      title="Nghe câu trả lời này — bấm trực tiếp để trình duyệt cho phép phát âm thanh"
                      className="p-1 rounded-md transition-fast text-slate-300 hover:text-emerald-600 hover:bg-emerald-50">
                      <Volume2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                  {msg.messageId !== undefined && (
                    <>
                      <button onClick={() => handleFeedback(msg, 'up')} aria-label="Câu trả lời hữu ích"
                        className={`p-1 rounded-md transition-fast ${msg.feedback === 'up' ? 'text-emerald-600 bg-emerald-50' : 'text-slate-300 hover:text-emerald-600 hover:bg-emerald-50'}`}>
                        <ThumbsUp className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => handleFeedback(msg, 'down')} aria-label="Câu trả lời chưa hữu ích"
                        className={`p-1 rounded-md transition-fast ${msg.feedback === 'down' ? 'text-red-500 bg-red-50' : 'text-slate-300 hover:text-red-500 hover:bg-red-50'}`}>
                        <ThumbsDown className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
              )}
              {msg.proposalId !== undefined && msg.proposalStatus === undefined && (
                <button onClick={() => setActiveProposalId(msg.proposalId!)}
                  className="mt-2 flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 transition-fast">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><path d="M20 6L9 17l-5-5"/></svg>
                  Xem đề xuất
                </button>
              )}
              {msg.proposalId !== undefined && msg.proposalStatus !== undefined && (
                <div className={`mt-2 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold ${
                  msg.proposalStatus === 'approved' ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'
                }`}>
                  {msg.proposalStatus === 'approved'
                    ? <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M20 6L9 17l-5-5"/></svg>
                    : <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>}
                  {msg.proposalStatus === 'approved' ? 'Đã phê duyệt' : 'Đã từ chối'}
                </div>
              )}
              {msg.userInputRequest !== undefined && !loading && msg.id === messages[messages.length - 1].id && (
                <MiniUserInput req={msg.userInputRequest} onAnswer={sendMessage} />
              )}
              {msg.chartData && <MiniChart chart={msg.chartData} />}
              {msg.dashboardData && <MiniDashboard data={msg.dashboardData} />}
              {msg.budgetCard && <MiniBudgetCard card={msg.budgetCard} />}
              {msg.goalSimulation && <MiniGoalSimulation data={msg.goalSimulation} />}
              {msg.transactionList && <MiniTransactionList data={msg.transactionList} onPick={sendMessage} />}
              {msg.transactionDetail && <MiniTransactionDetail data={msg.transactionDetail} />}
              {msg.ocrResult && <MiniOcrConfirm result={msg.ocrResult} categories={categories} />}
              {msg.csvPreview && <MiniCsvConfirm preview={msg.csvPreview} />}
            </div>
            {msg.role === 'user' && (
              <div className="w-8 h-8 rounded-lg bg-emerald-100 flex items-center justify-center text-slate-900 text-sm font-bold flex-shrink-0 mt-0.5">N</div>
            )}
          </div>
        ))}
        {!historyLoading && (() => {
          const lastMsg = messages[messages.length - 1];
          if (!lastMsg || lastMsg.role !== 'ai' || !lastMsg.suggestedReplies || loading) return null;
          return (
            <div className="flex justify-end">
              <div className="max-w-md">
                <SuggestionChips suggestions={lastMsg.suggestedReplies} onPick={sendMessage} />
              </div>
            </div>
          );
        })()}
        {loading && (
          <div className="flex gap-3 justify-start">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center"><Bot className="w-4 h-4 text-emerald-600" /></div>
            <div className="bg-white border border-slate-100 rounded-2xl rounded-tl-md px-4 py-3 flex items-center gap-2.5">
              <span className="text-sm text-slate-500">
                Vunli AI đang chuẩn bị câu trả lời{userFirstName ? ` cho ${userFirstName}` : ''}, bạn chờ tí nhé
              </span>
              <div className="flex gap-1 items-center h-5">
                {[0, 1, 2].map(i => (
                  <span key={i} className="w-2 h-2 rounded-full bg-emerald-400 animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
                ))}
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-slate-100 bg-white flex-shrink-0">
        <div className="flex gap-2.5">
          <input ref={fileInputRef} type="file" accept="image/jpeg,image/png,image/webp,.csv,.xlsx,.xls,.txt" className="hidden" onChange={handleFileSelected} />
          <button onClick={() => fileInputRef.current?.click()} disabled={loading} title="Đính kèm hóa đơn (OCR) hoặc file sao kê CSV/Excel/TXT"
            className="w-10 h-10 rounded-full border border-slate-200 text-slate-500 flex items-center justify-center transition-fast hover:bg-slate-50 disabled:opacity-40 flex-shrink-0">
            <Paperclip className="w-4 h-4" />
          </button>
          {speechSupported && (
            <button onClick={toggleListening} disabled={loading} title={listening ? 'Đang nghe... bấm để dừng' : 'Nhập bằng giọng nói (Chrome gửi âm thanh tới máy chủ Google để nhận dạng)'}
              className={`w-10 h-10 rounded-full border flex items-center justify-center transition-fast disabled:opacity-40 flex-shrink-0 ${listening ? 'border-red-300 bg-red-50 text-red-600 animate-pulse' : 'border-slate-200 text-slate-500 hover:bg-slate-50'}`}>
              <Mic className="w-4 h-4" />
            </button>
          )}
          <input type="text" value={input} onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendMessage(input)}
            placeholder="Hỏi Vunli AI về tài chính của bạn..."
            className="flex-1 pl-[22px] pr-4 py-2 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 transition-fast" />
          <button onClick={() => sendMessage(input)} disabled={!input.trim() || loading}
            className="w-10 h-10 rounded-full bg-emerald-600 text-white flex items-center justify-center transition-fast hover:bg-emerald-700 disabled:opacity-40">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22,2 15,22 11,13 2,9"/></svg>
          </button>
        </div>
      </div>

      {activeProposalId !== null && (
        <HITLModal
          proposalId={activeProposalId}
          onClose={() => setActiveProposalId(null)}
          onResolved={approval => markProposalResolved(activeProposalId, approval)}
        />
      )}
      {ConfirmDialog}
    </div>
    {allCitations.length > 0 && (
      <SourcesPanel citations={allCitations} collapsed={sourcesCollapsed} onToggle={() => setSourcesCollapsed(v => !v)} />
    )}
    </div>
  );
}
