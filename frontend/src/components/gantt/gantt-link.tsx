// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The part of a link a row of the Gantt draws (WF-PLA-0090, US-3390). Where it arrives, its arrow
 * is an image of its own, named by its predecessor, its type and the row it reaches; it is never
 * drawn within another image, whose children a reader of the screen does not announce.
 */
import { useTranslations } from "next-intl";

import { percent } from "./scale";
import type { GanttLinkPart } from "./layout";

/** The part of a link a row draws: its vertical stretch, and where it arrives its arrow. */
export function LinkPart({ link }: { readonly link: GanttLinkPart }) {
  const t = useTranslations("gantt");
  const grid = useTranslations("planningGrid");
  const out = percent(link.out);
  const span = {
    leaves: link.down ? ["50%", "100%"] : ["0", "50%"],
    passes: ["0", "100%"],
    arrives: link.down ? ["0", "50%"] : ["50%", "100%"],
  }[link.part];
  const rightward = link.in >= link.out;
  return (
    <g
      data-link=""
      className="fill-muted-foreground stroke-muted-foreground"
      {...(link.name === undefined
        ? {}
        : {
            role: "img",
            "aria-label": t("link", {
              predecessor: link.name.predecessor?.toString() ?? "",
              code: grid("linkCode", { link: link.name.type }),
              successor: link.name.successor?.toString() ?? "unknown",
            }),
          })}
    >
      <line x1={out} x2={out} y1={span[0]} y2={span[1]} />
      {link.part === "arrives" ? (
        <>
          <line x1={out} x2={percent(link.in)} y1="50%" y2="50%" />
          <svg x={percent(link.in)} y="50%" overflow="visible" aria-hidden="true">
            <polygon points={rightward ? "-5,-3 0,0 -5,3" : "5,-3 0,0 5,3"} strokeWidth={0} />
          </svg>
        </>
      ) : null}
    </g>
  );
}
