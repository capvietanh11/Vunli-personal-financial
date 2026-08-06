"use client";

import { useEffect, useState } from 'react';
import { type AdminAuditLog, type AgentLog, adminListAgentLogs, adminListAuditLogs } from '@/lib/api';

const formatTime = (iso: string) => {
  const d = new Date(iso);
  return d.toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
};
const maskEmail = (email: string | null) => {
  if (!email) return '—';
  const [user, domain] = email.split('@');
  return `${user.slice(0, 3)}***@${domain}`;
};
const formatLatency = (ms: number | null) => ms === null ? '—' : ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`;

export default function AuditLog() {
  const [tab, setTab] = useState<'audit' | 'agent'>('audit');
  const [statusFilter, setStatusFilter] = useState('');
  const [auditLogs, setAuditLogs] = useState<AdminAuditLog[]>([]);
  const [agentLogs, setAgentLogs] = useState<AgentLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      if (tab === 'audit') {
        setAuditLogs(await adminListAuditLogs(statusFilter as 'pending' | 'approved' | 'rejected' | undefined));
      } else {
        setAgentLogs(await adminListAgentLogs(statusFilter as 'success' | 'error' | undefined));
      }
    } catch {
      setError('Không thể tải log. Vui lòng kiểm tra kết nối tới máy chủ.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, [tab, statusFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="p-6 space-y-4">
      <div>
        <h2 className="text-xl font-display text-cloud">Audit Log & Agent Logs</h2>
        <p className="text-sm text-ash mt-0.5">Lịch sử hoạt động hệ thống và AI Agent</p>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-cards bg-danger/10 border border-danger/20 text-danger text-sm">{error}</div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 p-1 bg-graphite rounded-inputs w-fit border border-white/10">
        {[{ k: 'audit', label: '📋 Audit Log' }, { k: 'agent', label: '🤖 Agent Logs' }].map(t => (
          <button key={t.k} onClick={() => { setTab(t.k as 'audit' | 'agent'); setStatusFilter(''); }}
            className={`px-4 py-2 rounded-navitems text-sm font-semibold transition-fast ${tab === t.k ? 'bg-steel text-cloud' : 'text-ash hover:text-cloud'}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Filters */}
      <div className="flex gap-3 flex-wrap">
        <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50">
          {tab === 'audit'
            ? <><option value="">Tất cả</option><option value="pending">Đang chờ</option><option value="approved">Đã phê duyệt</option><option value="rejected">Đã từ chối</option></>
            : <><option value="">Tất cả</option><option value="success">Thành công</option><option value="error">Lỗi</option></>
          }
        </select>
      </div>

      {loading ? (
        <div className="py-16 text-center text-fog text-sm">Đang tải log...</div>
      ) : tab === 'audit' ? (
        <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-white/10 bg-abyss/50">
                  {['Thời gian', 'Người dùng', 'Hành động', 'Giá trị cũ', 'Giá trị mới', 'Phê duyệt', 'Kết quả'].map(h => (
                    <th key={h} className="text-left py-3 px-4 text-xs font-mono uppercase tracking-wide text-fog whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {auditLogs.length === 0 ? (
                  <tr><td colSpan={7} className="py-10 text-center text-fog text-sm">Chưa có audit log nào.</td></tr>
                ) : auditLogs.map(log => (
                  <tr key={log.id} className="border-b border-white/5 hover:bg-white/5 transition-fast">
                    <td className="py-3 px-4 text-xs text-fog font-mono whitespace-nowrap">{formatTime(log.created_at)}</td>
                    <td className="py-3 px-4 text-xs font-mono text-ash whitespace-nowrap">{maskEmail(log.user_email)}</td>
                    <td className="py-3 px-4 text-sm font-medium text-cloud whitespace-nowrap">{log.action}</td>
                    <td className="py-3 px-4 text-xs text-ash font-mono">{log.old_value ?? '—'}</td>
                    <td className="py-3 px-4 text-xs text-cloud font-mono">{log.new_value ?? '—'}</td>
                    <td className="py-3 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${log.approval === 'approved' ? 'bg-success/15 text-success' : log.approval === 'rejected' ? 'bg-orchid-bloom/15 text-orchid-bloom' : 'bg-warning/15 text-warning'}`}>
                        {log.approval === 'approved' ? '✓ Phê duyệt' : log.approval === 'rejected' ? '✗ Từ chối' : '⏳ Đang chờ'}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${log.result === 'success' ? 'bg-success/15 text-success' : 'bg-white/10 text-fog'}`}>
                        {log.result === 'success' ? 'Thành công' : log.result === 'cancelled' ? 'Đã hủy' : 'Đang chờ'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-white/10 bg-abyss/50">
                  {['Thời gian', 'Loại yêu cầu', 'Model', 'Tool', 'Latency', 'Tokens', 'Trạng thái', 'Lỗi'].map(h => (
                    <th key={h} className="text-left py-3 px-4 text-xs font-mono uppercase tracking-wide text-fog whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {agentLogs.length === 0 ? (
                  <tr><td colSpan={8} className="py-10 text-center text-fog text-sm">Chưa có agent log nào.</td></tr>
                ) : agentLogs.map(log => (
                  <tr key={log.id} className={`border-b border-white/5 hover:bg-white/5 transition-fast ${log.status === 'error' ? 'bg-orchid-bloom/5' : ''}`}>
                    <td className="py-3 px-4 text-xs text-fog font-mono whitespace-nowrap">{formatTime(log.created_at)}</td>
                    <td className="py-3 px-4 text-sm font-medium text-cloud whitespace-nowrap">{log.request_type}</td>
                    <td className="py-3 px-4">
                      <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-iris-gleam/15 text-iris-gleam font-mono uppercase tracking-wide">{log.model}</span>
                    </td>
                    <td className="py-3 px-4 text-xs font-mono text-ash max-w-[220px] truncate" title={log.tool_calls ?? ''}>{log.tool_calls ?? '—'}</td>
                    <td className="py-3 px-4 text-xs font-mono text-ash">{formatLatency(log.latency_ms)}</td>
                    <td className="py-3 px-4 text-xs font-mono text-ash">{(log.tokens ?? 0).toLocaleString('vi-VN')}</td>
                    <td className="py-3 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${log.status === 'success' ? 'bg-success/15 text-success' : 'bg-orchid-bloom/15 text-orchid-bloom'}`}>
                        {log.status === 'success' ? '✓ OK' : '✗ Lỗi'}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-xs text-orchid-bloom font-mono">{log.error_message ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
