import type { SubscriptionTier } from '@/lib/api';

export interface PricingPlan {
  tier: SubscriptionTier;
  name: string;
  price: string;
  unit?: string;
  tagline: string;
  featured?: boolean;
  inheritsFrom?: string;
  features: string[];
}

// Single source of truth for plan copy/pricing — shared by the public landing page
// (components/landing/Pricing.tsx) and the logged-in Settings page, so the two never
// drift apart.
export const PRICING_PLANS: PricingPlan[] = [
  {
    tier: 'free',
    name: 'Free',
    price: '0đ',
    tagline: 'Mãi mãi miễn phí',
    features: [
      'Ghi chép ví và giao dịch thủ công, nhập thêm từ file CSV',
      'Tự động đồng bộ giao dịch từ ngân hàng và ví điện tử (SePay)',
      'Đặt ngân sách theo từng danh mục và tổng chi tiêu',
      'Theo dõi tối đa 2 mục tiêu tiết kiệm',
      'Xem báo cáo thu chi cơ bản',
      'Trò chuyện với AI — 10 tin nhắn/ngày',
    ],
  },
  {
    tier: 'plus',
    name: 'Plus',
    price: '49.000đ',
    unit: '/tháng',
    tagline: 'Để AI lo hết phần nhập liệu cho bạn',
    featured: true,
    inheritsFrom: 'Free',
    features: [
      'Trò chuyện với AI tới 300 tin/tháng, dùng model mạnh nhất',
      'Quét và nhập hoá đơn tự động bằng camera (OCR)',
      'Không giới hạn số mục tiêu tiết kiệm',
      'Xuất báo cáo ra file PDF hoặc Excel',
    ],
  },
  {
    tier: 'pro',
    name: 'Pro',
    price: '99.000đ',
    unit: '/tháng',
    tagline: 'Để Vunli chủ động lo cho bạn',
    inheritsFrom: 'Plus',
    features: [
      'AI đọc câu trả lời bằng giọng nói — tới 60 phút/tháng',
      'Chủ động cảnh báo rủi ro chi tiêu mỗi tuần',
      'Luôn được ưu tiên xử lý, không bao giờ bị gián đoạn',
      'Lưu trữ toàn bộ lịch sử trò chuyện, không giới hạn',
    ],
  },
];
