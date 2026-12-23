// src/components/GalaxyMenu.tsx
import { useRef } from 'react'
import type { Country, Quotes } from '../lib/api'
import type { Point } from './GlassShatter'

type Props = {
  country: Country; picked: string; quotes: Quotes | null
  onPick: (app: string, price: number, others: Point[]) => void; onBack: () => void
}

export default function GalaxyMenu({ country, quotes, picked, onPick, onBack }: Props) {
  const nodes = useRef<Record<string, HTMLButtonElement | null>>({})
  const apps = Object.entries(quotes ?? {})
  const spots = apps.map((_, i) => {
    const a = (i / apps.length) * Math.PI * 2 - Math.PI / 2
    return { x: 50 + 36 * Math.cos(a), y: 50 + 36 * Math.sin(a) }
  })

  const choose = (app: string) => {
    const others = apps.filter(([name]) => name !== app).map(([name]) => {
      const r = nodes.current[name]!.getBoundingClientRect()
      return { x: r.x + r.width / 2, y: r.y + r.height / 2 }
    })
    onPick(app, quotes![app].price, others)
  }

  return (
    <div className="galaxy">
      <div className="orbit">
        <svg viewBox="0 0 100 100">
          <circle cx="50" cy="50" r="36" fill="none" />
          {spots.map((s, i) => <line key={i} x1="50" y1="50" x2={s.x} y2={s.y} />)}
        </svg>
        {apps.map(([app, q], i) => (
          <button key={app} ref={(el) => { nodes.current[app] = el }} disabled={!!picked || !q.in_stock}
            className={`node ${picked ? (picked === app ? 'on' : 'gone') : ''}`}
            style={{ left: `${spots[i].x}%`, top: `${spots[i].y}%` }} onClick={() => choose(app)}>
            <span>{app}</span><b>₹{q.price}</b>
            <small>{!q.in_stock ? 'Sold out' : q.success_rate != null ? `${Math.round(q.success_rate)}% success` : ''}</small>
          </button>
        ))}
      </div>
      <h2>{country.name} {country.dial_code}</h2>
      {!quotes && <span>Checking prices…</span>}
      {!picked && <button className="back" onClick={onBack}>Back to globe</button>}
    </div>
  )
}
