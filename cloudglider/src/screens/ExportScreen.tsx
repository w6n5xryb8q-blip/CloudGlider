import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Download, FileText, BarChart3, BookOpen, ExternalLink,
  CheckCircle2, AlertTriangle,
} from 'lucide-react';
import clsx from 'clsx';
import { Layout } from '../components/Layout';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { exportLedger } from '../api/client';
import type { AppState } from '../store/useAppStore';
import type { Disposal } from '../api/types';

interface Props {
  state: AppState;
}

function fmt(n: string | number, currency: string) {
  const num = typeof n === 'string' ? parseFloat(n) : n;
  return new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(num);
}

// ---- Form 8949 table (US only) ----------------------------------------
function Form8949Table({ disposals, currency }: { disposals: Disposal[]; currency: string }) {
  if (!disposals.length) return null;

  const rows = disposals.map(d => {
    const longTerm = d.matches.some(m => {
      const days = (new Date(d.disposed_at).getTime() - new Date(m.lot.acquired_at).getTime()) / 86400000;
      return days > 365;
    });
    const acquired = d.matches[0]
      ? new Date(d.matches[0].lot.acquired_at).toLocaleDateString()
      : 'Various';
    return { d, longTerm, acquired };
  });

  const longRows  = rows.filter(r => r.longTerm);
  const shortRows = rows.filter(r => !r.longTerm);

  const Section = ({ rows: section, title, part }: { rows: typeof rows; title: string; part: string }) => (
    <div className="mb-6">
      <div className="bg-gray-100 px-4 py-2 text-sm font-semibold text-gray-700">
        {part} — {title}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="bg-gray-50">
              {['(a) Description', '(b) Date acq.', '(c) Date sold', '(d) Proceeds', '(e) Cost basis', '(h) Gain/Loss'].map(h => (
                <th key={h} className="text-left px-3 py-2 font-semibold text-gray-500 border-b border-gray-200">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {section.map(({ d, acquired }) => (
              <tr key={d.transaction_id} className="hover:bg-gray-50">
                <td className="px-3 py-2 font-mono text-gray-800">{d.quantity} {d.asset}</td>
                <td className="px-3 py-2 text-gray-600">{acquired}</td>
                <td className="px-3 py-2 text-gray-600">{new Date(d.disposed_at).toLocaleDateString()}</td>
                <td className="px-3 py-2 text-right text-gray-800">{fmt(d.proceeds, currency)}</td>
                <td className="px-3 py-2 text-right text-gray-800">{fmt(d.cost_basis, currency)}</td>
                <td className={clsx('px-3 py-2 text-right font-semibold', parseFloat(d.gain_loss) >= 0 ? 'text-green-700' : 'text-red-700')}>
                  {parseFloat(d.gain_loss) >= 0 ? '+' : ''}{fmt(d.gain_loss, currency)}
                </td>
              </tr>
            ))}
            {/* Totals row */}
            <tr className="bg-gray-50 font-semibold">
              <td colSpan={3} className="px-3 py-2 text-gray-700 text-xs uppercase tracking-wide">Totals</td>
              <td className="px-3 py-2 text-right text-gray-800">
                {fmt(section.reduce((s, r) => s + parseFloat(r.d.proceeds), 0), currency)}
              </td>
              <td className="px-3 py-2 text-right text-gray-800">
                {fmt(section.reduce((s, r) => s + parseFloat(r.d.cost_basis), 0), currency)}
              </td>
              <td className="px-3 py-2 text-right text-gray-800">
                {fmt(section.reduce((s, r) => s + parseFloat(r.d.gain_loss), 0), currency)}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );

  return (
    <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-100 flex items-center justify-between">
        <h3 className="font-semibold text-gray-800 text-sm flex items-center gap-2">
          <FileText size={15} className="text-brand-500" />
          Form 8949 Preview
        </h3>
        <Badge label="US Only" color="blue" />
      </div>
      <div className="p-4">
        {longRows.length > 0 && (
          <Section rows={longRows} title="Long-Term (Box D)" part="Part II" />
        )}
        {shortRows.length > 0 && (
          <Section rows={shortRows} title="Short-Term (Box A)" part="Part I" />
        )}
      </div>
    </div>
  );
}

// ---- Journal entries preview -------------------------------------------
function JournalPreview({ state }: { state: AppState }) {
  const { transactions, glMap, currency } = state;
  const entries = transactions.slice(0, 10).map(tx => {
    const glAccount = glMap[tx.type] ?? 'Unassigned';
    const date = new Date(tx.timestamp).toLocaleDateString();
    const asset = tx.legs[0]?.money.asset ?? '?';
    const amount = tx.legs[0]?.fiat_value?.amount ?? tx.legs[0]?.money.amount ?? '0';
    return { date, description: `${tx.type} — ${asset}`, account: glAccount, amount, id: tx.id };
  });

  return (
    <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-100">
        <h3 className="font-semibold text-gray-800 text-sm flex items-center gap-2">
          <BookOpen size={15} className="text-brand-500" />
          Journal Entry Preview (first 10)
        </h3>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="bg-gray-50 border-b border-gray-100">
              <th className="text-left px-3 py-2 font-semibold text-gray-500">Date</th>
              <th className="text-left px-3 py-2 font-semibold text-gray-500">Description</th>
              <th className="text-left px-3 py-2 font-semibold text-gray-500">GL Account</th>
              <th className="text-right px-3 py-2 font-semibold text-gray-500">Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {entries.map(e => (
              <tr key={e.id} className="hover:bg-gray-50">
                <td className="px-3 py-2 text-gray-600 whitespace-nowrap">{e.date}</td>
                <td className="px-3 py-2 text-gray-700">{e.description}</td>
                <td className="px-3 py-2 font-mono text-gray-600">{e.account}</td>
                <td className="px-3 py-2 text-right text-gray-800">
                  {parseFloat(e.amount) > 0
                    ? fmt(e.amount, currency)
                    : e.amount}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {transactions.length > 10 && (
        <p className="px-4 py-2 text-xs text-gray-400 border-t border-gray-100">
          + {transactions.length - 10} more rows in full export
        </p>
      )}
    </div>
  );
}

// ---- Download helpers --------------------------------------------------

function downloadJson(data: unknown, filename: string) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

function downloadCsv(rows: string[][], filename: string) {
  const csv = rows.map(r => r.map(c => `"${c}"`).join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

// ---- Main screen -------------------------------------------------------

interface ExportOption {
  id: string;
  label: string;
  description: string;
  icon: React.ReactNode;
  badge?: string;
}

const EXPORT_OPTIONS: ExportOption[] = [
  {
    id: 'form8949',
    label: 'Form 8949 CSV',
    description: 'Capital gain/loss schedule for US tax filing. Import into tax software or attach to Schedule D.',
    icon: <FileText size={20} />,
    badge: 'US',
  },
  {
    id: 'journal',
    label: 'Journal Entries (CSV)',
    description: 'Double-entry bookkeeping rows with GL accounts from your mapping. Import into QuickBooks / Xero.',
    icon: <BookOpen size={20} />,
  },
  {
    id: 'disposals',
    label: 'Disposals Report (JSON)',
    description: 'Full lot-matching detail including matched lots, rules applied, and shortfall notes.',
    icon: <BarChart3 size={20} />,
  },
  {
    id: 'transactions',
    label: 'Canonical Transactions (JSON)',
    description: 'All normalised transactions with tax treatments and compliance flags attached.',
    icon: <ExternalLink size={20} />,
  },
];

export function ExportScreen({ state }: Props) {
  const nav = useNavigate();
  const [exported, setExported] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { disposals, transactions, glMap, currency, country } = state;

  const doExport = async (id: string) => {
    setLoading(id);
    setError(null);
    try {
      switch (id) {
        case 'form8949': {
          const header = ['Description', 'Date Acquired', 'Date Sold', 'Proceeds', 'Cost Basis', 'Gain/Loss', 'Term'];
          const rows = disposals.map(d => {
            const longTerm = d.matches.some(m => {
              const days = (new Date(d.disposed_at).getTime() - new Date(m.lot.acquired_at).getTime()) / 86400000;
              return days > 365;
            });
            const acq = d.matches[0] ? new Date(d.matches[0].lot.acquired_at).toLocaleDateString() : 'Various';
            return [
              `${d.quantity} ${d.asset}`,
              acq,
              new Date(d.disposed_at).toLocaleDateString(),
              d.proceeds,
              d.cost_basis,
              d.gain_loss,
              longTerm ? 'Long-term' : 'Short-term',
            ];
          });
          downloadCsv([header, ...rows], 'cloudglider_form8949.csv');
          break;
        }
        case 'journal': {
          const header = ['Date', 'Description', 'GL Account', 'Debit', 'Credit', 'Asset', 'Tx ID'];
          const rows = transactions.map(tx => {
            const gl = glMap[tx.type] ?? 'Unassigned';
            const leg = tx.legs.find(l => l.direction === 'IN') ?? tx.legs[0];
            const amtStr = leg?.fiat_value?.amount ?? leg?.money?.amount ?? '0';
            const amt = parseFloat(amtStr);
            return [
              new Date(tx.timestamp).toLocaleDateString(),
              `${tx.type} ${leg?.money?.asset ?? ''}`.trim(),
              gl,
              String(amt > 0 ? amt : ''),
              String(amt <= 0 ? Math.abs(amt) : ''),
              leg?.money?.asset ?? '',
              tx.id,
            ];
          });
          downloadCsv([header, ...rows], 'cloudglider_journal.csv');
          break;
        }
        case 'disposals':
          downloadJson(disposals, 'cloudglider_disposals.json');
          break;
        case 'transactions':
          downloadJson(transactions, 'cloudglider_transactions.json');
          break;
        default: {
          const res = await exportLedger(state.clientId, id);
          downloadJson(res.data ?? res, `cloudglider_${id}.json`);
        }
      }
      setExported(s => new Set([...s, id]));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(null);
    }
  };

  const hasData = disposals.length > 0 || transactions.length > 0;

  return (
    <Layout
      step={5}
      title="Export"
      subtitle="Download your subledger data in formats ready for tax filing and bookkeeping software."
      actions={
        <Button variant="secondary" onClick={() => nav(-1)}>Back</Button>
      }
    >
      <div className="space-y-6">
        {!hasData && (
          <div className="flex items-start gap-3 bg-amber-50 border border-amber-200 rounded-lg p-4">
            <AlertTriangle size={18} className="text-amber-500 mt-0.5 shrink-0" />
            <p className="text-sm text-amber-700">
              No data to export yet. Import transactions and run the Tax Dashboard first.
            </p>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-3 bg-red-50 border border-red-200 rounded-lg p-4">
            <AlertTriangle size={18} className="text-red-500 mt-0.5 shrink-0" />
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {/* Export options grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {EXPORT_OPTIONS.map(opt => {
            const done = exported.has(opt.id);
            const isLoading = loading === opt.id;
            return (
              <div
                key={opt.id}
                className={clsx(
                  'bg-white border rounded-xl p-5 flex flex-col gap-3 transition-colors',
                  done ? 'border-green-300 bg-green-50' : 'border-gray-200',
                )}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 bg-brand-100 rounded-lg flex items-center justify-center text-brand-600">
                      {opt.icon}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-gray-900 text-sm">{opt.label}</span>
                        {opt.badge && (
                          <Badge label={opt.badge} color="blue" />
                        )}
                      </div>
                    </div>
                  </div>
                  {done && <CheckCircle2 size={18} className="text-green-500 shrink-0" />}
                </div>
                <p className="text-sm text-gray-600 leading-relaxed">{opt.description}</p>
                <Button
                  size="sm"
                  variant={done ? 'secondary' : 'primary'}
                  loading={isLoading}
                  disabled={!hasData || isLoading}
                  onClick={() => doExport(opt.id)}
                >
                  <Download size={14} />
                  {done ? 'Download again' : 'Download'}
                </Button>
              </div>
            );
          })}
        </div>

        {/* Previews */}
        {disposals.length > 0 && country === 'US' && (
          <Form8949Table disposals={disposals} currency={currency} />
        )}

        {transactions.length > 0 && (
          <JournalPreview state={state} />
        )}

        {/* Summary */}
        {hasData && (
          <div className="bg-gray-50 border border-gray-200 rounded-xl p-5 grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
            <div>
              <p className="text-2xl font-bold text-gray-900">{transactions.length}</p>
              <p className="text-xs text-gray-500 mt-0.5">Transactions</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{disposals.length}</p>
              <p className="text-xs text-gray-500 mt-0.5">Disposals</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{country}</p>
              <p className="text-xs text-gray-500 mt-0.5">Jurisdiction</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{state.costBasisMethod.toUpperCase()}</p>
              <p className="text-xs text-gray-500 mt-0.5">Cost Basis</p>
            </div>
          </div>
        )}

        <p className="text-xs text-gray-400 italic">
          CloudGlider exports raw computational data. All figures should be reviewed by a licensed tax
          professional before filing. This is not tax advice.
        </p>
      </div>
    </Layout>
  );
}
