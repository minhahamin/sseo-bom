import { useState } from 'react'
import type { Role } from '../api'
import { Icon, type IconName } from '../ui'

type Audience = 'blogger' | 'advertiser'
type Step = [IconName, string, string]

const STEPS: Record<Audience, Step[]> = {
  blogger: [
    ['search', '찾고 신청', '유형·지역으로 골라 신청합니다. 선착순은 바로 선정되고, 정원이 차면 대기합니다.'],
    ['user', '선정', '직접 선정형은 모집 마감 3일 안에 광고주가 고릅니다.'],
    ['spark', '체험', '배송·방문·클래스·온라인 안내에 따라 직접 써 봅니다.'],
    ['link', '리뷰 제출', '기한 안에 글 주소와 본문을 냅니다. 반려되면 고쳐서 다시 냅니다.'],
    ['check', '포인트 지급', '광고주가 승인하면 지급됩니다. 5일 동안 검수가 없으면 자동 승인됩니다.'],
  ],
  advertiser: [
    ['check', '사업자 인증', '국세청 정보와 일치하는 계속사업자만 등록할 수 있습니다.'],
    ['plus', '충전과 등록', '보상 × 인원만큼 포인트를 예치합니다. 썸네일은 필수입니다.'],
    ['clock', '승인과 모집', '관리자 승인 뒤 공개됩니다. 직접 선정형은 마감 3일 안에 선정하세요.'],
    ['search', '리뷰 검수', '5일 안에 승인하거나 반려합니다. 반려는 2번까지입니다.'],
    ['arrow', '종료와 환급', '지급하지 않은 예치금은 돌려받습니다.'],
  ],
}

const PENALTIES: Record<Audience, [string, string][]> = {
  blogger: [['리뷰 기한 초과 (노쇼)', '3점'], ['클래스·행사 불참 (노쇼)', '3점'], ['선정 후 취소', '1점']],
  advertiser: [['선정자가 있는 캠페인 취소 (선정자에게 보상 지급)', '3점'], ['타당하지 않은 선정 취소 (블로거에게 보상 지급)', '1점'], ['선정 기한 안에 선정하지 않음', '1점'], ['5일 안에 검수하지 않음 (자동 승인)', '1점']],
}

const DUTIES: Record<Audience, string[]> = {
  blogger: [
    '제품·서비스, 포인트 등 대가를 받았다면 글마다 알기 쉽게 밝혀야 합니다.',
    '의무 유지 기간이 지나도 표시를 지우지 않습니다. 다른 SNS에 다시 올려도 표시합니다.',
    '써 보지 않은 내용이나 사실과 다른 내용을 쓰지 않습니다.',
    '사업자에 해당하는 경우에는 표시광고법의 책임을 질 수 있습니다.',
  ],
  advertiser: [
    '블로거가 대가를 받았다는 사실이 드러나게 해야 합니다. 표시를 빼 달라고 요청할 수 없습니다.',
    '리뷰 내용에 대한 입증 책임은 광고주에게 있습니다. 확인되지 않은 효능·성능을 쓰게 하지 마세요.',
    '블로거의 원래 내용을 고쳐 뜻을 왜곡하면 안 됩니다.',
    '별점·긍정적인 내용을 조건으로 대가를 주면 기만 광고가 될 수 있습니다.',
  ],
}

/** 표시 위치의 좋은 예와 나쁜 예 */
function PostFigure({ good }: { good: boolean }) {
  const lines = good ? [96, 118, 140, 162] : [60, 82, 104, 126]
  return (
    <figure className={`post ${good ? 'good' : 'bad'}`}>
      <svg viewBox="0 0 240 210" role="img" aria-label={good ? '글 첫 부분에 대가성 표시를 둔 예' : '글 끝에 흐리게 표시한 예'}>
        <rect x="1" y="1" width="238" height="208" rx="14" className="paper" />
        <rect x="18" y="18" width="150" height="12" rx="6" className="title" />
        {good && <><rect x="18" y="44" width="204" height="34" rx="8" className="mark" /><text x="28" y="66">[협찬] 제품을 제공받아 작성</text></>}
        {lines.map((y, i) => <rect key={y} x="18" y={y} width={i % 2 ? 170 : 204} height="9" rx="4.5" className="line" />)}
        {!good && <text x="18" y="194" className="faint">#일상 #후기 #협찬</text>}
      </svg>
      <figcaption><Icon name={good ? 'check' : 'close'} size={16} />{good ? '제목이나 첫 부분에, 본문과 구분해서' : '글 끝, 여러 해시태그 사이, 댓글, 더보기'}</figcaption>
    </figure>
  )
}

export default function Guide({ role }: { role?: Role }) {
  const [who, setWho] = useState<Audience>(role === 'advertiser' ? 'advertiser' : 'blogger')
  return (
    <>
      <h1>이용가이드</h1>
      <div className="tabs" role="group" aria-label="대상">
        {([['blogger', '블로거'], ['advertiser', '광고주']] as const).map(([id, label]) => (
          <button type="button" key={id} aria-pressed={who === id} onClick={() => setWho(id)}>{label}</button>
        ))}
      </div>

      <ol className="steps">
        {STEPS[who].map(([icon, title, text], i) => (
          <li key={title} className="card"><i><Icon name={icon} size={24} /></i><h3>{i + 1}. {title}</h3><p className="sub">{text}</p></li>
        ))}
      </ol>

      <section className="card">
        <h2>공정거래위원회 표시 기준</h2>
        <p className="sub">「추천·보증 등에 관한 표시·광고 심사지침」 (공정거래위원회예규 제499호, 2026. 6. 1. 시행)</p>
        <div className="split"><PostFigure good /><PostFigure good={false} /></div>
        <div className="split">
          <div>
            <h3>이렇게 쓰세요</h3>
            <p>[협찬] ○○로부터 △△와 포인트를 제공받아 작성</p>
            <p className="sub">‘상품 협찬’, ‘무료 상품’, ‘대가성 광고’, ‘#광고’, ‘#협찬’처럼 대가가 분명한 표현</p>
          </div>
          <div>
            <h3>이것만으로는 안 됩니다</h3>
            <p className="sub">‘체험단’, ‘체험 후기’, ‘선물’, ‘서포터즈’, ‘AD’, ‘PR’, ‘~에서 보내주셨어요’, ‘수수료를 받을 수 있음’</p>
          </div>
        </div>
        <ul className="bullets">
          <li><b>사진 게시물:</b> 사진 안에 표시합니다. 사진과 본문이 이어져 바로 알 수 있으면 글 첫 부분도 가능합니다. 해시태그는 첫 번째에 둡니다.</li>
          <li><b>영상·실시간 방송:</b> 제목이나 영상 안에 표시합니다. 영상 안에는 시작과 끝, 중간에 반복해서 넣습니다.</li>
        </ul>
        <h3>{who === 'blogger' ? '블로거가 지킬 일' : '광고주가 지킬 일'}</h3>
        <ul className="bullets">{DUTIES[who].map((d) => <li key={d}>{d}</li>)}</ul>
        {who === 'advertiser' && (
          <p className="notice"><Icon name="alert" />부당한 표시·광고를 하거나 하게 한 사업자에게는 관련 매출액의 2% 이내(산정이 어려우면 5억 원 이내) 과징금, 2년 이하 징역 또는 1억 5천만 원 이하 벌금이 정해져 있습니다. (표시·광고의 공정화에 관한 법률 제9조, 제17조)</p>
        )}
        <p className="sub">
          2026년 12월 28일에 확인한 내용을 줄인 것으로 법률 자문이 아닙니다. 원문:{' '}
          <a href="https://www.law.go.kr/LSW/admRulInfoP.do?admRulSeq=2100000280130" target="_blank" rel="noreferrer noopener"><u>심사지침</u></a>,{' '}
          <a href="https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=268659" target="_blank" rel="noreferrer noopener"><u>표시광고법</u></a>
        </p>
      </section>

      <section className="card">
        <h2>써봄 패널티 기준</h2>
        <div className="table"><table><tbody>
          {PENALTIES[who].map(([reason, score]) => <tr key={reason}><td>{reason}</td><td className="num">{score}</td></tr>)}
        </tbody></table></div>
        <p className="sub">최근 90일 합산 3점이면 30일 동안 {who === 'blogger' ? '신청' : '캠페인 등록'}이 제한됩니다.
          {who === 'blogger' && ' 노쇼가 기간에 상관없이 3번 쌓이면 영구 정지됩니다.'}</p>
      </section>
    </>
  )
}
