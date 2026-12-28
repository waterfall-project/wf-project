// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { AvatarForm } from "@/components/account/avatar-form";
import { PreferencesForm } from "@/components/account/preferences-form";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import { Shell } from "./shell";

// The public account of a demonstration: what writes on it is greyed, `aria-disabled`, says why,
// and asks no server action.

const actions = vi.hoisted(() => ({
  updateLanguage: vi.fn(),
  updateTheme: vi.fn(),
  updateDisplay: vi.fn(),
  replaceAvatar: vi.fn(),
  removeAvatar: vi.fn(),
}));
vi.mock("@/api/actions/preferences", () => actions);
vi.mock("@/api/actions/account", () => actions);
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: vi.fn() }),
  usePathname: () => "/account",
  useSearchParams: () => new URLSearchParams(),
}));

const REASON = "Compte de démonstration partagé : ce réglage n’est pas modifiable.";
const account = example("me") as components["schemas"]["UserSelf"];

beforeEach(browserOffline);

function shell(publicAccount: boolean) {
  return render(
    <Shell
      locale="fr"
      account={account}
      publicAccount={publicAccount}
      preference="default"
      theme="default"
      permissions={account.permissions}
      remembered={undefined}
      sidebarOpen
    >
      <main />
    </Shell>,
  );
}

async function openMenu() {
  await userEvent.click(screen.getByRole("button", { name: "Compte de Camille Martin, CM" }));
}

describe("the menu of the public account", () => {
  it("greys the language and the mode, says why, and writes nothing", async () => {
    shell(true);
    await openMenu();
    for (const name of [/^Langue/, /^Mode d’affichage/]) {
      const item = screen.getByRole("menuitem", { name });
      expect(item).toHaveAttribute("aria-disabled", "true");
      expect(item).not.toHaveAttribute("aria-haspopup");
      expect(item).toHaveAccessibleDescription(REASON);
      await userEvent.click(item);
      expect(screen.queryByRole("menuitemradio")).toBeNull();
    }
    expect(screen.getByRole("menuitem", { name: "Se déconnecter" })).not.toHaveAttribute(
      "aria-disabled",
    );
    expect(actions.updateLanguage).not.toHaveBeenCalled();
    expect(actions.updateTheme).not.toHaveBeenCalled();
  });

  it("is that of any account when the account is not the public one", async () => {
    shell(false);
    await openMenu();
    expect(screen.queryByText(REASON)).toBeNull();
    expect(screen.getByRole("menuitem", { name: /^Langue/ })).toHaveAttribute("aria-haspopup");
  });
});

describe("the forms of the public account", () => {
  it("hold their fields and their commands, described by the reason, and send nothing", async () => {
    const { container } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <p id="reason">{REASON}</p>
        <PreferencesForm language="default" theme="default" patterns={false} lockedBy="reason" />
        <AvatarForm hasAvatar maxBytes={1_000} lockedBy="reason" />
      </NextIntlClientProvider>,
    );
    await expectAccessible(container);
    expect(screen.getByRole("radio", { name: "English" })).toBeDisabled();
    expect(screen.getByRole("switch", { name: "Motifs des séries" })).toBeDisabled();
    for (const name of ["Enregistrer", "Déposer l’image", "Retirer l’avatar"]) {
      const button = screen.getByRole("button", { name });
      expect(button).toHaveAttribute("aria-disabled", "true");
      expect(button).toHaveAccessibleDescription(REASON);
      await userEvent.click(button);
    }
    expect(actions.updateDisplay).not.toHaveBeenCalled();
    expect(actions.replaceAvatar).not.toHaveBeenCalled();
    expect(actions.removeAvatar).not.toHaveBeenCalled();
  });
});
