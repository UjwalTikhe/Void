import { api } from '@/lib/axios';
import { env } from '@/config/env';
import { getAccessToken, clearAccessToken } from '@/features/auth/tokenStorage';
import type {
  ChatMessage,
  ChatResponse,
  ChatStreamEvent,
  SendMessageInput,
  StreamHandlers,
} from '../types/chat.types';

// A turn can run tools first (profiling, the analysis pipeline, a sandboxed
// script) and then word the answer, and on CPU-only inference the model call
// alone passes the default 30s axios timeout.
const CHAT_TIMEOUT_MS = 300_000;

function requestBody(projectId: string, input: SendMessageInput) {
  return {
    project_id: projectId,
    message: input.message,
    dataset_id: input.datasetId ?? null,
    chart_id: input.chartId ?? null,
    selection: input.selection ?? null,
    workspace_id: input.workspaceId ?? null,
    powerbi_dataset_id: input.powerbiDatasetId ?? null,
  };
}

/** The server's own sentence when it sent one, never a raw status code. */
async function failureMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    return body?.error?.message || body?.detail || 'The assistant could not answer.';
  } catch {
    return 'The assistant could not answer.';
  }
}

export const chatApi = {
  /**
   * One turn, delivered while it happens. fetch is used because axios cannot
   * read a response body incrementally in the browser.
   */
  streamMessage: async (
    projectId: string,
    input: SendMessageInput,
    handlers: StreamHandlers,
  ): Promise<ChatResponse> => {
    const token = getAccessToken();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), CHAT_TIMEOUT_MS);

    try {
      const response = await fetch(`${env.API_URL}/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(requestBody(projectId, input)),
        signal: controller.signal,
      });

      if (response.status === 401) {
        clearAccessToken();
        window.location.href = '/login';
        throw new Error('Your session expired. Sign in again.');
      }
      if (!response.ok || !response.body) {
        throw new Error(await failureMessage(response));
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let final: ChatResponse | null = null;

      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split('\n\n');
        buffer = frames.pop() ?? '';

        for (const frame of frames) {
          const line = frame.split('\n').find((part) => part.startsWith('data: '));
          if (!line) continue;
          const event = JSON.parse(line.slice(6)) as ChatStreamEvent;
          if (event.type === 'status') handlers.onStatus(event.label);
          else if (event.type === 'chart') handlers.onChart(event.chart, event.chart_note);
          else if (event.type === 'token') handlers.onToken(event.text);
          else if (event.type === 'error') throw new Error(event.message);
          else final = event;
        }
      }

      if (!final) {
        throw new Error('The assistant closed the connection before answering. Try again.');
      }
      return final;
    } catch (error) {
      if (controller.signal.aborted) {
        throw new Error('The assistant took too long to answer. Try a shorter question.');
      }
      throw error;
    } finally {
      clearTimeout(timer);
    }
  },

  getHistory: async (projectId: string) => {
    const response = await api.get<{ messages: ChatMessage[]; conversation_id?: string }>(
      `/chat/${projectId}/history`
    );
    return response.data;
  },

  clearHistory: async (projectId: string) => {
    await api.delete(`/chat/${projectId}/history`);
  },

  downloadExport: async (filename: string) => {
    const response = await api.get<Blob>(`/chat/exports/${encodeURIComponent(filename)}`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(response.data);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};