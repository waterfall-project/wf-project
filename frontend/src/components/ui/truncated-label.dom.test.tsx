// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { TruncatedLabel } from "@/components/ui/truncated-label";

/** Give every box the widths of its content and of its room. */
function sized(scrollWidth: number, clientWidth: number) {
  Object.defineProperty(HTMLElement.prototype, "scrollWidth", {
    configurable: true,
    get: () => scrollWidth,
  });
  Object.defineProperty(HTMLElement.prototype, "clientWidth", {
    configurable: true,
    get: () => clientWidth,
  });
}

afterEach(() => {
  Reflect.deleteProperty(HTMLElement.prototype, "scrollWidth");
  Reflect.deleteProperty(HTMLElement.prototype, "clientWidth");
});

describe("a truncated label", () => {
  it("bears its whole text as a tooltip when it is cut [US-3780]", () => {
    sized(300, 120);
    render(<TruncatedLabel>Retard de livraison des équipements</TruncatedLabel>);
    const label = screen.getByText("Retard de livraison des équipements");
    fireEvent.mouseEnter(label);
    expect(label.getAttribute("title")).toBe("Retard de livraison des équipements");
  });

  it("bears none when it reads whole [US-3780]", () => {
    sized(100, 120);
    render(<TruncatedLabel>Études</TruncatedLabel>);
    const label = screen.getByText("Études");
    fireEvent.mouseEnter(label);
    expect(label.hasAttribute("title")).toBe(false);
  });

  it("adds the classes of its caller to the ellipsis of its box [US-3780]", () => {
    sized(100, 120);
    render(<TruncatedLabel className="min-w-0 font-semibold">Études</TruncatedLabel>);
    const label = screen.getByText("Études");
    expect(label).toHaveClass("truncate", "min-w-0", "font-semibold");
  });
});
