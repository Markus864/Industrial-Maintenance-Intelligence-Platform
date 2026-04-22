import apiClient from './client';
import type { Asset, WorkOrder, Document, CreateAssetPayload } from '../types';

export async function listAssets(): Promise<Asset[]> {
  const response = await apiClient.get<Asset[]>('/assets/');
  return response.data;
}

export async function getAsset(assetId: number | string): Promise<Asset> {
  const response = await apiClient.get<Asset>(`/assets/${assetId}`);
  return response.data;
}

export async function createAsset(data: CreateAssetPayload): Promise<Asset> {
  const response = await apiClient.post<Asset>('/assets/', data);
  return response.data;
}

export async function updateAsset(
  assetId: number | string,
  data: Partial<CreateAssetPayload>
): Promise<Asset> {
  const response = await apiClient.patch<Asset>(`/assets/${assetId}`, data);
  return response.data;
}

export async function getAssetWorkOrders(assetId: number | string): Promise<WorkOrder[]> {
  const response = await apiClient.get<WorkOrder[]>(`/assets/${assetId}/work-orders`);
  return response.data;
}

export async function getAssetDocuments(assetId: number | string): Promise<Document[]> {
  const response = await apiClient.get<Document[]>(`/documents/${assetId}/tree`);
  return response.data;
}

export async function uploadDocument(assetId: string, file: File, docType: string): Promise<Document> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('doc_type', docType);
  const response = await apiClient.post<Document>(`/documents/${assetId}/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function reindexDocuments(assetId?: string): Promise<{ status: string; count: number }> {
  const suffix = assetId ? `?asset_id=${encodeURIComponent(assetId)}` : '';
  const response = await apiClient.post<{ status: string; count: number }>(`/documents/reindex${suffix}`);
  return response.data;
}

export function getQrCodeUrl(assetId: number | string): string {
  return `/api/v1/qr/${assetId}`;
}
