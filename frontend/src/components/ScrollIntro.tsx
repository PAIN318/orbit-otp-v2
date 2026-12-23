// src/components/ScrollIntro.tsx
import { useEffect, useRef } from 'react'

export default function ScrollIntro({ still }: { still: boolean }) {
  const root = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (still) return
    let dead = false
    let stop = () => {}
    Promise.all([import('gsap'), import('gsap/ScrollTrigger'), import('lenis')]).then(
      ([{ gsap }, { ScrollTrigger }, { default: Lenis }]) => {
        if (dead) return
        gsap.registerPlugin(ScrollTrigger)
        const lenis = new Lenis()
        lenis.on('scroll', ScrollTrigger.update)
        const tick = (t: number) => lenis.raf(t * 1000)
        gsap.ticker.add(tick)
        const ctx = gsap.context(() => {
          gsap.utils.toArray<HTMLElement>('.reveal').forEach((el) =>
            gsap.fromTo(el, { opacity: 0, y: 60, filter: 'blur(14px)' }, {
              opacity: 1, y: 0, filter: 'blur(0px)',
              scrollTrigger: { trigger: el, start: 'top 90%', end: 'top 50%', scrub: true },
            }))
        }, root)
        stop = () => { ctx.revert(); gsap.ticker.remove(tick); lenis.destroy() }
      })
    return () => { dead = true; stop() }
  }, [still])

  return (
    <div ref={root}>
      <header className="hero">
        <h1>Orbit OTP</h1>
        <p>A temporary number for your verification code.</p>
      </header>
      <div className="hero"><h2 className="reveal">Pick a place</h2><p className="reveal">Turn the globe and choose a country.</p></div>
      <div className="hero"><h2 className="reveal">Get your code</h2><p className="reveal">Cancel before it arrives and your money comes back.</p></div>
    </div>
  )
}
