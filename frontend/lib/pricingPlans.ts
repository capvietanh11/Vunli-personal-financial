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
      'Ví, giao dịch thủ công & import CSV',
      'Đồng bộ ngân hàng / ví điện tử tự động (SePay)',
      'Ngân sách theo danh mục & tổng',
      'Tối đa 2 mục tiêu tiết kiệm',
      'Báo cáo cơ bản',
      'AI chat — 10 tin nhắn/ngày',
    ],
  },
  {
    tier: 'plus',
    name: 'Plus',
    price: '39.000đ',
    unit: '/tháng',
    tagline: 'Cho người muốn AI lo phần nhập liệu',
    featured: true,
    inheritsFrom: 'Free',
    features: [
      'AI chat tới 300 tin/tháng, dùng model chính',
      'Quét hoá đơn bằng camera (OCR)',
      'Mục tiêu tiết kiệm không giới hạn',
      'Xuất báo cáo PDF / Excel',
    ],
  },
  {
    tier: 'pro',
    name: 'Pro',
    price: '69.000đ',
    unit: '/tháng',
    tagline: 'Cho người muốn Vunli chủ động hơn',
    inheritsFrom: 'Plus',
    features: [
      'Giọng nói AI đọc câu trả lời — tới 60 phút/tháng',
      'Cảnh báo rủi ro chi tiêu chủ động hàng tuần',
      'Ưu tiên xử lý, không rớt về model dự phòng',
      'Lưu trữ lịch sử trò chuyện không giới hạn',
    ],
  },
];
