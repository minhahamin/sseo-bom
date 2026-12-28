import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { Icon, won } from '../ui'

export function PaySuccess({ refresh }: { refresh: () => void }) {
  const [query] = useSearchParams()
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [tries, setTries] = useState(0)
  const amount = Number(query.get('amount'))

  useEffect(() => {
    setError('')
    // 두 번 호출돼도 서버가 한 번만 충전한다
    api('/points/confirm', { payment_key: query.get('paymentKey'), order_id: query.get('orderId'), amount })
      .then(() => { setDone(true); refresh() }, (e: Error) => setError(e.message))
  }, [tries])

  return (
    <section className="card narrow">
      <h2>{done ? '충전했습니다' : error ? '충전하지 못했습니다' : '결제를 확인하고 있습니다'}</h2>
      {done && <p><b>{won(amount)}</b>가 보유 포인트에 더해졌습니다.</p>}
      {error && <>
        <p className="notice"><Icon name="alert" />{error}</p>
        <button type="button" className="btn ghost" onClick={() => setTries(tries + 1)}>다시 확인</button>
      </>}
      <Link to="/points" className="btn">포인트 내역 보기</Link>
    </section>
  )
}

export function PayFail() {
  const [query] = useSearchParams()
  return (
    <section className="card narrow">
      <h2>결제를 마치지 않았습니다</h2>
      <p className="sub">{query.get('message') || '결제가 취소되었거나 실패했습니다.'}</p>
      <Link to="/points" className="btn">다시 충전하기</Link>
    </section>
  )
}
