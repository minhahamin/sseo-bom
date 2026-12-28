import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, KINDS, type Application, type Campaign, type Me } from '../api'
import { Badge, Empty, Icon, IconButton, Modal, day, useAction, useData, usePaged, when, won } from '../ui'
import { Checks } from './Blogger'

export function Review({ a, onDone }: { a: Application; onDone: () => void }) {
  const [reason, setReason] = useState('')
  const { busy, run } = useAction()
  const act = async (path: string, body: unknown, message: string) => {
    if (await run(() => api(`/applications/${a.id}/${path}`, body), message)) onDone()
  }
  return (
    <>
      <a className="btn ghost" href={a.review_url} target="_blank" rel="noreferrer noopener"><Icon name="link" />게시한 글 열기</a>
      <div className="pre">{a.review_body}</div>
      <Checks result={a.inspection} />
      <label>반려 사유<input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} placeholder="반려할 때 5자 이상" /></label>
      <div className="actions">
        <button type="button" className="btn danger" disabled={busy || reason.trim().length < 5} onClick={() => act('reject', { reason }, '반려했습니다.')}>반려</button>
        <button type="button" className="btn" disabled={busy} onClick={() => act('approve', {}, '승인하고 포인트를 지급했습니다.')}>승인하고 지급</button>
      </div>
    </>
  )
}

function Applicants({ campaign, onClose }: { campaign: Campaign; onClose: () => void }) {
  const [rows, reload] = useData<Application[]>(`/my/campaigns/${campaign.id}/applications`)
  const [review, setReview] = useState<Application | null>(null)
  const [revoking, setRevoking] = useState<number | null>(null)
  const [reason, setReason] = useState('')
  const { busy, run } = useAction()
  const revoke = async (id: number) => {
    if (await run(() => api(`/applications/${id}/revoke`, { reason }), '관리자에게 심사를 요청했습니다.')) { setRevoking(null); reload() }
  }
  return (
    <Modal title={review ? `${review.blogger.name} 님의 리뷰` : campaign.title} onClose={onClose}>
      {review ? (
        <>
          <IconButton icon="back" label="신청자 목록으로" onClick={() => setReview(null)} />
          <Review a={review} onDone={() => { setReview(null); reload() }} />
        </>
      ) : (
        <>
          {rows?.length === 0 && <Empty>아직 신청자가 없습니다.</Empty>}
          {rows?.map((a) => (
            <div key={a.id} className="row">
              <div>
                <b>{a.blogger.name}</b> <Badge status={a.status} />
                {a.status === 'selected' && a.revoke_reason && <> <span className="badge amber">취소 심사 중</span></>}
                <p className="sub">{a.message || '남긴 말 없음'}</p>
                {a.slot_starts_at && <p className="sub">{when(a.slot_starts_at)}</p>}
                {a.ship_address && <p className="sub">배송: {a.ship_name} · {a.ship_phone} · {a.ship_address}</p>}
              </div>
              <div className="actions">
                {a.blogger.blog_url && <a className="icon-btn" href={a.blogger.blog_url} target="_blank" rel="noreferrer noopener" aria-label="블로그 열기" title="블로그 열기"><Icon name="link" /></a>}
                {campaign.mode === 'pick' && campaign.status === 'open' && a.status === 'applied' && (
                  <button type="button" className="btn" disabled={busy}
                    onClick={async () => { if (await run(() => api(`/applications/${a.id}/select`, {}), '선정했습니다.')) reload() }}>선정</button>
                )}
                {campaign.status === 'open' && a.status === 'selected' && !a.revoke_reason && a.slot_starts_at && new Date(a.slot_starts_at) <= new Date() && (
                  <button type="button" className="btn danger" disabled={busy}
                    onClick={async () => {
                      if (confirm(`${a.blogger.name} 님을 불참 처리할까요? 패널티 3점이 부과됩니다.`)
                        && await run(() => api(`/applications/${a.id}/absent`, {}), '불참 처리했습니다.')) reload()
                    }}>불참 처리</button>
                )}
                {a.status === 'submitted' && <button type="button" className="btn" onClick={() => setReview(a)}>검수</button>}
                {campaign.status === 'open' && a.status === 'selected' && !a.revoke_reason
                  && !(a.slot_starts_at && new Date(a.slot_starts_at) <= new Date()) && (
                  <button type="button" className="btn danger" onClick={() => { setReason(''); setRevoking(a.id) }}>선정 취소</button>
                )}
              </div>
              {revoking === a.id && (
                <div className="revoke">
                  <label>취소 사유 (10자 이상)<textarea value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} /></label>
                  <p className="sub">관리자가 타당하지 않다고 판단하면 패널티 1점이 쌓이고, 블로거에게 {won(campaign.reward)}가 지급됩니다.</p>
                  <div className="actions">
                    <IconButton icon="close" label="선정 취소 그만두기" onClick={() => setRevoking(null)} />
                    <button type="button" className="btn danger" disabled={busy || reason.trim().length < 10} onClick={() => revoke(a.id)}>심사 요청</button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </>
      )}
    </Modal>
  )
}

export default function Advertiser({ me, refresh }: { me: Me; refresh: () => void }) {
  const { items: list, reload, pager } = usePaged<Campaign>('/my/campaigns')
  const [open, setOpen] = useState<Campaign | null>(null)
  const { busy, run } = useAction()
  const cancel = async (c: Campaign) => {
    if (!confirm('캠페인을 취소할까요? 선정자가 있으면 보상이 지급되고 패널티 3점이 쌓입니다.')) return
    if (await run(() => api(`/campaigns/${c.id}/cancel`, {}), '취소했습니다.')) { reload(); refresh() }
  }
  return (
    <>
      <div className="row"><h1>내 캠페인</h1><Link className="btn" to="/campaigns/new"><Icon name="plus" />캠페인 등록</Link></div>
      {!me.verified && <p className="notice"><Icon name="alert" />캠페인을 등록하려면 먼저 사업자 인증이 필요합니다. 캠페인 등록에서 진행하세요.</p>}
      {list?.length === 0 && <Empty>등록한 캠페인이 없습니다.</Empty>}
      <div className="split">
        {list?.map((c) => (
          <article key={c.id} className="card">
            <div className="row"><img className="thumb" src={c.thumbnail_url} alt="" /><h3>{c.title}</h3><Badge status={c.status} /></div>
            <p className="sub">{KINDS[c.kind]} · 신청 {c.applicants}명 · 선정 {c.selected_count}/{c.capacity} · 예치 {won(c.held ?? 0)} · 모집 마감 {day(c.apply_deadline)}</p>
            <div className="actions">
              {['pending', 'open'].includes(c.status) && <button type="button" className="btn danger" disabled={busy} onClick={() => cancel(c)}>캠페인 취소</button>}
              <button type="button" className="btn ghost" onClick={() => setOpen(c)}><Icon name="user" />신청자 보기</button>
            </div>
          </article>
        ))}
      </div>
      {pager}
      {open && <Applicants campaign={open} onClose={() => { setOpen(null); reload(); refresh() }} />}
    </>
  )
}
