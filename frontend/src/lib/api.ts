import { PUBLIC_API_URL } from '$env/static/public';

const API_BASE = PUBLIC_API_URL?.replace(/\/?$/, '') || 'http://localhost:8000';

export interface ParagraphRange {
  start: number;
  end: number;
}

export interface SearchHit {
  paper_id: string;
  paper_title: string;
  source_path: string;
  chunk_index: number;
  range: ParagraphRange;
  excerpt: string;
  score: number;
}

export interface SearchResponse {
  query: string;
  results: SearchHit[];
}

export interface PaperText {
  paper_id: string;
  paper_title: string;
  paragraphs: string[];
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function search(query: string, k?: number): Promise<SearchResponse> {
  const payload: Record<string, unknown> = { q: query };
  if (k) {
    payload.k = k;
  }
  const response = await fetch(`${API_BASE}/api/v1/search`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(payload)
  });
  return handleResponse<SearchResponse>(response);
}

export async function fetchPaperText(paperId: string): Promise<PaperText> {
  const response = await fetch(`${API_BASE}/api/v1/papers/${paperId}/text`);
  return handleResponse<PaperText>(response);
}

