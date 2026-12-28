import { useEffect, useRef, useState } from 'react'
import { Icon, IconButton, useToast } from './ui'

// 다음 우편번호 서비스(키 없이 쓰는 주소 검색). 검색을 누를 때만 불러온다.
const SRC = 'https://t1.kakaocdn.net/mapjsapi/bundle/postcode/prod/postcode.v2.js'
type Postcode = new (o: { oncomplete: (d: { roadAddress: string; jibunAddress: string }) => void; width: string; height: string }) => { embed: (el: HTMLElement) => void }
const lib = () => (window as unknown as { daum?: { Postcode: Postcode } }).daum?.Postcode

export const mapLink = (address: string) => `https://map.kakao.com/link/search/${encodeURIComponent(address)}`

const REGIONS: Record<string, string> = { 충청북: '충북', 충청남: '충남', 전라북: '전북', 전라남: '전남', 경상북: '경북', 경상남: '경남' }
/** 주소 앞머리로 지역을 정한다. 예: '서울특별시 …' → '서울' */
export const region = (address: string) => address ? REGIONS[address.slice(0, 3)] ?? address.slice(0, 2) : ''

export function AddressField({ label, value, detail, onChange }: {
  label: string; value: string; detail: string; onChange: (patch: { address?: string; detail?: string }) => void
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const toast = useToast()

  useEffect(() => {
    if (!open) return
    const show = () => {
      const Ctor = lib()
      if (!Ctor || !box.current) return
      box.current.replaceChildren()
      new Ctor({
        width: '100%', height: '100%',
        oncomplete: (d) => { onChange({ address: d.roadAddress || d.jibunAddress }); setOpen(false) },
      }).embed(box.current)
    }
    if (lib()) { show(); return }
    const script = document.createElement('script')
    script.src = SRC
    script.onload = show
    script.onerror = () => { script.remove(); setOpen(false); toast('주소 검색을 불러오지 못했습니다. 직접 입력해 주세요.', true) }
    document.head.append(script)
    // onChange 는 열려 있는 동안 바뀌어도 다시 그릴 필요가 없다
  }, [open])

  return (
    <div className="address">
      <label>{label}
        <span className="with-button">
          <input required minLength={5} maxLength={150} value={value} onChange={(e) => onChange({ address: e.target.value })} />
          <button type="button" className="btn ghost" onClick={() => setOpen(true)}><Icon name="search" />주소 검색</button>
        </span>
      </label>
      {open && (
        <div className="finder">
          <div className="row"><b className="sub">주소 검색</b><IconButton icon="close" label="주소 검색 닫기" onClick={() => setOpen(false)} /></div>
          <div ref={box} />
        </div>
      )}
      <label>상세 위치 (선택)<input maxLength={40} value={detail} placeholder="건물명, 층, 호" onChange={(e) => onChange({ detail: e.target.value })} /></label>
      {value.trim().length >= 5 && <a className="btn ghost" href={mapLink(value)} target="_blank" rel="noreferrer noopener"><Icon name="pin" />지도에서 위치 확인</a>}
    </div>
  )
}
