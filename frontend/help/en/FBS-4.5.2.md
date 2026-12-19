# Remaining to commit grid

## What the screen shows

The grid of the screen of the [remaining to commit](FBS-4.5.md), on the main structure of the revision: the tasks in the order of the plan and their estimate lines, by default those of the started tasks alone. For each line, the budgeted amount, its quantities and its re-estimated at the previous review, then its current quantities and re-estimated: the review reads what was estimated the last time, and enters what it estimates today.

## Its commands

The gestures of structure, in the menu of a cell and at their keys, as in the estimate: **Insert below** (`Insert`), **Insert a sub-task** (`Alt+Insert`), **Insert a line** (`Ctrl+Insert`), **Indent** (`Alt+Shift+→`), **Outdent** (`Alt+Shift+←`), **Move up** (`Alt+Shift+↑`), **Move down** (`Alt+Shift+↓`), **Delete** (`Ctrl+Delete`). A line or a task added after the reference revision is an unanticipated line: its budgeted amount is zero, it weighs on the remaining to commit and never on the reference budget.

The submenu **Subproject** carries the line, or the selection, to a subproject; it is not offered on a provision line, nor on the line of a started task whose subproject has received actual costs.

The grid takes the paste of a block copied from a spreadsheet (`Ctrl+V`), on the active cell: it re-estimates the figures of the lines shown, by the rules and the refusals of the entry, after a preview confirmed by **Apply the paste**; the budget and the previous review, computed, are set aside by the server and named in the preview. It is entered where the structure lists “Re-estimate the remaining to commit” available, and each line where it says it accepts it: the lines of a completed task are no longer modified. A task is completed when all its lines bear a zero remaining to commit: the server refuses the entry that completes it without a date, and the screen then asks the **Completion date** (the day proposed), and replays the entry with it; if you give it up, nothing is written and the refusal is told at the cell. A date the server refuses — before the start of the task, for example — is told at the cell too, and the date is not asked again. A task is reopened from the [Kanban](FBS-4.5.3.md).

The deletion of a started or completed task is refused by the server: a started task is brought to zero through its remaining to commit, and the refusal, in the planning, estimate or remaining to commit grid, carries a link to its line in that grid. For a summary task, the refusal does not say which of its subordinates is the cause: the link shows the started tasks and the completed tasks, and the server is what knows which.

## Its columns and computed values

The budgeted amount is the one the reference revision set; the re-estimated amount follows the reviews of the remaining to commit. The three amounts are computed: a computed cell says what it depends on. The mark “Started task past its finish” comes from the server, like **Deactivated object**: a line that employs an object of the reference data deactivated since stays readable, with its labels. So does **Own lines open**, an icon and a text: it marks a started summary task whose subordinates are all completed, and its own lines outside provisions, the only open lines of the phase; a provision line is never marked. The screen does not deduce it from the subordinates.

## Keyboard gestures

- The handle of the row, in the column of the number: `Space` selects it, `Shift+↑` and `Shift+↓` extend the selection, `Esc` lifts it; `Alt+Shift` and an arrow move it.
- `Shift+F10` or the Menu key opens the menu of the cell.
- The moves in the grid, the entry and the sort are described in the help of the [remaining to commit](FBS-4.5.md).
- On a Mac, `⌘` stands for `Ctrl`, `⌥` for `Alt` and `⇧` for `Shift`.

## See also

- [The remaining to commit](FBS-4.5.md), the whole screen, and [its indicators](FBS-4.5.1.md);
- [the estimate grid](FBS-4.4.2.md), [the Kanban](FBS-4.5.3.md);
- the notions: [the remaining to commit and the updated estimate](notions/reste-a-engager.md), [the reference budget](notions/budget-de-reference.md).
