import { useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useDropzone } from 'react-dropzone';
import { Upload as UploadIcon, FileSpreadsheet, AlertTriangle, FileType2 } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { ProgressBar } from '@/components/ui/ProgressBar';
import { useDatasetUpload } from '../hooks/useDatasetUpload';

export function UploadPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const { mutateAsync: uploadDataset, isPending, uploadProgress } = useDatasetUpload();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      setSelectedFile(acceptedFiles[0]!);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'text/csv': ['.csv'],
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
      'application/vnd.ms-excel': ['.xls'],
    },
    maxFiles: 1,
    maxSize: 100 * 1024 * 1024, // 100MB
  });

  const handleUpload = async () => {
    if (!selectedFile || !projectId) return;
    try {
      const result = await uploadDataset({ file: selectedFile, projectId });
      navigate(`/projects/${projectId}/dataset`, { state: { taskId: result.taskId } });
    } catch (error) {
      // Error handled by hook toast
    }
  };

  const formatSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  return (
    <div className="max-w-3xl mx-auto py-8">
      <h2 className="text-xl font-bold text-slate-100 mb-2">Upload Dataset</h2>
      <p className="text-slate-400 mb-6">Upload your CSV or Excel file to start profiling and analysis.</p>

      <Card className="mb-6 border-slate-800 bg-slate-900/50 overflow-hidden">
        <div 
          {...getRootProps()} 
          className={`p-12 text-center cursor-pointer transition-colors border-2 border-dashed ${
            isDragActive ? 'border-indigo-500 bg-indigo-500/5' : 'border-slate-700 hover:border-indigo-400/50 hover:bg-slate-800/50'
          }`}
        >
          <input {...getInputProps()} />
          <div className="w-16 h-16 bg-slate-800 rounded-full flex items-center justify-center mx-auto mb-4">
            <UploadIcon className="w-8 h-8 text-indigo-400" />
          </div>
          <h3 className="text-lg font-medium text-slate-200 mb-1">
            {isDragActive ? 'Drop your file here...' : 'Click or drag file to this area to upload'}
          </h3>
          <p className="text-sm text-slate-500 mb-4">
            One file at a time. Uploading starts data profiling automatically.
          </p>
          <p className="text-xs text-slate-600 font-mono">
            Supported formats: .csv, .xlsx, .xls (Max 100MB)
          </p>
        </div>
      </Card>

      {selectedFile && (
        <Card className="mb-6 bg-slate-900 border-slate-700 shadow-md">
          <CardContent className="p-4 flex items-center justify-between">
            <div className="flex items-center gap-4 flex-1">
              <div className="w-10 h-10 bg-indigo-500/20 text-indigo-400 rounded-lg flex items-center justify-center">
                {selectedFile.name.endsWith('.csv') ? <FileType2 className="w-5 h-5" /> : <FileSpreadsheet className="w-5 h-5" />}
              </div>
              <div className="flex-1 min-w-0 pr-4">
                <p className="text-sm font-medium text-slate-200 truncate" title={selectedFile.name}>
                  {selectedFile.name}
                </p>
                <p className="text-xs text-slate-500">{formatSize(selectedFile.size)}</p>
                {isPending && (
                  <div className="mt-2">
                    <ProgressBar value={uploadProgress} showLabel={true} />
                  </div>
                )}
              </div>
            </div>
            {!isPending && (
              <Button variant="ghost" size="sm" onClick={() => setSelectedFile(null)} className="text-slate-400 hover:text-red-400 shrink-0">
                Remove
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg p-4 flex gap-3 mb-6">
        <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0" />
        <p className="text-sm text-amber-200/80">
          Your dataset may contain sensitive information. Avoid uploading confidential or personally identifiable data unless permitted.
        </p>
      </div>

      <div className="flex justify-end">
        <Button 
          onClick={handleUpload} 
          disabled={!selectedFile || isPending}
          isLoading={isPending}
          leftIcon={<UploadIcon className="w-4 h-4" />}
        >
          Upload and Profile Dataset
        </Button>
      </div>
    </div>
  );
}
