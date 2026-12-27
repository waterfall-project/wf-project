// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The name of a cited account after its avatar: its image, or the initials of its name
 * (WF-ADM-0080) — a contributor of a project, the author of a write (US-5490). The neutral label
 * stands for the name of an account anonymised, which has no initials (WF-ADM-0060).
 *
 * A name the box cuts short ends in an ellipsis and bears its whole text as a tooltip
 * (`TruncatedLabel`, US-3780).
 *
 * Neither server nor client: a page of the server and a component of the browser render it alike.
 */
import { useLocale } from "next-intl";

import type { components } from "@/api/generated/schema";
import { TruncatedLabel } from "@/components/ui/truncated-label";

import { AccountAvatar, type AvatarHolder } from "./account-avatar";
import { KeptName } from "./anonymized-name";
import { nameInitials } from "./initials";

/** Render the avatar of an account and, beside it, the name the API gives it. */
export function AvatarName({
  holder,
  name,
}: {
  readonly holder: AvatarHolder;
  /** The displayed name; null for an account anonymised. */
  readonly name: string | null;
}) {
  const locale = useLocale();
  return (
    <span className="inline-flex max-w-full min-w-0 items-center gap-1.5">
      <AccountAvatar holder={holder} initials={nameInitials(name, locale)} className="size-5" />
      <TruncatedLabel className="min-w-0">
        <KeptName name={name} />
      </TruncatedLabel>
    </span>
  );
}

/**
 * Render the account a write is attributed to (`ActorRef`, `kind: user`), its avatar before its
 * name. The contract requires the identifier and the avatar of every account cited; the generated
 * type cannot say so, the platform having none: an author without an identifier has no avatar.
 */
export function ActorAccount({
  actor,
  name,
}: {
  readonly actor: components["schemas"]["ActorRef"];
  readonly name: string | null;
}) {
  const { user_id, has_avatar = false, avatar_version = 0 } = actor;
  return user_id === undefined ? (
    <KeptName name={name} />
  ) : (
    <AvatarName holder={{ user_id, has_avatar, avatar_version }} name={name} />
  );
}
