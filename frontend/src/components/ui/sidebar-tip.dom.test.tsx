// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SidebarMenuButton, SidebarProvider } from "@/components/ui/sidebar";
import { CATALOGUES } from "@/i18n/catalogues";

afterEach(() => {
  vi.restoreAllMocks();
});

/** An entry that cuts its label, unfolded, with the pointer handlers a caller may give. */
function entry(handlers: { onPointerEnter?: () => void; onPointerLeave?: () => void } = {}) {
  render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <SidebarProvider>
        <SidebarMenuButton tooltip="Whole label" tipWhenCut {...handlers}>
          <span className="truncate">Whole label</span>
        </SidebarMenuButton>
      </SidebarProvider>
    </NextIntlClientProvider>,
  );
  return screen.getByRole("button");
}

/** Give every box a text wider (or not) than its room. */
function cut(wide: boolean) {
  vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockReturnValue(wide ? 300 : 50);
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(80);
}

describe("the tooltip of an entry whose text is cut, unfolded", () => {
  it("opens on the keyboard focus only for what the pointer found cut, and forgets it once the pointer leaves [US-3780] [#5326]", async () => {
    const button = entry();
    cut(true);
    await userEvent.hover(button);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Whole label");
    await userEvent.unhover(button);
    // Nothing is cut any more, and the text was measured at the entry of the pointer only.
    cut(false);
    await userEvent.tab();
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("composes the handlers of its caller with the measure, never replaces it [US-3780] [#5326]", async () => {
    const onPointerEnter = vi.fn();
    const onPointerLeave = vi.fn();
    const button = entry({ onPointerEnter, onPointerLeave });
    cut(true);
    await userEvent.hover(button);
    expect(onPointerEnter).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Whole label");
    await userEvent.unhover(button);
    expect(onPointerLeave).toHaveBeenCalledTimes(1);
  });
});
