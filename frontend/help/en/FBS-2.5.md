# Portfolio risks

## What the screen shows

The risks of the projects of the perimeter and their coverage. Under the title, the perimeter retained and the date of calculation. From top to bottom:

- **Risk provisions**: the total of the provisions of the identified risks, then, over the period, the provisions of the risks occurred and those of the risks dismissed.
- **Risk coverage**: the reference reserve, against the remaining provisions and the cost of the risks occurred, and the coverage variance. In regard of the cost of the risks occurred, the **reestimated** of these risks — what the lines their occurrence merged cost today, a sum the server makes — is an information: it shows the drift of the occurred risks and does not enter the coverage variance. It bears only on the projects in progress and completed: a project in pricing has no reference.
- **Heaviest risks**: the identified risks, all projects together, ranked by provision amount, each with its project.
- **Risk matrix**: a cloud of bubbles, the probability on the horizontal axis and the severity, as a share of the base of the project, on the vertical axis, each bubble round, in the colour of its zone, its diameter measuring the severity of the risk in amount, relative to the heaviest of the chart (the heaviest is the largest, none goes under a clickable minimum), on a white ground; the zone also reads without colour, by its name written in its area and the stroke of its sides; only the identified risks appear in it, and under it, the count of the identified risks by cell. The axes are scales by levels, as on the screen of the risks of a project: the sixteen cells are the same size whatever the bounds, the ticks bear the bounds, the opportunities are in a band under the matrix, and bubbles that would cover each other are moved apart, led to their exact value by a thin line; the tooltip gives the exact values, and the legend, which the exported image bears too, tells the colour and the stroke of each zone, what the size of a bubble measures and the opportunity.

A project in pricing, when it is retained, brings its identified risks and their provisions as they are, without weighting.

## Its commands

**Portfolio perimeter**, above the view:

- **States retained**: the projects in progress, those in pricing, those completed; the last state retained is not released.
- **From** and **To**, the period of the occurrences and of the dismissals, and **Calculated on**, the date of calculation, then **Apply**. A period that ends before it starts is refused at its field, the view not read.

In the view:

- the name of a project, in the heaviest risks, opens it when you may consult it; a bubble of the matrix likewise opens the project of its risk;
- **Export as PNG** saves the matrix as an image, with the perimeter and the date of calculation; **Values of the chart** unfolds its values, as a table.

## Its columns and computed values

All the sums are calculated by the server and marked Σ. The provision of a risk is its severity weighted by its probability. A value the server cannot calculate says so, with its reason, and is never worth zero. A risk whose severity cannot be related to the base of the project is not plotted in the matrix, and the matrix says how many and why. The zone of a cell is read by its signal, never by the colour alone.

Σ marks a value computed by the server, in the header of a computed column and in its cells; a tooltip says so on hover.

## Keyboard gestures

- `Tab` goes through the filters, the tables, the links and the commands of the matrix; `Enter` on the name of a project opens it.
- `F1` opens this help.

## See also

- [The project portfolio](FBS-2.1.md), [the project control health](FBS-2.7.md), which signals the risks not reviewed;
- [the risk management of a project](FBS-4.6.md);
- the notion: [the provision and the reserve](notions/provision-et-reserve.md).
