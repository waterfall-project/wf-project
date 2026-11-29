// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A field to search a list in: a `combobox` and its `listbox`, as the pattern of the ARIA authoring
 * practices draws them (list autocomplete, the first option that matches made active), over the
 * popover of Radix (US-3650). It reads nothing: its options, in named groups, are given to it, and it
 * filters them on their text — every word typed found in the label or the keywords of an option,
 * without regard to case or accents.
 *
 * The focus stays in the field: the active option is told by `aria-activedescendant`, the arrows
 * move it, Enter picks it, a click too. A key it does not take — Tab, Enter with the list closed —
 * goes on to the caller, whose dialog or cell does with it what it does. Escape closes an open list;
 * with `onCancel`, it is handed to the caller at once, open or not, as a cell that abandons its entry
 * wants (US-3660). Radix would close the popover on Escape itself; it is held here so that one press
 * does one thing, and a dialog under the list stays open.
 */
"use client";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  type KeyboardEvent,
  type ReactNode,
  type Ref,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";

import { Input } from "./input";
import { Popover, PopoverAnchor, PopoverContent } from "./popover";
import { cn } from "./utils";

/** An option of the list: the value it stands for, and the text it is found and shown by. */
export interface ComboboxOption {
  readonly value: string;
  /** What the option says, and what the field shows once it is picked. */
  readonly label: string;
  /** What the filter reads beside the label: a code, the node of a role. */
  readonly keywords?: readonly string[];
}

/** A named group of options; a group no option of which matches is not shown. */
export interface ComboboxGroup<O extends ComboboxOption = ComboboxOption> {
  /** What tells the group apart from the others, unique in the list. */
  readonly key: string;
  readonly label: string;
  readonly options: readonly O[];
}

/** How an option was picked: by Enter, which a cell takes as validating, or by a click. */
export type ComboboxVia = "enter" | "click";

/** What a field to search a list in is given. */
export interface ComboboxProps<O extends ComboboxOption> {
  /** The identifier of the field, which a visible label points to. */
  readonly id?: string;
  /** The name of the field and of its list. */
  readonly label: string;
  readonly groups: readonly ComboboxGroup<O>[];
  /** The value picked, if any. */
  readonly value: string | undefined;
  /**
   * What the field shows of the value picked when no option given stands for it — a value a filter
   * leaves out, or one deactivated since it was picked.
   */
  readonly valueText?: string | undefined;
  readonly onPick: (value: string, via: ComboboxVia) => void;
  /** Hand Escape to the caller, the list open or not; without it, Escape only closes the list. */
  readonly onCancel?: (() => void) | undefined;
  /** How an option is drawn in the list; its label by default. */
  readonly renderOption?: ((option: O) => ReactNode) | undefined;
  /** Whether the list is open as the field is shown. */
  readonly defaultOpen?: boolean | undefined;
  /** What the search starts from: the character that opened a cell. */
  readonly defaultQuery?: string | undefined;
  readonly placeholder?: string | undefined;
  readonly inputRef?: Ref<HTMLInputElement> | undefined;
  readonly className?: string | undefined;
}

/** A text made comparable: lower case, without accents. */
function folded(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

/** Whether every word of a search is found in what an option is read by. */
function matches(option: ComboboxOption, words: readonly string[]): boolean {
  const read = folded([option.label, ...(option.keywords ?? [])].join(" "));
  return words.every((word) => read.includes(word));
}

/** The groups as a search leaves them: the options that match, the empty groups left out. */
export function filterGroups<O extends ComboboxOption>(
  groups: readonly ComboboxGroup<O>[],
  query: string,
): readonly ComboboxGroup<O>[] {
  const words = folded(query).split(/\s+/u).filter(Boolean);
  return groups
    .map((group) => ({
      ...group,
      options: group.options.filter((option) => matches(option, words)),
    }))
    .filter((group) => group.options.length > 0);
}

/** The option a step of the arrows makes active, from the one active, going round at the ends. */
function stepped(values: readonly string[], active: string | undefined, step: 1 | -1): string {
  const at = active === undefined ? -1 : values.indexOf(active);
  const from = at === -1 ? (step === 1 ? -1 : 0) : at;
  return values[(from + step + values.length) % values.length] ?? "";
}

/**
 * The active option: the one the arrows or the pointer made so, if the list still holds it; else the
 * value picked, while no search goes on; else the first.
 */
function activeOf(
  values: readonly string[],
  active: string | undefined,
  value: string | undefined,
  searching: boolean,
): string | undefined {
  if (active !== undefined && values.includes(active)) {
    return active;
  }
  return value !== undefined && !searching && values.includes(value) ? value : values[0];
}

/** Where the field stands as a key is pressed, and what it can do. */
interface KeyState {
  readonly open: boolean;
  readonly values: readonly string[];
  readonly current: string | undefined;
  readonly cancels: boolean;
  readonly openList: () => void;
  readonly activate: (value: string) => void;
  readonly pick: (value: string) => void;
  readonly close: () => void;
  readonly cancel: () => void;
}

/** What a key does in the field, if the field takes it: the arrows, Enter on an option, Escape. */
function keyAction(key: string, state: KeyState): (() => void) | undefined {
  const { open, values, current } = state;
  switch (key) {
    case "ArrowDown":
    case "ArrowUp":
      return () => {
        if (!open) {
          state.openList();
        } else if (values.length > 0) {
          state.activate(stepped(values, current, key === "ArrowDown" ? 1 : -1));
        }
      };
    case "Enter":
      return open && current !== undefined
        ? () => {
            state.pick(current);
          }
        : undefined;
    case "Escape":
      if (state.cancels) {
        return state.cancel;
      }
      return open ? state.close : undefined;
    default:
      return undefined;
  }
}

/** The list of the options, in their named groups, the active one marked, the one picked checked. */
function OptionList<O extends ComboboxOption>({
  id,
  label,
  groups,
  value,
  current,
  optionId,
  renderOption,
  onActivate,
  onPick,
}: {
  readonly id: string;
  readonly label: string;
  readonly groups: readonly ComboboxGroup<O>[];
  readonly value: string | undefined;
  readonly current: string | undefined;
  readonly optionId: (value: string) => string;
  readonly renderOption: ((option: O) => ReactNode) | undefined;
  readonly onActivate: (value: string) => void;
  readonly onPick: (value: string) => void;
}) {
  return (
    <div role="listbox" id={id} aria-label={label}>
      {groups.map((group, at) => (
        <div key={group.key} role="group" aria-labelledby={`${id}-${String(at)}`} className="py-1">
          <div
            role="presentation"
            id={`${id}-${String(at)}`}
            className="px-2 py-1 text-xs font-medium text-muted-foreground"
          >
            {group.label}
          </div>
          {group.options.map((option) => (
            <div
              key={option.value}
              id={optionId(option.value)}
              role="option"
              aria-selected={option.value === current}
              className="flex cursor-default items-center gap-2 rounded-sm px-2 py-1 text-sm aria-selected:bg-accent aria-selected:text-accent-foreground"
              onPointerMove={() => {
                onActivate(option.value);
              }}
              onClick={() => {
                onPick(option.value);
              }}
            >
              <Check
                aria-hidden="true"
                className={cn("size-3.5 shrink-0", option.value !== value && "invisible")}
              />
              {renderOption === undefined ? option.label : renderOption(option)}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

/** Render a field to search a list in. */
export function Combobox<O extends ComboboxOption>({
  id,
  label,
  groups,
  value,
  valueText,
  onPick,
  onCancel,
  renderOption,
  defaultOpen = false,
  defaultQuery,
  placeholder,
  inputRef,
  className,
}: ComboboxProps<O>) {
  const t = useTranslations("combobox");
  const own = useId();
  const listId = `${own}-list`;
  // What is typed, while a search goes on; none when the field shows the value picked.
  const [query, setQuery] = useState(defaultQuery);
  const [open, setOpen] = useState(defaultOpen || defaultQuery !== undefined);
  const [active, setActive] = useState<string | undefined>(undefined);
  const shown = useMemo(() => filterGroups(groups, query ?? ""), [groups, query]);
  const values = useMemo(
    () => shown.flatMap((group) => group.options.map((option) => option.value)),
    [shown],
  );
  const places = useMemo(() => new Map(values.map((each, at) => [each, at])), [values]);
  const current = activeOf(values, active, value, query !== undefined);
  const expanded = open && values.length > 0;
  const optionId = (option: string) => `${own}-option-${String(places.get(option) ?? -1)}`;
  const anchor = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (expanded && current !== undefined) {
      document.getElementById(optionId(current))?.scrollIntoView({ block: "nearest" });
    }
  });
  const picked = groups.flatMap((group) => group.options).find((option) => option.value === value);

  const close = () => {
    setOpen(false);
    setQuery(undefined);
    setActive(undefined);
  };
  const pick = (option: string, via: ComboboxVia) => {
    close();
    onPick(option, via);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    const action = keyAction(event.key, {
      open,
      values,
      current,
      cancels: onCancel !== undefined,
      openList: () => {
        setOpen(true);
      },
      activate: setActive,
      pick: (option) => {
        pick(option, "enter");
      },
      close,
      cancel: () => {
        close();
        onCancel?.();
      },
    });
    if (action !== undefined) {
      // Taken here, the key goes no further: neither the form nor the grid around sees it.
      event.preventDefault();
      event.stopPropagation();
      action();
    }
  };

  return (
    <Popover open={open && (expanded || query !== undefined)}>
      <PopoverAnchor asChild>
        <div ref={anchor} className={cn("w-full", className)}>
          <Input
            ref={inputRef}
            id={id}
            role="combobox"
            aria-label={label}
            aria-expanded={expanded}
            aria-controls={expanded ? listId : undefined}
            aria-activedescendant={
              expanded && current !== undefined ? optionId(current) : undefined
            }
            aria-autocomplete="list"
            autoComplete="off"
            placeholder={placeholder}
            value={query ?? picked?.label ?? valueText ?? ""}
            onChange={(event) => {
              setQuery(event.target.value);
              setActive(undefined);
              setOpen(true);
            }}
            onClick={() => {
              setOpen(true);
            }}
            onKeyDown={onKeyDown}
            onBlur={close}
          />
        </div>
      </PopoverAnchor>
      <PopoverContent
        align="start"
        // A list beside its field, not a dialog: the focus stays in the field, which names the
        // active option.
        role="presentation"
        className="max-h-72 w-(--radix-popover-trigger-width) min-w-60 overflow-y-auto p-1"
        onOpenAutoFocus={(event) => {
          event.preventDefault();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
        }}
        onEscapeKeyDown={(event) => {
          event.preventDefault();
        }}
        onInteractOutside={(event) => {
          if (event.target instanceof Node && anchor.current?.contains(event.target)) {
            event.preventDefault();
            return;
          }
          close();
        }}
        // A press in the list keeps the focus in the field, which a click then picks from.
        onMouseDown={(event) => {
          event.preventDefault();
        }}
      >
        {expanded ? (
          <OptionList
            id={listId}
            label={label}
            groups={shown}
            value={value}
            current={current}
            optionId={optionId}
            renderOption={renderOption}
            onActivate={setActive}
            onPick={(option) => {
              pick(option, "click");
            }}
          />
        ) : (
          <p role="status" className="px-2 py-1 text-sm text-muted-foreground">
            {t("noMatch")}
          </p>
        )}
      </PopoverContent>
    </Popover>
  );
}
