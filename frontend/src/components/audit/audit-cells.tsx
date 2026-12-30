// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cells of the journal of audit that show more than a value formatted (WF-SEC-0030): the
 * author, an account by its avatar and the name the inscription keeps — that of the moment of the
 * action, kept after the account is deactivated, and the neutral label once it is anonymised
 * (WF-ADM-0060) — or the platform; the action and the nature of the object, in words; the object
 * and the project, by the names the inscription keeps — an account anonymised by the neutral label
 * —, each a link to it when the session may consult it (WF-ADM-0110), its name alone otherwise; the
 * link to the history of the object, the journal filtered on it; under the action, what it did to
 * its object, composed in the language of the reader from the codes and the identifiers the
 * inscription keeps, never a sentence of the API (WF-ARC-0110); and the correlation, a link to the
 * inscriptions of its request alone (WF-OBS-0020). A link is out of the order of tabulation, the
 * grid being one stop, which follows it on Enter (`grid-keyboard.ts`).
 */
"use client";

import { History } from "lucide-react";
import { usePathname } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { type ReactNode, type RefObject, useEffect, useRef, useState } from "react";

import type { components } from "@/api/generated/schema";
import { useAccountNaming } from "@/components/account/account-name";
import { AnonymizedName } from "@/components/account/anonymized-name";
import { ActorAccount } from "@/components/account/avatar-name";
import { usePendingLink } from "@/components/grid/pending-address";
import { LocalTime, useLocalTimestamp } from "@/components/local-time";
import { AppLink } from "@/components/ui/app-link";
import { formatConjunction } from "@/i18n/format";

import { type AuditObjectKind, correlationHref, historyHref } from "./audit-address";

type AuditEvent = components["schemas"]["AuditEvent"];

/** How a link of a cell shows: the whole cell, its text cut short. */
const LINK = "block truncate underline-offset-2 hover:underline";

/**
 * The name of the object of an inscription: the label it bore at the moment of the action; for an
 * account anonymised since, the neutral label; for a backup, which has none, its nature.
 */
export function useObjectName(): (object: Pick<AuditEvent["object"], "label" | "kind">) => string {
  const t = useTranslations("enums.AuditObjectKind");
  const naming = useAccountNaming();
  return ({ label, kind }) => label ?? (kind === "user" ? naming.kept(null) : t(kind));
}

/**
 * Render the author of an inscription: the account, its avatar before its name — the neutral label
 * for an account anonymised —, or the platform, which has no avatar.
 */
export function ActorCell({ actor }: { readonly actor: AuditEvent["actor"] }) {
  const t = useTranslations("enums.AuditActorKind");
  return actor.kind === "user" && actor.display_name !== undefined ? (
    <ActorAccount actor={actor} name={actor.display_name} />
  ) : (
    <span className="text-muted-foreground">{t(actor.kind)}</span>
  );
}

/**
 * The parameters of an inscription, as the contract gives them: codes, identifiers, labels kept.
 */
type AuditParams = AuditEvent["params"];
type PermissionCode = components["schemas"]["PermissionCode"];
type RetiredPermissionCode = components["schemas"]["RetiredPermissionCode"];
type AuditAccessRole = components["schemas"]["AuditAccessRole"];

/** The permissions that left the catalogue, each once: the type holds the list to the contract. */
const RETIRED: Readonly<Record<RetiredPermissionCode, true>> = {
  "lifecycle.write": true,
  "project_indicators.write": true,
};

/** Whether a code of an inscription is one the catalogue no longer holds. */
function isRetired(code: PermissionCode | RetiredPermissionCode): code is RetiredPermissionCode {
  return Object.hasOwn(RETIRED, code);
}

/**
 * What an action did to its object, in sentences of the language of the reader, composed from the
 * parameters the inscription keeps (WF-ARC-0110, #706) — the origin of an account created; the
 * fields of the identity a modification changed, and its attachment to the directory; the
 * permissions of a role created, those a modification granted and withdrew, and the label it bore
 * before; the roles an attribution granted and withdrew, by the labels they bore then
 * (WF-ADM-0090). The labels of the roles are shown as they were entered, never translated. None for
 * an action whose object says it all.
 */
function useAuditDetails(action: AuditEvent["action"], params: AuditParams): string | undefined {
  const t = useTranslations();
  const said = useTranslations("admin.auditLog.details");
  const locale = useLocale();
  const listed = (items: readonly string[]) => formatConjunction(items, locale);
  // The inscriptions written before a permission left the catalogue still cite it: it is worded
  // under `enums.RetiredPermissionCode`, by its own code, not under the permissions of the matrix.
  const permissions = (codes: readonly (PermissionCode | RetiredPermissionCode)[]) =>
    listed(
      codes.map((code) =>
        isRetired(code) ? t(`enums.RetiredPermissionCode.${code}`) : t(`permissions.${code}`),
      ),
    );
  const roles = (held: readonly AuditAccessRole[]) => listed(held.map((role) => role.label));
  // An account: its origin, the fields of its identity changed, its attachment to the directory.
  const account = ({ origin, fields = [], attached }: AuditParams): (string | false)[] => [
    origin !== undefined && t(`enums.UserOrigin.${origin}`),
    fields.length > 0 &&
      said("fields", {
        count: fields.length,
        fields: listed(fields.map((field) => t(`enums.AuditUserField.${field}`))),
      }),
    // Attached to the person of the directory who holds its address: it comes from it from now on.
    attached === true && said("attached", { origin: t("enums.UserOrigin.directory") }),
  ];
  // The parameters the contract keeps of an action (`AuditParams`): the state a project exited to,
  // the reason given, the kind of exchange applied; the instant of the backup taken is the cell's
  // own, written in the time zone of the workstation once the browser has.
  const exit = ({ to_state, reason, import_kind }: AuditParams) => [
    to_state !== undefined &&
      said("toState", { state: t(`enums.ProjectExit.to_state.${to_state}`) }),
    reason != null && reason !== "" && said("reason", { reason }),
    import_kind !== undefined &&
      said("importKind", { kind: t(`enums.ExchangeKind.${import_kind}`) }),
  ];
  // A role: the label it bore before, its permissions, those granted and withdrawn.
  const role = (params: AuditParams): (string | false)[] => [
    params.previous_label !== undefined && said("renamed", { label: params.previous_label }),
    params.permissions !== undefined &&
      said("permissions", {
        count: params.permissions.length,
        permissions: permissions(params.permissions),
      }),
    ...(
      [
        ["permissionsGranted", params.permissions_granted ?? []],
        ["permissionsWithdrawn", params.permissions_withdrawn ?? []],
      ] as const
    ).map(
      ([key, codes]) =>
        codes.length > 0 && said(key, { count: codes.length, permissions: permissions(codes) }),
    ),
  ];
  // An attribution: the roles granted and withdrawn — one that changes none is never inscribed.
  const attribution = (params: AuditParams): (string | false)[] => {
    const granted = params.access_roles_granted ?? [];
    const withdrawn = params.access_roles_withdrawn ?? [];
    return [
      granted.length > 0 && said("rolesGranted", { count: granted.length, roles: roles(granted) }),
      withdrawn.length > 0 &&
        said("rolesWithdrawn", { count: withdrawn.length, roles: roles(withdrawn) }),
    ];
  };
  const parts = [
    ...exit(params),
    ...account(params),
    ...role(params),
    ...attribution(params),
  ].filter((part) => part !== false);
  // A modification of a role that changes neither its label nor its permissions says so (#963).
  if (parts.length === 0) {
    return action === "access_role_update" ? said("roleUnchanged") : undefined;
  }
  return parts.reduce((first, second) => said("then", { first, second }));
}

/**
 * Render the action of an inscription, in words, and under it what it did to its object, in the
 * language of the reader — its whole sentence on hover, the cell cutting it short; the action alone
 * when its object says it all. The column sorts by the action: what it did is a part of it, never a
 * column of its own, which the server could not sort (WF-IHM-0060). Its two lines of small type
 * hold in a row (`ROW_REM`) by a line as high as the type; each cuts its text short across only
 * (`overflow-x: clip`), for the descenders and the accents, which pass the line, to show whole.
 */
export function ActionCell({ event }: { readonly event: AuditEvent }) {
  const t = useTranslations("enums.AuditAction");
  const details = useAuditDetails(event.action, event.params);
  const taken = event.params.backup_taken_at;
  if (details === undefined && taken === undefined) {
    return t(event.action);
  }
  return (
    <span className="flex flex-col text-xs leading-3">
      <span className="overflow-x-clip text-ellipsis whitespace-nowrap">{t(event.action)}</span>
      <ActionDetails details={details} taken={taken} />
    </span>
  );
}

/**
 * The second line of the cell of the action: what the action did, then, for a restoration, the
 * instant of the backup it restored (`RestoredDetails`).
 */
function ActionDetails({
  details,
  taken,
}: {
  readonly details: string | undefined;
  readonly taken: AuditEvent["params"]["backup_taken_at"];
}) {
  return taken === undefined ? (
    <DetailLine title={details}>{details}</DetailLine>
  ) : (
    <RestoredDetails details={details} taken={taken} />
  );
}

/**
 * The second line of the cell of a restoration: what it did, then the instant of the backup it
 * restored, written by the browser in its time zone (`LocalTime`); the same words, instant
 * included, are the title when the cell cuts the line short (#1673).
 */
function RestoredDetails({
  details,
  taken,
}: {
  readonly details: string | undefined;
  readonly taken: NonNullable<AuditEvent["params"]["backup_taken_at"]>;
}) {
  const said = useTranslations("admin.auditLog.details");
  const stamp = useLocalTimestamp(taken);
  const whole =
    details === undefined
      ? said.markup("backupTakenAt", { time: () => stamp })
      : said.markup("backupTakenAfter", { first: details, time: () => stamp });
  const time = () => <LocalTime value={taken} />;
  return (
    <DetailLine title={whole}>
      {details === undefined
        ? said.rich("backupTakenAt", { time })
        : said.rich("backupTakenAfter", { first: details, time })}
    </DetailLine>
  );
}

/**
 * A line of small type cut short across, whose whole text is its title when, and only when, it is
 * cut: a title that repeats a text shown whole is read twice by some assistive technologies (#967).
 */
function DetailLine({
  title,
  children,
}: {
  readonly title: string | undefined;
  readonly children: ReactNode;
}) {
  const { ref, cut } = useCut(title);
  return (
    <span
      ref={ref}
      title={cut ? title : undefined}
      className="overflow-x-clip text-ellipsis whitespace-nowrap text-muted-foreground"
    >
      {children}
    </span>
  );
}

/**
 * Whether the text of an element is cut short by its width: measured once the browser has written
 * it, and again when the cell changes size.
 */
function useCut(text: string | undefined): {
  readonly ref: RefObject<HTMLSpanElement | null>;
  readonly cut: boolean;
} {
  const ref = useRef<HTMLSpanElement>(null);
  const [cut, setCut] = useState(false);
  useEffect(() => {
    const element = ref.current;
    if (element === null) {
      return undefined;
    }
    const measure = () => {
      setCut(element.scrollWidth > element.clientWidth);
    };
    measure();
    if (typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [text]);
  return { ref, cut };
}

/** Render the nature of the object of an inscription, in words. */
export function ObjectKindCell({ kind }: { readonly kind: AuditObjectKind }) {
  const t = useTranslations("enums.AuditObjectKind");
  return t(kind);
}

/**
 * Render the object of an inscription by the label it bore at the moment of the action — an account
 * anonymised since by the neutral label; a backup, which has none, by its nature, never by its
 * identifier —, a link to it when the session may consult it.
 */
export function ObjectCell({
  object,
  href,
}: {
  readonly object: AuditEvent["object"];
  readonly href: string | undefined;
}) {
  const name = useObjectName()(object);
  const label = object.label;
  if (label === null) {
    return object.kind === "user" ? (
      <AnonymizedName />
    ) : (
      <span className="text-muted-foreground">{name}</span>
    );
  }
  return href === undefined ? (
    label
  ) : (
    <AppLink href={href} tabIndex={-1} className={LINK}>
      {label}
    </AppLink>
  );
}

/**
 * Render the project of an inscription by its code and its label at the moment of the action, a
 * link to it when the session may open it; or that the object belongs to no project.
 */
export function ProjectCell({
  project,
  href,
}: {
  readonly project: AuditEvent["project"];
  readonly href: string | undefined;
}) {
  const t = useTranslations("admin.auditLog");
  if (project === null) {
    return <span className="text-muted-foreground">{t("noProject")}</span>;
  }
  const name =
    project.code === null
      ? project.label
      : t("project", { code: project.code, label: project.label });
  return href === undefined ? (
    name
  ) : (
    <AppLink href={href} tabIndex={-1} className={LINK}>
      {name}
    </AppLink>
  );
}

/**
 * Render the link to the history of the object of an inscription: the journal filtered on its
 * nature and its identifier, its whole history — every other filter lifted —, back to the first
 * page, the sort kept — from the address last asked (`usePendingLink`).
 */
export function HistoryCell({ object }: { readonly object: AuditEvent["object"] }) {
  const t = useTranslations();
  const pathname = usePathname();
  const { href, onClick } = usePendingLink((query) => historyHref(pathname, query, object));
  const name = useObjectName()(object);
  return (
    <AppLink
      href={href}
      onClick={onClick}
      scroll={false}
      tabIndex={-1}
      aria-label={t("admin.auditLog.history", { object: name })}
      className="flex items-center justify-center text-muted-foreground hover:text-foreground"
    >
      <History aria-hidden="true" className="size-4" />
    </AppLink>
  );
}

/**
 * Render the correlation of an inscription, a link to the inscriptions of its request alone — those
 * of the background task it set off too —, the sort kept, from the address last asked.
 */
export function CorrelationCell({ correlation }: { readonly correlation: string }) {
  const t = useTranslations("admin.auditLog");
  const pathname = usePathname();
  const { href, onClick } = usePendingLink((query) =>
    correlationHref(pathname, query, correlation),
  );
  return (
    <AppLink
      href={href}
      onClick={onClick}
      scroll={false}
      tabIndex={-1}
      aria-label={t("correlated", { correlation })}
      className={LINK}
    >
      {correlation}
    </AppLink>
  );
}
