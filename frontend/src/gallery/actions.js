// Imperative actions shared by the keyboard handler, the overlay UI and the scene.
import {runtime, markActive} from "./runtime";
import {getGalleryState} from "./store";
import audio from "./audio/AudioEngine";

const FADE_MS = 380;
const PORTAL_MS = 950;

export const requestInteract = () => {
  runtime.interactRequested = true;
  markActive();
};

// The chest's key opens the garden door for good.
export const openGarden = () => {
  const state = getGalleryState();
  if (state.gardenOpen) return;
  state.set({gardenOpen: true, notice: {label: "notice.gardenOpen", at: Date.now()}});
  audio.unlock();
  markActive(3000);
};

export const openDetail = (id) => {
  const state = getGalleryState();
  state.set({detailId: id, hoveredId: null});
  state.markVisited(id);
  audio.click();
};

// Fade the screen out, run `midway` while it is hidden, then fade back in.
// `label` is shown as is, or {room: id} to show that room's translated name.
export const fadeTransition = (label, midway, kind = "fade") => {
  if (getGalleryState().transition) return;
  getGalleryState().set({transition: {kind, label}});
  markActive(3000);
  setTimeout(() => {
    midway();
    markActive(2000);
    setTimeout(() => getGalleryState().set({transition: null}), kind === "portal" ? 650 : 320);
  }, kind === "portal" ? PORTAL_MS : FADE_MS);
};

// Face the painting: the opposite of the direction it faces.
const headingToward = (normal) => Math.atan2(-normal[0], -normal[1]);

export const travelToArtwork = (roomId, artworkId) => {
  const entry = getGalleryState().exhibition.rooms[roomId].artworks.find((item) => item.artwork.id === artworkId);
  if (!entry) return;
  getGalleryState().set({mapOpen: false});
  fadeTransition(entry.artwork.title, () => {
    const state = getGalleryState();
    if (state.room !== roomId) state.set({room: roomId});
    runtime.player.seat = null;
    // a room whose pieces move says where to stand right now
    const {viewingPose} = state.exhibition.rooms[roomId].layout;
    runtime.teleport = viewingPose ? viewingPose(entry) : {position: entry.spot, heading: headingToward(entry.placement.normal)};
  });
};

// `arrival` ({position, heading, height?}) overrides the room's usual spawn point.
export const enterPortal = (target, arrival) => {
  if (getGalleryState().transition) return;
  audio.whoosh();
  const {spawn: roomSpawn} = getGalleryState().exhibition.rooms[target];
  const spawn = arrival || roomSpawn;
  fadeTransition({room: target}, () => {
    getGalleryState().set({room: target, focusedId: null, prompt: null, hoveredId: null});
    runtime.player.seat = null;
    runtime.teleport = {position: spawn.position, heading: spawn.heading, height: spawn.height};
    runtime.spawnedAt = performance.now();
  }, "portal");
};

export const startIntro = () => {
  audio.start();
  runtime.introStartedAt = performance.now();
  // the mascot materialises at the entrance a little after the camera starts moving
  runtime.spawnedAt = performance.now() + 2600;
  getGalleryState().set({phase: "intro"});
  markActive(8000);
  // wave hello once the mascot has appeared
  setTimeout(() => {
    runtime.player.emote = "Wave";
    markActive();
  }, 3600);
  setTimeout(() => {
    if (getGalleryState().phase === "intro") getGalleryState().set({phase: "explore"});
  }, 6200);
};

export const skipIntro = () => {
  runtime.spawnedAt = Math.min(runtime.spawnedAt, performance.now() - 2000);
  getGalleryState().set({phase: "explore"});
  markActive(2000);
};
