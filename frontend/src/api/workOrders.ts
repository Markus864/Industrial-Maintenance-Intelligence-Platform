import apiClient from './client';
import type { WorkOrder, CreateWorkOrderPayload } from '../types';

export interface ListWorkOrdersParams {
  asset_id?: number;
  status?: string;
  assigned_user_id?: number;
  skip?: number;
  limit?: number;
}

export async function listWorkOrders(params?: ListWorkOrdersParams): Promise<WorkOrder[]> {
  const response = await apiClient.get<WorkOrder[]>('/work-orders/', { params });
  return response.data;
}

export async function getWorkOrder(woId: number | string): Promise<WorkOrder> {
  const response = await apiClient.get<WorkOrder>(`/work-orders/${woId}`);
  return response.data;
}

export async function createWorkOrder(data: CreateWorkOrderPayload): Promise<WorkOrder> {
  const response = await apiClient.post<WorkOrder>('/work-orders/', data);
  return response.data;
}

export async function signOn(woId: number | string, payload?: Record<string, unknown>): Promise<WorkOrder> {
  const response = await apiClient.post<WorkOrder>(`/work-orders/${woId}/sign-on`, payload ?? {});
  return response.data;
}

export async function signOff(woId: number | string, payload: { corrective_action: string }): Promise<WorkOrder> {
  const response = await apiClient.post<WorkOrder>(`/work-orders/${woId}/sign-off`, payload);
  return response.data;
}

export async function submitCorrectiveAction(
  woId: number | string,
  corrective_action: string
): Promise<WorkOrder> {
  const response = await apiClient.post<WorkOrder>(`/work-orders/${woId}/corrective-action`, {
    corrective_action,
  });
  return response.data;
}
