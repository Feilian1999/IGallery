/* eslint-disable react/no-unknown-property, react/prop-types */
import * as React from "react";
import * as THREE from "three";
import {MeshReflectorMaterial} from "@react-three/drei";
import {radialTexture, haloTexture, lightPoolTexture} from "../textures";
import {CORRIDOR, BAY_CENTERS, NICHES, SOUTH_WALL, BENCHES, BENCH_SIZE, PLATFORM} from "../layout/mainHall";
import {CORRIDOR as CORRIDOR_MODEL, GALLERY_PROPS, useProps, useTinted, preloadProps} from "../models";

preloadProps(CORRIDOR_MODEL);

const {halfWidth: HALF_WIDTH, length: LENGTH, spring: SPRING, rise: RISE} = CORRIDOR;
const HALF_LENGTH = LENGTH / 2;

// A soft dark patch on the floor under furniture: baked ambient occlusion that
// grounds the object even where screen-space AO is off or too faint.
const CONTACT_MARGIN = 0.45;
const ContactShadow = ({width, depth, opacity = 0.5}) => (
  <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, 0]} renderOrder={1}>
    <planeGeometry args={[width + CONTACT_MARGIN * 2, depth + CONTACT_MARGIN * 2]} />
    <meshBasicMaterial map={haloTexture()} color="#000000" transparent opacity={opacity} depthWrite={false} />
  </mesh>
);

// The relief is cast shallow (see blender/corridor.py); the site's softer light needs
// it read deeper. glTF normal maps need y flipped, as GLTFLoader sets up.
const RELIEF_NORMALS = {normalScale: new THREE.Vector2(2.2, -2.2)};
// Fully metallic gilding goes dark under the room's soft environment light; part
// metal and a stronger reflection keeps it reading as gold.
const GILDING = {metalness: 0.55, envMapIntensity: 2.6};

// One repeat of the marble floor is a 2.4 m square of 3 x 3 tiles.
const FLOOR_REPEAT = 2.4;

const useFloorMaps = (nodes) => React.useMemo(() => {
  const source = nodes.FloorTile.material;
  const repeat = (texture) => {
    const copy = texture.clone();
    copy.wrapS = copy.wrapT = THREE.RepeatWrapping;
    copy.repeat.set((HALF_WIDTH * 2) / FLOOR_REPEAT, LENGTH / FLOOR_REPEAT);
    copy.anisotropy = 8;
    copy.needsUpdate = true;
    return copy;
  };
  return {map: repeat(source.map), normalMap: repeat(source.normalMap), roughnessMap: repeat(source.roughnessMap)};
}, [nodes]);

const MarbleFloor = ({nodes, theme, reflective}) => {
  const maps = useFloorMaps(nodes);
  const props = {...maps, color: theme.hall.marble, normalScale: new THREE.Vector2(0.6, -0.6)};
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[HALF_WIDTH * 2, LENGTH]} />
      {reflective ? (
        <MeshReflectorMaterial
          {...props}
          roughness={1}
          metalness={0}
          blur={[300, 80]}
          resolution={1024}
          mixBlur={0.6}
          mixStrength={2.2}
          mirror={0.75}
          depthScale={0.6}
          minDepthThreshold={0.5}
          maxDepthThreshold={1.4}
        />
      ) : (
        <meshStandardMaterial {...props} roughness={1} metalness={0} envMapIntensity={1.4} />
      )}
    </mesh>
  );
};

// The light of the concealed cove on the cornice, washing up the vault: brightest
// where the vault springs, fading toward the crown.
const vaultGlowTexture = (() => {
  let texture = null;
  return () => {
    if (texture) return texture;
    const canvas = document.createElement("canvas");
    canvas.width = 4;
    canvas.height = 256;
    const context = canvas.getContext("2d");
    const gradient = context.createLinearGradient(0, 0, 0, 256);
    for (let i = 0; i <= 16; i++) {
      const t = i / 16;
      // distance from the nearer springing, 0..1 at the crown
      const fromEdge = 1 - Math.abs(t - 0.5) * 2;
      gradient.addColorStop(t, `rgba(255,255,255,${(Math.exp(-fromEdge * 3.2) * 0.9 + 0.06).toFixed(3)})`);
    }
    context.fillStyle = gradient;
    context.fillRect(0, 0, 4, 256);
    texture = new THREE.CanvasTexture(canvas);
    return texture;
  };
})();

const vaultGlowGeometry = () => {
  const steps = 48;
  const inset = 0.2;
  const positions = [];
  const uvs = [];
  const indices = [];
  for (let i = 0; i <= steps; i++) {
    const theta = (Math.PI * i) / steps;
    const normal = new THREE.Vector2(Math.cos(theta) / HALF_WIDTH, Math.sin(theta) / RISE).normalize();
    const x = HALF_WIDTH * Math.cos(theta) - normal.x * inset;
    const y = SPRING + RISE * Math.sin(theta) - normal.y * inset;
    for (const z of [HALF_LENGTH, -HALF_LENGTH]) {
      positions.push(x, y, z);
      uvs.push(z > 0 ? 0 : 1, i / steps);
    }
    if (i < steps) indices.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  return geometry;
};

const CoveLight = ({theme}) => {
  const geometry = React.useMemo(vaultGlowGeometry, []);
  return (
    <group>
      <mesh geometry={geometry} renderOrder={2}>
        <meshBasicMaterial map={vaultGlowTexture()} color={theme.hall.cove} transparent opacity={theme.dark ? 0.55 : 0.4}
          blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} side={THREE.DoubleSide} />
      </mesh>
      {/* the strip itself, just showing over the cornice's lip */}
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * (HALF_WIDTH - 0.42), SPRING + 0.012, 0]}>
          <boxGeometry args={[0.025, 0.02, LENGTH - 0.2]} />
          <meshBasicMaterial color={theme.hall.cove} toneMapped={false} />
        </mesh>
      ))}
    </group>
  );
};

// A niche with nothing hung in it still has its lamp lighting the relief.
const NicheWashes = ({theme}) => (
  <group>
    {NICHES.filter((niche) => niche.use === "bench").map((niche) => (
      <mesh key={`${niche.bay}:${niche.side}`} position={[niche.point[0] - niche.side * 0.01, 2.2, niche.z]}
        rotation={[0, -niche.side * Math.PI / 2, 0]} renderOrder={1}>
        <planeGeometry args={[CORRIDOR.nicheWidth - 0.1, CORRIDOR.nicheTop - CORRIDOR.nicheBottom]} />
        <meshBasicMaterial map={lightPoolTexture()} color={theme.pool} transparent opacity={theme.poolStrength * 0.8}
          blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
      </mesh>
    ))}
  </group>
);

/**
 * The corridor itself, from blender/corridor.py: one bay's east half, mirrored for
 * the west and repeated down the corridor, the two end walls, the stairs and the
 * platform. Plaster, niche backs and gilding take the theme's colors.
 * @return {CorridorModels} corridor
 */
const CorridorModels = ({theme, reflective}) => {
  const nodes = useProps(CORRIDOR_MODEL);
  const plaster = useTinted(nodes.BayPlaster.material, theme.hall.plaster, RELIEF_NORMALS);
  const niche = useTinted(nodes.BayNiche.material, theme.hall.niche, RELIEF_NORMALS);
  const gold = useTinted(nodes.BayGold.material, theme.gilt, GILDING);
  const ends = useTinted(nodes.SouthEnd.material, theme.hall.plaster, RELIEF_NORMALS);
  const endGold = useTinted(nodes.SouthGold.material, theme.gilt, GILDING);
  const endNiche = useTinted(nodes.NorthNiche.material, theme.hall.niche, RELIEF_NORMALS);
  // the stairs, parapets, handrails and platform share one baked set
  const stone = useTinted(nodes.Stairs.material, theme.hall.marble);
  const parapet = useTinted(nodes.Parapets.material, theme.hall.plaster);
  const rail = useTinted(nodes.Handrails.material, theme.gilt, GILDING);
  return (
    <group>
      <MarbleFloor nodes={nodes} theme={theme} reflective={reflective} />
      {BAY_CENTERS.flatMap((z) => [-1, 1].map((side) => (
        <group key={`${z}:${side}`} position={[0, 0, z]} scale={[side, 1, 1]}>
          <mesh geometry={nodes.BayPlaster.geometry} material={plaster} />
          <mesh geometry={nodes.BayNiche.geometry} material={niche} />
          <mesh geometry={nodes.BayGold.geometry} material={gold} />
          <mesh geometry={nodes.BayLamp.geometry}>
            <meshBasicMaterial color={theme.pool} toneMapped={false} />
          </mesh>
        </group>
      )))}
      <mesh geometry={nodes.SouthEnd.geometry} material={ends} />
      <mesh geometry={nodes.SouthGold.geometry} material={endGold} />
      <mesh geometry={nodes.NorthEnd.geometry} material={ends} />
      <mesh geometry={nodes.NorthGold.geometry} material={endGold} />
      <mesh geometry={nodes.NorthNiche.geometry} material={endNiche} />
      <mesh geometry={nodes.LunetteGlass.geometry}>
        <meshStandardMaterial color="#dfe9f0" transparent opacity={0.12} roughness={0.05} metalness={0.3} depthWrite={false} />
      </mesh>
      <mesh geometry={nodes.Stairs.geometry} material={stone} />
      <mesh geometry={nodes.Parapets.geometry} material={parapet} />
      <mesh geometry={nodes.Handrails.geometry} material={rail} />
      <group position={[PLATFORM.center[0], 0, PLATFORM.center[1]]}>
        <mesh geometry={nodes.Platform.geometry} material={nodes.Platform.material} />
        <mesh position={[0, PLATFORM.height + 0.004, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[PLATFORM.radius - 0.1, PLATFORM.radius - 0.07, 96]} />
          <meshBasicMaterial color={theme.accent} toneMapped={false} />
        </mesh>
      </group>
      <CoveLight theme={theme} />
      <NicheWashes theme={theme} />
    </group>
  );
};

// Until the model has loaded: plain floor, walls and vault in the theme's colors.
const CorridorFallback = ({theme}) => {
  const vault = React.useMemo(() => {
    const shape = Array.from({length: 33}, (_, i) => {
      const theta = (Math.PI * i) / 32;
      return new THREE.Vector2(HALF_WIDTH * Math.cos(theta), SPRING + RISE * Math.sin(theta));
    });
    const geometry = new THREE.BufferGeometry();
    const positions = [];
    shape.forEach((point, i) => {
      if (!i) return;
      const a = shape[i - 1];
      positions.push(a.x, a.y, HALF_LENGTH, point.x, point.y, HALF_LENGTH, a.x, a.y, -HALF_LENGTH);
      positions.push(point.x, point.y, HALF_LENGTH, point.x, point.y, -HALF_LENGTH, a.x, a.y, -HALF_LENGTH);
    });
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.computeVertexNormals();
    return geometry;
  }, []);
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[HALF_WIDTH * 2, LENGTH]} />
        <meshStandardMaterial color={theme.hall.marble} roughness={0.3} />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * HALF_WIDTH, SPRING / 2, 0]} rotation={[0, -side * Math.PI / 2, 0]}>
          <planeGeometry args={[LENGTH, SPRING]} />
          <meshStandardMaterial color={theme.hall.plaster} roughness={0.6} />
        </mesh>
      ))}
      <mesh geometry={vault}>
        <meshStandardMaterial color={theme.hall.plaster} roughness={0.6} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
};

export const Corridor = ({theme, reflective}) => (
  <React.Suspense fallback={<CorridorFallback theme={theme} />}>
    <CorridorModels theme={theme} reflective={reflective} />
  </React.Suspense>
);

export const WindowLight = ({color, strength}) => {
  const {door} = SOUTH_WALL;
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[(door.from + door.to) / 2, 0.01, SOUTH_WALL.z - 2.6]} renderOrder={1}>
      <planeGeometry args={[(door.to - door.from) * 1.8, 5.5]} />
      <meshBasicMaterial map={radialTexture()} color={color} transparent opacity={strength} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
    </mesh>
  );
};


// Button-tufted leather on a walnut base with brass shoes (blender/gallery.py);
// the leather takes the theme's color.
const LEATHER = {night: "#4a4440", white: "#efe8dc", warm: "#b07a4e"};

const BenchModels = ({themeId}) => {
  const nodes = useProps(GALLERY_PROPS);
  const leather = useTinted(nodes.BenchCushion.material, LEATHER[themeId]);
  return BENCHES.map((bench, i) => (
    <group key={i} position={[bench.position[0], 0, bench.position[1]]} rotation={[0, bench.rotationY, 0]}>
      <mesh geometry={nodes.BenchCushion.geometry} material={leather} castShadow />
      <mesh geometry={nodes.BenchBase.geometry} material={nodes.BenchBase.material} castShadow />
      <ContactShadow width={BENCH_SIZE.length} depth={BENCH_SIZE.depth} opacity={0.85} />
    </group>
  ));
};

export const Benches = (props) => (
  <React.Suspense fallback={null}>
    <BenchModels {...props} />
  </React.Suspense>
);
