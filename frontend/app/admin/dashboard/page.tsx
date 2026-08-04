"use client";

import { useRouter } from 'next/navigation';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const activityData = [
  { day: 'T2', calls: 48, errors: 2 },
  { day: 'T3', calls: 72, errors: 1 },
  { day: 'T4', calls: 63, errors: 3 },
  { day: 'T5', calls: 89, errors: 0 },
  { day: 'T6', calls: 95, errors: 2 },
  { day: 'T7', calls: 41, errors: 1 },
  { day: 'CN', calls: 28, errors: 0 },
];

const recentAgentLogs = [
  { time: '01/08 10:34', type: 'Phân tích chi tiêu', model: 'claude-sonnet-5', tool: 'get_transactions', latency: '1.2s', tokens: 2840, status: 'success' },
  { time: '01/08 09:51', type: 'Đề xuất ngân sách', model: 'claude-sonnet-5', tool: 'update_budget', latency: '2.1s', tokens: 3210, status: 'success' },
  { time: '01/08 08:12', type: 'Phân loại giao dịch', model: 'claude-haiku-4-5', tool: 'classify_tx', latency: '0.6s', tokens: 890, status: 'success' },
  { time: '31/07 22:44', type: 'Báo cáo tháng', model: 'claude-sonnet-5', tool: 'generate_report', latency: '3.4s', tokens: 5120, status: 'error' },
];

export default function AdminDashboard() {
  const router = useRouter();

  const stats = [
    { label: 'Tổng người dùng', value: '247', icon: '👥', color: 'text-iris-gleam', delta: '+12 tuần này' },
    { label: 'Giao dịch demo', value: '8.421', icon: '💳', color: 'text-success', delta: '+341 hôm nay' },
    { label: 'Lần gọi Agent', value: '1.834', icon: '🤖', color: 'text-periwinkle', delta: '+95 hôm nay' },
    { label: 'Tool success rate', value: '97.8%', icon: '✅', color: 'text-success', delta: '-0.2% vs tuần trước' },
    { label: 'Latency trung bình', value: '1.4s', icon: '⚡', color: 'text-warning', delta: 'p95: 3.2s' },
    { label: 'Error rate', value: '2.2%', icon: '❌', color: 'text-danger', delta: '+0.3% vs tuần trước' },
  ];

  return (
    <div className="p-6 space-y-5">
      <div>
        <h2 className="text-xl font-display text-cloud">Tổng quan hệ thống</h2>
        <p className="text-sm text-ash mt-0.5">Giám sát hoạt động FinMate • Tháng 8, 2025</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
        {stats.map(s => (
          <div key={s.label} className="bg-graphite rounded-cards border border-white/10 p-4">
            <div className="flex items-start gap-3">
              <div className="w-9 h-9 rounded-inputs bg-steel flex items-center justify-center text-lg flex-shrink-0">{s.icon}</div>
              <div className="min-w-0">
                <p className="text-xs text-ash truncate">{s.label}</p>
                <p className={`text-xl font-display mt-0.5 ${s.color}`}>{s.value}</p>
                <p className="text-xs text-fog mt-0.5">{s.delta}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-graphite rounded-cards border border-white/10 p-5">
          <h3 className="text-cloud mb-4 font-display text-base">Lần gọi Agent theo ngày</h3>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={activityData} barCategoryGap="35%">
              <CartesianGrid strokeDasharray="3 3" stroke="#3f4041" />
              <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#6a6b6b' }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#6a6b6b' }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ background: '#2e2e2e', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f5f5f7' }} />
              <Bar dataKey="calls" name="Agent calls" fill="#847dff" radius={[4, 4, 0, 0]} />
              <Bar dataKey="errors" name="Lỗi" fill="#dd90d8" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-graphite rounded-cards border border-white/10 p-5">
          <h3 className="text-cloud mb-4 font-display text-base">Agent Logs gần đây</h3>
          <div className="space-y-2">
            {recentAgentLogs.map((log, i) => (
              <div key={i} className="flex items-center gap-3 py-2 border-b border-white/5 last:border-0">
                <div className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${log.status === 'success' ? 'bg-success' : 'bg-danger'}`} />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-cloud truncate">{log.type}</p>
                  <p className="text-xs text-ash">{log.tool} • {log.model}</p>
                </div>
                <div className="text-right flex-shrink-0">
                  <p className="text-xs font-mono text-ash">{log.latency}</p>
                  <p className="text-xs text-fog">{log.tokens} tok</p>
                </div>
              </div>
            ))}
          </div>
          <button onClick={() => router.push('/admin/audit')} className="mt-3 text-xs text-iris-gleam font-medium hover:underline">Xem toàn bộ log →</button>
        </div>
      </div>

      {/* System health */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {[
          { label: 'API Status', status: 'online', desc: 'Tất cả endpoint hoạt động bình thường' },
          { label: 'AI Model', status: 'online', desc: 'Claude Sonnet 5 & Haiku 4.5 sẵn sàng' },
          { label: 'Database', status: 'online', desc: 'Latency: 12ms • Uptime: 99.9%' },
        ].map(s => (
          <div key={s.label} className="bg-graphite rounded-cards border border-white/10 p-4 flex items-start gap-3">
            <div className="w-2 h-2 rounded-full mt-1 flex-shrink-0 animate-pulse bg-success" />
            <div>
              <p className="text-sm font-semibold text-cloud">{s.label}</p>
              <p className="text-xs text-success font-mono uppercase tracking-wide">{s.status}</p>
              <p className="text-xs text-fog mt-0.5">{s.desc}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
