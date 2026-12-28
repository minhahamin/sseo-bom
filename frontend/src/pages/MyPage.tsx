import { Link } from 'react-router-dom'
import type { Me } from '../api'
import { Icon, won } from '../ui'

const ROLES = { blogger: '블로거', advertiser: '광고주', admin: '관리자' }
const SHORTCUTS = {
  blogger: [['/my', '내 체험'], ['/points', '포인트·패널티 내역'], ['/guide', '이용가이드']],
  advertiser: [['/campaigns', '내 캠페인'], ['/campaigns/new', '캠페인 등록'], ['/points', '포인트 충전·내역'], ['/guide', '이용가이드']],
  admin: [['/admin', '운영 관리'], ['/guide', '이용가이드']],
}

export default function MyPage({ me }: { me: Me }) {
  const { score, limit, banned_until, noshows, noshow_limit, permanent } = me.penalty
  const rows: [string, string][] = [['아이디', me.username], ['이름', me.name], ['가입 유형', ROLES[me.role]]]
  if (me.role === 'blogger') rows.push(['블로그 주소', me.blog_url || '등록하지 않음'])
  if (me.role === 'advertiser') {
    rows.push(['사업자 인증', me.verified ? '완료' : '아직 인증하지 않음'])
    if (me.verified) rows.push(['상호', me.business_name], ['사업자등록번호', me.business_number ?? '-'], ['대표자', me.owner_name])
  }
  return (
    <>
      <h1>마이페이지</h1>
      {me.role !== 'admin' && (
        <div className="split even">
          <section className="card">
            <span className="sub">보유 포인트</span>
            <h1>{won(me.points)}</h1>
          </section>
          <section className="card">
            <span className="sub">최근 90일 패널티</span>
            <h1>{score}점 <span className="sub">/ {limit}점</span></h1>
            <p className="sub">
              {permanent ? '영구 정지 상태입니다.' : banned_until ? '이용이 제한된 상태입니다.' : '이용 제한이 없습니다.'}
              {me.role === 'blogger' && ` · 누적 노쇼 ${noshows}/${noshow_limit}회`}
            </p>
          </section>
        </div>
      )}
      <section className="card">
        <h2>내 정보</h2>
        <dl className="profile">
          {rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
        </dl>
      </section>
      <div className="actions">
        {SHORTCUTS[me.role].map(([to, label]) => <Link key={to} to={to} className="btn ghost">{label}<Icon name="arrow" /></Link>)}
      </div>
    </>
  )
}
