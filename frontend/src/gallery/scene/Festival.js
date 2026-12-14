/* eslint-disable react/no-unknown-property, react/prop-types */
import * as React from "react";
import * as THREE from "three";
import {useFrame} from "@react-three/fiber";
import {useTranslation} from "react-i18next";
import {
  WALL_RADIUS, WALL_HEIGHT, GARDEN_RADIUS, POST_RADIUS, BENCH_RADIUS, ROOF, GATE_HALF_ANGLE, BAMBOO, TREE, GARDEN_STONES,
  SLOT_ANGLES, POST_ANGLES, BENCH_ANGLES, TORII, PORTAL, WALKWAY_MID, ringPoint,
} from "../layout/festival";
import {useGalleryStore, getGalleryState} from "../store";
import audio from "../audio/AudioEngine";
import Painting from "./Painting";
import Portal from "./Portal";
import {FESTIVAL_PROPS, useProps, preloadProps} from "../models";

preloadProps(FESTIVAL_PROPS);

const DARK_WOOD = "#3b2a1f";
const POST_RED = "#7a2a20";
const UP = new THREE.Vector3(0, 1, 0);
const ONE = new THREE.Vector3(1, 1, 1);

// A small deterministic random, so the garden looks the same on every visit.
const seeded = (seed) => () => {
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
};

const canvasTexture = (width, height, draw, repeat) => {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  draw(canvas.getContext("2d"), width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  if (repeat) {
    texture.wrapS = THREE.RepeatWrapping;
    texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(...repeat);
  }
  return texture;
};

// Raked gravel: concentric grooves around the tree.
const gravelTexture = () => canvasTexture(1024, 1024, (context, size) => {
  context.fillStyle = "#d8d1c3";
  context.fillRect(0, 0, size, size);
  context.lineWidth = 3;
  for (let r = 40; r < size / 2; r += 14) {
    context.strokeStyle = r % 28 ? "rgba(120, 108, 92, 0.32)" : "rgba(255, 255, 255, 0.5)";
    context.beginPath();
    context.arc(size / 2, size / 2, r, 0, Math.PI * 2);
    context.stroke();
  }
});

// Paving for the walkway.
const pavingTexture = () => canvasTexture(256, 256, (context, size) => {
  context.fillStyle = "#8c5c4a";
  context.fillRect(0, 0, size, size);
  for (let row = 0; row < 8; row++) {
    for (let column = 0; column < 4; column++) {
      const offset = row % 2 ? 32 : 0;
      context.fillStyle = `hsl(14, ${28 + ((row * 7 + column * 3) % 10)}%, ${36 + ((row * 5 + column * 11) % 9)}%)`;
      context.fillRect(column * 64 + offset + 2, row * 32 + 2, 60, 28);
    }
  }
}, [36, 4]);

// Shoji: a paper screen with a wooden lattice, lit from behind.
const shojiTexture = () => canvasTexture(256, 384, (context, width, height) => {
  context.fillStyle = "#fbf2df";
  context.fillRect(0, 0, width, height);
  context.strokeStyle = "#6b4a32";
  context.lineWidth = 6;
  context.strokeRect(3, 3, width - 6, height - 6);
  context.lineWidth = 3;
  for (let x = width / 4; x < width; x += width / 4) {
    context.beginPath();
    context.moveTo(x, 0);
    context.lineTo(x, height);
    context.stroke();
  }
  for (let y = height / 6; y < height; y += height / 6) {
    context.beginPath();
    context.moveTo(0, y);
    context.lineTo(width, y);
    context.stroke();
  }
});

// Roof slats seen from below.
const slatTexture = () => canvasTexture(512, 16, (context, width, height) => {
  context.fillStyle = "#5e1c16";
  context.fillRect(0, 0, width, height);
  context.fillStyle = "#9a2f24";
  for (let x = 0; x < width; x += 16) context.fillRect(x, 0, 11, height);
}, [6, 1]);

// A paper umbrella (和傘) seen in its canopy's own coordinates: u runs round the
// umbrella (across), v out from the top cap (canvas bottom) to the rim (top).
// Colored paper with a janome ring (蛇の目), a contrasting cap, and the ribs.
const WAGASA_RIBS = 32;
const wagasaTexture = (colors) => canvasTexture(1024, 256, (context, width, height) => {
  const [main, ring = main, cap = ring] = colors;
  const at = (v) => height * (1 - v);
  context.fillStyle = main;
  context.fillRect(0, 0, width, height);
  context.fillStyle = ring;
  context.fillRect(0, at(0.68), width, at(0.48) - at(0.68));
  context.fillStyle = cap;
  context.fillRect(0, at(0.16), width, height - at(0.16));
  // paper fibre and a darker rim
  const random = seeded(colors.join("").length * 13);
  for (let i = 0; i < 2500; i++) {
    context.fillStyle = `rgba(${random() > 0.5 ? "255,255,255" : "60,30,20"}, ${0.04 + random() * 0.05})`;
    context.fillRect(random() * width, random() * height, 1 + random() * 3, 1);
  }
  const rim = context.createLinearGradient(0, 0, 0, at(0.9));
  rim.addColorStop(0, "rgba(40, 15, 10, 0.35)");
  rim.addColorStop(1, "rgba(40, 15, 10, 0)");
  context.fillStyle = rim;
  context.fillRect(0, 0, width, at(0.9));
  // the ribs show through the paper
  context.fillStyle = "rgba(60, 30, 20, 0.32)";
  for (let i = 0; i < WAGASA_RIBS; i++) context.fillRect(((i + 0.5) / WAGASA_RIBS) * width - 1, 0, 2, height);
});

// A paper lantern (提灯) unrolled: u round the lantern, v from bottom to top.
// Red bands at both ends, 祭 brushed on two sides, and the shadows of its ribs.
const CHOCHIN_RIBS = 20;
const chochinTexture = () => canvasTexture(1024, 512, (context, width, height) => {
  const paper = context.createLinearGradient(0, 0, 0, height);
  paper.addColorStop(0, "#f7e2bd");
  paper.addColorStop(0.5, "#fff4dc");
  paper.addColorStop(1, "#f7e2bd");
  context.fillStyle = paper;
  context.fillRect(0, 0, width, height);
  context.fillStyle = "rgba(120, 70, 30, 0.22)";
  for (let i = 1; i < CHOCHIN_RIBS; i++) context.fillRect(0, (i / CHOCHIN_RIBS) * height - 1, width, 2);
  context.fillStyle = "#c22a2a";
  context.fillRect(0, 0, width, height * 0.1);
  context.fillRect(0, height * 0.9, width, height * 0.1);
  context.fillStyle = "#1c120c";
  context.fillRect(0, height * 0.1, width, 4);
  context.fillRect(0, height * 0.9 - 4, width, 4);
  context.font = `bold ${Math.round(height * 0.5)}px "Hiragino Mincho ProN", "Yu Mincho", "Noto Serif JP", serif`;
  context.textAlign = "center";
  context.textBaseline = "middle";
  [0.25, 0.75].forEach((u) => context.fillText("祭", u * width, height * 0.52));
});

const Box = ({position, size, color, rotation, roughness = 0.85}) => (
  <mesh position={position} rotation={rotation} castShadow receiveShadow>
    <boxGeometry args={size} />
    <meshStandardMaterial color={color} roughness={roughness} />
  </mesh>
);

// Something standing on the ring at `angle`, turned to face the garden.
const OnRing = ({angle, radius, y = 0, children}) => {
  const [x, z] = ringPoint(angle, radius);
  return <group position={[x, y, z]} rotation={[0, -angle, 0]}>{children}</group>;
};

// --- sky -----------------------------------------------------------------------------

const SKY_VERTEX = `
  varying vec3 vDirection;
  void main() {
    vDirection = normalize(position);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;
// summer dusk: deep blue overhead, violet, then a warm band at the horizon
const SKY_FRAGMENT = `
  varying vec3 vDirection;
  void main() {
    float h = clamp(vDirection.y, -0.1, 1.0);
    vec3 horizon = vec3(0.98, 0.62, 0.40);
    vec3 middle = vec3(0.46, 0.27, 0.45);
    vec3 top = vec3(0.10, 0.10, 0.24);
    vec3 color = mix(horizon, middle, smoothstep(0.0, 0.18, h));
    color = mix(color, top, smoothstep(0.18, 0.6, h));
    gl_FragColor = vec4(color, 1.0);
  }
`;

const Sky = () => {
  const stars = React.useMemo(() => {
    const random = seeded(7);
    const positions = [];
    for (let i = 0; i < 400; i++) {
      const theta = random() * Math.PI * 2;
      const phi = 0.15 + random() * 0.9;
      positions.push(Math.cos(theta) * Math.sin(phi) * 110, Math.cos(phi) * 110, Math.sin(theta) * Math.sin(phi) * 110);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    return geometry;
  }, []);
  return (
    <group>
      <mesh>
        <sphereGeometry args={[130, 32, 16]} />
        <shaderMaterial vertexShader={SKY_VERTEX} fragmentShader={SKY_FRAGMENT} side={THREE.BackSide} depthWrite={false} fog={false} />
      </mesh>
      <points geometry={stars}>
        <pointsMaterial color="#e6ecff" size={0.25} sizeAttenuation transparent opacity={0.8} toneMapped={false} fog={false} />
      </points>
    </group>
  );
};

const SHELLS = 3;
const SPARKS = 150;
const FIREWORK_COLORS = ["#ff6b6b", "#ffd166", "#7bdff2", "#cdb4db", "#f4a261", "#b8f2a8"];
const BURST_SECONDS = 2.6;

// A few firework shells over the courtyard wall, reused one after another.
const Fireworks = () => {
  const shells = React.useMemo(() => Array.from({length: SHELLS}, () => {
    const directions = new Float32Array(SPARKS * 3);
    for (let i = 0; i < SPARKS; i++) {
      const direction = new THREE.Vector3().randomDirection().multiplyScalar(0.75 + Math.random() * 0.25);
      directions.set([direction.x, direction.y, direction.z], i * 3);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(SPARKS * 3), 3));
    const material = new THREE.PointsMaterial({size: 0.55, sizeAttenuation: true, transparent: true, opacity: 0, depthWrite: false,
      blending: THREE.AdditiveBlending, toneMapped: false, fog: false});
    return {directions, geometry, material, start: -100, origin: new THREE.Vector3(), radius: 8};
  }), []);
  const next = React.useRef(1.5);

  React.useEffect(() => () => shells.forEach((shell) => {
    shell.geometry.dispose();
    shell.material.dispose();
  }), [shells]);

  useFrame(({clock}) => {
    const now = clock.elapsedTime;
    if (now > next.current) {
      const shell = shells.find((item) => now - item.start > BURST_SECONDS) || shells[0];
      const angle = Math.random() * Math.PI * 2;
      shell.start = now;
      shell.origin.set(Math.sin(angle) * (30 + Math.random() * 12), 24 + Math.random() * 10, -Math.cos(angle) * (30 + Math.random() * 12));
      shell.radius = 6 + Math.random() * 5;
      shell.material.color.set(FIREWORK_COLORS[Math.floor(Math.random() * FIREWORK_COLORS.length)]);
      next.current = now + 1.6 + Math.random() * 3;
      if (getGalleryState().room === "festival") audio.firework();
    }
    shells.forEach((shell) => {
      const t = now - shell.start;
      if (t > BURST_SECONDS) {
        shell.material.opacity = 0;
        return;
      }
      const spread = 1 - Math.exp(-t * 3.2);
      const positions = shell.geometry.attributes.position.array;
      for (let i = 0; i < SPARKS; i++) {
        positions[i * 3] = shell.origin.x + shell.directions[i * 3] * shell.radius * spread;
        positions[i * 3 + 1] = shell.origin.y + shell.directions[i * 3 + 1] * shell.radius * spread - t * t * 0.9;
        positions[i * 3 + 2] = shell.origin.z + shell.directions[i * 3 + 2] * shell.radius * spread;
      }
      shell.geometry.attributes.position.needsUpdate = true;
      shell.material.opacity = Math.max(0, 1 - t / BURST_SECONDS);
    });
  });

  return shells.map((shell, i) => <points key={i} geometry={shell.geometry} material={shell.material} frustumCulled={false} />);
};

// Dark tree tops beyond the wall, so the horizon isn't empty.
const Treeline = () => {
  const mesh = React.useRef();
  const trees = React.useMemo(() => {
    const random = seeded(11);
    return Array.from({length: 60}, (_, i) => {
      const angle = (i / 60) * Math.PI * 2 + random() * 0.05;
      // the widest cone is about 5 m across its base, so keep it clear of the back wall
      const radius = WALL_RADIUS + 6 + random() * 7;
      return {x: Math.sin(angle) * radius, z: -Math.cos(angle) * radius, scale: 0.9 + random() * 0.8};
    });
  }, []);
  React.useLayoutEffect(() => {
    const matrix = new THREE.Matrix4();
    trees.forEach((tree, i) => {
      matrix.compose(new THREE.Vector3(tree.x, 4 * tree.scale, tree.z), new THREE.Quaternion(), new THREE.Vector3(tree.scale, tree.scale, tree.scale));
      mesh.current.setMatrixAt(i, matrix);
    });
    mesh.current.instanceMatrix.needsUpdate = true;
  }, [trees]);
  return (
    <instancedMesh ref={mesh} args={[null, null, trees.length]}>
      <coneGeometry args={[3, 9, 7]} />
      <meshStandardMaterial color="#1b2420" roughness={1} />
    </instancedMesh>
  );
};

// --- the walkway -----------------------------------------------------------------------

const Walkway = () => {
  const paving = React.useMemo(pavingTexture, []);
  const slats = React.useMemo(slatTexture, []);
  const roof = React.useMemo(() => new THREE.LatheGeometry([
    new THREE.Vector2(ROOF.inner, ROOF.innerHeight),
    new THREE.Vector2(ROOF.outer, ROOF.outerHeight),
  ], 96), []);
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]} receiveShadow>
        <ringGeometry args={[GARDEN_RADIUS + 0.2, WALL_RADIUS + 0.4, 128, 1]} />
        <meshStandardMaterial map={paving} roughness={0.9} />
      </mesh>
      {/* the back wall, open to the south for the torii */}
      <mesh position={[0, WALL_HEIGHT / 2, 0]} receiveShadow>
        <cylinderGeometry args={[WALL_RADIUS, WALL_RADIUS, WALL_HEIGHT, 128, 1, true, GATE_HALF_ANGLE, Math.PI * 2 - GATE_HALF_ANGLE * 2]} />
        <meshStandardMaterial color="#2c2622" roughness={0.9} side={THREE.DoubleSide} />
      </mesh>
      {/* roof slats and the beam along its inner edge */}
      <mesh geometry={roof}>
        <meshStandardMaterial map={slats} roughness={0.8} side={THREE.DoubleSide} />
      </mesh>
      <mesh position={[0, ROOF.innerHeight - 0.05, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[ROOF.inner, 0.12, 8, 128]} />
        <meshStandardMaterial color={DARK_WOOD} roughness={0.8} />
      </mesh>
      <mesh position={[0, ROOF.innerHeight - 0.35, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[POST_RADIUS, 0.08, 8, 128]} />
        <meshStandardMaterial color={POST_RED} roughness={0.7} />
      </mesh>
    </group>
  );
};

// Each painting hangs in a tokonoma-style alcove: a warm clay back panel
// following the curve of the wall, a low lacquered base, natural cedar posts,
// and a paper light box under the lintel. Shoji screens fill the wall between.
const ALCOVE = {width: 6.6, bottom: 0.22, top: 3.75, postX: 3.3};
const CLAY = "#7a6450";
const CEDAR = "#8a6a48";
const LACQUER = "#241913";
const PAPER_LIGHT = "#ffe2b8";
// how far the curved wall bows away from a straight line at `x` from the center
const wallSag = (x) => WALL_RADIUS - Math.sqrt(WALL_RADIUS * WALL_RADIUS - x * x);

// The wall light stays inside the alcove: from the paper light box down to the
// base, and narrow enough that its ends do not dip behind the curved panel.
const alcovePool = (placement) => ({
  y: (ALCOVE.top - 0.12 + ALCOVE.bottom) / 2 - placement.position[1],
  height: ALCOVE.top - 0.12 - ALCOVE.bottom,
  width: ALCOVE.postX * 2 - 1.4,
  spread: 1.7,
});

const Alcove = ({angle}) => {
  const half = ALCOVE.width / 2 / WALL_RADIUS;
  const front = wallSag(ALCOVE.postX) + 0.1;
  return (
    <group>
      {/* the clay panel, just in front of the wall and behind the painting */}
      <mesh position={[0, (ALCOVE.bottom + ALCOVE.top) / 2, 0]}>
        <cylinderGeometry args={[WALL_RADIUS - 0.02, WALL_RADIUS - 0.02, ALCOVE.top - ALCOVE.bottom, 32, 1, true, Math.PI - angle - half, half * 2]} />
        <meshStandardMaterial color={CLAY} roughness={1} side={THREE.BackSide} />
      </mesh>
      <OnRing angle={angle} radius={WALL_RADIUS}>
        <Box position={[0, ALCOVE.bottom / 2, front / 2]} size={[ALCOVE.width + 0.2, ALCOVE.bottom, front]} color={LACQUER} roughness={0.35} />
        {[-1, 1].map((side) => (
          <Box key={side} position={[side * ALCOVE.postX, (ALCOVE.bottom + ALCOVE.top) / 2, front]} size={[0.12, ALCOVE.top - ALCOVE.bottom, 0.12]} color={CEDAR} roughness={0.7} />
        ))}
        <Box position={[0, ALCOVE.top + 0.07, front]} size={[ALCOVE.width + 0.4, 0.14, 0.16]} color={DARK_WOOD} roughness={0.7} />
        {/* paper light box: a soft warm glow over the painting */}
        <mesh position={[0, ALCOVE.top - 0.1, front]}>
          <boxGeometry args={[ALCOVE.width - 0.3, 0.14, 0.12]} />
          <meshBasicMaterial color={PAPER_LIGHT} toneMapped={false} />
        </mesh>
      </OnRing>
    </group>
  );
};

const WallDressing = () => {
  const shoji = React.useMemo(shojiTexture, []);
  const slotAngles = Object.values(SLOT_ANGLES).sort((a, b) => a - b);
  const between = slotAngles.slice(0, -1).map((angle, i) => (angle + slotAngles[i + 1]) / 2);
  return (
    <group>
      {between.map((angle) => (
        <OnRing key={angle} angle={angle} radius={WALL_RADIUS - 0.06} y={1.7}>
          <mesh>
            <planeGeometry args={[2.4, 3.1]} />
            <meshBasicMaterial map={shoji} toneMapped={false} />
          </mesh>
        </OnRing>
      ))}
      {slotAngles.map((angle) => <Alcove key={angle} angle={angle} />)}
    </group>
  );
};

// Posts in vermilion on stone footings, with a boat-shaped bracket under the roof beam.
const WalkwayPosts = ({nodes}) => {
  const mesh = React.useRef();
  React.useLayoutEffect(() => {
    const matrix = new THREE.Matrix4();
    const turn = new THREE.Quaternion();
    POST_ANGLES.forEach((angle, i) => {
      const [x, z] = ringPoint(angle, POST_RADIUS);
      turn.setFromAxisAngle(UP, -angle);
      mesh.current.setMatrixAt(i, matrix.compose(new THREE.Vector3(x, 0, z), turn, ONE));
    });
    mesh.current.instanceMatrix.needsUpdate = true;
  }, []);
  return <instancedMesh ref={mesh} args={[nodes.WalkwayPost.geometry, nodes.WalkwayPost.material, POST_ANGLES.length]} castShadow />;
};

// Paper lanterns (提灯) hanging between the posts, lit from inside.
const Chochin = ({nodes}) => {
  const paper = React.useMemo(chochinTexture, []);
  return POST_ANGLES.filter((_, i) => i % 2).map((angle) => {
    const [x, z] = ringPoint(angle + 0.17, WALKWAY_MID);
    return (
      <group key={angle} position={[x, 4.05, z]} rotation={[0, -angle, 0]}>
        <mesh geometry={nodes.ChochinPaper.geometry}>
          <meshBasicMaterial map={paper} color="#ffc98a" toneMapped={false} side={THREE.DoubleSide} />
        </mesh>
        <mesh geometry={nodes.ChochinFrame.geometry} material={nodes.ChochinFrame.material} />
        <mesh position={[0, 0.62, 0]}>
          <cylinderGeometry args={[0.006, 0.006, 0.5, 4]} />
          <meshBasicMaterial color="#1a1412" />
        </mesh>
      </group>
    );
  });
};

// Benches (縁台) under red felt, between the posts along the garden edge.
const Benches = ({nodes}) => BENCH_ANGLES.map((angle) => (
  <OnRing key={angle} angle={angle} radius={BENCH_RADIUS}>
    <mesh geometry={nodes.Engidai.geometry} material={nodes.Engidai.material} castShadow receiveShadow />
  </OnRing>
));

// A myōjin torii (明神鳥居): leaning pillars on black sleeves, a through tie beam,
// and swept-up top beams under a verdigris copper cap. Turned so its plaque
// faces into the garden.
const Torii = ({nodes}) => {
  const [x, z] = TORII.center;
  return <mesh geometry={nodes.Torii.geometry} material={nodes.Torii.material} position={[x, 0, z]} rotation={[0, Math.PI, 0]} castShadow />;
};

// --- the garden --------------------------------------------------------------------------

const ROCK_MODELS = ["RockBoulder", "RockStanding", "RockFlat"];

const Garden = ({nodes}) => {
  const gravel = React.useMemo(gravelTexture, []);
  const {moss, rocks, lanterns} = GARDEN_STONES;
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]} receiveShadow>
        <circleGeometry args={[GARDEN_RADIUS, 128]} />
        <meshStandardMaterial map={gravel} roughness={1} />
      </mesh>
      {/* stone curb */}
      <mesh position={[0, 0.14, 0]}>
        <cylinderGeometry args={[GARDEN_RADIUS + 0.2, GARDEN_RADIUS + 0.2, 0.28, 128, 1, true]} />
        <meshStandardMaterial color="#77716a" roughness={0.9} side={THREE.DoubleSide} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.28, 0]}>
        <ringGeometry args={[GARDEN_RADIUS, GARDEN_RADIUS + 0.2, 128]} />
        <meshStandardMaterial color="#8d867d" roughness={0.9} />
      </mesh>
      {moss.map((item, i) => (
        <mesh key={i} geometry={nodes.MossMound.geometry} material={nodes.MossMound.material}
          position={[item.position[0], 0.01, item.position[1]]} rotation={[0, item.rotation, 0]} scale={item.scale} receiveShadow />
      ))}
      {rocks.map((item, i) => {
        const model = nodes[ROCK_MODELS[i % ROCK_MODELS.length]];
        return (
          <mesh key={i} geometry={model.geometry} material={model.material}
            position={[item.position[0], 0, item.position[1]]} rotation={[0, item.rotation, 0]} scale={item.scale} castShadow />
        );
      })}
      {lanterns.map((lantern, i) => (
        <StoneLantern key={i} nodes={nodes} position={[lantern.position[0], 0, lantern.position[1]]} rotation={lantern.rotation} />
      ))}
    </group>
  );
};

// 春日燈籠: a hexagonal granite lantern, moss on its upward faces, lit through two windows.
const StoneLantern = ({nodes, position, rotation = 0}) => (
  <group position={position} rotation={[0, rotation, 0]}>
    <mesh geometry={nodes.Lantern.geometry} material={nodes.Lantern.material} castShadow />
    <mesh geometry={nodes.LanternGlow.geometry}>
      <meshBasicMaterial color="#ffcf7a" toneMapped={false} side={THREE.DoubleSide} />
    </mesh>
  </group>
);

// the bamboo model's height (blender/festival.py BAMBOO_HEIGHT) and base radius
const BAMBOO_MODEL = {height: 10, radius: 0.08};

const Bamboo = ({nodes}) => {
  const mesh = React.useRef();
  const stalks = React.useMemo(() => {
    const random = seeded(31);
    const list = [];
    while (list.length < 90) {
      const angle = random() * Math.PI * 2;
      const radius = BAMBOO.inner + random() * (BAMBOO.outer - BAMBOO.inner);
      // keep a clear view from the gate to the tree
      if (Math.abs(Math.atan2(Math.sin(angle - Math.PI), Math.cos(angle - Math.PI))) < 0.22) continue;
      list.push({position: ringPoint(angle, radius), height: 7 + random() * 5, radius: 0.06 + random() * 0.05, tint: random(), turn: random() * Math.PI * 2});
    }
    return list;
  }, []);
  React.useLayoutEffect(() => {
    const matrix = new THREE.Matrix4();
    const turn = new THREE.Quaternion();
    const color = new THREE.Color();
    stalks.forEach((stalk, i) => {
      const thickness = stalk.radius / BAMBOO_MODEL.radius;
      turn.setFromAxisAngle(UP, stalk.turn);
      matrix.compose(new THREE.Vector3(stalk.position[0], 0, stalk.position[1]), turn,
          new THREE.Vector3(thickness, stalk.height / BAMBOO_MODEL.height, thickness));
      mesh.current.setMatrixAt(i, matrix);
      // older culms are paler and yellower
      mesh.current.setColorAt(i, color.setHSL(0.2 + stalk.tint * 0.06, 0.12, 0.82 + stalk.tint * 0.18));
    });
    mesh.current.instanceMatrix.needsUpdate = true;
    mesh.current.instanceColor.needsUpdate = true;
  }, [stalks]);
  return <instancedMesh ref={mesh} args={[nodes.Bamboo.geometry, nodes.Bamboo.material, stalks.length]} castShadow />;
};

// A cherry in full bloom (櫻): a short trunk splitting into arching limbs that fork
// down to fine drooping twigs, with tufts of blossom cards all along them, each card
// a painted cluster of flowers (blender/festival.py), and petals drifting down.
const PETALS = 180;
// where petals fall: around and under the crown
const PETAL_SPREAD = 5.8;
const PETAL_TOP = 7.6;
// The blossom atlas's side in texels. Far away, mipmapping averages each card's
// flowers with the gaps between them, so alpha sinks under the cutoff and the crown
// thins out; scaling alpha up with the mip level keeps it as full as it is close up.
const ATLAS_SIZE = 1024;
const MIP_ALPHA = 0.32;

const keepCoverage = (shader) => {
  shader.fragmentShader = shader.fragmentShader.replace("#include <alphatest_fragment>", `
    vec2 texel = vMapUv * ${ATLAS_SIZE.toFixed(1)};
    float mip = max(0.0, 0.5 * log2(max(dot(dFdx(texel), dFdx(texel)), dot(dFdy(texel), dFdy(texel)))));
    diffuseColor.a *= 1.0 + mip * ${MIP_ALPHA.toFixed(2)};
    #include <alphatest_fragment>`);
};

const CherryTree = ({nodes}) => {
  const blossoms = React.useMemo(() => {
    const material = nodes.CherryBlossoms.material.clone();
    // the file marks the cards as blended, which loads them without depth writes:
    // cut out instead, and write depth, or the sky drawn after paints over them
    material.transparent = false;
    material.depthWrite = true;
    material.alphaTest = 0.5;
    material.side = THREE.DoubleSide;
    material.emissive = new THREE.Color("#ffb7cf");
    material.emissiveMap = material.map;
    material.emissiveIntensity = 0.16;
    material.onBeforeCompile = keepCoverage;
    material.customProgramCacheKey = () => "blossom-coverage";
    return material;
  }, [nodes]);
  React.useEffect(() => () => blossoms.dispose(), [blossoms]);
  return (
    <group position={[TREE.center[0], 0, TREE.center[1]]} scale={TREE.scale}>
      <mesh geometry={nodes.CherryTree.geometry} material={nodes.CherryTree.material} castShadow />
      <mesh geometry={nodes.CherryBlossoms.geometry} material={blossoms} />
    </group>
  );
};

const FallingPetals = () => {
  const mesh = React.useRef();
  const dummy = React.useMemo(() => new THREE.Object3D(), []);
  const petals = React.useMemo(() => {
    const random = seeded(83);
    return Array.from({length: PETALS}, () => ({
      angle: random() * Math.PI * 2,
      radius: Math.sqrt(random()) * PETAL_SPREAD,
      height: random() * PETAL_TOP,
      fall: 0.35 + random() * 0.35,
      phase: random() * Math.PI * 2,
    }));
  }, []);
  useFrame(({clock}, delta) => {
    const dt = Math.min(delta, 0.1);
    const time = clock.elapsedTime;
    petals.forEach((petal, i) => {
      petal.height -= petal.fall * dt;
      if (petal.height < 0) petal.height = PETAL_TOP;
      const sway = Math.sin(time * 0.9 + petal.phase) * 0.5;
      dummy.position.set(
          TREE.center[0] + Math.cos(petal.angle + time * 0.03) * petal.radius + sway,
          petal.height,
          TREE.center[1] + Math.sin(petal.angle + time * 0.03) * petal.radius + Math.cos(time * 0.7 + petal.phase) * 0.3,
      );
      dummy.rotation.set(time * 1.7 + petal.phase, petal.phase + time * 0.8, time * 1.1);
      dummy.updateMatrix();
      mesh.current.setMatrixAt(i, dummy.matrix);
    });
    mesh.current.instanceMatrix.needsUpdate = true;
  });
  return (
    <instancedMesh ref={mesh} args={[null, null, PETALS]} frustumCulled={false}>
      <circleGeometry args={[0.045, 5]} />
      <meshBasicMaterial color="#ffc8da" side={THREE.DoubleSide} transparent opacity={0.9} depthWrite={false} />
    </instancedMesh>
  );
};

const UMBRELLA_COLORS = [
  ["#c8323c", "#f3e6d2"], ["#f2c14e", "#f7e3b0"], ["#e7848f", "#f6d5d8"],
  ["#c8323c", "#c8323c", "#f3e6d2"], ["#f3e6d2", "#e9b872"], ["#e06c4f", "#f3e6d2"],
];

// Paper umbrellas (和傘) floating over the garden, turning slowly: pleated paper
// over bamboo ribs, the stretchers and thread ring visible from below.
const Umbrellas = ({nodes}) => {
  const group = React.useRef();
  const umbrellas = React.useMemo(() => {
    const random = seeded(59);
    return Array.from({length: 10}, (_, i) => {
      const angle = (i / 10) * Math.PI * 2 + random() * 0.3;
      // outside the cherry's crown
      const radius = 5.2 + random() * 3.8;
      return {
        position: [...ringPoint(angle, radius)], height: 5.4 + random() * 2.4, size: 1.2 + random() * 0.7,
        tilt: [(random() - 0.5) * 0.5, 0, (random() - 0.5) * 0.5], texture: wagasaTexture(UMBRELLA_COLORS[i % UMBRELLA_COLORS.length]), phase: random() * 6,
      };
    });
  }, []);
  useFrame(({clock}) => {
    const time = clock.elapsedTime;
    group.current.children.forEach((child, i) => {
      const umbrella = umbrellas[i];
      child.position.y = umbrella.height + Math.sin(time * 0.5 + umbrella.phase) * 0.25;
      child.rotation.y = time * 0.08 + umbrella.phase;
    });
  });
  return (
    <group ref={group}>
      {umbrellas.map((umbrella, i) => (
        <group key={i} position={[umbrella.position[0], umbrella.height, umbrella.position[1]]}>
          <group rotation={umbrella.tilt} scale={umbrella.size}>
            <mesh geometry={nodes.WagasaCanopy.geometry}>
              <meshStandardMaterial map={umbrella.texture} emissive="#ffffff" emissiveMap={umbrella.texture} emissiveIntensity={0.18}
                roughness={0.85} side={THREE.DoubleSide} />
            </mesh>
            <mesh geometry={nodes.WagasaFrame.geometry} material={nodes.WagasaFrame.material} />
          </group>
        </group>
      ))}
    </group>
  );
};

// The props come from one file, loaded after the room's shell is already on screen.
const FestivalProps = () => {
  const nodes = useProps(FESTIVAL_PROPS);
  return (
    <group>
      <WalkwayPosts nodes={nodes} />
      <Chochin nodes={nodes} />
      <Benches nodes={nodes} />
      <Torii nodes={nodes} />
      <Garden nodes={nodes} />
      <Bamboo nodes={nodes} />
      <Umbrellas nodes={nodes} />
      <CherryTree nodes={nodes} />
      <FallingPetals />
    </group>
  );
};

// Warm evening light: the lanterns along the walkway and a glow under the tree.
const FestivalLights = () => (
  <group>
    <hemisphereLight args={["#f6b48a", "#3a2a2a", 0.6]} />
    <directionalLight position={[-20, 9, 18]} color="#ffb27a" intensity={0.9} />
    <pointLight position={[0, 2.5, 0]} color="#ffc3d0" intensity={22} distance={14} decay={1.6} />
    {[45, 135, 225, 315].map((degrees) => {
      const [x, z] = ringPoint((degrees * Math.PI) / 180, WALKWAY_MID);
      return <pointLight key={degrees} position={[x, 3.1, z]} color="#ffb36b" intensity={14} distance={13} decay={1.6} />;
    })}
  </group>
);

const Festival = () => {
  const room = useGalleryStore((state) => state.exhibition.rooms.festival);
  const {t} = useTranslation("gallery");

  React.useEffect(() => {
    getGalleryState().set({focusedId: null});
  }, []);

  return (
    <group>
      <Sky />
      <Fireworks />
      <Treeline />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <planeGeometry args={[200, 200]} />
        <meshStandardMaterial color="#2a2620" roughness={1} />
      </mesh>
      <Walkway />
      <WallDressing />
      <React.Suspense fallback={null}>
        <FestivalProps />
      </React.Suspense>
      <FestivalLights />
      <Portal placement={PORTAL} colors={["#7a2a3b", "#ffb36b"]} label={t("portal.backToMain")} />
      <React.Suspense fallback={null}>
        {room.artworks.map(({artwork, placement}) => (
          <Painting key={artwork.id} artwork={artwork} placement={placement} poolBounds={alcovePool(placement)} />
        ))}
      </React.Suspense>
    </group>
  );
};

export default Festival;
