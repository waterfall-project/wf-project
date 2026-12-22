# Milestone tracking

## What the screen shows

The **Time/time diagram**, at the bottom of the [project indicators](FBS-4.8.md), under the cumulative costs: how the planned dates of the milestones have slipped from one review to the next. Each marked revision is a point on the horizontal axis, at its date of marking; the date it planned for each milestone, a point on the vertical axis. No point is placed at the current day: the curve of a milestone does not change from one day to the next unless a review is marked.

- A milestone whose date does not move draws a horizontal line; a milestone that slips rises, and the slope of its curve is the speed of its slipping.
- Completed, its curve stops by a point at its date of completion, on the diagonal of the **Equal dates**, and no revision marked afterwards adds a point to it.
- When a marked revision plans a milestone that is still open at a date already past, the curve stops on the diagonal, at that date, by a **cross** bearing “Planned date overdue, milestone not crossed”: the planned date has passed and the milestone is not crossed. This mark differs from the completion point, the symbol of the curve, by its shape and its words, not by its colour alone. A revision marked afterwards that plans it again later resumes the curve, the mark staying where it is.
- A milestone that no marked revision plans yet, entered since the last review, appears in the table without a curve, with the mention “No review forecasts it yet”.
- The revisions marked before the state In progress give no point.

Only the milestones entered in the time/time tracking appear there: a milestone is entered in it from the [planning grid](FBS-4.3.2.md), by **Time/time tracking**, in the submenu **Timelines** of the menu of its cell. Without a milestone entered, the screen says “No milestone is tracked.”

The tracking bears on the whole project, whatever its state: a subproject has no milestones. When the banner filters a subproject, the section says so.

## Its commands

- **Export as PNG** saves the diagram as an image, with the project, the revision and the date of calculation.
- **Values of the chart** unfolds its points as a table.

## Its columns and computed values

All the dates are the server’s. The table of the values gives, for each point, the **Milestone**, the **Revision of** — its date of marking —, the **Forecast date** and the date the milestone was **Completed on**, or **Not completed**; the **Note** column says “Planned date overdue, milestone not crossed” on the row of an overdue milestone. The service says the kind of each point: the screen compares no date.

## Keyboard gestures

- `Tab` reaches **Export as PNG** and **Values of the chart**; the table, wider than the window, scrolls with the keyboard.
- `F1` opens this help.

## See also

- [The project indicators](FBS-4.8.md), [the schedule performance index](FBS-4.8.5.md);
- [the planning grid](FBS-4.3.2.md), where the milestones are entered in the tracking, and [the project control health](FBS-2.7.md), which signals a contractual milestone overdue;
- the notion: [the revisions](notions/revisions.md).
