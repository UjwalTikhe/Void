import React, { useMemo, useState } from 'react';
import { MessageSquareText, Send, Trash2, Loader2, Upload, Database } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { BrandLogo } from '@/app/layout/BrandLogo';
import { useChat } from '../hooks/useChat';
import { ChatMessage } from './ChatMessage';
import { PowerBISourcePicker } from './PowerBISourcePicker';

const STARTER_PROMPTS = [
  { emoji: '📋', label: 'Preview first 5 rows' },
  { emoji: '📊', label: 'Profile my dataset' },
  { emoji: '🔍', label: 'Check data quality' },
  { emoji: '🤖', label: 'Recommend ML models' },
  { emoji: '📈', label: 'Show a chart of the data' },
  { emoji: '💾', label: 'Export as CSV' },
];

interface ChatPanelProps {
  projectId?: string;
  datasetId?: string;
  datasetName?: string;
}

export function ChatPanel({ projectId, datasetId, datasetName }: ChatPanelProps) {
  const navigate = useNavigate();
  const [input, setInput] = useState('');
  const [workspaceId, setWorkspaceId] = useState('');
  const [powerbiDatasetId, setPowerbiDatasetId] = useState('');
  const {
    messages,
    sendMessage,
    markPoints,
    latestChartId,
    isSending,
    clearHistory,
    isClearing,
    scrollRef,
  } = useChat(projectId);

  // Only the newest chart can be edited; the ones above it are a record.
  const newestChartIndex = useMemo(() => {
    for (let index = messages.length - 1; index >= 0; index -= 1) {
      if (messages[index]?.chart) return index;
    }
    return -1;
  }, [messages]);

  const quickSend = (text: string) => {
    if (isSending || !projectId) return;
    sendMessage({
      message: text,
      datasetId: datasetId || undefined,
      chartId: latestChartId,
      workspaceId: workspaceId || undefined,
      powerbiDatasetId: powerbiDatasetId || undefined,
    });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isSending || !projectId) return;
    quickSend(input.trim());
    setInput('');
  };

  return (
    <div className="flex flex-col h-full bg-slate-900 border-l border-slate-800">
      {/* Header */}
      <div className="p-3 border-b border-slate-800">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5">
            <MessageSquareText className="h-4 w-4 text-indigo-400" />
            <h3 className="font-medium text-xs text-slate-200">Assistant</h3>
          </div>
          <button
            onClick={() => clearHistory()}
            disabled={isClearing || messages.length === 0}
            className="text-slate-500 hover:text-red-400 transition-colors p-1 rounded-md hover:bg-slate-800 disabled:opacity-50"
            title="Clear history"
          >
            <Trash2 className="h-3 w-3" />
          </button>
        </div>
        {/* Dataset indicator */}
        {datasetName ? (
          <div className="mt-1.5 flex items-center gap-1 text-[10px] text-slate-500">
            <Database className="h-2.5 w-2.5" />
            <span className="truncate" title={datasetName}>{datasetName}</span>
          </div>
        ) : projectId ? (
          <button
            onClick={() => navigate(`/projects/${projectId}/upload`)}
            className="mt-1.5 flex items-center gap-1 text-[10px] text-indigo-400 hover:text-indigo-300 transition-colors"
          >
            <Upload className="h-2.5 w-2.5" />
            Upload a dataset to get started
          </button>
        ) : null}
      </div>

      {/* Message List */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto p-4 flex flex-col scroll-smooth"
      >
        {messages.length === 0 ? (
          <div className="flex-1 flex flex-col items-center justify-center text-center text-slate-400 p-6">
            <BrandLogo className="h-10 w-10 mb-4 opacity-60" />
            {datasetId ? (
              <>
                <p className="text-sm mb-1">Ask about your dataset, analysis, or ML concepts.</p>
                <p className="text-xs text-slate-500 mb-4">
                  Try one of these to get started:
                </p>
                <div className="flex flex-wrap justify-center gap-1.5">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt.label}
                      onClick={() => quickSend(prompt.label)}
                      disabled={isSending}
                      className="px-2.5 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-slate-300 text-[11px] hover:border-indigo-500/50 hover:text-slate-100 transition-colors disabled:opacity-50"
                    >
                      {prompt.emoji} {prompt.label}
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <>
                <p className="text-sm">No dataset loaded yet.</p>
                {projectId && (
                  <button
                    onClick={() => navigate(`/projects/${projectId}/upload`)}
                    className="mt-3 flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs hover:bg-indigo-500 transition-colors"
                  >
                    <Upload className="h-3 w-3" />
                    Upload Dataset
                  </button>
                )}
              </>
            )}
          </div>
        ) : (
          messages.map((msg, i) => (
            <ChatMessage
              key={i}
              message={msg}
              superseded={!!msg.chart && i !== newestChartIndex}
              busy={isSending}
              onMark={markPoints}
              onSuggest={quickSend}
            />
          ))
        )}
      </div>

      {/* Input Area */}
      <div className="p-3 bg-slate-900 border-t border-slate-800">
        <PowerBISourcePicker
          workspaceId={workspaceId}
          datasetId={powerbiDatasetId}
          onChange={(nextWorkspace, nextDataset) => {
            setWorkspaceId(nextWorkspace);
            setPowerbiDatasetId(nextDataset);
          }}
        />
        <form onSubmit={handleSubmit} className="relative">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e);
              }
            }}
            placeholder={
              !projectId
                ? 'Select a project to chat'
                : datasetId
                  ? 'Ask about your data...'
                  : 'Upload a dataset first, or ask a general question...'
            }
            disabled={!projectId || isSending}
            className="w-full bg-slate-800 border border-slate-700 rounded-lg py-2 pl-3 pr-10 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 resize-none"
            rows={1}
          />
          <button
            type="submit"
            aria-label="Send message"
            disabled={!input.trim() || isSending || !projectId}
            className="absolute right-1.5 bottom-1.5 p-1.5 bg-indigo-600 text-white rounded-md hover:bg-indigo-500 disabled:opacity-50 disabled:hover:bg-indigo-600 transition-colors"
          >
            {isSending ? <Loader2 className="h-3 w-3 animate-spin" /> : <Send className="h-3 w-3" />}
          </button>
        </form>
        <div className="mt-1.5 text-[10px] text-center text-slate-500">
          DataMentor AI can make mistakes. Verify important information.
        </div>
      </div>
    </div>
  );
}
