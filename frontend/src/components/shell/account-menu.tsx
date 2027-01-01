// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The menu of the account, at the right of the bar of the shell: the button shows the avatar of
 * the user — its image, by the version the account carries, or its initials (`AccountAvatar`,
 * WF-ADM-0080) —, and opens the name and the address of the account; its display preferences — the
 * language of the interface (WF-INTF-0160) and the mode (WF-ADM-0040) —; the pages of the
 * account (`ACCOUNT_PAGES`); and the way out.
 *
 * A preference is a choice among its values, in a menu within the menu: moving through them
 * changes nothing — a keyboard user goes through the options without a request at each (WCAG
 * 3.2.2) —; choosing one writes it to the account by a server action, which renders the page
 * again with the preference it now reads — no new session. The outcome is told under the bar,
 * once the menu has closed: a refusal, the way to sign in again, the API out of reach.
 *
 * Signing out closes the session, then forgets what the browser kept of it — the last project
 * context, the background tasks the tab followed — and loads anew the document the sign-out names:
 * the sign-in page, or, when the front had lost its session, the silent sign-in that closes it on
 * every workstation (#689): nothing of the session stays in the page for the next user of the
 * workstation. A refusal, or the API out of reach, is told under the bar, and the session stands.
 * So is a server action that rejects (`rejected`, #330): the language is not changed, the session
 * stands, and the page is neither replaced by the screen of failure nor read again.
 *
 * The public account of a demonstration (`publicAccount`) writes no preference: each is greyed,
 * `aria-disabled` and described by the sentence under them, and opens on nothing. The pages of the
 * account and the way out stay.
 */
"use client";

import { ChevronDown, Languages, LogOut, type LucideIcon, SunMoon } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useId, useState, useTransition } from "react";

import { updateLanguage, updateTheme } from "@/api/actions/preferences";
import { signOut } from "@/api/actions/session";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { AccountAvatar } from "@/components/account/account-avatar";
import { useAccountNaming } from "@/components/account/account-name";
import { WAITING } from "@/components/account/form";
import { initials } from "@/components/account/initials";
import { OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { rejectedWrite } from "@/components/commands/rejection";
import { useForgetTasks } from "@/components/tasks/task-tracker";
import { AppLink } from "@/components/ui/app-link";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { type LanguagePreference, PREFERENCES } from "@/i18n/locale";
import { type AccountEntry, ACCOUNT_PAGES } from "@/navigation/account";
import { forgottenContextCookie } from "@/navigation/context";
import { loadDocument } from "@/navigation/document";
import { THEME_PREFERENCES, type ThemePreference } from "@/theme/theme";

import { ACCOUNT_ICONS } from "./function-display";

/**
 * What the menu shows of the account: the name and the address of the user, and its avatar; the
 * account is also whose the stores of the tab are (`TaskTracker`).
 */
export type MenuAccount = Pick<
  components["schemas"]["UserSelf"],
  "user_id" | "first_name" | "last_name" | "label" | "email" | "has_avatar" | "avatar_version"
>;

/** The account, and its display preferences: `default` included. */
export interface AccountMenuProps {
  readonly account: MenuAccount;
  readonly language: LanguagePreference | undefined;
  readonly theme: ThemePreference | undefined;
  /** Whether the account is the public one of a demonstration, which changes nothing of itself. */
  readonly publicAccount?: boolean;
}

/** The outcome of writing a preference to the account. */
type Written = Outcome<components["schemas"]["DisplayPreferences"]>;

/** What a preference offers, and how its choice is written. */
interface PreferenceProps<V extends string> {
  readonly icon: LucideIcon;
  readonly label: string;
  /** The preference of the account, as the page was rendered with it. */
  readonly preference: V;
  /** The values, in the order they are offered, each with what the menu says of it. */
  readonly options: readonly { readonly value: V; readonly label: string }[];
  readonly choose: (value: V) => void;
  /** Whether the screen is read anew after a write lost once sent: no other is made (US-2240). */
  readonly reading: boolean;
  /** The element that says why the preference cannot be changed, when it cannot. */
  readonly lockedBy?: string | undefined;
}

/**
 * A preference: its name and the value of the account, opening on its values. The menu closes
 * on a choice, and opens again on what the account holds: the value applied, which the page
 * rendered again reads, or the value it kept when the API refused the choice.
 */
function Preference<V extends string>({
  icon: Icon,
  label,
  preference,
  options,
  choose,
  reading,
  lockedBy,
}: PreferenceProps<V>) {
  const current = options.find((option) => option.value === preference);
  const shown = (
    <>
      <Icon aria-hidden="true" />
      <span className="flex-1">{label}</span>
      <span className="text-xs whitespace-nowrap text-muted-foreground">{current?.label}</span>
    </>
  );
  if (lockedBy !== undefined) {
    // `aria-disabled`, not `disabled`: the keyboard reaches it, and hears why.
    return (
      <DropdownMenuItem
        aria-disabled="true"
        aria-describedby={lockedBy}
        className={WAITING}
        onSelect={(event) => {
          event.preventDefault();
        }}
      >
        {shown}
      </DropdownMenuItem>
    );
  }
  return (
    <DropdownMenuSub>
      <DropdownMenuSubTrigger disabled={reading}>{shown}</DropdownMenuSubTrigger>
      <DropdownMenuSubContent>
        <DropdownMenuRadioGroup value={preference}>
          {options.map((option) => (
            <DropdownMenuRadioItem
              key={option.value}
              value={option.value}
              disabled={reading}
              onSelect={() => {
                choose(option.value);
              }}
            >
              {option.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuSubContent>
    </DropdownMenuSub>
  );
}

/** The preferences of the account the page was rendered with, each a choice. */
function Preferences({
  language,
  theme,
  write,
  reading,
  publicAccount,
}: Omit<AccountMenuProps, "account"> & {
  readonly write: (apply: () => Promise<Written>) => void;
  readonly reading: boolean;
}) {
  const t = useTranslations();
  const label = useId();
  const reason = useId();
  const lockedBy = publicAccount === true ? reason : undefined;
  if (language === undefined && theme === undefined) {
    return null;
  }
  return (
    <>
      <DropdownMenuSeparator />
      <DropdownMenuGroup aria-labelledby={label}>
        <DropdownMenuLabel id={label} className="text-xs text-muted-foreground">
          {t("accountMenu.preferences")}
        </DropdownMenuLabel>
        {language === undefined ? null : (
          <Preference
            icon={Languages}
            label={t("languageSelector.label")}
            reading={reading}
            lockedBy={lockedBy}
            preference={language}
            options={PREFERENCES.map((value) => ({
              value,
              label: t(`enums.DisplayPreferences.language.${value}`),
            }))}
            choose={(value) => {
              write(() => updateLanguage(value));
            }}
          />
        )}
        {theme === undefined ? null : (
          <Preference
            icon={SunMoon}
            label={t("themeSelector.label")}
            reading={reading}
            lockedBy={lockedBy}
            preference={theme}
            options={THEME_PREFERENCES.map((value) => ({
              value,
              label: t(`enums.DisplayPreferences.theme.${value}`),
            }))}
            choose={(value) => {
              write(() => updateTheme(value));
            }}
          />
        )}
        {lockedBy === undefined ? null : (
          <DropdownMenuLabel id={lockedBy} className="text-xs font-normal text-muted-foreground">
            {t("account.publicAccount")}
          </DropdownMenuLabel>
        )}
      </DropdownMenuGroup>
    </>
  );
}

/** Render the button of the avatar, its menu, and the outcome of the last preference written. */
export function AccountMenu({ account, publicAccount = false, language, theme }: AccountMenuProps) {
  const t = useTranslations();
  const locale = useLocale();
  const forgetTasks = useForgetTasks();
  const [pending, startTransition] = useTransition();
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // A write lost once sent: the menu waits until the screen has been read anew (US-2240).
  const reading = useReadAnew(outcome);
  const name = useAccountNaming().person(account);
  const mark = initials(account, locale);
  const write = (apply: () => Promise<Written>) => {
    if (reading) {
      return;
    }
    startTransition(async () => {
      setOutcome(await apply().catch(rejectedWrite()));
    });
  };
  const leave = () => {
    if (reading) {
      return;
    }
    startTransition(async () => {
      const closed = await signOut().catch(rejectedWrite());
      if (closed.kind !== "left") {
        setOutcome(closed);
        return;
      }
      forgetTasks();
      document.cookie = forgottenContextCookie();
      loadDocument(closed.address);
    });
  };
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            type="button"
            variant="ghost"
            className="h-9 gap-1.5 px-1"
            aria-label={
              mark === ""
                ? t("accountMenu.labelWithoutInitials", { name })
                : t("accountMenu.label", { name, initials: mark })
            }
            aria-busy={pending || reading}
          >
            <AccountAvatar holder={account} initials={mark} />
            <ChevronDown aria-hidden="true" className="text-muted-foreground" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-80">
          <DropdownMenuLabel className="flex items-center gap-2.5 font-normal">
            <AccountAvatar holder={account} initials={mark} className="size-9" />
            <span className="grid min-w-0">
              <span className="truncate font-semibold">{name}</span>
              <span className="truncate text-xs text-muted-foreground">{account.email}</span>
            </span>
          </DropdownMenuLabel>
          <Preferences
            language={language}
            theme={theme}
            write={write}
            reading={reading}
            publicAccount={publicAccount}
          />
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            {ACCOUNT_PAGES.map(({ page, route, label }) => {
              const Icon = ACCOUNT_ICONS[page];
              return (
                <DropdownMenuItem key={page} asChild>
                  <AppLink href={route}>
                    <Icon aria-hidden="true" />
                    {t(label satisfies AccountEntry["label"])}
                  </AppLink>
                </DropdownMenuItem>
              );
            })}
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuItem disabled={reading} onSelect={leave}>
            <LogOut aria-hidden="true" />
            {t("accountMenu.signOut")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <div className="order-last basis-full empty:hidden">
        <OutcomeNotice
          outcome={outcome}
          reading={reading}
          onClear={() => {
            setOutcome(undefined);
          }}
        />
      </div>
    </>
  );
}
