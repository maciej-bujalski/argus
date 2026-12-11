import { Canvas, useFrame } from '@react-three/fiber'
import { Edges, Grid, Html, Line, OrbitControls } from '@react-three/drei'
import { Bloom, EffectComposer } from '@react-three/postprocessing'
import { memo, useMemo, useRef, useState, type RefObject } from 'react'
import * as THREE from 'three'
import { Panel } from '../hud/elementy'
import { liczba, odmiana } from '../format'
import { kolorObszaru } from '../uklad'
import type { StanGrafu } from '../siec/dane'
import type { GrafDane, Zadanie, Zrodlo } from '../typy'
import { celeDronow, ukladMiasta, WIEZA, type Budynek, type Miasto as UkladMiasta } from './uklad'

const SZKARLAT = '#ff2944'

const BudynekMesh = memo(function BudynekMesh({ b, zrodlo, wybrany, najechany, onNajedz, onWybierz }: {
  b: Budynek; zrodlo: boolean; wybrany: boolean; najechany: boolean
  onNajedz(id: string | null): void; onWybierz(id: string): void
}) {
  const kolor = zrodlo ? SZKARLAT : kolorObszaru(b.obszar)
  const jasnosc = wybrany || najechany ? 0.9 : zrodlo ? 0.7 : 0.22
  return (
    <mesh
      position={[b.x, b.wys / 2, b.z]}
      onPointerOver={(e) => { e.stopPropagation(); onNajedz(b.id) }}
      onPointerOut={() => onNajedz(null)}
      onClick={(e) => { e.stopPropagation(); onWybierz(b.id) }}
    >
      <boxGeometry args={[b.szer, b.wys, b.szer]} />
      <meshStandardMaterial color="#06121c" emissive={kolor} emissiveIntensity={jasnosc} transparent opacity={0.88} />
      <Edges color={kolor} threshold={15} />
    </mesh>
  )
})

// drei typuje portal jako RefObject<HTMLElement>, choć sam sprawdza, czy ref jest już ustawiony
type Nakladka = RefObject<HTMLElement>

function Wieza({ nakladka }: { nakladka: Nakladka }) {
  const pierscien = useRef<THREE.Mesh>(null)
  useFrame((_, dt) => { if (pierscien.current) pierscien.current.rotation.z += dt * 0.6 })
  return (
    <group>
      <mesh position={[0, WIEZA.wys / 2, 0]}>
        <cylinderGeometry args={[0.9, 1.6, WIEZA.wys, 6]} />
        <meshStandardMaterial color="#06121c" emissive="#4fd6ff" emissiveIntensity={0.35} transparent opacity={0.85} />
        <Edges color="#4fd6ff" />
      </mesh>
      <mesh ref={pierscien} position={[0, WIEZA.wys + 1.2, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[1.6, 0.08, 8, 48]} />
        <meshBasicMaterial color={SZKARLAT} />
      </mesh>
      <Html portal={nakladka} position={[0, WIEZA.wys + 2.6, 0]} center className="miasto-etykieta wieza-et"><b>ARGUS</b></Html>
    </group>
  )
}

function Dron({ od, do: cel, aktywny }: { od: THREE.Vector3; do: THREE.Vector3; aktywny: boolean }) {
  const krzywa = useMemo(() => {
    const srodek = od.clone().lerp(cel, 0.5)
    srodek.y = Math.max(od.y, cel.y) + 6
    return new THREE.QuadraticBezierCurve3(od, srodek, cel)
  }, [od, cel])
  const punkty = useMemo(() => krzywa.getPoints(32), [krzywa])
  const dron = useRef<THREE.Mesh>(null)
  const t = useRef(0)
  useFrame((_, dt) => {
    if (!dron.current) return
    t.current = aktywny ? (t.current + dt * 0.45) % 1 : 1
    dron.current.position.copy(krzywa.getPoint(t.current))
    dron.current.rotation.y += dt * 3
  })
  return (
    <group>
      <Line points={punkty} color={aktywny ? SZKARLAT : '#4fd6ff'} lineWidth={aktywny ? 1.6 : 1} transparent opacity={aktywny ? 0.9 : 0.35} dashed={!aktywny} dashSize={0.4} gapSize={0.3} />
      <mesh ref={dron}>
        <octahedronGeometry args={[0.35]} />
        <meshBasicMaterial color={aktywny ? SZKARLAT : '#b4f0ff'} />
      </mesh>
    </group>
  )
}

function Scena({ miasto, zrodla, zadanie, wybrany, onWybierz, nakladka }: {
  nakladka: Nakladka; miasto: UkladMiasta; zrodla: Set<string>; zadanie: Zadanie | null; wybrany: string | null; onWybierz(id: string | null): void
}) {
  const [najechany, setNajechany] = useState<string | null>(null)
  const zasieg = useMemo(() => Math.max(12, ...miasto.dzielnice.map((d) => Math.max(Math.abs(d.x) + d.szer / 2, Math.abs(d.z) + d.gl / 2))), [miasto])
  const antena = useMemo(() => new THREE.Vector3(0, 9, -(zasieg + 4)), [zasieg])
  const wierzcholek = useMemo(() => new THREE.Vector3(0, WIEZA.wys, 0), [])
  const poId = useMemo(() => new Map(miasto.budynki.map((b) => [b.id, b])), [miasto])
  const drony = celeDronow(zadanie).flatMap((c, i) => {
    if (c.cel === 'internet') return [{ klucz: `${c.nr}-${i}`, cel: antena, aktywny: c.aktywny }]
    const b = poId.get(c.cel)
    return b ? [{ klucz: `${c.nr}-${i}`, cel: new THREE.Vector3(b.x, b.wys, b.z), aktywny: c.aktywny }] : []
  })
  const opisany = najechany ? poId.get(najechany) : null
  return (
    <>
      <color attach="background" args={['#010307']} />
      <fog attach="fog" args={['#010307', zasieg * 1.6, zasieg * 4]} />
      <ambientLight intensity={0.4} />
      <OrbitControls makeDefault autoRotate={!najechany && !wybrany} autoRotateSpeed={0.35} maxPolarAngle={Math.PI / 2.15}
        minDistance={10} maxDistance={zasieg * 4} enablePan={false} />
      <Grid position={[0, -0.01, 0]} args={[200, 200]} cellSize={1} cellThickness={0.5} cellColor="#0c3446"
        sectionSize={5} sectionThickness={0.9} sectionColor="#1c6d8c" fadeDistance={zasieg * 3.5} fadeStrength={1.2} infiniteGrid />
      {miasto.dzielnice.map((d) => (
        <group key={d.obszar}>
          <mesh position={[d.x, 0.01, d.z]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[d.szer, d.gl]} />
            <meshBasicMaterial color={kolorObszaru(d.obszar)} transparent opacity={0.07} />
          </mesh>
          <Html portal={nakladka} position={[d.x, 0.2, d.z + d.gl / 2 + 1.2]} center className="miasto-etykieta">
            <b>{d.obszar}</b><small>{liczba(d.budynki)} {odmiana(d.budynki, ['dokument', 'dokumenty', 'dokumentów'])}</small>
          </Html>
        </group>
      ))}
      <Wieza nakladka={nakladka} />
      <group>
        <mesh position={[antena.x, antena.y / 2, antena.z]}>
          <cylinderGeometry args={[0.12, 0.3, antena.y, 6]} />
          <meshBasicMaterial color="#ffb347" />
        </mesh>
        <Html portal={nakladka} position={[antena.x, antena.y + 1.4, antena.z]} center className="miasto-etykieta"><b>internet</b></Html>
      </group>
      {miasto.budynki.map((b) => (
        <BudynekMesh key={b.id} b={b} zrodlo={zrodla.has(b.id)} wybrany={wybrany === b.id} najechany={najechany === b.id}
          onNajedz={setNajechany} onWybierz={onWybierz} />
      ))}
      {drony.map((d) => <Dron key={d.klucz} od={wierzcholek} do={d.cel} aktywny={d.aktywny} />)}
      {opisany && (
        <Html portal={nakladka} position={[opisany.x, opisany.wys + 0.8, opisany.z]} center className="miasto-etykieta budynek-et">
          <b>{opisany.nazwa}</b><small>{opisany.folder || opisany.obszar} · {liczba(opisany.fragmenty)} fragm.</small>
        </Html>
      )}
      <EffectComposer multisampling={0}>
        <Bloom intensity={0.9} luminanceThreshold={0.2} luminanceSmoothing={0.3} mipmapBlur radius={0.6} />
      </EffectComposer>
    </>
  )
}

type Props = {
  dane: GrafDane | null
  stanGrafu: StanGrafu
  zrodla: Zrodlo[]
  zadanie: Zadanie | null
  wybrany: string | null
  onWybierz(id: string | null): void
}

export default function Miasto({ dane, stanGrafu, zrodla, zadanie, wybrany, onWybierz }: Props) {
  const miasto = useMemo(() => (dane ? ukladMiasta(dane) : null), [dane])
  const zrodlaId = useMemo(() => new Set(zrodla.map((z) => `d:${z.sciezka}`)), [zrodla])
  // Etykiety drei <Html> montujemy w tym divie: domyślny cel (rodzic płótna) bywa jeszcze pusty przy pierwszym
  // renderze sceny i wtedy pierwsza etykieta nigdy nie trafia na stronę
  const nakladka = useRef<HTMLDivElement>(null)
  const portal = nakladka as Nakladka
  if (!miasto) {
    return (
      <div className="miasto">
        <p className="siec-komunikat">{stanGrafu === 'offline' ? 'Rdzeń offline: miasto pojawi się po połączeniu' : stanGrafu === 'blad' ? 'Nie udało się wczytać świata' : 'Buduję miasto…'}</p>
      </div>
    )
  }
  if (miasto.budynki.length === 0) {
    return <div className="miasto"><p className="siec-komunikat">Miasto jest puste: dodaj foldery w ustawieniach</p></div>
  }
  return (
    <div className="miasto" ref={nakladka}>
      <Canvas dpr={[1, 2]} camera={{ position: [30, 26, 30], fov: 40 }} onPointerMissed={() => onWybierz(null)}
        gl={{ antialias: true, powerPreference: 'high-performance' }}>
        <Scena nakladka={portal} miasto={miasto} zrodla={zrodlaId} zadanie={zadanie} wybrany={wybrany} onWybierz={onWybierz} />
      </Canvas>
      <p className="siec-pomoc">Przeciągnij, by obrócić · kółko przybliża · kliknij budynek, by zobaczyć dokument · czerwone: źródła ostatniej odpowiedzi</p>
    </div>
  )
}

export function OpisMiasta({ dane, wybrany, onPodglad }: { dane: GrafDane | null; wybrany: string | null; onPodglad(id: string): void }) {
  const miasto = useMemo(() => (dane ? ukladMiasta(dane) : null), [dane])
  const b = miasto?.budynki.find((x) => x.id === wybrany) ?? null
  return (
    <Panel kod="B·02" tytul={b ? 'Budynek' : 'Miasto wiedzy'} status={b ? b.obszar : miasto ? `${liczba(miasto.budynki.length)} bud.` : '—'} className="opis-miasta">
      {b ? (
        <div className="siec-wstep">
          <h3>{b.nazwa}</h3>
          <p>{b.folder || 'katalog główny'} · {liczba(b.fragmenty)} {odmiana(b.fragmenty, ['fragment', 'fragmenty', 'fragmentów'])}</p>
          <ul className="siec-przyklady"><li><button type="button" onClick={() => onPodglad(b.id)}>Pokaż dokument</button></li></ul>
        </div>
      ) : (
        <div className="siec-wstep">
          <p>Twój świat jako miasto: dzielnica to obszar, budynek to dokument, a wysokość rośnie z liczbą fragmentów.</p>
          <p>W środku stoi ARGUS. Gdy agent czyta dokument albo sięga do internetu, leci tam dron; czerwone budynki to źródła ostatniej odpowiedzi.</p>
          {miasto && (
            <ul className="miasto-legenda">
              {miasto.dzielnice.map((d) => (
                <li key={d.obszar} style={{ ['--k' as string]: kolorObszaru(d.obszar) }}><i />{d.obszar}<em>{liczba(d.budynki)}</em></li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Panel>
  )
}
