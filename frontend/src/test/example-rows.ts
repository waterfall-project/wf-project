// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

/** What an example holds, or the failure of the test that expected it. */
export function found<Row>(row: Row | undefined): Row {
  if (row === undefined) {
    throw new Error("the example holds the row the scenario needs");
  }
  return row;
}

/** A row as the page read it before a role was attached elsewhere: its deactivation is offered. */
export function offeredDeactivation<
  Row extends { available_commands: readonly { command: string }[] },
>(row: Row): Row {
  if (!row.available_commands.some(({ command }) => command === "deactivate")) {
    throw new Error("the example holds the deactivation the scenario needs");
  }
  return {
    ...row,
    available_commands: row.available_commands.map((command) =>
      command.command === "deactivate"
        ? { ...command, is_available: true, missing_conditions: [] }
        : command,
    ),
  };
}
