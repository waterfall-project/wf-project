# Provisions of the risks retained

## What the screen shows

The card at the top of the screen of [risk management](FBS-4.6.md): the total of the provisions of the risks the search and the filters of the register keep, by state — **Identified risks**, **Occurred risks**, **Dismissed risks** — and their **General total**, as the server renders them for the revision read. A risk occurred or dismissed no longer bears a provision line: its provision is the one it bore in the reference revision, zero if it was not identified there.

Beside it, the card **Risk coverage** sets the **Risk reserve** of the reference revision against the **Remaining provisions** of the identified risks and the **Cost of the occurred risks** — the total of their risk estimate at the moment of their occurrence, which no longer changes. Their difference is the **Coverage variance**: negative, the risks cost more than what had been reserved. Beside the cost of the occurred risks, on its row and marked “reestimated”, the **Reestimated cost of the occurred risks**, as an information: the sum of the current reestimated amounts of the lines that came of them, as the server renders it. It tells how far the occurred risks have drifted; the coverage variance does not count it.

## Its commands

The card has no command: the search and the filters of the [register](FBS-4.6.1.md) choose the risks it totals, all the pages of the register included. **Search a label** is in the bar of the register. The filters, the filter by state among them, are in the “Filters” panel, which the button **Filters** of that bar opens; that panel is closed until you open it. Above the bar, the shortcut **Not reviewed since the last marking**, when it is shown, filters the register too. The card **Risk coverage** follows neither the search nor the filters.

## Its columns and computed values

All the values are calculated by the server. A provision counts in the estimate and in the remaining to commit, never in the [reference budget](notions/budget-de-reference.md); the risk reserve moves only with the reference.

## Keyboard gestures

The cards are read in the order of the page, before the matrix and the register. The shortcut of the risks not reviewed, when it is shown, comes before the bar of the register. The filters, once the “Filters” panel is open, come after the commands of that bar and before its grid.

## See also

- [Risk management](FBS-4.6.md) and [the risk register](FBS-4.6.1.md);
- [the remaining to commit indicators](FBS-4.5.1.md), which bear the same coverage;
- the notions: [the provision and the reserve](notions/provision-et-reserve.md), [the reference budget](notions/budget-de-reference.md).
