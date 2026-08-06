"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  type Category, type CsvImportPreview, type CsvImportRow,
  confirmCsvImport, listCategories, previewCsvImport,
} from '@/lib/api';

type Stage = 'upload' | 'preview' | 'confirming' | 'done';

const fmt = (n: number) => n.toLocaleString('vi-VN') + 'đ';
const formatDate = (iso: string) => {
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
};

const SAMPLE_CSV = 'date,description,type,amount,category,note\n'
  + '01/08/2025,Lương tháng 8,thu,15000000,Lương,\n'
  + '31/07/2025,Bún bò Huế,chi,65000,Ăn uống,\n'
  + '30/07/2025,Shopee,chi,450000,Mua sắm,\n';

function downloadSampleCsv() {
  const blob = new Blob([SAMPLE_CSV], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'mau_giao_dich.csv';
  a.click();
  URL.revokeObjectURL(url);
}

export default function ImportCSV() {
  const router = useRouter();
  const [stage, setStage] = useState<Stage>('upload');
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [showInvalid, setShowInvalid] = useState(false);
  const [fileName, setFileName] = useState('');
  const [preview, setPreview] = useState<CsvImportPreview | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoryChoice, setCategoryChoice] = useState<Record<number, number | null>>({});
  const [error, setError] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [importedCount, setImportedCount] = useState(0);

  const categoriesById: Record<number, Category> = Object.fromEntries(categories.map(c => [c.id, c]));

  const handleFile = async (file: File) => {
    setError('');
    setFileName(file.name);
    setUploading(true);
    try {
      const [previewResult, cats] = await Promise.all([previewCsvImport(file), listCategories()]);
      setPreview(previewResult);
      setCategories(cats);
      setCategoryChoice(
        Object.fromEntries(
          previewResult.rows.map(r => [r.row_number, r.matched_category_id ?? r.suggested_category_id ?? null])
        )
      );
      setStage('preview');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể xử lý file CSV.');
    } finally {
      setUploading(false);
    }
  };

  const setRowCategory = (rowNumber: number, categoryId: number | null) => {
    setCategoryChoice(prev => ({ ...prev, [rowNumber]: categoryId }));
  };

  const categorySource = (row: CsvImportRow): 'matched' | 'ai' | 'manual' | 'none' => {
    const current = categoryChoice[row.row_number] ?? null;
    if (current === null) return 'none';
    if (row.matched_category_id !== null && current === row.matched_category_id) return 'matched';
    if (row.suggested_category_id !== null && current === row.suggested_category_id) return 'ai';
    return 'manual';
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleFile(file);
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
    e.target.value = '';
  };

  const validRows = preview?.rows.filter(r => r.valid) ?? [];
  const invalidRows = preview?.rows.filter(r => !r.valid) ?? [];

  const handleConfirmImport = async () => {
    if (!preview) return;
    setConfirming(true);
    setError('');
    try {
      const rows = validRows.map(r => ({
        tx_date: r.tx_date!,
        description: r.description!,
        type: r.type!,
        amount: r.amount!,
        category_id: categoryChoice[r.row_number] ?? null,
        note: r.note,
      }));
      const result = await confirmCsvImport(rows);
      setImportedCount(result.imported);
      setStage('done');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể import giao dịch.');
    } finally {
      setConfirming(false);
    }
  };

  const categoryLabel = (row: CsvImportRow) => {
    if (row.matched_category_id) return categoriesById[row.matched_category_id]?.name ?? row.category_name;
    if (row.category_name) return `"${row.category_name}" (chưa khớp)`;
    return '—';
  };

  const reset = () => {
    setStage('upload');
    setPreview(null);
    setCategoryChoice({});
    setFileName('');
    setError('');
  };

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

      {error && (
        <div className="px-4 py-3 rounded-cards bg-danger/10 border border-danger/20 text-danger text-sm">{error}</div>
      )}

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
            <button onClick={downloadSampleCsv} className="mt-4 flex items-center gap-2 text-xs font-semibold text-ash border border-white/15 bg-transparent rounded-buttons px-3 py-2 hover:bg-steel transition-fast">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
              Tải file CSV mẫu
            </button>
          </div>

          {/* Drop zone */}
          {!uploading ? (
            <label
              onDragOver={e => { e.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              className={`block border-2 border-dashed rounded-cards p-14 text-center cursor-pointer transition-fast ${dragging ? 'border-iris-gleam bg-iris-gleam/10 scale-[1.01]' : 'border-white/15 bg-obsidian hover:border-iris-gleam/50 hover:bg-graphite/40'}`}>
              <input type="file" accept=".csv" onChange={handleFileInput} className="hidden" />
              <div className="text-5xl mb-4 opacity-80">📂</div>
              <p className="font-semibold text-cloud mb-1">Kéo & thả file CSV vào đây</p>
              <p className="text-sm text-ash mb-4">hoặc nhấn để chọn file (tối đa 10MB)</p>
              <span className="px-5 py-2 rounded-buttons text-sm font-semibold bg-pure text-void inline-block">
                Chọn file CSV
              </span>
            </label>
          ) : (
            <div className="bg-graphite border border-white/10 rounded-cards p-8 text-center">
              <p className="font-semibold text-cloud mb-1">📄 {fileName}</p>
              <p className="text-xs text-ash mb-4">Đang phân tích và kiểm tra dữ liệu...</p>
              <div className="max-w-sm mx-auto">
                <div className="w-full bg-white/10 rounded-full h-2 overflow-hidden">
                  <div className="h-2 rounded-full bg-iris-gleam animate-pulse" style={{ width: '100%' }} />
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* STAGE: PREVIEW */}
      {stage === 'preview' && preview && (
        <div className="space-y-4">
          {/* Summary */}
          <div className="grid grid-cols-3 gap-3">
            <div className="bg-graphite rounded-statblocks p-4 border border-white/10 text-center">
              <p className="text-2xl font-display text-cloud">{preview.total}</p>
              <p className="text-xs text-ash mt-0.5">Tổng dòng</p>
            </div>
            <div className="bg-graphite rounded-statblocks p-4 border border-success/30 text-center">
              <p className="text-2xl font-display text-success">{preview.valid_count}</p>
              <p className="text-xs text-success mt-0.5">✓ Hợp lệ</p>
            </div>
            <div className="bg-graphite rounded-statblocks p-4 border border-danger/30 text-center">
              <p className="text-2xl font-display text-danger">{preview.invalid_count}</p>
              <p className="text-xs text-danger mt-0.5">✗ Không hợp lệ</p>
            </div>
          </div>

          {preview.invalid_count > 0 && (
            <div className="bg-danger/10 border border-danger/30 rounded-cards p-4 flex items-start gap-3">
              <span className="text-danger text-lg flex-shrink-0">⚠️</span>
              <div className="flex-1">
                <p className="text-sm font-semibold text-cloud">{preview.invalid_count} giao dịch không hợp lệ sẽ không được import</p>
                <p className="text-xs text-ash mt-0.5">Các dòng được tô đỏ bên dưới. Sửa file CSV và tải lại nếu cần.</p>
              </div>
              <button onClick={() => setShowInvalid(v => !v)} className="text-xs text-ash border border-white/15 bg-transparent rounded-buttons px-2.5 py-1.5 hover:bg-steel transition-fast flex-shrink-0">
                {showInvalid ? 'Ẩn' : 'Xem lỗi'}
              </button>
            </div>
          )}

          {validRows.some(r => r.suggested_category_id !== null) && (
            <div className="bg-iris-gleam/10 border border-iris-gleam/30 rounded-cards p-4 flex items-start gap-3">
              <span className="text-iris-gleam text-lg flex-shrink-0">✨</span>
              <div className="flex-1">
                <p className="text-sm font-semibold text-cloud">Danh mục được AI gợi ý cho các giao dịch không có danh mục khớp sẵn</p>
                <p className="text-xs text-ash mt-0.5">Kiểm tra và chỉnh lại ở cột "Danh mục" bên dưới nếu AI đoán sai — không có gì được lưu cho tới khi bạn xác nhận import.</p>
              </div>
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
                    {['#', 'Ngày', 'Nội dung', 'Loại', 'Số tiền', 'Danh mục', 'Trạng thái'].map(h => (
                      <th key={h} className="text-left py-2.5 px-3 text-xs font-mono uppercase tracking-wide text-fog whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {(showInvalid ? preview.rows : validRows).map(row => (
                    <tr key={row.row_number} className={`border-b border-white/5 ${!row.valid ? 'bg-danger/10' : 'hover:bg-steel/40'} transition-fast`}>
                      <td className="py-2.5 px-3 text-xs text-fog">{row.row_number}</td>
                      <td className={`py-2.5 px-3 text-xs font-mono ${!row.tx_date ? 'text-danger font-semibold' : 'text-ash'}`}>{row.tx_date ? formatDate(row.tx_date) : '—'}</td>
                      <td className={`py-2.5 px-3 text-sm font-medium ${!row.description ? 'text-danger' : 'text-cloud'}`}>{row.description || <em className="not-italic text-danger/70">Trống</em>}</td>
                      <td className="py-2.5 px-3">
                        {row.type ? (
                          <span className={`text-xs px-2 py-0.5 rounded-pillbuttons font-medium ${row.type === 'thu' ? 'bg-success/15 text-success' : 'bg-danger/15 text-danger'}`}>
                            {row.type === 'thu' ? 'Thu' : 'Chi'}
                          </span>
                        ) : <span className="text-danger/70 text-xs">—</span>}
                      </td>
                      <td className={`py-2.5 px-3 text-sm font-mono font-semibold ${row.type === 'thu' ? 'text-success' : 'text-danger'}`}>
                        {row.amount ? fmt(row.amount) : <span className="text-danger/70">—</span>}
                      </td>
                      <td className="py-2.5 px-3 text-xs text-ash">
                        {row.valid ? (
                          <div className="flex flex-col gap-1 min-w-[160px]">
                            <select
                              value={categoryChoice[row.row_number] ?? ''}
                              onChange={e => setRowCategory(row.row_number, e.target.value ? Number(e.target.value) : null)}
                              className="text-xs bg-steel border border-white/10 rounded-inputs px-1.5 py-1 text-cloud focus:outline-none focus:border-iris-gleam/50"
                            >
                              <option value="">— Chưa phân loại —</option>
                              {categories.filter(c => c.type === row.type).map(c => (
                                <option key={c.id} value={c.id}>{c.icon} {c.name}</option>
                              ))}
                            </select>
                            {categorySource(row) === 'matched' && (
                              <span className="text-[10px] text-success">✓ Khớp chính xác</span>
                            )}
                            {categorySource(row) === 'ai' && (
                              <span className="text-[10px] text-iris-gleam">
                                ✨ AI gợi ý ({Math.round((row.suggestion_confidence ?? 0) * 100)}%)
                              </span>
                            )}
                          </div>
                        ) : categoryLabel(row)}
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
            <button onClick={reset} className="px-5 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Hủy</button>
            <button onClick={() => setStage('confirming')} disabled={preview.valid_count === 0}
              className="flex items-center gap-2 px-5 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast disabled:opacity-50">
              Xác nhận import <strong>{preview.valid_count}</strong> giao dịch hợp lệ →
            </button>
          </div>
        </div>
      )}

      {/* STAGE: CONFIRMING */}
      {stage === 'confirming' && preview && (
        <div className="bg-graphite rounded-cards border border-white/10 p-8 max-w-lg mx-auto text-center">
          <div className="w-16 h-16 rounded-full bg-iris-gleam/15 flex items-center justify-center mx-auto mb-4 text-3xl">📋</div>
          <h3 className="font-display text-xl text-cloud mb-2">Xác nhận import?</h3>
          <p className="text-sm text-ash mb-1">
            Sẽ thêm <strong className="text-success">{preview.valid_count} giao dịch hợp lệ</strong> vào tài khoản.
          </p>
          <p className="text-xs text-fog mb-6">{preview.invalid_count} giao dịch không hợp lệ sẽ bị bỏ qua.</p>
          <div className="flex gap-3">
            <button onClick={() => setStage('preview')} disabled={confirming} className="flex-1 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast disabled:opacity-50">Quay lại</button>
            <button onClick={handleConfirmImport} disabled={confirming}
              className="flex-1 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast disabled:opacity-60">
              {confirming ? 'Đang import...' : 'Xác nhận import'}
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
          <p className="text-ash mb-1">Đã thêm <strong className="text-success">{importedCount} giao dịch</strong> vào tài khoản.</p>
          {preview && preview.invalid_count > 0 && <p className="text-xs text-fog mb-6">{preview.invalid_count} dòng không hợp lệ đã bị bỏ qua.</p>}
          <div className="flex gap-3 justify-center">
            <button onClick={reset} className="px-5 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">Import thêm</button>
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
