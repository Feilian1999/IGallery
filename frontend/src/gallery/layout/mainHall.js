import {placeOn, viewingSpot, capsule, boxCapsule, slab} from "./geometry";

// The main hall is a barrel-vaulted corridor (meters, +x east, +z south), modelled
// in blender/corridor.py; the numbers here must match it.
//
//        north wall: portal at the top of the stairs
//      ┌──────┬────────┬──────┐
//   n2 ▯      │ stairs │      ▯ e1     bay 4
//   n1 ▯                      ▯ n3     bay 3
//  bench ▯        (●)         ▯ bench  bay 2: the floating piece, gate to the festival
//   s2 ▯                      ▯ s1     bay 1
//   w1 ▯                      ▯ graffiti   bay 0
//      └───────── door ───────┘
//        south wall: the entrance, with a lunette window above
//
// Out of the door lies a walled formal garden (GARDEN below), closed by a rope
// until the visitor finds the chest tucked behind the stairs.
export const CORRIDOR = {
  halfWidth: 4,
  bayLength: 6.6,
  bayCount: 5,
  // the cornice's top, where the vault springs, and how far the vault rises above it
  spring: 4.8,
  rise: 2.2,
  nicheDepth: 0.4,
  nicheWidth: 5,
  nicheBottom: 0.3,
  nicheTop: 3.9,
  // how far the pilasters stand out from the wall
  pilasterDepth: 0.2,
};
CORRIDOR.length = CORRIDOR.bayLength * CORRIDOR.bayCount;
const HALF_LENGTH = CORRIDOR.length / 2;
const {halfWidth: HALF_WIDTH} = CORRIDOR;
const NICHE_BACK = HALF_WIDTH + CORRIDOR.nicheDepth;

export const WALL_HEIGHT = CORRIDOR.spring;
export const BAY_CENTERS = Array.from({length: CORRIDOR.bayCount}, (_, i) => HALF_LENGTH - CORRIDOR.bayLength * (i + 0.5));

// Floor outline, for the maps.
export const BOUNDARY = [[-HALF_WIDTH, HALF_LENGTH], [HALF_WIDTH, HALF_LENGTH], [HALF_WIDTH, -HALF_LENGTH], [-HALF_WIDTH, -HALF_LENGTH]];

// The entrance wall: a door, and a half-elliptical lunette window in the vault's end.
export const SOUTH_WALL = {
  z: HALF_LENGTH,
  thickness: 0.4,
  door: {from: -1.5, to: 1.5, top: 3.4},
  window: {from: -3.4, to: 3.4, bottom: 5, top: 6.75},
};

// Each niche, by bay (0 at the entrance) and side (1 east, -1 west), and what it holds.
const NICHE_USE = {
  "0:-1": "w1", "0:1": "graffiti",
  "1:-1": "s2", "1:1": "s1",
  "2:-1": "bench", "2:1": "bench",
  "3:-1": "n1", "3:1": "n3",
  "4:-1": "n2", "4:1": "e1",
};
export const NICHES = BAY_CENTERS.flatMap((z, bay) => [-1, 1].map((side) => ({
  bay, side, z,
  use: NICHE_USE[`${bay}:${side}`],
  // the niche back's center, and the way it faces
  point: [side * NICHE_BACK, z],
  normal: [-side, 0],
})));

// A painting hangs a little left of the niche's center (as the visitor faces it),
// so it and the label that opens beside it on the right fit inside together.
const LABEL_ROOM = 0.55;
const HANG_OFFSET = 0.06;
const nicheSlot = ({point, normal}) => {
  const placement = placeOn(point, normal, HANG_OFFSET);
  placement.position[0] -= normal[1] * LABEL_ROOM;
  placement.position[2] += normal[0] * LABEL_ROOM;
  return placement;
};

// Where each wall slot is. Which artwork hangs in a slot is decided in the admin page.
export const SLOT_PLACEMENTS = Object.fromEntries(NICHES.filter((niche) => /^[nsew]\d$/.test(niche.use))
    .map((niche) => [niche.use, nicheSlot(niche)]));

// The light from each niche's concealed lamp stays inside the niche
// (relative to the painting's center; see Painting's poolBounds).
export const NICHE_POOL = {
  y: (CORRIDOR.nicheBottom + CORRIDOR.nicheTop) / 2 - 2.15,
  width: (CORRIDOR.nicheWidth / 2 - LABEL_ROOM) * 2 - 0.1,
  height: CORRIDOR.nicheTop - CORRIDOR.nicheBottom,
  spread: 1.8,
};

// Benches stand before the two niches of the middle bay, facing the floating piece.
const BENCH_OFFSET = HALF_WIDTH - 0.7;
export const BENCHES = NICHES.filter((niche) => niche.use === "bench").map((niche) => ({
  position: [niche.side * BENCH_OFFSET, niche.z],
  rotationY: Math.PI / 2,
  heading: -niche.side * Math.PI / 2,
}));
export const BENCH_SIZE = {length: 2.2, depth: 0.55, height: 0.46};

export const PLATFORM = {center: [0, BAY_CENTERS[2]], radius: 1.7, height: 0.22};

// A flight of stairs climbs to a landing against the north wall, where a portal
// leads upstairs. `foot`, `head` and `wall` are where the flight starts, where it
// meets the landing and where the landing meets the wall.
const STAIR_STEPS = 9;
const stairWall = [0, -HALF_LENGTH];
const stairOut = [0, 1];
const stairPoint = (distance) => [stairWall[0] + stairOut[0] * distance, stairWall[1] + stairOut[1] * distance];
export const STAIRS = {
  steps: STAIR_STEPS,
  rise: STAIR_STEPS * 0.2,
  run: STAIR_STEPS * 0.35,
  width: 2.6,
  landing: 1.7,
  // the way up, on the floor plan
  direction: [-stairOut[0], -stairOut[1]],
  rotationY: Math.atan2(stairOut[0], stairOut[1]),
  wall: stairWall,
};
STAIRS.head = stairPoint(STAIRS.landing);
STAIRS.foot = stairPoint(STAIRS.landing + STAIRS.run);
// the portal stands in the arched recess of the north wall
export const PORTAL = {...placeOn(stairWall, stairOut, 0.08, STAIRS.rise), target: "parkour"};
// where the visitor lands when coming back down: at the foot of the stairs, facing the hall
export const STAIRS_ARRIVAL = {position: stairPoint(STAIRS.landing + STAIRS.run + 1.4), heading: Math.atan2(stairOut[0], stairOut[1])};
// The piece floating above the platform is also the way to the summer festival:
// walk up to the platform and step through it.
export const FESTIVAL_GATE = {position: PLATFORM.center, radius: PLATFORM.radius + 1.1, target: "festival"};
// where the visitor lands when coming back from the festival, facing the platform
export const FESTIVAL_ARRIVAL = {position: [0, PLATFORM.center[1] + 4], heading: Math.PI};
const graffitiNiche = NICHES.find((niche) => niche.use === "graffiti");
export const GRAFFITI = {...placeOn(graffitiNiche.point, graffitiNiche.normal, 0.04, 1.95), width: 4.2, height: 2.6};

export const SPAWN = {position: [0, HALF_LENGTH - 5.3], heading: Math.PI};
export const BALL_START = [-1.6, HALF_LENGTH - 7];

// The entrance camera move: from outside the door, gliding in to the follow position.
export const INTRO_PATH = [
  {t: 0, position: [0, 2.3, HALF_LENGTH + 7.5], look: [0, 1.9, HALF_LENGTH - 4.5]},
  {t: 3.2, position: [0, 2.3, HALF_LENGTH + 1.6], look: [0, 1.6, HALF_LENGTH - 8]},
];

// The corridor's occlusion is baked into its textures; screen-space occlusion only
// adds a little contact shadow, or its many mouldings and niches go black.
export const SCREEN_AO = {radius: 0.35, intensity: 1.2};

// The third person camera stays inside the corridor, short of the pilasters and end walls.
export const CAMERA_BOX = {minX: -HALF_WIDTH + 0.45, maxX: HALF_WIDTH - 0.45, minZ: -HALF_LENGTH + 0.4, maxZ: HALF_LENGTH - 0.4};

const PARAPET_X = STAIRS.width / 2 + 0.1;

// --- the chest and the garden ------------------------------------------------------

// A small chest in the corner behind the stairs holds the key to the garden.
export const CHEST = {position: [2.7, -HALF_LENGTH + 0.75], rotationY: 0, hinge: [0, 0.3, -0.23]};

// Until it is opened a velvet rope on brass posts closes the door, just inside it.
export const ROPE = {z: HALF_LENGTH - 0.7, halfWidth: 1.3};

// The garden, measured from the facade's outer face (+z away from the hall):
//
//   ┌────────────── tall hedge ──────────────┐  depth
//   │ tree        lamp ·urn· lamp        tree│
//   │ shrubs     hedge │   │ hedge    shrubs │
//   │ tree    lamp  ╭── plaza ──╮  lamp  tree│
//   │       topiary │ fountain  │ topiary    │
//   │ tree    lamp  ╰───────────╯  lamp  tree│
//   │ shrubs     hedge │   │ hedge    shrubs │
//   │ tree        lamp │   │ lamp       tree │
//   │   pier ━━━━ pier·urn   urn·pier ━━━━ pier   balustrade
//   │ topiary        terrace         topiary │
//   └──hedge──┤      facade      ├──hedge─────┘  0
const FACADE = HALF_LENGTH + SOUTH_WALL.thickness;
const g = (x, d) => [x, FACADE + d];
const bothSides = (fn) => [-1, 1].flatMap(fn);
export const GARDEN = {
  front: FACADE,
  halfWidth: 12,
  depth: 30,
  facadeHalfWidth: 4.8,
  terrace: {depth: 5, halfWidth: 7},
  avenueHalfWidth: 1.6,
  fountain: {center: g(0, 17), radius: 2.6, plaza: 5.5},
  // the boundary hedges are this tall and thick
  wall: {height: 2.6, thickness: 0.9},
};
const {fountain: FOUNTAIN} = GARDEN;
export const GARDEN_PIECES = {
  piers: bothSides((side) => [1.9, 4.38, 6.86].map((x) => g(side * x, GARDEN.terrace.depth))),
  // urns stand on the piers either side of the steps down from the terrace, and at the far end
  urns: [...bothSides((side) => [g(side * 1.9, GARDEN.terrace.depth)]), g(0, GARDEN.depth - 1.2)],
  endPier: g(0, GARDEN.depth - 1.2),
  // balustrade runs between neighbouring piers
  balustrades: bothSides((side) => [[1.9, 4.38], [4.38, 6.86]].map(([a, b]) => [g(side * a, GARDEN.terrace.depth), g(side * b, GARDEN.terrace.depth)])),
  lamps: [
    ...bothSides((side) => [7, 10.5, 24.5, 28].map((d) => g(side * 2.05, d))),
    ...bothSides((side) => [-1, 1].map((front) => g(side * 3.9, 17 + front * 3.9))),
  ],
  // low hedges along the avenue, as [center, length] along z
  hedges: bothSides((side) => [6.5, 8.6, 10.7, 23.4, 25.5, 27.6].map((d) => g(side * 2.75, d))),
  topiaries: [...bothSides((side) => [g(side * 6.2, 1.3), g(side * 4.7, 17)])],
  shrubs: bothSides((side) => [6.4, 8.4, 10.4, 23.6, 25.6, 27.6].map((d) => g(side * 4.6, d))),
  trees: bothSides((side) => [7, 12, 17, 22, 27].map((d) => g(side * 9, d))),
};
const HEDGE_LENGTH = 2.0;

// The boundary hedges, as runs from point to point.
const W = GARDEN.halfWidth;
export const GARDEN_WALLS = [
  [g(-W, 0), g(-W, GARDEN.depth)],
  [g(-W, GARDEN.depth), g(W, GARDEN.depth)],
  [g(W, GARDEN.depth), g(W, 0)],
  [g(-W, 0.5), g(-GARDEN.facadeHalfWidth, 0.5)],
  [g(GARDEN.facadeHalfWidth, 0.5), g(W, 0.5)],
];

// Where the third person camera may go: inside the corridor, or inside the garden.
export const GARDEN_CAMERA_BOX = {minX: -W + 0.8, maxX: W - 0.8, minZ: FACADE + 0.3, maxZ: FACADE + GARDEN.depth - 0.8};
// the corridor's box applies until the visitor is through the door
export const cameraBoxAt = (x, z) => (z > HALF_LENGTH ? GARDEN_CAMERA_BOX : CAMERA_BOX);

const HALL_SEGMENTS = [
  // the side walls, at the face of the pilasters; the niches are out of reach
  capsule([-HALF_WIDTH + CORRIDOR.pilasterDepth, HALF_LENGTH], [-HALF_WIDTH + CORRIDOR.pilasterDepth, -HALF_LENGTH], 0),
  capsule([HALF_WIDTH - CORRIDOR.pilasterDepth, HALF_LENGTH], [HALF_WIDTH - CORRIDOR.pilasterDepth, -HALF_LENGTH], 0),
  capsule([-HALF_WIDTH, -HALF_LENGTH], [HALF_WIDTH, -HALF_LENGTH], 0),
  // the parapets either side of the flight
  ...[-1, 1].map((side) => capsule([side * PARAPET_X, STAIRS.foot[1] + 0.25], [side * PARAPET_X, -HALF_LENGTH], 0.1)),
  ...BENCHES.map((bench) => boxCapsule(bench.position, bench.rotationY, BENCH_SIZE.length, BENCH_SIZE.depth)),
];
const HALL_CIRCLES = [
  [PLATFORM.center[0], PLATFORM.center[1], PLATFORM.radius],
  [CHEST.position[0], CHEST.position[1], 0.45],
];
const {door: DOOR} = SOUTH_WALL;
const GARDEN_SEGMENTS = [
  // the entrance wall either side of the door, the door's reveals and the facade outside
  capsule([-HALF_WIDTH, HALF_LENGTH], [DOOR.from, HALF_LENGTH], 0.15),
  capsule([DOOR.to, HALF_LENGTH], [HALF_WIDTH, HALF_LENGTH], 0.15),
  ...[DOOR.from, DOOR.to].map((x) => capsule([x, HALF_LENGTH], [x, FACADE], 0.05)),
  capsule([DOOR.from, FACADE], [-GARDEN.facadeHalfWidth, FACADE], 0.1),
  capsule([DOOR.to, FACADE], [GARDEN.facadeHalfWidth, FACADE], 0.1),
  ...GARDEN_WALLS.map(([a, b]) => capsule(a, b, GARDEN.wall.thickness / 2)),
  ...GARDEN_PIECES.balustrades.map(([a, b]) => capsule(a, b, 0.24)),
  ...GARDEN_PIECES.hedges.map((center) => boxCapsule(center, Math.PI / 2, HEDGE_LENGTH, 0.66)),
];
const GARDEN_CIRCLES = [
  [FOUNTAIN.center[0], FOUNTAIN.center[1], FOUNTAIN.radius + 0.05],
  [...GARDEN_PIECES.endPier, 0.3],
  ...GARDEN_PIECES.lamps.map(([x, z]) => [x, z, 0.24]),
  ...GARDEN_PIECES.topiaries.map(([x, z]) => [x, z, 0.5]),
  ...GARDEN_PIECES.shrubs.map(([x, z]) => [x, z, 0.55]),
  ...GARDEN_PIECES.trees.map(([x, z]) => [x, z, 0.35]),
];

export const COLLIDERS = {
  segments: [
    ...HALL_SEGMENTS,
    // the entrance wall, and the rope across the door
    capsule([-HALF_WIDTH, HALF_LENGTH], [HALF_WIDTH, HALF_LENGTH], 0.15),
    capsule([-ROPE.halfWidth, ROPE.z], [ROPE.halfWidth, ROPE.z], 0.05),
  ],
  circles: HALL_CIRCLES,
  rings: [],
  slabs: [
    // the flight is one ramp underfoot, so walking it is smooth
    slab({center: stairPoint(STAIRS.landing + STAIRS.run / 2), direction: STAIRS.direction, length: STAIRS.run, width: STAIRS.width, top: [0, STAIRS.rise]}),
    slab({center: stairPoint(STAIRS.landing / 2), direction: STAIRS.direction, length: STAIRS.landing, width: STAIRS.width, top: STAIRS.rise}),
  ],
};

// Things the visitor can press F on. `radius` is how close they need to be.
// `label` is a gallery: translation key for the on-screen prompt.
export const INTERACTABLES = [
  // `hideWhen` names a store flag that takes the item away once set
  {id: "chest", type: "chest", position: CHEST.position, radius: 1.5, label: "prompt.openChest", hideWhen: "gardenOpen"},
  {id: "rope", type: "locked", position: [0, ROPE.z - 0.4], radius: 1.4, label: "prompt.gardenLocked", key: "🔒", hideWhen: "gardenOpen"},
  ...BENCHES.map((bench, i) => ({id: `bench${i}`, type: "bench", position: bench.position, radius: 1.5, label: "prompt.sit", seat: bench})),
  {id: "portal", type: "portal", position: stairPoint(STAIRS.landing / 2), radius: 1.5, minHeight: STAIRS.rise - 0.4, label: "prompt.toParkour", target: "parkour"},
  {id: "festival", type: "portal", position: FESTIVAL_GATE.position, radius: FESTIVAL_GATE.radius, label: "prompt.toFestival", target: "festival"},
  {id: "graffiti", type: "graffiti", position: viewingSpot(GRAFFITI, 2.2), radius: 2.2, label: "prompt.startGraffiti"},
];

// Once the garden is open the door lets the visitor through, and the garden has its own walls.
export const OPEN_COLLIDERS = {
  ...COLLIDERS,
  segments: [...HALL_SEGMENTS, ...GARDEN_SEGMENTS],
  circles: [...HALL_CIRCLES, ...GARDEN_CIRCLES],
};

export const BOUNDS = {minX: -HALF_WIDTH - 0.5, maxX: HALF_WIDTH + 0.5, minZ: -HALF_LENGTH - 0.5, maxZ: HALF_LENGTH + 0.5};
