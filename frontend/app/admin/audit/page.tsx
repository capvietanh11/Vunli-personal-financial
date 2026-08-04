"use client";

import { useState } from 'react';

const auditLogs = [
  { time: '01/08/2025 10:34', userId: 'usr_****3a8b', action: 'Cập nhật ngân sách', oldVal: 'Không giới hạn', newVal: '300.000đ/ngày', approval: 'approved', result: 'success' },
  { time: '01/08/2025 09:51', userId: 'usr_****7c2d', action: 'Thêm giao dịch', oldVal: '—', newVal: '95.000đ (Ăn uống)', approval: 'approved', result: 'success' },
  { time: '31/07/2025 22:44', userId: 'usr_****1e9f', action: 'Xóa giao dịch', oldVal: '500.000đ (Momo)', newVal: '—', approval: 'rejected', result: 'cancelled' },
  { time: '31/07/2025 18:20', userId: 'usr_****4b5a', action: 'Import CSV', oldVal: '—', newVal: '23 giao dịch', approval: 'approved', result: 'success' },
  { time: '30/07/2025 11:05', userId: 'usr_****3a8b', action: 'Cập nhật hồ sơ', oldVal: 'user@email.com', newVal: 'user@finmate.vn', approval: 'approved', result: 'success' },
];

const agentLogs = [
  { time: '01/08/2025 10:34', type: 'Phân tích chi tiêu', model: 'claude-sonnet-5', tool: 'get_transactions', latency: '1.2s', tokens: 2840, status: 'success', error: '—' },
  { time: '01/08/2025 09:51', type: 'Đề xuất ngân sách', model: 'claude-sonnet-5', tool: 'update_budget', latency: '2.1s', tokens: 3210, status: 'success', error: '—' },
  { time: '01/08/2025 08:12', type: 'Phân loại giao dịch', model: 'claude-haiku-4-5', tool: 'classify_tx', latency: '0.6s', tokens: 890, status: 'success', error: '—' },
  { time: '31/07/2025 22:44', type: 'Báo cáo tháng', model: 'claude-sonnet-5', tool: 'generate_report', latency: '3.4s', tokens: 5120, status: 'error', error: 'Context limit exceeded' },
  { time: '31/07/2025 20:15', type: 'Dự báo chi tiêu', model: 'claude-sonnet-5', tool: 'forecast', latency: '1.8s', tokens: 2100, status: 'success', error: '—' },
  { time: '30/07/2025 14:30', type: 'OCR hóa đơn', model: 'claude-haiku-4-5', tool: 'ocr_receipt', latency: '0.9s', tokens: 450, status: 'success', error: '—' },
];

export default function AuditLog() {
  const [tab, setTab] = useState<'audit' | 'agent'>('audit');
  const [statusFilter, setStatusFilter] = useState('');

  const filteredAudit = auditLogs.filter(l => !statusFilter || l.approval === statusFilter);
  const filteredAgent = agentLogs.filter(l => !statusFilter || l.status === statusFilter);

  return (
    <div className="p-6 space-y-4">
      <div>
        <h2 className="text-xl font-display text-cloud">Audit Log & Agent Logs</h2>
        <p className="text-sm text-ash mt-0.5">Lịch sử hoạt động hệ thống và AI Agent</p>
      </div>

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
            ? <><option value="">Tất cả</option><option value="approved">Đã phê duyệt</option><option value="rejected">Đã từ chối</option></>
            : <><option value="">Tất cả</option><option value="success">Thành công</option><option value="error">Lỗi</option></>
          }
        </select>
        <input type="date" className="px-3 py-2 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50" />
      </div>

      {tab === 'audit' && (
        <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-white/10 bg-abyss/50">
                  {['Thời gian', 'User ID', 'Hành động', 'Giá trị cũ', 'Giá trị mới', 'Phê duyệt', 'Kết quả'].map(h => (
                    <th key={h} className="text-left py-3 px-4 text-xs font-mono uppercase tracking-wide text-fog whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filteredAudit.map((log, i) => (
                  <tr key={i} className="border-b border-white/5 hover:bg-white/5 transition-fast">
                    <td className="py-3 px-4 text-xs text-fog font-mono whitespace-nowrap">{log.time}</td>
                    <td className="py-3 px-4 text-xs font-mono text-ash whitespace-nowrap">{log.userId}</td>
                    <td className="py-3 px-4 text-sm font-medium text-cloud whitespace-nowrap">{log.action}</td>
                    <td className="py-3 px-4 text-xs text-ash font-mono">{log.oldVal}</td>
                    <td className="py-3 px-4 text-xs text-cloud font-mono">{log.newVal}</td>
                    <td className="py-3 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${log.approval === 'approved' ? 'bg-success/15 text-success' : 'bg-orchid-bloom/15 text-orchid-bloom'}`}>
                        {log.approval === 'approved' ? '✓ Phê duyệt' : '✗ Từ chối'}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${log.result === 'success' ? 'bg-success/15 text-success' : 'bg-white/10 text-fog'}`}>
                        {log.result === 'success' ? 'Thành công' : 'Đã hủy'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'agent' && (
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
                {filteredAgent.map((log, i) => (
                  <tr key={i} className={`border-b border-white/5 hover:bg-white/5 transition-fast ${log.status === 'error' ? 'bg-orchid-bloom/5' : ''}`}>
                    <td className="py-3 px-4 text-xs text-fog font-mono whitespace-nowrap">{log.time}</td>
                    <td className="py-3 px-4 text-sm font-medium text-cloud whitespace-nowrap">{log.type}</td>
                    <td className="py-3 px-4">
                      <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-iris-gleam/15 text-iris-gleam font-mono uppercase tracking-wide">{log.model}</span>
                    </td>
                    <td className="py-3 px-4 text-xs font-mono text-ash">{log.tool}</td>
                    <td className="py-3 px-4 text-xs font-mono text-ash">{log.latency}</td>
                    <td className="py-3 px-4 text-xs font-mono text-ash">{log.tokens.toLocaleString()}</td>
                    <td className="py-3 px-4">
                      <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-mono uppercase tracking-wide ${log.status === 'success' ? 'bg-success/15 text-success' : 'bg-orchid-bloom/15 text-orchid-bloom'}`}>
                        {log.status === 'success' ? '✓ OK' : '✗ Lỗi'}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-xs text-orchid-bloom font-mono">{log.error}</td>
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
