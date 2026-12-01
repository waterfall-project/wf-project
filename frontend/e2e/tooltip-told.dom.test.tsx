// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The guard of the legibility that reads the tooltip of a command counts an open tooltip, the
 * control's own, that says the box — never a closed one left in the document, another target's, or
 * an open one of the control that does not say it (US-3780, #5326). The tooltips are the real ones,
 * of Radix, as the application renders them: `CommandTooltip` (the help carried by an `aria-label`
 * copy) and `SidebarMenuButton` (the content itself carries the role).
 */
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { SidebarMenuButton, SidebarProvider } from "@/components/ui/sidebar";
import { CATALOGUES } from "@/i18n/catalogues";

import { toldByItsTooltip } from "./tooltip-told";

const LABEL = "Long label of the entry";

afterEach(() => {
  vi.restoreAllMocks();
});

function inFrench(children: ReactNode) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      {children}
    </NextIntlClientProvider>,
  );
}

/** The box a button holds. */
function boxOf(name: string): Element {
  const box = screen.getByRole("button", { name }).querySelector(".truncate");
  if (box === null) {
    throw new Error("no box");
  }
  return box;
}

/** A command whose button cuts `shown`, its tooltip saying `label` and a help. */
function command(shown: string, label: string, name: string) {
  return (
    <CommandTooltip label={label} help="Says what the command does." keys={undefined}>
      <button type="button" aria-label={name}>
        <span className="truncate">{shown}</span>
      </button>
    </CommandTooltip>
  );
}

describe("the tooltip that tells a cut box in a button [US-3780]", () => {
  it("counts the open tooltip of a command, which names the box on a line of its own", async () => {
    inFrench(command(LABEL, LABEL, "First"));
    await userEvent.hover(screen.getByRole("button"));
    await waitFor(() => {
      expect(toldByItsTooltip(boxOf("First"))).toBe(true);
    });
  });

  it("counts the open tooltip of an entry whose content carries the role itself", async () => {
    inFrench(
      <SidebarProvider>
        <SidebarMenuButton tooltip="CODE — Long label" tipWhenCut>
          <span className="truncate">Long label</span>
        </SidebarMenuButton>
      </SidebarProvider>,
    );
    vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockReturnValue(300);
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(80);
    await userEvent.hover(screen.getByRole("button"));
    await screen.findByRole("tooltip");
    // The box says the label side of "code — label".
    expect(toldByItsTooltip(boxOf("Long label"))).toBe(true);
  });

  it("does not count an open tooltip of the control that does not say the box", async () => {
    inFrench(command(LABEL, "Another name", "First"));
    await userEvent.hover(screen.getByRole("button"));
    await screen.findByRole("tooltip");
    expect(toldByItsTooltip(boxOf("First"))).toBe(false);
  });

  it("does not count the open tooltip of another target, which says the same text", async () => {
    inFrench(
      <>
        {command(LABEL, LABEL, "First")}
        {command(LABEL, LABEL, "Second")}
      </>,
    );
    await userEvent.hover(screen.getByRole("button", { name: "Second" }));
    await screen.findByRole("tooltip");
    expect(toldByItsTooltip(boxOf("Second"))).toBe(true);
    expect(toldByItsTooltip(boxOf("First"))).toBe(false);
  });

  it.each([
    [
      "the pointer leaving the control",
      async () => {
        await userEvent.unhover(screen.getByRole("button"));
        // Out of the grace area of the tooltip, which Radix keeps while the pointer may reach it.
        await userEvent.pointer({ target: document.body, coords: { clientX: 900, clientY: 900 } });
      },
    ],
    ["the Escape key", () => userEvent.keyboard("{Escape}")],
  ])(
    "does not count a tooltip that is closing, though its node is still in the document: %s",
    async (_, close) => {
      inFrench(command(LABEL, LABEL, "First"));
      // The exit of the real tooltip is an animation, which Radix waits for before it removes the
      // node: jsdom plays none, so `animationName: "exit"` is named for a closed tooltip. Only the
      // Presence of Radix reads it, to keep the node mounted (the guard, `toldByItsTooltip`, reads
      // `data-state` alone); the node stays in the document until `vi.restoreAllMocks`.
      const style = window.getComputedStyle.bind(window);
      vi.spyOn(window, "getComputedStyle").mockImplementation((el, pseudo) => {
        const computed = style(el, pseudo);
        return el.getAttribute("data-slot") === "tooltip-content"
          ? new Proxy(computed, {
              get: (target, key) =>
                key === "animationName"
                  ? el.getAttribute("data-state") === "closed"
                    ? "exit"
                    : "none"
                  : (Reflect.get(target, key, target) as unknown),
            })
          : computed;
      });
      await userEvent.hover(screen.getByRole("button"));
      const tooltip = await screen.findByRole("tooltip");
      const content = tooltip.closest('[data-slot="tooltip-content"]');
      expect(toldByItsTooltip(boxOf("First"))).toBe(true);
      await close();
      await waitFor(() => {
        expect(content?.getAttribute("data-state")).toBe("closed");
      });
      // The node is still in the document, closed: the guard does not count it.
      expect(content?.isConnected).toBe(true);
      expect(toldByItsTooltip(boxOf("First"))).toBe(false);
    },
  );

  it("reads a box of the page by its own title", () => {
    document.body.innerHTML = '<span class="truncate" title="Whole">Whole</span>';
    const box = document.querySelector(".truncate");
    expect(box === null ? undefined : toldByItsTooltip(box)).toBe(true);
  });
});
