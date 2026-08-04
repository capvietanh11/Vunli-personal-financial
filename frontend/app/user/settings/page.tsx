"use client";

export default function Settings() {
  return (
    <div className="p-6 space-y-5 max-w-2xl">
      <div>
        <h2 className="text-xl font-display text-cloud">Cài đặt</h2>
        <p className="text-sm text-ash mt-0.5">Quản lý thông tin tài khoản và tùy chỉnh ứng dụng</p>
      </div>

      <div className="bg-graphite rounded-cards border border-white/10 p-5">
        <h3 className="font-display text-cloud mb-4">Thông tin cá nhân</h3>
        <div className="flex items-center gap-4 mb-5">
          <div className="w-16 h-16 rounded-cards flex items-center justify-center bg-iris-gleam text-void text-2xl font-bold">N</div>
          <div>
            <p className="font-semibold text-cloud">Nguyễn Minh Anh</p>
            <p className="text-sm text-ash">user@finmate.vn</p>
            <button className="text-xs text-iris-gleam font-medium mt-1 hover:underline">Thay đổi ảnh đại diện</button>
          </div>
        </div>
        <div className="space-y-3">
          {[
            { label: 'Họ và tên', value: 'Nguyễn Minh Anh' },
            { label: 'Email', value: 'user@finmate.vn' },
            { label: 'Số điện thoại', value: '0901234567' },
          ].map(f => (
            <div key={f.label}>
              <label className="block text-xs font-medium text-ash mb-1">{f.label}</label>
              <input type="text" defaultValue={f.value}
                className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam" />
            </div>
          ))}
          <button className="px-5 py-2.5 rounded-buttons bg-pure text-void text-sm font-semibold hover:opacity-90 transition-fast">
            Lưu thay đổi
          </button>
        </div>
      </div>

      <div className="bg-graphite rounded-cards border border-white/10 p-5">
        <h3 className="font-display text-cloud mb-4">Bảo mật</h3>
        <div className="space-y-3">
          {[
            { label: 'Mật khẩu hiện tại', placeholder: '••••••••' },
            { label: 'Mật khẩu mới', placeholder: '••••••••' },
            { label: 'Xác nhận mật khẩu mới', placeholder: '••••••••' },
          ].map(f => (
            <div key={f.label}>
              <label className="block text-xs font-medium text-ash mb-1">{f.label}</label>
              <input type="password" placeholder={f.placeholder}
                className="w-full px-3 py-2.5 rounded-inputs border border-white/15 bg-obsidian text-cloud text-sm focus:outline-none focus:ring-2 focus:ring-iris-gleam placeholder:text-fog" />
            </div>
          ))}
          <button className="px-5 py-2.5 rounded-buttons border border-white/15 text-sm font-semibold text-ash hover:bg-steel transition-fast">
            Đổi mật khẩu
          </button>
        </div>
      </div>

      <div className="bg-graphite rounded-cards border border-white/10 p-5">
        <h3 className="font-display text-cloud mb-4">Thông báo</h3>
        {[
          { label: 'Cảnh báo vượt ngân sách', desc: 'Thông báo khi chi tiêu vượt quá ngân sách' },
          { label: 'Báo cáo tuần', desc: 'Nhận báo cáo tổng hợp hàng tuần' },
          { label: 'Đề xuất từ FinMate AI', desc: 'Nhận gợi ý tiết kiệm từ AI' },
        ].map(n => (
          <div key={n.label} className="flex items-center justify-between py-3 border-b border-white/5 last:border-0">
            <div>
              <p className="text-sm font-medium text-cloud">{n.label}</p>
              <p className="text-xs text-ash mt-0.5">{n.desc}</p>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input type="checkbox" defaultChecked className="sr-only peer" />
              <div className="w-9 h-5 bg-steel peer-focus:ring-2 peer-focus:ring-iris-gleam/50 rounded-full peer peer-checked:bg-iris-gleam after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:bg-pure after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:after:translate-x-4" />
            </label>
          </div>
        ))}
      </div>
    </div>
  );
}
