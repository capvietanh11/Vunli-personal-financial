"use client";

import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, DollarSign, ShieldCheck, ThumbsDown, ThumbsUp, TrendingUp } from 'lucide-react';
import { type AiOversight, adminGetAiOversight } from '@/lib/api';

const WEEKDAY_VI = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
const formatWeekday = (iso: string) => WEEKDAY_VI[new Date(`${iso}T00:00:00`).getDay()];
const formatCostUsd = (usd: number | null) => usd === null ? '—' : usd < 0.01 ? `$${usd.toFixed(4)}` : `$${usd.toFixed(2)}`;
const formatPct = (pct: number | null) => pct === null ? '—' : `${pct}%`;

const PROPOSAL_TYPE_LABEL: Record<string, string> = {
  create_transaction: 'Ghi nhận giao dịch',
  update_budget: 'Cập nhật ngân sách',
  update_overall_budget: 'Cập nhật ngân sách tổng',
  create_goal: 'Tạo mục tiêu',
  create_category: 'Tạo danh mục',
};

const SOURCE_LABEL: Record<string, string> = {
  sepay: 'Đồng bộ ngân hàng (SePay)',
  ai_agent: 'Chat AI',
  manual: 'Nhập tay',
  csv_import: 'Import CSV',
  ocr: 'OCR hóa đơn',
};

export default function AiOversightPage() {
  const [data, setData] = useState<AiOversight | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    adminGetAiOversight()
      .then(setData)
      .catch(() => setError('Không thể tải dữ liệu giám sát AI. Vui lòng kiểm tra kết nối tới máy chủ.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return <div className="p-6 text-center text-slate-400 text-sm">{error || 'Đang tải dữ liệu giám sát AI...'}</div>;
  }

  const maxTrendCalls = Math.max(...data.tool_health_trend.map(d => d.calls), 1);
  const maxFeedback = Math.max(...data.feedback_trend.map(d => d.up + d.down), 1);
  const decidedProposals = data.proposals_approved + data.proposals_rejected;

  return (
    <div className="p-6 space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Giám sát AI</h2>
        <p className="text-sm text-slate-500 mt-0.5">
          Độ tin cậy của AI và mức độ con người phải can thiệp — chỉ số tổng hợp, không hiển thị nội dung giao dịch riêng của người dùng nào.
        </p>
      </div>

      {error && <div className="px-4 py-3 rounded-2xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>}

      {/* Headline stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-4">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-amber-50 flex items-center justify-center flex-shrink-0 text-amber-600"><AlertTriangle className="w-5 h-5" /></div>
            <div className="min-w-0">
              <p className="text-xs text-slate-500">Cần xem lại</p>
              <p className="text-xl font-bold mt-0.5 text-amber-600">{data.needs_review_count.toLocaleString('vi-VN')}</p>
              <p className="text-xs text-slate-400 mt-0.5">AI không đủ tin cậy để tự gán danh mục</p>
            </div>
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-100 p-4">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-emerald-50 flex items-center justify-center flex-shrink-0 text-emerald-600"><CheckCircle2 className="w-5 h-5" /></div>
            <div className="min-w-0">
              <p className="text-xs text-slate-500">AI tự phân loại</p>
              <p className="text-xl font-bold mt-0.5 text-emerald-600">{data.classified_count.toLocaleString('vi-VN')}</p>
              <p className="text-xs text-slate-400 mt-0.5">Độ tin cậy TB: {data.classification_avg_confidence !== null ? `${Math.round(data.classification_avg_confidence * 100)}%` : '—'}</p>
            </div>
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-100 p-4">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-violet-50 flex items-center justify-center flex-shrink-0 text-violet-600"><ShieldCheck className="w-5 h-5" /></div>
            <div className="min-w-0">
              <p className="text-xs text-slate-500">Đề xuất được duyệt</p>
              <p className="text-xl font-bold mt-0.5 text-violet-600">{formatPct(data.approval_rate)}</p>
              <p className="text-xs text-slate-400 mt-0.5">{decidedProposals > 0 ? `${data.proposals_approved}/${decidedProposals} đã quyết định` : `${data.proposals_pending} đang chờ duyệt`}</p>
            </div>
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-100 p-4">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-sky-50 flex items-center justify-center flex-shrink-0 text-sky-600"><DollarSign className="w-5 h-5" /></div>
            <div className="min-w-0">
              <p className="text-xs text-slate-500">Chi phí AI tháng này</p>
              <p className="text-xl font-bold mt-0.5 text-sky-600">{formatCostUsd(data.month_to_date_cost_usd)}</p>
              <p className="text-xs text-slate-400 mt-0.5">Dự kiến cuối tháng: {formatCostUsd(data.projected_month_cost_usd)}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Needs-review by source + proposals by type */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-1 font-semibold text-base">Giao dịch cần xem lại — theo nguồn</h3>
          <p className="text-xs text-slate-400 mb-4">Nơi phần lớn gánh nặng rà soát thủ công đang đến từ đâu</p>
          {data.needs_review_by_source.length === 0 ? (
            <p className="text-sm text-slate-400">Không có giao dịch nào cần xem lại.</p>
          ) : (
            <div className="space-y-2.5">
              {data.needs_review_by_source.map(row => {
                const max = Math.max(...data.needs_review_by_source.map(r => r.count), 1);
                return (
                  <div key={row.type}>
                    <div className="flex items-center justify-between text-xs mb-1">
                      <span className="text-slate-600">{SOURCE_LABEL[row.type] ?? row.type}</span>
                      <span className="font-mono font-semibold text-slate-900">{row.count}</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-amber-400 rounded-full" style={{ width: `${(row.count / max) * 100}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-1 font-semibold text-base">Đề xuất AI — theo loại</h3>
          <p className="text-xs text-slate-400 mb-4">Tất cả thời gian · {data.proposals_total} đề xuất</p>
          {data.proposals_by_type.length === 0 ? (
            <p className="text-sm text-slate-400">Chưa có đề xuất AI nào.</p>
          ) : (
            <div className="space-y-2.5">
              {data.proposals_by_type.map(row => {
                const max = Math.max(...data.proposals_by_type.map(r => r.count), 1);
                return (
                  <div key={row.type}>
                    <div className="flex items-center justify-between text-xs mb-1">
                      <span className="text-slate-600">{PROPOSAL_TYPE_LABEL[row.type] ?? row.type}</span>
                      <span className="font-mono font-semibold text-slate-900">{row.count}</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-violet-400 rounded-full" style={{ width: `${(row.count / max) * 100}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Tool health trend + feedback trend */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-4 font-semibold text-base">Sức khỏe Tool (7 ngày)</h3>
          <div className="flex items-end gap-2.5 h-[140px]">
            {data.tool_health_trend.map(d => {
              const h = Math.max(4, Math.round((d.calls / maxTrendCalls) * 100));
              return (
                <div key={d.day} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                  <span className="text-[10px] font-mono text-slate-400">{d.calls}</span>
                  <div className="w-full flex flex-col justify-end rounded-t-md overflow-hidden" style={{ height: `${h}%` }} title={`${d.day}: ${d.calls} lần gọi, ${d.failures} lỗi`}>
                    <div className="w-full bg-emerald-500 flex-1" />
                    {d.failures > 0 && <div className="w-full bg-red-500" style={{ height: `${(d.failures / d.calls) * 100}%` }} />}
                  </div>
                  <span className="text-[10px] font-mono text-slate-400">{formatWeekday(d.day)}</span>
                </div>
              );
            })}
          </div>
          <div className="flex gap-4 mt-3 text-xs text-slate-500">
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-500" />Thành công</span>
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-500" />Lỗi</span>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-4 font-semibold text-base">Phản hồi người dùng (7 ngày)</h3>
          {maxFeedback <= 1 && data.feedback_trend.every(d => d.up + d.down === 0) ? (
            <p className="text-sm text-slate-400">Chưa có phản hồi nào trong 7 ngày qua.</p>
          ) : (
            <>
              <div className="flex items-end gap-2.5 h-[140px]">
                {data.feedback_trend.map(d => {
                  const total = d.up + d.down;
                  const h = Math.max(4, Math.round((total / maxFeedback) * 100));
                  return (
                    <div key={d.day} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                      <span className="text-[10px] font-mono text-slate-400">{total || ''}</span>
                      <div className="w-full flex flex-col justify-end rounded-t-md overflow-hidden" style={{ height: `${h}%` }} title={`${d.day}: 👍 ${d.up} · 👎 ${d.down}`}>
                        <div className="w-full bg-emerald-500" style={{ height: total ? `${(d.up / total) * 100}%` : '0%' }} />
                        <div className="w-full bg-rose-500" style={{ height: total ? `${(d.down / total) * 100}%` : '0%' }} />
                      </div>
                      <span className="text-[10px] font-mono text-slate-400">{formatWeekday(d.day)}</span>
                    </div>
                  );
                })}
              </div>
              <div className="flex gap-4 mt-3 text-xs text-slate-500">
                <span className="flex items-center gap-1.5"><ThumbsUp className="w-3 h-3 text-emerald-500" />Tích cực</span>
                <span className="flex items-center gap-1.5"><ThumbsDown className="w-3 h-3 text-rose-500" />Tiêu cực</span>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Top failing tools + recent failures */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-4 font-semibold text-base flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-red-500" />Tool lỗi nhiều nhất
          </h3>
          {data.top_failing_tools.length === 0 ? (
            <p className="text-sm text-slate-400">Không có tool nào đang gặp lỗi. 🎉</p>
          ) : (
            <div className="space-y-2">
              {data.top_failing_tools.map(t => (
                <div key={t.tool_name} className="flex items-center justify-between py-1.5 border-b border-slate-100 last:border-0">
                  <span className="font-mono text-xs text-slate-800 truncate">{t.tool_name}</span>
                  <span className="text-xs font-semibold text-red-600 flex-shrink-0">{t.call_count - t.success_count}/{t.call_count} lỗi ({(100 - t.success_rate).toFixed(1)}%)</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-4 font-semibold text-base">Lỗi gần đây</h3>
          {data.recent_tool_failures.length === 0 ? (
            <p className="text-sm text-slate-400">Chưa có lỗi tool nào được ghi nhận.</p>
          ) : (
            <div className="space-y-2 max-h-[220px] overflow-y-auto">
              {data.recent_tool_failures.map((f, i) => (
                <div key={i} className="py-1.5 border-b border-slate-100 last:border-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-medium text-slate-800">{f.tool_name}</span>
                    <span className="text-[10px] text-slate-400 flex-shrink-0">{new Date(f.created_at).toLocaleString('vi-VN')}</span>
                  </div>
                  <p className="text-xs text-red-500 mt-0.5 truncate" title={f.error_message}>{f.error_message}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
