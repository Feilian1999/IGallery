import * as React from "react";
import * as THREE from "three";
import {useGLTF} from "@react-three/drei";

// Sculpted, textured props built in Blender by blender/build_models.py. Each
// mesh comes with its own baked material (color with ambient occlusion,
// metallic-roughness and a normal map).
export const GALLERY_PROPS = `${process.env.PUBLIC_URL}/models/gallery-props.glb`;
// the main hall's vaulted corridor (blender/corridor.py)
export const CORRIDOR = `${process.env.PUBLIC_URL}/models/corridor.glb`;
// the garden outside the main hall's door, and the chest with its key (blender/garden.py)
export const GARDEN = `${process.env.PUBLIC_URL}/models/garden.glb`;
export const FESTIVAL_PROPS = `${process.env.PUBLIC_URL}/models/festival-props.glb`;

/**
 * The meshes of a props file, by object name. Suspends until loaded.
 * @param {string} url one of the props files above
 * @return {Object<string, THREE.Mesh>} nodes
 */
export const useProps = (url) => useGLTF(url).nodes;

export const preloadProps = (url) => useGLTF.preload(url);

/**
 * A copy of a baked material with its color multiplied by `color` (the
 * textures are neutral where the scene tints them per theme or season).
 * @param {THREE.Material} material the baked material
 * @param {string} color CSS color to multiply in
 * @param {Object} options other material properties to set
 * @return {THREE.Material} material
 */
export const useTinted = (material, color, options) => {
  const key = options ? JSON.stringify(options) : "";
  const tinted = React.useMemo(() => {
    const copy = material.clone();
    copy.color.set(color);
    if (options) Object.assign(copy, options);
    return copy;
  }, [material, color, key]);
  React.useEffect(() => () => tinted.dispose(), [tinted]);
  return tinted;
};

const repeats = new WeakMap();

/**
 * A shared copy of a material whose textures repeat `count` times along u,
 * for mouldings stretched to different lengths.
 * @param {THREE.Material} material the baked material
 * @param {number} count repeats along u
 * @return {THREE.Material} material
 */
export const repeatedAlongU = (material, count) => {
  if (!repeats.has(material)) repeats.set(material, new Map());
  const cache = repeats.get(material);
  if (!cache.has(count)) {
    const copy = material.clone();
    ["map", "normalMap", "roughnessMap", "metalnessMap", "aoMap"].forEach((slot) => {
      if (!copy[slot]) return;
      const texture = copy[slot].clone();
      texture.wrapS = THREE.RepeatWrapping;
      texture.repeat.set(count, 1);
      texture.needsUpdate = true;
      copy[slot] = texture;
    });
    cache.set(count, copy);
  }
  return cache.get(count);
};
