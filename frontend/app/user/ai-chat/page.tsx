"use client";

import { useEffect, useState } from 'react';
import { type Proposal, approveProposal, clearChatHistory, getProposal, listChatHistory, rejectProposal, sendChatMessage } from '@/lib/api';

interface Message {
  id: number;
  role: 'user' | 'ai';
  text: string;
  proposalId?: number;
}

const suggestions = [
  'Tháng này tôi đã chi bao nhiêu tiền ăn?',
  'Tôi còn bao nhiêu ngân sách?',
  'Tìm các giao dịch Grab trên 100.000đ.',
  'Tôi có thể tiết kiệm 2 triệu vào cuối tháng không?',
];

interface HITLModalProps {
  proposalId: number;
  onClose: () => void;
}

function HITLModal({ proposalId, onClose }: HITLModalProps) {
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deciding, setDeciding] = useState(false);

  useEffect(() => {
    setLoading(true);
    setProposal(null);
    setError('');
    getProposal(proposalId)
      .then(setProposal)
      .catch(() => setError('Không thể tải đề xuất. Vui lòng thử lại.'))
      .finally(() => setLoading(false));
  }, [proposalId]);

  const decide = async (approve: boolean) => {
    setDeciding(true);
    try {
      const updated = approve ? await approveProposal(proposalId) : await rejectProposal(proposalId);
      setProposal(updated);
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
            <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center">🤖</div>
            <h3 className="font-semibold text-slate-900">Xác nhận đề xuất của FinMate AI</h3>
          </div>
        </div>

        <div className="p-6 space-y-4">
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-100">
            <p className="text-xs font-mono text-slate-400 uppercase tracking-wide mb-2">Hành động đề xuất</p>
            <p className="text-sm font-semibold text-slate-900">🎯 {proposal.action}{proposal.category_name ? `: ${proposal.category_name}` : ''}</p>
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
            <span className="text-amber-500 flex-shrink-0">⚠️</span>
            <p className="text-xs text-slate-500">Dữ liệu chỉ thay đổi sau khi bạn phê duyệt. FinMate AI không tự động thực hiện thay đổi.</p>
          </div>
        </div>

        <div className="flex gap-3 px-6 pb-5">
          <button onClick={() => decide(false)} disabled={deciding} className="flex-1 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast disabled:opacity-60">Từ chối</button>
          <button onClick={() => decide(true)} disabled={deciding} className="flex-1 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast disabled:opacity-60">✓ Phê duyệt</button>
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
  text: 'Xin chào! Tôi là **FinMate AI**, trợ lý tài chính thông minh của bạn. Tôi có thể giúp bạn phân tích chi tiêu, theo dõi ngân sách và đề xuất cách tiết kiệm. Hỏi tôi bất cứ điều gì!',
};

export default function AiChat() {
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [activeProposalId, setActiveProposalId] = useState<number | null>(null);

  useEffect(() => {
    listChatHistory()
      .then(rows => {
        if (rows.length > 0) {
          setMessages(rows.map(r => ({ id: r.id, role: r.role, text: r.content, proposalId: r.proposal_id ?? undefined })));
        }
      })
      .catch(() => {})
      .finally(() => setHistoryLoading(false));
  }, []);

  const handleClearHistory = async () => {
    if (!window.confirm('Xóa toàn bộ lịch sử trò chuyện với FinMate AI?')) return;
    try {
      await clearChatHistory();
    } catch {
      // best-effort — still reset the visible thread even if the request fails
    }
    setMessages([WELCOME_MESSAGE]);
  };

  const sendMessage = async (text: string) => {
    if (!text.trim() || loading) return;
    const userMsg: Message = { id: Date.now(), role: 'user', text };
    setMessages(m => [...m, userMsg]);
    setInput('');
    setLoading(true);
    try {
      const { response, proposal_ids } = await sendChatMessage(text);
      const aiMsg: Message = {
        id: Date.now() + 1,
        role: 'ai',
        text: response,
        proposalId: proposal_ids.length > 0 ? proposal_ids[0] : undefined,
      };
      setMessages(m => [...m, aiMsg]);
    } catch {
      const errMsg: Message = {
        id: Date.now() + 1,
        role: 'ai',
        text: 'Xin lỗi, FinMate AI hiện không thể phản hồi. Vui lòng kiểm tra kết nối tới máy chủ và thử lại.',
      };
      setMessages(m => [...m, errMsg]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-slate-50">
      <div className="p-5 border-b border-slate-100 bg-white flex items-center gap-3 flex-shrink-0">
        <div className="w-9 h-9 rounded-lg bg-emerald-50 flex items-center justify-center text-lg">🤖</div>
        <div className="flex-1">
          <h2 className="font-semibold text-slate-900">FinMate AI</h2>
          <p className="text-xs text-emerald-600 font-mono uppercase tracking-wide">● Đang hoạt động</p>
        </div>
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
              <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center text-sm flex-shrink-0 mt-0.5">🤖</div>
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
                <p className="text-xs text-slate-400 mt-1 px-1">
                  ⚠️ Thông tin mang tính hỗ trợ quản lý chi tiêu, không phải tư vấn đầu tư.
                </p>
              )}
              {msg.proposalId !== undefined && (
                <button onClick={() => setActiveProposalId(msg.proposalId!)}
                  className="mt-2 flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 transition-fast">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><path d="M20 6L9 17l-5-5"/></svg>
                  Xem đề xuất
                </button>
              )}
            </div>
            {msg.role === 'user' && (
              <div className="w-8 h-8 rounded-lg bg-emerald-100 flex items-center justify-center text-slate-900 text-sm font-bold flex-shrink-0 mt-0.5">N</div>
            )}
          </div>
        ))}
        {loading && (
          <div className="flex gap-3 justify-start">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center text-sm">🤖</div>
            <div className="bg-white border border-slate-100 rounded-2xl rounded-tl-md px-4 py-3">
              <div className="flex gap-1 items-center h-5">
                {[0, 1, 2].map(i => (
                  <span key={i} className="w-2 h-2 rounded-full bg-emerald-400 animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Suggestions */}
      {!historyLoading && messages.length <= 1 && (
        <div className="px-5 pb-3 flex gap-2 flex-wrap">
          {suggestions.map(s => (
            <button key={s} onClick={() => sendMessage(s)}
              className="text-xs px-3 py-1.5 rounded-full border border-slate-200 bg-white text-slate-500 hover:border-emerald-300 hover:text-emerald-600 hover:bg-emerald-50 transition-fast">
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="p-4 border-t border-slate-100 bg-white flex-shrink-0">
        <div className="flex gap-2.5">
          <input type="text" value={input} onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendMessage(input)}
            placeholder="Hỏi FinMate AI về tài chính của bạn..."
            className="flex-1 pl-[22px] pr-4 py-2 rounded-lg border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500 transition-fast" />
          <button onClick={() => sendMessage(input)} disabled={!input.trim() || loading}
            className="w-10 h-10 rounded-full bg-emerald-600 text-white flex items-center justify-center transition-fast hover:bg-emerald-700 disabled:opacity-40">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22,2 15,22 11,13 2,9"/></svg>
          </button>
        </div>
      </div>

      {activeProposalId !== null && <HITLModal proposalId={activeProposalId} onClose={() => setActiveProposalId(null)} />}
    </div>
  );
}
