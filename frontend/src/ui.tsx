import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, apiPage } from './api'

const PATHS = {
  close: 'M6 6l12 12M18 6L6 18', back: 'M15 5l-7 7 7 7', next: 'M9 5l7 7-7 7', check: 'M5 12.5l4.5 4.5L19 7.5',
  logout: 'M14 4h4a2 2 0 012 2v12a2 2 0 01-2 2h-4M10 8l-4 4 4 4M6 12h9', plus: 'M12 5v14M5 12h14',
  spark: 'M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM19 16v5M16.5 18.5h5', arrow: 'M5 12h14M13 6l6 6-6 6',
  link: 'M14 5h5v5M19 5l-8 8M11 6H6a1 1 0 00-1 1v11a1 1 0 001 1h11a1 1 0 001-1v-5',
  clock: 'M12 7v5l3 2M12 21a9 9 0 100-18 9 9 0 000 18z', refresh: 'M20 11a8 8 0 10-2 6M20 5v6h-6',
  user: 'M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0', alert: 'M12 4l9 16H3zM12 10v4M12 17v.5',
  search: 'M11 18a7 7 0 100-14 7 7 0 000 14zM16 16l5 5', pin: 'M12 21s7-6 7-11a7 7 0 10-14 0c0 5 7 11 7 11zM12 12a2.5 2.5 0 100-5 2.5 2.5 0 000 5z',
  empty: 'M4 13l2.5-8h11L20 13v6H4zM4 13h5l1 2.5h4l1-2.5h5',
  맛집: 'M7 3v7a2 2 0 004 0V3M9 12v9M17 3c-2 2-3 5-3 8h3v10', 뷰티: 'M10 3h4v4h-4zM8 7h8l1 4v9a1 1 0 01-1 1H8a1 1 0 01-1-1v-9zM7 14h10',
  생활: 'M4 11l8-7 8 7M6 10v10h12V10M10 20v-6h4v6', 디지털: 'M4 5h16v11H4zM2 20h20',
  여행: 'M6 8h12a1 1 0 011 1v10a1 1 0 01-1 1H6a1 1 0 01-1-1V9a1 1 0 011-1zM9 8V5h6v3M9 12v4M15 12v4',
}
export type IconName = keyof typeof PATHS

export function Icon({ name, size = 18 }: { name: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name as IconName] ?? PATHS.spark} />
    </svg>
  )
}

export function IconButton({ icon, label, ...rest }: { icon: IconName; label: string } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button type="button" className="icon-btn" aria-label={label} title={label} {...rest}><Icon name={icon} /></button>
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal() }, [])
  // 안에서 글자를 끌다가 밖에서 놓는 경우는 닫지 않도록, 누른 곳도 바깥인지 확인한다
  const pressedOutside = useRef(false)
  const outside = (e: { target: EventTarget; clientX: number; clientY: number }) => {
    const box = ref.current!.getBoundingClientRect()
    return e.target === ref.current
      && (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)
  }
  return (
    <dialog ref={ref} onClose={onClose}
      onMouseDown={(e) => { pressedOutside.current = outside(e) }}
      onClick={(e) => { if (pressedOutside.current && outside(e)) ref.current?.close() }}>
      <header><h2>{title}</h2><IconButton icon="close" label="닫기" onClick={() => ref.current?.close()} /></header>
      {children}
    </dialog>
  )
}

type Toast = { text: string; error: boolean } | null
const ToastContext = createContext<(text: string, error?: boolean) => void>(() => {})
export const useToast = () => useContext(ToastContext)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast>(null)
  const show = useCallback((text: string, error = false) => setToast({ text, error }), [])
  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => setToast(null), 4000)
    return () => clearTimeout(id)
  }, [toast])
  return (
    <ToastContext.Provider value={show}>
      {children}
      {/* popover 로 띄워야 dialog 위에 보인다 */}
      {toast && (
        <div className={`toast ${toast.error ? 'error' : ''}`} role="status" popover="manual" ref={(el) => el?.showPopover()}>
          <Icon name={toast.error ? 'alert' : 'check'} />{toast.text}
        </div>
      )}
    </ToastContext.Provider>
  )
}

/** 버튼 동작: 실패하면 토스트로 알리고, 처리 중에는 중복 클릭을 막는다. */
export function useAction() {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const run = async (work: () => Promise<unknown>, done?: string) => {
    setBusy(true)
    try {
      await work()
      if (done) toast(done)
      return true
    } catch (e) {
      toast((e as Error).message, true)
      return false
    } finally {
      setBusy(false)
    }
  }
  return { busy, run }
}

export function useData<T>(path: string) {
  const toast = useToast()
  const [data, setData] = useState<T | null>(null)
  const reload = useCallback(() => api<T>(path).then(setData, (e: Error) => toast(e.message, true)), [path, toast])
  useEffect(() => { reload() }, [reload])
  return [data, reload] as const
}

const PAGE_SIZE = 10

/** 10건씩 나눠 읽는 목록과 그 아래에 둘 페이지 번호 */
export function usePaged<T>(path: string) {
  const toast = useToast()
  const [page, setPage] = useState(1)
  const [data, setData] = useState<{ items: T[]; total: number } | null>(null)
  const reload = useCallback(() => apiPage<T>(path, page).then((res) => {
    // 지워져서 지금 쪽이 비면 마지막 쪽으로 옮긴다
    if (!res.items.length && page > 1) setPage(Math.max(1, Math.ceil(res.total / PAGE_SIZE)))
    else setData(res)
  }, (e: Error) => toast(e.message, true)), [path, page, toast])
  useEffect(() => { reload() }, [reload])
  const pages = Math.ceil((data?.total ?? 0) / PAGE_SIZE)
  const pager = <Pager page={page} pages={pages} onChange={setPage} />
  return { items: data?.items ?? null, reload, pager, first: () => setPage(1) }
}

function Pager({ page, pages, onChange }: { page: number; pages: number; onChange: (p: number) => void }) {
  if (pages < 2) return null
  const start = Math.max(1, Math.min(page - 2, pages - 4))
  const numbers = Array.from({ length: Math.min(5, pages) }, (_, i) => start + i)
  return (
    <nav className="pager" aria-label="페이지">
      <IconButton icon="back" label="이전 쪽" disabled={page === 1} onClick={() => onChange(page - 1)} />
      {numbers.map((n) => (
        <button type="button" key={n} aria-current={n === page ? 'page' : undefined} onClick={() => onChange(n)}>{n}</button>
      ))}
      <IconButton icon="next" label="다음 쪽" disabled={page === pages} onClick={() => onChange(page + 1)} />
    </nav>
  )
}

export const won = (n: number) => `${n.toLocaleString('ko-KR')}P`
export const day = (s: string | null) => (s ? new Date(s).toLocaleDateString('ko-KR', { month: 'long', day: 'numeric' }) : '-')
export const when = (s: string) =>
  new Date(s).toLocaleString('ko-KR', { month: 'long', day: 'numeric', weekday: 'short', hour: 'numeric', minute: '2-digit' })
export const dday = (s: string) => {
  const n = Math.ceil((new Date(s).getTime() - Date.now()) / 86_400_000)
  return n > 0 ? `D-${n}` : '마감'
}

const STATUS: Record<string, [string, string]> = {
  applied: ['선정 대기', ''], selected: ['선정', 'blue'], waitlisted: ['대기', ''], submitted: ['검수 중', 'amber'],
  approved: ['완료', 'green'], cancelled: ['취소', ''], noshow: ['기한 초과', 'red'], dropped: ['미선정', ''], revoked: ['선정 취소', ''],
  pending: ['승인 대기', 'amber'], open: ['진행 중', 'blue'], rejected: ['반려', 'red'], closed: ['종료', ''],
}
export function Badge({ status }: { status: string }) {
  const [label, tone] = STATUS[status] ?? [status, '']
  return <span className={`badge ${tone}`}>{label}</span>
}

export const Empty = ({ children }: { children: ReactNode }) => (
  <div className="empty">
    <i><Icon name="empty" size={32} /></i>
    <p>{children}</p>
  </div>
)
