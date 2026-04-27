import { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { RotateCcw, Settings2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { DEFAULT_GL_MAP } from '../api/types';
import type { AppState } from '../store/useAppStore';

interface Props {
  state: AppState;
  patch: (u: Partial<AppState>) => void;
}

// Derive which tx types are present in the loaded transactions.
function usedTypes(transactions: AppState['transactions']): string[] {
  const seen = new Set<string>();
  for (const tx of transactions) seen.add(tx.type);
  return Array.from(seen).sort();
}

const TREATMENT_COLOR: Record<string, 'green' | 'blue' | 'yellow' | 'red' | 'gray' | 'purple'> = {
  ORDINARY_INCOME: 'blue',
  CAPITAL_GAIN_LONG: 'green',
  CAPITAL_GAIN_SHORT: 'yellow',
  NON_TAXABLE_TRANSFER: 'gray',
  NEEDS_REVIEW: 'red',
  GIFT: 'purple',
  DONATION_DEDUCTIBLE: 'purple',
};

const TYPE_TREATMENT_HINT: Record<string, string> = {
  BUY: 'Acquisition — sets cost basis',
  SELL: 'Disposal → capital gain/loss',
  TRADE: 'Disposal → capital gain/loss',
  DEFI_SWAP: 'Disposal → capital gain/loss',
  STAKING_REWARD: 'Ordinary income at FMV',
  MINING_REWARD: 'Ordinary income at FMV',
  AIRDROP: 'Ordinary income at FMV',
  FORK: 'Ordinary income at FMV',
  INTEREST: 'Ordinary income',
  LENDING_INTEREST: 'Ordinary income',
  INCOME: 'Ordinary income',
  TRANSFER_IN: 'Non-taxable (own wallet)',
  TRANSFER_OUT: 'Non-taxable (own wallet)',
  DEPOSIT: 'Non-taxable transfer',
  WITHDRAWAL: 'Non-taxable transfer',
  GIFT_RECEIVED: 'Non-taxable at receipt (carryover basis)',
  GIFT_SENT: 'Disposition — gift tracking',
  DONATION: 'Charitable deduction',
  FEE: 'Deductible expense',
  GAS: 'Deductible expense',
  NFT_BUY: 'Acquisition — NFT',
  NFT_SELL: 'Disposal — NFT',
  LOST: 'Needs review (TCJA limits)',
  STOLEN: 'Needs review (TCJA limits)',
};

export function GLMappingScreen({ state, patch }: Props) {
  const nav = useNavigate();
  const types = usedTypes(state.transactions);

  // Local copy so we can edit without committing until "Save".
  const [glMap, setGlMap] = useState<Record<string, string>>({ ...state.glMap });

  const unsaved = useMemo(() => {
    return Object.keys(glMap).some(k => glMap[k] !== state.glMap[k]) ||
      Object.keys(state.glMap).some(k => glMap[k] !== state.glMap[k]);
  }, [glMap, state.glMap]);

  const save = () => {
    patch({ glMap });
    nav('/tax-dashboard');
  };

  const reset = () => setGlMap({ ...DEFAULT_GL_MAP });

  // All types to show: present in transactions + anything in the default map.
  const allTypes = useMemo(() => {
    const set = new Set([...types, ...Object.keys(DEFAULT_GL_MAP)]);
    return Array.from(set).sort();
  }, [types]);

  return (
    <Layout
      step={2}
      title="GL Account Mapping"
      subtitle="Map each crypto transaction type to your chart of accounts. Changes apply to the journal export."
      actions={
        <>
          <Button variant="secondary" onClick={() => nav(-1)}>Back</Button>
          <Button variant="ghost" onClick={reset}><RotateCcw size={15} /> Reset to defaults</Button>
          <Button onClick={save}>
            {unsaved ? 'Save & Continue' : 'Continue →'}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {/* Stats bar */}
        <div className="flex gap-4 flex-wrap">
          <div className="bg-white border border-gray-200 rounded-lg px-4 py-2.5 flex items-center gap-2">
            <Settings2 size={16} className="text-brand-500" />
            <span className="text-sm text-gray-600">
              <strong>{types.length}</strong> types in this import
            </span>
          </div>
          {unsaved && (
            <div className="bg-yellow-50 border border-yellow-200 rounded-lg px-4 py-2.5">
              <span className="text-sm text-yellow-700 font-medium">Unsaved changes</span>
            </div>
          )}
        </div>

        {/* Table */}
        <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                <th className="text-left px-4 py-3 font-semibold text-gray-600 w-44">Transaction Type</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600 w-48">Tax Treatment</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">GL Account</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {allTypes.map(type => {
                const hint = TYPE_TREATMENT_HINT[type] ?? 'Needs review';
                const present = types.includes(type);
                const treatmentKey = Object.entries(TREATMENT_COLOR).find(([k]) =>
                  hint.toLowerCase().includes(k.toLowerCase().replace(/_/g, ' '))
                )?.[0];
                return (
                  <tr key={type} className={!present ? 'opacity-50' : ''}>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs bg-gray-100 px-1.5 py-0.5 rounded text-gray-700">
                          {type}
                        </span>
                        {present && <span className="w-1.5 h-1.5 rounded-full bg-brand-400" />}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge
                        label={hint}
                        color={treatmentKey ? TREATMENT_COLOR[treatmentKey] : 'gray'}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="text"
                        value={glMap[type] ?? ''}
                        onChange={e => setGlMap(m => ({ ...m, [type]: e.target.value }))}
                        placeholder="e.g. 1500 · Crypto Assets"
                        className="w-full border border-gray-200 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400 bg-gray-50 focus:bg-white"
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <p className="text-xs text-gray-400">
          Dimmed rows are not present in your import but are kept for future use. Coloured dots
          indicate types found in the loaded file.
        </p>
      </div>
    </Layout>
  );
}
