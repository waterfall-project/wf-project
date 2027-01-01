// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cells of the table of the accounts that write it (US-0360, #379), for a session that may
 * modify the accounts, each as the account lists its command (`available_commands`):
 *
 * - the state, on a switch, with its word beside it — deactivated or reactivated from the version
 *   the screen holds (`setUserActivation`), never deleted (WF-ADM-0060); the deactivation of the
 *   last administrator is unavailable, as the account lists it (WF-ADM-0120): marked
 *   `aria-disabled`, described by the condition it lacks, and, pressed, saying it in the region of
 *   the table;
 * - the access roles, a list of several choices of the roles of the installation, whatever the node
 *   the account is attached to (WF-ADM-0030): each role checked or unchecked writes the roles of
 *   the account (`setUserAccessRoles`), none, one or more (WF-ADM-0050) — the server judges the
 *   roles sent, and refuses by `LAST_ADMINISTRATOR` those that would take its permissions from the
 *   last administrator (WF-ADM-0120);
 * - the node of the organisation chart, a drop-down list of the active nodes in the cell of the
 *   « Rattachement » column, or none (`updateUser`, `org_node_id`, from the version the screen
 *   holds): the node a deactivated one the account stays attached to is shown by its label, as the
 *   server resolves it, and not offered once left (WF-REF-0070, WF-ADM-0030); an attachment gives
 *   no right;
 * - the link by which the holder of a local account sets its password (`createPasswordSetupLink`),
 *   and the resending of the invitation, each as the account lists it: none for another account or
 *   an anonymised one, unavailable while it is deactivated (`is_active_account`) or while it holds
 *   a permission the reader lacks (`holds_account_permissions`, #3342, US-4390);
 * - the anonymisation, offered to a deactivated account only and unavailable once it is anonymised,
 *   its reactivation unavailable too (WF-ADM-0060): confirmed first, being irreversible
 *   (`AnonymizeCommand`).
 *
 * While a write of its row is under way, whatever its cell, each is marked busy, and the switch,
 * the roles, the link and the anonymisation unavailable: a press asks nothing (`UserWrites.busy`).
 * The switch waits too while a link is asked or shown (`UserWrites.linking`), as the link waits for
 * a deactivation asked: the invariant holds both ways (#949).
 *
 * In a dense grid, each is out of the order of tabulation, the grid being one stop: Enter on its
 * cell presses it (`CELL_COMMAND`). Every prop is data, never a function (défaut n° 12 de
 * `typescript.md`).
 */
"use client";

import { ChevronDown, KeyRound, Mail, UserRoundX } from "lucide-react";
import { useTranslations } from "next-intl";
import { type KeyboardEvent, type ReactNode, useId, useRef, useState } from "react";

import { setUserAccessRoles, setUserActivation, updateUser } from "@/api/actions/users";
import { useAccountNaming } from "@/components/account/account-name";
import { useUnmet } from "@/components/commands/command";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { findOffer, UNAVAILABLE } from "@/components/commands/offer";
import { byField } from "@/components/grid/cell-writes";
import { CELL_COMMAND } from "@/components/grid/grid-keyboard";
import { CellCommand } from "@/components/reference/cell-command";
import { useListReading } from "@/components/reference/list-reading";
import { useListReport } from "@/components/reference/reactivation";
import { type NodeChoice } from "@/components/reference/reference-filters";
import { treeLabel } from "@/components/reference/org-tree";
import { ActiveState } from "@/components/reference/section";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Switch } from "@/components/ui/switch";

import type { RoleChoice, User } from "./admin-grids";
import { useUserWrites } from "./user-commands";

/** The node an account is attached to, as the server names it, or that it is attached to none. */
export function Attachment({ user }: { readonly user: User }) {
  const t = useTranslations("admin.users");
  return user.org_node_label ?? <span className="text-muted-foreground">{t("noOrgNode")}</span>;
}

/** The roles of an account, as the server names them, or that it holds none. */
export function HeldRoles({ labels }: { readonly labels: readonly string[] }) {
  const t = useTranslations("admin.users");
  return labels.length === 0 ? (
    <span className="text-muted-foreground">{t("noRole")}</span>
  ) : (
    <span className="flex gap-1">
      {labels.map((label, at) => (
        <Badge key={`${String(at)} ${label}`} variant="secondary">
          {label}
        </Badge>
      ))}
    </span>
  );
}

/**
 * The state of an account, its word beside the switch that changes it as the account lists it; the
 * word alone when it lists no command of its state.
 */
export function StateSwitch({ user }: { readonly user: User }) {
  const t = useTranslations("admin.users");
  const said = useTranslations("commands");
  const writes = useUserWrites();
  const list = useListReport();
  const unmet = useUnmet();
  const naming = useAccountNaming();
  const name = naming.person(user);
  const control = useRef<HTMLButtonElement>(null);
  const command = user.is_active ? "deactivate" : "reactivate";
  const offer = findOffer(user.available_commands, command);
  const asked = writes?.asked.get(user.user_id);
  const busy = useListReading() || writes?.busy.has(user.user_id) === true;
  // A link asked or shown holds the switch as a deactivation asked holds the link: no link is
  // given for an account being deactivated, nor an account deactivated while its link is on the
  // way (WF-ADM-0140, #949).
  const linking = writes?.linking === true;
  const held = busy || linking;
  const active = asked?.is_active ?? user.is_active;
  if (offer === undefined || writes === undefined) {
    return <ActiveState active={user.is_active} />;
  }
  const lacking = offer.is_available ? undefined : unmet(offer);
  return (
    <span className="inline-flex items-center gap-1.5">
      <CommandTooltip
        label={t("activeUser", { name })}
        help={said("activeUser.help")}
        unavailable={lacking}
      >
        <Switch
          ref={control}
          checked={active}
          tabIndex={-1}
          {...{ [CELL_COMMAND]: "" }}
          aria-label={t("activeUser", { name })}
          aria-busy={held}
          {...(held && lacking === undefined ? { "aria-disabled": true } : {})}
          className={UNAVAILABLE}
          onCheckedChange={(checked) => {
            if (lacking !== undefined) {
              // An unavailable command never runs: the press says the condition it lacks.
              list?.tell(name, offer, command);
              return;
            }
            if (held) {
              // Marked busy and unavailable: the write of the row under way, or the link asked, is
              // answered first.
              return;
            }
            writes.run(user, {
              target: `activation ${user.user_id}`,
              asked: { is_active: checked },
              send: (shown) =>
                setUserActivation(shown.user_id, {
                  is_active: checked,
                  lock_version: shown.lock_version,
                }),
              said: (answered) =>
                t(answered.is_active ? "reactivated" : "deactivated", {
                  name: naming.person(answered),
                }),
              back: control.current,
            });
          }}
        />
      </CommandTooltip>
      <ActiveState active={active} />
    </span>
  );
}

/**
 * The access roles of an account, and the list of the roles of the installation that attributes
 * them, each checked when the account holds it — the roles asked shown until the server answers;
 * the roles alone when the account lists no attribution, or the session reads no role.
 */
export function RolesCell({
  user,
  roles,
}: {
  readonly user: User;
  /** The roles of the installation, in the order the server gives them. */
  readonly roles: readonly RoleChoice[];
}) {
  const t = useTranslations("admin.users");
  const said = useTranslations("commands");
  const writes = useUserWrites();
  const list = useListReport();
  const unmet = useUnmet();
  const naming = useAccountNaming();
  const name = naming.person(user);
  const trigger = useRef<HTMLButtonElement>(null);
  const group = useId();
  const offer = findOffer(user.available_commands, "set_access_roles");
  const asked = writes?.asked.get(user.user_id)?.access_role_ids;
  const busy = useListReading() || writes?.busy.has(user.user_id) === true;
  if (offer === undefined || writes === undefined || roles.length === 0) {
    return <HeldRoles labels={user.access_role_labels} />;
  }
  // The condition the attribution lacks, the account listing it unavailable: said, never sent.
  const lacking = offer.is_available ? undefined : unmet(offer);
  const held = asked ?? user.access_role_ids;
  // The labels of the roles asked, as the server named them in the list of the roles.
  const labels =
    asked === undefined
      ? user.access_role_labels
      : asked.map((id) => roles.find((role) => role.id === id)?.label ?? id);
  const toggle = (role: string, checked: boolean) => {
    if (busy) {
      // Marked busy and unavailable: the write of the row under way is answered first.
      return;
    }
    const current = writes.latest(user).access_role_ids;
    const next = checked
      ? [...current.filter((each) => each !== role), role]
      : current.filter((each) => each !== role);
    writes.run(user, {
      target: `roles ${user.user_id}`,
      asked: { access_role_ids: next },
      send: (shown) =>
        setUserAccessRoles(shown.user_id, {
          access_role_ids: next,
          lock_version: shown.lock_version,
        }),
      said: (answered) =>
        t("rolesAttributed", {
          name: naming.person(answered),
        }),
      back: trigger.current,
    });
  };
  return (
    <Popover>
      <CommandTooltip
        label={t("rolesHeld", {
          name,
          roles: labels.length === 0 ? t("noRole") : labels.join(", "),
        })}
        help={said("setAccessRoles.help")}
        unavailable={lacking}
      >
        <PopoverTrigger asChild>
          <Button
            ref={trigger}
            type="button"
            variant="ghost"
            size="sm"
            tabIndex={-1}
            {...{ [CELL_COMMAND]: "" }}
            aria-label={t("rolesHeld", {
              name,
              roles: labels.length === 0 ? t("noRole") : labels.join(", "),
            })}
            aria-busy={busy}
            className="h-5 max-w-full justify-start px-0.5 font-normal"
            onClick={(event) => {
              if (lacking !== undefined) {
                // An unavailable command never runs: the press says the condition it lacks, and
                // the list stays shut.
                event.preventDefault();
                list?.tell(name, offer, "set_access_roles");
              }
            }}
          >
            <HeldRoles labels={labels} />
            <ChevronDown aria-hidden="true" />
          </Button>
        </PopoverTrigger>
      </CommandTooltip>
      <PopoverContent
        align="start"
        aria-labelledby={group}
        className="w-64"
        onCloseAutoFocus={(event) => {
          // The grid is one stop: the focus goes back to the cell, never to its command.
          event.preventDefault();
          (trigger.current?.closest<HTMLElement>("td") ?? trigger.current)?.focus();
        }}
      >
        <div role="group" aria-labelledby={group} className="grid gap-2">
          <p id={group} className="text-sm font-medium">
            {t("rolesOf", { name })}
          </p>
          {roles.map((role) => {
            const box = `${group}-${role.id}`;
            return (
              <div key={role.id} className="flex items-center gap-2">
                <Checkbox
                  id={box}
                  checked={held.includes(role.id)}
                  aria-disabled={busy ? true : undefined}
                  className="aria-disabled:opacity-50"
                  onCheckedChange={(checked) => {
                    toggle(role.id, checked === true);
                  }}
                />
                <Label htmlFor={box} className="font-normal">
                  {role.label}
                </Label>
              </div>
            );
          })}
        </div>
      </PopoverContent>
    </Popover>
  );
}

/** The label of the node chosen, as the list names it, or as the account does; none for none. */
function labelOfNode(
  chosen: string | null,
  nodes: readonly NodeChoice[],
  user: User,
): string | undefined {
  if (chosen === null) {
    return undefined;
  }
  return nodes.find((node) => node.id === chosen)?.label ?? user.org_node_label ?? undefined;
}

/** Walk the options of an open list with the arrows, Home and End: only the focus moves. */
function walk(event: KeyboardEvent<HTMLElement>) {
  if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  const items = [
    ...event.currentTarget.querySelectorAll<HTMLElement>(
      '[role="option"]:not([aria-disabled="true"])',
    ),
  ];
  const at = items.indexOf(document.activeElement as HTMLElement);
  const last = items.length - 1;
  const moves: Record<string, number> = {
    Home: 0,
    End: last,
    ArrowDown: Math.min(last, at + 1),
    ArrowUp: Math.max(0, at - 1),
  };
  items[moves[event.key] ?? 0]?.focus();
}

/**
 * The node an account is attached to, on a button that opens a list of the active nodes of the
 * organisation chart in the order of the tree, and « none » to remove the attachment, as the roles
 * do (US-3600, #4488): Enter on its cell presses it (`CELL_COMMAND`), the arrows walk the list,
 * Enter or a click chooses — one write (`updateUser`) —, the node as asked shown until the server
 * answers. A deactivated node the account stays attached to is shown by its label
 * (`org_node_label`) as the one chosen and cannot be chosen again; the label alone when the
 * session may not write the accounts, the account is anonymised, or it is a technical account,
 * which has no node (WF-ADM-0210).
 *
 * Only the list shows « CODE · Label » set in by depth: the account lists the label of its node
 * (`org_node_label`) and no code, so the deactivated node kept and the read-only cell show the
 * label alone, as the server names it — a code would have to be looked up in a list that does not
 * hold the deactivated nodes, and the contract is left as it is.
 */
export function AttachmentCell({
  user,
  nodes,
}: {
  readonly user: User;
  /** The active nodes, in the order of the tree. */
  readonly nodes: readonly NodeChoice[];
}) {
  const t = useTranslations("admin.users");
  const said = useTranslations("commands");
  const named = useTranslations("reference.orgNodes");
  const writes = useUserWrites();
  const naming = useAccountNaming();
  const name = naming.person(user);
  const trigger = useRef<HTMLButtonElement>(null);
  const group = useId();
  const [open, setOpen] = useState(false);
  const asked = writes?.asked.get(user.user_id);
  const busy = useListReading() || writes?.busy.has(user.user_id) === true;
  // A technical account has no node of organisation (WF-ADM-0210).
  if (writes === undefined || user.anonymized_at !== null || user.origin === "technical") {
    return <Attachment user={user} />;
  }
  const chosen =
    asked !== undefined && "org_node_id" in asked ? asked.org_node_id : user.org_node_id;
  const kept = user.org_node_id !== null && !nodes.some((node) => node.id === user.org_node_id);
  const command = t("attachUser", { name });
  const shown = labelOfNode(chosen, nodes, user);
  const choose = (node: string | null) => {
    setOpen(false);
    if (busy || node === chosen) {
      // Marked busy and unavailable: the write of the row under way is answered first; the node
      // already held is written no more.
      return;
    }
    writes.run(user, {
      target: `attachment ${user.user_id}`,
      asked: { org_node_id: node },
      // A refusal by field says its reason, the node deactivated between the reading and the
      // choice (`INACTIVE_REFERENCE_OBJECT` of `/org_node_id`), not the generic sentence.
      send: async (current) =>
        byField(
          await updateUser(current.user_id, {
            org_node_id: node,
            lock_version: current.lock_version,
          }),
        ),
      said: (answered) => t("attached", { name: naming.person(answered) }),
      back: trigger.current,
    });
  };
  const options: { id: string | null; text: ReactNode; disabled?: boolean }[] = [
    { id: null, text: t("noOrgNode") },
    ...(kept ? [{ id: user.org_node_id, text: user.org_node_label, disabled: true }] : []),
    ...nodes.map((node) => ({
      id: node.id,
      text: treeLabel(node.level, named("choice", { code: node.code, label: node.label })),
    })),
  ];
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <CommandTooltip label={command} help={said("attachUser.help")}>
        <PopoverTrigger asChild>
          <Button
            ref={trigger}
            type="button"
            variant="ghost"
            size="sm"
            tabIndex={-1}
            {...{ [CELL_COMMAND]: "" }}
            aria-label={t("attachUserTo", { name, node: shown ?? t("noOrgNode") })}
            aria-haspopup="listbox"
            aria-busy={busy}
            {...(busy ? { "aria-disabled": true } : {})}
            className={`${UNAVAILABLE} h-5 max-w-full justify-start px-0.5 font-normal`}
          >
            {shown ?? <span className="text-muted-foreground">{t("noOrgNode")}</span>}
            <ChevronDown aria-hidden="true" />
          </Button>
        </PopoverTrigger>
      </CommandTooltip>
      <PopoverContent
        align="start"
        className="w-72 p-1"
        onOpenAutoFocus={(event) => {
          // The list takes the focus on the node held, the arrows walk it from there.
          event.preventDefault();
          const list = event.currentTarget as HTMLElement | null;
          const held = list?.querySelector<HTMLElement>('[aria-selected="true"]');
          (held ?? list?.querySelector<HTMLElement>('[role="option"]'))?.focus();
        }}
        onCloseAutoFocus={(event) => {
          // The grid is one stop: the focus goes back to the cell, never to its command.
          event.preventDefault();
          (trigger.current?.closest<HTMLElement>("td") ?? trigger.current)?.focus();
        }}
      >
        <div
          id={group}
          role="listbox"
          aria-label={command}
          className="flex max-h-72 flex-col overflow-y-auto"
          onKeyDown={walk}
        >
          {options.map((option) => (
            <button
              key={option.id ?? "none"}
              type="button"
              role="option"
              aria-selected={option.id === chosen}
              aria-disabled={option.disabled === true ? true : undefined}
              tabIndex={-1}
              className="rounded-sm px-2 py-1 text-left text-xs outline-none hover:bg-accent focus-visible:bg-accent aria-disabled:opacity-50 aria-selected:font-medium"
              onClick={() => {
                if (option.disabled !== true) {
                  choose(option.id);
                }
              }}
            >
              {option.text}
            </button>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}

/**
 * The command that asks the link of a local account, as the account lists it
 * (`create_password_link`), named after it — unavailable, by the condition it lacks, while the
 * account is deactivated or holds a permission the reader lacks (US-4390) —; none when the account
 * does not list it: another account sets no password in Waterfall, an anonymised one is withdrawn
 * from the identity provider (WF-ADM-0060), a session without `users.write` reads none. Marked busy
 * while a write of its row is under way, or a link asked or shown — one at a time —, and
 * unavailable the while, or while a deactivation asked is unanswered: no link is given for an
 * account being deactivated (WF-ADM-0140), and a press asks nothing.
 */
export function SetupLinkCommand({ user }: { readonly user: User }) {
  const t = useTranslations("admin.users");
  const told = useTranslations("admin.commands");
  const said = useTranslations("commands");
  const writes = useUserWrites();
  const unmet = useUnmet();
  const name = useAccountNaming().person(user);
  const offer = findOffer(user.available_commands, "create_password_link");
  if (offer === undefined || writes === undefined) {
    return null;
  }
  const command = t("password_link.command", { name });
  const lacking = offer.is_available ? undefined : unmet(offer);
  const busy = writes.busy.has(user.user_id) || writes.linking;
  const held = busy || writes.asked.get(user.user_id)?.is_active === false;
  return (
    <CellCommand
      label={command}
      aria-haspopup="dialog"
      help={said("password_link.help")}
      unavailable={lacking}
      waiting={held}
      aria-busy={busy}
      className={UNAVAILABLE}
      onClick={(event) => {
        if (lacking !== undefined) {
          // An unavailable command never runs: the press says the condition it lacks.
          writes.say(told("unmet", { command, condition: lacking }), { noted: false });
          return;
        }
        if (!held) {
          writes.giveLink(user, name, event.currentTarget);
        }
      }}
    >
      <KeyRound aria-hidden="true" />
      {t("link")}
    </CellCommand>
  );
}

/**
 * The command that has the email of the link sent again to a local account, as the account lists it
 * (`resend_invitation`), named after it — unavailable, by the condition it lacks, while the account
 * is deactivated or holds a permission the reader lacks (US-4390) —; none when it does not list it
 * (WF-ADM-0140). Marked busy while a write of its
 * row is under way or the email is asked, and unavailable the while: a press asks nothing.
 */
export function ResendInvitationCommand({ user }: { readonly user: User }) {
  const t = useTranslations("admin.users");
  const told = useTranslations("admin.commands");
  const said = useTranslations("commands");
  const writes = useUserWrites();
  const unmet = useUnmet();
  const name = useAccountNaming().person(user);
  const offer = findOffer(user.available_commands, "resend_invitation");
  if (offer === undefined || writes === undefined) {
    return null;
  }
  const command = t("resend_invitation.command", { name });
  const lacking = offer.is_available ? undefined : unmet(offer);
  const busy = writes.busy.has(user.user_id) || writes.resending.has(user.user_id);
  const held = busy || writes.asked.get(user.user_id)?.is_active === false;
  return (
    <CellCommand
      label={command}
      help={said("resend_invitation.help")}
      unavailable={lacking}
      waiting={held}
      aria-busy={busy}
      className={UNAVAILABLE}
      onClick={(event) => {
        if (lacking !== undefined) {
          writes.say(told("unmet", { command, condition: lacking }), { noted: false });
          return;
        }
        if (!held) {
          writes.resend(user, name, event.currentTarget);
        }
      }}
    >
      <Mail aria-hidden="true" />
      {t("resend")}
    </CellCommand>
  );
}

/**
 * The anonymisation of an account, as the account lists it: offered to a deactivated account only,
 * unavailable once it is anonymised — marked `aria-disabled`, described by the condition it lacks
 * (WF-ADM-0060) —, and nothing when the account does not list it. Pressed, it asks the confirmation
 * of the table, which says the anonymisation irreversible (`UserWrites.anonymize`); unavailable, it
 * says the condition it lacks. Like the switch, it is marked busy while a write of its row is under
 * way, and unavailable the while, or while a reactivation asked is unanswered: a press asks
 * nothing.
 */
export function AnonymizeCommand({ user }: { readonly user: User }) {
  const t = useTranslations("admin.users");
  const told = useTranslations("admin.commands");
  const said = useTranslations("commands");
  const writes = useUserWrites();
  const unmet = useUnmet();
  const naming = useAccountNaming();
  const control = useRef<HTMLButtonElement>(null);
  const offer = findOffer(user.available_commands, "anonymize");
  if (offer === undefined || writes === undefined) {
    return null;
  }
  const busy = writes.busy.has(user.user_id);
  const held = busy || writes.asked.get(user.user_id)?.is_active === true;
  const named = t("anonymizeUser", { name: naming.person(user) });
  const lacking = offer.is_available ? undefined : unmet(offer);
  return (
    <CellCommand
      ref={control}
      label={named}
      aria-haspopup="dialog"
      help={said("anonymize.help")}
      unavailable={lacking}
      waiting={held}
      aria-busy={busy}
      className={UNAVAILABLE}
      onClick={() => {
        if (lacking !== undefined) {
          // An unavailable command never runs: the press says the condition it lacks.
          writes.say(told("unmet", { command: named, condition: lacking }), { noted: false });
          return;
        }
        if (!held) {
          writes.anonymize(user, control.current);
        }
      }}
    >
      <UserRoundX aria-hidden="true" />
      {t("anonymize")}
    </CellCommand>
  );
}
