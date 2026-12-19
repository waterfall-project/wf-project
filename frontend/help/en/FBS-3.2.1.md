# Organisation tree

## What the screen shows

The first table of the [resource settings](FBS-3.2.md): the organisation nodes — a service, a department —, in a tree without a limit of depth, each with its label, indented under its parent, its code, unique, and its level, 1 for a root. The tree is read whole, in its order, never by pages, and is not sorted.

The resource roles are attached to the nodes, and the aggregated workload is filtered by node, its descendants included. Deactivating a node deactivates its descendants and the roles attached to them.

An account is attached to an active node in [user management](FBS-1.1.md), and the attachment gives no right: it places the person, and adds nothing to her permissions.

A search or a filter keeps nodes, and the tree shows them with their ancestors.

## Its commands

These commands are offered only to whoever may modify the resource settings:

- **New node**, a filled button at the right of the title of the tree card, opens the form: code, unique, label, and **Parent** — **None — root** for a root. A node takes its place only under an active node.
- **Modify**, on a row, opens the same form on the node. Moved under another parent, it takes its descendants and its roles with it; never under itself nor under one of its descendants. Its deactivated parent is kept.
- A node is also moved without a form: dragged then dropped on a row, it goes under that node, dropped above or below it, before or after it; the right-click menu of its row offers **Move under…**, **Place before…** and **Place after…**, which ask the node of arrival in a dialog, and **Move to the root**. Placed before or after a node, it takes its parent.
- **Deactivate** and **Reactivate**, in the column **State**, without confirmation. The reactivation of a node whose parent is deactivated is unavailable (“parent node active”): the command stays shown and says the condition it lacks.

Above the tree, for all:

- **Code of the node** keeps the nodes whose code contains the text entered; **Level** keeps a level; **Bounds of “Organisation tree”**, a minimum and maximum level;
- the **State** filter of its bar — **Active** (by default), **Deactivated**, **Every state** —, offered to whoever may modify the resource settings;
- the search field keeps the nodes whose code or label contains the text entered;
- **Columns**; **Tree** folds everything, unfolds everything, or folds down to a level; the button of a label folds or unfolds its row.

## Its columns and computed values

Nothing is computed. The footer says how many nodes the tree shows, ancestors of the nodes kept included.

## Keyboard gestures

- The tree is a single tab stop: the arrows move the active cell, `Home` and `End` along the row, `Ctrl+Home` and `Ctrl+End` to the first and the last row.
- `Alt` and `-` folds the row, `Alt` and `+` unfolds it, `Alt` and `*` unfolds everything.
- `Alt+Shift+M` moves the node under another, `Alt+Shift+B` places it before a node, `Alt+Shift+A` after, `Alt+Shift+R` at the root.
- `Enter` on **Modify**, **Deactivate** or **Reactivate** presses the command.
- On a Mac, `⌘` stands for `Ctrl`, `⌥` for `Alt` and `⇧` for `Shift`. The folding keys go less far there: `⌥` and `-`, `⌥` and `+` answer only in a browser that gives the layout of the keyboard, and `⌥` and `*` never; **Tree** then folds and unfolds.

## See also

- [The resource settings](FBS-3.2.md) and [the resource roles](FBS-3.2.2.md);
- [user management](FBS-1.1.md), where each account is attached to a node;
- [the aggregated workload](FBS-2.2.md), filtered by organisation node.
