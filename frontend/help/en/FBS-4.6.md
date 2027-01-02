# Risk management

## What the screen shows

The register of the risks of the project, as the revision read holds them: their probability, their severity, their provision, the cost at occurrence of a risk occurred, their state. A risk is an uncertain event that would affect the cost or the schedule; its consequences are costed in an estimate dedicated to it, and its provision — its severity weighted by its probability — is filed, as long as it is identified, on a task of the project. Occurred, it is no longer a risk but a fact: its risk estimate joins the project.

From top to bottom: the [provisions of the risks retained](FBS-4.6.2.md) and the risk coverage; the risk matrix, always drawn: the page scrolls to reach the bottom of the register; the [risk register](FBS-4.6.1.md). When a risk is chosen, its detail opens in a panel on the right, over the page: its description, its mitigation actions, its provision line with its category and its subproject, the history of its reviews.

The estimate of a risk is prepared on the project, in the grids of the planning and of the estimate: what the risk changes is shown there as added, modified or removed, as on an amendment, and the screen names the risk estimate it reads. A risk estimate to prepare is prepared when it opens, under “Preparing the risk…”; a risk estimate out of date on the project says so, and its update — which carries over what the project has received since — is made before an entry, a review or an occurrence, without asking when the report signals nothing, to confirm when the report says a value that you changed and the project changed too — each value is said by its two values, yours, which is kept, and the project’s, and the entry waiting is replayed after the confirmation if the report does not touch its line —, to correct when it is refused, each motive leading to the task in question in the grid. The report puts in order what the project has received, what the risk estimate keeps against it and what prevents the update; an empty packet is not shown. A negative severity is an **opportunity**: the register presents it with the mention “Opportunity” and a zero provision, the count of the matrix places it at the lowest level of severity, and the bubble chart in its band of the opportunities, under the matrix.

## Its commands

At the top of the screen:

- **Identify a risk** opens the form of declaration: label, description, mitigation actions, probability in percent, and, when there is a choice, the category of the provision, the subproject and the task that bears the provision — failing that, the first task of the first level; that task now only names where the provision weighs: its work package and its dates, the occurrence places nothing on it. The risk created, its risk estimate opens in the estimate grid. Unavailable without “a draft revision” — open the revision first, from [revision management](FBS-4.1.md) —, without “at least one task” in the project, without “an active category of provision for risks”, on a closed project or during a background process.

Above the register:

- **The risk matrix** is a cloud of bubbles — the probability on the horizontal axis, the severity as a share of the base of the project on the vertical axis, each bubble round, in the colour of its zone, its diameter measuring the severity of the risk in amount, relative to the heaviest of the chart, on a white ground; the zone also reads without colour, by its name written in its area and the stroke of its sides —, with under it the count of the identified risks by cell. Both its axes are **scales by levels**: each of the four levels of probability and of severity takes the same room, whatever its bounds, so the sixteen cells are the same size; within its cell, a bubble is placed between the two bounds of the cell, in proportion. The ticks bear the bounds of the levels; the last level of severity, with no upper bound, ends a little above the highest severity drawn. The tooltip and the count always give the exact values. The opportunities are in a band of their own, under the matrix. Two bubbles that would cover each other are moved apart, a thin line leading the one moved to its exact value. The legend, at the top of the chart and in the exported image, tells the colour and the stroke of each zone, what the size of a bubble measures, and where an opportunity is. A bubble clicked opens the detail of its risk.
- **Not reviewed since the last marking**, above the bar of the register, on the right, outside the “Filters” panel, when the project has a marked revision: it sets the end of the period of the last review to the day of the last marking, for the periodic review.
- **Search a label**, **Filters** and **Columns**, in the bar of the register. **Filters** opens and closes, under that bar, the panel of the filters of the [register](FBS-4.6.1.md), closed until you open it. **Filter by state** is there: **Every state**, **Identified**, **Occurred**, **Dismissed**; the provisions and the register follow the search and all the filters of the register; the matrix shows the identified risks alone, and neither the search nor the filters change it.

In the detail of a risk:

- **Previous risk** and **Next risk**, at the top of the panel, open the detail of the neighbouring risk in the register, all its pages included, as the search, the filters and the sort show it, without closing the panel. The first is unavailable on the first risk of the register, the second on the last, and both when the search and the filters do not keep the risk opened.
- **Modify** opens the form of the risk: label, description, mitigation actions and provision, without the probability, which only the review changes; the category, the subproject and the task of the provision change only as long as the risk is identified.
- **Review** confirms or changes the probability and the state — identified or dismissed. Before an out-of-date risk estimate, it first opens the step of the update, then the form, where the severity is recomputed; dismissing the risk asks none. The review is dated of the day; confirming it without changing anything produces one, which is added to the history.
- **Delete the risk**, once confirmed, with its risk estimate and its provision line. Unavailable for a risk a marked revision cites (“risk cited by no marked revision”): it is then dismissed by a review.
- **Declare occurred**, once confirmed: its risk estimate is merged into the project of the current revision, with a zero budgeted amount, and its provision line is removed; the risk keeps its cost at occurrence, its severity at that instant. The merge is handed to the background processing. The declaration is final: an occurred risk lists all its commands unavailable.
- **Close the detail of the risk**.

These entries are made only on the current revision, where it lists “Edit the risks” for you. None of them opens one: on a project without a current revision, the commands of a risk are unavailable, lacking “a draft revision”, and become available again once the revision is opened from [revision management](FBS-4.1.md).

## Its columns and computed values

The severity, the provision and the cost at occurrence are calculated by the server: the severity is the net gap the risk estimate makes to the project, provision lines excluded — the lines it adds, the gap of those it modifies, less those of the tasks it abandons, and what the slipping of the tasks downstream changes to their amount; the provision of an identified risk, its severity weighted by its probability, that of a risk occurred or dismissed, the provision it bore in the reference revision; the cost at occurrence, the severity of the risk when it was declared occurred. They are not entered: a computed cell names the rules its value depends on. The footer of the register bears the grand total of the provisions of the risks retained.

Σ marks a value computed by the server, in the header of a computed column and in its cells; a tooltip says so on hover. In the column “Matrix cell”, an icon tells the zone of the risk: a ticked circle for nominal, a triangle for watch, an octagon for alert; its tooltip names it.

## Keyboard gestures

- The register is a single tab stop: the arrows move the active cell, `Home` and `End` along the row, `Page Up` and `Page Down` by a screen.
- On the label of a risk, `Enter` opens its detail.
- On a header, `Enter` or `Space` sorts the register by the column, except the cell of the matrix; `Shift` and the arrows widen or narrow the column.
- On a Mac, `⌘` stands for `Ctrl`, `⌥` for `Alt` and `⇧` for `Shift`.
- `F1` opens this help.

## See also

- [The risk register](FBS-4.6.1.md) and [the provisions of the risks retained](FBS-4.6.2.md);
- [the estimate](FBS-4.4.md), where the estimate of a risk is costed, and [the remaining to commit](FBS-4.5.md), with the risk coverage;
- the notions: [the provision and the reserve](notions/provision-et-reserve.md), [the reference budget](notions/budget-de-reference.md), [the revisions](notions/revisions.md).
