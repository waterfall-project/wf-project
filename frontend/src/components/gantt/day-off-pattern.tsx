// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The hatching of the days off of the Gantt, drawn as a pattern of an SVG. */
import { DAY_OFF_HATCH } from "./days-off";

/** The hatching of the days off, a tint with diagonal strokes on it, as a pattern of an SVG. */
export function DayOffPattern({ id }: { readonly id: string }) {
  const { size, stroke, rotation, fillClass, markClass } = DAY_OFF_HATCH;
  return (
    <defs>
      <pattern
        id={id}
        width={size}
        height={size}
        patternUnits="userSpaceOnUse"
        patternTransform={`rotate(${rotation.toString()})`}
      >
        <rect width={size} height={size} className={fillClass} />
        <line x1={0} x2={0} y1={0} y2={size} strokeWidth={stroke} className={markClass} />
      </pattern>
    </defs>
  );
}
