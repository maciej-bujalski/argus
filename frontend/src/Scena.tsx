import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Grid, Html, Line } from '@react-three/drei'
import { Bloom, ChromaticAberration, EffectComposer, Noise, Scanline, Vignette } from '@react-three/postprocessing'
import { BlendFunction } from 'postprocessing'
import { memo, useLayoutEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import type { Stan, Wezel } from './typy'
import { kolorObszaru, pozycjaWezla } from './uklad'

const CYJAN = new THREE.Color('#4fd6ff')
const SZKARLAT = new THREE.Color('#ff2944')

// Kolor "przesterowany" ponad 1, żeby bloom złapał poświatę
const jasny = (hex: string, moc: number) => new THREE.Color(hex).multiplyScalar(moc)

function tempo(stan: Stan) {
  return stan === 'mysle' ? 3.2 : stan === 'mowie' ? 1.6 : 1
}

/* ---------------- hologramowa kula (fresnel + linie skanowania) ---------------- */
const fresnelVert = /* glsl */ `
  varying vec3 vN; varying vec3 vV; varying vec3 vP;
  void main(){
    vec4 mv = modelViewMatrix * vec4(position,1.0);
    vN = normalize(normalMatrix * normal);
    vV = normalize(-mv.xyz);
    vP = position;
    gl_Position = projectionMatrix * mv;
  }`
const fresnelFrag = /* glsl */ `
  uniform vec3 uKolor; uniform float uCzas; uniform float uMoc;
  varying vec3 vN; varying vec3 vV; varying vec3 vP;
  void main(){
    float f = pow(1.0 - max(dot(vN, vV), 0.0), 2.6);
    float skan = 0.5 + 0.5 * sin(vP.y * 38.0 - uCzas * 3.0);
    float siatka = smoothstep(0.96, 1.0, abs(sin(vP.y * 14.0))) * 0.35;
    vec3 c = uKolor * (f * uMoc + 0.03 + siatka * f) * (0.8 + 0.2 * skan);
    gl_FragColor = vec4(c, clamp(f + 0.05, 0.0, 1.0));
  }`

function HoloKula({ stan }: { stan: Stan }) {
  const mat = useRef<THREE.ShaderMaterial>(null)
  const uniforms = useMemo(() => ({ uKolor: { value: CYJAN.clone().multiplyScalar(2.2) }, uCzas: { value: 0 }, uMoc: { value: 1.6 } }), [])
  useFrame((s) => {
    if (!mat.current) return
    mat.current.uniforms.uCzas.value = s.clock.elapsedTime
    const cel = stan === 'mysle' ? 2.6 : stan === 'mowie' ? 2.0 + Math.sin(s.clock.elapsedTime * 14) * 0.5 : 1.6
    mat.current.uniforms.uMoc.value = THREE.MathUtils.lerp(mat.current.uniforms.uMoc.value, cel, 0.08)
  })
  return (
    <group>
      <mesh>
        <sphereGeometry args={[1.0, 64, 64]} />
        <meshBasicMaterial color="#02070c" />
      </mesh>
      <mesh scale={1.02}>
        <sphereGeometry args={[1.0, 96, 96]} />
        <shaderMaterial ref={mat} uniforms={uniforms} vertexShader={fresnelVert} fragmentShader={fresnelFrag}
          transparent blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
    </group>
  )
}

/* ---------------- oko rdzenia: trójkąt w środku rdzenia ---------------- */
function Oko({ stan }: { stan: Stan }) {
  const grupa = useRef<THREE.Group>(null)
  const zew = useMemo(() => {
    const s = new THREE.Shape()
    s.moveTo(-0.62, 0.36); s.lineTo(0.62, 0.36); s.lineTo(0, -0.7); s.closePath()
    const otw = new THREE.Path()
    otw.moveTo(-0.5, 0.29); otw.lineTo(0.5, 0.29); otw.lineTo(0, -0.58); otw.closePath()
    s.holes.push(otw)
    return new THREE.ShapeGeometry(s)
  }, [])
  const wew = useMemo(() => {
    const s = new THREE.Shape()
    s.moveTo(-0.3, 0.17); s.lineTo(0.3, 0.17); s.lineTo(0, -0.34); s.closePath()
    return new THREE.ShapeGeometry(s)
  }, [])
  useFrame((s) => {
    if (!grupa.current) return
    const t = s.clock.elapsedTime
    const puls = stan === 'mowie' ? 1 + Math.abs(Math.sin(t * 12)) * 0.12 : 1 + Math.sin(t * 2.4) * 0.04
    grupa.current.scale.setScalar(puls)
  })
  return (
    <group ref={grupa} position={[0, 0.04, 1.06]}>
      <mesh geometry={zew}>
        <meshBasicMaterial color={jasny('#ff2944', stan === 'mysle' ? 7 : 4)} toneMapped={false} transparent opacity={0.95} />
      </mesh>
      <mesh geometry={wew} position={[0, 0, 0.01]}>
        <meshBasicMaterial color={jasny('#ff4d63', stan === 'mysle' ? 9 : 5)} toneMapped={false} />
      </mesh>
      <mesh position={[0, -0.02, 0.02]}>
        <circleGeometry args={[0.06, 24]} />
        <meshBasicMaterial color={jasny('#ffe0e4', 10)} toneMapped={false} />
      </mesh>
    </group>
  )
}

/* ---------------- pierścienie z łuków ---------------- */
type LukProps = {
  r: number; w: number; luki: [number, number][]; kolor: THREE.Color; moc: number
  predkosc: number; nachylenie?: [number, number, number]; przezr?: number; stan: Stan
}
function Pierscien({ r, w, luki, kolor, moc, predkosc, nachylenie = [0, 0, 0], przezr = 1, stan }: LukProps) {
  const obr = useRef<THREE.Group>(null)
  useFrame((_, d) => { if (obr.current) obr.current.rotation.z += d * predkosc * tempo(stan) })
  const c = useMemo(() => kolor.clone().multiplyScalar(moc), [kolor, moc])
  return (
    <group rotation={nachylenie}>
      <group ref={obr}>
        {luki.map(([start, dl], i) => (
          <mesh key={i}>
            <ringGeometry args={[r, r + w, 128, 1, start, dl]} />
            <meshBasicMaterial color={c} toneMapped={false} transparent opacity={przezr} side={THREE.DoubleSide} depthWrite={false} blending={THREE.AdditiveBlending} />
          </mesh>
        ))}
      </group>
    </group>
  )
}

function luki(n: number, wypelnienie: number, przesuniecie = 0): [number, number][] {
  const krok = (Math.PI * 2) / n
  return Array.from({ length: n }, (_, i) => [przesuniecie + i * krok, krok * wypelnienie] as [number, number])
}

/* ---------------- podziałka (tysiące kresek jak na tarczy) ---------------- */
function Podzialka({ r, n, stan }: { r: number; n: number; stan: Stan }) {
  const ref = useRef<THREE.InstancedMesh>(null)
  const obr = useRef<THREE.Group>(null)
  useLayoutEffect(() => {
    const m = new THREE.Object3D()
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2
      const dl = i % 10 === 0 ? 0.22 : i % 5 === 0 ? 0.13 : 0.07
      m.position.set(Math.cos(a) * (r + dl / 2), Math.sin(a) * (r + dl / 2), 0)
      m.rotation.set(0, 0, a)
      m.scale.set(dl, i % 10 === 0 ? 0.014 : 0.008, 1)
      m.updateMatrix()
      ref.current!.setMatrixAt(i, m.matrix)
    }
    ref.current!.instanceMatrix.needsUpdate = true
  }, [n, r])
  useFrame((_, d) => { if (obr.current) obr.current.rotation.z -= d * 0.03 * tempo(stan) })
  return (
    <group ref={obr}>
      <instancedMesh ref={ref} args={[undefined, undefined, n]}>
        <planeGeometry args={[1, 1]} />
        <meshBasicMaterial color={jasny('#8fe6ff', 1.6)} toneMapped={false} transparent opacity={0.7} />
      </instancedMesh>
    </group>
  )
}

/* ---------------- cząsteczki: chmura + pasmo pyłu ---------------- */
const czastkiVert = /* glsl */ `
  attribute float aLos;
  uniform float uCzas; uniform float uRozmiar; uniform float uTempo; uniform float uSkala;
  varying float vA; varying float vLos;
  void main(){
    vec3 p = position;
    float a = uCzas * 0.06 * uTempo * (0.4 + aLos);
    float c = cos(a), s = sin(a);
    p.xz = mat2(c, -s, s, c) * p.xz;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_PointSize = uRozmiar * uSkala * (0.35 + aLos) * (8.0 / -mv.z);
    gl_Position = projectionMatrix * mv;
    vA = 0.25 + 0.75 * abs(sin(uCzas * (0.4 + aLos * 1.8) + aLos * 60.0));
    vLos = aLos;
  }`
const czastkiFrag = /* glsl */ `
  uniform vec3 uKolor; uniform vec3 uAkcent; uniform float uUdzial;
  varying float vA; varying float vLos;
  void main(){
    float d = length(gl_PointCoord - 0.5);
    if (d > 0.5) discard;
    float a = smoothstep(0.5, 0.0, d) * vA;
    vec3 k = vLos < uUdzial ? uAkcent : uKolor;
    gl_FragColor = vec4(k * a * 1.8, a);
  }`

function Czastki({ stan, ile, generuj, rozmiar, udzialAkcentu = 0.04 }: {
  stan: Stan; ile: number; rozmiar: number; udzialAkcentu?: number
  generuj: (i: number) => [number, number, number]
}) {
  const mat = useRef<THREE.ShaderMaterial>(null)
  const { gl } = useThree()
  const geo = useMemo(() => {
    const p = new Float32Array(ile * 3)
    const l = new Float32Array(ile)
    for (let i = 0; i < ile; i++) {
      const [x, y, z] = generuj(i)
      p[i * 3] = x; p[i * 3 + 1] = y; p[i * 3 + 2] = z
      l[i] = Math.random()
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(p, 3))
    g.setAttribute('aLos', new THREE.BufferAttribute(l, 1))
    return g
  }, [ile, generuj])
  const uniforms = useMemo(() => ({
    uCzas: { value: 0 }, uRozmiar: { value: rozmiar }, uTempo: { value: 1 }, uSkala: { value: gl.getPixelRatio() },
    uKolor: { value: CYJAN.clone() }, uAkcent: { value: SZKARLAT.clone() }, uUdzial: { value: udzialAkcentu },
  }), [rozmiar, gl, udzialAkcentu])
  useFrame((s) => {
    if (!mat.current) return
    const u = mat.current.uniforms
    u.uCzas.value = s.clock.elapsedTime
    u.uTempo.value = THREE.MathUtils.lerp(u.uTempo.value, tempo(stan), 0.05)
    u.uUdzial.value = THREE.MathUtils.lerp(u.uUdzial.value, stan === 'mysle' ? 0.35 : udzialAkcentu, 0.04)
  })
  return (
    <points geometry={geo}>
      <shaderMaterial ref={mat} uniforms={uniforms} vertexShader={czastkiVert} fragmentShader={czastkiFrag}
        transparent depthWrite={false} blending={THREE.AdditiveBlending} />
    </points>
  )
}

const chmura = (): [number, number, number] => {
  const r = 2.6 + Math.pow(Math.random(), 1.6) * 6
  const u = Math.random() * 2 - 1
  const a = Math.random() * Math.PI * 2
  const s = Math.sqrt(1 - u * u)
  return [Math.cos(a) * s * r, u * r * 0.6, Math.sin(a) * s * r]
}
const pasmo = (): [number, number, number] => {
  const r = 1.9 + Math.random() * 1.5 + (Math.random() < 0.2 ? Math.random() * 1.2 : 0)
  const a = Math.random() * Math.PI * 2
  return [Math.cos(a) * r, (Math.random() - 0.5) * 0.12 * r, Math.sin(a) * r]
}

/* ---------------- Twój świat: węzły połączone z rdzeniem ---------------- */
function Siec({ wezly, aktywny }: { wezly: Wezel[]; aktywny: string | null }) {
  const obr = useRef<THREE.Group>(null)
  const pakiet = useRef<THREE.Mesh>(null)
  const linie = useRef<Record<string, { material: { dashOffset: number } } | null>>({})
  // Etykiety (drei Html) dopinają się do elementu, do którego R3F podłącza zdarzenia. Gdy ten element zmienia się
  // po zamontowaniu, Html zrywa i tworzy swój root w trakcie renderu (błąd React 19), więc czekamy, aż będzie stały.
  const polaczone = useThree((st) => st.events.connected)
  const poz = useMemo(
    () => Object.fromEntries(wezly.map((w, i) => [w.id, new THREE.Vector3(...pozycjaWezla(i, wezly.length))])),
    [wezly],
  )
  useFrame((s, d) => {
    if (obr.current) obr.current.rotation.y = Math.sin(s.clock.elapsedTime * 0.08) * 0.12
    for (const id in linie.current) {
      const l = linie.current[id]
      if (l) l.material.dashOffset -= d * (id === aktywny ? 1.6 : 0.25)
    }
    if (pakiet.current) {
      const cel = aktywny ? poz[aktywny] : undefined
      pakiet.current.visible = !!cel
      if (!cel) return
      const t = (s.clock.elapsedTime * 0.7) % 1
      pakiet.current.position.copy(cel).multiplyScalar(t)
      pakiet.current.scale.setScalar(0.6 + Math.sin(t * Math.PI) * 0.8)
    }
  })
  return (
    <group ref={obr} rotation={[0.08, 0, 0]}>
      {wezly.map((w) => {
        const p = poz[w.id]
        const akt = w.id === aktywny
        const kol = akt ? '#ff2944' : kolorObszaru(w.obszar)
        return (
          <group key={w.id}>
            <Line ref={(r) => { linie.current[w.id] = r as never }} points={[[0, 0, 0], p.toArray()]}
              color={jasny(kol, akt ? 3.5 : 1.2)} lineWidth={akt ? 1.6 : 0.7} dashed dashSize={0.12} gapSize={akt ? 0.06 : 0.14}
              transparent opacity={akt ? 1 : 0.45} toneMapped={false} />
            <mesh position={p}>
              <sphereGeometry args={[akt ? 0.09 : 0.06, 16, 16]} />
              <meshBasicMaterial color={jasny(kol, akt ? 6 : 3)} toneMapped={false} />
            </mesh>
            <mesh position={p} rotation={[Math.PI / 2, 0, 0]}>
              <ringGeometry args={[0.16, 0.18, 48]} />
              <meshBasicMaterial color={jasny(kol, 2)} toneMapped={false} transparent opacity={0.8} side={THREE.DoubleSide} />
            </mesh>
            {polaczone && <Html position={p} center zIndexRange={[5, 0]}>
              <div className={`etykieta ${akt ? 'aktywna' : ''} ${p.x > 1.9 ? 'lewo' : ''}`} style={{ ['--k' as string]: kol }}>
                <span className="et-kropka" />
                <div>
                  <b>{w.nazwa}</b>
                  {/* oba podpisy w jednej komórce siatki: szerokość etykiety nie skacze, gdy węzeł staje się aktywny */}
                  <small className="et-podpis"><span className={akt ? 'ukryty' : ''}>{w.opis}</span><span className={akt ? '' : 'ukryty'}>analiza…</span></small>
                </div>
              </div>
            </Html>}
          </group>
        )
      })}
      <mesh ref={pakiet}>
        <sphereGeometry args={[0.04, 12, 12]} />
        <meshBasicMaterial color={jasny('#ffd1d8', 10)} toneMapped={false} />
      </mesh>
    </group>
  )
}

/* ---------------- kamera: delikatna paralaksa za myszą ---------------- */
function Kamera() {
  const cel = useMemo(() => new THREE.Vector3(), [])
  useFrame((s) => {
    const t = s.clock.elapsedTime
    cel.set(s.pointer.x * 1.1 + Math.sin(t * 0.1) * 0.3, 1.6 + s.pointer.y * 0.5, 13)
    s.camera.position.lerp(cel, 0.03)
    s.camera.lookAt(0, -0.1, 0)
  })
  return null
}

/* ---------------- cały rdzeń ---------------- */
function Rdzen({ stan }: { stan: Stan }) {
  const przechyl = useRef<THREE.Group>(null)
  useFrame((s) => {
    if (przechyl.current) przechyl.current.rotation.y = Math.sin(s.clock.elapsedTime * 0.25) * 0.12
  })
  const czerwonyStan = stan === 'mysle'
  return (
    <group ref={przechyl}>
      <HoloKula stan={stan} />
      <Oko stan={stan} />
      {/* klatka: wielościan klatki */}
      <mesh rotation={[0.4, 0.2, 0]}>
        <icosahedronGeometry args={[1.32, 1]} />
        <meshBasicMaterial color={jasny('#7fdcff', 0.6)} wireframe transparent opacity={0.18} toneMapped={false} />
      </mesh>
      <Pierscien stan={stan} r={1.55} w={0.05} luki={luki(3, 0.78, 0.3)} kolor={CYJAN} moc={3} predkosc={-0.5} />
      <Pierscien stan={stan} r={1.72} w={0.012} luki={luki(1, 1)} kolor={CYJAN} moc={1.4} predkosc={0} przezr={0.5} />
      <Pierscien stan={stan} r={1.82} w={0.11} luki={luki(12, 0.62)} kolor={CYJAN} moc={1.5} predkosc={0.22} przezr={0.55} />
      <Pierscien stan={stan} r={2.02} w={0.03} luki={[[0.2, 1.4], [2.1, 0.5], [3.4, 1.9]]} kolor={czerwonyStan ? SZKARLAT : CYJAN} moc={3.2} predkosc={0.6} />
      <Pierscien stan={stan} r={2.12} w={0.06} luki={[[4.2, 0.35], [1.0, 0.12]]} kolor={SZKARLAT} moc={4.5} predkosc={-0.9} />
      <Podzialka stan={stan} r={2.26} n={240} />
      <Pierscien stan={stan} r={2.62} w={0.018} luki={luki(48, 0.5)} kolor={CYJAN} moc={1.6} predkosc={-0.08} przezr={0.7} />
      <Pierscien stan={stan} r={2.82} w={0.04} luki={[[0, 2.2], [2.5, 0.4], [3.2, 2.6]]} kolor={CYJAN} moc={2.2} predkosc={0.12} przezr={0.8} />
      {/* pierścienie skośne: głębia */}
      <Pierscien stan={stan} r={2.35} w={0.015} luki={luki(1, 1)} kolor={CYJAN} moc={1.4} predkosc={0.3} nachylenie={[1.25, 0.2, 0]} przezr={0.45} />
      <Pierscien stan={stan} r={2.5} w={0.03} luki={luki(4, 0.4)} kolor={SZKARLAT} moc={2.6} predkosc={-0.4} nachylenie={[1.1, -0.5, 0.3]} przezr={0.7} />
    </group>
  )
}

// memo: App odświeża się co kilkanaście ms (maszyna do pisania, FPS), a scena ma się renderować tylko przy zmianie danych
function Scena({ stan, wezly, fokus }: { stan: Stan; wezly: Wezel[]; fokus: string | null }) {
  return (
    <Canvas dpr={[1, 2]} camera={{ position: [0, 1.2, 10.5], fov: 38 }} gl={{ antialias: false, powerPreference: 'high-performance' }}>
      <color attach="background" args={['#010307']} />
      <fog attach="fog" args={['#010307', 9, 24]} />
      <Kamera />
      <group position={[0, 0.45, 0]}>
        <group scale={0.62}>
          <Rdzen stan={stan} />
        </group>
        <Siec wezly={wezly} aktywny={fokus} />
      </group>
      <Czastki stan={stan} ile={9000} generuj={chmura} rozmiar={2.2} />
      <Czastki stan={stan} ile={7000} generuj={pasmo} rozmiar={1.6} udzialAkcentu={0.08} />
      <Grid position={[0, -3.1, 0]} args={[60, 60]} cellSize={0.6} cellThickness={0.6} cellColor="#0c3446"
        sectionSize={3} sectionThickness={1} sectionColor="#1c6d8c" fadeDistance={26} fadeStrength={1.4} infiniteGrid />
      <EffectComposer multisampling={0}>
        <Bloom intensity={1.25} luminanceThreshold={0.18} luminanceSmoothing={0.3} mipmapBlur radius={0.75} />
        <ChromaticAberration offset={new THREE.Vector2(0.0009, 0.0006)} radialModulation modulationOffset={0.35} />
        <Scanline density={1.4} opacity={0.045} blendFunction={BlendFunction.OVERLAY} />
        <Noise opacity={0.05} premultiply />
        <Vignette offset={0.25} darkness={0.85} />
      </EffectComposer>
    </Canvas>
  )
}

export default memo(Scena)
