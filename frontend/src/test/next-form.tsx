// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The form of Next as a test reads it (US-5730): a form that says what it was told of
 * prefetching, `data-prefetch`, `undefined` when nothing was. A test puts it in the place of
 * next/form (`vi.mock`).
 */
import type { ComponentProps } from "react";

/** A form of the document in the place of the form of Next. */
export default function Form({
  action,
  prefetch,
  scroll,
  ...props
}: Omit<ComponentProps<"form">, "action"> & {
  readonly action: string;
  readonly prefetch?: false | null;
  readonly scroll?: boolean;
}) {
  return (
    <form
      {...props}
      action={action}
      data-prefetch={String(prefetch)}
      data-scroll={String(scroll)}
    />
  );
}
