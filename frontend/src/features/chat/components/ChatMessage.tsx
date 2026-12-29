import { useState } from 'react';
import { User, CheckCircle2, AlertTriangle, Download, Loader2 } from 'lucide-react';
import Markdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { BrandLogo } from '@/app/layout/BrandLogo';
import { ChartCard } from '@/features/charts';
import { chatApi } from '../api/chatApi';
import type { ChatMessage as ChatMessageType } from '../types/chat.types';

interface ChatMessageProps {
  message: ChatMessageType;
  /** A newer chart replaced this one, so its card is read only. */
  superseded?: boolean;
  busy?: boolean;
  onMark?: (chartId: string, pointIds: string[]) => void;
  /** Called when the user clicks a suggestion chip. */
  onSuggest?: (text: string) => void;
}

// The assistant answers in markdown: SQL and Python fences, comparison tables,
// numbered steps. Raw HTML is never rendered, so model output cannot inject markup.
const markdownComponents: Components = {
  p: ({ children }) => <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>,
  h1: ({ children }) => <h4 className="mt-2 mb-1 font-semibold text-slate-100">{children}</h4>,
  h2: ({ children }) => <h5 className="mt-2 mb-1 font-semibold text-slate-100">{children}</h5>,
  h3: ({ children }) => <h6 className="mt-2 mb-1 font-semibold text-slate-100">{children}</h6>,
  h4: ({ children }) => <h6 className="mt-2 mb-1 font-semibold text-slate-100">{children}</h6>,
  h5: ({ children }) => <h6 className="mt-2 mb-1 font-semibold text-slate-100">{children}</h6>,
  h6: ({ children }) => <h6 className="mt-2 mb-1 font-semibold text-slate-100">{children}</h6>,
  ul: ({ children }) => <ul className="mb-2 ml-4 list-disc space-y-0.5">{children}</ul>,
  ol: ({ children }) => <ol className="mb-2 ml-4 list-decimal space-y-0.5">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed [&>p]:mb-0">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold text-slate-100">{children}</strong>,
  em: ({ children }) => <em className="italic">{children}</em>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer" className="text-slate-100 underline">
      {children}
    </a>
  ),
  blockquote: ({ children }) => (
    <blockquote className="mb-2 border-l-2 border-slate-600 pl-2 text-slate-400">{children}</blockquote>
  ),
  hr: () => <hr className="my-2 border-slate-700" />,
  pre: ({ children }) => (
    <pre className="mb-2 overflow-x-auto rounded-md border border-slate-700 bg-slate-950 p-2 font-mono text-[11px] leading-relaxed">
      {children}
    </pre>
  ),
  code: ({ className, children }) =>
    className?.startsWith('language-') ? (
      <code className={className}>{children}</code>
    ) : (
      <code className="rounded bg-slate-950 px-1 py-0.5 font-mono text-[11px]">{children}</code>
    ),
  table: ({ children }) => (
    <div className="mb-2 overflow-x-auto">
      <table className="w-full border-collapse text-[11px]">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-slate-700 px-2 py-1 text-left font-semibold text-slate-100">{children}</th>
  ),
  td: ({ children }) => <td className="border border-slate-700 px-2 py-1">{children}</td>,
};

export function ChatMessage({ message, superseded = false, busy = false, onMark, onSuggest }: ChatMessageProps) {
  const isUser = message.role === 'user';
  const chart = message.chart ?? undefined;
  const attachment = message.attachment ?? undefined;
  const [downloadError, setDownloadError] = useState('');

  const download = async () => {
    if (!attachment) return;
    setDownloadError('');
    try {
      await chatApi.downloadExport(attachment.filename);
    } catch {
      setDownloadError('That file is no longer available. Ask for the export again.');
    }
  };

  return (
    <div className={`flex gap-2 mb-3 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
      {isUser ? (
        <div className="flex-shrink-0 h-6 w-6 rounded-full flex items-center justify-center bg-indigo-600 text-white">
          <User className="h-3 w-3" />
        </div>
      ) : (
        <BrandLogo className="h-6 w-6 flex-shrink-0" />
      )}

      {/* A chart needs the whole panel; a sentence does not. */}
      <div
        className={`flex flex-col ${isUser ? 'items-end' : 'items-start'} ${
          chart ? 'min-w-0 flex-1' : 'max-w-[85%]'
        }`}
      >
        <div className={`px-3 py-2 rounded-xl ${
          isUser
            ? 'bg-indigo-600 text-white rounded-tr-none'
            : 'bg-slate-800 text-slate-200 rounded-tl-none'
        }`}>
          <div className="text-xs">
            {message.content ? (
              isUser ? (
                <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
              ) : (
                <Markdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                  {message.content}
                </Markdown>
              )
            ) : (
              <span className="text-slate-500">{message.status || 'Working on your answer'}</span>
            )}
          </div>
        </div>

        {!isUser && message.streaming && message.content && (
          <p className="mt-1 flex items-center gap-1 text-[10px] text-slate-500">
            <Loader2 className="h-2.5 w-2.5 animate-spin" />
            {message.status || 'Writing the answer'}
          </p>
        )}

        {chart && (
          // self-stretch: the column aligns its children to the start, so without
          // this the card shrink-wraps to nothing and recharts measures zero width.
          <div className="mt-2 w-full self-stretch">
            <ChartCard chart={chart} superseded={superseded} busy={busy} onMark={onMark} />
          </div>
        )}

        {!isUser && attachment && (
          <div className="mt-2">
            <button
              type="button"
              onClick={download}
              className="flex items-center gap-1.5 px-2 py-1 rounded-md border border-slate-700 bg-slate-800 text-slate-300 text-[10px] hover:border-slate-600 hover:text-slate-100"
            >
              <Download className="h-3 w-3" />
              Download {attachment.format.toUpperCase()} — {attachment.row_count} rows
            </button>
            {downloadError && (
              <p className="mt-1 text-[10px] text-amber-500">{downloadError}</p>
            )}
          </div>
        )}

        {!isUser && message.chart_note && !chart && (
          <p className="mt-1.5 text-[10px] text-slate-500">{message.chart_note}</p>
        )}

        {!isUser && (
          <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
            {message.grounded !== undefined && (
              <div className="flex items-center gap-0.5 text-[10px]">
                {message.grounded ? (
                  <span className="flex items-center gap-0.5 text-emerald-500">
                    <CheckCircle2 className="h-2.5 w-2.5" /> Project context used
                  </span>
                ) : (
                  <span className="flex items-center gap-0.5 text-amber-500">
                    <AlertTriangle className="h-2.5 w-2.5" /> Not grounded in your data
                  </span>
                )}
              </div>
            )}

            {message.citations && message.citations.length > 0 && (
              <div className="flex flex-wrap gap-0.5">
                {message.citations.map((cite, i) => (
                  <span key={i} className="px-1.5 py-0.5 rounded-full bg-slate-800 border border-slate-700 text-slate-400 text-[10px]">
                    {cite}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Suggestion chips — only on the last assistant message, not while streaming */}
        {!isUser && !message.streaming && message.suggestions && message.suggestions.length > 0 && onSuggest && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            {message.suggestions.map((suggestion, i) => (
              <button
                key={i}
                onClick={() => onSuggest(suggestion)}
                disabled={busy}
                className="px-2 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-400 text-[10px] hover:bg-indigo-500/20 hover:border-indigo-500/50 transition-colors disabled:opacity-50"
              >
                {suggestion}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
