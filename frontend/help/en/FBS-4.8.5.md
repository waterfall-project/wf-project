# Schedule performance index (SPI)

## What the screen shows

The card of the schedule index, among the [project indicators](FBS-4.8.md), with its date of calculation:

- **Schedule index**: the [earned value](notions/valeur-acquise.md) over the [planned value](notions/valeur-planifiee.md) at the same date, with its zone — nominal, watch or alert — according to the thresholds of the reference data. Below 1, less work has been done than the reference planned at that date. Not computable as long as the planned value is zero, in particular before the start of the first task of the reference that bears a budgeted line.
- **Schedule variance**: the earned value minus the planned value, negative when late, positive when ahead; then the **Earned value** and the **Planned value**.
- **Evolution of the schedule index**: a single curve, that of the project or of the subproject the banner filters, month by month — a point at the end of each month and the last at the date of calculation —, each point in the colour of its zone; the **Watch threshold** and the **Alert threshold** are drawn across. The revisions marked from the state In progress on are numbered vertical marks in it, at their date of marking.

The planned value is read on the dates of the reference revision, the earned value on the actual dates of completion: the index measures a delay without any date of the current revision coming in.

## Its commands

**Values of the chart** unfolds the evolution as a table. The help button of the chart, in the header of the card, says what is read there and how it is calculated. **Export as PNG** saves the curve as an image, with the project, the revision and the date of calculation, and the subproject when the banner filters one; each mark bears the same number on its line on the screen and in the image; the screen gives its name and date in the table **Marked revisions**, the image in the numbered list written whole under the chart, growing in height by as much.

## Its columns and computed values

All the values are calculated by the server, the zone included: the server ranks it at the reading according to the current thresholds of the [indicator settings](FBS-3.4.md), so that the zone of a kept index may change with the thresholds, never its value. At each month-end, the index is the cumulated earned value over the cumulated planned value at that date, as the [earned value curves](FBS-4.8.8.md) bear them; the last point, at the date of calculation, is the index of the card. The table of the values gives, for each point, the **Date**, the **Index** and the **Zone**; a month whose index is not computable leaves a gap in the curve, and its row says why. A second table, **Marked revisions**, gives for each mark its **No.**, the **Revision**, the **Date** of its marking, and the index that marking kept, with its zone.

The curve follows the revision and the date of the indicators: for a marked revision, it is the one its marking kept. The marks, for their part, are always read at the current day, on the current revision or, on a project that has none, on its last marked revision; when it is not the revision of the indicators and a mark is drawn, the screen says so at the top.

## Keyboard gestures

- `Tab` reaches **Values of the chart**; the table, wider than the window, scrolls with the keyboard.
- `F1` opens this help.

## See also

- [The project indicators](FBS-4.8.md), [the cost performance index](FBS-4.8.4.md), [the milestone tracking](FBS-4.8.6.md);
- [the indicator settings](FBS-3.4.md), where the thresholds are set;
- the notions: [the indices](notions/indices.md), [the planned value](notions/valeur-planifiee.md), [the earned value](notions/valeur-acquise.md).
