# Hourly rates

## What the screen shows

The hourly rate grid of the [cost settings](FBS-3.1.md): a row per labour cost category, with its code, its label and its state, and a column per year, each cell the hourly rate of the category for that year, in the currency of the installation. A year without a rate is an empty cell. The categories of the other cost types bear no rate.

The footer of the grid says how many categories it keeps and the currency of the rates, never a sum. The grid is sorted, searched and paged by the server; the years are those of the whole grid, on each page.

A rate serves the costing of the labour lines of the projects. Its modification touches no marked revision: a revision in progress takes it up by **Apply the rate update**, on the screen of the [revisions](FBS-4.1.md).

Once the [Activities](FBS-3.1.1.md) block declares an active activity, a choice above the grid, **Activity**, offers **Default rate** and each active activity; without any activity it is not there. Read for an activity, each cell holds the rate the activity uses for the year: its **own rate**, in bold, or the **default rate taken over**, in italics, where it has none of its own. Search, filters, sort and pages are the same as for the default rate, and a column added stands for all of them. A deactivated activity is no longer offered, but an address that names it still reads it, for whoever may modify the cost settings: its choice stays there, marked “deactivated”, and its rates are corrected as those of an active activity are.

## Its commands

These commands are offered only to whoever may modify the cost settings:

- A cell is entered: the entry saves the rate of this category for this year, alone, and the service keeps it: the grid read anew shows it. A default rate is not emptied, and it is strictly positive; under an activity, emptying the cell of an own rate removes it, and the activity takes the default rate again. A category bears one rate per year: entering a rate where the year already has one, without having read it, is refused and nothing is written. As soon as a category bears a rate, its type and that of its nature can no longer be changed.
- **Add a year to the grid**, at the end of the bar of the grid: the **Year**, then **Add the column**. No column is created by itself: the column added is empty, the rates of the other years unchanged, and it enters the grid of the server only with its first rate entered. A year the grid already has, or outside 2000 to 2100, is refused.
- **Remove the column**, before the **Year** in the bar, for a year added none of whose rates is entered yet.

Above the grid, for all:

- the **State** filter of its bar — **Active** (by default), **Deactivated**, **Every state** —, on the categories, offered to whoever may modify the cost settings; the deactivated categories are reactivated in the list of the [categories](FBS-3.1.1.md);
- **Bounds of “Hourly rate grid”**: the **Year of the rate**, the last one by default, and the bounds of the **Hourly rate** of that year. An upper bound under the lower bound is refused at its field, and the grid is not read;
- the search field keeps the categories whose code or label contains the text entered;
- **Columns**, **Rows per page**, **Previous** and **Next**.

## Its columns and computed values

Nothing is computed: each rate is the one the server holds, and the rate it answers to an entry takes the place of the cell. Each column is sorted, that of a year by its rate; a category without a rate for the year keeps the order of the code.

## Keyboard gestures

- The grid is a single tab stop: the arrows move the active cell, `Home` and `End` along the row, `Ctrl+Home` and `Ctrl+End` to the first and the last row.
- `Enter` or `F2` enters a rate, a character typed starts the entry, `Esc` abandons it; `Tab` validates and goes to the next cell, `Enter` to the row below.
- On a header, `Enter` or `Space` sorts the grid; `Shift` and the arrows widen or narrow the column.
- On a Mac, `⌘` stands for `Ctrl`, `⌥` for `Alt` and `⇧` for `Shift`.

## See also

- [The cost settings](FBS-3.1.md) and [the cost types and categories](FBS-3.1.1.md);
- [the resource roles](FBS-3.2.2.md), whose category gives the rate of their hours;
- [revision management](FBS-4.1.md), where a revision in progress applies the rate update.
