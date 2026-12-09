// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { SidebarProvider } from "@/components/ui/sidebar";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { ProjectSwitcher } from "./project-switcher";
import { ShowProject, ShownProjectProvider } from "./shown-project";

const project = example("project") as components["schemas"]["Project"];

// The address the browser shows: the screen of the project.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => `/projects/${project.project_id}`,
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the project the side bar names, cut to its room", () => {
  it("says its code and label whole in the tooltip of its button, never in a title [US-3780]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <ShownProjectProvider>
          <ShowProject project={{ ...project, code: "PRJ-001" }} />
          <SidebarProvider>
            <ProjectSwitcher permissions={[]} />
          </SidebarProvider>
        </ShownProjectProvider>
      </NextIntlClientProvider>,
    );
    const button = await screen.findByRole("button", { name: new RegExp(project.label) });
    expect(button.querySelector("[title]")).toBeNull();
    vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockReturnValue(300);
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(80);
    await userEvent.hover(button);
    const tip = await screen.findByRole("tooltip");
    expect(tip).toHaveTextContent(project.label);
    expect(tip).toHaveTextContent("PRJ-001");
    expect(button.querySelector("[title]")).toBeNull();
  });

  it("says the state of the project by its menu variant, without a fill [US-4210]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <ShownProjectProvider>
          <ShowProject project={{ ...project, code: "PRJ-001" }} />
          <SidebarProvider>
            <ProjectSwitcher permissions={[]} />
          </SidebarProvider>
        </ShownProjectProvider>
      </NextIntlClientProvider>,
    );
    const badge = await screen.findByRole("img", {
      name: CATALOGUES.fr.enums.ProjectState[project.state],
    });
    expect(badge).toHaveClass("text-sidebar-muted-foreground");
    expect(badge.className).not.toMatch(/\bbg-|text-state-/);
    expect(badge.querySelector("svg")).not.toBeNull();
  });

  it("opens none unfolded when nothing is cut [US-3780]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <ShownProjectProvider>
          <ShowProject project={{ ...project, code: "PRJ-001" }} />
          <SidebarProvider>
            <ProjectSwitcher permissions={[]} />
          </SidebarProvider>
        </ShownProjectProvider>
      </NextIntlClientProvider>,
    );
    const button = await screen.findByRole("button", { name: new RegExp(project.label) });
    await userEvent.hover(button);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});
