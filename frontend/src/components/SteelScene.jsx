import { useMemo, useRef } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { Grid, Html, OrbitControls } from '@react-three/drei'
import * as THREE from 'three'

const WIDTH = 7
const DEPTH = 2.7

function makeSteelTexture() {
  const size = 512
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const ctx = canvas.getContext('2d')
  const gradient = ctx.createLinearGradient(0, 0, size, size)
  gradient.addColorStop(0, '#6b757b')
  gradient.addColorStop(0.45, '#9aa5aa')
  gradient.addColorStop(1, '#5d666c')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, size, size)
  for (let i = 0; i < 1400; i += 1) {
    const y = Math.random() * size
    const alpha = 0.025 + Math.random() * 0.05
    ctx.strokeStyle = Math.random() > 0.5 ? `rgba(255,255,255,${alpha})` : `rgba(20,25,28,${alpha})`
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.bezierCurveTo(size * 0.3, y + Math.random() * 4, size * 0.7, y - Math.random() * 4, size, y)
    ctx.stroke()
  }
  for (let i = 0; i < 24; i += 1) {
    const x = Math.random() * size
    ctx.strokeStyle = 'rgba(255,255,255,0.035)'
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, size); ctx.stroke()
  }
  const texture = new THREE.CanvasTexture(canvas)
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(3, 1.1)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

function DefectMarker({ box, index }) {
  const group = useRef()
  const cx = (box.x + box.width / 2 - 0.5) * WIDTH
  const cz = (box.y + box.height / 2 - 0.5) * DEPTH
  const sx = Math.max(0.18, box.width * WIDTH)
  const sz = Math.max(0.18, box.height * DEPTH)
  const high = box.confidence >= 0.66
  const mid = box.confidence >= 0.4
  const color = high ? '#ff5533' : mid ? '#ffb020' : '#55e0b0'

  useFrame(({ clock }) => {
    if (!group.current) return
    const t = clock.getElapsedTime()
    group.current.position.y = 0.09 + Math.sin(t * 1.8 + index) * 0.012
    group.current.children.forEach((child) => {
      if (child.material) child.material.opacity = 0.62 + Math.sin(t * 2.6 + index) * 0.18
    })
  })

  return (
    <group ref={group} position={[cx, 0.09, cz]}>
      <mesh position={[0, 0, 0]}>
        <boxGeometry args={[sx, 0.012, sz]} />
        <meshBasicMaterial color={color} transparent opacity={0.7} depthWrite={false} />
      </mesh>
      <lineSegments>
        <edgesGeometry args={[new THREE.BoxGeometry(sx, 0.02, sz)]} />
        <lineBasicMaterial color={color} transparent opacity={0.95} />
      </lineSegments>
      <Html center distanceFactor={7} position={[0, 0.22, 0]}>
        <div className="marker-label" style={{ '--marker': color }}>
          <span>{String(index + 1).padStart(2, '0')}</span>
          <b>{box.class.replace(/_/g, ' ')}</b>
          <i>{(box.confidence * 100).toFixed(0)}%</i>
        </div>
      </Html>
    </group>
  )
}

function ScanBeam({ active }) {
  const beam = useRef()
  useFrame(({ clock }) => {
    if (!beam.current) return
    const t = clock.getElapsedTime()
    beam.current.position.x = Math.sin(t * 1.25) * 3.2
    beam.current.material.opacity = active ? 0.34 : 0.08
  })
  return (
    <mesh ref={beam} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.19, 0]}>
      <planeGeometry args={[0.02, DEPTH]} />
      <meshBasicMaterial color={active ? '#6de3ff' : '#31505a'} transparent opacity={0.2} depthWrite={false} />
    </mesh>
  )
}

function Strip({ detections, scanning }) {
  const texture = useMemo(makeSteelTexture, [])
  const group = useRef()
  useFrame(({ clock }) => {
    if (!group.current) return
    const t = clock.getElapsedTime()
    group.current.rotation.z = Math.sin(t * 0.15) * 0.006
    group.current.rotation.x = -0.045 + Math.sin(t * 0.22) * 0.004
  })
  return (
    <group ref={group} rotation={[-0.045, 0, 0]}>
      <mesh receiveShadow castShadow>
        <boxGeometry args={[WIDTH, 0.09, DEPTH]} />
        <meshStandardMaterial map={texture} metalness={0.82} roughness={0.32} color="#aab3b7" />
      </mesh>
      <mesh position={[0, 0.048, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[WIDTH, DEPTH]} />
        <meshStandardMaterial map={texture} metalness={0.9} roughness={0.26} transparent opacity={0.75} />
      </mesh>
      {detections.map((box, index) => <DefectMarker key={`${box.class}-${index}`} box={box} index={index} />)}
      <ScanBeam active={scanning} />
    </group>
  )
}

function Floor() {
  return (
    <>
      <Grid position={[0, -0.09, 0]} args={[18, 18]} cellSize={0.5} cellThickness={0.45} cellColor="#273137" sectionSize={2} sectionThickness={0.9} sectionColor="#35464f" fadeDistance={14} fadeStrength={2.5} infiniteGrid />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.1, 0]}>
        <planeGeometry args={[30, 30]} />
        <meshStandardMaterial color="#070a0c" roughness={1} metalness={0} />
      </mesh>
    </>
  )
}

function Rig() {
  useFrame(({ camera, clock }) => {
    const t = clock.getElapsedTime()
    camera.position.x = Math.sin(t * 0.08) * 0.22
    camera.lookAt(0, 0, 0)
  })
  return null
}

export default function SteelScene({ detections = [], scanning = false }) {
  return (
    <Canvas dpr={[1, 1.75]} shadows camera={{ position: [0, 4.4, 6.2], fov: 36 }}>
      <color attach="background" args={['#080b0d']} />
      <fog attach="fog" args={['#080b0d', 9, 18]} />
      <ambientLight intensity={0.55} />
      <directionalLight position={[4, 7, 3]} intensity={2.2} color="#dfefff" castShadow shadow-mapSize={[1024, 1024]} />
      <directionalLight position={[-5, 3, -3]} intensity={1.5} color="#ff9d66" />
      <pointLight position={[0, 1.2, 0]} intensity={2.2} color="#66d9ff" />
      <Strip detections={detections} scanning={scanning} />
      <Floor />
      <Rig />
      <OrbitControls enablePan={false} minDistance={4.4} maxDistance={9} minPolarAngle={0.55} maxPolarAngle={1.35} autoRotate autoRotateSpeed={0.28} />
    </Canvas>
  )
}
