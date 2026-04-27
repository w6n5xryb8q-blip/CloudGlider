// ---- Ingest ----------------------------------------------------------------

export type SourceId =
  | 'zenledger' | 'koinly' | 'cointracker'
  | 'metamask' | 'coinbase' | 'binance';

export interface IngestResponse {
  client_id: string;
  source: string;
  count: number;
  transactions: Transaction[];
  errors: string[];
}

// ---- Canonical transaction --------------------------------------------------

export interface Money {
  amount: string;
  asset: string;
  asset_class: 'CRYPTO' | 'FIAT' | 'NFT' | 'STABLECOIN' | 'OTHER';
}

export interface Leg {
  direction: 'IN' | 'OUT';
  money: Money;
  fiat_value?: Money;
}

export interface Transaction {
  id: string;
  client_id: string;
  source: string;
  timestamp: string;
  type: string;
  legs: Leg[];
  fees: unknown[];
  tax_treatments: string[];
  compliance_flags: string[];
  notes: string[];
  reporting_currency: string;
}

// ---- Cost basis ------------------------------------------------------------

export interface LotMatch {
  quantity: string;
  cost_basis_consumed: string;
  rule: 'fifo' | 'lifo' | 'hifo' | 'same_day' | 'bnb_30day' | 'section_104';
  lot: {
    asset: string;
    quantity: string;
    cost_basis: string;
    acquired_at: string;
    is_pool: boolean;
  };
}

export interface Disposal {
  transaction_id: string;
  asset: string;
  quantity: string;
  proceeds: string;
  cost_basis: string;
  gain_loss: string;
  disposed_at: string;
  matches: LotMatch[];
  notes: string[];
  reporting_currency: string;
}

export interface CostBasisResponse {
  method: string;
  client_id: string;
  disposals: Disposal[];
  total_proceeds: string;
  total_cost_basis: string;
  total_gain_loss: string;
}

// ---- Compliance ------------------------------------------------------------

export interface ComplianceResult {
  transaction_id: string;
  treatments: string[];
  flags: string[];
}

export interface ComplianceResponse {
  country_code: string;
  client_id: string;
  results: ComplianceResult[];
  summary: {
    ordinary_income_count: number;
    capital_gain_long_count: number;
    capital_gain_short_count: number;
    needs_review_count: number;
    flag_count: number;
  };
}

// ---- Export ----------------------------------------------------------------

export interface JournalEntry {
  date: string;
  description: string;
  lines: { account: string; debit: string; credit: string }[];
}

export interface ExportResponse {
  format: string;
  data: unknown;
}

// ---- GL Mapping ------------------------------------------------------------

export const DEFAULT_GL_MAP: Record<string, string> = {
  BUY: '1500 · Crypto Assets',
  SELL: '4000 · Crypto Sales Revenue',
  TRADE: '4000 · Crypto Sales Revenue',
  STAKING_REWARD: '4100 · Staking Income',
  MINING_REWARD: '4110 · Mining Income',
  AIRDROP: '4120 · Airdrop Income',
  FORK: '4130 · Hard Fork Income',
  INTEREST: '4140 · Crypto Interest Income',
  LENDING_INTEREST: '4140 · Crypto Interest Income',
  INCOME: '4150 · Miscellaneous Crypto Income',
  GIFT_RECEIVED: '1500 · Crypto Assets',
  GIFT_SENT: '8000 · Gifts Given',
  DONATION: '8100 · Charitable Donations',
  FEE: '6000 · Transaction Fees',
  GAS: '6010 · Gas Fees',
  DEFI_SWAP: '4000 · Crypto Sales Revenue',
  NFT_BUY: '1510 · NFT Assets',
  NFT_SELL: '4010 · NFT Sales Revenue',
  TRANSFER_IN: '1500 · Crypto Assets',
  TRANSFER_OUT: '1500 · Crypto Assets',
  DEPOSIT: '1500 · Crypto Assets',
  WITHDRAWAL: '1500 · Crypto Assets',
  LOST: '8200 · Crypto Losses',
  STOLEN: '8200 · Crypto Losses',
};
