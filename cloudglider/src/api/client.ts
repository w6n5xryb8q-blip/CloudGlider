import type {
  IngestResponse,
  CostBasisResponse,
  ComplianceResponse,
} from './types';

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
const API_KEY = import.meta.env.VITE_API_KEY ?? '';

function authHeaders(): Record<string, string> {
  return API_KEY ? { 'X-API-Key': API_KEY } : {};
}

async function post<T>(path: string, body: FormData | Record<string, unknown>): Promise<T> {
  let init: RequestInit;
  if (body instanceof FormData) {
    init = { method: 'POST', headers: { ...authHeaders() }, body };
  } else {
    init = {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(body),
    };
  }
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { headers: authHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json() as Promise<T>;
}

export async function ingestFile(
  file: File,
  source?: string,
): Promise<IngestResponse> {
  const fd = new FormData();
  fd.append('file', file);
  if (source) fd.append('source', source);
  return post<IngestResponse>('/ingest', fd);
}

export async function runCostBasis(
  clientId: string,
  method: string,
  currency: string,
): Promise<CostBasisResponse> {
  return post<CostBasisResponse>(`/cost-basis/${method}`, {
    client_id: clientId,
    reporting_currency: currency,
  });
}

export async function runCompliance(
  clientId: string,
  country: string,
  method: string,
  currency: string,
): Promise<ComplianceResponse> {
  return post<ComplianceResponse>(
    `/compliance/${country}/with-cost-basis/${method}`,
    { client_id: clientId, reporting_currency: currency },
  );
}

export async function exportLedger(
  clientId: string,
  integration: string,
): Promise<{ data: unknown }> {
  return post(`/export/${integration}`, { client_id: clientId });
}

export async function fetchSources(): Promise<string[]> {
  return get<string[]>('/sources');
}

export async function fetchHealth(): Promise<{ status: string }> {
  return get('/health');
}

// ---- Research (Perplexity) ------------------------------------------------

export interface ResearchAnswer {
  answer: string;
  citations: string[];
  model: string;
}

export async function researchRecommendation(
  query: string,
  jurisdiction: string,
): Promise<ResearchAnswer> {
  return post<ResearchAnswer>('/research/recommendation', { query, jurisdiction });
}

export async function explainFlag(
  flag: string,
  jurisdiction: string,
): Promise<ResearchAnswer> {
  return post<ResearchAnswer>('/research/flag-explainer', { flag, jurisdiction });
}
