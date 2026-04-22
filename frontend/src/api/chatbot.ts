import apiClient from './client';
import type { ChatCitation, ChatMessage, FiveWhys } from '../types';

export async function sendChat(
  workOrderId: number,
  messages: ChatMessage[],
): Promise<{ message: string; model: string; citations: ChatCitation[] }> {
  const response = await apiClient.post('/chatbot/chat', {
    work_order_id: workOrderId,
    messages,
  });
  return response.data;
}

export async function refineCorrectiveAction(
  workOrderId: number,
  corrective_action: string,
): Promise<{ refined: string; model: string }> {
  const response = await apiClient.post('/chatbot/refine-corrective-action', {
    work_order_id: workOrderId,
    corrective_action,
  });
  return response.data;
}

export async function getFiveWhys(woId: string): Promise<FiveWhys> {
  const response = await apiClient.get<FiveWhys>(`/chatbot/five-whys/${woId}`);
  return response.data;
}

export async function triggerFiveWhys(woId: string): Promise<void> {
  await apiClient.post(`/chatbot/five-whys/${woId}/trigger`);
}
