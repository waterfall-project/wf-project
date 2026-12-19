# Revision management

## What the screen shows

The revisions of the project: each one is a complete snapshot — its cost structures and the values of the reference data they use. A revision is first a draft, then frozen when it is marked; one of the marked revisions is the reference, which sets the budget, the risk reserve and the planned value. This cycle is that of the [periodic review](notions/revisions.md): open a current revision, update the project — the planning and the remaining to commit —, then the risks — their own estimate, updated on the project, and their review —, and mark last: the marking reads the risks as the project has left them.

Opening a project does not go through this screen: the page of the project leads to its revision in progress, else to its reference, else to its last marked revision; it leads here only if your session may not read that revision. When the import that has just created the project led here, its **report** is shown above the history, as on the page of the project. You also come here through the **Revisions** function, to read another one.

From top to bottom:

- the **Report** of the import the address names, when there is one;
- **Amendments and own estimates of risks**, when the project has a revision in progress and an amendment or an identified risk: a line per amendment and per own estimate of a risk, with its label, its nature, a link to its grid and its state, **up to date** or **out of date** — and, out of date, the date since when it is so, when the service knows it; what that state prevents (making an amendment contractual, or the marking when the update of an own estimate keeps a value or is refused); and its command **Update the amendment** or, for an own estimate, **Update the own estimate**, available or naming the condition it lacks, absent when you have no right to it. An own estimate that a marking reduced to what it designates is said so, with its recomposition command;
- the **Revision history**, card of the screen: for each one, its version, its state, its date of marking, its **Reference year**, the revision it is the copy of (**Copy of**), its **Inflation rate**, its **Win probability**, its **Activity** — a column present when the reference data declares an activity or a marked revision keeps one —, its description, its amendments, the link that opens it, and the mark of the reference.

The comparison of two revisions is no longer read here: it is read in the grids of the planning, of the estimate and of the remaining to commit, from the **Compare to the revision read** command of the history. The cost structures of the revision read are chosen in the banner of the grids, not on this screen.

## Its commands

At the top of the screen, the commands of the revision read, each available or naming the condition it lacks; **Open a current revision**, the one filled command, is at the right of the title of the history card:

- **Open a current revision** creates the draft revision, a copy of the last marked revision. Unavailable when the project already has one (“no draft revision”) or when it is closed.
- **Mark the revision** asks for a version name, required, and, if you wish, a description: the editor opens on a template of five paragraphs (purpose of the version, planning, costing, risks and amendments, open points), which you fill in or rewrite; a template left as it is is not saved, the description stays optional. A description kept when the revision was opened replaces the template. When a revision is already marked, the form says that the description tells what has changed since its version and offers **Compare with version X**, which opens in another tab, in the first grid you may consult among the planning, the estimate and the remaining to commit (no link if none is readable); the marking, handed to the background processing, freezes the revision and keeps its indicators; it first updates, without asking, the own estimates of the risks that are out of date and whose update signals nothing, and, if it fails for an own estimate whose update keeps a value or is refused, the screen names the risks and leads to their reports: the order is the project, the risks, then the marking. Unavailable on a revision already marked (“draft revision”) or during a background process.
- **Prepare an amendment** creates, under the label given, a differential of the main structure, which opens in the planning grid; nothing is merged before its contractualisation, from the planning grid of its differential: it alone offers to make it contractual and to abandon it — and, with the panel of the amendments above, to update it —, the estimate only saying that it is out of date.
- **Abandon the current revision**, once confirmed: the project goes back to its last marked revision, and the lines of the current revision are deleted. The abandonment is irreversible.
- **Declare a risk** leads, when it is available, to the screen of the [risks](FBS-4.6.md) of the revision, where “Identify a risk” is offered; unavailable, it says what it lacks.

In the sections:

- **Open**, in the history, opens the revision: the screens of the project then read it.
- **Edit the description**, beside the description of the current revision, in the history, offered to whoever manages the revisions as long as the project is not terminal: it opens the editor on the description kept, and **Save the description** writes it before the marking, which will propose it.
- **Designate as reference**, a command of each marked revision of the history, once confirmed: it sets the reference budget and the planned value; the project that bears its project code passes to the state In progress. Unavailable on a revision that bears no task or no estimate line, and when the reference is no longer corrected — the project has received an actual cost, or a revision has been marked since the last designation.
- **Compare to the revision read**, a command of each marked revision of the history, but the revision read: a menu of the grids of the planning, of the estimate and of the remaining to commit that you may read, which leads to the grid chosen, that revision as the base of the comparison.
- **Apply the rate update**, a command of the current revision at the right of the title: it opens the proposal, category by category, in a window; for the categories retained, once confirmed, the rates of the current revision are replaced by the rates proposed, and its amounts costed again. A proposal, never imposed; offered where the revision is entered in the estimate.

## Its columns and computed values

The history is read as the server renders it, in its order, the most recent revision at the top.

- **Course**, at the head of the table, draws the life of the amendments: a point per revision on the trunk — the reference ringed, the current revision hollow —, and a lane per amendment, from the revision where it was born, where it leaves the trunk in a curve, to that of its merge, where it joins it again, or of its abandonment, where it stops on a cross. Four lanes at most; beyond, “+n” says, on the row of a revision, the number of its amendments not drawn.
- **Amendments** says the same in words, for each revision: each amendment by its label, created, carried, merged or abandoned, with the revision of its creation and that of its merge or of its abandonment. An abandoned amendment appears up to the last marked revision that carried it, then is said abandoned in the revision that deleted it; abandoned in the revision where it was born, before any marking, it appears nowhere.

## Keyboard gestures

- `Tab` goes through the commands and the links of the history; an unavailable command stays reachable, and its condition is read in its description.
- `F1` opens this help.

## See also

- [The planning](FBS-4.3.md), [the estimate](FBS-4.4.md), [the remaining to commit](FBS-4.5.md);
- the notions: [the revisions](notions/revisions.md), [the reference budget](notions/budget-de-reference.md), [the planned value](notions/valeur-planifiee.md), [the amendment and the differential](notions/avenant-et-differentiel.md).
