import { useState } from 'react'
import { api, type Application, type Inspection } from '../api'
import { Badge, Empty, Icon, Modal, day, useAction, usePaged, useToast, when, won } from '../ui'

export function Checks({ result }: { result?: Inspection | null }) {
  if (!result) return null
  return (
    <>
      <ul className="checks">
        {result.checks.map((c) => (
          <li key={c.label} className={c.ok ? '' : 'no'}>
            <Icon name={c.ok ? 'check' : 'close'} size={16} />{c.label}<span>{c.detail}</span>
          </li>
        ))}
      </ul>
      {result.opinion && (
        <div className="pre"><b>AI 의견</b>{'\n'}{result.opinion.summary}
          {result.opinion.suggestions.map((s) => `\n· ${s}`)}</div>
      )}
    </>
  )
}

const started = (a: Application) => !!a.slot_starts_at && new Date(a.slot_starts_at) <= new Date()

export default function Blogger({ refresh }: { refresh: () => void }) {
  const { items: rows, reload, pager } = usePaged<Application>('/my/applications')
  const [target, setTarget] = useState<Application | null>(null)
  const { busy, run } = useAction()
  const toast = useToast()
  const done = () => { reload(); refresh() }

  const submit = async (f: FormData) => {
    let result: Application | undefined
    const ok = await run(async () => {
      result = await api<Application>(`/applications/${target!.id}/review`, {
        url: f.get('url'), body: f.get('body'), photo_count: Number(f.get('photo_count')), disclosed: f.get('disclosed') === 'on',
      })
    })
    if (!ok) return
    const failed = result?.inspection?.checks.filter((c) => !c.ok).map((c) => c.label) ?? []
    toast(failed.length ? `제출했습니다. 확인 필요: ${failed.join(', ')}` : '리뷰를 제출했습니다.')
    setTarget(null)
    done()
  }
  const cancel = async (a: Application) => {
    if (a.status === 'selected' && !confirm('선정 후 취소하면 패널티 1점이 쌓입니다. 취소할까요?')) return
    if (await run(() => api(`/applications/${a.id}/cancel`, {}), '신청을 취소했습니다.')) done()
  }

  return (
    <>
      <h1>내 체험</h1>
      {rows?.length === 0 && <Empty>아직 신청한 체험단이 없습니다.</Empty>}
      <div className="split">
        {rows?.map((a) => (
          <article key={a.id} className="card">
            <div className="row"><h3>{a.campaign.title}</h3><Badge status={a.status} /></div>
            <p className="sub">
              {a.campaign.business_name} · {won(a.campaign.reward)}
              {a.status === 'selected' && ` · ${day(a.due_at)}까지 제출`}
            </p>
            {a.slot_starts_at && <p><Icon name="clock" size={16} /> {when(a.slot_starts_at)}</p>}
            {a.status === 'selected' && a.revoke_reason && <p className="notice"><Icon name="alert" />광고주가 선정 취소를 요청해 관리자가 심사 중입니다. 사유: {a.revoke_reason}</p>}
            {a.reject_reason && <p className="notice"><Icon name="alert" />반려 사유: {a.reject_reason}</p>}
            <div className="actions">
              {['applied', 'waitlisted', 'selected'].includes(a.status) && !(a.status === 'selected' && a.revoke_reason) && a.campaign.status === 'open' && !started(a) && (
                <button type="button" className="btn danger" disabled={busy} onClick={() => cancel(a)}>신청 취소</button>
              )}
              {a.status === 'selected' && !a.revoke_reason && (!a.slot_starts_at || started(a)) && <button type="button" className="btn" onClick={() => setTarget(a)}><Icon name="plus" />리뷰 제출</button>}
            </div>
          </article>
        ))}
      </div>
      {pager}
      {target && (
        <Modal title="리뷰 제출" onClose={() => setTarget(null)}>
          <div className="pre">{target.campaign.guide}{'\n'}필수 키워드: {target.campaign.keywords.join(', ')}</div>
          {target.campaign.guide_images.map((src, i) => <img key={src} className="guide-image" src={src} alt={`광고주 안내 이미지 ${i + 1}`} />)}
          <form onSubmit={(e) => { e.preventDefault(); submit(new FormData(e.currentTarget)) }}>
            <label>게시한 글 주소<input name="url" type="url" required defaultValue={target.review_url} /></label>
            <label>본문 붙여넣기<textarea name="body" required minLength={20} rows={8} defaultValue={target.review_body} /></label>
            <label>사진 수<input name="photo_count" type="number" min={0} max={100} required defaultValue={3} /></label>
            <p className="notice"><Icon name="alert" /><span>공정위 기준: 대가를 받은 사실을 <b>제목이나 첫 부분</b>에 밝혀야 합니다. <a href="/guide" target="_blank"><u>이용가이드 보기</u></a></span></p>
            <label className="check"><input name="disclosed" type="checkbox" required />제목이나 첫 부분에 제품·서비스를 제공받았다고 밝혔습니다.</label>
            <button className="btn" disabled={busy}>{busy ? '검수하는 중…' : '제출하기'}</button>
          </form>
        </Modal>
      )}
    </>
  )
}
