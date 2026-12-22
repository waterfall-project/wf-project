# Resource roles

## What the screen shows

The second table of the [resource settings](FBS-3.2.md): the resource roles, each a position or a function of the company, which the labour estimate lines use. Each with its label, its code, unique, its organisation node, its labour cost category, whose hourly rate costs its hours, its calendar, which gives its working days to the tasks that use it, and its capacity: the headcount, entered, and the hours available per month, which the server calculates from it. The capacity does not vary over time, and only the hours are compared to the workload.

The three attachments are required and designate, when they are made, active objects; the table names them as the server resolves them, active or not. The node of a role no longer changes after its creation: a role that changes department is deactivated, and created again under the new node. The category and the calendar are changed to active objects, the capacity is never negative and carries no date.

The service keeps what is written. Active roles are read without any particular permission; the deactivated ones, and every write, require the permission to modify the resource settings. Deactivating a node also deactivates its descendants and every role attached to it or to one of them; reactivating a node makes only that node active, and each role is reactivated in turn.

## Its commands

These commands are offered only to whoever may modify the resource settings:

- **New role**, a filled button at the right of the title of the roles card, opens the form: code, unique, label, node, labour category, calendar and headcount, all required; the hours per month are not entered, they are calculated.
- **Modify**, on a row, opens the same form, without the node, which the form names, and with the hours per month recorded, read only.
- **Deactivate** and **Reactivate**, in the column **State**, without confirmation. The reactivation of a role whose node is deactivated is unavailable (“organisation node active”): the command stays shown and says the condition it lacks.

A code already borne, among the active or the deactivated roles, is refused at its field, which names the role that bears it; a category outside labour or a deactivated attachment is refused likewise; a value outside its bounds, with the bound crossed.

Above the table, for all:

- **Role code**; **Organisation node**, which keeps the roles of the node and of its descendants; **Cost category**; **Calendar** — each with its choice “Every …” —; the **State** filter of its bar — **Active** (by default), **Deactivated**, **Every state** —, offered to whoever may modify the resource settings;
- **Bounds of “Resource roles”**: the hours per month and the headcount between two bounds. An upper bound under the lower bound is refused at its field, and the table is not read;
- the search field keeps the roles whose code or label contains the text entered;
- **Columns**, **Rows per page**, **Previous** and **Next**.

## Its columns and computed values

The hours per month are computed by the server: the headcount × the weekly hours of the calendar × 52 ÷ 12, rounded to the hundredth, and computed again on each save. The rest is as the server holds it. The footer says how many roles the table keeps.

## Keyboard gestures

- The table is a single tab stop: the arrows move the active cell, `Home` and `End` along the row, `Ctrl+Home` and `Ctrl+End` to the first and the last row.
- `Enter` on **Modify**, **Deactivate** or **Reactivate** presses the command; a form closed gives the focus back to the cell it was opened from.
- On a header, `Enter` or `Space` sorts the table; `Shift` and the arrows widen or narrow the column.
- On a Mac, `⌘` stands for `Ctrl`, `⌥` for `Alt` and `⇧` for `Shift`.

## See also

- [The organisation tree](FBS-3.2.1.md), [the calendars](FBS-3.2.3.md), [the hourly rates](FBS-3.1.2.md);
- [the aggregated workload](FBS-2.2.md), which compares the load of each role to its capacity;
- [the estimate](FBS-4.4.md), each labour line of which bears a role.
