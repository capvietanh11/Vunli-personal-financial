"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  AlertOctagon, AlertTriangle, Ban, BarChart3, Camera, CheckCircle2, Clock,
  ClipboardList, HelpCircle, ImageOff, Inbox, XCircle, type LucideIcon,
} from 'lucide-react';

function StateCard({ title, icon: Icon, children }: { title: string; icon: LucideIcon; children: React.ReactNode }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden hover-lift transition-fast">
      <div className="px-4 py-2.5 border-b border-slate-100 bg-slate-50 flex items-center gap-1.5">
        <Icon className="w-3.5 h-3.5 text-slate-400" />
        <span className="text-xs font-mono uppercase tracking-wide text-slate-400">{title}</span>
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
        {[1,2,3,4].map(i => <div key={i} className="flex-1 h-20 bg-slate-100 rounded-2xl" />)}
      </div>
      <div className="h-40 bg-slate-100 rounded-2xl" />
      <div className="grid grid-cols-3 gap-3">
        {[1,2,3].map(i => <div key={i} className="h-28 bg-slate-100 rounded-2xl" />)}
      </div>
    </div>
  );
}

/* Empty dashboard */
function EmptyDashboard() {
  return (
    <div className="py-10 text-center">
      <div className="w-20 h-20 rounded-full bg-slate-100 flex items-center justify-center mx-auto mb-4"><BarChart3 className="w-9 h-9 text-slate-400" /></div>
      <h3 className="font-semibold text-slate-900 mb-2">Chưa có dữ liệu</h3>
      <p className="text-sm text-slate-500 mb-4">Bắt đầu thêm giao dịch để xem tổng quan tài chính của bạn.</p>
      <div className="flex gap-2 justify-center">
        <button className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">+ Thêm giao dịch</button>
        <button className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50 transition-fast">Import CSV</button>
      </div>
    </div>
  );
}

/* API Error */
function ApiError() {
  return (
    <div className="p-5 rounded-2xl bg-red-50 border border-red-200 text-center">
      <XCircle className="w-8 h-8 mb-3 mx-auto text-red-500" />
      <p className="font-semibold text-slate-900 mb-1">Lỗi kết nối máy chủ</p>
      <p className="text-sm text-slate-500 mb-3">Không thể tải dữ liệu. Vui lòng kiểm tra kết nối internet và thử lại.</p>
      <div className="flex gap-2 justify-center">
        <button className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">Thử lại</button>
        <button className="px-4 py-2 rounded-xl border border-red-200 text-red-600 text-sm font-semibold hover:bg-red-100 transition-fast">Liên hệ hỗ trợ</button>
      </div>
    </div>
  );
}

/* Agent no access */
function AgentNoAccess() {
  return (
    <div className="p-5 rounded-2xl bg-red-50 border border-red-200">
      <div className="flex items-start gap-3">
        <Ban className="w-6 h-6 text-red-500 flex-shrink-0" />
        <div>
          <p className="font-semibold text-slate-900">Vunli AI không thể truy cập dữ liệu</p>
          <p className="text-sm text-slate-500 mt-1">AI chỉ có quyền xem dữ liệu của tài khoản đang đăng nhập. Không thể truy cập thông tin của người dùng khác.</p>
          <code className="block mt-2 text-xs bg-slate-100 text-red-600 px-3 py-1.5 rounded-lg font-mono">Error: Access denied – cross-user data access forbidden</code>
        </div>
      </div>
    </div>
  );
}

/* Agent insufficient info */
function AgentNoInfo() {
  return (
    <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200">
      <div className="flex items-start gap-3">
        <HelpCircle className="w-5 h-5 text-amber-500 flex-shrink-0" />
        <div>
          <p className="font-semibold text-slate-900">Vunli AI cần thêm thông tin</p>
          <p className="text-sm text-slate-500 mt-1">Không đủ dữ liệu giao dịch để phân tích. Bạn cần thêm ít nhất 5 giao dịch để AI có thể đưa ra nhận xét chính xác.</p>
          <button className="mt-2 text-xs font-semibold text-amber-600 border border-amber-200 bg-transparent rounded-xl px-3 py-1 hover:bg-amber-100 transition-fast">+ Thêm giao dịch ngay</button>
        </div>
      </div>
    </div>
  );
}

/* CSV validation error */
function CsvError() {
  return (
    <div className="space-y-2">
      <div className="p-4 rounded-2xl bg-red-50 border border-red-200">
        <p className="font-semibold text-slate-900 text-sm mb-1 flex items-center gap-1.5"><AlertTriangle className="w-4 h-4 text-red-500" />File CSV có lỗi định dạng</p>
        <div className="space-y-1">
          {[
            { row: 5, msg: "Dòng 5: Cột 'date' rỗng — ngày giao dịch bắt buộc" },
            { row: 6, msg: "Dòng 6: Cột 'description' rỗng — nội dung bắt buộc" },
            { row: 9, msg: "Dòng 9: Cột 'amount' không hợp lệ — phải là số nguyên dương" },
          ].map(e => (
            <div key={e.row} className="flex items-center gap-2 text-xs text-slate-500">
              <span className="w-12 font-mono bg-slate-100 px-1.5 py-0.5 rounded-lg text-center flex-shrink-0 text-red-600">Dòng {e.row}</span>
              <span>{e.msg}</span>
            </div>
          ))}
        </div>
      </div>
      <p className="text-xs text-slate-400 pl-1">3 dòng lỗi sẽ bị bỏ qua khi import. Hoặc sửa file CSV và upload lại.</p>
    </div>
  );
}

/* OCR error */
function OcrError() {
  return (
    <div className="p-5 rounded-2xl bg-slate-50 border border-slate-100 text-center">
      <ImageOff className="w-8 h-8 mb-3 mx-auto text-slate-400" />
      <p className="font-semibold text-slate-900 mb-1">Không thể nhận dạng hóa đơn</p>
      <p className="text-sm text-slate-500 mb-3">Hình ảnh không đủ rõ nét hoặc góc chụp không phù hợp. Vunli AI cần ảnh độ phân giải cao và ánh sáng tốt.</p>
      <div className="flex gap-2 justify-center">
        <button className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-100 transition-fast">Chụp lại</button>
        <button className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition-fast">Nhập tay</button>
      </div>
    </div>
  );
}

/* Budget exceeded notification */
function BudgetExceeded() {
  return (
    <div className="space-y-2">
      <div className="flex items-start gap-3 p-4 rounded-2xl bg-red-50 border border-red-200">
        <AlertOctagon className="w-6 h-6 text-red-500 flex-shrink-0" />
        <div className="flex-1">
          <p className="font-semibold text-slate-900">Vượt ngân sách Giải trí!</p>
          <p className="text-sm text-slate-500 mt-0.5">Bạn đã chi <strong className="text-red-600">550.000đ</strong>, vượt ngân sách <strong className="text-red-600">500.000đ</strong> (110%).</p>
        </div>
        <button className="text-xs font-semibold text-red-600 border border-red-200 bg-transparent rounded-xl px-2.5 py-1.5 hover:bg-red-100 transition-fast flex-shrink-0">Xem</button>
      </div>
      <div className="flex items-start gap-3 p-4 rounded-2xl bg-amber-50 border border-amber-200">
        <AlertTriangle className="w-6 h-6 text-amber-500 flex-shrink-0" />
        <div className="flex-1">
          <p className="font-semibold text-slate-900">Sắp vượt ngân sách Ăn uống</p>
          <p className="text-sm text-slate-500 mt-0.5">Đã dùng <strong className="text-amber-600">95%</strong> — còn lại 100.000đ trong tháng.</p>
        </div>
        <button className="text-xs font-semibold text-amber-600 border border-amber-200 bg-transparent rounded-xl px-2.5 py-1.5 hover:bg-amber-100 transition-fast flex-shrink-0">Xem</button>
      </div>
    </div>
  );
}

/* Approval result */
function ApprovalResult({ approved }: { approved: boolean }) {
  return (
    <div className={`p-5 rounded-2xl border text-center ${approved ? 'bg-emerald-50 border-emerald-200' : 'bg-slate-50 border-slate-100'}`}>
      <div className={`w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-3 ${approved ? 'bg-emerald-100' : 'bg-slate-100'}`}>
        {approved
          ? <svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="var(--color-success)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
          : <svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M18 6L6 18M6 6l12 12" stroke="#9f9fa0" strokeWidth="2.5" strokeLinecap="round"/></svg>
        }
      </div>
      <p className={`font-bold mb-1 ${approved ? 'text-emerald-600' : 'text-slate-900'}`}>
        {approved ? 'Đề xuất đã được áp dụng' : 'Đề xuất đã bị từ chối'}
      </p>
      <p className={`text-xs ${approved ? 'text-emerald-600/80' : 'text-slate-500'}`}>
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
        <button onClick={() => router.push('/user/dashboard')} className="w-8 h-8 rounded-lg bg-white border border-slate-200 hover:bg-slate-100 flex items-center justify-center transition-fast text-slate-500">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M19 12H5M12 5l-7 7 7 7"/></svg>
        </button>
        <div>
          <h2 className="text-xl font-semibold text-slate-900">System States</h2>
          <p className="text-sm text-slate-500 mt-0.5">Mẫu các trạng thái hệ thống — dùng cho debug & thiết kế</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <StateCard icon={Clock} title="Loading — Skeleton screen">
          <button onClick={() => { setLoadingDemo(true); setTimeout(() => setLoadingDemo(false), 2000); }}
            className="mb-3 text-xs px-3 py-1.5 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100 transition-fast">
            {loadingDemo ? 'Đang tải...' : 'Xem demo'}
          </button>
          {loadingDemo ? <LoadingSkeleton /> : (
            <div className="space-y-3 opacity-30 pointer-events-none"><div className="flex gap-3">{[1,2,3,4].map(i => <div key={i} className="flex-1 h-16 bg-slate-100 rounded-2xl" />)}</div><div className="h-32 bg-slate-100 rounded-2xl" /></div>
          )}
        </StateCard>

        <StateCard icon={Inbox} title="Empty — Chưa có giao dịch">
          <EmptyDashboard />
        </StateCard>

        <StateCard icon={XCircle} title="Lỗi API — Mất kết nối">
          <ApiError />
        </StateCard>

        <StateCard icon={Ban} title="Agent — Không có quyền truy cập">
          <AgentNoAccess />
        </StateCard>

        <StateCard icon={HelpCircle} title="Agent — Thiếu dữ liệu phân tích">
          <AgentNoInfo />
        </StateCard>

        <StateCard icon={ClipboardList} title="CSV — Lỗi validation">
          <CsvError />
        </StateCard>

        <StateCard icon={Camera} title="OCR — Không nhận dạng được">
          <OcrError />
        </StateCard>

        <StateCard icon={AlertOctagon} title="Ngân sách — Cảnh báo vượt hạn">
          <BudgetExceeded />
        </StateCard>

        <StateCard icon={CheckCircle2} title="HITL — Đề xuất đã được phê duyệt">
          <ApprovalResult approved={true} />
        </StateCard>

        <StateCard icon={XCircle} title="HITL — Đề xuất đã bị từ chối">
          <ApprovalResult approved={false} />
        </StateCard>
      </div>
    </div>
  );
}
