// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Whether the host has settled an interface, read from what the kernel says of it (#6145). Pure:
 * the files are read by `components.ts`, and what they hold is decided here, where a test can say
 * it.
 */

/** `IFA_F_TENTATIVE` (`linux/if_addr.h`): an IPv6 address whose duplicate detection goes on. */
const TENTATIVE = 0x40;
/** The scope of an IPv6 address of the link (`IPV6_ADDR_LINKLOCAL`, `/proc/net/if_inet6`). */
const LINK_SCOPE = 0x20;

/** What the kernel says of an interface; `undefined` for a file that is not there. */
export interface KernelReading {
  /** `/proc/sys/net/ipv6/conf/<name>/disable_ipv6`. */
  disableIpv6: string | undefined;
  /** `/proc/sys/net/ipv6/conf/<name>/addr_gen_mode`. */
  addrGenMode: string | undefined;
  /** `/proc/net/if_inet6`: address, index, prefix, scope, flags, name; hexadecimal but the name. */
  inet6: string | undefined;
}

/**
 * Whether the interface has nothing left to change: its address of the link made, its duplicate
 * detection over. An interface that gets no such address — IPv6 off or unknown, or no address
 * generated (`addr_gen_mode` 1 is `IN6_ADDR_GEN_MODE_NONE`) — has nothing left to change.
 */
export function settled(name: string, reading: KernelReading): boolean {
  if (reading.disableIpv6 !== "0" || reading.addrGenMode === "1") {
    return true;
  }
  return (reading.inet6 ?? "")
    .split("\n")
    .map((line) => line.trim().split(/\s+/))
    .some(
      ([, , , scope = "", flags = "", interfaceName]) =>
        interfaceName === name &&
        Number.parseInt(scope, 16) === LINK_SCOPE &&
        (Number.parseInt(flags, 16) & TENTATIVE) === 0,
    );
}
