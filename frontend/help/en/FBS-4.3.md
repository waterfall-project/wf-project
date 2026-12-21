# Planning

## What the screen shows

The planning of a revision: the tree of the tasks of the structure read, with their durations, their dates and their links, and the Gantt in the last column of the grid, row for row. It is the view of the cost structure on the side of time; the estimate is its view on the side of money, on the same tree.

The banner at the top says the reading context: the revision read, what the grid reads and the active filters; the project is named by the menu and the breadcrumb. The tabs **Project**, **Amendments** and **Risks** — each of the last two with its count, and only when the revision has some — choose what the grid reads: the project by default, an amendment or the estimate of a risk; on an amendment or a risk, the button beside them names the one read and offers the others, a merged amendment or a consumed risk estimate said so. The arrows go from one tab to the next, Enter or Space opens it. On a marked revision, it says that nothing is entered: a [marked revision](notions/revisions.md) is frozen.

The dates of the tasks in automatic mode are calculated by the server, from their duration, their links and their calendar: the screen shows them as it renders them, and dates nothing itself. The planning is the source of the years of consumption of the estimate and of the [planned value](notions/valeur-planifiee.md) when the revision becomes the reference.

## Its commands

At the top of the screen:

- **Export** offers the export formats of the grid, and **Import / Export** leads to the imports and exports of the revision. The screens next to the planning — **Timelines**, **Imports and exports**, **Task tree** — are opened from the menu, under the planning, in the same context: the header carries no button for them.
- **Contractualise the amendment**, on the amendment only: reads the report of the merge — tasks, lines and links added, modified, removed, started tasks that will be completed, reasons that refuse it —, asks for the version name of the revision produced, then hands the merge to the background processing. Unavailable as long as the revision has no amendment to merge (“an unmerged amendment”); refused by the reasons the report names. On an out-of-date amendment — the project has received writes since its last update —, it updates it first, asking nothing when the update signals nothing, then presents the report of the merge; when the update keeps a value or is refused, the contractualisation does not go through, says so with the report of the update, and **Update the amendment** stays offered. It is not offered on an out-of-date amendment you may not update.
- **Update the amendment**, on an out-of-date amendment only — the screen says so. Opened after the project changed, the grid of an amendment you may update updates it automatically when the update signals nothing, and a notice says so; otherwise, or if the grid was open before the change, the command presents the report of the update, then confirms it; the grid is read anew. The report has three packets, and an empty packet is not shown: what the project received and enters the amendment (added, modified, removed); what the amendment keeps against the project, each value told by its two values, **Yours** and **The project’s**, with the rule in plain words (you changed this value, and so did the project: yours is kept), and “—” when a kept value has no field to show; and what prevents the update, each reason that names a task leading to it in one gesture — for a link, its two tasks — in the grid of the amendment, or in the project when the task comes from it. A reason of refusal prevents the confirmation; a stale report is read anew. An entry made while the report is presented is kept, and the screen says so: it is replayed after the confirmation when the report does not touch its line; otherwise the screen says the value that was entered, for you to enter it again if you still want it; and when the entry could not be written, the screen says so and points to the refusal, said above. The notice above the grid says since when the amendment is out of date, when the service knows it.
- **Abandon the amendment**, on an amendment not yet merged of the revision in progress only: asks for a confirmation, deletes the amendment and returns to the project. It is offered only when the structure says it available; the abandon is irreversible.

Above the grid:

- **Planning settings** shows the **Planning start date**, the day the automatic tasks without a predecessor start on, as the server gives it. **Change…**, where the structure is entered, asks for the new day and confirms it: the server redates the tasks that depend on it, and refuses a day without a worked hour in the default calendar, naming the next working day.
- **Work package or order item** filters the grid on the task that bears a work package or an order item of the work breakdown, with its subordinates and its ancestors. The banner shows the filter and allows to lift it.
- **Origin** retains the tasks that came of the occurrence of a risk — **Coming from a risk** — or of a risk occurred that you choose; the server filters, with the ancestors of the tasks retained, and the address keeps the choice. A task that came of a risk bears, after the icon of its nature, a discreet mark that names that risk; the others bear none.
- **Search a label** keeps the tasks whose label contains the text entered.
- **Columns** chooses the columns shown; **Tree** folds everything, unfolds everything, or folds down to a level.
- **Undo** (`Ctrl+Z`) and **Redo** (`Ctrl+Shift+Z`), where the structure is entered. Each entry, each gesture of structure and each paste is one entry of the history the server keeps, per revision and per user, for as long as the session lasts — the last fifty at least: they are undone one at a time, in reverse order. Undoing an entry that another contributor has since taken over is refused, naming the object in conflict.
- **Insert a task**, in an empty grid, creates its first task.
- **Generate the planning skeleton**, in the empty grid of the project: generates the skeleton from the work breakdown — a summary task per work package and per order item, a task per deliverable and their end milestones. Unavailable once the structure holds a task.

In the menu of a cell (right click, `Shift+F10` or the Menu key): **Insert below**, **Insert a sub-task**, **Indent**, **Outdent**, **Move up**, **Move down**, **Delete**, the folding of the row, **Undo** and **Redo**, and two submenus: **Timelines**, to inscribe the task — or the selection — to a timeline, and **Time/time tracking** for a milestone. The detail of these gestures and of their keys is in the help of the [planning grid](FBS-4.3.2.md); the zoom and the export of the Gantt in that of the [Gantt](FBS-4.3.3.md).

The grid is entered, and offers its gestures, only where the structure read lists “Edit the planning” available to you: a marked revision, a closed project or a background process running leave it read only. A computed cell is never entered: it says what its value depends on. An account that sees the project without being a contributor of it reads the planning without being able to modify it, by the grid or by an import: the service refuses each write, and accepts it as soon as the account is inscribed as a contributor.

The service keeps what you enter: each cell, each link, each creation, indentation, move or deletion is written, and the grid shows the rows the server renders — the tasks it redates, the links in conflict, the critical path and the floats included. Nothing is simulated; the lines, the amounts and the estimate, which the planning grid does not carry, belong to the screens of the estimate.

## Its columns and computed values

A column whose header bears Σ is computed by the server; a computed cell is greyed and marked Σ. The dates of a task in automatic mode, the duration and the progress of a summary task, the total float are computed. The column “Timelines” is hidden as long as you do not show it through **Columns**.

Σ marks a value computed by the server, in the header of a computed column and in its cells; a tooltip says so on hover. The bolt of the column “Scheduling mode” stands for the automatic mode (the pencil, the manual mode); a bolt after the label of a line says it came of the occurrence of a risk. Every icon has its tooltip.

## Keyboard gestures

- The grid is a single tab stop: the arrows move the active cell, `Home` and `End` along the row, `Ctrl+Home` and `Ctrl+End` to the first and the last row, `Page Up` and `Page Down` by a screen.
- `Enter` or `F2` enters a cell; a character typed starts the entry; `Esc` abandons it. Validated, the entry goes to the next cell: `Tab` along the row, `Enter` to the row below.
- The planning keeps the order of the plan: no column is sorted. On a header, `Shift` and the arrows widen or narrow the column.
- `Alt` and `-` folds the row, `Alt` and `+` unfolds it, `Alt` and `*` unfolds everything.
- On a Mac, `⌘` stands for `Ctrl`, `⌥` for `Alt` and `⇧` for `Shift`. The folding keys go less far there: `⌥` and `-`, `⌥` and `+` answer only in a browser that gives the layout of the keyboard, and `⌥` and `*` never; in Safari and Firefox, none answers, and the menu of a cell then folds and unfolds.
- `F1` opens this help.

## See also

- [The planning grid](FBS-4.3.2.md) and [the Gantt](FBS-4.3.3.md), the two parts of the screen;
- [the timelines](FBS-4.3.1.md), [the imports and exports](FBS-4.3.4.md), [the task tree](FBS-4.3.5.md);
- [the estimate](FBS-4.4.md), the same structure on the side of money;
- the notions: [the revisions](notions/revisions.md), [the critical path and the float](notions/chemin-critique.md), [the work breakdown](notions/lotissement.md), [the amendment](notions/avenant-et-differentiel.md).
