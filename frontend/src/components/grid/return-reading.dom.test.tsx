// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { forgetTraversals, TRAVERSAL_WINDOW, useReadOnReturn } from "./return-reading";

const router = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

function Grid() {
  useReadOnReturn();
  return null;
}

describe("the grid found again by the history", () => {
  beforeEach(() => {
    router.refresh.mockClear();
    forgetTraversals();
  });
  afterEach(cleanup);

  it("reads its screen anew once, at the address it is at, when a traversal of the history mounted it [US-3920]", () => {
    window.dispatchEvent(new PopStateEvent("popstate"));
    render(<Grid />);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(router.push).not.toHaveBeenCalled();
    expect(router.replace).not.toHaveBeenCalled();
    // The traversal is spent: the next grid mounted reads nothing anew.
    cleanup();
    render(<Grid />);
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads nothing anew when it was mounted by a link, or long after a traversal [US-3920]", () => {
    render(<Grid />);
    cleanup();
    expect(router.refresh).not.toHaveBeenCalled();
    const now = vi.spyOn(performance, "now");
    now.mockReturnValue(1000);
    window.dispatchEvent(new PopStateEvent("popstate"));
    now.mockReturnValue(1000 + TRAVERSAL_WINDOW + 1);
    render(<Grid />);
    now.mockRestore();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("reads its screen anew when the browser shows its page again from its cache, not when it shows it for the first time [US-3920]", () => {
    render(<Grid />);
    const show = (persisted: boolean) => {
      const event = new Event("pageshow");
      Object.defineProperty(event, "persisted", { value: persisted });
      window.dispatchEvent(event);
    };
    show(false);
    expect(router.refresh).not.toHaveBeenCalled();
    show(true);
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });
});
