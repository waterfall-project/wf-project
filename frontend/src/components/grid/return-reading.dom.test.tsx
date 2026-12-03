// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { forgetTraversals, useReadOnReturn } from "./return-reading";

const router = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

function Grid() {
  useReadOnReturn();
  return null;
}

/** The traversal of the history, as the browser tells it. */
function traverse() {
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/** The end of the task running: what was put off to after it runs. */
function endTask() {
  vi.runOnlyPendingTimers();
}

describe("the grid found again by the history", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    router.refresh.mockClear();
    forgetTraversals();
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("reads its screen anew once, at the address it is at, when it was mounted within the traversal, before it was told [US-3920]", () => {
    // As React renders the page the router restores: within the listener of Next, ahead of ours.
    render(<Grid />);
    traverse();
    expect(router.refresh).not.toHaveBeenCalled();
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(router.push).not.toHaveBeenCalled();
    expect(router.replace).not.toHaveBeenCalled();
    // The traversal is spent: the next grid mounted reads nothing anew.
    cleanup();
    render(<Grid />);
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads its screen anew when it was mounted within the traversal, after it was told [US-3920]", () => {
    traverse();
    render(<Grid />);
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads nothing anew when it was mounted by a link, nor in a task after the traversal [US-3920]", () => {
    render(<Grid />);
    endTask();
    cleanup();
    traverse();
    endTask();
    // A page the router had to fetch on the way back: mounted later, read anew already.
    render(<Grid />);
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("reads its screen anew when the browser shows its page again from its cache, not when it shows it for the first time [US-3920]", () => {
    render(<Grid />);
    endTask();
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
