import {placeOn, viewingSpot, normalize} from "./geometry";
import {FESTIVAL_ARRIVAL} from "./mainHall";

// Summer festival: a round courtyard gallery at dusk (meters, +x east, +z south).
// A covered walkway runs around the outside, with the paintings on its back wall;
// the middle is a raked-gravel garden with a ring of bamboo and a flowering tree,
// paper umbrellas floating above. The torii in the south gap leads back to the main hall.
//
//                    fn
//          fw1   ╭────────╮   fe1
//        fw2    │  garden  │    fe2       walkway between GARDEN_RADIUS and WALL_RADIUS
//          fw3   ╰────────╯   fe3
//                    ⛩
export const WALL_RADIUS = 16.5;
export const WALL_HEIGHT = 5.4;
// the garden is not walkable; its stone curb is at this radius
export const GARDEN_RADIUS = 10;
export const POST_RADIUS = 10.6;
export const BENCH_RADIUS = 10.95;
export const ROOF = {inner: 10.2, outer: WALL_RADIUS + 0.4, innerHeight: 4.8, outerHeight: 5.6};
// the south gap in the wall, where the torii stands (half-width, radians): about 4.5 m wide
export const GATE_HALF_ANGLE = 2.25 / WALL_RADIUS;
export const BAMBOO = {inner: 7.2, outer: 9.4};
// the cherry: its crown spreads about this far from the trunk (blender/festival.py, scaled 1.3)
export const TREE = {center: [0, 0], height: 6.5, crown: 5.6, scale: 1.3};

// angle 0 is north, growing clockwise (east)
export const ringPoint = (angle, radius) => [Math.sin(angle) * radius, -Math.cos(angle) * radius];

// A small deterministic random, so the garden looks the same on every visit.
const seeded = (seed) => () => {
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
};

// The garden's moss mounds, rocks and stone lanterns, shared by the scene and the map.
export const GARDEN_STONES = (() => {
  const random = seeded(23);
  const moss = Array.from({length: 7}, (_, i) => {
    const angle = (i / 7) * Math.PI * 2 + random() * 0.4;
    const radius = 3.2 + random() * 3;
    return {position: ringPoint(angle, radius), scale: [1.2 + random() * 1.4, 1, 0.8 + random()], rotation: random() * Math.PI};
  });
  const rocks = Array.from({length: 9}, (_, i) => {
    const angle = (i / 9) * Math.PI * 2 + 0.3;
    const radius = 4 + random() * 2.6;
    const size = 0.7 + random() * 0.7;
    return {position: ringPoint(angle, radius), scale: [size, size * (0.8 + random() * 0.5), size], rotation: random() * Math.PI * 2};
  });
  const lanterns = [{position: [3.4, 3.6], rotation: 0}, {position: [-4.2, -2.6], rotation: 0.6}];
  return {moss, rocks, lanterns};
})();
const inward = (angle) => normalize([-Math.sin(angle), Math.cos(angle)]);

const DEG = Math.PI / 180;
// where each slot hangs on the back wall
export const SLOT_ANGLES = {fn: 0, fe1: 50 * DEG, fe2: 100 * DEG, fe3: 150 * DEG, fw1: -50 * DEG, fw2: -100 * DEG, fw3: -150 * DEG};

export const SLOT_PLACEMENTS = Object.fromEntries(Object.entries(SLOT_ANGLES).map(([slot, angle]) => [
  slot,
  // hung clear of the curved clay panel, so the ends of a wide painting do not sink
  // into it (as on the main hall's arc); the label beside it is held further out
  {...placeOn(ringPoint(angle, WALL_RADIUS - 0.2), inward(angle), 0), labelDepth: 0.16},
]));

// Posts holding up the walkway roof, every 20° except in the gate gap.
export const POST_ANGLES = Array.from({length: 18}, (_, i) => i * 20 * DEG).filter((angle) => Math.abs(angle - Math.PI) > GATE_HALF_ANGLE + 0.05);
// Benches sit between posts along the garden edge.
export const BENCH_ANGLES = POST_ANGLES.slice(0, -1).map((angle, i) => (angle + POST_ANGLES[i + 1]) / 2).filter((angle, i) => i % 2 === 0);
export const BENCH = {length: 2.4, depth: 0.5, height: 0.45};
// halfway across the walking area, between the benches and the back wall
export const WALKWAY_MID = (BENCH_RADIUS + BENCH.depth / 2 + WALL_RADIUS) / 2;

export const TORII = {center: [0, WALL_RADIUS - 0.2], width: 4.2, height: 4.6};
export const PORTAL = {...placeOn([0, WALL_RADIUS - 0.35], [0, -1], 0, 0), target: "main"};
export const SPAWN = {position: [0, WALL_RADIUS - 1.9], heading: Math.PI};

export const COLLIDERS = {
  segments: [],
  circles: [
    // the garden, its curb and the benches along it
    [0, 0, BENCH_RADIUS + BENCH.depth / 2 + 0.05],
    ...POST_ANGLES.map((angle) => [...ringPoint(angle, POST_RADIUS), 0.2]),
    // torii pillars
    [TORII.center[0] - TORII.width / 2, TORII.center[1], 0.35],
    [TORII.center[0] + TORII.width / 2, TORII.center[1], 0.35],
  ],
  // stay inside the back wall
  rings: [[0, 0, WALL_RADIUS - 0.35]],
};

export const INTERACTABLES = [
  // arrive in front of the main hall's festival portal, where the visitor left
  {id: "portal", type: "portal", position: viewingSpot(PORTAL, 1.2), radius: 1.6, label: "prompt.backToMain", target: "main", arrival: FESTIVAL_ARRIVAL},
];

// the third person camera stays under the walkway roof and inside the wall
export const CAMERA_CEILING = 4.3;
export const CAMERA_RADIUS = WALL_RADIUS - 0.3;

export const BOUNDS = {minX: -WALL_RADIUS, maxX: WALL_RADIUS, minZ: -WALL_RADIUS, maxZ: WALL_RADIUS};
