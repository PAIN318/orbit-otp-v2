// src/components/CountrySearch.tsx
import { useState } from 'react'
import type { Country } from '../lib/api'

type Props = { countries: Country[]; showPrice: boolean; onPick: (c: Country) => void }

export default function CountrySearch({ countries, showPrice, onPick }: Props) {
  const [query, setQuery] = useState('')
  const term = query.trim().toLowerCase().replace('+', '')
  const hits = term
    ? countries.filter((c) => c.name.toLowerCase().includes(term) || c.dial_code.slice(1).startsWith(term)).slice(0, 6)
    : []

  const choose = (c: Country) => {
    setQuery('')
    ;(document.activeElement as HTMLElement | null)?.blur()
    onPick(c)
  }

  return (
    <div className="search">
      <input type="search" value={query} aria-label="Search countries"
        placeholder={`Search ${countries.length} countries or +code`}
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && hits[0]) choose(hits[0]) }} />
      <ul>
        {hits.map((c) => (
          <li key={c.slug}>
            <button onClick={() => choose(c)}>
              <span>{c.name} {c.dial_code}</span>
              {showPrice && <b>from ₹{Math.round(c.mock_price_inr * 0.4)}</b>}
            </button>
          </li>
        ))}
        {term && !hits.length && <li>No country matches. Try a name or dial code.</li>}
      </ul>
    </div>
  )
}
