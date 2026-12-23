// src/components/GlassShatter.tsx
import { useEffect, useRef } from 'react'

export type Point = { x: number; y: number }
const rnd = (a: number, b: number) => a + Math.random() * (b - a)

export default function GlassShatter({ origins, onDone }: { origins: Point[]; onDone: () => void }) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current!, g = canvas.getContext('2d')!
    const dpr = Math.min(window.devicePixelRatio, 2)
    canvas.width = innerWidth * dpr
    canvas.height = innerHeight * dpr
    g.scale(dpr, dpr)
    const shards = origins.flatMap((o) => Array.from({ length: 28 }, () => {
      const a = rnd(0, Math.PI * 2), speed = rnd(350, 1200)
      return {
        x: o.x + rnd(-35, 35), y: o.y + rnd(-25, 25),
        vx: Math.cos(a) * speed, vy: Math.sin(a) * speed, turn: rnd(0, 6), spin: rnd(-10, 10),
        pts: [0, 2.1, 4.2].map((base) => ({ a: base + rnd(-0.6, 0.6), d: rnd(5, 20) })),
      }
    }))
    let frame = 0
    const start = performance.now()
    let last = start
    const tick = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.05)
      const life = Math.max(0, 1 - (now - start) / 900)
      last = now
      g.clearRect(0, 0, innerWidth, innerHeight)
      for (const s of shards) {
        s.x += s.vx * dt; s.y += s.vy * dt; s.vy += 500 * dt; s.turn += s.spin * dt
        g.save()
        g.translate(s.x, s.y); g.rotate(s.turn); g.globalAlpha = life
        g.beginPath()
        s.pts.forEach((p) => g.lineTo(Math.cos(p.a) * p.d, Math.sin(p.a) * p.d))
        g.closePath()
        g.fillStyle = 'rgba(230,238,242,.25)'; g.strokeStyle = '#e6eef2'
        g.fill(); g.stroke()
        g.restore()
      }
      if (life > 0) frame = requestAnimationFrame(tick)
      else onDone()
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [])

  return <canvas ref={ref} className="shatter" aria-hidden="true" />
}
