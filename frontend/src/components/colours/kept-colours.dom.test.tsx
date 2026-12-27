// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import type { Dated, Settled } from "@/api/problem";
import { useKeptWriter } from "@/components/grid/settings";

import { timelinePreferences } from "@/components/gantt/colors";

import type { Colors } from "./colours";
import { type Coloured, useAnsweredColours, useKeptColours } from "./kept-colours";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

const TASK = "01926f3a-7c00-7000-8000-000000000101";
const SAND = "#d6b98c";
const RED = "#dc2626";
const GREEN = "#16a34a";
const ORANGE = "#ea580c";

const LOST: Dated = { kind: "unreachable", sent: true };
const NOT_SENT: Dated = { kind: "unreachable" };
const DONE: Dated = { kind: "done", data: null };
const REFUSED: Dated = {
  kind: "refused",
  problem: { code: "VALIDATION_FAILED", status: 422 },
  conflictingObjectId: null,
};

/** An answer dated by the server of Next. */
function dated(answer: Dated, at: number): Dated {
  return { ...answer, at };
}

/**
 * The colours of a frieze and their writer, over a service whose every write waits to be ended by
 * the test, in the order it chooses: the colours the account kept are sand.
 */
function frieze() {
  const writes: { readonly sent: TimelinePreferences | null; end: (r: Settled) => void }[] = [];
  const write = (_key: string, sent: TimelinePreferences | null) =>
    new Promise<Settled>((end) => {
      writes.push({ sent, end });
    });
  const { result } = renderHook(() => {
    const colours = useKeptColours({ [TASK]: SAND });
    const writer = useKeptWriter("steering", write, colours.settled);
    return { ...colours, writer };
  });
  const give = (colour: string, sent: (preferences: TimelinePreferences | null) => void) => {
    const next: Colors = { [TASK]: colour };
    result.current.setColours(next);
    sent(timelinePreferences(undefined, next));
  };
  return {
    /** Give the task a colour, written at once. */
    paint: (colour: string) => {
      act(() => {
        give(colour, result.current.writer.writeNow);
      });
    },
    /** Give the task a colour, which waits for its pause. */
    paintLater: (colour: string) => {
      act(() => {
        give(colour, result.current.writer.record);
      });
    },
    /** The pause over: what waits is written. */
    pause: () => {
      act(() => {
        result.current.writer.flush();
      });
    },
    /** The service answers the write of rank `rank`, from 1. */
    end: async (rank: number, answer: Settled) => {
      await act(async () => {
        writes[rank - 1]?.end(answer);
        await Promise.resolve();
      });
    },
    /** Take every colour away, written at once. */
    clear: () => {
      act(() => {
        result.current.setColours({});
        result.current.writer.writeNow(timelinePreferences(undefined, {}));
      });
    },
    /** The page read anew, which brings this colour, read then, as the screen hands it over. */
    read: (colour: string, readAt = Date.now()) => {
      act(() => {
        result.current.reread({ [TASK]: colour }, readAt, result.current.writer.pending());
      });
    },
    /** The colour of the task on the screen, which the image and the next write read. */
    shown: () => result.current.colours?.[TASK],
    sent: () => writes.map((each) => each.sent?.colors?.[TASK]),
  };
}

// Le Vérif de WF-PLA-0140-A : la couleur donnée « se retrouve d'une session à l'autre » et
// « figure dans le fichier PNG exporté ». L'écran et l'image lisent les mêmes couleurs ; une
// couleur que le compte n'a pas gardée, montrée à l'écran, ne se retrouverait pas à la session
// suivante : ces tests éprouvent donc ce Vérif, quel que soit l'ordre des réponses.
describe("the colours a frieze holds against those its account keeps [WF-PLA-0140-A]", () => {
  it("goes back to the colours read when the only write is refused", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(SAND);
  });

  it("keeps the colour that waits for its pause when the write before it is refused, and sends it", async () => {
    const at = frieze();
    at.paint(RED);
    at.paintLater(GREEN);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(GREEN);
    at.pause();
    expect(at.sent()).toEqual([RED, GREEN]);
    await at.end(2, DONE);
    expect(at.shown()).toBe(GREEN);
  });

  it("goes back to the colours read when the change that waited is refused in turn", async () => {
    const at = frieze();
    at.paint(RED);
    at.paintLater(GREEN);
    await at.end(1, REFUSED);
    at.pause();
    await at.end(2, REFUSED);
    expect(at.shown()).toBe(SAND);
  });

  it("goes back to the latest write accepted, not to an earlier one accepted after it", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(2, DONE);
    await at.end(1, DONE);
    at.paint(ORANGE);
    await at.end(3, REFUSED);
    expect(at.shown()).toBe(GREEN);
  });

  it("goes back to an earlier write accepted while the latest was in flight, when the latest is refused", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(1, DONE);
    expect(at.shown()).toBe(GREEN);
    await at.end(2, REFUSED);
    expect(at.shown()).toBe(RED);
  });

  it("goes to an earlier write accepted after the latest was refused: the account holds it", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(2, REFUSED);
    expect(at.shown()).toBe(SAND);
    await at.end(1, DONE);
    expect(at.shown()).toBe(RED);
  });

  it("keeps the colours of the latest write accepted when an earlier one is refused after it", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(2, DONE);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(GREEN);
  });

  it("keeps the colours of the latest write when an earlier one is refused while it is in flight", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(GREEN);
    await at.end(2, DONE);
    expect(at.shown()).toBe(GREEN);
  });

  it("keeps a change made after a refusal when an earlier write is accepted late", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(2, REFUSED);
    at.paintLater(ORANGE);
    await at.end(1, DONE);
    expect(at.shown()).toBe(ORANGE);
    at.pause();
    expect(at.sent().at(-1)).toBe(ORANGE);
  });

  it("leaves the screen as it is when the last write is lost after it left: the account may hold it", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, LOST);
    expect(at.shown()).toBe(RED);
  });

  it("goes back to the colours read when the last write did not leave", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, NOT_SENT);
    expect(at.shown()).toBe(SAND);
  });

  it("does not go back to the colours of a write accepted before one that is lost", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(1, DONE);
    await at.end(2, LOST);
    expect(at.shown()).toBe(GREEN);
  });

  it("does not go back when a write is refused after one that is lost: what it left is unknown", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(1, LOST);
    await at.end(2, REFUSED);
    expect(at.shown()).toBe(GREEN);
  });

  it("goes back to the colours of the write accepted after the lost one, when a later one is refused", async () => {
    const at = frieze();
    at.paint(RED);
    at.paint(GREEN);
    await at.end(1, LOST);
    await at.end(2, DONE);
    at.paint(ORANGE);
    await at.end(3, REFUSED);
    expect(at.shown()).toBe(GREEN);
  });

  it("goes back to no colour when a write that took them all away is accepted, then a refusal comes", async () => {
    const at = frieze();
    at.clear();
    await at.end(1, DONE);
    at.paint(RED);
    await at.end(2, REFUSED);
    expect(at.shown()).toBeUndefined();
  });
});

// The Vérif of WF-PLA-0110-A: the colour given to a task of the tree « se retrouve d'une session à
// l'autre ». The register is that of the timelines: the tree holds it with its own preference, and
// a refused colour leaves the screen likewise.
describe("the colours a task tree holds against those its account keeps [WF-PLA-0110-A]", () => {
  it("goes back to the colours read when the write of the tree is refused, and to none once taken away", async () => {
    const writes: { end: (r: Settled) => void }[] = [];
    const write = () =>
      new Promise<Settled>((end) => {
        writes.push({ end });
      });
    const { result } = renderHook(() => {
      const colours = useKeptColours({ project: SAND });
      const writer = useKeptWriter("project", write, colours.settled);
      return { ...colours, writer };
    });
    act(() => {
      result.current.setColours({ project: RED });
      result.current.writer.writeNow({ colors: { project: RED } });
    });
    await act(async () => {
      writes[0]?.end(REFUSED);
      await Promise.resolve();
    });
    expect(result.current.colours).toEqual({ project: SAND });
    act(() => {
      result.current.setColours({});
      result.current.writer.writeNow(null);
    });
    await act(async () => {
      writes[1]?.end(DONE);
      await Promise.resolve();
    });
    act(() => {
      result.current.setColours({ project: GREEN });
      result.current.writer.writeNow({ colors: { project: GREEN } });
    });
    await act(async () => {
      writes[2]?.end(REFUSED);
      await Promise.resolve();
    });
    expect(result.current.colours).toBeUndefined();
  });
});

describe("the colours held over a page read anew [US-4820]", () => {
  it("takes what the page brings once no change waits, and goes back to it on a refusal [US-4820]", async () => {
    const at = frieze();
    at.read(RED);
    expect(at.shown()).toBe(RED);
    at.paint(GREEN);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(RED);
  });

  it("keeps a change in flight over the page read anew, and goes back to that reading if it is refused [US-4820]", async () => {
    const at = frieze();
    at.paint(RED);
    at.read(ORANGE);
    expect(at.shown()).toBe(RED);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(ORANGE);
  });

  it("leaves the colours written when the page read anew says the same as before the write [US-4820]", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, DONE);
    at.read(RED);
    expect(at.shown()).toBe(RED);
    // Put back elsewhere to what the page had read first: it differs from what the account held.
    at.read(SAND);
    expect(at.shown()).toBe(SAND);
  });

  it("ignores a page read before its write ended, a change made elsewhere included [US-4820]", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, dated(DONE, 2000));
    at.read(SAND, 1000);
    expect(at.shown()).toBe(RED);
    // The account holds what was written whole: a third colour read before it is gone from it.
    at.read(ORANGE, 2000);
    expect(at.shown()).toBe(RED);
    at.read(ORANGE, 2001);
    expect(at.shown()).toBe(ORANGE);
  });

  it("ignores a page read before a write lost after it left [US-4820]", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, dated(LOST, 2000));
    at.read(SAND, 1000);
    expect(at.shown()).toBe(RED);
    at.read(SAND, 3000);
    expect(at.shown()).toBe(SAND);
  });

  it("takes a page read before a write the account refused [US-4820]", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, dated(REFUSED, 2000));
    at.read(ORANGE, 1000);
    expect(at.shown()).toBe(ORANGE);
  });

  it("settles by the page read anew what a write lost left unknown [US-4820]", async () => {
    const at = frieze();
    at.paint(RED);
    await at.end(1, LOST);
    at.read(SAND);
    expect(at.shown()).toBe(SAND);
  });

  it("ignores a page read without a session, which bears no date: it says nothing of the account [US-4820]", () => {
    const { result } = renderHook(() => useKeptColours({ [TASK]: SAND }));
    act(() => {
      result.current.reread(undefined, undefined, false);
    });
    expect(result.current.colours).toEqual({ [TASK]: SAND });
  });
});

/**
 * The colours of a task tree and their writer, over a service whose every write waits to be ended
 * by the test, with the colours it then says it keeps.
 */
function tree(kept: Colors) {
  const writes: { readonly sent: Coloured; end: (r: Dated<Coloured>) => void }[] = [];
  const write = (_key: string, sent: Coloured) =>
    new Promise<Dated<Coloured>>((end) => {
      writes.push({ sent, end });
    });
  const { result } = renderHook(() => {
    const colours = useAnsweredColours(kept);
    const writer = useKeptWriter("project", write, colours.settled);
    return { ...colours, writer };
  });
  const shown = () => result.current.colours;
  /** Add colours to those of the screen, written at once or left to wait for their pause. */
  const give = (colors: Colors, how: "writeNow" | "record") => {
    act(() => {
      const next = { ...shown(), ...colors };
      result.current.setColours(next);
      result.current.writer[how]({ colors: next });
    });
  };
  return {
    shown,
    paint: (colors: Colors) => {
      give(colors, "writeNow");
    },
    paintLater: (colors: Colors) => {
      give(colors, "record");
    },
    pause: () => {
      act(() => {
        result.current.writer.flush();
      });
    },
    end: async (rank: number, answer: Dated<Coloured>) => {
      await act(async () => {
        writes[rank - 1]?.end(answer);
        await Promise.resolve();
      });
    },
    sent: (rank: number) => writes[rank - 1]?.sent?.colors,
  };
}

/** The answer of an accepted write: the colours the account keeps. */
function keeps(colors: Colors): Dated<Coloured> {
  return { kind: "done", data: { colors } };
}

const GONE = "01926f3a-7c00-7000-8000-00000000ffff";
const OTHER = "01926f3a-7c00-7000-8000-000000000102";

describe("the colours a task tree takes from the answer of the account, which withdraws some [US-5500]", () => {
  it("takes the colours kept, and the next gesture no longer sends the one withdrawn [US-5500]", async () => {
    const at = tree({ [GONE]: SAND });
    at.paint({ [TASK]: RED });
    expect(at.sent(1)).toEqual({ [GONE]: SAND, [TASK]: RED });
    await at.end(1, keeps({ [TASK]: RED }));
    expect(at.shown()).toEqual({ [TASK]: RED });
    at.paint({ [OTHER]: GREEN });
    expect(at.sent(2)).toEqual({ [TASK]: RED, [OTHER]: GREEN });
  });

  it("takes no colour when the account keeps none [US-5500]", async () => {
    const at = tree({});
    at.paint({ [GONE]: RED });
    await at.end(1, { kind: "done", data: null });
    expect(at.shown()).toBeUndefined();
  });

  it("leaves a gesture that waits as it is when the answer to the one before comes, then takes its own [US-5500]", async () => {
    const at = tree({ [GONE]: SAND });
    at.paint({ [TASK]: RED });
    at.paintLater({ [TASK]: GREEN });
    await at.end(1, keeps({ [TASK]: RED }));
    expect(at.shown()?.[TASK]).toBe(GREEN);
    at.pause();
    expect(at.sent(2)?.[TASK]).toBe(GREEN);
    await at.end(2, keeps({ [TASK]: GREEN }));
    expect(at.shown()).toEqual({ [TASK]: GREEN });
  });

  it("leaves a gesture in flight as it is, and goes back to the colours kept if it is refused [US-5500]", async () => {
    const at = tree({ [GONE]: SAND });
    at.paint({ [TASK]: RED });
    at.paint({ [TASK]: GREEN });
    await at.end(1, keeps({ [TASK]: RED }));
    expect(at.shown()?.[TASK]).toBe(GREEN);
    await at.end(2, REFUSED);
    expect(at.shown()).toEqual({ [TASK]: RED });
  });

  it("does not take the answer of a write that a later one, already answered, replaced [US-5500]", async () => {
    const at = tree({ [GONE]: SAND });
    at.paint({ [TASK]: RED });
    at.paint({ [TASK]: GREEN });
    await at.end(2, keeps({ [TASK]: GREEN }));
    await at.end(1, keeps({ [TASK]: RED }));
    expect(at.shown()).toEqual({ [TASK]: GREEN });
  });
});
