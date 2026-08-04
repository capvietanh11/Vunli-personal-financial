"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';

type Stage = 'upload' | 'preview' | 'confirming' | 'done';

const SAMPLE_ROWS = [
  { id: 1, date: '01/08/2025', desc: 'Lương tháng 8', type: 'thu', amount: 15000000, cat: 'Lương', aiCat: 'Lương', confidence: 98, valid: true, error: '' },
  { id: 2, date: '31/07/2025', desc: 'Bún bò Huế', type: 'chi', amount: 65000, cat: '', aiCat: 'Ăn uống', confidence: 94, valid: true, error: '' },
  { id: 3, date: '30/07/2025', desc: 'Shopee', type: 'chi', amount: 450000, cat: '', aiCat: 'Mua sắm', confidence: 89, valid: true, error: '' },
  { id: 4, date: '29/07/2025', desc: 'Netflix', type: 'chi', amount: 179000, cat: '', aiCat: 'Giải trí', confidence: 97, valid: true, error: '' },
  { id: 5, date: '', desc: 'Chuyển tiền', type: 'chi', amount: 0, cat: '', aiCat: 'Khác', confidence: 55, valid: false, error: 'Thiếu ngày giao dịch' },
  { id: 6, date: '28/07/2025', desc: '', type: 'chi', amount: 300000, cat: '', aiCat: 'Khác', confidence: 42, valid: false, error: 'Thiếu nội dung giao dịch' },
  { id: 7, date: '27/07/2025', desc: 'Grab đi làm', type: 'chi', amount: 85000, cat: '', aiCat: 'Di chuyển', confidence: 96, valid: true, error: '' },
  { id: 8, date: '26/07/2025', desc: 'Tiền điện', type: 'chi', amount: 320000, cat: '', aiCat: 'Hóa đơn', confidence: 91, valid: true, error: '' },
];

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';

function ProgressBar({ pct }: { pct: number }) {
  return (
    <div className="w-full bg-white/10 rounded-full h-2 overflow-hidden">
      <div className="h-2 rounded-full bg-iris-gleam transition-all duration-500" style={{ width: `${pct}%` }} />
    </div>
  );
}

export default function ImportCSV() {
  const router = useRouter();
  const [stage, setStage] = useState<Stage>('upload');
  const [dragging, setDragging] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [showInvalid, setShowInvalid] = useState(false);
  const [rows] = useState(SAMPLE_ROWS.map(r => ({ ...r })));

  const startUpload = () => {
    setUploading(true);
    let p = 0;
    const interval = setInterval(() => {
      p += Math.random() * 20 + 5;
      if (p >= 100) { p = 100; clearInterval(interval); setTimeout(() => { setUploading(false); setStage('preview'); }, 400); }
      setUploadPct(Math.min(p, 100));
    }, 180);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    startUpload();
  };

  const validCount = rows.filter(r => r.valid).length;
  const invalidCount = rows.filter(r => !r.valid).length;

  return (
    <div className="p-6 space-y-5">
      <div className="flex items-center gap-3 flex-wrap">
        <button onClick={() => router.push('/user/transactions')} className="w-8 h-8 rounded-navitems bg-graphite hover:bg-steel flex items-center justify-center transition-fast text-ash">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M19 12H5M12 5l-7 7 7 7"/></svg>
        </button>
        <div>
          <h2 className="text-xl font-display text-cloud">Import CSV</h2>
          <p className="text-sm text-ash mt-0.5">Nhập hàng loạt giao dịch từ file CSV</p>
        </div>
      </div>

      {/* Steps indicator */}
      <div className="flex items-center gap-2">
        {[{ s: 'upload', l: '1. Tải file' }, { s: 'preview', l: '2. Xem trước' }, { s: 'done', l: '3. Hoàn tất' }].map((step, i) => {
          const stageOrder = { upload: 0, preview: 1, confirming: 2, done: 2 };
          const current = stageOrder[stage];
          const active = current >= i;
          return (
            <div key={step.s} className="flex items-center gap-2">
              <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-pillbuttons font-mono text-[10px] uppercase tracking-wider transition-fast ${active ? 'bg-iris-gleam/15 text-iris-gleam' : 'bg-graphite text-fog'}`}>
                <span className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-bold ${active ? 'bg-iris-gleam text-void' : 'bg-steel text-fog'}`}>{i + 1}</span>
                {step.l}
              </div>
              {i < 2 && <div className={`h-px w-6 ${current > i ? 'bg-iris-gleam/50' : 'bg-white/10'}`} />}
            </div>
          );
        })}
      </div>

      {/* STAGE: UPLOAD */}
      {stage === 'upload' && (
        <div className="space-y-4">
          {/* Instructions */}
          <div className="bg-graphite border border-white/10 rounded-cards p-5">
            <p className="text-sm font-mono uppercase tracking-wide text-cloud mb-3">Yêu cầu định dạng CSV</p>
            <div className="grid grid-cols-2 gap-2">
              {[
                { col: 'date', desc: 'Ngày giao dịch (DD/MM/YYYY)', req: true },
                { col: 'description', desc: 'Nội dung giao dịch', req: true },
                { col: 'type', desc: '"thu" hoặc "chi"', req: true },
                { col: 'amount', desc: 'Số tiền (số nguyên, VND)', req: true },
                { col: 'category', desc: 'Danh mục (tùy chọn)', req: false },
                { col: 'note', desc: 'Ghi chú (tùy chọn)', req: false },
              ].map(c => (
                <div key={c.col} className="flex items-center gap-2">
                  <code className="text-xs bg-steel text-periwinkle px-1.5 py-0.5 rounded-inputs font-mono">{c.col}</code>
                  <span className="text-xs text-ash">{c.desc}</span>
                  {c.req && <span className="text-orchid-bloom text-xs font-bold">*</span>}
                </div>
              ))}
            </div>
            <button className="mt-4 flex items-center gap-2 text-xs font-semibold text-ash border border-white/15 bg-transparent rounded-buttons px-3 py-2 hover:bg-steel transition-fast">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
              Tải file CSV mẫu
            </button>
          </div>

          {/* Drop zone */}
          {!uploading ? (
            <div
              onDragOver={e => { e.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onClick={startUpload}
              className={`border-2 border-dashed rounded-cards p-14 text-center cursor-pointer transition-fast ${dragging ? 'border-iris-gleam bg-iris-gleam/10 scale-[1.01]' : 'border-white/15 bg-obsidian hover:border-iris-gleam/50 hover:bg-graphite/40'}`}>
              <div className="text-5xl mb-4 opacity-80">📂</div>
              <p className="font-semibold text-cloud mb-1">Kéo & thả file CSV vào đây</p>
              <p className="text-sm text-ash mb-4">hoặc nhấn để chọn file (tối đa 10MB)</p>
              <span className="px-5 py-2 rounded-buttons text-sm font-semibold bg-pure text-void inline-block">
                Chọn file CSV
              </span>
            </div>
          ) : (
            <div className="bg-graphite border border-white/10 rounded-cards p-8 text-center">
              <p className="font-semibold text-cloud mb-1">📄 giao_dich_thang8.csv</p>
              <p className="text-xs text-ash mb-4">Đang phân tích và nhận dạng danh mục...</p>
              <div className="max-w-sm mx-auto space-y-2">
                <ProgressBar pct={uploadPct} />
                <p className="text-xs text-ash">{Math.round(uploadPct)}% — Đang xử lý AI category suggestion...</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* STAGE: PREVIEW */}
      {stage === 'preview' && (
        <div className="space-y-4">
          {/* Summary */}
          <div className="grid grid-cols-3 gap-3">
            <div className="bg-graphite rounded-statblocks p-4 border border-white/10 text-center">
              <p className="text-2xl font-display text-cloud">{rows.length}</p>
              <p className="text-xs text-ash mt-0.5">Tổng dòng</p>
            </div>
            <div className="bg-graphite rounded-statblocks p-4 border border-success/30 text-center">
              <p className="text-2xl font-display text-success">{validCount}</p>
              <p className="text-xs text-success mt-0.5">✓ Hợp lệ</p>
            </div>
            <div className="bg-graphite rounded-statblocks p-4 border border-danger/30 text-center">
              <p className="text-2xl font-display text-danger">{invalidCount}</p>
              <p className="text-xs text-danger mt-0.5">✗ Không hợp lệ</p>
            </div>
          </div>

          {invalidCount > 0 && (
            <div className="bg-danger/10 border border-danger/30 rounded-cards p-4 flex items-start gap-3">
              <span className="text-danger text-lg flex-shrink-0">⚠️</span>
              <div className="flex-1">
                <p className="text-sm font-semibold text-cloud">{invalidCount} giao dịch không hợp lệ sẽ không được import</p>
                <p className="text-xs text-ash mt-0.5">Các dòng được tô đỏ bên dưới. Sửa file CSV và import lại nếu cần.</p>
              </div>
              <button onClick={() => setShowInvalid(v => !v)} className="text-xs text-ash border border-white/15 bg-transparent rounded-buttons px-2.5 py-1.5 hover:bg-steel transition-fast flex-shrink-0">
                {showInvalid ? 'Ẩn' : 'Xem lỗi'}
              </button>
            </div>
          )}

          {/* Table */}
          <div className="bg-graphite rounded-cards border border-white/10 overflow-hidden">
            <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
              <span className="text-xs font-mono uppercase tracking-wide text-ash">Xem trước dữ liệu</span>
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={showInvalid} onChange={e => setShowInvalid(e.target.checked)} className="accent-orchid-bloom w-3.5 h-3.5" />
                <span className="text-xs text-ash">Hiển thị dòng lỗi</span>
              </label>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-white/10 bg-white/[0.03]">
                    {['#', 'Ngày', 'Nội dung', 'Loại', 'Số tiền', 'Danh mục AI', 'Độ tin cậy', 'Trạng thái'].map(h => (
                      <th key={h} className="text-left py-2.5 px-3 text-xs font-mono uppercase tracking-wide text-fog whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.filter(r => showInvalid ? true : r.valid).map(row => (
                    <tr key={row.id} className={`border-b border-white/5 ${!row.valid ? 'bg-danger/10' : 'hover:bg-steel/40'} transition-fast`}>
                      <td className="py-2.5 px-3 text-xs text-fog">{row.id}</td>
                      <td className={`py-2.5 px-3 text-xs font-mono ${!row.date ? 'text-danger font-semibold' : 'text-ash'}`}>{row.date || '—'}</td>
                      <td className={`py-2.5 px-3 text-sm font-medium ${!row.desc ? 'text-danger' : 'text-cloud'}`}>{row.desc || <em className="not-italic text-danger/70">Trống</em>}</td>
                      <td className="py-2.5 px-3">
                        <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-medium ${row.type === 'thu' ? 'bg-success/15 text-success' : 'bg-danger/15 text-danger'}`}>
                          {row.type === 'thu' ? 'Thu' : 'Chi'}
                        </span>
                      </td>
                      <td className={`py-2.5 px-3 text-sm font-mono font-semibold ${row.type === 'thu' ? 'text-success' : 'text-danger'}`}>
                        {row.amount ? fmt(row.amount) : <span className="text-danger/70">0đ</span>}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-1.5">
                          <span className="text-iris-gleam text-xs">🤖</span>
                          <span className="text-xs text-ash">{row.aiCat}</span>
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-1.5">
                          <div className="w-12 bg-white/10 rounded-full h-1.5 overflow-hidden">
                            <div className="h-1.5 rounded-full" style={{ width: `${row.confidence}%`, background: row.confidence >= 90 ? 'var(--color-success)' : row.confidence >= 70 ? 'var(--color-warning)' : 'var(--color-danger)' }} />
                          </div>
                          <span className="text-xs text-ash">{row.confidence}%</span>
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        {row.valid
                          ? <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-success/15 text-success font-medium">✓ Hợp lệ</span>
                          : <div>
                              <span className="text-xs px-2 py-0.5 rounded-pillbuttons bg-danger/15 text-danger font-medium">✗ Lỗi</span>
                              <p className="text-xs text-danger mt-0.5">{row.error}</p>
                            </div>
                        }
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex gap-3">
            <button onClick={() => setStage('upload')} className="px-5 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
            <button onClick={() => setStage('confirming')}
              className="flex items-center gap-2 px-5 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
              Xác nhận import <strong>{validCount}</strong> giao dịch hợp lệ →
            </button>
          </div>
        </div>
      )}

      {/* STAGE: CONFIRMING */}
      {stage === 'confirming' && (
        <div className="bg-graphite rounded-cards border border-white/10 p-8 max-w-lg mx-auto text-center">
          <div className="w-16 h-16 rounded-full bg-iris-gleam/15 flex items-center justify-center mx-auto mb-4 text-3xl">📋</div>
          <h3 className="font-display text-xl text-cloud mb-2">Xác nhận import?</h3>
          <p className="text-sm text-ash mb-1">
            Sẽ thêm <strong className="text-success">{validCount} giao dịch hợp lệ</strong> vào tài khoản.
          </p>
          <p className="text-xs text-fog mb-6">{invalidCount} giao dịch không hợp lệ sẽ bị bỏ qua.</p>
          <div className="flex gap-3">
            <button onClick={() => setStage('preview')} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Quay lại</button>
            <button onClick={() => setStage('done')}
              className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
              Xác nhận import
            </button>
          </div>
        </div>
      )}

      {/* STAGE: DONE */}
      {stage === 'done' && (
        <div className="bg-graphite rounded-cards border border-white/10 p-10 max-w-lg mx-auto text-center">
          <div className="w-20 h-20 rounded-full bg-success/15 flex items-center justify-center mx-auto mb-5">
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="var(--color-success)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
          </div>
          <h3 className="font-display text-2xl text-cloud mb-2">Import thành công!</h3>
          <p className="text-ash mb-1">Đã thêm <strong className="text-success">{validCount} giao dịch</strong> vào tài khoản.</p>
          <p className="text-xs text-fog mb-6">{invalidCount} dòng không hợp lệ đã bị bỏ qua.</p>
          <div className="flex gap-3 justify-center">
            <button onClick={() => setStage('upload')} className="px-5 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Import thêm</button>
            <button onClick={() => router.push('/user/transactions')}
              className="px-5 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
              Xem giao dịch
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
