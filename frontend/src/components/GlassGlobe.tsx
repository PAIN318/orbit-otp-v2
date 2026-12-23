// src/components/GlassGlobe.tsx
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { Html, OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import type { Country } from '../lib/api'

const toVec = (lat: number, lon: number, r: number) => {
  const a = THREE.MathUtils.degToRad(lat), o = THREE.MathUtils.degToRad(lon)
  return new THREE.Vector3(r * Math.cos(a) * Math.sin(o), r * Math.sin(a), r * Math.cos(a) * Math.cos(o))
}

const rim = {
  vertexShader: `varying vec3 n; varying vec3 v;
    void main(){ vec4 p = modelViewMatrix * vec4(position,1.);
    n = normalize(normalMatrix * normal); v = normalize(-p.xyz); gl_Position = projectionMatrix * p; }`,
  fragmentShader: `varying vec3 n; varying vec3 v;
    void main(){ float f = pow(1. - abs(dot(n,v)), 3.); gl_FragColor = vec4(.62,.85,.95,f); }`,
}

function Pins({ countries }: { countries: Country[] }) {
  const ref = useRef<THREE.InstancedMesh>(null)
  useLayoutEffect(() => {
    const m = new THREE.Matrix4()
    countries.forEach((c, i) => ref.current!.setMatrixAt(i, m.setPosition(toVec(c.lat, c.lng, 1.012))))
    ref.current!.instanceMatrix.needsUpdate = true
  }, [countries])
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, countries.length]}>
      <sphereGeometry args={[0.012, 8, 8]} />
      <meshBasicMaterial color="#ff7a1a" />
    </instancedMesh>
  )
}

// A tap picks the closest country within 9 degrees, so tiny pins are easy to hit.
function nearest(countries: Country[], point: THREE.Vector3) {
  const dir = point.clone().normalize()
  let best: Country | null = null
  let score = Math.cos(THREE.MathUtils.degToRad(9))
  for (const c of countries) {
    const d = dir.dot(toVec(c.lat, c.lng, 1))
    if (d > score) { score = d; best = c }
  }
  return best
}

function Rig({ target, onArrive }: { target: Country | null; onArrive: () => void }) {
  const arrived = useRef(false)
  useEffect(() => { arrived.current = false }, [target])
  useFrame(({ camera, size }, delta) => {
    const tall = size.width < size.height
    const goal = target ? (tall ? 2.8 : 2.2) : tall ? 4.8 : 3.6
    const dist = THREE.MathUtils.damp(camera.position.length(), goal, 4, delta)
    const dir = camera.position.clone().normalize()
    const aim = target && toVec(target.lat, target.lng, 1)
    if (aim) dir.lerp(aim, 1 - Math.exp(-4 * delta)).normalize()
    camera.position.copy(dir.multiplyScalar(dist))
    camera.lookAt(0, 0, 0)
    if (aim && !arrived.current && camera.position.angleTo(aim) < 0.03 && Math.abs(dist - goal) < 0.05) {
      arrived.current = true
      onArrive()
    }
  })
  return null
}

type Props = {
  countries: Country[]; target: Country | null; active: boolean
  onPick: (c: Country) => void; onArrive: () => void
}

export default function GlassGlobe({ countries, target, active, onPick, onArrive }: Props) {
  const [hover, setHover] = useState<Country | null>(null)
  const focus = target ?? hover
  return (
    <Canvas frameloop={active ? 'always' : 'never'} dpr={[1, 1.5]} camera={{ position: [3, 1.2, 1], fov: 45 }}>
      <color attach="background" args={['#101b22']} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[3, 3, 4]} intensity={2.5} />
      <pointLight position={[-2, -1, 2]} color="#ff9d42" intensity={8} />
      <mesh>
        <sphereGeometry args={[0.96, 24, 16]} />
        <meshBasicMaterial color="#44616f" wireframe />
      </mesh>
      <mesh
        onClick={(e) => { const c = e.delta < 6 && nearest(countries, e.point); if (c) onPick(c) }}
        onPointerMove={(e) => setHover(nearest(countries, e.point))}
        onPointerOut={() => setHover(null)}>
        <sphereGeometry args={[1, 48, 48]} />
        <meshPhysicalMaterial color="#cfe6ee" transmission={1} thickness={0.5} roughness={0.06} ior={1.45} />
      </mesh>
      <mesh scale={1.015}>
        <sphereGeometry args={[1, 48, 48]} />
        <shaderMaterial args={[rim]} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      {[[1.35, 0, 0], [1.8, 0.4, 0]].map((r, i) => (
        <mesh key={i} rotation={r as [number, number, number]}>
          <torusGeometry args={[1.25 + i * 0.12, 0.002, 6, 128]} />
          <meshBasicMaterial color="#8fa3ad" />
        </mesh>
      ))}
      {countries.length > 0 && <Pins key={countries.length} countries={countries} />}
      {focus && (
        <group position={toVec(focus.lat, focus.lng, 1.015)}>
          <mesh><sphereGeometry args={[0.028, 12, 12]} /><meshBasicMaterial color="#ff9d42" /></mesh>
          {!target && <Html center zIndexRange={[5, 0]}><span className="pin">{focus.name}</span></Html>}
        </group>
      )}
      <OrbitControls enabled={!target} autoRotate={!target} autoRotateSpeed={0.6} enablePan={false} enableZoom={false} />
      <Rig target={target} onArrive={onArrive} />
    </Canvas>
  )
}
