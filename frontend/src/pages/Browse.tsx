import { useState } from 'react'
import { Link } from 'react-router-dom'
import { mapLink, region } from '../address'
import { api, KINDS, type Campaign, type Kind, type Me } from '../api'
import { Empty, Icon, Modal, day, dday, useAction, useData, when, won } from '../ui'

export function Ticket({ c, onClick }: { c: Campaign; onClick: () => void }) {
  return (
    <button type="button" className="ticket" onClick={onClick}>
      <div className="art">
        <img src={c.thumbnail_url} alt="" loading="lazy" />
        <span className="badge solid">{KINDS[c.kind]}</span>
        <span className="badge">{c.kind === 'class' ? '시간대 선착순' : c.mode === 'first' ? '선착순' : '선정'} · {dday(c.apply_deadline)}</span>
      </div>
      <div className="body">
        <span className="sub">{c.business_name} · {c.category}</span>
        <h3>{c.title}</h3>
        <div className="meter"><i style={{ width: `${Math.min(100, (c.selected_count / c.capacity) * 100)}%` }} /></div>
        <span className="sub">{c.selected_count} / {c.capacity}명 선정</span>
      </div>
      <div className="stub"><span className="reward">{won(c.reward)}</span><Icon name="arrow" /></div>
    </button>
  )
}

export default function Browse({ me, refresh }: { me: Me | null; refresh: () => void }) {
  const [list, reload] = useData<Campaign[]>('/campaigns')
  const [category, setCategory] = useState('')
  const [kind, setKind] = useState<Kind | ''>('')
  const [area, setArea] = useState('')
  const [mode, setMode] = useState('')
  const [sort, setSort] = useState('latest')
  const [open, setOpen] = useState<Campaign | null>(null)
  const { busy, run } = useAction()
  const areas = [...new Set(list?.map((c) => region(c.address)).filter(Boolean))].sort()
  const shown = list
    ?.filter((c) => (!category || c.category === category) && (!kind || c.kind === kind)
      && (!area || region(c.address) === area) && (!mode || c.mode === mode))
    .sort((a, b) => sort === 'reward' ? b.reward - a.reward
      : sort === 'deadline' ? a.apply_deadline.localeCompare(b.apply_deadline) : b.id - a.id)
  const [slotId, setSlotId] = useState<number | null>(null)
  const seat = open?.kind === 'class' ? open.slots.find((s) => s.id === slotId) : open
  const full = !!seat && seat.selected_count >= seat.capacity

  const apply = async (form: FormData) => {
    const ok = await run(async () => {
      const res = await api<{ status: string }>(`/campaigns/${open!.id}/apply`, { ...Object.fromEntries(form), slot_id: slotId })
      return res
    }, '신청했습니다. 결과는 내 체험에서 확인하세요.')
    if (ok) { setOpen(null); reload(); refresh() }
  }

  return (
    <>
      <section className="hero">
        <h1>사기 전에,<br /><em>먼저 써 봄.</em></h1>
        <p>사업자 인증을 마친 광고주의 체험단만 모았습니다.</p>
        <svg className="deco" width="260" height="260" viewBox="0 0 24 24" fill="none" stroke="#d7ff4f" strokeWidth=".9" aria-hidden="true">
          <path d="M3 7h18v3a2 2 0 000 4v3H3v-3a2 2 0 000-4zM15 7v10" />
        </svg>
      </section>
      <div className="tabs" role="group" aria-label="체험 유형">
        {(['', ...Object.keys(KINDS)] as (Kind | '')[]).map((k) => (
          <button type="button" key={k} aria-pressed={kind === k} onClick={() => setKind(k)}>{k ? KINDS[k] : '전체 유형'}</button>
        ))}
      </div>
      <div className="chips">
        {['', '맛집', '뷰티', '생활', '디지털', '여행'].map((c) => (
          <button type="button" key={c} className="chip" aria-pressed={category === c} onClick={() => setCategory(c)}>
            {c && <Icon name={c} size={16} />}{c || '전체'}
          </button>
        ))}
      </div>
      <div className="filters">
        <label>지역<select value={area} onChange={(e) => setArea(e.target.value)}>
          <option value="">전체 지역</option>
          {areas.map((a) => <option key={a}>{a}</option>)}
        </select></label>
        <label>모집 방식<select value={mode} onChange={(e) => setMode(e.target.value)}>
          <option value="">전체 방식</option><option value="first">선착순</option><option value="pick">선정</option>
        </select></label>
        <label>정렬<select value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="latest">최신순</option><option value="deadline">마감 임박순</option><option value="reward">보상 높은 순</option>
        </select></label>
      </div>
      <div className="grid">{shown?.map((c) => <Ticket key={c.id} c={c} onClick={() => { setSlotId(null); setOpen(c) }} />)}</div>
      {shown?.length === 0 && <Empty>모집 중인 체험단이 없습니다.</Empty>}
      {open && (
        <Modal title={open.title} onClose={() => setOpen(null)}>
          <img className="cover" src={open.thumbnail_url} alt="" />
          <div className="chips"><span className="badge solid">{KINDS[open.kind]}</span><span className="badge">{open.category}</span></div>
          <p>{open.description}</p>
          {open.address && <p><b>{open.kind === 'class' ? '장소' : '매장 주소'}</b> {open.address} <a className="icon-btn" href={mapLink(open.address)} target="_blank" rel="noreferrer noopener" aria-label="지도에서 보기" title="지도에서 보기"><Icon name="pin" /></a></p>}
          {open.product_url && <a className="btn ghost" href={open.product_url} target="_blank" rel="noreferrer noopener"><Icon name="link" />상품 페이지 보기</a>}
          {open.notice && <div><b>이용 안내</b><p className="lines">{open.notice}</p></div>}
          <p className="sub">{open.business_name} · 모집 마감 {day(open.apply_deadline)} · 리뷰 마감 {day(open.review_deadline)} · 보상 {won(open.reward)}</p>
          <div className="pre">{open.guide}</div>
          {open.guide_images.map((src, i) => <img key={src} className="guide-image" src={src} alt={`광고주 안내 이미지 ${i + 1}`} loading="lazy" />)}
          <div className="chips">{open.keywords.map((k) => <span key={k} className="badge blue">#{k}</span>)}</div>
          {me?.role === 'blogger' ? (
            <form onSubmit={(e) => { e.preventDefault(); apply(new FormData(e.currentTarget)) }}>
              {open.kind === 'class' && (
                <fieldset className="slots">
                  <legend>참여할 시간대</legend>
                  {open.slots.map((s) => (
                    <label key={s.id}>
                      <input type="radio" name="slot" required checked={slotId === s.id} onChange={() => setSlotId(s.id)}
                        disabled={new Date(s.starts_at) <= new Date()} />
                      <b>{when(s.starts_at)}</b>
                      <span className="sub">{s.selected_count >= s.capacity ? '마감 · 대기 가능' : `${s.capacity - s.selected_count}자리 남음`}</span>
                    </label>
                  ))}
                </fieldset>
              )}
              {open.kind === 'delivery' && <>
                <div className="fields">
                  <label>받는 분<input name="ship_name" required maxLength={50} autoComplete="name" /></label>
                  <label>연락처<input name="ship_phone" required maxLength={20} pattern="[0-9\-]+" inputMode="tel" autoComplete="tel" /></label>
                </div>
                <label>배송지<input name="ship_address" required maxLength={200} autoComplete="street-address" /></label>
                <p className="sub">배송지는 선정된 경우에만 광고주에게 보입니다.</p>
              </>}
              <label>광고주에게 한마디<input name="message" maxLength={300} /></label>
              {open.mode === 'first' && <p className="sub">선정 후 취소하거나 리뷰 기한을 넘기면 패널티가 쌓입니다.</p>}
              <button className="btn" disabled={busy}>
                {open.mode === 'pick' ? '신청하기' : full ? '대기 신청하기' : '바로 신청하기'}
              </button>
            </form>
          ) : !me && <Link to="/login" className="btn">로그인하고 신청하기</Link>}
        </Modal>
      )}
    </>
  )
}
