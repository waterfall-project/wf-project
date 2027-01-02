// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The default of the link of the front. Outside a build of production, the link of Next prefetches
 * nothing whatever it is asked: its property is what a test can hold, so it is replaced here by an
 * anchor that says what it was given.
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AppLink } from "./app-link";

vi.mock("next/link", async () => import("@/test/next-link"));

describe("the link of the front", () => {
  it("asks Next to prefetch nothing [US-5730]", () => {
    render(<AppLink href="/projects">Projects</AppLink>);
    const link = screen.getByRole("link", { name: "Projects" });
    expect(link).toHaveAttribute("href", "/projects");
    expect(link).toHaveAttribute("data-prefetch", "false");
  });

  it("prefetches when its caller asks [US-5730]", () => {
    render(
      <AppLink href="/projects" prefetch>
        Projects
      </AppLink>,
    );
    expect(screen.getByRole("link")).toHaveAttribute("data-prefetch", "true");
  });
});
