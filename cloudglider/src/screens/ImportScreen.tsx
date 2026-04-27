import { useRef, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Upload, FileText, AlertTriangle, CheckCircle2, X } from 'lucide-react';
import clsx from 'clsx';
import { Layout } from '../components/Layout';
import { Button } from '../components/Button';
import type { AppState } from '../store/useAppStore';
import { ingestFile } from '../api/client';
import type { SourceId } from '../api/types';

const SOURCES: { id: SourceId; label: string; formats: string }[] = [
  { id: 'zenledger',   label: 'ZenLedger',   formats: 'CSV' },
  { id: 'koinly',      label: 'Koinly',       formats: 'CSV' },
  { id: 'cointracker', label: 'CoinTracker',  formats: 'CSV' },
  { id: 'metamask',    label: 'MetaMask',     formats: 'CSV' },
  { id: 'coinbase',    label: 'Coinbase',     formats: 'CSV' },
  { id: 'binance',     label: 'Binance',      formats: 'CSV' },
];

interface Props {
  state: AppState;
  patch: (u: Partial<AppState>) => void;
}

export function ImportScreen({ state, patch }: Props) {
  const nav = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedSource, setSelectedSource] = useState<SourceId | 'auto'>('auto');
  const [pendingFile, setPendingFile] = useState<File | null>(null);

  const handleFiles = useCallback((files: FileList | null) => {
    if (!files?.length) return;
    const f = files[0];
    if (!f.name.endsWith('.csv')) {
      setError('Only CSV files are supported.');
      return;
    }
    setError(null);
    setPendingFile(f);
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      handleFiles(e.dataTransfer.files);
    },
    [handleFiles],
  );

  const doIngest = async () => {
    if (!pendingFile) return;
    setLoading(true);
    setError(null);
    try {
      const source = selectedSource === 'auto' ? undefined : selectedSource;
      const res = await ingestFile(pendingFile, source);
      patch({
        clientId: res.client_id,
        source: res.source,
        transactions: res.transactions,
        ingestErrors: res.errors,
      });
      nav('/gl-mapping');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const removeFile = () => {
    setPendingFile(null);
    if (fileRef.current) fileRef.current.value = '';
  };

  return (
    <Layout
      step={1}
      title="Import Transactions"
      subtitle="Upload a CSV export from your tax software or wallet. CloudGlider auto-detects the format."
      actions={
        <Button onClick={doIngest} loading={loading} disabled={!pendingFile}>
          Import & Continue
        </Button>
      }
    >
      <div className="space-y-6">
        {/* Source picker */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Source (optional — auto-detected if left blank)
          </label>
          <div className="grid grid-cols-3 sm:grid-cols-7 gap-2">
            <button
              onClick={() => setSelectedSource('auto')}
              className={clsx(
                'px-3 py-2 rounded-lg border text-sm font-medium transition-colors',
                selectedSource === 'auto'
                  ? 'border-brand-500 bg-brand-50 text-brand-700'
                  : 'border-gray-200 text-gray-600 hover:border-gray-300',
              )}
            >
              Auto
            </button>
            {SOURCES.map(s => (
              <button
                key={s.id}
                onClick={() => setSelectedSource(s.id)}
                className={clsx(
                  'px-3 py-2 rounded-lg border text-sm font-medium transition-colors',
                  selectedSource === s.id
                    ? 'border-brand-500 bg-brand-50 text-brand-700'
                    : 'border-gray-200 text-gray-600 hover:border-gray-300',
                )}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        {/* Drop zone */}
        {!pendingFile ? (
          <div
            onDragOver={e => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => fileRef.current?.click()}
            className={clsx(
              'border-2 border-dashed rounded-xl p-12 flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors',
              dragging
                ? 'border-brand-400 bg-brand-50'
                : 'border-gray-300 bg-white hover:border-brand-300 hover:bg-brand-50/30',
            )}
          >
            <Upload size={36} className="text-gray-400" />
            <p className="text-gray-700 font-medium">Drop CSV here or click to browse</p>
            <p className="text-gray-400 text-sm">ZenLedger · Koinly · CoinTracker · MetaMask · Coinbase · Binance</p>
            <input
              ref={fileRef}
              type="file"
              accept=".csv"
              className="hidden"
              onChange={e => handleFiles(e.target.files)}
            />
          </div>
        ) : (
          <div className="bg-white border border-gray-200 rounded-xl p-4 flex items-center gap-4">
            <div className="w-10 h-10 bg-brand-100 rounded-lg flex items-center justify-center">
              <FileText size={20} className="text-brand-600" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-gray-900 truncate">{pendingFile.name}</p>
              <p className="text-xs text-gray-500">{(pendingFile.size / 1024).toFixed(1)} KB</p>
            </div>
            <button onClick={removeFile} className="text-gray-400 hover:text-gray-600">
              <X size={18} />
            </button>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="flex items-start gap-3 bg-red-50 border border-red-200 rounded-lg p-4">
            <AlertTriangle size={18} className="text-red-500 mt-0.5 shrink-0" />
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {/* Previously loaded info */}
        {state.transactions.length > 0 && (
          <div className="flex items-start gap-3 bg-green-50 border border-green-200 rounded-lg p-4">
            <CheckCircle2 size={18} className="text-green-500 mt-0.5 shrink-0" />
            <div>
              <p className="text-sm font-medium text-green-800">
                {state.transactions.length} transactions loaded from {state.source}
              </p>
              {state.ingestErrors.length > 0 && (
                <p className="text-xs text-green-700 mt-0.5">
                  {state.ingestErrors.length} rows skipped with errors
                </p>
              )}
              <button
                className="text-xs text-green-700 underline mt-1"
                onClick={() => nav('/gl-mapping')}
              >
                Continue to GL Mapping →
              </button>
            </div>
          </div>
        )}

        {/* Format hints */}
        <div className="bg-gray-50 border border-gray-200 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Supported export formats</h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {SOURCES.map(s => (
              <div key={s.id} className="flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-brand-400" />
                <span className="text-sm text-gray-600">{s.label}</span>
                <span className="text-xs text-gray-400">{s.formats}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Layout>
  );
}
