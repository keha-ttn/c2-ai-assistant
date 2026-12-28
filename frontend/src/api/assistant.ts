import { apiClient } from "./client";

export type AssistantChatRequest = {
  message: string;
  session_id?: string | null;
};

export type AssistantQuickReply = {
  label: string;
  message: string;
};

export type AssistantChatResponse = {
  session_id: string;
  reply: string;
  sources: string[];
  quick_replies: AssistantQuickReply[];
  metadata: Record<string, unknown>;
};

export async function postAssistantChat(
  body: AssistantChatRequest,
): Promise<AssistantChatResponse> {
  const { data } = await apiClient.post<AssistantChatResponse>(
    "/assistant/chat",
    body,
  );
  return data;
}

export type AssistantHistoryMessage = {
  role: string;
  content: string;
  sources: string[];
  quick_replies: AssistantQuickReply[];
};

export type AssistantHistoryResponse = {
  session_id: string;
  messages: AssistantHistoryMessage[];
};

export async function getAssistantHistory(
  sessionId: string,
): Promise<AssistantHistoryResponse> {
  const { data } = await apiClient.get<AssistantHistoryResponse>(
    `/assistant/sessions/${encodeURIComponent(sessionId)}/messages`,
  );
  return data;
}

export type AssistantSessionSummary = {
  session_id: string;
  updated_at: string;
  preview: string | null;
  message_count: number;
};

export type AssistantSessionListResponse = {
  sessions: AssistantSessionSummary[];
};

export async function listAssistantSessions(): Promise<AssistantSessionListResponse> {
  const { data } =
    await apiClient.get<AssistantSessionListResponse>("/assistant/sessions");
  return data;
}