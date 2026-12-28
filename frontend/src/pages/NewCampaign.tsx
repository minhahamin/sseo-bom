import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { AddressField } from '../address'
import { applyTemplate, BLANK, TEMPLATES } from '../templates'
import { api, KINDS, type Kind, type Me } from '../api'
import { Icon, IconButton, useAction, useToast, won } from '../ui'

const HINTS: Record<Kind, string> = {
  visit: '매장에 방문해 체험', delivery: '제품을 받아 사용', online: '앱·서비스 이용권', class: '원데이 클래스·시식회',
}

function Thumbnail({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const toast = useToast()
  const pick = (input: HTMLInputElement) => {
    const file = input.files?.[0]
    input.value = ''
    if (!file) return
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
      return toast('5MB 이하의 JPG, PNG, WEBP 이미지를 골라 주세요.', true)
    }
    const reader = new FileReader()
    reader.onload = () => onChange(reader.result as string)
    reader.readAsDataURL(file)
  }
  return value ? (
    <div className="preview">
      <img src={value} alt="선택한 썸네일" />
      <IconButton icon="close" label="썸네일 삭제" onClick={() => onChange('')} />
    </div>
  ) : (
    <label className="drop">
      <Icon name="plus" size={28} />
      <b>썸네일 1장 (필수)</b>
      <span className="sub">JPG, PNG, WEBP · 5MB 이하 · 4:3 비율로 잘립니다</span>
      <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => pick(e.target)} />
    </label>
  )
}

function GuideImages({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const toast = useToast()
  const pick = (input: HTMLInputElement) => {
    const file = input.files?.[0]
    input.value = ''
    if (!file) return
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
      return toast('5MB 이하의 JPG, PNG, WEBP 이미지를 골라 주세요.', true)
    }
    const reader = new FileReader()
    reader.onload = () => onChange([...value, reader.result as string])
    reader.readAsDataURL(file)
  }
  return (
    <div className="shots">
      <span>안내 이미지 (선택, {value.length}/3)</span>
      <div>
        {value.map((src, i) => (
          <figure key={i}>
            <img src={src} alt={`안내 이미지 ${i + 1}`} />
            <IconButton icon="close" label={`안내 이미지 ${i + 1} 삭제`} onClick={() => onChange(value.filter((_, n) => n !== i))} />
          </figure>
        ))}
        {value.length < 3 && (
          <label className="drop"><Icon name="plus" size={24} /><span className="sub">이미지 추가</span>
            <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => pick(e.target)} />
          </label>
        )}
      </div>
    </div>
  )
}

function Verify({ me, refresh }: { me: Me; refresh: () => void }) {
  const { busy, run } = useAction()
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.currentTarget))
    if (await run(() => api('/business', body), '사업자 인증을 마쳤습니다.')) refresh()
  }
  return (
    <section className="card wide">
      <h2>사업자 인증</h2>
      <p className="sub">사업자등록증의 내용을 국세청 정보와 대조합니다. 계속사업자만 통과합니다.</p>
      {me.demo_mode && <p className="notice"><Icon name="alert" />데모 모드입니다. 실제 조회 대신 가짜 사업자를 씁니다. 번호 1000000002 · 개업일 20210315 · 대표자 이사장</p>}
      <form onSubmit={submit}>
        <label>사업자등록번호 (숫자 10자리)<input name="business_number" required pattern="\d{10}" inputMode="numeric" /></label>
        <label>상호<input name="business_name" required maxLength={100} /></label>
        <label>대표자명<input name="owner_name" required maxLength={50} /></label>
        <label>개업일 (YYYYMMDD)<input name="open_date" required pattern="\d{8}" inputMode="numeric" /></label>
        <button className="btn" disabled={busy}>인증하기</button>
      </form>
    </section>
  )
}

export default function NewCampaign({ me, refresh }: { me: Me; refresh: () => void }) {
  const [form, setForm] = useState({
    title: '', category: '생활', ...TEMPLATES.delivery,  keywords: '', mode: 'first',
    capacity: 5, reward: 10000, apply_days: 7, review_days: 14,
    kind: 'delivery' as Kind, address: '', address_detail: '', product_url: '', thumbnail: '',
    slots: [{ starts_at: '', capacity: 5 }],
    guide_images: [] as string[],
  })
  const { busy, run } = useAction()
  const navigate = useNavigate()
  const toast = useToast()
  if (!me.verified) return <Verify me={me} refresh={refresh} />

  const bind = (key: Exclude<keyof typeof form, 'slots' | 'guide_images'>) => ({
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
      setForm((f) => ({ ...f, [key]: e.target.type === 'number' ? Number(e.target.value) : e.target.value })),
  })
  const draft = () => run(async () => {
    const res = await api<{ guide: string; keywords: string[]; source: string }>('/campaigns/draft', {
      product: `${form.title}\n${form.description}`, category: form.category,
    })
    setForm((f) => ({ ...f, guide: res.guide, keywords: res.keywords.join(', ') }))
  }, '초안을 넣었습니다. 내용을 확인하고 고쳐 주세요.')
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!form.thumbnail) return toast('썸네일 이미지를 올려 주세요.', true)
    if ([form.description, form.notice, form.guide].some((v) => v.includes(BLANK))) {
      return toast(`템플릿의 ${BLANK} 부분을 내용에 맞게 바꿔 주세요.`, true)
    }
    const address = [form.address.trim(), form.address_detail.trim()].filter(Boolean).join(' ')
    const body = { ...form, address, slots: isClass ? form.slots : [], keywords: form.keywords.split(',').map((k) => k.trim()).filter(Boolean).slice(0, 5) }
    if (await run(() => api('/campaigns', body), '등록했습니다. 관리자 승인 뒤 공개됩니다.')) { refresh(); navigate('/campaigns') }
  }
  const isClass = form.kind === 'class'
  const people = isClass ? form.slots.reduce((sum, s) => sum + s.capacity, 0) : form.capacity
  const total = people * form.reward
  const setSlot = (i: number, patch: Partial<(typeof form.slots)[number]>) =>
    setForm((f) => ({ ...f, slots: f.slots.map((s, n) => (n === i ? { ...s, ...patch } : s)) }))

  return (
    <section className="card wide">
      <div className="row"><h2>캠페인 등록</h2><a className="btn ghost" href="/guide" target="_blank"><Icon name="alert" />광고주 가이드</a></div>
      <form onSubmit={submit}>
        <fieldset className="kinds">
          <legend>체험 유형</legend>
          {(Object.keys(KINDS) as Kind[]).map((k) => (
            <label key={k}>
              <input type="radio" name="kind" checked={form.kind === k} onChange={() => setForm((f) => applyTemplate(f, k))} />
              <b>{KINDS[k]}</b><span className="sub">{HINTS[k]}</span>
            </label>
          ))}
        </fieldset>
        <Thumbnail value={form.thumbnail} onChange={(thumbnail) => setForm((f) => ({ ...f, thumbnail }))} />
        <label>제목<input {...bind('title')} required minLength={2} maxLength={100} /></label>
        <div className="fields">
          <label>카테고리<select {...bind('category')}>{['맛집', '뷰티', '생활', '디지털', '여행'].map((c) => <option key={c}>{c}</option>)}</select></label>
          {!isClass && <label>모집 방식<select {...bind('mode')}><option value="first">선착순</option><option value="pick">직접 선정</option></select></label>}
        </div>
        <p className="sub">유형에 맞는 템플릿을 넣어 두었습니다. {BLANK} 부분을 바꿔 주세요.</p>
        <label>상품·서비스 소개<textarea {...bind('description')} required minLength={10} rows={4} /></label>
        {(form.kind === 'visit' || isClass) && (
          <AddressField label={isClass ? '장소 위치' : '매장 위치'} value={form.address} detail={form.address_detail}
            onChange={({ address, detail }) => setForm((f) => ({ ...f, address: address ?? f.address, address_detail: detail ?? f.address_detail }))} />
        )}
        {form.kind === 'delivery' && <label>상품 페이지 링크<input {...bind('product_url')} type="url" required maxLength={300} placeholder="https://" /></label>}
        <label>이용 안내 {form.kind !== 'online' && '(선택)'}<textarea {...bind('notice')} rows={4} required={form.kind === 'online'} minLength={form.kind === 'online' ? 5 : undefined} maxLength={500} /></label>
        <button type="button" className="btn ghost" disabled={busy || form.title.trim().length < 2} onClick={draft}><Icon name="spark" />AI로 가이드 초안 만들기</button>
        <label>리뷰 가이드<textarea {...bind('guide')} required minLength={10} rows={6} /></label>
        <GuideImages value={form.guide_images} onChange={(guide_images) => setForm((f) => ({ ...f, guide_images }))} />
        <label>필수 키워드 (쉼표로 구분, 5개까지)<input {...bind('keywords')} /></label>
        <div className="fields">
          {!isClass && <label>모집 인원<input type="number" min={1} max={1000} required {...bind('capacity')} /></label>}
          <label>1인 보상 (P)<input type="number" min={1000} step={1000} required {...bind('reward')} /></label>
          <label>모집 기간 (일)<input type="number" min={1} max={60} required {...bind('apply_days')} /></label>
          <label>리뷰 기간 (일)<input type="number" min={1} max={60} required {...bind('review_days')} /></label>
        </div>
        {isClass && (
          <fieldset className="schedule">
            <legend>시간대별 정원 (시간대마다 선착순 · 모집 마감 뒤 일정만 가능)</legend>
            {form.slots.map((s, i) => (
              <div key={i}>
                <input type="datetime-local" aria-label={`${i + 1}번 시간대 시작`} required value={s.starts_at} onChange={(e) => setSlot(i, { starts_at: e.target.value })} />
                <input type="number" aria-label={`${i + 1}번 시간대 정원`} min={1} max={200} required value={s.capacity} onChange={(e) => setSlot(i, { capacity: Number(e.target.value) })} />
                <IconButton icon="close" label="시간대 삭제" disabled={form.slots.length === 1}
                  onClick={() => setForm((f) => ({ ...f, slots: f.slots.filter((_, n) => n !== i) }))} />
              </div>
            ))}
            <button type="button" className="btn ghost" disabled={form.slots.length >= 20}
              onClick={() => setForm((f) => ({ ...f, slots: [...f.slots, { starts_at: '', capacity: 5 }] }))}><Icon name="plus" />시간대 추가</button>
          </fieldset>
        )}
        <div className="row"><span className="sub">예치 포인트 <b>{won(total)}</b> · 보유 {won(me.points)}</span>
          <button className="btn" disabled={busy || total > me.points}>{total > me.points ? '포인트가 부족합니다' : '예치하고 등록'}</button></div>
      </form>
    </section>
  )
}
