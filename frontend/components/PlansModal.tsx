"use client";

import { useEffect, useState } from 'react';
import { Check, X } from 'lucide-react';
import { type Subscription, requestSubscriptionUpgrade } from '@/lib/api';
import { PRICING_PLANS } from '@/lib/pricingPlans';

const TIER_RANK: Record<Subscription['tier'], number> = { free: 0, plus: 1, pro: 2 };

interface Props {
  open: boolean;
  onClose: () => void;
  subscription: Subscription | null;
  onChanged: (subscription: Subscription) => void;
}

// Self-service plan switch, reachable from anywhere via UserSidebarLayout's header
// "Nâng cấp" button (and Settings' own "Đổi gói") — the only place left to see/change
// plans now that the old full-width "Các gói" section is gone from Settings.
export function PlansModal({ open, onClose, subscription, onChanged }: Props) {
  const [switching, setSwitching] = useState<Subscription['tier'] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open || !subscription) return null;

  const handleSwitch = async (tier: Subscription['tier']) => {
    setSwitching(tier);
    setError('');
    try {
      onChanged(await requestSubscriptionUpgrade(tier));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Không thể đổi gói.');
    } finally {
      setSwitching(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/55 p-4" onClick={onClose}>
      <div
        className="relative w-full max-w-[1080px] max-h-[90vh] overflow-y-auto rounded-[20px] bg-white p-6 sm:p-9 shadow-2xl"
        onClick={e => e.stopPropagation()}
      >
        <button onClick={onClose} aria-label="Đóng"
          className="absolute top-4 right-4 flex h-9 w-9 items-center justify-center rounded-full bg-slate-100 text-slate-500 hover:bg-slate-200 transition-colors">
          <X className="h-4 w-4" />
        </button>

        <h2 className="text-lg font-bold text-slate-900 mb-1">Chọn gói phù hợp với bạn</h2>
        <p className="text-xs text-slate-500 mb-6">Chưa có cổng thanh toán thật — bấm để đổi gói ngay lập tức, dùng thử thoải mái mọi gói.</p>

        {error && (
          <div className="px-4 py-3 mb-4 rounded-2xl bg-red-50 border border-red-200 text-red-600 text-sm">{error}</div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 lg:items-stretch">
          {PRICING_PLANS.map(plan => {
            const isCurrent = subscription.tier === plan.tier;
            const isDowngrade = TIER_RANK[plan.tier] < TIER_RANK[subscription.tier];
            return (
              <div
                key={plan.tier}
                className={
                  isCurrent
                    ? 'relative flex flex-col rounded-[20px] border-2 border-slate-900 bg-white p-[30px] pt-[30px] shadow-[0_1px_2px_rgba(15,23,42,0.06),0_8px_24px_rgba(15,23,42,0.06)]'
                    : plan.featured
                      ? 'relative flex flex-col rounded-[20px] border-2 border-emerald-600 bg-white p-[30px] pt-[34px] shadow-[0_4px_6px_rgba(5,150,105,0.05),0_20px_40px_rgba(5,150,105,0.14)] lg:-translate-y-2'
                      : 'relative flex flex-col rounded-[20px] border border-slate-100 bg-white p-[30px] pt-[30px] shadow-[0_1px_2px_rgba(15,23,42,0.06),0_8px_24px_rgba(15,23,42,0.06)]'
                }
              >
                {plan.featured && !isCurrent && (
                  <span className="absolute -top-[13px] left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-emerald-600 px-3.5 py-[5px] text-[11.5px] font-bold tracking-wide text-white shadow-[0_4px_10px_rgba(5,150,105,0.35)]">
                    Phổ biến nhất
                  </span>
                )}

                <div className={plan.featured ? 'mb-2.5 text-[13px] font-bold uppercase tracking-wide text-emerald-700' : 'mb-2.5 text-[13px] font-bold uppercase tracking-wide text-muted'}>
                  {plan.name}
                </div>

                <div className="mb-1.5 flex items-baseline gap-1">
                  <span className="text-[34px] font-extrabold tracking-tight text-navy">{plan.price}</span>
                  {plan.unit && <span className="text-sm font-medium text-muted">{plan.unit}</span>}
                </div>
                <div className="mb-[22px] min-h-[18px] text-[13px] text-muted">{plan.tagline}</div>

                {isCurrent ? (
                  <span className="mb-[26px] flex h-11 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-[14.5px] font-semibold text-slate-400">
                    Gói hiện tại
                  </span>
                ) : (
                  <button onClick={() => handleSwitch(plan.tier)} disabled={switching !== null}
                    className={
                      plan.featured
                        ? 'mb-[26px] flex h-11 items-center justify-center rounded-xl bg-emerald-600 text-[14.5px] font-semibold text-white transition-colors hover:bg-emerald-700 disabled:opacity-60'
                        : 'mb-[26px] flex h-11 items-center justify-center rounded-xl border border-navy text-[14.5px] font-semibold text-navy transition-colors hover:bg-navy hover:text-white disabled:opacity-60'
                    }>
                    {switching === plan.tier ? 'Đang đổi...' : isDowngrade ? `Chuyển về ${plan.name}` : `Nâng cấp lên ${plan.name}`}
                  </button>
                )}

                <ul className="flex flex-1 flex-col gap-3.5">
                  {plan.inheritsFrom && (
                    <li className="text-[13px] font-semibold text-muted">Tất cả của {plan.inheritsFrom}, cộng thêm:</li>
                  )}
                  {plan.features.map(feature => (
                    <li key={feature} className="flex items-start gap-2.5 text-[13.8px] leading-relaxed text-slate-700">
                      <span className={plan.featured ? 'mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-emerald-100' : 'mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-emerald-50'}>
                        <Check className="h-[11px] w-[11px] text-emerald-600" strokeWidth={3} />
                      </span>
                      {feature}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
