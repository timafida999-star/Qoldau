import { apiClient } from "./client";
import type { ChatInfo, ChatMessage, ChatSummary } from "@/types";

export const CHATS_READ_EVENT = "qoldau:chats-read";

export async function fetchChats(): Promise<ChatSummary[]> {
  const { data } = await apiClient.get<ChatSummary[]>("/chats");
  return data;
}

export async function fetchUnreadChatsCount(): Promise<number> {
  const { data } = await apiClient.get<{ count: number }>("/chats/unread-count");
  return data.count;
}

export async function markChatRead(chatId: string): Promise<number> {
  const { data } = await apiClient.post<{ count: number }>(`/chats/${chatId}/read`);
  window.dispatchEvent(new CustomEvent<number>(CHATS_READ_EVENT, { detail: data.count }));
  return data.count;
}

export async function fetchChat(chatId: string): Promise<ChatInfo> {
  const { data } = await apiClient.get<ChatInfo>(`/chats/${chatId}`);
  return data;
}

export async function fetchMessages(chatId: string): Promise<ChatMessage[]> {
  const { data } = await apiClient.get<ChatMessage[]>(`/chats/${chatId}/messages`);
  return data;
}
