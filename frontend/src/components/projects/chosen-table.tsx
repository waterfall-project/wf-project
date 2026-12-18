// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A list of a project whose columns the user chooses and widens, like a grid (US-5000, #6409): the
 * menu « Colonnes » of the grids (`GridToolbar`), the handle of the width of each column, and the
 * settings kept as a display preference of the account under a key of the list, with the rules of
 * the grids (`initialSettings`, `recordedPreferences`): a preference kept is kept, and a column the
 * list offers since follows `known_columns`. The list is neither sorted nor filtered here.
 *
 * The cells of a row ask `ChosenCell` for their column: a column hidden renders none, in the rows
 * as in the header. A column that is pinned never hides nor widens. Every prop is data, never a
 * function: a server component hands it over (défaut n° 12 de `typescript.md`).
 */
"use client";

import { useTranslations } from "next-intl";
import {
  type ComponentProps,
  createContext,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  useContext,
  useRef,
  useState,
} from "react";

import { pressedKeys, pressesKey } from "@/components/commands/shortcuts";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { boundedWidth, MAX_WIDTH, MIN_WIDTH, RESIZE_STEP } from "@/components/grid/columns";
import { GridToolbar } from "@/components/grid/grid-toolbar";
import {
  defaultSettings,
  type GridPreferences,
  type GridSettings,
  gridShape,
  initialSettings,
  recordedPreferences,
  useSettingsWriter,
} from "@/components/grid/settings";
import { cn } from "@/components/ui/utils";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

/** A column of a list the user chooses. */
export interface ChosenColumn {
  /** Its key in the preferences of the list: stable. */
  readonly key: string;
  readonly label: string;
  /** Its width when the user set none, in pixels: where a drag or an arrow starts from. */
  readonly width: number;
  /** Whether it stays shown and keeps its width. */
  readonly pinned?: boolean;
  /** Whether it starts hidden, for an account that kept no choice. */
  readonly hidden?: boolean;
}

/** What the cells of the rows read of the settings. */
const SettingsContext = createContext<GridSettings | undefined>(undefined);

/** The class of a cell, and the cell of a column: none while the column is hidden. */
export function ChosenCell({
  column,
  ...props
}: ComponentProps<typeof TableCell> & { readonly column: string }) {
  const settings = useContext(SettingsContext);
  if (settings?.visibility[column] === false) {
    return null;
  }
  return <TableCell {...props} />;
}

/** The handle that widens a column: dragged, or moved by the arrows once it has the focus. */
function ResizeHandle({
  label,
  width,
  onWidth,
}: {
  readonly label: string;
  readonly width: number;
  readonly onWidth: (width: number) => void;
}) {
  const t = useTranslations("grid");
  const from = useRef<{ readonly x: number; readonly width: number } | undefined>(undefined);
  const resize = (event: KeyboardEvent) => {
    if (pressesKey("resizeColumn", event.key)) {
      event.preventDefault();
      onWidth(width + (event.key === pressedKeys("resizeColumn")[0] ? -RESIZE_STEP : RESIZE_STEP));
    }
  };
  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label={t("resize", { column: label })}
      aria-valuenow={width}
      aria-valuemin={MIN_WIDTH}
      aria-valuemax={MAX_WIDTH}
      tabIndex={0}
      onKeyDown={resize}
      onPointerDown={(event: PointerEvent<HTMLElement>) => {
        if (event.button !== 0) {
          return;
        }
        event.currentTarget.setPointerCapture(event.pointerId);
        from.current = { x: event.clientX, width };
        event.preventDefault();
      }}
      onPointerMove={(event: PointerEvent<HTMLElement>) => {
        const start = from.current;
        if (start !== undefined) {
          onWidth(start.width + (event.clientX - start.x));
        }
      }}
      onPointerUp={() => {
        from.current = undefined;
      }}
      onPointerCancel={() => {
        from.current = undefined;
      }}
      className={cn(
        "absolute top-0 right-0 h-full w-1.5 cursor-col-resize touch-none select-none",
        "hover:bg-border focus-visible:bg-ring focus-visible:outline-2 focus-visible:outline-ring",
      )}
    />
  );
}

/** The preferences without the widths of the pinned columns: they never widen. */
function withoutPinnedWidths(
  preferences: GridPreferences | undefined,
  columns: readonly ChosenColumn[],
): GridPreferences | undefined {
  if (preferences?.column_widths === undefined) {
    return preferences;
  }
  const pinned = new Set(columns.filter((c) => c.pinned === true).map((c) => c.key));
  return {
    ...preferences,
    column_widths: Object.fromEntries(
      Object.entries(preferences.column_widths).filter(([key]) => !pinned.has(key)),
    ),
  };
}

/**
 * A table named by its title, under the menu of its columns, its headers each with the handle of
 * its width; the rows are `children`, whose cells are `ChosenCell`s.
 */
export function ChosenTable({
  label,
  gridKey,
  columns,
  preferences,
  children,
}: {
  readonly label: string;
  /** The key of its preferences in the account (`DisplayPreferences.grids`). */
  readonly gridKey: string;
  readonly columns: readonly ChosenColumn[];
  /** What the account kept for the key; none, it kept nothing. */
  readonly preferences: GridPreferences | undefined;
  readonly children: ReactNode;
}) {
  const [settings, setSettings] = useState(() =>
    initialSettings(withoutPinnedWidths(preferences, columns), columns),
  );
  const shape = gridShape(columns);
  const writer = useSettingsWriter(gridKey);
  const change = (next: GridSettings) => {
    setSettings(next);
    writer.record(
      recordedPreferences(preferences, next, preferences?.sort, undefined, undefined, shape),
    );
  };
  const widthOf = (column: ChosenColumn) => settings.sizing[column.key] ?? column.width;
  const toggled = columns
    .filter((column) => column.pinned !== true)
    .map((column) => ({
      key: column.key,
      label: column.label,
      visible: settings.visibility[column.key] !== false,
      toggle: (visible: boolean) => {
        change({ ...settings, visibility: { ...settings.visibility, [column.key]: visible } });
      },
    }));
  return (
    <SettingsContext.Provider value={settings}>
      <GridToolbar
        columns={toggled}
        onDefaultColumns={() => {
          change(defaultSettings(columns));
        }}
        search={undefined}
        onSearch={undefined}
        undoable={undefined}
        grid={label}
      />
      <OutcomeNotice outcome={writer.outcome} onClear={writer.clear} dismissible />
      <Table aria-label={label} list={label} className="w-full">
        <TableHeader>
          <TableRow>
            {columns
              .filter((column) => settings.visibility[column.key] !== false)
              .map((column) => {
                const sized = settings.sizing[column.key];
                return (
                  <TableHead
                    key={column.key}
                    className="relative py-1.5"
                    style={
                      sized === undefined
                        ? undefined
                        : { width: sized, minWidth: sized, maxWidth: sized }
                    }
                  >
                    {column.label}
                    {column.pinned === true ? null : (
                      <ResizeHandle
                        label={column.label}
                        width={widthOf(column)}
                        onWidth={(width) => {
                          change({
                            ...settings,
                            sizing: {
                              ...settings.sizing,
                              [column.key]: boundedWidth(width, MIN_WIDTH, MAX_WIDTH),
                            },
                          });
                        }}
                      />
                    )}
                  </TableHead>
                );
              })}
          </TableRow>
        </TableHeader>
        <TableBody>{children}</TableBody>
      </Table>
    </SettingsContext.Provider>
  );
}
