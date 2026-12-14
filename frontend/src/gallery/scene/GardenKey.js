/* eslint-disable react/no-unknown-property, react/prop-types */
import * as React from "react";
import * as THREE from "three";
import {useFrame} from "@react-three/fiber";
import {useGalleryStore} from "../store";
import {markActive} from "../runtime";
import {GARDEN, useProps} from "../models";
import {CHEST, ROPE, CORRIDOR} from "../layout/mainHall";

// The garden's lock and key: a chest hidden behind the stairs that holds the key,
// and the velvet rope across the door that it opens (see actions.openGarden).

// how far the lid swings back once opened, in radians
const LID_OPEN = -1.95;

const glowTexture = () => {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 128;
  const ctx = canvas.getContext("2d");
  const gradient = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  gradient.addColorStop(0, "rgba(255,240,190,1)");
  gradient.addColorStop(0.25, "rgba(255,205,110,0.55)");
  gradient.addColorStop(1, "rgba(255,180,80,0)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 128, 128);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
};

const ChestModel = () => {
  const nodes = useProps(GARDEN);
  const open = useGalleryStore((state) => state.gardenOpen);
  const lid = React.useRef();
  const glow = React.useRef();
  const texture = React.useMemo(glowTexture, []);
  React.useEffect(() => () => texture.dispose(), [texture]);
  // the lid's angle, and when it was opened in this visit (for the burst of light)
  const local = React.useRef({angle: open ? LID_OPEN : 0, openedAt: null});

  useFrame(({clock}, delta) => {
    const l = local.current;
    const time = clock.elapsedTime;
    if (open && l.openedAt === null && l.angle > LID_OPEN + 0.01) l.openedAt = time;
    const target = open ? LID_OPEN : 0;
    if (Math.abs(l.angle - target) > 0.002) {
      l.angle += (target - l.angle) * (1 - Math.exp(-Math.min(delta, 0.1) * 3.5));
      markActive(200);
    }
    lid.current.rotation.x = l.angle;
    // closed, a soft glint pulses over the lock to catch the eye; opening, light
    // spills out of it and fades
    const sprite = glow.current;
    if (!open) {
      const pulse = 0.5 + 0.5 * Math.sin(time * 2.4);
      sprite.visible = true;
      sprite.scale.setScalar(0.45 + pulse * 0.25);
      sprite.material.opacity = 0.35 + pulse * 0.4;
      sprite.position.set(0, 0.42, 0.2);
    } else if (l.openedAt !== null && time - l.openedAt < 2.2) {
      const t = (time - l.openedAt) / 2.2;
      sprite.visible = true;
      sprite.scale.setScalar(0.6 + t * 2.6);
      sprite.material.opacity = Math.sin(Math.min(1, t * 3) * Math.PI / 2) * (1 - t);
      sprite.position.set(0, 0.45 + t * 0.6, 0);
      markActive(200);
    } else {
      sprite.visible = false;
    }
  });

  return (
    <group position={[CHEST.position[0], 0, CHEST.position[1]]} rotation={[0, CHEST.rotationY, 0]}>
      <mesh geometry={nodes.Chest.geometry} material={nodes.Chest.material} />
      <group ref={lid} position={CHEST.hinge}>
        <mesh geometry={nodes.ChestLid.geometry} material={nodes.ChestLid.material} />
      </group>
      <sprite ref={glow}>
        <spriteMaterial map={texture} transparent depthWrite={false} blending={THREE.AdditiveBlending} toneMapped={false} />
      </sprite>
    </group>
  );
};

export const GardenChest = () => (
  <React.Suspense fallback={null}>
    <ChestModel />
  </React.Suspense>
);

// Two brass posts and a sagging velvet rope; once the garden opens the rope is
// unhooked and the posts are set aside against the walls.
const POST_HEIGHT = 0.95;
const PARKED_X = CORRIDOR.halfWidth - CORRIDOR.pilasterDepth - 0.55;

const ropeGeometry = () => {
  const half = ROPE.halfWidth - 0.04;
  const points = Array.from({length: 13}, (_, i) => {
    const t = i / 12;
    const x = -half + 2 * half * t;
    return new THREE.Vector3(x, POST_HEIGHT - 0.06 - 0.24 * (1 - (2 * t - 1) ** 2), 0);
  });
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 48, 0.024, 8, false);
};

const Post = ({material}) => (
  <group>
    <mesh position={[0, 0.02, 0]} material={material}>
      <cylinderGeometry args={[0.15, 0.17, 0.04, 24]} />
    </mesh>
    <mesh position={[0, POST_HEIGHT / 2, 0]} material={material}>
      <cylinderGeometry args={[0.022, 0.028, POST_HEIGHT, 12]} />
    </mesh>
    <mesh position={[0, POST_HEIGHT + 0.03, 0]} material={material}>
      <sphereGeometry args={[0.05, 16, 12]} />
    </mesh>
  </group>
);

export const RopeBarrier = () => {
  const open = useGalleryStore((state) => state.gardenOpen);
  const rope = React.useMemo(ropeGeometry, []);
  React.useEffect(() => () => rope.dispose(), [rope]);
  const brass = React.useMemo(() => new THREE.MeshStandardMaterial({color: "#c9a24f", metalness: 1, roughness: 0.3}), []);
  const velvet = React.useMemo(() => new THREE.MeshStandardMaterial({color: "#7a1220", roughness: 0.92, transparent: true}), []);
  React.useEffect(() => () => {
    brass.dispose();
    velvet.dispose();
  }, [brass, velvet]);
  const posts = [React.useRef(), React.useRef()];
  const ropeMesh = React.useRef();
  const local = React.useRef({x: open ? PARKED_X : ROPE.halfWidth, fade: open ? 0 : 1});

  useFrame((_, delta) => {
    const l = local.current;
    const dt = Math.min(delta, 0.1);
    const fade = open ? Math.max(0, l.fade - dt * 2.5) : 1;
    // the posts move aside once the rope is off
    const x = open && fade === 0 ? l.x + (PARKED_X - l.x) * (1 - Math.exp(-dt * 3)) : l.x;
    if (fade !== l.fade || Math.abs(x - l.x) > 1e-4) markActive(200);
    l.fade = fade;
    l.x = x;
    velvet.opacity = fade;
    ropeMesh.current.visible = fade > 0;
    posts[0].current.position.x = -x;
    posts[1].current.position.x = x;
  });

  return (
    <group position={[0, 0, ROPE.z]}>
      {posts.map((ref, i) => (
        <group key={i} ref={ref}>
          <Post material={brass} />
        </group>
      ))}
      <mesh ref={ropeMesh} geometry={rope} material={velvet} />
    </group>
  );
};
