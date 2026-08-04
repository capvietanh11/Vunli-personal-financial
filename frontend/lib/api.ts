const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });

  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    throw new Error(detail || `Request failed (${res.status})`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

function toQueryString(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value));
  }
  const qs = search.toString();
  return qs ? `?${qs}` : '';
}

// ---- Chat ----

export interface ChatResponse {
  response: string;
  analysis: string;
  proposal_ids: number[];
}

export async function sendChatMessage(message: string): Promise<ChatResponse> {
  return request('/api/v1/chat', { method: 'POST', body: JSON.stringify({ message }) });
}

// ---- HITL Proposals ----

export type ApprovalStatus = 'pending' | 'approved' | 'rejected';

export interface Proposal {
  id: number;
  user_id: number | null;
  action: string;
  old_value: string | null;
  new_value: string | null;
  category_name: string | null;
  approval: ApprovalStatus;
  result: string;
  created_at: string;
}

export async function getProposal(id: number): Promise<Proposal> {
  return request(`/api/v1/proposals/${id}`);
}

export async function approveProposal(id: number): Promise<Proposal> {
  return request(`/api/v1/proposals/${id}/approve`, { method: 'POST' });
}

export async function rejectProposal(id: number): Promise<Proposal> {
  return request(`/api/v1/proposals/${id}/reject`, { method: 'POST' });
}

// ---- Categories ----

export type TxType = 'chi' | 'thu';

export interface Category {
  id: number;
  name: string;
  icon: string;
  color: string;
  type: TxType;
  is_default: boolean;
}

export async function listCategories(type?: TxType): Promise<Category[]> {
  return request(`/api/v1/categories${toQueryString({ type })}`);
}

// ---- Transactions ----

export type TxStatus = 'hoan_thanh' | 'cho_xu_ly';

export interface Transaction {
  id: number;
  user_id: number;
  category_id: number | null;
  tx_date: string;
  description: string;
  type: TxType;
  amount: number;
  payment_method: string | null;
  note: string | null;
  status: TxStatus;
  source: string;
  created_at: string;
}

export interface TransactionInput {
  tx_date: string;
  description: string;
  type: TxType;
  category_id?: number | null;
  amount: number;
  payment_method?: string | null;
  note?: string | null;
}

export async function listTransactions(
  filters: { type?: TxType; category_id?: number; search?: string; page?: number; per_page?: number } = {}
): Promise<Transaction[]> {
  return request(`/api/v1/transactions${toQueryString(filters)}`);
}

export async function createTransaction(payload: TransactionInput): Promise<Transaction> {
  return request('/api/v1/transactions', { method: 'POST', body: JSON.stringify(payload) });
}

export async function updateTransaction(id: number, payload: Partial<TransactionInput>): Promise<Transaction> {
  return request(`/api/v1/transactions/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
}

export async function deleteTransaction(id: number): Promise<void> {
  return request(`/api/v1/transactions/${id}`, { method: 'DELETE' });
}

// ---- Budgets ----

export interface Budget {
  id: number;
  user_id: number;
  category_id: number;
  category_name: string;
  period: string;
  limit_amount: number;
  spent: number;
}

export async function listBudgets(period: string): Promise<Budget[]> {
  return request(`/api/v1/budgets${toQueryString({ period })}`);
}

export async function createBudget(payload: { category_id: number; period: string; limit_amount: number }): Promise<Budget> {
  return request('/api/v1/budgets', { method: 'POST', body: JSON.stringify(payload) });
}

// ---- Goals ----

export interface Goal {
  id: number;
  user_id: number;
  name: string;
  icon: string;
  target_amount: number;
  saved_amount: number;
  deadline: string | null;
  created_at: string;
}

export async function listGoals(): Promise<Goal[]> {
  return request('/api/v1/goals');
}

export async function createGoal(payload: {
  name: string;
  icon?: string;
  target_amount: number;
  deadline?: string | null;
}): Promise<Goal> {
  return request('/api/v1/goals', { method: 'POST', body: JSON.stringify(payload) });
}

export async function contributeToGoal(id: number, amount: number): Promise<Goal> {
  return request(`/api/v1/goals/${id}/contribute`, { method: 'PATCH', body: JSON.stringify({ amount }) });
}
