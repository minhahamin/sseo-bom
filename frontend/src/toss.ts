import { api } from './api'

const SRC = 'https://js.tosspayments.com/v2/standard'
type Toss = (clientKey: string) => {
  payment: (o: { customerKey: string }) => { requestPayment: (o: object) => Promise<void> }
}
const lib = () => (window as unknown as { TossPayments?: Toss }).TossPayments

function load(): Promise<Toss> {
  const ready = lib()
  if (ready) return Promise.resolve(ready)
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SRC
    script.onload = () => resolve(lib()!)
    script.onerror = () => { script.remove(); reject(new Error('결제창을 불러오지 못했습니다.')) }
    document.head.append(script)
  })
}

/** 서버에 주문을 만든 뒤 결제창으로 이동한다. 승인은 성공 화면에서 서버가 한다. */
export async function payWithToss(amount: number) {
  const order = await api<{ order_id: string; client_key: string; customer_key: string }>('/points/orders', { amount })
  const TossPayments = await load()
  await TossPayments(order.client_key).payment({ customerKey: order.customer_key }).requestPayment({
    method: 'CARD',
    amount: { currency: 'KRW', value: amount },
    orderId: order.order_id,
    orderName: '써봄 포인트 충전',
    successUrl: `${location.origin}/points/success`,
    failUrl: `${location.origin}/points/fail`,
  })
}
