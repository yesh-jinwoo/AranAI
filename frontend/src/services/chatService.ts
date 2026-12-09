import { env } from '@/lib/env';
import { apiClient } from './apiClient';
import { endpoints } from './endpoints';
import {
  mockConfirmCategory,
  mockGetMessages,
  mockResetConversation,
  mockSendMessage,
} from './mocks/mockChat';
import type { ChatMessage, ChatTurnResult, SendMessageRequest } from '@/types/chat';
import type { Incident } from '@/types/incident';

export const chatService = {
  async getMessages(incidentId: string): Promise<ChatMessage[]> {
    if (env.isMock) return mockGetMessages(incidentId);
    const response = await apiClient.get<{ items: ChatMessage[] }>(
      endpoints.incidents.messages(incidentId),
    );
    return response.items;
  },

  async sendMessage(incidentId: string, input: SendMessageRequest): Promise<ChatTurnResult> {
    if (env.isMock) return mockSendMessage(incidentId, input);
    return apiClient.post<ChatTurnResult>(endpoints.incidents.messages(incidentId), input, { timeoutMs: 130000 });
  },

  async confirmCategory(incidentId: string, categoryCode: string): Promise<ChatTurnResult> {
    if (env.isMock) return mockConfirmCategory(incidentId, categoryCode);
    return apiClient.post<ChatTurnResult>(endpoints.incidents.confirmCategory(incidentId), {
      category: categoryCode,
      confirmedByUser: true,
    });
  },

  async resetConversation(incidentId: string): Promise<Incident> {
    if (env.isMock) return mockResetConversation(incidentId);
    return apiClient.delete<Incident>(endpoints.incidents.messages(incidentId));
  },
};
