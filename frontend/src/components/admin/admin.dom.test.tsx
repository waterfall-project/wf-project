// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { ListPages } from "@/components/grid/list-pages";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { BACKUPS_LIST, NEWEST_FIRST, readBackupFilters } from "./backup-address";
import { BackupScheduleFacts } from "./backup-schedule";
import {
  AlertList,
  BackupList,
  ComponentList,
  OperationList,
  StorageFacts,
} from "./platform-lists";

// The address of the screen of the backups, which the links of its pages keep.
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/admin/backups",
  useSearchParams: () => new URLSearchParams(page.search),
}));

type Schemas = components["schemas"];

const failed = example("system_status_backup_failed") as Schemas["SystemStatus"];
const backups = example("backups") as {
  items: Schemas["Backup"][];
  meta: Schemas["PaginationMeta"];
};
const suspended = example("backup_schedule_disabled") as Schemas["BackupSchedule"];

/** Render in a language. */
function rendered(children: ReactNode, locale: Locale = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      {children}
    </NextIntlClientProvider>,
  );
}

describe("the pages of a list of the administration", () => {
  it("break no rule of accessibility, the links of the pages keeping the rest of the address", async () => {
    page.search = "include_inactive=true&offset=2";
    const { container } = rendered(
      <ListPages
        list={BACKUPS_LIST}
        texts="admin.backups.pages"
        page={{ limit: 2, offset: 2, total: 5 }}
        shown={2}
      />,
    );
    expect(screen.getByRole("link", { name: /^Précédent/ })).toHaveAttribute(
      "href",
      "/admin/backups?include_inactive=true",
    );
    expect(screen.getByRole("link", { name: /^Suivant/ })).toHaveAttribute(
      "href",
      "/admin/backups?include_inactive=true&offset=4",
    );
    await expectAccessible(container);
  });

  it("lead back to the last page from a page asked beyond the end", () => {
    page.search = "offset=8";
    rendered(
      <ListPages
        list={BACKUPS_LIST}
        texts="admin.backups.pages"
        page={{ limit: 2, offset: 8, total: 5 }}
        shown={0}
      />,
    );
    expect(screen.getByText("Cette page est au-delà de la fin de la liste.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^Précédent/ })).toHaveAttribute(
      "href",
      "/admin/backups?offset=4",
    );
  });
});

describe("the state of the platform and its backups", () => {
  it("break no rule of accessibility, and show each instant in the local time", async () => {
    const { container } = rendered(
      <>
        <AlertList alerts={failed.alerts} />
        <ComponentList components={failed.components} />
        <StorageFacts storage={failed.storage} />
        <OperationList status={failed} />
        <BackupScheduleFacts schedule={suspended} />
        <BackupList
          read={{ kind: "read", items: backups.items, page: backups.meta }}
          filters={readBackupFilters(new URLSearchParams())}
          query={{ sort: NEWEST_FIRST, search: undefined, size: undefined }}
          preferences={undefined}
          startable={false}
          refused={undefined}
        />
      </>,
    );
    const alerts = screen.getByRole("table", { name: "Alertes en cours" });
    expect(
      within(alerts)
        .getAllByRole("row")
        .slice(1)
        .map((row) => row.firstElementChild?.textContent),
    ).toEqual(["Alerte", "Alerte"]);
    const operations = screen.getByRole("table", { name: "Dernières opérations" });
    expect(
      within(operations)
        .getByRole("row", { name: /^Sauvegarde/ })
        .querySelector("time"),
    ).toHaveAttribute("datetime", "2026-06-03T01:00:00Z");
    expect(screen.getByText("Suspendue")).toBeInTheDocument();
    expect(screen.getByText("7 sauvegardes conservées")).toBeInTheDocument();
    expect(screen.queryByText("Fréquence")).toBeNull();
    // A schedule suspended keeps its copy set, as it keeps its retention.
    expect(
      screen.getByText("Vers secours-lyon, dossier waterfall/sauvegardes — 30 copies gardées"),
    ).toBeInTheDocument();
    await expectAccessible(container);
  });

  it.each([
    ["fr", "2.6.0", "non annoncée par le stockage"],
    ["en", "2.6.0", "not announced by the storage"],
  ] as const)(
    "presents the version of the storage like the others, or says it is not announced (%s) [US-4400] [WF-CMP-0020-A]",
    (locale, version, unannounced) => {
      const base = example("system_status") as Schemas["SystemStatus"];
      const withStorage = (announced: string | null) =>
        base.components.map((health) =>
          health.component === "object_storage" ? { ...health, version: announced } : health,
        );
      const row = () =>
        screen
          .getAllByRole("row")
          .find(
            (r) =>
              r.firstElementChild?.textContent ===
              (locale === "fr" ? "Stockage des fichiers" : "File storage"),
          );
      const { unmount } = rendered(<ComponentList components={withStorage(version)} />, locale);
      expect(row()).toHaveTextContent(version);
      expect(row()).not.toHaveTextContent(unannounced);
      unmount();
      rendered(<ComponentList components={withStorage(null)} />, locale);
      expect(row()).toHaveTextContent(unannounced);
    },
  );

  it.each([
    ["fr", "Composant indisponible", "Interface web"],
    ["en", "Component unavailable", "Web interface"],
  ] as const)(
    "names the front, in the words of the catalogue, in an alert of a component unavailable (%s) [US-2880] [WF-OBS-0030-A]",
    (locale, title, name) => {
      // The example of the contract, its unavailable component replaced by the front
      // (the contract has no example that carries it).
      const alerts = structuredClone(failed.alerts).map((alert) =>
        alert.code === "component_unavailable"
          ? { ...alert, params: { ...alert.params, component: "front" as const } }
          : alert,
      );
      rendered(<AlertList alerts={alerts} />, locale);
      const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const row = screen.getByRole("row", { name: new RegExp(escape(title)) });
      expect(within(row).getByText(new RegExp(escape(name)))).toBeInTheDocument();
    },
  );

  it.each([
    ["fr", "Nombre de projets différent", "Motif"],
    ["en", "Number of projects differs", "Reason"],
  ] as const)(
    "says the reason of a restore test failed, not an unexpected error of the service (%s) [US-5090]",
    (locale, reason, title) => {
      const status = example("system_status_restore_test_failed") as Schemas["SystemStatus"];
      expect(status.last_restore_test?.problem).toMatchObject({
        code: "RESTORE_TEST_FAILED",
        params: { reasons: ["projects_differ"] },
      });
      rendered(<OperationList status={status} />, locale);
      expect(screen.getByText(new RegExp(`${title}\\s*:\\s*${reason}`))).toBeInTheDocument();
      expect(screen.queryByText(/Erreur inattendue|unexpected error/i)).toBeNull();
    },
  );

  it.each(["fr", "en"] as const)(
    "says every reason of a restore test, in the order of the test (%s) [US-5090]",
    (locale) => {
      const base = example("system_status_restore_test_failed") as Schemas["SystemStatus"];
      const status: Schemas["SystemStatus"] = {
        ...base,
        last_restore_test: {
          at: "2026-06-01T03:00:00Z",
          succeeded: false,
          problem: {
            code: "RESTORE_TEST_FAILED",
            status: 500,
            params: { reasons: ["not_started", "indicators_differ", "overdue"] },
            correlation_id: "01926f3a-7c00-7000-8000-000000001996",
          },
        },
      };
      rendered(<OperationList status={status} />, locale);
      const labels = CATALOGUES[locale].enums.RestoreTestReason;
      const row = screen.getByText(new RegExp(labels.not_started)).textContent;
      const places = [labels.not_started, labels.indicators_differ, labels.overdue].map((label) =>
        row.indexOf(label),
      );
      expect(places.every((place) => place >= 0)).toBe(true);
      expect(places).toEqual([...places].sort((a, b) => a - b));
    },
  );

  it("says a list of alerts that is empty in a card of section [WF-IHM-0100-A]", () => {
    rendered(<AlertList alerts={[]} />, "en");
    const sentence = screen.getByText("No current alert.");
    expect(sentence.closest('[data-slot="section-card"]')).not.toBeNull();
  });
});
