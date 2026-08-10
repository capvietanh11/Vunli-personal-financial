"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Bot, CheckCircle2, CreditCard, Users, XCircle, Zap, type LucideIcon } from 'lucide-react';
import { type AdminStats, type AgentLog, adminGetStats, adminListAgentLogs } from '@/lib/api';

const WEEKDAY_VI = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
const formatWeekday = (iso: string) => WEEKDAY_VI[new Date(`${iso}T00:00:00`).getDay()];
const formatLatency = (ms: number | null) => ms === null ? '—' : ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`;

export default function AdminDashboard() {
  const router = useRouter();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [recentLogs, setRecentLogs] = useState<AgentLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      setLoading(true);
      setError('');
      try {
        const [s, logs] = await Promise.all([adminGetStats(), adminListAgentLogs()]);
        setStats(s);
        setRecentLogs(logs.slice(0, 4));
      } catch {
        setError('Không thể tải dữ liệu hệ thống. Vui lòng kiểm tra kết nối tới máy chủ.');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading || !stats) {
    return <div className="p-6 text-center text-slate-400 text-sm">{error || 'Đang tải dữ liệu hệ thống...'}</div>;
  }

  const maxCalls = Math.max(...stats.calls_by_day.map(d => d.calls), 1);

  const statCards: { label: string; value: string; icon: LucideIcon; color: string; delta?: string }[] = [
    { label: 'Tổng người dùng', value: stats.total_users.toLocaleString('vi-VN'), icon: Users, color: 'text-emerald-600' },
    { label: 'Tổng giao dịch', value: stats.total_transactions.toLocaleString('vi-VN'), icon: CreditCard, color: 'text-emerald-600' },
    { label: 'Lần gọi Agent', value: stats.total_agent_calls.toLocaleString('vi-VN'), icon: Bot, color: 'text-violet-600', delta: `+${stats.agent_calls_today} hôm nay` },
    { label: 'Tool success rate', value: `${stats.tool_success_rate}%`, icon: CheckCircle2, color: 'text-emerald-600' },
    { label: 'Latency trung bình', value: formatLatency(stats.avg_latency_ms), icon: Zap, color: 'text-amber-500' },
    { label: 'Error rate', value: `${stats.error_rate}%`, icon: XCircle, color: stats.error_rate > 10 ? 'text-red-600' : 'text-slate-500' },
  ];

  return (
    <div className="p-6 space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Tổng quan hệ thống</h2>
        <p className="text-sm text-slate-500 mt-0.5">Giám sát hoạt động FinMate • Model: {stats.ai_model_name}</p>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-2xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
        {statCards.map(s => (
          <div key={s.label} className="bg-white rounded-2xl border border-slate-100 p-4">
            <div className="flex items-start gap-3">
              <div className={`w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center flex-shrink-0 ${s.color}`}><s.icon className="w-5 h-5" /></div>
              <div className="min-w-0">
                <p className="text-xs text-slate-500 truncate">{s.label}</p>
                <p className={`text-xl font-bold mt-0.5 ${s.color}`}>{s.value}</p>
                {s.delta && <p className="text-xs text-slate-400 mt-0.5">{s.delta}</p>}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h3 className="text-slate-900 mb-4 font-semibold text-base">Lần gọi Agent theo ngày (7 ngày)</h3>
          <div className="flex items-end gap-2.5 h-[160px]">
            {stats.calls_by_day.map(d => {
              const h = Math.max(4, Math.round((d.calls / maxCalls) * 100));
              return (
                <div key={d.day} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                  <span className="text-[10px] font-mono text-slate-400">{d.calls}</span>
                  <div className="w-full flex flex-col justify-end rounded-t-md overflow-hidden" style={{ height: `${h}%` }} title={`${d.day}: ${d.calls} lần gọi, ${d.errors} lỗi`}>
                    <div className="w-full bg-emerald-500 flex-1" />
                    {d.errors > 0 && <div className="w-full bg-red-500" style={{ height: `${(d.errors / d.calls) * 100}%` }} />}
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
          <h3 className="text-slate-900 mb-4 font-semibold text-base">Agent Logs gần đây</h3>
          {recentLogs.length === 0 ? (
            <p className="text-sm text-slate-400">Chưa có agent log nào.</p>
          ) : (
            <div className="space-y-2">
              {recentLogs.map(log => (
                <div key={log.id} className="flex items-center gap-3 py-2 border-b border-slate-100 last:border-0">
                  <div className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${log.status === 'success' ? 'bg-emerald-500' : 'bg-red-500'}`} />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-medium text-slate-900 truncate">{log.request_type}</p>
                    <p className="text-xs text-slate-500 truncate">{log.model}</p>
                  </div>
                  <div className="text-right flex-shrink-0">
                    <p className="text-xs font-mono text-slate-500">{formatLatency(log.latency_ms)}</p>
                    <p className="text-xs text-slate-400">{log.tokens ?? 0} tok</p>
                  </div>
                </div>
              ))}
            </div>
          )}
          <button onClick={() => router.push('/admin/audit')} className="mt-3 text-xs text-emerald-600 font-medium hover:underline">Xem toàn bộ log →</button>
        </div>
      </div>

      {/* System health */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {[
          { label: 'API Status', status: stats.api_status, desc: 'Tất cả endpoint hoạt động bình thường' },
          { label: 'AI Model', status: stats.ai_model_status, desc: stats.ai_model_status === 'online' ? `${stats.ai_model_name} sẵn sàng` : 'Chưa cấu hình API key' },
          { label: 'Database', status: stats.database_status, desc: 'Kết nối SQLite/PostgreSQL bình thường' },
        ].map(s => (
          <div key={s.label} className="bg-white rounded-2xl border border-slate-100 p-4 flex items-start gap-3">
            <div className={`w-2 h-2 rounded-full mt-1 flex-shrink-0 animate-pulse ${s.status === 'online' ? 'bg-emerald-500' : 'bg-red-500'}`} />
            <div>
              <p className="text-sm font-semibold text-slate-900">{s.label}</p>
              <p className={`text-xs font-mono uppercase tracking-wide ${s.status === 'online' ? 'text-emerald-600' : 'text-red-600'}`}>{s.status === 'online' ? 'online' : 'offline'}</p>
              <p className="text-xs text-slate-400 mt-0.5">{s.desc}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
