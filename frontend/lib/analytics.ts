import type { Category, Transaction } from './api';

export interface MonthBucket {
  month: string; // "YYYY-MM"
  income: number;
  expense: number;
}

/** Sums income/expense per calendar month across all given transactions. */
export function groupByMonth(transactions: Transaction[]): MonthBucket[] {
  const map = new Map<string, MonthBucket>();
  for (const tx of transactions) {
    const key = tx.tx_date.slice(0, 7);
    if (!map.has(key)) map.set(key, { month: key, income: 0, expense: 0 });
    const bucket = map.get(key)!;
    if (tx.amount > 0) bucket.income += tx.amount;
    else bucket.expense += Math.abs(tx.amount);
  }
  return Array.from(map.values()).sort((a, b) => a.month.localeCompare(b.month));
}

export interface CategoryTotal {
  categoryId: number | null;
  name: string;
  value: number;
  color: string;
}

/** Sums expense transactions by category, optionally scoped to one "YYYY-MM" period. */
export function groupExpensesByCategory(
  transactions: Transaction[],
  categories: Category[],
  period?: string
): CategoryTotal[] {
  const byId = Object.fromEntries(categories.map(c => [c.id, c]));
  const totals = new Map<number | null, number>();
  for (const tx of transactions) {
    if (tx.amount >= 0) continue;
    if (period && !tx.tx_date.startsWith(period)) continue;
    totals.set(tx.category_id, (totals.get(tx.category_id) ?? 0) + Math.abs(tx.amount));
  }
  return Array.from(totals.entries())
    .map(([id, value]) => ({
      categoryId: id,
      name: id !== null ? (byId[id]?.name ?? 'Khác') : 'Khác',
      value,
      color: id !== null ? (byId[id]?.color ?? '#94a3b8') : '#94a3b8',
    }))
    .sort((a, b) => b.value - a.value);
}

export function monthShortLabel(ym: string): string {
  const [, m] = ym.split('-');
  return `T${Number(m)}`;
}

export function pctChange(current: number, previous: number): number {
  if (!previous) return 0;
  return Math.round(((current - previous) / previous) * 100);
}
