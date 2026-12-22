"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import type { VisualParameters } from "@/lib/usr";

export type Bands = { bass: number; mid: number; treble: number; level: number };

/** Points distributed on the geometry chosen by the visual mapping. */
function layout(geometry: VisualParameters["geometry"], n: number): Float32Array {
  const pos = new Float32Array(n * 3);
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < n; i++) {
    let x = 0,
      y = 0,
      z = 0;
    const t = i / n;
    if (geometry === "sphere") {
      const yy = 1 - 2 * t;
      const r = Math.sqrt(1 - yy * yy);
      x = Math.cos(golden * i) * r * 2.2;
      y = yy * 2.2;
      z = Math.sin(golden * i) * r * 2.2;
    } else if (geometry === "torus") {
      const u = golden * i;
      const v = t * Math.PI * 2 * 24;
      x = (2 + 0.7 * Math.cos(v)) * Math.cos(u);
      y = 0.7 * Math.sin(v);
      z = (2 + 0.7 * Math.cos(v)) * Math.sin(u);
    } else if (geometry === "lattice") {
      const side = Math.ceil(Math.cbrt(n));
      x = ((i % side) / side - 0.5) * 4.4;
      y = ((Math.floor(i / side) % side) / side - 0.5) * 4.4;
      z = (Math.floor(i / (side * side)) / side - 0.5) * 4.4;
    } else {
      const a = t * Math.PI * 2 * 7;
      const r = 0.3 + t * 2.2;
      x = Math.cos(a) * r;
      y = (t - 0.5) * 3.2;
      z = Math.sin(a) * r;
    }
    pos.set([x, y, z], i * 3);
  }
  return pos;
}

function Particles({ params, bands, still }: { params: VisualParameters; bands: React.RefObject<Bands>; still: boolean }) {
  const n = params.particle_count;
  const base = useMemo(() => layout(params.geometry, n), [params.geometry, n]);
  // Copy handed to the GPU buffer; useFrame animates it through the attribute, never through this binding.
  const initial = useMemo(() => base.slice(), [base]);
  const colors = useMemo(() => {
    const c = new Float32Array(n * 3);
    const palette = params.palette.map((hex) => new THREE.Color(hex));
    for (let i = 0; i < n; i++) {
      const col = palette[Math.floor((i / n) * palette.length) % palette.length];
      c.set([col.r, col.g, col.b], i * 3);
    }
    return c;
  }, [params.palette, n]);
  const geo = useRef<THREE.BufferGeometry>(null);
  const group = useRef<THREE.Points>(null);
  // Deterministic per-particle phase (golden-ratio sequence): stable across renders, evenly spread.
  const phase = useMemo(() => Float32Array.from({ length: n }, (_, i) => ((i * 0.6180339887) % 1) * Math.PI * 2), [n]);

  useFrame((state, dt) => {
    if (still || !geo.current || !group.current) return;
    const b = bands.current ?? { bass: 0, mid: 0, treble: 0, level: 0 };
    const t = state.clock.elapsedTime;
    const beat = Math.sin(t * Math.PI * 2 * (params.pulse_bpm / 60)) * 0.5 + 0.5;
    const pulse = 1 + 0.06 * beat * params.energy + 0.35 * b.bass;
    const jitter = (0.02 + 0.25 * b.treble) * (0.4 + params.turbulence);
    const attr = geo.current.getAttribute("position") as THREE.BufferAttribute;
    const positions = attr.array as Float32Array;
    for (let i = 0; i < n; i++) {
      const k = i * 3;
      const w = Math.sin(t * 2.3 + phase[i]) * jitter;
      positions[k] = base[k] * pulse + w;
      positions[k + 1] = base[k + 1] * pulse + Math.cos(t * 1.7 + phase[i]) * jitter;
      positions[k + 2] = base[k + 2] * pulse - w;
    }
    attr.needsUpdate = true;
    group.current.rotation.y += dt * (0.05 + 0.6 * b.mid);
    group.current.rotation.x = Math.sin(t * 0.1) * 0.2;
  });

  return (
    <points ref={group}>
      <bufferGeometry ref={geo}>
        <bufferAttribute attach="attributes-position" args={[initial, 3]} />
        <bufferAttribute attach="attributes-color" args={[colors, 3]} />
      </bufferGeometry>
      <pointsMaterial size={0.045} vertexColors sizeAttenuation transparent opacity={0.9} depthWrite={false} />
    </points>
  );
}

export default function Universe({ params, bands, still }: { params: VisualParameters; bands: React.RefObject<Bands>; still: boolean }) {
  return (
    <div
      role="img"
      aria-label={`${params.particle_count} particles in a ${params.geometry} shape, coloured ${params.palette.length > 1 ? "from the recording's key" : "by the recording"}${still ? ", held still" : ", moving with the sound"}`}
      className="h-full w-full"
    >
      <Canvas camera={{ position: [0, 0.6, 6.5], fov: 50 }} dpr={[1, 2]} frameloop={still ? "demand" : "always"} gl={{ antialias: true }}>
        <color attach="background" args={["#0e1322"]} />
        <Particles params={params} bands={bands} still={still} />
      </Canvas>
    </div>
  );
}
