import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { chatApi } from '../api/chatApi';
import type { ChatMessage, SendMessageInput } from '../types/chat.types';
import { toast } from 'sonner';

export function useChat(projectId: string | undefined) {
  const queryClient = useQueryClient();
  const [localMessages, setLocalMessages] = useState<ChatMessage[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  };

  const { data: history, isLoading: isLoadingHistory } = useQuery({
    queryKey: ['chat', projectId, 'history'],
    queryFn: () => projectId ? chatApi.getHistory(projectId) : Promise.resolve({ messages: [] }),
    enabled: !!projectId,
  });

  useEffect(() => {
    if (history?.messages) {
      // A refetch mid-answer must not wipe the reply that is still arriving.
      setLocalMessages((prev) => (prev.some((m) => m.streaming) ? prev : history.messages));
      setTimeout(scrollToBottom, 100);
    }
  }, [history]);

  /** The answer being written is always the last bubble. */
  const updateDraft = (update: (draft: ChatMessage) => ChatMessage) => {
    setLocalMessages((prev) => {
      const draft = prev[prev.length - 1];
      if (!draft) return prev;
      return [...prev.slice(0, -1), update(draft)];
    });
  };

  useEffect(() => {
    if (localMessages.some((m) => m.streaming)) scrollToBottom();
  }, [localMessages]);

  /**
   * The chart a follow-up sentence should edit. Every chart in one conversation
   * shares an id, so the newest one is the one on screen.
   */
  const latestChartId = useMemo(() => {
    for (let index = localMessages.length - 1; index >= 0; index -= 1) {
      const chart = localMessages[index]?.chart;
      if (chart) return chart.chart_id;
    }
    return undefined;
  }, [localMessages]);

  const { mutate: send, isPending: isSending } = useMutation({
    mutationFn: async (input: SendMessageInput) => {
      if (!projectId) throw new Error('No project ID');
      return chatApi.streamMessage(projectId, input, {
        onStatus: (label) => updateDraft((draft) => ({ ...draft, status: label })),
        onChart: (chart, note) => updateDraft((draft) => ({ ...draft, chart, chart_note: note })),
        onToken: (text) => updateDraft((draft) => ({
          ...draft,
          content: draft.content + text,
          status: undefined,
        })),
      });
    },
    onMutate: async (input) => {
      const now = new Date().toISOString();
      setLocalMessages((prev) => [
        ...prev,
        { role: 'user', content: input.message, timestamp: now },
        {
          role: 'assistant',
          content: '',
          timestamp: now,
          streaming: true,
          status: 'Reading your project',
        },
      ]);
    },
    onSuccess: (response) => {
      // The done event is authoritative: it carries the verified reply.
      updateDraft(() => ({
        role: response.role,
        content: response.message,
        timestamp: new Date().toISOString(),
        grounded: response.grounded,
        citations: response.citations,
        chart: response.chart,
        chart_note: response.chart_note,
        attachment: response.attachment,
        suggestions: response.suggestions,
      }));
    },
    onError: (error: Error) => {
      toast.error(error?.message || 'Could not reach the assistant. Check that the backend is running.');
      setLocalMessages((prev) => prev.slice(0, -1));
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['chat', projectId, 'history'] });
    }
  });

  /** Points marked on a chart go through the assistant, which decides the filter. */
  const markPoints = (chartId: string, pointIds: string[]) => {
    if (!pointIds.length) return;
    send({
      message: `Hide the ${pointIds.length} point${pointIds.length === 1 ? '' : 's'} I marked`,
      selection: { chart_id: chartId, point_ids: pointIds, intent: 'exclude' },
    });
  };

  const { mutate: clearHistory, isPending: isClearing } = useMutation({
    mutationFn: async () => {
      if (!projectId) throw new Error('No project ID');
      await chatApi.clearHistory(projectId);
    },
    onSuccess: () => {
      setLocalMessages([]);
      toast.success('Chat history cleared');
      queryClient.invalidateQueries({ queryKey: ['chat', projectId, 'history'] });
    },
    onError: () => {
      toast.error('Failed to clear chat history');
    }
  });

  return {
    messages: localMessages,
    sendMessage: send,
    markPoints,
    latestChartId,
    isSending,
    clearHistory,
    isClearing,
    isLoadingHistory,
    scrollRef,
  };
}