// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { createRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { gestureBegun, holdNavigation } from "@/navigation/held-writes";

import { FilterChips } from "./filter-bar";
import type { FilterChip } from "./filter-chips";
import { PendingAddress } from "./pending-address";

// The chips of the filters on, lifted while a write of the screen is under way (US-3900b, #5593).
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r",
  useSearchParams: () => new URLSearchParams(page.search),
}));

const STATES: FilterChip = { key: "states", name: "État", value: "Actifs", params: ["states"] };
const ORIGINS: FilterChip = {
  key: "origins",
  name: "Origine",
  value: "Locale",
  params: ["origins"],
};

describe("the focus beside a chip lifted while a write is under way", () => {
  let release: () => void = () => undefined;
  beforeEach(() => {
    router.push.mockReset();
    router.replace.mockReset();
    router.refresh.mockReset();
    page.search = "";
  });
  afterEach(() => {
    release();
  });

  const opener = createRef<HTMLButtonElement>();
  const bar = (chips: FilterChip[]) => (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <button ref={opener} type="button">
          Filtres
        </button>
        <FilterChips chips={chips} page={undefined} every={[]} toggle={opener} />
      </PendingAddress>
    </NextIntlClientProvider>
  );

  /** A write under way, and its answer. */
  function written(): () => Promise<void> {
    let answer: (applied: boolean) => void = () => undefined;
    gestureBegun();
    release = holdNavigation(
      new Promise<boolean>((resolve) => {
        answer = resolve;
      }),
    );
    return async () => {
      await act(async () => {
        answer(true);
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
    };
  }

  it("goes to the cross of the next chip once the write answered and the address shows the chip gone [US-3900b] [#5593]", async () => {
    const answer = written();
    page.search = "states=active&origins=local";
    const { rerender } = render(bar([STATES, ORIGINS]));
    await userEvent.click(screen.getByRole("button", { name: "Retirer le filtre État : Actifs" }));
    expect(router.push).not.toHaveBeenCalled();
    await answer();
    expect(router.push).toHaveBeenCalledOnce();
    page.search = "origins=local";
    rerender(bar([ORIGINS]));
    expect(
      screen.getByRole("button", { name: "Retirer le filtre Origine : Locale" }),
    ).toHaveFocus();
  });

  it("goes to the button of the filters when the only chip is lifted [US-3900b] [#5593]", async () => {
    const answer = written();
    page.search = "states=active";
    const { rerender } = render(bar([STATES]));
    await userEvent.click(screen.getByRole("button", { name: "Retirer le filtre État : Actifs" }));
    await answer();
    page.search = "";
    rerender(bar([]));
    expect(opener.current).toHaveFocus();
  });
});
