/* eslint-disable react/no-unknown-property, react/prop-types */
import * as React from "react";
import * as THREE from "three";
import {useFrame} from "@react-three/fiber";
import THEMES, {SEASONS} from "../themes";
import {useGalleryStore} from "../store";
import {markActive, runtime} from "../runtime";
import {GALLERY_PROPS, GARDEN, useProps} from "../models";
import {CORRIDOR, SOUTH_WALL, GARDEN as PLAN, GARDEN_PIECES, GARDEN_WALLS} from "../layout/mainHall";

// The world out of the door: a walled formal garden (laid out in layout/mainHall.js,
// modelled in blender/garden.py) in a meadow of trees, with hills and clouds beyond,
// all colored by the season. Seen through the door until the chest is opened, then
// walked in. Nothing out here takes the hall's fog.
const FRONT = SOUTH_WALL.z;
const FACADE = PLAN.front;
const NO_FOG = {fog: false};

const seeded = (seed) => () => {
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
};

// --- sky, hills and clouds ---------------------------------------------------------

// Sky, hills, clouds and meadow are laid round the garden's middle, inside the
// camera's far plane from anywhere in the hall.
const CENTER = [0, FACADE + PLAN.depth / 2];
const SKY_RADIUS = 150;
// where the sun sits, as a direction
const SUN = new THREE.Vector3(-0.42, 0.22, 0.88).normalize();

const Sky = ({top, bottom, sun}) => {
  const uniforms = React.useMemo(() => ({
    topColor: {value: new THREE.Color()},
    bottomColor: {value: new THREE.Color()},
    sunColor: {value: new THREE.Color()},
    sunDirection: {value: SUN},
  }), []);
  uniforms.topColor.value.set(top);
  uniforms.bottomColor.value.set(bottom);
  uniforms.sunColor.value.set(sun);
  return (
    <mesh position={[CENTER[0], 0, CENTER[1]]} renderOrder={-1}>
      <sphereGeometry args={[SKY_RADIUS, 48, 24]} />
      <shaderMaterial
        uniforms={uniforms}
        side={THREE.BackSide}
        depthWrite={false}
        fog={false}
        vertexShader={"varying vec3 vDirection; void main() { vDirection = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"}
        fragmentShader={`uniform vec3 topColor; uniform vec3 bottomColor; uniform vec3 sunColor; uniform vec3 sunDirection; varying vec3 vDirection;
          void main() {
            vec3 direction = normalize(vDirection);
            vec3 color = mix(bottomColor, topColor, smoothstep(0.0, 0.55, direction.y));
            float facing = max(dot(direction, sunDirection), 0.0);
            color += sunColor * (pow(facing, 900.0) * 0.6 + pow(facing, 24.0) * 0.22);
            gl_FragColor = vec4(color, 1.0);
          }`}
      />
    </mesh>
  );
};

// Three rings of hills all round, each further one hazier, so they fade into the sky.
const HILLS = [
  {radius: 62, base: 1.5, height: 7, seed: 3, haze: 0.2, trees: true},
  {radius: 95, base: 4, height: 13, seed: 7, haze: 0.45},
  {radius: 130, base: 7, height: 22, seed: 13, haze: 0.68},
];

const hillGeometry = ({radius, base, height, seed, trees}) => {
  const segments = 260;
  const positions = [];
  const indices = [];
  for (let i = 0; i <= segments; i++) {
    const angle = (2 * Math.PI * i) / segments;
    const s = angle * radius;
    let y = base + height * (0.5 + 0.3 * Math.sin(angle * 4 + seed) + 0.15 * Math.sin(angle * 11 + seed * 2.3) + 0.05 * Math.sin(angle * 29 + seed * 5.1));
    // the nearest range is wooded: a bumpy line of tree tops
    if (trees) y += 0.9 * Math.abs(Math.sin(s * 0.9 + seed)) + 0.5 * Math.abs(Math.sin(s * 2.3 + seed * 3));
    const x = CENTER[0] + Math.sin(angle) * radius;
    const z = CENTER[1] + Math.cos(angle) * radius;
    positions.push(x, -1, z, x, y, z);
    if (i < segments) indices.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
};

const Hills = ({season, sky}) => {
  const geometries = React.useMemo(() => HILLS.map(hillGeometry), []);
  React.useEffect(() => () => geometries.forEach((geometry) => geometry.dispose()), [geometries]);
  return HILLS.map((hill, i) => {
    const color = new THREE.Color(season.hills).lerp(new THREE.Color(sky[0]), hill.haze);
    return (
      <mesh key={i} geometry={geometries[i]}>
        <meshBasicMaterial color={color} side={THREE.DoubleSide} fog={false} />
      </mesh>
    );
  });
};

const cloudTexture = (seed) => {
  const random = seeded(seed);
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  for (let i = 0; i < 16; i++) {
    const x = 90 + random() * 330;
    const y = 160 - random() * 70 - Math.sin(((x - 90) / 330) * Math.PI) * 40;
    const r = 38 + random() * 52;
    const gradient = ctx.createRadialGradient(x, y, 0, x, y, r);
    gradient.addColorStop(0, "rgba(255,255,255,0.85)");
    gradient.addColorStop(0.6, "rgba(255,255,255,0.5)");
    gradient.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 512, 256);
  }
  // a greyer underside
  ctx.globalCompositeOperation = "source-atop";
  const shade = ctx.createLinearGradient(0, 90, 0, 220);
  shade.addColorStop(0, "rgba(0,0,0,0)");
  shade.addColorStop(1, "rgba(150,160,180,0.45)");
  ctx.fillStyle = shade;
  ctx.fillRect(0, 0, 512, 256);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
};

// Clouds stand round the sky, each turned to face the garden.
const Clouds = ({light}) => {
  const textures = React.useMemo(() => [1, 2, 3].map(cloudTexture), []);
  React.useEffect(() => () => textures.forEach((texture) => texture.dispose()), [textures]);
  const clouds = React.useMemo(() => {
    const random = seeded(23);
    return Array.from({length: 16}, (_, i) => {
      const angle = (2 * Math.PI * (i + random() * 0.6)) / 16;
      const distance = SKY_RADIUS - 14 - random() * 16;
      return {
        position: [CENTER[0] + Math.sin(angle) * distance, 28 + random() * 30, CENTER[1] + Math.cos(angle) * distance],
        rotationY: angle + Math.PI,
        scale: 30 + random() * 26,
        variant: i % 3,
      };
    });
  }, []);
  return clouds.map((cloud, i) => (
    <mesh key={i} position={cloud.position} rotation={[0, cloud.rotationY, 0]} scale={[cloud.scale, cloud.scale / 2, 1]}>
      <planeGeometry args={[1, 1]} />
      <meshBasicMaterial map={textures[cloud.variant]} color={light} transparent depthWrite={false} fog={false} opacity={0.9} />
    </mesh>
  ));
};

// --- ground --------------------------------------------------------------------------

// The ground textures are one repeat each (see blender/garden.py); copies repeat them
// to cover their surface. glTF normal maps need y flipped, as GLTFLoader sets up.
const useTiled = (material, repeatX, repeatY, color) => React.useMemo(() => {
  const copy = material.clone();
  ["map", "normalMap", "roughnessMap", "metalnessMap"].forEach((slot) => {
    if (!copy[slot]) return;
    const texture = copy[slot].clone();
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(repeatX, repeatY);
    texture.anisotropy = 8;
    texture.needsUpdate = true;
    copy[slot] = texture;
  });
  copy.color.set(color);
  copy.fog = false;
  copy.normalScale = new THREE.Vector2(1, -1);
  return copy;
}, [material, repeatX, repeatY, color]);

const TILE = {lawn: 4.8, terrace: 2.4, gravel: 2.0};
const MEADOW = SKY_RADIUS * 2;
const TERRACE_LENGTH = FACADE + PLAN.terrace.depth - FRONT;
const AVENUE_LENGTH = PLAN.depth - PLAN.terrace.depth;
const {fountain: FOUNTAIN} = PLAN;

const Ground = ({nodes, season}) => {
  const lawn = useTiled(nodes.LawnTile.material, MEADOW / TILE.lawn, MEADOW / TILE.lawn, season.ground);
  const terrace = useTiled(nodes.TerraceTile.material, (PLAN.terrace.halfWidth * 2) / TILE.terrace, TERRACE_LENGTH / TILE.terrace, "#ffffff");
  const avenue = useTiled(nodes.GravelTile.material, (PLAN.avenueHalfWidth * 2) / TILE.gravel, AVENUE_LENGTH / TILE.gravel, "#ffffff");
  const plaza = useTiled(nodes.GravelTile.material, (FOUNTAIN.plaza * 2) / TILE.gravel, (FOUNTAIN.plaza * 2) / TILE.gravel, "#ffffff");
  const flat = [-Math.PI / 2, 0, 0];
  return (
    <group>
      <mesh rotation={flat} position={[CENTER[0], -0.01, CENTER[1]]}>
        <circleGeometry args={[SKY_RADIUS, 96]} />
        <primitive object={lawn} attach="material" />
      </mesh>
      <mesh rotation={flat} position={[0, 0.006, FRONT + TERRACE_LENGTH / 2]}>
        <planeGeometry args={[PLAN.terrace.halfWidth * 2, TERRACE_LENGTH]} />
        <primitive object={terrace} attach="material" />
      </mesh>
      <mesh rotation={flat} position={[0, 0.01, FACADE + PLAN.terrace.depth + AVENUE_LENGTH / 2]}>
        <planeGeometry args={[PLAN.avenueHalfWidth * 2, AVENUE_LENGTH]} />
        <primitive object={avenue} attach="material" />
      </mesh>
      <mesh rotation={flat} position={[FOUNTAIN.center[0], 0.012, FOUNTAIN.center[1]]}>
        <circleGeometry args={[FOUNTAIN.plaza, 72]} />
        <primitive object={plaza} attach="material" />
      </mesh>
      {/* stone edging round the plaza */}
      <mesh rotation={flat} position={[FOUNTAIN.center[0], 0.016, FOUNTAIN.center[1]]}>
        <ringGeometry args={[FOUNTAIN.plaza, FOUNTAIN.plaza + 0.16, 72]} />
        <meshStandardMaterial color="#cbc1ad" roughness={0.85} fog={false} />
      </mesh>
    </group>
  );
};

// --- instanced pieces ----------------------------------------------------------------

// Many copies of one mesh in one draw call. Items are {position, rotationY, scale};
// `colors` optionally tints each copy.
const Instanced = ({geometry, material, items, colors}) => {
  const ref = React.useRef();
  React.useLayoutEffect(() => {
    const mesh = ref.current;
    const dummy = new THREE.Object3D();
    const color = new THREE.Color();
    items.forEach((item, i) => {
      dummy.position.set(...item.position);
      dummy.rotation.set(0, item.rotationY || 0, 0);
      dummy.scale.set(...(item.scale || [1, 1, 1]));
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
      if (colors) mesh.setColorAt(i, color.set(colors[i % colors.length]));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [items, colors, geometry]);
  // the material is a prop, not a constructor argument: a new season's material must
  // not rebuild the mesh and lose the copies' placements
  return <instancedMesh ref={ref} args={[geometry, undefined, items.length]} material={material} frustumCulled={false} />;
};

const useMaterial = (source, options) => {
  const key = JSON.stringify(options || {});
  const copy = React.useMemo(() => {
    const material = source.clone();
    Object.entries({...NO_FOG, ...options}).forEach(([name, value]) => {
      if (name === "color") material.color.set(value);
      else if (name === "emissive") material.emissive.set(value);
      else material[name] = value;
    });
    return material;
  }, [source, key]);
  React.useEffect(() => () => copy.dispose(), [copy]);
  return copy;
};

const at = ([x, z], y = 0, rotationY = 0, scale) => ({position: [x, y, z], rotationY, scale});

const PIER_TOP = 1.02;
const PIER_HALF = 0.21;
const BALUSTRADE_LENGTH = 2.0;
// the hedge mesh's size, and how long a piece of boundary hedge may be
const HEDGE = {length: 2.04, height: 0.84, depth: 0.66, piece: 4};

const balustradeItems = GARDEN_PIECES.balustrades.map(([a, b]) => {
  const from = Math.min(a[0], b[0]) + PIER_HALF;
  const length = Math.abs(b[0] - a[0]) - PIER_HALF * 2;
  return at([from, a[1]], 0, 0, [length / BALUSTRADE_LENGTH, 1, 1]);
});

const wallItems = GARDEN_WALLS.flatMap(([a, b]) => {
  const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const count = Math.ceil(length / HEDGE.piece);
  const rotationY = -Math.atan2(b[1] - a[1], b[0] - a[0]);
  const scale = [(length / count / HEDGE.length) * 1.04, PLAN.wall.height / HEDGE.height, PLAN.wall.thickness / HEDGE.depth];
  return Array.from({length: count}, (_, i) => {
    const t = (i + 0.5) / count;
    return at([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], 0, rotationY, scale);
  });
});

// trees in the garden's allées, and scattered through the meadow outside its walls
const TREE_VARIANTS = ["TreeA", "TreeB", "TreeC"];
const TREE_MODEL_HEIGHT = 6.2;
const TREES = (() => {
  const random = seeded(5);
  const trees = GARDEN_PIECES.trees.map(([x, z], i) => ({x, z, height: 6.2 + (i % 3) * 0.5}));
  while (trees.length < 64) {
    const x = (random() * 2 - 1) * 70;
    const d = 2 + random() * 52;
    const inside = Math.abs(x) < PLAN.halfWidth + 2.5 && d < PLAN.depth + 2.5;
    if (!inside) trees.push({x, z: FACADE + d, height: 5 + random() * 4});
  }
  return trees.map((tree, i) => ({
    ...at([tree.x, tree.z], 0, i * 2.4, Array(3).fill(tree.height / TREE_MODEL_HEIGHT)),
    variant: i % TREE_VARIANTS.length,
  }));
})();

const Trees = ({foliage}) => {
  const nodes = useProps(GALLERY_PROPS);
  const bark = useMaterial(nodes.TreeATrunk.material);
  const leaves = useMaterial(nodes.TreeACrown.material);
  return TREE_VARIANTS.map((variant, v) => {
    const items = TREES.filter((tree) => tree.variant === v);
    return (
      <group key={variant}>
        <Instanced geometry={nodes[`${variant}Trunk`].geometry} material={bark} items={items} />
        <Instanced geometry={nodes[`${variant}Crown`].geometry} material={leaves} items={items} colors={foliage} />
      </group>
    );
  });
};

// --- the fountain's water ------------------------------------------------------------

// A seamless ripple normal map from a few waves that each fit the tile.
const rippleTexture = () => {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  const waves = [[3, 1, 0.0], [-2, 4, 1.3], [5, -3, 2.1], [1, 7, 0.4], [8, 2, 2.8]];
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let dx = 0;
      let dy = 0;
      waves.forEach(([kx, ky, phase], i) => {
        const amplitude = 1 / (i + 1);
        const c = Math.cos((2 * Math.PI * (kx * x + ky * y)) / size + phase) * amplitude;
        dx += c * kx;
        dy += c * ky;
      });
      const n = new THREE.Vector3(-dx * 0.08, -dy * 0.08, 1).normalize();
      const k = (y * size + x) * 4;
      data[k] = (n.x * 0.5 + 0.5) * 255;
      data[k + 1] = (n.y * 0.5 + 0.5) * 255;
      data[k + 2] = (n.z * 0.5 + 0.5) * 255;
      data[k + 3] = 255;
    }
  }
  const texture = new THREE.DataTexture(data, size, size);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(3, 3);
  texture.needsUpdate = true;
  return texture;
};

// Falling water: thin streaks, more transparent toward the bottom.
const veilTexture = () => {
  const random = seeded(31);
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  for (let i = 0; i < 110; i++) {
    const x = random() * 256;
    const y = random() * 128;
    ctx.fillStyle = `rgba(255,255,255,${0.15 + random() * 0.5})`;
    ctx.fillRect(x, y, 1 + random() * 2, 20 + random() * 60);
    ctx.fillRect(x, y - 128, 1 + random() * 2, 20 + random() * 60);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(6, 1);
  return texture;
};

// rims the water spills over (from blender/garden.py), and the water it falls into
const VEILS = [
  {radius: 1.37, top: 1.79, bottom: 0.5},
  {radius: 0.67, top: 2.6, bottom: 1.77},
];

const FountainWater = ({nodes}) => {
  const ripples = React.useMemo(rippleTexture, []);
  const streaks = React.useMemo(veilTexture, []);
  React.useEffect(() => () => {
    ripples.dispose();
    streaks.dispose();
  }, [ripples, streaks]);
  useFrame(({clock}) => {
    const t = clock.elapsedTime;
    ripples.offset.set(t * 0.03, t * 0.021);
    streaks.offset.y = t * 0.9;
  });
  return (
    <group>
      <mesh geometry={nodes.FountainWater.geometry}>
        <meshStandardMaterial color="#4c7c86" roughness={0.06} metalness={0.15} normalMap={ripples} normalScale={[0.4, 0.4]}
          transparent opacity={0.9} envMapIntensity={1.6} fog={false} />
      </mesh>
      {VEILS.map((veil) => (
        <group key={veil.radius}>
          <mesh position={[0, (veil.top + veil.bottom) / 2, 0]}>
            <cylinderGeometry args={[veil.radius, veil.radius + 0.04, veil.top - veil.bottom, 64, 1, true]} />
            <meshBasicMaterial map={streaks} color="#e3f4f7" transparent opacity={0.32} depthWrite={false} side={THREE.DoubleSide} fog={false} />
          </mesh>
          {/* foam where it lands */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, veil.bottom + 0.012, 0]}>
            <ringGeometry args={[veil.radius - 0.1, veil.radius + 0.12, 64]} />
            <meshBasicMaterial color="#f4fbfc" transparent opacity={0.45} depthWrite={false} fog={false} />
          </mesh>
        </group>
      ))}
    </group>
  );
};

// --- the garden ------------------------------------------------------------------------

const GardenModels = ({season}) => {
  const nodes = useProps(GARDEN);
  const fountain = useMaterial(nodes.Fountain.material);
  const stonework = useMaterial(nodes.Pier.material);
  const iron = useMaterial(nodes.LampPost.material);
  const glass = useMaterial(nodes.LampGlass.material, {emissive: "#ffcf86", emissiveIntensity: 0.75, color: "#ffe9c4"});
  const hedge = useMaterial(nodes.Hedge.material, {color: season.hedge});
  const flowers = useMaterial(nodes.Shrub.material);

  const piers = React.useMemo(() => [...GARDEN_PIECES.piers, GARDEN_PIECES.endPier].map((point) => at(point)), []);
  const urns = React.useMemo(() => GARDEN_PIECES.urns.map((point) => at(point, PIER_TOP)), []);
  const lamps = React.useMemo(() => GARDEN_PIECES.lamps.map((point) => at(point)), []);
  const hedges = React.useMemo(() => [...GARDEN_PIECES.hedges.map((point) => at(point, 0, Math.PI / 2)), ...wallItems], []);
  const planters = React.useMemo(() => GARDEN_PIECES.topiaries.map((point) => at(point)), []);
  const topiaries = React.useMemo(() => GARDEN_PIECES.topiaries.map((point, i) => at(point, 0.5, i)), []);
  const shrubs = React.useMemo(() => GARDEN_PIECES.shrubs.map((point, i) => at(point, 0, i * 1.7, [1, 0.9 + (i % 3) * 0.08, 1])), []);

  return (
    <group>
      <group position={[FOUNTAIN.center[0], 0, FOUNTAIN.center[1]]}>
        <mesh geometry={nodes.Fountain.geometry} material={fountain} />
        <FountainWater nodes={nodes} />
      </group>
      <Instanced geometry={nodes.Pier.geometry} material={stonework} items={piers} />
      <Instanced geometry={nodes.Balustrade.geometry} material={stonework} items={balustradeItems} />
      <Instanced geometry={nodes.Urn.geometry} material={stonework} items={urns} />
      <Instanced geometry={nodes.UrnPlants.geometry} material={flowers} items={urns} colors={season.flowers} />
      <Instanced geometry={nodes.Planter.geometry} material={stonework} items={planters} />
      <Instanced geometry={nodes.Topiary.geometry} material={hedge} items={topiaries} />
      <Instanced geometry={nodes.Hedge.geometry} material={hedge} items={hedges} />
      <Instanced geometry={nodes.Shrub.geometry} material={flowers} items={shrubs} colors={season.flowers} />
      <Instanced geometry={nodes.LampPost.geometry} material={iron} items={lamps} />
      <Instanced geometry={nodes.LampGlass.geometry} material={glass} items={lamps} />
      <Ground nodes={nodes} season={season} />
    </group>
  );
};

// The outside of the hall, which only shows from the garden: its long side walls with
// a cornice, and a slate roof behind the pediment.
const ROOF = {eaves: 7.35, ridge: 8.7, overhang: 0.35};
const Building = ({plaster}) => {
  const length = CORRIDOR.length + 0.8;
  const outer = CORRIDOR.halfWidth + CORRIDOR.nicheDepth + 0.35;
  const roof = React.useMemo(() => {
    const half = outer + ROOF.overhang;
    const shape = new THREE.Shape();
    shape.moveTo(-half, 0);
    shape.lineTo(half, 0);
    shape.lineTo(0, ROOF.ridge - ROOF.eaves);
    shape.closePath();
    const geometry = new THREE.ExtrudeGeometry(shape, {depth: length - 0.6, bevelEnabled: false});
    geometry.translate(0, ROOF.eaves, -length / 2);
    return geometry;
  }, [length, outer]);
  React.useEffect(() => () => roof.dispose(), [roof]);
  return (
    <group>
      {[-1, 1].map((side) => (
        <group key={side}>
          <mesh position={[side * (outer - 0.15), ROOF.eaves / 2, -0.2]}>
            <boxGeometry args={[0.3, ROOF.eaves, length]} />
            <meshStandardMaterial color={plaster} roughness={0.9} fog={false} />
          </mesh>
          <mesh position={[side * outer, ROOF.eaves - 0.12, -0.2]}>
            <boxGeometry args={[0.36, 0.24, length]} />
            <meshStandardMaterial color={plaster} roughness={0.8} fog={false} />
          </mesh>
        </group>
      ))}
      <mesh geometry={roof}>
        <meshStandardMaterial color="#4f565c" roughness={0.75} fog={false} />
      </mesh>
    </group>
  );
};

// --- falling things ------------------------------------------------------------------

const PARTICLE_COUNTS = {high: 900, balanced: 480, low: 180};
const VOLUME = {minX: -16, maxX: 16, minY: 0, maxY: 12, minZ: FACADE + 0.5, maxZ: FACADE + PLAN.depth + 2};
// What the camera has to see from inside for the particles to be worth animating:
// the door and the lunette. Out in the garden they always are.
const OPENINGS = new THREE.Box3(new THREE.Vector3(-4, 0, FRONT - 0.5), new THREE.Vector3(4, 7, FRONT + 2));

const PARTICLE_STYLE = {
  snow: {size: [0.07, 0.07], color: "#ffffff", fall: 1.1, sway: 0.6, spin: 0, glow: false},
  petal: {size: [0.09, 0.065], color: "#f7b6cc", fall: 0.9, sway: 1, spin: 2.2, glow: false},
  leaf: {size: [0.14, 0.09], color: "#e07a32", fall: 1.4, sway: 1.2, spin: 2.8, glow: false},
  firefly: {size: [0.05, 0.05], color: "#fff3a0", fall: 0, sway: 0.4, spin: 0, glow: true},
};

const Particles = ({kind, count}) => {
  const mesh = React.useRef();
  const style = PARTICLE_STYLE[kind];
  const dummy = React.useMemo(() => new THREE.Object3D(), []);
  const frustum = React.useMemo(() => new THREE.Frustum(), []);
  const matrix = React.useMemo(() => new THREE.Matrix4(), []);
  const particles = React.useMemo(() => {
    const random = seeded(17);
    return Array.from({length: count}, () => ({
      x: VOLUME.minX + random() * (VOLUME.maxX - VOLUME.minX),
      y: VOLUME.minY + random() * (VOLUME.maxY - VOLUME.minY),
      z: VOLUME.minZ + random() * (VOLUME.maxZ - VOLUME.minZ),
      phase: random() * Math.PI * 2,
      speed: 0.7 + random() * 0.6,
    }));
  }, [count]);

  useFrame(({camera, clock}, delta) => {
    const outside = runtime.player.position.z > FRONT;
    if (!outside) {
      matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(matrix);
      if (!frustum.intersectsBox(OPENINGS)) return;
    }
    const dt = Math.min(delta, 0.1);
    const time = clock.elapsedTime;
    particles.forEach((p, i) => {
      if (style.fall) {
        p.y -= style.fall * p.speed * dt;
        if (p.y < VOLUME.minY) p.y = VOLUME.maxY;
      } else {
        // fireflies drift around a home position
        p.y = 0.6 + ((i * 0.37) % 3) + Math.sin(time * 0.6 + p.phase) * 0.4;
      }
      const sway = Math.sin(time * p.speed + p.phase) * style.sway;
      dummy.position.set(p.x + sway, p.y, p.z + Math.cos(time * 0.7 + p.phase) * style.sway * 0.5);
      dummy.rotation.set(time * style.spin * p.speed + p.phase, p.phase + time * style.spin * 0.5, 0);
      dummy.updateMatrix();
      mesh.current.setMatrixAt(i, dummy.matrix);
    });
    mesh.current.instanceMatrix.needsUpdate = true;
    markActive(120);
  });

  return (
    <instancedMesh ref={mesh} args={[null, null, count]} frustumCulled={false}>
      <planeGeometry args={style.size} />
      <meshBasicMaterial color={style.color} side={THREE.DoubleSide} transparent opacity={0.95} toneMapped={!style.glow} depthWrite={false} fog={false} />
    </instancedMesh>
  );
};

const Outdoors = () => {
  const season = SEASONS[useGalleryStore((state) => state.season)];
  const theme = THEMES[useGalleryStore((state) => state.theme)];
  const quality = useGalleryStore((state) => state.resolvedQuality());

  return (
    <group>
      <Sky top={season.sky[1]} bottom={season.sky[0]} sun={season.light} />
      <Clouds light={season.light} />
      <Hills season={season} sky={season.sky} />
      <Building plaster={theme.hall.plaster} />
      <React.Suspense fallback={null}>
        <GardenModels season={season} />
        <Trees foliage={season.foliage} />
      </React.Suspense>
      <Particles key={`${season.particle}-${quality}`} kind={season.particle} count={PARTICLE_COUNTS[quality]} />
    </group>
  );
};

export default Outdoors;
