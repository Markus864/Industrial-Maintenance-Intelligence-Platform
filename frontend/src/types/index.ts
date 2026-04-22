export interface Asset {
  id: number;
  asset_id: string;
  name: string;
  description: string | null;
  location: string;
  plc_ip_address: string | null;
  plc_rack: number | null;
  plc_slot: number | null;
  qr_code_url: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type WorkOrderStatus = 'open' | 'in_progress' | 'completed' | 'closed';

export interface WorkOrder {
  id: number;
  wo_id: string;
  asset_id: number;
  assigned_user_id: number | null;
  status: WorkOrderStatus;
  description: string;
  corrective_action_raw: string | null;
  corrective_action_refined: string | null;
  sign_on_at: string | null;
  sign_off_at: string | null;
  downtime_minutes: number | null;
  five_whys_triggered: boolean;
  created_at: string;
  updated_at: string;
}

export interface Document {
  id: number;
  asset_id: number;
  doc_type: string;
  title: string;
  filename: string;
  file_size_bytes: number | null;
  content_hash: string | null;
  indexed_at?: string | null;
  synced_at: string;
}

export interface User {
  id: number;
  phone_number: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthState {
  token: string | null;
  user_id: number | null;
  role: string | null;
  login: (token: string, user_id: number, role: string) => void;
  logout: () => void;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user_id: number;
  role: string;
}

export interface CreateAssetPayload {
  asset_id: string;
  name: string;
  location: string;
  description?: string;
  plc_ip_address?: string;
  plc_rack?: number;
  plc_slot?: number;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  citations?: ChatCitation[];
}

export interface ChatCitation {
  kind: string;
  title: string;
  detail: string;
}

export interface FiveWhys {
  id: number;
  work_order_id: number;
  why_1: string | null;
  why_2: string | null;
  why_3: string | null;
  why_4: string | null;
  why_5: string | null;
  root_cause: string | null;
  corrective_action_recommendation: string | null;
  generated_by_model: string | null;
  generated_at: string;
}

export interface CreateWorkOrderPayload {
  wo_id: string;
  asset_id: number;
  description: string;
  assigned_user_id?: number;
}

export interface SignOffPayload {
  corrective_action: string;
}

export interface DashboardSummary {
  asset_count: number;
  document_count: number;
  open_work_orders: number;
  in_progress_work_orders: number;
  completed_work_orders_7d: number;
  plc_events_24h: number;
  five_whys_ready: number;
}

export interface DowntimeRow {
  asset_id: string;
  asset_name: string;
  work_order_count: number;
  total_downtime_minutes: number;
  five_whys_count: number;
}

export interface DowntimeReport {
  from_date: string;
  to_date: string;
  rows: DowntimeRow[];
  total_downtime_minutes: number;
}
