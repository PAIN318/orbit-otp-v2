// src/App.tsx
import { lazy, useEffect, useState } from 'react'
import { api, type Country, type Order, type Quotes } from './lib/api'
import LazyGate from './components/LazyGate'
import ScrollIntro from './components/ScrollIntro'
import GalaxyMenu from './components/GalaxyMenu'
import GlassShatter, { type Point } from './components/GlassShatter'
import CountrySearch from './components/CountrySearch'
import OrderPanel from './components/OrderPanel'

const GlassGlobe = lazy(() => import('./components/GlassGlobe'))
type Phase = 'intro' | 'globe' | 'zoomed' | 'galaxy' | 'shatter' | 'order'
const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches

export default function App() {
  const [phase, setPhase] = useState<Phase>('intro')
  const [countries, setCountries] = useState<Country[]>([])
  const [balance, setBalance] = useState<number>()
  const [country, setCountry] = useState<Country | null>(null)
  const [picked, setPicked] = useState('')
  const [origins, setOrigins] = useState<Point[]>([])
  const [order, setOrder] = useState<Order | null>(null)
  const [note, setNote] = useState('')

  const [mock, setMock] = useState(false)
  const [quotes, setQuotes] = useState<Quotes | null>(null)

  useEffect(() => {
    setQuotes(null)
    if (!country) return
    let stale = false
    api.quote(country.slug)
      .then((q) => { if (!stale) setQuotes(q) })
      .catch((e) => { if (!stale) setNote(e.message) })
    return () => { stale = true }
  }, [country])

  useEffect(() => {
    api.catalog()
      .then((d) => { setCountries(d.countries); setBalance(d.balance); setMock(d.mock) })
      .catch(() => setNote('Cannot reach the server. Check that the backend is running, then reload.'))
  }, [])

  const busy = phase === 'shatter' || phase === 'order'

  const pickCountry = (c: Country) => {
    if (busy) return
    setNote('')
    if (c.slug === country?.slug) return
    setCountry(c)
    setPhase(still ? 'galaxy' : 'zoomed')
  }

  const pickApp = async (app: string, price: number, others: Point[]) => {
    if (phase !== 'galaxy' || !country) return
    setPicked(app); setOrigins(others); setOrder(null); setNote('')
    setPhase(still ? 'order' : 'shatter')
    try {
      const o = await api.buy(country.slug, app, price)
      setOrder(o); setBalance(o.balance)
    } catch (e) {
      setNote((e as Error).message); setPicked(''); setPhase('galaxy')
      api.quote(country.slug).then(setQuotes).catch(() => {})
    }
  }

  const reset = () => { setCountry(null); setPicked(''); setOrder(null); setPhase('globe') }

  return (
    <main>
      <span className="tele">Orbit OTP</span>
      <span className="tele br">{balance === undefined ? 'Connecting' : `Wallet ₹${balance}`}</span>
      <ScrollIntro still={still} />
      <section className="stage" aria-label="Choose a country">
        {!busy && <CountrySearch countries={countries} showPrice={mock} onPick={pickCountry} />}
        {!still && (
          <LazyGate poster={<div className="poster" />}
            onSeen={() => setPhase((p) => (p === 'intro' ? 'globe' : p))}>
            {(active) => (
              <GlassGlobe countries={countries} target={country} active={active}
                onPick={pickCountry} onArrive={() => setPhase((p) => (p === 'zoomed' ? 'galaxy' : p))} />
            )}
          </LazyGate>
        )}
        <div className="rings" aria-hidden="true" />
        {country && (phase === 'galaxy' || phase === 'shatter') && (
          <GalaxyMenu country={country} quotes={quotes} picked={picked} onPick={pickApp} onBack={reset} />
        )}
        {phase === 'shatter' && <GlassShatter origins={origins} onDone={() => setPhase('order')} />}
        {phase === 'order' && country && (order ? (
          <OrderPanel key={order.id} title={`${picked} in ${country.name}`} initial={order}
            onBalance={setBalance} onClose={reset} />
        ) : <p className="card">Requesting a number…</p>)}
        <p className="note" role="status">{note}</p>
      </section>
    </main>
  )
}
