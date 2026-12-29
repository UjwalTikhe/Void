import { api } from '@/lib/axios';
import type { ComposedReport, ReportExportFormat } from '../types/report.types';

const exportPath = (datasetId: string) => `/reports/datasets/${datasetId}/export`;

async function fetchExport(datasetId: string, format: ReportExportFormat): Promise<Blob> {
  const response = await api.get<Blob>(exportPath(datasetId), {
    params: { format },
    responseType: 'blob',
  });
  return response.data;
}

export const reportApi = {
  getReport: async (datasetId: string) => {
    const response = await api.get<ComposedReport>(`/reports/datasets/${datasetId}`);
    return response.data;
  },

  downloadMarkdown: async (datasetId: string, filename: string) => {
    const blob = await fetchExport(datasetId, 'markdown');
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },

  /**
   * Prints the server-rendered HTML in a hidden frame so the browser's own
   * print dialog (and its "Save as PDF" target) handles the output. The frame
   * keeps its own document, so the app shell never lands on the page.
   */
  printHtml: async (datasetId: string) => {
    const blob = await fetchExport(datasetId, 'html');
    const url = URL.createObjectURL(blob);
    const frame = document.createElement('iframe');
    frame.setAttribute('aria-hidden', 'true');
    frame.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0;';
    frame.src = url;

    const cleanup = () => {
      window.setTimeout(() => {
        frame.remove();
        URL.revokeObjectURL(url);
      }, 1000);
    };

    await new Promise<void>((resolve, reject) => {
      frame.onload = () => {
        const view = frame.contentWindow;
        if (!view) {
          reject(new Error('The print view could not be opened.'));
          return;
        }
        view.onafterprint = cleanup;
        view.focus();
        view.print();
        resolve();
      };
      frame.onerror = () => reject(new Error('The print view could not be opened.'));
      document.body.appendChild(frame);
    });
  },
};
