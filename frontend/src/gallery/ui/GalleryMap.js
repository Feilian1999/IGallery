/* eslint-disable react/prop-types */
import * as React from "react";
import PropTypes from "prop-types";
import {useTranslation} from "react-i18next";
import CloseIcon from "@mui/icons-material/Close";
import {ROOM_INFO} from "../layout";
import * as mainHall from "../layout/mainHall";
import * as annex from "../layout/annex";
import * as festival from "../layout/festival";
import * as parkour from "../layout/parkour";
import {runtime} from "../runtime";
import {useGalleryStore} from "../store";
import {SEASONS} from "../themes";
import {travelToArtwork} from "../actions";

// An ink-and-watercolor floor plan. Walls are drawn twice with a displacement
// filter so they read as hand-drawn; artworks are round thumbnails; your walk is
// a dotted trail of footsteps; you are a glowing comet.
const VIEW = {
  main: {x: -9, y: -18.5, width: 18, height: 38},
  parkour: {x: parkour.BOUNDS.minX - 5, y: parkour.BOUNDS.minZ - 1, width: parkour.BOUNDS.maxZ - parkour.BOUNDS.minZ + 2, height: parkour.BOUNDS.maxZ - parkour.BOUNDS.minZ + 2},
  annex: {x: -(annex.RADIUS + 1.5), y: -(annex.RADIUS + 1.5), width: (annex.RADIUS + 1.5) * 2, height: (annex.RADIUS + 1.5) * 2},
  festival: {x: -(festival.WALL_RADIUS + 1.5), y: -(festival.WALL_RADIUS + 1.5), width: (festival.WALL_RADIUS + 1.5) * 2, height: (festival.WALL_RADIUS + 1.5) * 2},
};
// with the garden open the main hall's plan takes it in too
const {GARDEN} = mainHall;
VIEW.mainWithGarden = {x: -GARDEN.halfWidth - 1, y: -18.5, width: GARDEN.halfWidth * 2 + 2, height: GARDEN.front + GARDEN.depth + 20};
const ART_RADIUS = 0.95;

const toPath = (points) => points.map(([x, z], i) => `${i ? "L" : "M"}${x.toFixed(2)} ${z.toFixed(2)}`).join(" ") + " Z";

const artMarkerPoint = (placement, inset) => [
  placement.position[0] + placement.normal[0] * inset,
  placement.position[2] + placement.normal[1] * inset,
];

// The walled garden out of the door, as laid out in layout/mainHall: the paved
// terrace behind its balustrade, the gravel avenue between low hedges and lamps,
// the plaza round the fountain, flower beds, topiaries, and trees inside the
// boundary hedge. Plants take the season's colors.
const GardenPlan = ({id}) => {
  const {t} = useTranslation("gallery");
  const season = SEASONS[useGalleryStore((state) => state.season)] || SEASONS.spring;
  const {front, halfWidth, depth, terrace, avenueHalfWidth, fountain} = GARDEN;
  const pieces = mainHall.GARDEN_PIECES;
  const green = "#8fbf6a";
  const stone = "#f2ede4";
  return (
    <g>
      <rect x={-halfWidth} y={front} width={halfWidth * 2} height={depth} fill={green} fillOpacity="0.1" />
      {/* the boundary hedge */}
      {mainHall.GARDEN_WALLS.map(([[x1, z1], [x2, z2]], i) => (
        <line key={i} x1={x1} y1={z1} x2={x2} y2={z2} stroke={green} strokeOpacity="0.6" strokeWidth="0.9" strokeLinecap="round" filter={`url(#${id}-ink)`} />
      ))}
      <rect x={-terrace.halfWidth} y={front} width={terrace.halfWidth * 2} height={terrace.depth} fill={stone} fillOpacity="0.12" />
      <rect x={-avenueHalfWidth} y={front + terrace.depth} width={avenueHalfWidth * 2} height={depth - terrace.depth} fill={stone} fillOpacity="0.1" />
      <circle cx={fountain.center[0]} cy={fountain.center[1]} r={fountain.plaza} fill={stone} fillOpacity="0.1" />
      {/* the balustrade along the terrace edge, on its piers */}
      {pieces.balustrades.map(([[x1, z1], [x2, z2]], i) => (
        <line key={i} x1={x1} y1={z1} x2={x2} y2={z2} stroke={stone} strokeOpacity="0.55" strokeWidth="0.18" />
      ))}
      {[...pieces.piers, pieces.endPier].map(([x, z], i) => (
        <rect key={i} x={x - 0.26} y={z - 0.26} width="0.52" height="0.52" fill={stone} fillOpacity="0.6" />
      ))}
      {pieces.hedges.map(([x, z], i) => (
        <rect key={i} x={x - 0.42} y={z - 1.02} width="0.84" height="2.04" rx="0.2" fill={green} fillOpacity="0.55" />
      ))}
      {pieces.shrubs.map(([x, z], i) => (
        <circle key={i} cx={x} cy={z} r="0.75" fill={season.flowers[i % season.flowers.length]} fillOpacity="0.45" />
      ))}
      {pieces.topiaries.map(([x, z], i) => (
        <circle key={i} cx={x} cy={z} r="0.5" fill={green} fillOpacity="0.7" stroke={green} strokeWidth="0.08" />
      ))}
      {pieces.trees.map(([x, z]) => (
        <circle key={`${x}:${z}`} cx={x} cy={z} r="1.6" fill={green} fillOpacity="0.28" stroke={green} strokeOpacity="0.4" strokeWidth="0.08" filter={`url(#${id}-ink)`} />
      ))}
      {pieces.lamps.map(([x, z], i) => (
        <circle key={i} cx={x} cy={z} r="0.22" fill="#ffd27f" filter={`url(#${id}-glow)`} />
      ))}
      {/* the fountain: basin, the tiers, and the jet */}
      <circle cx={fountain.center[0]} cy={fountain.center[1]} r={fountain.radius} fill="#7fd8ff" fillOpacity="0.25" stroke={stone} strokeOpacity="0.6" strokeWidth="0.14" />
      <circle cx={fountain.center[0]} cy={fountain.center[1]} r={fountain.radius * 0.45} fill="#7fd8ff" fillOpacity="0.2" stroke={stone} strokeOpacity="0.45" strokeWidth="0.08" />
      <circle cx={fountain.center[0]} cy={fountain.center[1]} r="0.25" fill="#c9f1ff" />
      <text x={fountain.center[0]} y={fountain.center[1] + fountain.radius + 0.9} className="map-svg__note" textAnchor="middle">{t("map.fountain")}</text>
      <text x={0} y={front + depth - 2.4} className="map-svg__note" textAnchor="middle">{t("map.formalGarden")}</text>
    </g>
  );
};

const MainHallPlan = ({id}) => {
  const {t} = useTranslation("gallery");
  const gardenOpen = useGalleryStore((state) => state.gardenOpen);
  const outline = toPath(mainHall.BOUNDARY);
  return (
    <g>
      {gardenOpen && <GardenPlan id={id} />}
      <path d={outline} fill={`url(#${id}-wash)`} />
      <path d={outline} fill="none" stroke="var(--g-accent)" strokeWidth="0.16" strokeLinejoin="round" filter={`url(#${id}-ink)`} />
      <path d={outline} fill="none" stroke="#f2ede4" strokeOpacity="0.25" strokeWidth="0.06" transform="translate(0.18 0.12)" filter={`url(#${id}-ink)`} />
      {/* the niches along both walls, and the door in the south wall */}
      {mainHall.NICHES.map((niche) => (
        <rect key={`${niche.bay}:${niche.side}`} x={niche.side > 0 ? 4 : -4 - mainHall.CORRIDOR.nicheDepth}
          y={niche.z - mainHall.CORRIDOR.nicheWidth / 2} width={mainHall.CORRIDOR.nicheDepth} height={mainHall.CORRIDOR.nicheWidth}
          fill={`url(#${id}-wash)`} stroke="var(--g-accent)" strokeOpacity="0.7" strokeWidth="0.1" filter={`url(#${id}-ink)`} />
      ))}
      <line x1={mainHall.SOUTH_WALL.door.from} y1={mainHall.SOUTH_WALL.z} x2={mainHall.SOUTH_WALL.door.to} y2={mainHall.SOUTH_WALL.z} stroke="#15131a" strokeWidth="0.4" />
      <text x={(mainHall.SOUTH_WALL.door.from + mainHall.SOUTH_WALL.door.to) / 2} y={mainHall.SOUTH_WALL.z + (gardenOpen ? -1 : 1.4)} className="map-svg__note" textAnchor="middle">{t("map.entrance")}</text>
      {!gardenOpen && (
        <g transform={`translate(${mainHall.CHEST.position[0]} ${mainHall.CHEST.position[1]})`}>
          <circle r="0.9" fill="#ffd27f" fillOpacity="0.22" filter={`url(#${id}-glow)`} />
          <rect x="-0.36" y="-0.23" width="0.72" height="0.46" rx="0.08" fill="#b4622e" stroke="#ffd27f" strokeWidth="0.08" />
          <text y="1.35" className="map-svg__note" textAnchor="middle">{t("map.chest")}</text>
        </g>
      )}
      {mainHall.BENCHES.map((bench, i) => (
        <rect key={i} x={-1.1} y={-0.28} width="2.2" height="0.56" rx="0.2" fill="#f2ede4" fillOpacity="0.18"
          transform={`translate(${bench.position[0]} ${bench.position[1]}) rotate(${(-bench.rotationY * 180) / Math.PI})`} />
      ))}
      <circle cx={mainHall.PLATFORM.center[0]} cy={mainHall.PLATFORM.center[1]} r={mainHall.PLATFORM.radius} fill="none" stroke="var(--g-accent)" strokeOpacity="0.6" strokeWidth="0.08" strokeDasharray="0.3 0.25" />
      <circle cx={mainHall.FESTIVAL_GATE.position[0]} cy={mainHall.FESTIVAL_GATE.position[1]} r="1.4" fill="#ffb36b" fillOpacity="0.16" filter={`url(#${id}-glow)`} />
      <text x={mainHall.PLATFORM.center[0]} y={mainHall.PLATFORM.center[1] + 0.25} className="map-svg__note" textAnchor="middle">{t("map.toFestival")}</text>
      <g transform={`translate(${mainHall.PORTAL.position[0]} ${mainHall.PORTAL.position[2]})`}>
        <circle r="1.1" fill="#7fd8ff" fillOpacity="0.18" filter={`url(#${id}-glow)`} />
        <circle r="0.5" fill="none" stroke="#7fd8ff" strokeWidth="0.12" />
        <text y="1.9" className="map-svg__note" textAnchor="middle">{t("map.stairs")}</text>
      </g>
      <g transform={`translate(${mainHall.GRAFFITI.position[0]} ${mainHall.GRAFFITI.position[2]}) rotate(${(-mainHall.GRAFFITI.rotationY * 180) / Math.PI})`}>
        {["#ff5a5f", "#f2c94c", "#5aa9e6", "#7bc47f"].map((color, i) => (
          <line key={color} x1={-1.9 + i * 1.0} y1="0.15" x2={-1.2 + i * 1.0} y2="0.15" stroke={color} strokeWidth="0.22" strokeLinecap="round" />
        ))}
        <text y="1.3" className="map-svg__note" textAnchor="middle">{t("map.graffiti")}</text>
      </g>
    </g>
  );
};

const AnnexPlan = ({id}) => {
  const {t} = useTranslation("gallery");
  return (
    <g>
      <circle r={annex.RADIUS} fill={`url(#${id}-wash)`} />
      <circle r={annex.RADIUS} fill="none" stroke="var(--g-accent)" strokeWidth="0.16" filter={`url(#${id}-ink)`} />
      {[annex.ORBIT.minRadius, annex.ORBIT.maxRadius].map((radius) => (
        <circle key={radius} r={radius} fill="none" stroke="#f2ede4" strokeOpacity="0.15" strokeWidth="0.05" strokeDasharray="0.2 0.3" />
      ))}
      <circle r={annex.PROJECTION.radius} fill="#9fdcff" fillOpacity="0.08" stroke="#9fdcff" strokeOpacity="0.5" strokeWidth="0.06" />
      <text y="0.25" className="map-svg__note" textAnchor="middle">{t("map.projection")}</text>
      <g transform={`translate(${annex.PORTAL.position[0]} ${annex.PORTAL.position[2]})`}>
        <circle r="1.1" fill="#ffd27f" fillOpacity="0.2" filter={`url(#${id}-glow)`} />
        <circle r="0.5" fill="none" stroke="#ffd27f" strokeWidth="0.12" />
        <text y="1.7" className="map-svg__note" textAnchor="middle">{t("map.backToMain")}</text>
      </g>
    </g>
  );
};

// The run upstairs: every platform to scale, the checkpoints and both doors.
const ParkourPlan = ({id}) => {
  const {t} = useTranslation("gallery");
  const door = (portal, color, label) => (
    <g transform={`translate(${portal.position[0]} ${portal.position[2]})`}>
      <circle r="1.1" fill={color} fillOpacity="0.2" filter={`url(#${id}-glow)`} />
      <circle r="0.5" fill="none" stroke={color} strokeWidth="0.12" />
      <text y="1.7" className="map-svg__note" textAnchor="middle">{label}</text>
    </g>
  );
  return (
    <g>
      {parkour.PLATFORMS.map(({center, size, kind}) => (
        <rect key={center.join()} x={center[0] - size[0] / 2} y={center[1] - size[1] / 2} width={size[0]} height={size[1]} rx="0.15"
          fill={`url(#${id}-wash)`} stroke={kind === "deck" ? "#ffd27f" : "var(--g-accent)"} strokeWidth="0.12" filter={`url(#${id}-ink)`} />
      ))}
      {door(parkour.PORTAL_HOME, "#ffd27f", t("map.backToMain"))}
      {door(parkour.PORTAL_ANNEX, "#7fd8ff", t("portal.toAnnex"))}
    </g>
  );
};

// The festival courtyard: the walkway with its benches and lanterns between the
// back wall and the garden, and in the garden the bamboo, rocks in raked gravel,
// moss, two stone lanterns, and the cherry spreading over the middle.
const CHERRY_PUFFS = Array.from({length: 13}, (_, i) => {
  const angle = (i / 13) * Math.PI * 2 + (i % 2) * 0.12;
  return {angle, reach: 0.72 + ((i * 37) % 11) / 50, size: 0.3 + ((i * 53) % 7) / 60};
});

const CherryCrown = ({id}) => {
  const {t} = useTranslation("gallery");
  const {center, crown} = festival.TREE;
  return (
    <g transform={`translate(${center[0]} ${center[1]})`}>
      {/* the puffs merge into one cloud: opaque inside the group, see-through as a whole */}
      <g opacity="0.42" filter={`url(#${id}-ink)`}>
        <circle r={crown * 0.78} fill="#f4a3c2" />
        {CHERRY_PUFFS.map(({angle, reach, size}) => (
          <circle key={angle} cx={Math.cos(angle) * crown * reach} cy={Math.sin(angle) * crown * reach} r={crown * size} fill="#f4a3c2" />
        ))}
      </g>
      {CHERRY_PUFFS.filter((_, i) => i % 3 === 0).map(({angle, reach}) => (
        <circle key={angle} cx={Math.cos(angle + 0.2) * crown * reach * 0.8} cy={Math.sin(angle + 0.2) * crown * reach * 0.8} r={crown * 0.12}
          fill="#ffe3ec" fillOpacity="0.35" />
      ))}
      {/* the four limbs from the trunk */}
      {[0.4, 1.95, 3.5, 5.0].map((angle) => (
        <line key={angle} x1="0" y1="0" x2={Math.cos(angle) * crown * 0.55} y2={Math.sin(angle) * crown * 0.55}
          stroke="#7a4a3a" strokeOpacity="0.8" strokeWidth="0.22" strokeLinecap="round" />
      ))}
      <circle r="0.35" fill="#6b3f31" />
      <text y={crown * 0.42} className="map-svg__note" textAnchor="middle">{t("map.cherry")}</text>
    </g>
  );
};

const FestivalPlan = ({id}) => {
  const {t} = useTranslation("gallery");
  const {WALL_RADIUS, GARDEN_RADIUS, BAMBOO, TORII, GATE_HALF_ANGLE, POST_ANGLES, POST_RADIUS, BENCH_ANGLES, BENCH_RADIUS, BENCH, GARDEN_STONES} = festival;
  // the back wall as an arc, open to the south
  const [sx, sz] = festival.ringPoint(Math.PI + GATE_HALF_ANGLE, WALL_RADIUS);
  const [ex, ez] = festival.ringPoint(Math.PI - GATE_HALF_ANGLE, WALL_RADIUS);
  const wall = `M${sx.toFixed(2)} ${sz.toFixed(2)} A${WALL_RADIUS} ${WALL_RADIUS} 0 1 1 ${ex.toFixed(2)} ${ez.toFixed(2)}`;
  const degrees = (angle) => (angle * 180) / Math.PI;
  return (
    <g>
      <circle r={WALL_RADIUS} fill={`url(#${id}-wash)`} />
      <path d={wall} fill="none" stroke="var(--g-accent)" strokeWidth="0.16" strokeLinecap="round" filter={`url(#${id}-ink)`} />
      {/* benches with red felt, and lantern posts, round the garden's edge */}
      {BENCH_ANGLES.map((angle) => {
        const [x, z] = festival.ringPoint(angle, BENCH_RADIUS + BENCH.depth / 2);
        return (
          <rect key={angle} x={-BENCH.length / 2} y={-BENCH.depth / 2} width={BENCH.length} height={BENCH.depth} rx="0.08"
            fill="#c0392b" fillOpacity="0.55" transform={`translate(${x} ${z}) rotate(${degrees(angle)})`} />
        );
      })}
      {POST_ANGLES.map((angle) => {
        const [x, z] = festival.ringPoint(angle, POST_RADIUS);
        return <circle key={angle} cx={x} cy={z} r="0.2" fill="#ffb36b" filter={`url(#${id}-glow)`} />;
      })}
      {/* raked gravel: rings across the garden, and ripples round every rock */}
      <circle r={GARDEN_RADIUS} fill="#d8d1c3" fillOpacity="0.08" stroke="#f2ede4" strokeOpacity="0.5" strokeWidth="0.08" />
      {[2.2, 3.1, 4.0, 4.9, 5.8, 6.7].map((radius) => (
        <circle key={radius} r={radius} fill="none" stroke="#f2ede4" strokeOpacity="0.1" strokeWidth="0.05" />
      ))}
      <circle r={(BAMBOO.inner + BAMBOO.outer) / 2} fill="none" stroke="#8fbf6a" strokeOpacity="0.4" strokeWidth={BAMBOO.outer - BAMBOO.inner} strokeDasharray="0.2 0.6" />
      {GARDEN_STONES.moss.map(({position: [x, z], scale, rotation}, i) => (
        <ellipse key={i} cx="0" cy="0" rx={scale[0] * 0.75} ry={scale[2] * 0.75} fill="#7d9a4a" fillOpacity="0.35"
          transform={`translate(${x} ${z}) rotate(${degrees(-rotation)})`} />
      ))}
      {GARDEN_STONES.rocks.map(({position: [x, z], scale, rotation}, i) => (
        <g key={i} transform={`translate(${x} ${z}) rotate(${degrees(-rotation)})`}>
          <circle r={scale[0] * 0.85} fill="none" stroke="#f2ede4" strokeOpacity="0.18" strokeWidth="0.05" />
          <ellipse rx={scale[0] * 0.5} ry={scale[2] * 0.38} fill="#9a948b" fillOpacity="0.75" />
        </g>
      ))}
      {GARDEN_STONES.lanterns.map(({position: [x, z]}, i) => (
        <g key={i} transform={`translate(${x} ${z})`}>
          <circle r="0.7" fill="#ffcf7a" fillOpacity="0.25" filter={`url(#${id}-glow)`} />
          <polygon points="0.32,0 0.16,0.28 -0.16,0.28 -0.32,0 -0.16,-0.28 0.16,-0.28" fill="#b9b2a6" />
        </g>
      ))}
      <CherryCrown id={id} />
      <g transform={`translate(${TORII.center[0]} ${TORII.center[1]})`}>
        <circle r="1.1" fill="#ffb36b" fillOpacity="0.2" filter={`url(#${id}-glow)`} />
        <line x1={-TORII.width / 2} y1="0" x2={TORII.width / 2} y2="0" stroke="#c0392b" strokeWidth="0.3" strokeLinecap="round" />
        <text y="-0.8" className="map-svg__note" textAnchor="middle">{t("map.torii")}</text>
      </g>
    </g>
  );
};

export const MapSvg = ({roomId, interactive, showTitles}) => {
  const id = React.useId().replace(/:/g, "");
  const visited = useGalleryStore((state) => state.visited);
  const currentRoom = useGalleryStore((state) => state.room);
  const player = React.useRef();
  const trail = React.useRef();
  const gardenOpen = useGalleryStore((state) => state.gardenOpen);
  const view = roomId === "main" && gardenOpen ? VIEW.mainWithGarden : VIEW[roomId];
  const room = useGalleryStore((state) => state.exhibition.rooms[roomId]);
  const here = currentRoom === roomId;
  const {t} = useTranslation("gallery");

  // move the player marker and redraw the trail outside React, a few times a second
  React.useEffect(() => {
    let frame;
    let last = 0;
    const update = (now) => {
      frame = requestAnimationFrame(update);
      if (now - last < 80) return;
      last = now;
      const {position, heading} = runtime.player;
      if (player.current) {
        player.current.setAttribute("transform", `translate(${position.x.toFixed(2)} ${position.z.toFixed(2)}) rotate(${((-heading * 180) / Math.PI).toFixed(1)})`);
      }
      if (trail.current) {
        trail.current.setAttribute("points", runtime.trail[roomId].map(([x, z]) => `${x.toFixed(2)},${z.toFixed(2)}`).join(" "));
      }
    };
    frame = requestAnimationFrame(update);
    return () => cancelAnimationFrame(frame);
  }, [roomId]);

  return (
    <svg className="map-svg" viewBox={`${view.x} ${view.y} ${view.width} ${view.height}`}>
      <defs>
        <filter id={`${id}-ink`} x="-10%" y="-10%" width="120%" height="120%">
          <feTurbulence type="fractalNoise" baseFrequency="0.35" numOctaves="2" seed="4" />
          <feDisplacementMap in="SourceGraphic" scale="0.32" />
        </filter>
        <filter id={`${id}-glow`} x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="0.35" />
        </filter>
        <filter id={`${id}-grey`}>
          <feColorMatrix type="saturate" values="0.15" />
        </filter>
        <radialGradient id={`${id}-wash`} cx="45%" cy="40%" r="70%">
          <stop offset="0%" stopColor="var(--g-accent)" stopOpacity="0.22" />
          <stop offset="60%" stopColor="#7c6bd6" stopOpacity="0.08" />
          <stop offset="100%" stopColor="#000" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={`${id}-comet`}>
          <stop offset="0%" stopColor="#fff" stopOpacity="1" />
          <stop offset="40%" stopColor="var(--g-accent)" stopOpacity="0.9" />
          <stop offset="100%" stopColor="var(--g-accent)" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={`${id}-cone`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--g-accent)" stopOpacity="0.55" />
          <stop offset="100%" stopColor="var(--g-accent)" stopOpacity="0" />
        </linearGradient>
        {room.artworks.map(({artwork}) => (
          <pattern key={artwork.id} id={`${id}-art-${artwork.id}`} patternContentUnits="objectBoundingBox" width="1" height="1">
            <image href={artwork.previewUrl} width="1" height="1" preserveAspectRatio="xMidYMid slice" />
          </pattern>
        ))}
      </defs>

      {roomId === "main" ? <MainHallPlan id={id} /> : roomId === "festival" ? <FestivalPlan id={id} /> :
        roomId === "parkour" ? <ParkourPlan id={id} /> : <AnnexPlan id={id} />}

      {here && (
        <polyline ref={trail} fill="none" stroke="#f2ede4" strokeOpacity="0.55" strokeWidth="0.14" strokeLinecap="round" strokeDasharray="0.01 0.42" />
      )}

      {room.artworks.map(({artwork, placement}) => {
        const [x, z] = artMarkerPoint(placement, roomId === "annex" ? 0 : 1.05);
        const seen = visited.includes(artwork.id);
        return (
          <g
            key={artwork.id}
            className={interactive ? "map-art" : undefined}
            transform={`translate(${x.toFixed(2)} ${z.toFixed(2)})`}
            onClick={interactive ? () => travelToArtwork(roomId, artwork.id) : undefined}
          >
            {seen && <circle r={ART_RADIUS + 0.4} fill="var(--g-accent)" fillOpacity="0.35" filter={`url(#${id}-glow)`} />}
            <circle r={ART_RADIUS} fill={`url(#${id}-art-${artwork.id})`} filter={seen ? undefined : `url(#${id}-grey)`} opacity={seen ? 1 : 0.75} />
            <circle className="map-art__ring" r={ART_RADIUS} fill="none" stroke={seen ? "var(--g-accent)" : "#f2ede4"} strokeOpacity={seen ? 1 : 0.45}
              strokeWidth="0.12" strokeDasharray={seen ? undefined : "0.25 0.18"} />
            {showTitles && (
              <text y={ART_RADIUS + 0.85} className="map-svg__title" textAnchor="middle">{artwork.title}</text>
            )}
            {interactive && <title>{t("map.goTo", {title: artwork.title})}</title>}
          </g>
        );
      })}

      {here && (
        <g ref={player}>
          <path d="M0 0 L-1.3 2.6 Q0 3.1 1.3 2.6 Z" fill={`url(#${id}-cone)`} />
          <circle r="0.9" fill={`url(#${id}-comet)`} />
          <circle r="0.28" fill="#fff" />
        </g>
      )}

      <g transform={`translate(${view.x + view.width - 1.6} ${view.y + 1.8})`} opacity="0.6">
        <line x1="0" y1="0.9" x2="0" y2="-0.6" stroke="#f2ede4" strokeWidth="0.06" />
        <path d="M0 -1 L-0.3 -0.4 L0.3 -0.4 Z" fill="#f2ede4" />
        <text y="-1.3" className="map-svg__note" textAnchor="middle">N</text>
      </g>
    </svg>
  );
};

MapSvg.propTypes = {
  roomId: PropTypes.oneOf(["main", "parkour", "annex", "festival"]).isRequired,
  interactive: PropTypes.bool,
  showTitles: PropTypes.bool,
};

export const MiniMap = () => {
  const roomId = useGalleryStore((state) => state.room);
  const set = useGalleryStore((state) => state.set);
  const {t} = useTranslation("gallery");
  return (
    <div className="minimap glass" onClick={() => set({mapOpen: true})} role="button" title={t("map.open")}>
      <div className="minimap__caption">
        <span className="eyebrow">Map</span>
        <span className="kbd">M</span>
      </div>
      <MapSvg roomId={roomId} />
    </div>
  );
};

const GalleryMap = () => {
  const open = useGalleryStore((state) => state.mapOpen);
  const currentRoom = useGalleryStore((state) => state.room);
  const visited = useGalleryStore((state) => state.visited);
  const set = useGalleryStore((state) => state.set);
  const [roomId, setRoomId] = React.useState(currentRoom);
  const {t} = useTranslation("gallery");

  React.useEffect(() => {
    if (open) setRoomId(currentRoom);
  }, [open, currentRoom]);

  const rooms = useGalleryStore((state) => state.exhibition.rooms);
  const artworks = useGalleryStore((state) => state.exhibition.artworks);

  // hooks must all run before this early return
  if (!open) return null;
  const room = rooms[roomId];
  const total = artworks.length;
  const seen = artworks.filter((artwork) => visited.includes(artwork.id)).length;

  return (
    <div className="map-overlay" onClick={() => set({mapOpen: false})}>
      <div className="map-card" onClick={(event) => event.stopPropagation()}>
        <div className="map-card__canvas">
          <MapSvg roomId={roomId} interactive showTitles />
        </div>
        <aside className="map-card__side">
          <div>
            <div className="eyebrow">Gallery Guide</div>
            <div className="map-card__title">{t("map.title")}</div>
          </div>
          <div className="map-tabs">
            {Object.values(ROOM_INFO).map((item) => (
              <button key={item.id} className={`map-tab${item.id === roomId ? " map-tab--active" : ""}`} onClick={() => setRoomId(item.id)}>
                {t(`common:rooms.${item.id}`)}
              </button>
            ))}
          </div>
          <div>
            <div className="eyebrow" style={{marginBottom: 8}}>{t("map.visited", {seen, total})}</div>
            <div className="brand__bar"><span style={{width: `${(seen / total) * 100}%`}} /></div>
          </div>
          <div className="map-list">
            {room.artworks.map(({artwork}) => (
              <button key={artwork.id} className="map-list__item" onClick={() => travelToArtwork(roomId, artwork.id)}>
                <img className={`map-list__thumb${visited.includes(artwork.id) ? " map-list__thumb--visited" : ""}`} src={artwork.previewUrl} alt="" />
                <span>
                  <div className="map-list__name">{artwork.title}</div>
                  <div className="map-list__meta">{visited.includes(artwork.id) ? t("map.visitedGo") : t("map.go")}</div>
                </span>
              </button>
            ))}
          </div>
        </aside>
        <button className="icon-button map-close" onClick={() => set({mapOpen: false})} aria-label={t("map.close")}>
          <CloseIcon />
        </button>
      </div>
    </div>
  );
};

export default GalleryMap;
