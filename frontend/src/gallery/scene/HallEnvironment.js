/* eslint-disable react/no-unknown-property, react/prop-types */
import * as React from "react";
import {Environment, Lightformer} from "@react-three/drei";
import {CORRIDOR, SOUTH_WALL} from "../layout/mainHall";

// An environment map built from simple light shapes laid out like the corridor:
// the lit vault, the cove strips along the cornices, the lunette and door at the
// south end, and the plaster walls. It is rendered once and gives every PBR
// surface soft bounce light and believable reflections (the gilding, the
// polished marble floor, frame edges).
const HallEnvironment = ({theme, season}) => {
  const {window: win, door} = SOUTH_WALL;
  const {halfWidth, length, spring, rise} = CORRIDOR;
  return (
    <Environment
      // rebuild the map when the look changes; it is only rendered once
      key={`${theme.id}:${season.id}`}
      frames={1}
      resolution={128}
      environmentIntensity={theme.environment}
    >
      {/* the vault, washed by the coves */}
      <Lightformer form="rect" intensity={theme.dark ? 0.8 : 1.6} color={theme.hall.plaster} position={[0, spring + rise, 0]} rotation-x={Math.PI / 2} scale={[halfWidth * 2, length, 1]} />
      {[-1, 1].map((side) => (
        <Lightformer key={side} form="rect" intensity={theme.dark ? 3 : 2} color={theme.hall.cove} position={[side * (halfWidth - 0.4), spring + 0.1, 0]}
          rotation-x={Math.PI / 2} scale={[0.3, length, 1]} />
      ))}
      {/* daylight through the lunette and the door */}
      <Lightformer form="rect" intensity={3} color={season.light} position={[0, (win.bottom + win.top) / 2, SOUTH_WALL.z]} rotation-y={Math.PI} scale={[win.to - win.from, win.top - win.bottom, 1]} />
      <Lightformer form="rect" intensity={2} color={season.light} position={[0, door.top / 2, SOUTH_WALL.z]} rotation-y={Math.PI} scale={[door.to - door.from, door.top, 1]} />
      {/* the walls bounce their own color back */}
      {[-1, 1].map((side) => (
        <Lightformer key={`wall${side}`} form="rect" intensity={0.5} color={theme.hall.plaster} position={[side * halfWidth, spring / 2, 0]}
          rotation-y={-side * Math.PI / 2} scale={[length, spring, 1]} />
      ))}
      <Lightformer form="rect" intensity={0.3} color={theme.hall.marble} position={[0, 0, 0]} rotation-x={-Math.PI / 2} scale={[halfWidth * 2, length, 1]} />
    </Environment>
  );
};

export default HallEnvironment;
