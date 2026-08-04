"use client";

import { useEffect, useState } from 'react';
import { type Proposal, approveProposal, getProposal, rejectProposal, sendChatMessage } from '@/lib/api';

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
        <div className="bg-graphite rounded-cards w-full max-w-md border border-white/10 p-8 text-center text-ash text-sm">
          Đang tải đề xuất...
        </div>
      </div>
    );
  }

  if (error && !proposal) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-graphite rounded-cards w-full max-w-md border border-white/10 p-8 text-center">
          <p className="text-danger text-sm mb-4">{error}</p>
          <button onClick={onClose} className="px-6 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">Đóng</button>
        </div>
      </div>
    );
  }

  if (!proposal) return null;

  if (proposal.approval !== 'pending') {
    const approved = proposal.approval === 'approved';
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-graphite rounded-cards w-full max-w-md border border-white/10 p-8 text-center">
          <div className={`w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-4 ${approved ? 'bg-success/15' : 'bg-danger/15'}`}>
            {approved
              ? <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="#6ee7b7" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
              : <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M18 6L6 18M6 6l12 12" stroke="#f87171" strokeWidth="2.5" strokeLinecap="round"/></svg>
            }
          </div>
          <h3 className="font-display text-xl text-cloud mb-2">
            {approved ? 'Đã phê duyệt!' : 'Đã từ chối!'}
          </h3>
          <p className="text-sm text-ash mb-6">
            {approved
              ? 'Đề xuất đã được áp dụng và lưu vào nhật ký.'
              : 'Đề xuất đã bị từ chối. Dữ liệu không thay đổi.'}
          </p>
          <button onClick={onClose} className="px-6 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">Đóng</button>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-graphite rounded-cards w-full max-w-md border border-white/10">
        <div className="px-6 py-4 border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-navitems bg-iris-gleam/15 flex items-center justify-center">🤖</div>
            <h3 className="font-display text-cloud">Xác nhận đề xuất của FinMate AI</h3>
          </div>
        </div>

        <div className="p-6 space-y-4">
          <div className="p-4 rounded-navitems bg-obsidian border border-white/10">
            <p className="text-xs font-mono text-fog uppercase tracking-wide mb-2">Hành động đề xuất</p>
            <p className="text-sm font-semibold text-cloud">🎯 {proposal.action}{proposal.category_name ? `: ${proposal.category_name}` : ''}</p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded-navitems bg-danger/10 border border-danger/20 text-center">
              <p className="text-xs text-fog mb-1">Giá trị hiện tại</p>
              <p className="font-semibold text-danger">{proposal.old_value ?? '—'}</p>
            </div>
            <div className="p-3 rounded-navitems bg-success/10 border border-success/20 text-center">
              <p className="text-xs text-fog mb-1">Giá trị đề xuất</p>
              <p className="font-semibold text-success">{proposal.new_value ?? '—'}</p>
            </div>
          </div>

          {error && <p className="text-danger text-xs">{error}</p>}

          <div className="flex items-start gap-2 p-3 rounded-navitems bg-warning/10 border border-warning/20">
            <span className="text-warning flex-shrink-0">⚠️</span>
            <p className="text-xs text-ash">Dữ liệu chỉ thay đổi sau khi bạn phê duyệt. FinMate AI không tự động thực hiện thay đổi.</p>
          </div>
        </div>

        <div className="flex gap-3 px-6 pb-5">
          <button onClick={() => decide(false)} disabled={deciding} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast disabled:opacity-60">Từ chối</button>
          <button onClick={() => decide(true)} disabled={deciding} className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast disabled:opacity-60">✓ Phê duyệt</button>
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
      <p key={i} className="text-sm text-ash leading-relaxed">
        {parts.map((part, j) => j % 2 === 1 ? <strong key={j} className="text-cloud">{part}</strong> : part)}
      </p>
    );
  });
}

export default function AiChat() {
  const [messages, setMessages] = useState<Message[]>([
    { id: 0, role: 'ai', text: 'Xin chào! Tôi là **FinMate AI**, trợ lý tài chính thông minh của bạn. Tôi có thể giúp bạn phân tích chi tiêu, theo dõi ngân sách và đề xuất cách tiết kiệm. Hỏi tôi bất cứ điều gì!' },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [activeProposalId, setActiveProposalId] = useState<number | null>(null);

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
    <div className="flex flex-col h-full bg-obsidian">
      <div className="p-5 border-b border-white/10 bg-obsidian flex items-center gap-3 flex-shrink-0">
        <div className="w-9 h-9 rounded-navitems bg-iris-gleam/15 flex items-center justify-center text-lg">🤖</div>
        <div>
          <h2 className="font-display text-cloud">FinMate AI</h2>
          <p className="text-xs text-success font-mono uppercase tracking-wide">● Đang hoạt động</p>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.map(msg => (
          <div key={msg.id} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {msg.role === 'ai' && (
              <div className="w-8 h-8 rounded-navitems bg-iris-gleam/15 flex items-center justify-center text-sm flex-shrink-0 mt-0.5">🤖</div>
            )}
            <div className={`max-w-2xl ${msg.role === 'user' ? 'max-w-md' : ''}`}>
              <div className={`px-4 py-3 rounded-cards ${msg.role === 'user' ? 'bg-iris-gleam/15 text-cloud rounded-tr-md' : 'bg-graphite border border-white/10 rounded-tl-md'}`}>
                {msg.role === 'ai' ? (
                  <div className="space-y-1">{renderAiText(msg.text)}</div>
                ) : (
                  <p className="text-sm text-cloud">{msg.text}</p>
                )}
              </div>
              {msg.role === 'ai' && (
                <p className="text-xs text-fog mt-1 px-1">
                  ⚠️ Thông tin mang tính hỗ trợ quản lý chi tiêu, không phải tư vấn đầu tư.
                </p>
              )}
              {msg.proposalId !== undefined && (
                <button onClick={() => setActiveProposalId(msg.proposalId!)}
                  className="mt-2 flex items-center gap-2 px-4 py-2 rounded-buttons bg-pure text-void text-xs font-semibold hover:opacity-90 transition-fast">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="black" strokeWidth="2.5" strokeLinecap="round"><path d="M20 6L9 17l-5-5"/></svg>
                  Xem đề xuất
                </button>
              )}
            </div>
            {msg.role === 'user' && (
              <div className="w-8 h-8 rounded-navitems bg-iris-gleam/20 flex items-center justify-center text-cloud text-sm font-bold flex-shrink-0 mt-0.5">N</div>
            )}
          </div>
        ))}
        {loading && (
          <div className="flex gap-3 justify-start">
            <div className="w-8 h-8 rounded-navitems bg-iris-gleam/15 flex items-center justify-center text-sm">🤖</div>
            <div className="bg-graphite border border-white/10 rounded-cards rounded-tl-md px-4 py-3">
              <div className="flex gap-1 items-center h-5">
                {[0, 1, 2].map(i => (
                  <span key={i} className="w-2 h-2 rounded-full bg-iris-gleam/60 animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Suggestions */}
      {messages.length <= 1 && (
        <div className="px-5 pb-3 flex gap-2 flex-wrap">
          {suggestions.map(s => (
            <button key={s} onClick={() => sendMessage(s)}
              className="text-xs px-3 py-1.5 rounded-pillbuttons border border-white/10 bg-graphite text-ash hover:border-iris-gleam/40 hover:text-iris-gleam hover:bg-iris-gleam/10 transition-fast">
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="p-4 border-t border-white/10 bg-obsidian flex-shrink-0">
        <div className="flex gap-2.5">
          <input type="text" value={input} onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendMessage(input)}
            placeholder="Hỏi FinMate AI về tài chính của bạn..."
            className="flex-1 pl-[22px] pr-4 py-2 rounded-inputs border border-white/10 bg-graphite text-cloud placeholder:text-fog text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam/50 focus:border-transparent transition-fast" />
          <button onClick={() => sendMessage(input)} disabled={!input.trim() || loading}
            className="w-10 h-10 rounded-full bg-white/20 border border-white/15 text-pure flex items-center justify-center transition-fast hover:bg-white/30 disabled:opacity-40">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22,2 15,22 11,13 2,9"/></svg>
          </button>
        </div>
      </div>

      {activeProposalId !== null && <HITLModal proposalId={activeProposalId} onClose={() => setActiveProposalId(null)} />}
    </div>
  );
}
