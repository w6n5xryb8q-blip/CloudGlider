import { useState, useCallback } from 'react';
import type {
  Transaction,
  Disposal,
  ComplianceResult,
  CostBasisResponse,
  ComplianceResponse,
} from '../api/types';
import { DEFAULT_GL_MAP } from '../api/types';

export type CountryCode = 'US' | 'UK' | 'DE';
export type CostBasisMethod = 'fifo' | 'lifo' | 'hifo' | 'section_104';

export interface AppState {
  // Step 1 — Import
  clientId: string;
  source: string | null;
  transactions: Transaction[];
  ingestErrors: string[];

  // Step 2 — GL Mapping
  glMap: Record<string, string>;

  // Step 3 — Tax
  country: CountryCode;
  costBasisMethod: CostBasisMethod;
  currency: string;
  disposals: Disposal[];
  complianceResults: ComplianceResult[];
  costBasisSummary: CostBasisResponse['total_gain_loss'] | null;
  complianceSummary: ComplianceResponse['summary'] | null;

  // Step 5 — Export
  exportData: unknown;
}

function initialState(): AppState {
  return {
    clientId: `client_${Date.now()}`,
    source: null,
    transactions: [],
    ingestErrors: [],
    glMap: { ...DEFAULT_GL_MAP },
    country: 'US',
    costBasisMethod: 'fifo',
    currency: 'USD',
    disposals: [],
    complianceResults: [],
    costBasisSummary: null,
    complianceSummary: null,
    exportData: null,
  };
}

export function useAppStore() {
  const [state, setState] = useState<AppState>(initialState);

  const patch = useCallback((updates: Partial<AppState>) => {
    setState(s => ({ ...s, ...updates }));
  }, []);

  const reset = useCallback(() => setState(initialState()), []);

  return { state, patch, reset };
}
