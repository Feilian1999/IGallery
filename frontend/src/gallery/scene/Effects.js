import * as React from "react";
import * as THREE from "three";
import {useFrame} from "@react-three/fiber";
import {EffectComposer, N8AO, Bloom, DepthOfField, Vignette, SMAA} from "@react-three/postprocessing";
import {useGalleryStore, getGalleryState} from "../store";
import {runtime} from "../runtime";

const FOCUS_RANGE = {explore: 1.6, photo: 1.2};
// Screen-space occlusion, unless a room's layout asks for less (one whose models have it baked in).
const SCREEN_AO = {radius: 1.2, intensity: 3.5};

// Post-processing: ambient occlusion (soft contact shadows in corners and under
// furniture) on high quality, bloom for the light strips and glows, vignette, and
// depth of field while looking at a painting or in photo mode. Skipped on low quality.
const Effects = () => {
  const quality = useGalleryStore((state) => state.resolvedQuality());
  const focusedId = useGalleryStore((state) => state.focusedId);
  const mode = useGalleryStore((state) => state.mode);
  const photoDepth = useGalleryStore((state) => state.photo.depthOfField);
  const ao = useGalleryStore((state) => state.exhibition.rooms[state.room].layout.SCREEN_AO) || SCREEN_AO;
  const depth = React.useRef();
  const subject = React.useMemo(() => new THREE.Vector3(), []);

  // rooms that leave the camera alone when a piece is looked at don't pull focus either
  const focusZoom = useGalleryStore((state) => state.exhibition.rooms[state.room].layout.FOCUS_ZOOM !== false);
  const depthOfField = (mode === "photo" && photoDepth) || (mode === "explore" && focusedId && focusZoom && quality === "high");

  // keep the subject exactly on the focal plane as the camera moves
  useFrame(({camera}) => {
    const effect = depth.current;
    if (!effect) return;
    const state = getGalleryState();
    const room = state.exhibition.rooms[state.room];
    const entry = state.focusedId && room.layout.FOCUS_ZOOM !== false && room.artworks.find((item) => item.artwork.id === state.focusedId);
    if (state.mode === "photo" || !entry) subject.set(runtime.player.position.x, 1.1, runtime.player.position.z);
    else subject.fromArray(entry.placement.position);
    effect.cocMaterial.worldFocusDistance = camera.position.distanceTo(subject);
    effect.cocMaterial.worldFocusRange = FOCUS_RANGE[state.mode] || FOCUS_RANGE.explore;
  });

  if (quality === "low") return null;

  return (
    // No MSAA: blitting a multisampled depth buffer for depth of field fails on some
    // GPUs (GL_INVALID_OPERATION every frame). SMAA handles anti-aliasing instead.
    <EffectComposer multisampling={0}>
      {quality === "high" && <N8AO aoRadius={ao.radius} distanceFalloff={1} intensity={ao.intensity} quality="medium" halfRes />}
      <Bloom mipmapBlur intensity={0.5} luminanceThreshold={0.85} luminanceSmoothing={0.2} />
      {depthOfField && <DepthOfField ref={depth} worldFocusDistance={4} worldFocusRange={1.6} bokehScale={mode === "photo" ? 5 : 3} height={540} />}
      <Vignette offset={0.28} darkness={0.55} />
      {quality === "high" && <SMAA />}
    </EffectComposer>
  );
};

export default Effects;
