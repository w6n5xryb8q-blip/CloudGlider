import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  TrendingUp, TrendingDown, AlertTriangle, ChevronDown, ChevronUp,
  RefreshCw, Clock, Zap, Sparkles,
} from 'lucide-react';
import clsx from 'clsx';
import { Layout } from '../components/Layout';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { ResearchPanel } from '../components/ResearchPanel';
import { runCostBasis, runCompliance, explainFlag } from '../api/client';
import type { AppState, CountryCode, CostBasisMethod } from '../store/useAppStore';
import type { Disposal } from '../api/types';

interface Props {
  state: AppState;
  patch: (u: Partial<AppState>) => void;
}

const COUNTRIES: { code: CountryCode; label: string; methods: CostBasisMethod[] }[] = [
  { code: 'US', label: 'United States (IRS)',    methods: ['fifo', 'lifo', 'hifo'] },
  { code: 'UK', label: 'United Kingdom (HMRC)',  methods: ['section_104'] },
  { code: 'DE', label: 'Germany (§23 EStG)',     methods: ['fifo'] },
];

const METHOD_LABELS: Record<CostBasisMethod, string> = {
  fifo: 'FIFO',
  lifo: 'LIFO',
  hifo: 'HIFO',
  section_104: 'Section 104 Pool',
};

const CURRENCY_BY_COUNTRY: Record<CountryCode, string> = {
  US: 'USD',
  UK: 'GBP',
  DE: 'EUR',
};

function fmt(n: string | number, currency: string) {
  const num = typeof n === 'string' ? parseFloat(n) : n;
  return new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(num);
}

function DisposalRow({ d, currency }: { d: Disposal; currency: string }) {
  const [open, setOpen] = useState(false);
  const gain = parseFloat(d.gain_loss);
  const isLong = d.matches.some(m => m.rule === 'section_104') ||
    d.matches.some(m => {
      const days = (new Date(d.disposed_at).getTime() - new Date(m.lot.acquired_at).getTime()) / 86400000;
      return days > 365;
    });

  return (
    <>
      <tr
        className="hover:bg-gray-50 cursor-pointer"
        onClick={() => setOpen(o => !o)}
      >
        <td className="px-4 py-3 text-sm text-gray-600">
          {new Date(d.disposed_at).toLocaleDateString()}
        </td>
        <td className="px-4 py-3">
          <span className="font-mono text-sm font-medium text-gray-900">{d.asset}</span>
        </td>
        <td className="px-4 py-3 text-sm text-gray-700 text-right">{d.quantity}</td>
        <td className="px-4 py-3 text-sm text-gray-700 text-right">{fmt(d.proceeds, currency)}</td>
        <td className="px-4 py-3 text-sm text-gray-700 text-right">{fmt(d.cost_basis, currency)}</td>
        <td className="px-4 py-3 text-right">
          <span className={clsx('text-sm font-semibold', gain >= 0 ? 'text-green-600' : 'text-red-600')}>
            {gain >= 0 ? '+' : ''}{fmt(d.gain_loss, currency)}
          </span>
        </td>
        <td className="px-4 py-3">
          {isLong
            ? <Badge label="Long-term" color="green" />
            : <Badge label="Short-term" color="yellow" />}
        </td>
        <td className="px-4 py-3 text-gray-400">
          {open ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        </td>
      </tr>
      {open && (
        <tr className="bg-brand-50/40">
          <td colSpan={8} className="px-6 pb-3 pt-1">
            <div className="text-xs text-gray-500 mb-1 font-semibold uppercase tracking-wide">Matched lots</div>
            <div className="space-y-1">
              {d.matches.map((m, i) => (
                <div key={i} className="flex gap-6 text-xs text-gray-700">
                  <span className="font-mono w-20">{m.quantity} {d.asset}</span>
                  <span>acquired {new Date(m.lot.acquired_at).toLocaleDateString()}</span>
                  <span>basis {fmt(m.cost_basis_consumed, currency)}</span>
                  <Badge label={m.rule.replace('_', ' ')} color="blue" />
                </div>
              ))}
              {d.notes.map((n, i) => (
                <div key={`n-${i}`} className="flex items-center gap-1 text-xs text-amber-700">
                  <AlertTriangle size={11} />
                  {n}
                </div>
              ))}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export function TaxDashboardScreen({ state, patch }: Props) {
  const nav = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [country, setCountry] = useState<CountryCode>(state.country);
  const [method, setMethod] = useState<CostBasisMethod>(state.costBasisMethod);

  const countryConfig = COUNTRIES.find(c => c.code === country)!;
  const currency = CURRENCY_BY_COUNTRY[country];

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cb, comp] = await Promise.all([
        runCostBasis(state.clientId, method, currency),
        runCompliance(state.clientId, country, method, currency),
      ]);
      patch({
        country,
        costBasisMethod: method,
        currency,
        disposals: cb.disposals,
        costBasisSummary: cb.total_gain_loss,
        complianceResults: comp.results,
        complianceSummary: comp.summary,
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  // Auto-run when first entering with transactions but no results yet.
  useEffect(() => {
    if (state.transactions.length > 0 && state.disposals.length === 0 && !loading) {
      run();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const hasResults = state.disposals.length > 0 || (state.complianceSummary !== null);
  const totalGain = state.costBasisSummary ? parseFloat(state.costBasisSummary) : null;
  const summ = state.complianceSummary;

  const flaggedTxs = state.complianceResults.filter(r => r.flags.length > 0);

  // Active compliance flag for the live-research drawer.
  const [activeFlag, setActiveFlag] = useState<string | null>(null);

  return (
    <Layout
      step={3}
      title="Tax Dashboard"
      subtitle="Capital gains / losses and compliance summary for the loaded transactions."
      actions={
        <>
          <Button variant="secondary" onClick={() => nav(-1)}>Back</Button>
          <Button onClick={() => nav('/recommendations')} disabled={!hasResults}>
            View Recommendations →
          </Button>
        </>
      }
    >
      <div className="space-y-6">
        {/* Config row */}
        <div className="bg-white border border-gray-200 rounded-xl p-4 flex flex-wrap gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-gray-500 mb-1">Jurisdiction</label>
            <select
              value={country}
              onChange={e => {
                const c = e.target.value as CountryCode;
                setCountry(c);
                setMethod(COUNTRIES.find(x => x.code === c)!.methods[0]);
              }}
              className="border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
            >
              {COUNTRIES.map(c => (
                <option key={c.code} value={c.code}>{c.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-500 mb-1">Cost Basis Method</label>
            <select
              value={method}
              onChange={e => setMethod(e.target.value as CostBasisMethod)}
              className="border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
            >
              {countryConfig.methods.map(m => (
                <option key={m} value={m}>{METHOD_LABELS[m]}</option>
              ))}
            </select>
          </div>

          <Button onClick={run} loading={loading} size="sm">
            <RefreshCw size={14} /> {hasResults ? 'Recalculate' : 'Calculate'}
          </Button>
        </div>

        {error && (
          <div className="flex items-start gap-3 bg-red-50 border border-red-200 rounded-lg p-4">
            <AlertTriangle size={18} className="text-red-500 mt-0.5 shrink-0" />
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {hasResults && (
          <>
            {/* KPI cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              {/* Total gain/loss */}
              <div className="bg-white border border-gray-200 rounded-xl p-4">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Net Gain / Loss</p>
                <p className={clsx('mt-1 text-2xl font-bold', totalGain !== null && totalGain >= 0 ? 'text-green-600' : 'text-red-600')}>
                  {totalGain !== null
                    ? `${totalGain >= 0 ? '+' : ''}${fmt(totalGain, currency)}`
                    : '—'}
                </p>
                {totalGain !== null && totalGain >= 0
                  ? <TrendingUp size={14} className="text-green-500 mt-1" />
                  : <TrendingDown size={14} className="text-red-500 mt-1" />}
              </div>

              {/* Long-term gains */}
              <div className="bg-white border border-gray-200 rounded-xl p-4">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Long-term disposals</p>
                <p className="mt-1 text-2xl font-bold text-gray-800">
                  {summ?.capital_gain_long_count ?? '—'}
                </p>
                <p className="text-xs text-gray-400 mt-1">
                  <Clock size={11} className="inline mr-0.5" /> &gt;365 days held
                </p>
              </div>

              {/* Short-term gains */}
              <div className="bg-white border border-gray-200 rounded-xl p-4">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Short-term disposals</p>
                <p className="mt-1 text-2xl font-bold text-gray-800">
                  {summ?.capital_gain_short_count ?? '—'}
                </p>
                <p className="text-xs text-gray-400 mt-1">
                  <Zap size={11} className="inline mr-0.5" /> ≤365 days held
                </p>
              </div>

              {/* Flags */}
              <div className="bg-white border border-gray-200 rounded-xl p-4">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Compliance flags</p>
                <p className={clsx('mt-1 text-2xl font-bold', (summ?.flag_count ?? 0) > 0 ? 'text-amber-600' : 'text-gray-800')}>
                  {summ?.flag_count ?? '—'}
                </p>
                {(summ?.flag_count ?? 0) > 0 && (
                  <p className="text-xs text-amber-600 mt-1">Needs accountant review</p>
                )}
              </div>
            </div>

            {/* Ordinary income row */}
            {(summ?.ordinary_income_count ?? 0) > 0 && (
              <div className="bg-blue-50 border border-blue-200 rounded-xl px-4 py-3 flex items-center gap-3">
                <Badge label={`${summ!.ordinary_income_count} ordinary income events`} color="blue" />
                <span className="text-sm text-blue-700">
                  Staking, mining, airdrops — recognized at FMV at receipt
                </span>
              </div>
            )}

            {/* Disposals table */}
            {state.disposals.length > 0 && (
              <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
                <div className="px-4 py-3 border-b border-gray-100 flex items-center justify-between">
                  <h3 className="font-semibold text-gray-800 text-sm">
                    Disposals ({state.disposals.length})
                  </h3>
                  <span className="text-xs text-gray-400">{METHOD_LABELS[method]} · {country}</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="bg-gray-50 border-b border-gray-100">
                        <th className="text-left px-4 py-2.5 text-xs font-semibold text-gray-500">Date</th>
                        <th className="text-left px-4 py-2.5 text-xs font-semibold text-gray-500">Asset</th>
                        <th className="text-right px-4 py-2.5 text-xs font-semibold text-gray-500">Qty</th>
                        <th className="text-right px-4 py-2.5 text-xs font-semibold text-gray-500">Proceeds</th>
                        <th className="text-right px-4 py-2.5 text-xs font-semibold text-gray-500">Basis</th>
                        <th className="text-right px-4 py-2.5 text-xs font-semibold text-gray-500">Gain / Loss</th>
                        <th className="text-left px-4 py-2.5 text-xs font-semibold text-gray-500">Term</th>
                        <th className="px-4 py-2.5 w-8" />
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {state.disposals.map(d => (
                        <DisposalRow key={d.transaction_id} d={d} currency={currency} />
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Compliance flags */}
            {flaggedTxs.length > 0 && (
              <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
                <div className="px-4 py-3 border-b border-gray-100">
                  <h3 className="font-semibold text-gray-800 text-sm flex items-center gap-2">
                    <AlertTriangle size={15} className="text-amber-500" />
                    Compliance Flags ({flaggedTxs.length} transactions)
                  </h3>
                </div>
                <div className="divide-y divide-gray-100">
                  {flaggedTxs.slice(0, 20).map(r => (
                    <div key={r.transaction_id} className="px-4 py-3">
                      <span className="text-xs font-mono text-gray-400 mr-2">{r.transaction_id.slice(0, 12)}…</span>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {r.flags.map(f => (
                          <button
                            key={f}
                            onClick={() => setActiveFlag(f)}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-yellow-100 text-yellow-800 hover:bg-yellow-200 hover:text-yellow-900 transition-colors group"
                            title="Click for plain-English explanation"
                          >
                            {f.replace(/_/g, ' ')}
                            <Sparkles size={10} className="opacity-50 group-hover:opacity-100" />
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                  {flaggedTxs.length > 20 && (
                    <p className="px-4 py-2 text-xs text-gray-400">
                      + {flaggedTxs.length - 20} more…
                    </p>
                  )}
                </div>
              </div>
            )}
          </>
        )}

        {!hasResults && !loading && state.transactions.length === 0 && (
          <div className="text-center py-16 text-gray-400">
            <p className="text-sm">No transactions loaded. Go back to Import first.</p>
            <Button variant="ghost" onClick={() => nav('/')} className="mt-3">← Go to Import</Button>
          </div>
        )}
      </div>

      {/* Live flag explainer drawer */}
      <ResearchPanel
        open={activeFlag !== null}
        title={activeFlag ? activeFlag.replace(/_/g, ' ') : ''}
        subtitle={`Compliance flag · ${country}`}
        cacheKey={activeFlag ? `${activeFlag}:${country}` : ''}
        fetcher={() => explainFlag(activeFlag ?? '', country)}
        onClose={() => setActiveFlag(null)}
      />
    </Layout>
  );
}
