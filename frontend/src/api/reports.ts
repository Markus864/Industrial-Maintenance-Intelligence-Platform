import apiClient from './client';
import type { DashboardSummary, DowntimeReport } from '../types';

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const response = await apiClient.get<DashboardSummary>('/reports/summary');
  return response.data;
}


export async function getDowntimeReport(days = 30): Promise<DowntimeReport> {
  const response = await apiClient.get<DowntimeReport>(`/reports/downtime?days=${days}`);
  return response.data;
}
