"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';

function StateCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
      <div className="px-4 py-2.5 border-b border-white/10 bg-white/[0.03]">
        <span className="text-xs font-mono uppercase tracking-wide text-fog">{title}</span>
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}

/* Loading skeleton */
function LoadingSkeleton() {
  return (
    <div className="space-y-3 animate-pulse">
      <div className="flex gap-3">
        {[1,2,3,4].map(i => <div key={i} className="flex-1 h-20 bg-steel rounded-cards" />)}
      </div>
      <div className="h-40 bg-steel rounded-cards" />
      <div className="grid grid-cols-3 gap-3">
        {[1,2,3].map(i => <div key={i} className="h-28 bg-steel rounded-cards" />)}
      </div>
    </div>
  );
}

/* Empty dashboard */
function EmptyDashboard() {
  return (
    <div className="py-10 text-center">
      <div className="w-20 h-20 rounded-full bg-steel flex items-center justify-center mx-auto mb-4 text-3xl">📊</div>
      <h3 className="font-display text-cloud mb-2">Chưa có dữ liệu</h3>
      <p className="text-sm text-ash mb-4">Bắt đầu thêm giao dịch để xem tổng quan tài chính của bạn.</p>
      <div className="flex gap-2 justify-center">
        <button className="px-4 py-2 rounded-buttons bg-pure text-void text-sm font-semibold">+ Thêm giao dịch</button>
        <button className="px-4 py-2 rounded-buttons border border-white/15 text-sm font-semibold text-ash">Import CSV</button>
      </div>
    </div>
  );
}

/* API Error */
function ApiError() {
  return (
    <div className="p-5 rounded-cards bg-danger/10 border border-danger/30 text-center">
      <div className="text-3xl mb-3">❌</div>
      <p className="font-semibold text-cloud mb-1">Lỗi kết nối máy chủ</p>
      <p className="text-sm text-ash mb-3">Không thể tải dữ liệu. Vui lòng kiểm tra kết nối internet và thử lại.</p>
      <div className="flex gap-2 justify-center">
        <button className="px-4 py-2 rounded-buttons bg-orchid-bloom text-void text-sm font-semibold hover:opacity-90 transition-fast">Thử lại</button>
        <button className="px-4 py-2 rounded-buttons border border-danger/30 text-danger text-sm font-semibold hover:bg-danger/10 transition-fast">Liên hệ hỗ trợ</button>
      </div>
    </div>
  );
}

/* Agent no access */
function AgentNoAccess() {
  return (
    <div className="p-5 rounded-cards bg-orchid-bloom/10 border border-orchid-bloom/30">
      <div className="flex items-start gap-3">
        <span className="text-2xl flex-shrink-0">🚫</span>
        <div>
          <p className="font-semibold text-cloud">FinMate AI không thể truy cập dữ liệu</p>
          <p className="text-sm text-ash mt-1">AI chỉ có quyền xem dữ liệu của tài khoản đang đăng nhập. Không thể truy cập thông tin của người dùng khác.</p>
          <code className="block mt-2 text-xs bg-steel text-orchid-bloom px-3 py-1.5 rounded-inputs font-mono">Error: Access denied – cross-user data access forbidden</code>
        </div>
      </div>
    </div>
  );
}

/* Agent insufficient info */
function AgentNoInfo() {
  return (
    <div className="p-4 rounded-cards bg-warning/10 border border-warning/30">
      <div className="flex items-start gap-3">
        <span className="text-xl flex-shrink-0">🤔</span>
        <div>
          <p className="font-semibold text-cloud">FinMate AI cần thêm thông tin</p>
          <p className="text-sm text-ash mt-1">Không đủ dữ liệu giao dịch để phân tích. Bạn cần thêm ít nhất 5 giao dịch để AI có thể đưa ra nhận xét chính xác.</p>
          <button className="mt-2 text-xs font-semibold text-warning border border-warning/30 bg-transparent rounded-buttons px-3 py-1 hover:bg-warning/10 transition-fast">+ Thêm giao dịch ngay</button>
        </div>
      </div>
    </div>
  );
}

/* CSV validation error */
function CsvError() {
  return (
    <div className="space-y-2">
      <div className="p-4 rounded-cards bg-danger/10 border border-danger/30">
        <p className="font-semibold text-cloud text-sm mb-1">⚠️ File CSV có lỗi định dạng</p>
        <div className="space-y-1">
          {[
            { row: 5, msg: "Dòng 5: Cột 'date' rỗng — ngày giao dịch bắt buộc" },
            { row: 6, msg: "Dòng 6: Cột 'description' rỗng — nội dung bắt buộc" },
            { row: 9, msg: "Dòng 9: Cột 'amount' không hợp lệ — phải là số nguyên dương" },
          ].map(e => (
            <div key={e.row} className="flex items-center gap-2 text-xs text-ash">
              <span className="w-12 font-mono bg-steel px-1.5 py-0.5 rounded-inputs text-center flex-shrink-0 text-danger">Dòng {e.row}</span>
              <span>{e.msg}</span>
            </div>
          ))}
        </div>
      </div>
      <p className="text-xs text-fog pl-1">3 dòng lỗi sẽ bị bỏ qua khi import. Hoặc sửa file CSV và upload lại.</p>
    </div>
  );
}

/* OCR error */
function OcrError() {
  return (
    <div className="p-5 rounded-cards bg-graphite border border-white/10 text-center">
      <div className="text-3xl mb-3">🔍</div>
      <p className="font-semibold text-cloud mb-1">Không thể nhận dạng hóa đơn</p>
      <p className="text-sm text-ash mb-3">Hình ảnh không đủ rõ nét hoặc góc chụp không phù hợp. FinMate AI cần ảnh độ phân giải cao và ánh sáng tốt.</p>
      <div className="flex gap-2 justify-center">
        <button className="px-4 py-2 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Chụp lại</button>
        <button className="px-4 py-2 rounded-buttons bg-pure text-void text-sm font-semibold">Nhập tay</button>
      </div>
    </div>
  );
}

/* Budget exceeded notification */
function BudgetExceeded() {
  return (
    <div className="space-y-2">
      <div className="flex items-start gap-3 p-4 rounded-cards bg-danger/10 border border-danger/30">
        <span className="text-2xl flex-shrink-0">🚨</span>
        <div className="flex-1">
          <p className="font-semibold text-cloud">Vượt ngân sách Giải trí!</p>
          <p className="text-sm text-ash mt-0.5">Bạn đã chi <strong className="text-danger">550.000đ</strong>, vượt ngân sách <strong className="text-danger">500.000đ</strong> (110%).</p>
        </div>
        <button className="text-xs font-semibold text-danger border border-danger/30 bg-transparent rounded-buttons px-2.5 py-1.5 hover:bg-danger/10 transition-fast flex-shrink-0">Xem</button>
      </div>
      <div className="flex items-start gap-3 p-4 rounded-cards bg-warning/10 border border-warning/30">
        <span className="text-2xl flex-shrink-0">⚠️</span>
        <div className="flex-1">
          <p className="font-semibold text-cloud">Sắp vượt ngân sách Ăn uống</p>
          <p className="text-sm text-ash mt-0.5">Đã dùng <strong className="text-warning">95%</strong> — còn lại 100.000đ trong tháng.</p>
        </div>
        <button className="text-xs font-semibold text-warning border border-warning/30 bg-transparent rounded-buttons px-2.5 py-1.5 hover:bg-warning/10 transition-fast flex-shrink-0">Xem</button>
      </div>
    </div>
  );
}

/* Approval result */
function ApprovalResult({ approved }: { approved: boolean }) {
  return (
    <div className={`p-5 rounded-cards border text-center ${approved ? 'bg-success/10 border-success/30' : 'bg-graphite border-white/10'}`}>
      <div className={`w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-3 ${approved ? 'bg-success/15' : 'bg-steel'}`}>
        {approved
          ? <svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="var(--color-success)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
          : <svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M18 6L6 18M6 6l12 12" stroke="#9f9fa0" strokeWidth="2.5" strokeLinecap="round"/></svg>
        }
      </div>
      <p className={`font-bold mb-1 ${approved ? 'text-success' : 'text-cloud'}`}>
        {approved ? 'Đề xuất đã được áp dụng' : 'Đề xuất đã bị từ chối'}
      </p>
      <p className={`text-xs ${approved ? 'text-success/80' : 'text-ash'}`}>
        {approved ? 'Thay đổi đã được lưu vào nhật ký hệ thống.' : 'Dữ liệu không thay đổi.'}
      </p>
    </div>
  );
}

export default function SystemStates() {
  const router = useRouter();
  const [loadingDemo, setLoadingDemo] = useState(false);

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center gap-3 flex-wrap">
        <button onClick={() => router.push('/user/dashboard')} className="w-8 h-8 rounded-navitems bg-graphite hover:bg-steel flex items-center justify-center transition-fast text-ash">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M19 12H5M12 5l-7 7 7 7"/></svg>
        </button>
        <div>
          <h2 className="text-xl font-display text-cloud">System States</h2>
          <p className="text-sm text-ash mt-0.5">Mẫu các trạng thái hệ thống — dùng cho debug & thiết kế</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <StateCard title="⏳ Loading — Skeleton screen">
          <button onClick={() => { setLoadingDemo(true); setTimeout(() => setLoadingDemo(false), 2000); }}
            className="mb-3 text-xs px-3 py-1.5 rounded-buttons border border-white/15 text-ash hover:bg-steel transition-fast">
            {loadingDemo ? 'Đang tải...' : 'Xem demo'}
          </button>
          {loadingDemo ? <LoadingSkeleton /> : (
            <div className="space-y-3 opacity-30 pointer-events-none"><div className="flex gap-3">{[1,2,3,4].map(i => <div key={i} className="flex-1 h-16 bg-steel rounded-cards" />)}</div><div className="h-32 bg-steel rounded-cards" /></div>
          )}
        </StateCard>

        <StateCard title="📭 Empty — Chưa có giao dịch">
          <EmptyDashboard />
        </StateCard>

        <StateCard title="❌ Lỗi API — Mất kết nối">
          <ApiError />
        </StateCard>

        <StateCard title="🚫 Agent — Không có quyền truy cập">
          <AgentNoAccess />
        </StateCard>

        <StateCard title="🤔 Agent — Thiếu dữ liệu phân tích">
          <AgentNoInfo />
        </StateCard>

        <StateCard title="📋 CSV — Lỗi validation">
          <CsvError />
        </StateCard>

        <StateCard title="📸 OCR — Không nhận dạng được">
          <OcrError />
        </StateCard>

        <StateCard title="🚨 Ngân sách — Cảnh báo vượt hạn">
          <BudgetExceeded />
        </StateCard>

        <StateCard title="✅ HITL — Đề xuất đã được phê duyệt">
          <ApprovalResult approved={true} />
        </StateCard>

        <StateCard title="✗ HITL — Đề xuất đã bị từ chối">
          <ApprovalResult approved={false} />
        </StateCard>
      </div>
    </div>
  );
}
