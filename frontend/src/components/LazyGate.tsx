// src/components/LazyGate.tsx
import { Suspense, useEffect, useRef, useState, type ReactNode } from 'react'

type Props = { poster: ReactNode; onSeen: () => void; children: (active: boolean) => ReactNode }

export default function LazyGate({ poster, onSeen, children }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [near, setNear] = useState(false)
  const [active, setActive] = useState(false)

  useEffect(() => {
    let onScreen = false
    const update = () => setActive(onScreen && !document.hidden)
    const loader = new IntersectionObserver(([e]) => e.isIntersecting && setNear(true), { rootMargin: '300px 0px' })
    const viewer = new IntersectionObserver(([e]) => {
      onScreen = e.isIntersecting
      if (onScreen) onSeen()
      update()
    })
    loader.observe(ref.current!)
    viewer.observe(ref.current!)
    document.addEventListener('visibilitychange', update)
    return () => {
      loader.disconnect(); viewer.disconnect()
      document.removeEventListener('visibilitychange', update)
    }
  }, [])

  return (
    <div ref={ref} className="gate">
      {near ? <Suspense fallback={poster}>{children(active)}</Suspense> : poster}
    </div>
  )
}
