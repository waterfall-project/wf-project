// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { type KernelReading, settled } from "./interface-settled";

const LINK = "fe80000000000000a0b1c2fffed3e4f5";
const line = (scope: string, flags: string, name: string): string =>
  `${LINK} 0b 40 ${scope} ${flags} ${name}`;

function reading(inet6: string | undefined, over: Partial<KernelReading> = {}): KernelReading {
  return { disableIpv6: "0", addrGenMode: "0", inet6, ...over };
}

describe("an interface the host has settled", () => {
  it("is not settled while its address of the link is tentative [US-2860b]", () => {
    expect(settled("veth1", reading(line("20", "40", "veth1")))).toBe(false);
  });

  it("is settled once its address of the link is permanent [US-2860b]", () => {
    expect(settled("veth1", reading(line("20", "80", "veth1")))).toBe(true);
  });

  it("is not settled while it has no address of the link yet [US-2860b]", () => {
    expect(settled("veth1", reading(""))).toBe(false);
    expect(settled("veth1", reading(undefined))).toBe(false);
  });

  it("reads the address of its own name, and of the link scope only [US-2860b]", () => {
    const others = [line("20", "80", "veth2"), line("00", "80", "veth1")].join("\n");
    expect(settled("veth1", reading(others))).toBe(false);
    expect(settled("veth1", reading(`${others}\n${line("20", "80", "veth1")}`))).toBe(true);
  });

  it("has nothing left to change with IPv6 off or its setting gone [US-2860b]", () => {
    expect(settled("veth1", reading("", { disableIpv6: "1" }))).toBe(true);
    expect(settled("veth1", reading("", { disableIpv6: undefined }))).toBe(true);
  });

  it("has nothing left to change when the kernel makes no address of the link [US-2860b]", () => {
    expect(settled("veth1", reading("", { addrGenMode: "1" }))).toBe(true);
  });
});
