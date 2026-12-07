// Tiny API client. Base URL comes from EXPO_PUBLIC_API_URL (see .env.example).
import { Platform } from 'react-native';

const DEFAULT = Platform.OS === 'android' ? 'http://10.0.2.2:8000' : 'http://localhost:8000';
export const API_URL = (process.env.EXPO_PUBLIC_API_URL || DEFAULT).replace(/\/$/, '');

let token: string | null = null;
export const setToken = (t: string | null) => { token = t; };
export const getToken = () => token;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function messageFrom(body: any, status: number): string {
  const d = body?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map((e: any) => `${(e.loc || []).slice(1).join('.')}: ${e.msg}`).join('\n');
  return `Request failed (${status})`;
}

type Query = Record<string, string | number | boolean | undefined | null | (string | number)[]>;

function qs(query?: Query) {
  if (!query) return '';
  const parts: string[] = [];
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null || v === '') continue;
    (Array.isArray(v) ? v : [v]).forEach((x) => parts.push(`${encodeURIComponent(k)}=${encodeURIComponent(String(x))}`));
  }
  return parts.length ? `?${parts.join('&')}` : '';
}

export async function api<T = any>(path: string, opts: { method?: string; body?: any; query?: Query; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: any;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.body);
  }
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}${qs(opts.query)}`, { method: opts.method || (body ? 'POST' : 'GET'), headers, body });
  } catch {
    throw new ApiError(0, `Cannot reach the server at ${API_URL}. Is the backend running?`);
  }
  const text = await res.text();
  const data = text ? (() => { try { return JSON.parse(text); } catch { return text; } })() : null;
  if (!res.ok) throw new ApiError(res.status, messageFrom(data, res.status));
  return data as T;
}

export const rs = (v?: number | null) =>
  v === undefined || v === null ? '-' : `₹${Math.round(v).toLocaleString('en-IN')}`;
