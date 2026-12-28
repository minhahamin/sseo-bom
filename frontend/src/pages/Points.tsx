import { useState } from 'react'
import { payWithToss } from '../toss'
import { api, type Me } from '../api'
import { Badge, Empty, Icon, day, useAction, useData, usePaged, won } from '../ui'

type Entry = { id: number; amount: number; memo: string; created_at: string }
export type PenaltyRow = { id: number; reason: string; points: number; cancelled: boolean; created_at: string; user: string; role: string }

export default function Points({ me, refresh }: { me: Me; refresh: () => void }) {
  const { items: ledger, reload, pager, first } = usePaged<Entry>('/points')
  const { items: penalties, pager: penaltyPager } = usePaged<PenaltyRow>('/penalties')
  const [amount, setAmount] = useState(50000)
  const [requestId, setRequestId] = useState(() => crypto.randomUUID())
  const { busy, run } = useAction()
  const [config] = useData<{ client_key: string }>(me.role === 'advertiser' ? '/points/config' : '/points')
  const charge = async () => {
    if (config?.client_key) return run(() => payWithToss(amount))
    // 실패 뒤 다시 눌러도 같은 요청 번호를 보내 두 번 충전되지 않게 한다.
    if (await run(() => api('/points/charge', { amount, request_id: requestId }), '충전했습니다.')) {
      setRequestId(crypto.randomUUID()); first(); reload(); refresh()
    }
  }
  const { score, limit, banned_until, noshows, noshow_limit, permanent } = me.penalty
  return (
    <>
      <h1>포인트·패널티</h1>
      <div className="split">
        <section className="card">
          <span className="sub">보유 포인트</span>
          <h1>{won(me.points)}</h1>
          {me.role === 'advertiser' && <>
            <div className="chips">
              {[10000, 50000, 100000, 500000].map((v) => (
                <button type="button" key={v} className="chip" aria-pressed={amount === v} onClick={() => { setAmount(v); setRequestId(crypto.randomUUID()) }}>{won(v)}</button>
              ))}
            </div>
            <button type="button" className="btn" disabled={busy || !config} onClick={charge}><Icon name="plus" />{won(amount)} 충전</button>
            <p className="sub">{config?.client_key ? '토스페이먼츠 테스트 결제창이 열립니다.' : '데모 충전입니다.'} 실제 돈은 빠져나가지 않습니다.</p>
          </>}
        </section>
        <section className="card">
          <span className="sub">최근 90일 패널티</span>
          <h1>{score}점</h1>
          <div className="meter"><i style={{ width: `${Math.min(100, (score / limit) * 100)}%`, background: score ? 'var(--red)' : undefined }} /></div>
          {me.role === 'blogger' && (
            <p className={permanent ? 'notice' : 'sub'}>
              {permanent ? `노쇼가 ${noshow_limit}번 쌓여 영구 정지되었습니다.` : `누적 노쇼 ${noshows}/${noshow_limit}회 · ${noshow_limit}회가 되면 영구 정지됩니다.`}
            </p>
          )}
          <p className="sub">{banned_until ? `${day(banned_until)}까지 ${me.role === 'blogger' ? '신청' : '캠페인 등록'}이 제한됩니다.` : `${limit}점이 되면 30일 동안 이용이 제한됩니다.`}</p>
          {penalties?.map((p) => (
            <div key={p.id} className="row"><span>{p.reason} <span className="sub">{day(p.created_at)}</span></span>
              {p.cancelled ? <Badge status="cancelled" /> : <span className="badge red">{p.points}점</span>}</div>
          ))}
          {penaltyPager}
        </section>
      </div>
      <section className="card">
        <h2>포인트 내역</h2>
        {ledger?.length === 0 ? <Empty>아직 내역이 없습니다.</Empty> : (
          <div className="table"><table><tbody>
            {ledger?.map((r) => (
              <tr key={r.id}><td>{day(r.created_at)}</td><td>{r.memo}</td><td className={`num ${r.amount > 0 ? 'plus' : 'minus'}`}>{r.amount > 0 ? '+' : ''}{won(r.amount)}</td></tr>
            ))}
          </tbody></table></div>
        )}
        {pager}
      </section>
    </>
  )
}
