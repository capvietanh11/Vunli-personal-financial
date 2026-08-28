import { Check } from "lucide-react";

interface Plan {
  name: string;
  price: string;
  unit?: string;
  tagline: string;
  cta: string;
  featured?: boolean;
  inheritsFrom?: string;
  features: string[];
}

const plans: Plan[] = [
  {
    name: "Free",
    price: "0đ",
    tagline: "Mãi mãi miễn phí",
    cta: "Dùng thử miễn phí",
    features: [
      "Ví, giao dịch thủ công & import CSV",
      "Ngân sách theo danh mục & tổng",
      "Tối đa 2 mục tiêu tiết kiệm",
      "Báo cáo cơ bản",
      "AI chat — 10 tin nhắn/ngày",
    ],
  },
  {
    name: "Plus",
    price: "39.000đ",
    unit: "/tháng",
    tagline: "Cho người muốn AI lo phần nhập liệu",
    cta: "Nâng cấp lên Plus",
    featured: true,
    inheritsFrom: "Free",
    features: [
      "AI chat tới 300 tin/tháng, dùng model chính",
      "Đồng bộ ngân hàng / ví điện tử tự động",
      "Quét hoá đơn bằng camera (OCR)",
      "Mục tiêu tiết kiệm không giới hạn",
      "Xuất báo cáo PDF / Excel",
    ],
  },
  {
    name: "Pro",
    price: "69.000đ",
    unit: "/tháng",
    tagline: "Cho người muốn Vunli chủ động hơn",
    cta: "Nâng cấp lên Pro",
    inheritsFrom: "Plus",
    features: [
      "Giọng nói AI đọc câu trả lời — tới 60 phút/tháng",
      "Cảnh báo rủi ro chi tiêu chủ động hàng tuần",
      "Ưu tiên xử lý, không rớt về model dự phòng",
      "Lưu trữ lịch sử trò chuyện không giới hạn",
    ],
  },
];

export function Pricing() {
  return (
    <div id="pricing" className="mx-auto max-w-6xl px-6 py-24">
      <div className="mx-auto mb-5 max-w-xl text-center">
        <span className="mb-[18px] inline-flex items-center gap-1.5 rounded-full border border-emerald-100 bg-emerald-50 px-3 py-[5px] text-[12.5px] font-bold uppercase tracking-wide text-emerald-700">
          Bảng giá
        </span>
        <h2 className="font-landing-heading text-[34px] font-extrabold tracking-tight text-navy text-balance">
          Miễn phí để bắt đầu, nâng cấp khi bạn cần nhiều hơn
        </h2>
        <p className="mt-3 text-[15.5px] leading-relaxed text-muted">
          Theo dõi chi tiêu cơ bản luôn miễn phí. Trả phí chỉ khi bạn muốn AI làm nhiều việc hơn cho bạn.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3 lg:items-stretch">
        {plans.map((plan) => (
          <div
            key={plan.name}
            className={
              plan.featured
                ? "relative flex flex-col rounded-[20px] border-2 border-emerald-600 bg-white p-[30px] pt-[34px] shadow-[0_4px_6px_rgba(5,150,105,0.05),0_20px_40px_rgba(5,150,105,0.14)] lg:-translate-y-2"
                : "relative flex flex-col rounded-[20px] border border-slate-100 bg-white p-[30px] pt-[30px] shadow-[0_1px_2px_rgba(15,23,42,0.06),0_8px_24px_rgba(15,23,42,0.06)]"
            }
          >
            {plan.featured && (
              <span className="absolute -top-[13px] left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-emerald-600 px-3.5 py-[5px] text-[11.5px] font-bold tracking-wide text-white shadow-[0_4px_10px_rgba(5,150,105,0.35)]">
                Phổ biến nhất
              </span>
            )}

            <div
              className={
                plan.featured
                  ? "mb-2.5 text-[13px] font-bold uppercase tracking-wide text-emerald-700"
                  : "mb-2.5 text-[13px] font-bold uppercase tracking-wide text-muted"
              }
            >
              {plan.name}
            </div>

            <div className="mb-1.5 flex items-baseline gap-1">
              <span className="text-[34px] font-extrabold tracking-tight text-navy">{plan.price}</span>
              {plan.unit && <span className="text-sm font-medium text-muted">{plan.unit}</span>}
            </div>
            <div className="mb-[22px] min-h-[18px] text-[13px] text-muted">{plan.tagline}</div>

            <a
              href="/register"
              className={
                plan.featured
                  ? "mb-[26px] flex h-11 items-center justify-center rounded-xl bg-emerald-600 text-[14.5px] font-semibold text-white transition-colors hover:bg-emerald-700"
                  : plan.name === "Pro"
                    ? "mb-[26px] flex h-11 items-center justify-center rounded-xl border border-navy text-[14.5px] font-semibold text-navy transition-colors hover:bg-navy hover:text-white"
                    : "mb-[26px] flex h-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-[14.5px] font-semibold text-navy transition-colors hover:border-slate-300 hover:bg-slate-50"
              }
            >
              {plan.cta}
            </a>

            <ul className="flex flex-1 flex-col gap-3.5">
              {plan.inheritsFrom && (
                <li className="text-[13px] font-semibold text-muted">
                  Tất cả của {plan.inheritsFrom}, cộng thêm:
                </li>
              )}
              {plan.features.map((feature) => (
                <li key={feature} className="flex items-start gap-2.5 text-[13.8px] leading-relaxed text-slate-700">
                  <span
                    className={
                      plan.featured
                        ? "mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-emerald-100"
                        : "mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-emerald-50"
                    }
                  >
                    <Check className="h-[11px] w-[11px] text-emerald-600" strokeWidth={3} />
                  </span>
                  {feature}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <p className="mt-9 text-center text-[13px] text-muted">
        Cần cho nhóm/gia đình?{" "}
        <a href="#cta" className="font-semibold text-emerald-700 hover:text-emerald-800">
          Liên hệ chúng tôi
        </a>
      </p>
    </div>
  );
}
