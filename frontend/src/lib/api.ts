// src/lib/api.ts
const BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:5000'

export type Country = {
  slug: string; name: string; dial_code: string; lat: number; lng: number
  success_rate: number; mock_price_inr: number
}
export type Quotes = Record<string, { price: number; in_stock: boolean; success_rate: number | null }>
export type Order = {
  id: string; phone: string; price: number; code: string | null; balance: number
  status: 'PENDING' | 'RECEIVED' | 'CANCELLING' | 'CANCELLED' | 'EXPIRED'
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = { 'Content-Type': 'application/json', 'X-Panel-Key': sessionStorage.getItem('key') ?? '' }
  const res = await fetch(`${BASE}/api${path}`, { ...init, headers })
  if (res.status === 401) {
    const key = window.prompt('Panel key')
    if (key) {
      sessionStorage.setItem('key', key)
      return call<T>(path, init)
    }
  }
  const data = await res.json()
  if (!res.ok) throw new Error(data.error ?? 'Request failed')
  return data
}

export const api = {
  catalog: () => call<{ countries: Country[]; balance: number; mock: boolean }>('/catalog'),
  quote: (slug: string) => call<Quotes>(`/quote/${slug}`),
  buy: (country: string, app: string, price: number) =>
    call<Order>('/buy', { method: 'POST', body: JSON.stringify({ country, app, price }) }),
  status: (id: string) => call<Order>(`/status/${id}`),
  cancel: (id: string) => call<Order>(`/cancel/${id}`, { method: 'POST' }),
}
