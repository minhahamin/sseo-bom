export type Role = 'blogger' | 'advertiser' | 'admin'
export type Me = {
  id: number; name: string; role: Role; points: number; verified: boolean; demo_mode: boolean
  business_name: string; business_number: string | null
  username: string; blog_url: string; owner_name: string
  penalty: { score: number; limit: number; banned_until: string | null; noshows: number; noshow_limit: number; permanent: boolean }
}
export type Kind = 'visit' | 'delivery' | 'class' | 'online'
export const KINDS: Record<Kind, string> = { visit: '방문형', delivery: '배송형', class: '클래스·행사형', online: '온라인형' }
export type Slot = { id: number; starts_at: string; capacity: number; selected_count: number }
export type Campaign = {
  slots: Slot[]
  kind: Kind; address: string; notice: string; thumbnail_url: string; product_url: string; guide_images: string[]
  id: number; title: string; category: string; description: string; guide: string; keywords: string[]
  mode: 'first' | 'pick'; capacity: number; reward: number; status: string; selected_count: number
  apply_deadline: string; review_deadline: string; business_name: string; applicants?: number; held?: number
}
export type Inspection = {
  checks: { label: string; ok: boolean; detail: string }[]
  opinion: { summary: string; suggestions: string[] } | null
}
export type Application = {
  id: number; status: string; message: string; due_at: string | null; reject_count: number; reject_reason: string; revoke_reason: string
  ship_name?: string; ship_phone?: string; ship_address?: string
  slot_starts_at: string | null
  review_url?: string; review_body?: string; inspection?: Inspection | null
  campaign: Campaign; blogger: { name: string; blog_url: string }
}

export const token = {
  get: () => sessionStorage.getItem('token'),
  set: (v: string | null) => (v ? sessionStorage.setItem('token', v) : sessionStorage.removeItem('token')),
}

export async function api<T>(path: string, body?: unknown): Promise<T> {
  return (await request<T>(path, body)).data
}

/** 페이징 목록. 전체 건수는 응답 헤더에 담겨 온다. */
export async function apiPage<T>(path: string, page: number) {
  const { data, res } = await request<T[]>(`${path}?page=${page}`)
  return { items: data, total: Number(res.headers.get('X-Total-Count') ?? data.length) }
}

async function request<T>(path: string, body?: unknown) {
  const t = token.get()
  const res = await fetch(`/api${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json', ...(t ? { Authorization: `Bearer ${t}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await res.json().catch(() => null)
  if (res.status === 401 && t) {
    token.set(null)
    location.assign('/login')
  }
  if (!res.ok) throw new Error(typeof data?.detail === 'string' ? data.detail : '입력한 내용을 다시 확인해 주세요.')
  return { data: data as T, res }
}
