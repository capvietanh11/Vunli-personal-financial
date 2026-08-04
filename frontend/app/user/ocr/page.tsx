"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';

export default function Ocr() {
  const router = useRouter();
  const [stage, setStage] = useState<'upload' | 'preview' | 'confirm'>('upload');
  const [dragging, setDragging] = useState(false);

  const mockExtracted = {
    merchant: 'Bún Bò Huế Mẹ Tươi',
    date: '01/08/2025',
    amount: '95.000đ',
    cat: 'Ăn uống',
    confidence: 94,
  };

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center gap-2 mb-1">
        <h2 className="text-xl font-display text-cloud">OCR Hóa đơn</h2>
        <span className="font-mono text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-pillbuttons bg-iris-gleam/15 text-iris-gleam">Nâng cao</span>
      </div>
      <p className="text-sm text-ash -mt-3">Chụp hoặc tải lên hóa đơn để tự động nhận dạng giao dịch</p>

      <div className="bg-warning/10 border border-warning/30 rounded-cards p-4 flex items-start gap-2">
        <span className="text-warning flex-shrink-0">ℹ️</span>
        <p className="text-sm text-ash">
          <strong className="text-cloud">FinMate sẽ không tự động lưu giao dịch cho đến khi bạn xác nhận.</strong> Bạn có thể chỉnh sửa thông tin trước khi lưu.
        </p>
      </div>

      {stage === 'upload' && (
        <div
          onDragOver={e => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={e => { e.preventDefault(); setDragging(false); setStage('preview'); }}
          className={`border-2 border-dashed rounded-cards p-12 text-center transition-fast cursor-pointer ${dragging ? 'border-iris-gleam bg-iris-gleam/10' : 'border-white/15 bg-obsidian hover:border-iris-gleam/50 hover:bg-graphite/40'}`}
          onClick={() => setStage('preview')}>
          <div className="text-5xl mb-4 opacity-80">📸</div>
          <p className="font-semibold text-cloud mb-1">Kéo & thả hóa đơn vào đây</p>
          <p className="text-sm text-ash mb-4">hoặc nhấn để chọn file (JPG, PNG, PDF)</p>
          <button className="px-5 py-2 rounded-buttons text-sm font-semibold bg-pure text-void hover:opacity-90 transition-fast">
            Chọn file
          </button>
        </div>
      )}

      {stage === 'preview' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* Receipt preview */}
          <div className="bg-graphite rounded-cards border border-white/10 p-5">
            <h3 className="font-display text-cloud mb-3">Xem trước hóa đơn</h3>
            <div className="bg-obsidian rounded-cards border border-white/10 p-6 text-center min-h-60 flex flex-col items-center justify-center">
              <span className="text-6xl mb-3 opacity-80">🧾</span>
              <p className="text-sm text-ash">hóa_đơn_bun_bo.jpg</p>
              <p className="text-xs text-fog mt-1">2.3 MB</p>
            </div>
            <div className="mt-4 flex items-center gap-2">
              <div className="w-full bg-white/10 rounded-full h-1.5 overflow-hidden">
                <div className="h-1.5 rounded-full bg-success transition-all" style={{ width: '100%' }} />
              </div>
              <span className="text-xs text-success font-semibold flex-shrink-0">Hoàn tất</span>
            </div>
          </div>

          {/* Extracted data */}
          <div className="bg-graphite rounded-cards border border-white/10 p-5">
            <div className="flex items-center gap-2 mb-4">
              <h3 className="font-display text-cloud">Thông tin nhận dạng</h3>
              <span className="font-mono text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-pillbuttons bg-success/15 text-success">AI: {mockExtracted.confidence}%</span>
            </div>
            <div className="space-y-3">
              {[
                { label: 'Cửa hàng / Merchant', value: mockExtracted.merchant, key: 'merchant' },
                { label: 'Ngày giao dịch', value: mockExtracted.date, key: 'date' },
                { label: 'Tổng tiền', value: mockExtracted.amount, key: 'amount' },
              ].map(f => (
                <div key={f.key}>
                  <label className="block text-xs font-medium text-ash mb-1">{f.label}</label>
                  <input type="text" defaultValue={f.value}
                    className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam" />
                </div>
              ))}
              <div>
                <label className="block text-xs font-medium text-ash mb-1">Danh mục (AI đề xuất)</label>
                <div className="flex gap-2">
                  <select defaultValue={mockExtracted.cat}
                    className="flex-1 px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam">
                    {['Ăn uống', 'Di chuyển', 'Mua sắm', 'Hóa đơn', 'Giải trí', 'Khác'].map(c => <option key={c}>{c}</option>)}
                  </select>
                  <div className="px-3 py-2 rounded-inputs bg-iris-gleam/10 border border-iris-gleam/30 text-xs text-iris-gleam font-semibold flex items-center">🤖 {mockExtracted.confidence}%</div>
                </div>
              </div>
            </div>

            <div className="flex gap-3 mt-5">
              <button onClick={() => setStage('upload')} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
              <button onClick={() => setStage('confirm')} className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold transition-fast hover:opacity-90">Xác nhận lưu</button>
            </div>
          </div>
        </div>
      )}

      {stage === 'confirm' && (
        <div className="bg-graphite rounded-cards border border-white/10 p-8 text-center max-w-sm mx-auto">
          <div className="w-16 h-16 rounded-full bg-success/15 flex items-center justify-center mx-auto mb-4">
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="var(--color-success)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
          </div>
          <h3 className="font-display text-xl text-cloud mb-2">Đã lưu giao dịch!</h3>
          <p className="text-sm text-ash mb-5">Hóa đơn <strong className="text-cloud">95.000đ</strong> tại <strong className="text-cloud">Bún Bò Huế Mẹ Tươi</strong> đã được thêm vào danh sách giao dịch.</p>
          <div className="flex gap-3 justify-center">
            <button onClick={() => setStage('upload')} className="px-5 py-2 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Scan tiếp</button>
            <button onClick={() => router.push('/user/transactions')} className="px-5 py-2 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">Xem giao dịch</button>
          </div>
        </div>
      )}
    </div>
  );
}
