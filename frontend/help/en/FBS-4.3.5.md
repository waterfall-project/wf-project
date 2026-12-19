# Task tree

## What the screen shows

A leaf of the [planning](FBS-4.3.md), reached from the header of the planning, in the same reading context: the division of the business rather than its calendar, without a time axis nor task links. It is the view one puts in a review file or shows to the client, where the Gantt serves to work.

Under a root node that stands for the project, the summary tasks of the main structure, each named by its number and its label: the first level side by side, each following level in a column under its parent, a layout designed for the A4 page in portrait. The first level stays on a single row that never wraps: past the width of the window the frame scrolls horizontally, and the task that takes the focus is brought into view. Elbow strokes join each task to its parent, and the root is centred over the first level. Neither the milestones nor the leaf tasks appear there: they come under the work to do, not the division. A planning without a summary task comes down to the node of the project, and the screen says so.

The tasks are read as the planning grid reads them, restricted to the subproject filtered. The tree is read only: nothing is entered there, but its tasks can be coloured, for you alone.

## Its commands

- **Level shown**: a link per level the structure counts, **Level 1**, **Level 2**… Beyond the level chosen, the subordinate tasks are not represented: it is what sets the bulk. A planning of several hundred tasks is not shown; its first three levels, yes.
- **Colour**: opens the picker of the [timelines](FBS-4.3.1.md) — the palette, a free colour, the hexadecimal field, **Default colour** — and colours all the tasks selected in one gesture, the project included. Without a selection, the command is unavailable and says so. The colour is kept in your preferences, by project and by task: it is found again from one session to the next and in the next revision, does not change the view of another user, and appears in the image you export. The label of a coloured task is written light or dark, whichever reads on its colour. A task tree keeps the colour of two hundred tasks at most.
- **Export as PNG**: the image is drawn in the background, at the level shown, and downloaded from the follow-up of the tasks; it is not kept. The command follows what the revision lists and, unavailable, says the condition it lacks. The image bears the label of the project, that of the revision and the date of the calculation. It has the size its content demands, without pagination nor reduction: beyond one hundred million pixels the export fails, the follow-up says so, and a shallower level is all it takes. The [imports and exports](FBS-4.3.4.md) offer it too, at the level you give there.

## Its columns and computed values

No computed value: the numbers and the labels are those of the planning, as the server gives them, and the levels offered are those it says the structure counts.

## Keyboard gestures

- The tree is a single tab stop: `↑` and `↓` go through the tasks in their order, `←` leads to the parent, `→` to the first child, `Home` and `End` to the first and the last.
- `Space` adds the task the keyboard is on to the selection, or takes it out; `Shift` and `↑` or `↓` extend the selection to the next task. With the mouse, a click selects a task, `Ctrl` and a click adds or removes one, `Shift` and a click extends the selection. The selection shows by the check before the label.
- Nothing is folded: the level chosen decides what is shown. No key changes a task.
- `Tab` reaches the links of the levels.
- `F1` opens this help.

## See also

- [The planning](FBS-4.3.md) and [the planning grid](FBS-4.3.2.md), where the summary tasks are created;
- [the timelines](FBS-4.3.1.md), the other view meant to be shown;
- [the imports and exports](FBS-4.3.4.md), where the image can be asked too.
