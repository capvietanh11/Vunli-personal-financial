"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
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
    return <div className="p-6 text-center text-fog text-sm">{error || 'Đang tải dữ liệu hệ thống...'}</div>;
  }

  const maxCalls = Math.max(...stats.calls_by_day.map(d => d.calls), 1);

  const statCards = [
    { label: 'Tổng người dùng', value: stats.total_users.toLocaleString('vi-VN'), icon: '👥', color: 'text-iris-gleam' },
    { label: 'Tổng giao dịch', value: stats.total_transactions.toLocaleString('vi-VN'), icon: '💳', color: 'text-success' },
    { label: 'Lần gọi Agent', value: stats.total_agent_calls.toLocaleString('vi-VN'), icon: '🤖', color: 'text-periwinkle', delta: `+${stats.agent_calls_today} hôm nay` },
    { label: 'Tool success rate', value: `${stats.tool_success_rate}%`, icon: '✅', color: 'text-success' },
    { label: 'Latency trung bình', value: formatLatency(stats.avg_latency_ms), icon: '⚡', color: 'text-warning' },
    { label: 'Error rate', value: `${stats.error_rate}%`, icon: '❌', color: stats.error_rate > 10 ? 'text-danger' : 'text-ash' },
  ];

  return (
    <div className="p-6 space-y-5">
      <div>
        <h2 className="text-xl font-display text-cloud">Tổng quan hệ thống</h2>
        <p className="text-sm text-ash mt-0.5">Giám sát hoạt động FinMate • Model: {stats.ai_model_name}</p>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-cards bg-danger/10 border border-danger/20 text-danger text-sm">{error}</div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
        {statCards.map(s => (
          <div key={s.label} className="bg-graphite rounded-cards border border-white/10 p-4">
            <div className="flex items-start gap-3">
              <div className="w-9 h-9 rounded-inputs bg-steel flex items-center justify-center text-lg flex-shrink-0">{s.icon}</div>
              <div className="min-w-0">
                <p className="text-xs text-ash truncate">{s.label}</p>
                <p className={`text-xl font-display mt-0.5 ${s.color}`}>{s.value}</p>
                {s.delta && <p className="text-xs text-fog mt-0.5">{s.delta}</p>}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-graphite rounded-cards border border-white/10 p-5">
          <h3 className="text-cloud mb-4 font-display text-base">Lần gọi Agent theo ngày (7 ngày)</h3>
          <div className="flex items-end gap-2.5 h-[160px]">
            {stats.calls_by_day.map(d => {
              const h = Math.max(4, Math.round((d.calls / maxCalls) * 100));
              return (
                <div key={d.day} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                  <span className="text-[10px] font-mono text-fog">{d.calls}</span>
                  <div className="w-full flex flex-col justify-end rounded-t-md overflow-hidden" style={{ height: `${h}%` }} title={`${d.day}: ${d.calls} lần gọi, ${d.errors} lỗi`}>
                    <div className="w-full bg-iris-gleam flex-1" />
                    {d.errors > 0 && <div className="w-full bg-orchid-bloom" style={{ height: `${(d.errors / d.calls) * 100}%` }} />}
                  </div>
                  <span className="text-[10px] font-mono text-fog">{formatWeekday(d.day)}</span>
                </div>
              );
            })}
          </div>
          <div className="flex gap-4 mt-3 text-xs text-ash">
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-iris-gleam" />Thành công</span>
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-orchid-bloom" />Lỗi</span>
          </div>
        </div>

        <div className="bg-graphite rounded-cards border border-white/10 p-5">
          <h3 className="text-cloud mb-4 font-display text-base">Agent Logs gần đây</h3>
          {recentLogs.length === 0 ? (
            <p className="text-sm text-fog">Chưa có agent log nào.</p>
          ) : (
            <div className="space-y-2">
              {recentLogs.map(log => (
                <div key={log.id} className="flex items-center gap-3 py-2 border-b border-white/5 last:border-0">
                  <div className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${log.status === 'success' ? 'bg-success' : 'bg-danger'}`} />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-medium text-cloud truncate">{log.request_type}</p>
                    <p className="text-xs text-ash truncate">{log.model}</p>
                  </div>
                  <div className="text-right flex-shrink-0">
                    <p className="text-xs font-mono text-ash">{formatLatency(log.latency_ms)}</p>
                    <p className="text-xs text-fog">{log.tokens ?? 0} tok</p>
                  </div>
                </div>
              ))}
            </div>
          )}
          <button onClick={() => router.push('/admin/audit')} className="mt-3 text-xs text-iris-gleam font-medium hover:underline">Xem toàn bộ log →</button>
        </div>
      </div>

      {/* System health */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {[
          { label: 'API Status', status: stats.api_status, desc: 'Tất cả endpoint hoạt động bình thường' },
          { label: 'AI Model', status: stats.ai_model_status, desc: stats.ai_model_status === 'online' ? `${stats.ai_model_name} sẵn sàng` : 'Chưa cấu hình API key' },
          { label: 'Database', status: stats.database_status, desc: 'Kết nối SQLite/PostgreSQL bình thường' },
        ].map(s => (
          <div key={s.label} className="bg-graphite rounded-cards border border-white/10 p-4 flex items-start gap-3">
            <div className={`w-2 h-2 rounded-full mt-1 flex-shrink-0 animate-pulse ${s.status === 'online' ? 'bg-success' : 'bg-danger'}`} />
            <div>
              <p className="text-sm font-semibold text-cloud">{s.label}</p>
              <p className={`text-xs font-mono uppercase tracking-wide ${s.status === 'online' ? 'text-success' : 'text-danger'}`}>{s.status === 'online' ? 'online' : 'offline'}</p>
              <p className="text-xs text-fog mt-0.5">{s.desc}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
