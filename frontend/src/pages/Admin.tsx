import { useState } from 'react'
import { api, KINDS, type Application, type Campaign } from '../api'
import { Empty, IconButton, Modal, day, useAction, useData, usePaged, when, won } from '../ui'
import { Review } from './Advertiser'
import type { PenaltyRow } from './Points'

export default function Admin() {
  const [pending, reload] = useData<{ campaigns: Campaign[]; disputes: Application[]; revokes: Application[] }>('/admin/pending')
  const { items: penalties, reload: reloadPenalties, pager } = usePaged<PenaltyRow>('/penalties')
  const [review, setReview] = useState<Application | null>(null)
  const [detail, setDetail] = useState<Campaign | null>(null)
  const { busy, run } = useAction()
  const act = async (path: string, message: string) => {
    if (await run(() => api(path, {}), message)) { reload(); reloadPenalties() }
  }
  return (
    <>
      <div className="row"><h1>운영 관리</h1>
        <IconButton icon="refresh" label="마감 작업 지금 실행" disabled={busy} onClick={() => act('/admin/run-due', '마감 작업을 실행했습니다.')} /></div>
      <h2>승인 대기 캠페인</h2>
      {pending?.campaigns.length === 0 && <Empty>대기 중인 캠페인이 없습니다.</Empty>}
      <div className="approvals">
        {pending?.campaigns.map((c) => (
          <article key={c.id} className="card">
            <div className="head">
              <img className="thumb" src={c.thumbnail_url} alt={`${c.title} 썸네일`} />
              <div>
                <h3>{c.title}</h3>
                <p className="sub">{KINDS[c.kind]} · {c.business_name} · {c.capacity}명 × {won(c.reward)}</p>
              </div>
            </div>
            <div className="actions">
              <button type="button" className="btn ghost" onClick={() => setDetail(c)}>상세 내용</button>
              <button type="button" className="btn danger" disabled={busy} onClick={() => act(`/admin/campaigns/${c.id}/reject`, '반려하고 환급했습니다.')}>반려</button>
              <button type="button" className="btn" disabled={busy} onClick={() => act(`/admin/campaigns/${c.id}/approve`, '승인했습니다.')}>승인</button>
            </div>
          </article>
        ))}
      </div>
      {!!pending?.revokes.length && <>
        <h2>선정 취소 심사</h2>
        {pending.revokes.map((a) => (
          <article key={a.id} className="card">
            <h3>{a.campaign.title}</h3>
            <p className="sub">{a.campaign.business_name} → {a.blogger.name}</p>
            <div className="pre">{a.revoke_reason}</div>
            <div className="actions">
              <button type="button" className="btn ghost" disabled={busy}
                onClick={() => act(`/admin/revokes/${a.id}/justified`, '타당한 사유로 처리했습니다.')}>타당함</button>
              <button type="button" className="btn danger" disabled={busy}
                onClick={() => confirm('광고주에게 패널티 1점을 주고 블로거에게 보상을 지급할까요?')
                  && act(`/admin/revokes/${a.id}/unjustified`, '패널티를 부과했습니다.')}>타당하지 않음</button>
            </div>
          </article>
        ))}
      </>}
      {!!pending?.disputes.length && <>
        <h2>반려 한도를 넘긴 리뷰</h2>
        {pending.disputes.map((a) => (
          <div key={a.id} className="card row"><span>{a.campaign.title} · {a.blogger.name}</span>
            <button type="button" className="btn" onClick={() => setReview(a)}>판정</button></div>
        ))}
      </>}
      <section className="card">
        <h2>패널티 내역</h2>
        {penalties?.length === 0 && <Empty>패널티가 없습니다.</Empty>}
        {penalties?.map((p) => (
          <div key={p.id} className="row">
            <span>{p.user} <span className="sub">{p.role === 'blogger' ? '블로거' : '광고주'} · {p.reason} · {p.points}점 · {day(p.created_at)}</span></span>
            {p.cancelled ? <span className="badge">취소됨</span> :
              <IconButton icon="close" label="패널티 취소" disabled={busy}
                onClick={() => confirm(`${p.user} 님의 패널티를 취소할까요?`) && act(`/admin/penalties/${p.id}/cancel`, '패널티를 취소했습니다.')} />}
          </div>
        ))}
        {pager}
      </section>
      {detail && (
        <Modal title={detail.title} onClose={() => setDetail(null)}>
          <img className="cover" src={detail.thumbnail_url} alt="" />
          <p className="sub">{KINDS[detail.kind]} · {detail.business_name} · {detail.capacity}명 × {won(detail.reward)}</p>
          <p>{detail.description}</p>
          {(detail.address || detail.notice) && <p className="sub lines">{[detail.address, detail.notice].filter(Boolean).join('\n')}</p>}
          {detail.product_url && <a className="btn ghost" href={detail.product_url} target="_blank" rel="noreferrer noopener">상품 페이지 열기</a>}
          {detail.slots.map((s) => <p key={s.id} className="sub">{when(s.starts_at)} · {s.capacity}명</p>)}
          <div className="pre">{detail.guide}</div>
          {detail.guide_images.map((src, i) => <img key={src} className="guide-image" src={src} alt={`안내 이미지 ${i + 1}`} />)}
        </Modal>
      )}
      {review && <Modal title="리뷰 판정" onClose={() => setReview(null)}><Review a={review} onDone={() => { setReview(null); reload() }} /></Modal>}
    </>
  )
}
