// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const router = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

/** The hook of a module read afresh: no traversal noted by an earlier test. */
let useReadOnReturn: () => void;
/** The store of the writes under way the hook reads, read afresh with it. */
let holdNavigation: (write: Promise<boolean>) => () => void;

function Grid() {
  useReadOnReturn();
  return null;
}

/** A link followed: an entry of its own, pushed. */
function follow(address: string) {
  window.history.pushState(null, "", address);
}

/** The traversal of the history to an address, as the browser tells it: moved, then told. */
function traverse(address: string) {
  window.history.replaceState(null, "", address);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/** The end of the task running: what was put off to after it runs. */
function endTask() {
  vi.runOnlyPendingTimers();
}

/** The Navigation API of the browser, on the entry of this key. */
function onEntry(key: string) {
  Object.defineProperty(window, "navigation", {
    configurable: true,
    value: { currentEntry: { key } },
  });
}

describe("the grid found again by the history", () => {
  beforeEach(async () => {
    vi.useFakeTimers();
    router.refresh.mockClear();
    vi.resetModules();
    ({ useReadOnReturn } = await import("./return-reading"));
    ({ holdNavigation } = await import("@/navigation/held-writes"));
    follow("/projects/p/planning");
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    Reflect.deleteProperty(window, "navigation");
  });

  it("reads its screen anew once, at the address it is at, when it was mounted within the traversal, before it was told [US-3920]", () => {
    follow("/projects/p/estimate");
    // As React renders the page the router restores: within the listener of Next, ahead of ours.
    window.history.replaceState(null, "", "/projects/p/planning");
    render(<Grid />);
    window.dispatchEvent(new PopStateEvent("popstate"));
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

  it("reads its screen anew when it was mounted after the traversal was told, in the same task [US-3920]", () => {
    traverse("/projects/p/planning");
    render(<Grid />);
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  // What is held when React renders the page restored after the task of the traversal (a
  // transition, its scheduler, another engine): the grid still reads anew, once.
  it("reads its screen anew when it was mounted in a task after that of the traversal [US-3920]", () => {
    traverse("/projects/p/planning");
    endTask();
    endTask();
    render(<Grid />);
    expect(router.refresh).not.toHaveBeenCalled();
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads anew once for the screen when two grids of it are mounted by the traversal [US-3920]", () => {
    traverse("/projects/p/planning");
    render(
      <>
        <Grid />
        <Grid />
      </>,
    );
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads nothing anew when it was mounted by a link [US-3920]", () => {
    render(<Grid />);
    endTask();
    cleanup();
    follow("/projects/p/estimate");
    render(<Grid />);
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("reads nothing anew when a link was followed after the traversal, in the same task, and its grid mounted [US-3920]", () => {
    traverse("/projects/p/planning");
    follow("/projects/p/estimate");
    render(<Grid />);
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
    // The traversal is spent by that grid: a link back to its address reads nothing anew either.
    cleanup();
    follow("/projects/p/planning");
    render(<Grid />);
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("tells the entry by the key of the Navigation API, where the browser gives one: a link to the same address reads nothing anew [US-3920]", () => {
    onEntry("traversed");
    traverse("/projects/p/planning");
    onEntry("pushed");
    window.history.pushState(null, "", "/projects/p/planning");
    render(<Grid />);
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  // #5539: a search or a sort pushes an entry by `router.push` and the grid stays mounted; the way
  // back to the entry before it mounts nothing.
  it("reads its screen anew once when the history is traversed back to a search of its own, staying mounted, not when the search is pushed [US-3920]", () => {
    render(<Grid />);
    endTask();
    follow("/projects/p/planning?q=Installation");
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
    traverse("/projects/p/planning");
    expect(router.refresh).not.toHaveBeenCalled();
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(router.push).not.toHaveBeenCalled();
    expect(router.replace).not.toHaveBeenCalled();
    // The traversal is spent: a grid mounted next on the same entry reads nothing anew.
    cleanup();
    render(<Grid />);
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads anew once for the screen when two grids of it stay mounted across a traversal [US-3920]", () => {
    render(
      <>
        <Grid />
        <Grid />
      </>,
    );
    endTask();
    follow("/projects/p/planning?sort=label");
    traverse("/projects/p/planning");
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("decides nothing once unmounted by the traversal: the grid mounted in its place reads anew, once [US-3920]", () => {
    render(<Grid />);
    endTask();
    follow("/projects/p/estimate");
    traverse("/projects/p/planning");
    cleanup();
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
    render(<Grid />);
    endTask();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads its screen anew when the browser shows its page again from its cache, once for two grids, not when it shows it for the first time [US-3920]", () => {
    render(
      <>
        <Grid />
        <Grid />
      </>,
    );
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

  // #5564: the history traversed back to a search of its own while a cell is written — a traversal
  // holds no write back, as a link does —: the reading anew waits for the answer, or it would read
  // the row before the write, and its next entry would be refused as stale.
  it("reads its screen anew once the write under way as the history is traversed has answered, never before (#5564) [US-3920]", async () => {
    render(<Grid />);
    endTask();
    follow("/projects/p/planning?q=Installation");
    const answer = underWay();
    traverse("/projects/p/planning");
    endTask();
    expect(router.refresh).not.toHaveBeenCalled();
    await answer();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("reads nothing anew once unmounted while it waited for a write under way (#5564) [US-3920]", async () => {
    render(<Grid />);
    endTask();
    follow("/projects/p/planning?q=Installation");
    const answer = underWay();
    traverse("/projects/p/planning");
    endTask();
    cleanup();
    await answer();
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

/**
 * A write under way, as a grid holds the navigations for it; gives back its answer, applied, once
 * the promises it settles have run.
 */
function underWay(): () => Promise<void> {
  let answer: (applied: boolean) => void = () => undefined;
  holdNavigation(
    new Promise<boolean>((resolve) => {
      answer = resolve;
    }),
  );
  return async () => {
    answer(true);
    await vi.advanceTimersByTimeAsync(0);
  };
}
