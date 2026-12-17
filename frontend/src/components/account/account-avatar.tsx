// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The avatar of an account, wherever a screen cites it (WF-ADM-0080, US-4600): the image the
 * account carries, which the browser reads from the route of the front that relays it
 * (`app/users/[userId]/avatar`), or its initials — the default image of an account without one,
 * shown too while the image loads, and when the route has none to give (404).
 *
 * The address of the image carries the version of the avatar (`avatar_version`, #4322): a replaced
 * or withdrawn avatar changes the address on every screen that cites the account, and the browser
 * never shows the image it kept of the one before. An account without an avatar (`has_avatar`
 * false) asks for no image at all.
 *
 * Beside the name of the account, the avatar says nothing more: it is hidden from the readers of
 * the screen unless it is given a name of its own (`alt`), as on the screen of the avatar.
 *
 * Neither server nor client: a page of the server and a component of the browser render it alike.
 */
import type { components } from "@/api/generated/schema";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";

/** What an avatar is drawn from: the account, whether it carries an image, and its version. */
export type AvatarHolder = Pick<
  components["schemas"]["UserAccount"],
  "user_id" | "has_avatar" | "avatar_version"
>;

/**
 * The address of the image of an account's avatar on the front, named by its version; none for an
 * account without an avatar.
 */
export function avatarAddress(holder: AvatarHolder): string | undefined {
  return holder.has_avatar
    ? `/users/${encodeURIComponent(holder.user_id)}/avatar?v=${String(holder.avatar_version)}`
    : undefined;
}

/** The account, its initials, and how the avatar is drawn and named. */
export interface AccountAvatarProps {
  readonly holder: AvatarHolder;
  /** What the avatar shows without its image. */
  readonly initials: string;
  /** The name of the image for the readers of the screen; none, and it is hidden to them. */
  readonly alt?: string;
  /** The size and the frame of the avatar. */
  readonly className?: string;
  /** The text of the initials, on a large avatar. */
  readonly initialsClassName?: string;
}

/** Render the avatar of an account: its image, or its initials. */
export function AccountAvatar({
  holder,
  initials,
  alt,
  className,
  initialsClassName,
}: AccountAvatarProps) {
  const source = avatarAddress(holder);
  return (
    <Avatar className={className} {...(alt === undefined ? { "aria-hidden": true } : {})}>
      {source === undefined ? null : <AvatarImage src={source} alt={alt ?? ""} />}
      <AvatarFallback className={initialsClassName}>{initials}</AvatarFallback>
    </Avatar>
  );
}
