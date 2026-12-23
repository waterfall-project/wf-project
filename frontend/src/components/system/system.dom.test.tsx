// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, renderHook, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import PageError from "@/app/error";
import type { components } from "@/api/generated/schema";
import { buttonVariants } from "@/components/ui/button";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { loadDocument } from "@/navigation/document";

import { useBrowserLocale } from "./browser-locale";
import { NoProjects, ReferenceIncomplete } from "./empty-states";
import {
  type BoundaryError,
  componentDigest,
  correlationDigest,
  failureOf,
  isPlatformComponent,
  ACCOUNT_DEACTIVATED_DIGEST,
  ACCOUNT_NOT_ADMITTED_DIGEST,
  SESSION_LOST_DIGEST,
  SESSION_REQUIRED_DIGEST,
  SIGN_IN_REFUSED_DIGEST,
  SESSION_REVOKED_DIGEST,
  UNREACHABLE_DIGEST,
} from "./failure";
import { RESTORATION_POLL, UNREAD_LIMIT, useRestorationPhase } from "./maintenance";
import { ScreenSkeleton } from "./screen-skeleton";
import { SCREEN } from "@/components/shell/page-header";
import { SystemFailure } from "./system-failure";

type ReferenceReadiness = components["schemas"]["ReferenceReadiness"];

// The address the browser shows, as the router of Next gives it to a client component.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => "/portfolio/projects",
  useSearchParams: () => new URLSearchParams("as_of=2026-05-31"),
}));

// A whole document loaded: the sign-in page, which the test only records.
vi.mock("@/navigation/document", () => ({ loadDocument: vi.fn() }));

// The probe that says the maintenance of a restoration: the platform serves, unless a test says
// not.
const readLiveness = vi.hoisted(() =>
  vi.fn<() => Promise<"ok" | "maintenance" | "maintenance_abandoned" | "unreachable">>(() =>
    Promise.resolve("ok"),
  ),
);

vi.mock("@/api/actions/backups", () => ({ readLiveness }));

// The read of the task a restoration is followed by.
const readBackgroundTask = vi.hoisted(() => vi.fn());

vi.mock("@/api/actions/tasks", () => ({ readBackgroundTask }));

/** Render in a language, as the shell hands its texts to a screen. */
function inLanguage(children: ReactNode, locale: Locale = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      {children}
    </NextIntlClientProvider>,
  );
}

/** An error as Next forwards it from the server in production: a generic message, a digest. */
function forwarded(digest: string): BoundaryError {
  return Object.assign(new Error("An error occurred in the Server Components render."), {
    digest,
  });
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.mocked(loadDocument).mockClear();
});

describe("the screen of failure", () => {
  it("announces the API out of reach as such, and offers to try again", async () => {
    const retry = vi.fn();
    const { container } = inLanguage(
      <SystemFailure error={forwarded(UNREACHABLE_DIGEST)} retry={retry} />,
    );
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(
      "Service injoignable" +
        "Le service ne répond pas : l’écran n’a pas pu lire ses données. " +
        "Réessayez dans un instant.",
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Service injoignable");
    expect(alert).not.toHaveTextContent("Référence");
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(retry).toHaveBeenCalledOnce();
    await expectAccessible(container);
  });

  it("is set in the airy column, its title at the size of the airy ones, « Réessayer » an outlined command of the screen (US-2130)", () => {
    inLanguage(<SystemFailure error={forwarded(UNREACHABLE_DIGEST)} retry={vi.fn()} />);
    expect(screen.getByRole("main")).toHaveClass(...SCREEN.airy.split(" "));
    expect(screen.getByRole("heading", { level: 1 })).toHaveClass("text-xl");
    const retry = screen.getByRole("button", { name: "Réessayer" });
    expect(retry).toHaveClass(...buttonVariants({ variant: "outline", size: "sm" }).split(" "));
    expect(retry).not.toHaveClass("bg-primary");
  });

  it("tells an unexpected error apart, with the reference that finds it in the logs", async () => {
    const { container } = inLanguage(
      <SystemFailure error={forwarded(correlationDigest("req-7f3a"))} retry={vi.fn()} />,
      "en",
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Unexpected error");
    expect(screen.getByRole("alert")).toHaveTextContent("Reference: req-7f3a");
    expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
    await expectAccessible(container);
  });

  it("shows the digest Next computed as the reference of an error without a correlation identifier", () => {
    inLanguage(<SystemFailure error={forwarded("2894650101")} retry={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Référence : 2894650101");
  });

  it("leads a read the front held no session for to the sign-in page at once, without a click [WF-SEC-0020-A]", async () => {
    inLanguage(<SystemFailure error={forwarded(SESSION_LOST_DIGEST)} retry={vi.fn()} />);
    const signIn = `/login?next=${encodeURIComponent("/portfolio/projects?as_of=2026-05-31")}`;
    // Once the probe has said no restoration holds the platform.
    await vi.waitFor(() => {
      expect(loadDocument).toHaveBeenCalledExactlyOnceWith(signIn);
    });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Session requise");
    expect(screen.getByRole("link", { name: "Se connecter" })).toHaveAttribute("href", signIn);
  });

  it("says a restoration under way in place of the failure, every user signed out, then the way to sign in again once it is done", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      readLiveness.mockResolvedValueOnce("maintenance").mockResolvedValueOnce("ok");
      inLanguage(<SystemFailure error={forwarded(SESSION_LOST_DIGEST)} retry={vi.fn()} />);
      const said = await screen.findByRole("status", {
        name: "Restauration de la plateforme en cours",
      });
      expect(said).toHaveTextContent(
        "La plateforme est en maintenance le temps de sa restauration : tous les utilisateurs ont été déconnectés",
      );
      // A lost session does not lead to the sign-in page while the platform answers nothing.
      expect(loadDocument).not.toHaveBeenCalled();
      expect(screen.queryByRole("alert")).toBeNull();
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      expect(said).toHaveTextContent("Restauration terminée");
      expect(within(said).getByRole("link", { name: "Se connecter" })).toHaveAttribute(
        "href",
        expect.stringContaining("/login?"),
      );
    } finally {
      vi.useRealTimers();
    }
  });

  it("says a restoration abandoned in place of the failure — the platform stays under maintenance until the operator acts — then the maintenance it is once restored again [US-2940] [WF-ARC-0090-A]", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      readLiveness
        .mockResolvedValueOnce("maintenance_abandoned")
        .mockResolvedValueOnce("maintenance")
        .mockResolvedValueOnce("ok");
      inLanguage(<SystemFailure error={forwarded(SESSION_LOST_DIGEST)} retry={vi.fn()} />);
      const said = await screen.findByRole("status", {
        name: "Restauration abandonnée : la plateforme reste en maintenance",
      });
      expect(said).toHaveTextContent("La restauration a été abandonnée");
      expect(said).toHaveTextContent("ne la quittera pas d’elle-même");
      expect(said).toHaveTextContent("documentation d’exploitation");
      expect(screen.queryByRole("link", { name: "Se connecter" })).toBeNull();
      expect(loadDocument).not.toHaveBeenCalled();
      expect(screen.queryByRole("alert")).toBeNull();
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      expect(
        screen.getByRole("status", { name: "Restauration de la plateforme en cours" }),
      ).toHaveTextContent("tous les utilisateurs ont été déconnectés");
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      expect(
        screen.getByRole("status", { name: "Restauration de la plateforme en cours" }),
      ).toHaveTextContent("Restauration terminée");
    } finally {
      vi.useRealTimers();
    }
  });

  it("offers a read the API refused for want of a session the sign-in page, and goes nowhere by itself [WF-SEC-0020-A]", async () => {
    const { container } = inLanguage(
      <SystemFailure error={forwarded(SESSION_REQUIRED_DIGEST)} retry={vi.fn()} />,
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Session requise");
    expect(screen.getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      `/login?next=${encodeURIComponent("/portfolio/projects?as_of=2026-05-31")}`,
    );
    expect(loadDocument).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).not.toHaveTextContent("Référence");
    await expectAccessible(container);
  });

  it("says a read without a session after a sign-in the realm refused as that refusal, offers the sign-in page by a link, and goes nowhere by itself [WF-SEC-0020-A]", async () => {
    const { container } = inLanguage(
      <SystemFailure error={forwarded(SIGN_IN_REFUSED_DIGEST)} retry={vi.fn()} />,
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Connexion refusée");
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Le fournisseur d’identité a refusé la connexion",
    );
    expect(screen.getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      `/login?next=${encodeURIComponent("/portfolio/projects?as_of=2026-05-31")}`,
    );
    expect(loadDocument).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Réessayer" })).toBeVisible();
    await expectAccessible(container);
  });

  it("offers a read refused as of a session closed a sign-in that asks for the identifiers again, and goes nowhere by itself (#855) [WF-SEC-0020-A]", async () => {
    const { container } = inLanguage(
      <SystemFailure error={forwarded(SESSION_REVOKED_DIGEST)} retry={vi.fn()} />,
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Session fermée");
    expect(screen.getByRole("alert")).toHaveTextContent("saisissant à nouveau vos identifiants");
    expect(screen.getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      `/login?next=${encodeURIComponent("/portfolio/projects?as_of=2026-05-31")}&reauthenticate=1`,
    );
    expect(loadDocument).not.toHaveBeenCalled();
    await expectAccessible(container);
  });

  it("says a read refused because the account is deactivated, without leading to the sign-in page, which would loop", async () => {
    const { container } = inLanguage(
      <SystemFailure error={forwarded(ACCOUNT_DEACTIVATED_DIGEST)} retry={vi.fn()} />,
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Compte désactivé");
    expect(screen.queryByRole("link", { name: "Se connecter" })).toBeNull();
    await expectAccessible(container);
  });

  it("says a read refused because Waterfall does not admit the account, never as deactivated, without leading to the sign-in page (#664)", () => {
    inLanguage(<SystemFailure error={forwarded(ACCOUNT_NOT_ADMITTED_DIGEST)} retry={vi.fn()} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Compte non admis");
    expect(screen.getByRole("alert")).not.toHaveTextContent("désactivé");
    expect(screen.queryByRole("link", { name: "Se connecter" })).toBeNull();
    // The way out of the session of the realm, which would sign the account in again.
    expect(screen.getByRole("link", { name: "Se déconnecter" })).toHaveAttribute(
      "href",
      "/auth/sign-out",
    );
  });

  it.each([
    ["fr", "Composant indisponible", "Composant indisponible : Fournisseur d’identité"],
    ["en", "Component unavailable", "Unavailable component: Identity provider"],
  ] as const)(
    "names the component of the platform a read was refused for, in the words of the catalogue, never an unexpected error (%s) [WF-EXP-0040-A]",
    async (locale, title, named) => {
      const { container } = inLanguage(
        <SystemFailure error={forwarded(componentDigest("identity_provider"))} retry={vi.fn()} />,
        locale,
      );
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(title);
      const alert = screen.getByRole("alert");
      expect(alert).toHaveTextContent(named);
      expect(alert).not.toHaveTextContent(/Référence|Reference/);
      expect(screen.getByRole("button", { name: /Réessayer|Try again/ })).toBeVisible();
      await expectAccessible(container);
    },
  );

  it("knows the front among the components of the platform, and names it behind a digest [US-2880] [WF-OBS-0030-A]", () => {
    expect(isPlatformComponent("front")).toBe(true);
    expect(isPlatformComponent("frontend")).toBe(false);
    expect(failureOf(forwarded(componentDigest("front")))).toEqual({
      kind: "component_unavailable",
      component: "front",
    });
  });

  it("names no reference for an empty correlation identifier", () => {
    expect(failureOf(forwarded(correlationDigest("")))).toEqual({
      kind: "unexpected",
      reference: undefined,
    });
  });

  it("says an error without a reference is unexpected, and names no reference", () => {
    inLanguage(<SystemFailure error={new Error("a defect")} retry={vi.fn()} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Erreur inattendue");
    expect(screen.getByRole("alert")).not.toHaveTextContent("Référence");
    inLanguage(<SystemFailure error={forwarded("")} retry={vi.fn()} />);
    expect(screen.getAllByRole("alert")[1]).not.toHaveTextContent("Référence");
  });

  it("is what the boundary of the pages shows in place of the page, inside the shell", async () => {
    const retry = vi.fn();
    inLanguage(<PageError error={forwarded(UNREACHABLE_DIGEST)} retry={retry} />);
    expect(screen.getByRole("main")).toHaveTextContent("Service injoignable");
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(retry).toHaveBeenCalledOnce();
  });
});

describe("the follow-up of a restoration [US-5030]", () => {
  const NOT_FOUND = {
    kind: "refused",
    problem: { code: "NOT_FOUND", status: 404 },
    conflictingObjectId: null,
  };

  it("plans the next turn after a rejected probe, and ends on « Restauration terminée » [US-5030]", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      readLiveness
        .mockRejectedValueOnce(new Error("network cut"))
        .mockResolvedValueOnce("maintenance")
        .mockResolvedValueOnce("ok");
      inLanguage(<SystemFailure error={forwarded(UNREACHABLE_DIGEST)} retry={vi.fn()} />);
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      const said = await screen.findByRole("status", {
        name: "Restauration de la plateforme en cours",
      });
      expect(said).toHaveTextContent("tous les utilisateurs ont été déconnectés");
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      expect(said).toHaveTextContent("Restauration terminée");
    } finally {
      vi.useRealTimers();
    }
  });

  it("plans the next turn after a single rejected read of the task too [US-5030]", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      readBackgroundTask.mockRejectedValueOnce(new Error("front redeployed"));
      readLiveness
        .mockResolvedValueOnce("ok")
        .mockResolvedValueOnce("maintenance")
        .mockResolvedValueOnce("ok");
      const { result } = renderHook(() => useRestorationPhase("task-1"));
      await act(() => vi.advanceTimersByTimeAsync(0));
      expect(result.current.kind).toBe("queued");
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      expect(result.current.kind).toBe("maintenance");
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL));
      expect(result.current.kind).toBe("done");
    } finally {
      vi.useRealTimers();
    }
  });

  it("fails on a read of the task rejected for ever, as the API out of reach [US-5030]", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      readBackgroundTask.mockRejectedValue(new Error("front redeployed"));
      const { result } = renderHook(() => useRestorationPhase("task-1"));
      await act(() => vi.advanceTimersByTimeAsync(0));
      expect(result.current.kind).toBe("queued");
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL * (UNREAD_LIMIT - 1)));
      expect(readBackgroundTask).toHaveBeenCalledTimes(UNREAD_LIMIT);
      expect(result.current).toEqual({
        kind: "failed",
        problem: { code: "INTERNAL_ERROR", status: 500 },
      });
    } finally {
      vi.useRealTimers();
      readBackgroundTask.mockReset();
    }
  });

  it("counts the reads that gave nothing in a row: a read of the task resets them [US-5030]", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      for (let i = 0; i < UNREAD_LIMIT - 1; i += 1) {
        readBackgroundTask.mockResolvedValueOnce(NOT_FOUND);
      }
      readBackgroundTask.mockResolvedValueOnce({ kind: "done", data: example("task_running") });
      for (let i = 0; i < UNREAD_LIMIT - 1; i += 1) {
        readBackgroundTask.mockResolvedValueOnce(NOT_FOUND);
      }
      readBackgroundTask.mockResolvedValue({ kind: "done", data: example("task_running") });
      const { result } = renderHook(() => useRestorationPhase("task-1"));
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL * (2 * UNREAD_LIMIT - 1)));
      expect(readBackgroundTask.mock.calls.length).toBeGreaterThan(2 * UNREAD_LIMIT - 1);
      expect(result.current.kind).toBe("queued");
    } finally {
      vi.useRealTimers();
      readBackgroundTask.mockReset();
    }
  });

  it.each([
    ["refused", NOT_FOUND, { code: "NOT_FOUND", status: 404 }],
    ["out of reach", { kind: "unreachable" }, { code: "INTERNAL_ERROR", status: 500 }],
  ])(
    "no longer reads a task %s as waiting for ever: it fails after a bounded number of reads [US-5030]",
    async (_name, answer, problem) => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      try {
        readBackgroundTask.mockResolvedValue(answer);
        const { result } = renderHook(() => useRestorationPhase("task-1"));
        await act(() => vi.advanceTimersByTimeAsync(0));
        expect(result.current.kind).toBe("queued");
        await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL * (UNREAD_LIMIT - 1)));
        expect(readBackgroundTask).toHaveBeenCalledTimes(UNREAD_LIMIT);
        expect(result.current).toEqual({ kind: "failed", problem });
        await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL * 3));
        expect(readBackgroundTask).toHaveBeenCalledTimes(UNREAD_LIMIT);
      } finally {
        vi.useRealTimers();
        readBackgroundTask.mockReset();
      }
    },
  );

  it("keeps waiting on a task that is read, queued or running [US-5030]", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      readBackgroundTask.mockResolvedValue({
        kind: "done",
        data: example("task_running"),
      });
      const { result } = renderHook(() => useRestorationPhase("task-1"));
      await act(() => vi.advanceTimersByTimeAsync(RESTORATION_POLL * (UNREAD_LIMIT + 2)));
      expect(result.current.kind).toBe("queued");
    } finally {
      vi.useRealTimers();
      readBackgroundTask.mockReset();
    }
  });

  it("offers the sign-in link of a lost session before the probe has answered [US-5030]", () => {
    readLiveness.mockReturnValueOnce(new Promise(() => undefined));
    inLanguage(<SystemFailure error={forwarded(SESSION_LOST_DIGEST)} retry={vi.fn()} />);
    expect(screen.getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      `/login?next=${encodeURIComponent("/portfolio/projects?as_of=2026-05-31")}`,
    );
    expect(loadDocument).not.toHaveBeenCalled();
  });
});

describe("the language of the screen of failure of the root layout", () => {
  it("is the first offered language the browser asks for", () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["de-DE", "en-GB", "fr"]);
    expect(renderHook(() => useBrowserLocale()).result.current).toBe("en");
  });

  it("is the language of the reference catalogue when the browser asks for none offered", () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["de-DE"]);
    expect(renderHook(() => useBrowserLocale()).result.current).toBe("fr");
  });
});

describe("the skeleton of a screen that loads", () => {
  it("names the page region for the loading, its shapes hidden and busy", async () => {
    const { container } = inLanguage(<ScreenSkeleton density="dense" />);
    const main = screen.getByRole("main", { name: "Chargement de l’écran" });
    // A status, hidden from the eye, says the screen loads — outside any busy region, which
    // may hold back what it contains; only the hidden shapes are busy.
    const status = screen.getByRole("status", { name: "Chargement de l’écran" });
    expect(status).toHaveTextContent("Chargement de l’écran");
    expect(status).toHaveClass("sr-only");
    expect(status.closest('[aria-busy="true"]')).toBeNull();
    expect(main.lastElementChild).toHaveAttribute("aria-hidden", "true");
    expect(main.lastElementChild).toHaveAttribute("aria-busy", "true");
    expect(main.querySelectorAll("div > div")).toHaveLength(5);
    // The template of the screen it stands for, which the page takes in its place: nothing jumps.
    expect(main).toHaveAttribute("class", SCREEN.dense);
    await expectAccessible(container);
  });

  // Each segment passes the density of the screens it loads, from the table of the densities: a
  // screen of settings is not preceded by a dense skeleton, which it would jump from (#3269).
  it.each([
    ["an address no screen answers", "airy", () => import("@/app/[...path]/loading")],
    ["the home, the cards of the projects", "airy", () => import("@/app/(home)/loading")],
    ["the account", "airy", () => import("@/app/account/loading")],
    ["the portfolio", "airy", () => import("@/app/portfolio/loading")],
    ["the state of the system", "airy", () => import("@/app/system/loading")],
    ["the administration", "airy", () => import("@/app/admin/loading")],
    ["the audit log", "dense", () => import("@/app/admin/audit-log/loading")],
    ["the reference", "airy", () => import("@/app/reference/loading")],
    ["a project", "airy", () => import("@/app/projects/[projectId]/loading")],
    [
      "a revision",
      "dense",
      () => import("@/app/projects/[projectId]/revisions/[revisionId]/loading"),
    ],
    [
      "the indicators of a revision",
      "airy",
      () => import("@/app/projects/[projectId]/revisions/[revisionId]/indicators/loading"),
    ],
    [
      "the exchanges of a revision",
      "airy",
      () => import("@/app/projects/[projectId]/revisions/[revisionId]/exchanges/loading"),
    ],
    [
      "the workload of a revision",
      "airy",
      () => import("@/app/projects/[projectId]/revisions/[revisionId]/workload/loading"),
    ],
  ] as const)("is what %s show while they load, %s", async (_, density, page) => {
    const { default: Loading } = await page();
    inLanguage(<Loading />, "en");
    const main = screen.getByRole("main", { name: "Loading the screen" });
    expect(main).toHaveAttribute("class", SCREEN[density]);
    expect(screen.getByRole("status", { name: "Loading the screen" })).toBeInTheDocument();
  });
});

describe("the empty states", () => {
  it("say there is no project when the list was not filtered", async () => {
    const { container } = inLanguage(<NoProjects filtered={false} />);
    expect(container).toHaveTextContent("Aucun projet.");
    expect(screen.queryByRole("link")).toBeNull();
    await expectAccessible(container);
  });

  it("say the user contributes to no project when the filter emptied the list, leaving its lifting to the filter itself", async () => {
    const { container } = inLanguage(<NoProjects filtered />);
    expect(container).toHaveTextContent("Vous n’êtes contributeur d’aucun projet.");
    expect(screen.queryByRole("link")).toBeNull();
    await expectAccessible(container);
  });

  it("name what an incomplete reference lacks under a heading, each leading to its function", async () => {
    const readiness = example("reference_readiness_incomplete") as ReferenceReadiness;
    const { permissions } = example("me") as components["schemas"]["UserSelf"];
    const { container } = inLanguage(
      <ReferenceIncomplete readiness={readiness} permissions={permissions} />,
    );
    const section = screen.getByRole("region", { name: "Référentiel incomplet" });
    expect(section).toHaveTextContent(
      /^Référentiel incompletAucun projet ne peut être créé tant que le référentiel commun n’a pas :/,
    );
    expect(
      screen
        .getAllByRole("listitem")
        .map((item) => [item.textContent, item.querySelector("a")?.getAttribute("href")]),
    ).toEqual([
      ["une catégorie de main-d’œuvre active", "/reference/costs"],
      ["un rôle de ressource actif", "/reference/resources"],
    ]);
    await expectAccessible(container);
  });

  it("say nothing of a complete reference", () => {
    const readiness = example("reference_readiness") as ReferenceReadiness;
    const { container } = inLanguage(
      <ReferenceIncomplete readiness={readiness} permissions={[]} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
