// src/components/OrderPanel.tsx
import { useEffect, useState } from 'react'
import { api, type Order } from '../lib/api'

const LABEL: Record<Order['status'], string> = {
  PENDING: 'Waiting for the SMS', RECEIVED: 'Code received', CANCELLING: 'Cancelling',
  CANCELLED: 'Cancelled and refunded', EXPIRED: 'Expired and refunded',
}

type Props = { title: string; initial: Order; onBalance: (n: number) => void; onClose: () => void }

export default function OrderPanel({ title, initial, onBalance, onClose }: Props) {
  const [order, setOrder] = useState(initial)
  const [error, setError] = useState('')
  const open = order.status === 'PENDING' || order.status === 'CANCELLING'

  useEffect(() => {
    onBalance(order.balance)
    if (!open) return
    const timer = setTimeout(() => {
      api.status(order.id)
        .then((o) => { setOrder(o); setError('') })
        .catch((e) => { setError(e.message); setOrder({ ...order }) })
    }, 2500)
    return () => clearTimeout(timer)
  }, [order])

  const cancel = () => api.cancel(order.id).then(setOrder).catch((e) => setError(e.message))

  return (
    <article className="card">
      <span className="cap">{title}, ₹{order.price}</span>
      <strong className="phone">{order.phone}</strong>
      <output className="otp" aria-live="polite">{order.code ?? '······'}</output>
      <span>{LABEL[order.status]}</span>
      {error && <span className="warn">{error}</span>}
      {open
        ? <button className="cta" onClick={cancel} disabled={order.status === 'CANCELLING'}>Cancel &amp; Refund</button>
        : <button className="cta" onClick={onClose}>Get another number</button>}
    </article>
  )
}
