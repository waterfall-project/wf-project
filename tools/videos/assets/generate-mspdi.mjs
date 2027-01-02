// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Writes assets/centrale-hydroelectrique.xml, the fictitious MS Project schedule video 2 imports (MSPDI):
// node assets/generate-mspdi.mjs
//
// Its days are of seven hours (8:00–12:00, 13:00–16:00), as the calendar of the installation: at eight hours a day,
// the report of the import shows a calendar gap. The file keeps its French name: the import shows it on screen.
import fs from "node:fs";
const START = new Date(Date.UTC(2027, 1, 1)); // Monday 1 February 2027
// [level, name, duration in days (0 = milestone, null = summary), predecessors [id, type FS|SS, lag in days], notes]
const T = [
  [1, "Études", null],
  [2, "Relevé de l’existant sur site", 10, [], "Relevé des armoires, des capteurs et des schémas du groupe 1."],
  [2, "Spécification fonctionnelle", 20, [[2]]],
  [2, "Architecture du contrôle-commande", 15, [[3, "SS", 5]]],
  [2, "Études électriques détaillées", 25, [[4]]],
  [2, "Revue de conception", 0, [[3], [5]]],
  [1, "Approvisionnements", null],
  [2, "Automates et entrées-sorties", 40, [[6]]],
  [2, "Armoires électriques", 30, [[6]]],
  [2, "Capteurs et instrumentation", 25, [[6]]],
  [2, "Postes de supervision", 15, [[6, "FS", 10]]],
  [2, "Matériel livré en atelier", 0, [[8], [9], [10], [11]]],
  [1, "Développement", null],
  [2, "Programmation des automates", 45, [[6]]],
  [2, "Synoptiques de supervision", 30, [[6]]],
  [2, "Interface avec le dispatching", 20, [[14, "SS", 10]]],
  [2, "Simulateur de procédé", 15, [[6]]],
  [2, "Tests d’intégration logicielle", 15, [[14], [15], [16], [17]]],
  [1, "Intégration en atelier", null],
  [2, "Câblage des armoires", 20, [[12]]],
  [2, "Intégration des automates et de la supervision", 10, [[20], [18]]],
  [2, "Essais en plateforme", 15, [[21]]],
  [2, "Réception en usine", 0, [[22]]],
  [1, "Installation sur site", null],
  [2, "Expédition et transport", 5, [[23, "FS", 2]]],
  [2, "Consignation du groupe 1", 2, [[25]]],
  [2, "Dépose de l’ancien contrôle-commande", 10, [[26]]],
  [2, "Pose et raccordement des armoires", 15, [[27]]],
  [2, "Vérifications hors tension", 5, [[28]]],
  [1, "Mise en service", null],
  [2, "Essais sous tension", 10, [[29]]],
  [2, "Essais en charge du groupe 1", 10, [[31]]],
  [2, "Formation des exploitants", 5, [[31, "SS", 0]]],
  [2, "Marche probatoire", 20, [[32], [33]]],
  [2, "Réception définitive", 0, [[34]]],
].map(([level, name, days, preds = [], notes], i) => ({ id: i + 1, level, name, days, preds, notes }));

const byId = new Map(T.map((t) => [t.id, t]));
const sched = (t) => {
  if (t.s !== undefined || t.days === null) return;
  let s = 0;
  for (const [id, type = "FS", lag = 0] of t.preds) { const p = byId.get(id); sched(p); s = Math.max(s, (type === "SS" ? p.s : p.f) + lag); }
  t.s = s; t.f = s + t.days;
};
T.forEach(sched);
T.forEach((t, i) => { if (t.days === null) { const kids = []; for (let j = i + 1; j < T.length && T[j].level > t.level; j++) kids.push(T[j]); t.s = Math.min(...kids.map((k) => k.s)); t.f = Math.max(...kids.map((k) => k.f)); t.summary = true; } });
const day = (n) => { const d = new Date(START); d.setUTCDate(d.getUTCDate() + Math.floor(n / 5) * 7 + (n % 5)); return d.toISOString().slice(0, 10); };
const startOf = (t) => (t.days === 0 && t.s > 0 ? `${day(t.s - 1)}T16:00:00` : `${day(t.s)}T08:00:00`);
const finishOf = (t) => (t.f === 0 ? `${day(0)}T08:00:00` : t.f === t.s && !t.summary ? startOf(t) : `${day(t.f - 1)}T16:00:00`);
const end = Math.max(...T.map((t) => t.f));
const x = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const weekday = (n) => `<WeekDay><DayType>${n}</DayType>` + (n === 1 || n === 7 ? "<DayWorking>0</DayWorking>" : "<DayWorking>1</DayWorking><WorkingTimes><WorkingTime><FromTime>08:00:00</FromTime><ToTime>12:00:00</ToTime></WorkingTime><WorkingTime><FromTime>13:00:00</FromTime><ToTime>16:00:00</ToTime></WorkingTime></WorkingTimes>") + "</WeekDay>";
const outline = []; const numbers = [];
for (const t of T) { numbers.length = t.level; numbers[t.level - 1] = (numbers[t.level - 1] ?? 0) + 1; outline.push(numbers.join(".")); }
const task = (t, i) => {
  const hours = (t.f - t.s) * 7, d = `PT${hours}H0M0S`;
  return `<Task><UID>${t.id}</UID><ID>${t.id}</ID><Name>${x(t.name)}</Name><Active>1</Active><Manual>0</Manual><Type>${t.summary ? 1 : 0}</Type><IsNull>0</IsNull><WBS>${outline[i]}</WBS><OutlineNumber>${outline[i]}</OutlineNumber><OutlineLevel>${t.level}</OutlineLevel><Priority>500</Priority><Start>${startOf(t)}</Start><Finish>${finishOf(t)}</Finish><Duration>${d}</Duration><ManualStart>${startOf(t)}</ManualStart><ManualFinish>${finishOf(t)}</ManualFinish><ManualDuration>${d}</ManualDuration><DurationFormat>${t.summary ? 21 : 7}</DurationFormat><Estimated>0</Estimated><Milestone>${t.days === 0 ? 1 : 0}</Milestone><Summary>${t.summary ? 1 : 0}</Summary><PercentComplete>0</PercentComplete><ConstraintType>0</ConstraintType><CalendarUID>-1</CalendarUID><IgnoreResourceCalendar>0</IgnoreResourceCalendar>${t.notes ? `<Notes>${x(t.notes)}</Notes>` : ""}` +
    t.preds.map(([id, type = "FS", lag = 0]) => `<PredecessorLink><PredecessorUID>${id}</PredecessorUID><Type>${type === "SS" ? 3 : 1}</Type><CrossProject>0</CrossProject><LinkLag>${lag * 4200}</LinkLag><LagFormat>7</LagFormat></PredecessorLink>`).join("") + "</Task>";
};
const root = `<Task><UID>0</UID><ID>0</ID><Name>Centrale hydroélectrique — contrôle-commande</Name><Active>1</Active><Manual>0</Manual><Type>1</Type><IsNull>0</IsNull><WBS>0</WBS><OutlineNumber>0</OutlineNumber><OutlineLevel>0</OutlineLevel><Priority>500</Priority><Start>${day(0)}T08:00:00</Start><Finish>${day(end - 1)}T16:00:00</Finish><Duration>PT${end * 7}H0M0S</Duration><DurationFormat>21</DurationFormat><Estimated>0</Estimated><Milestone>0</Milestone><Summary>1</Summary><PercentComplete>0</PercentComplete><ConstraintType>0</ConstraintType><CalendarUID>-1</CalendarUID><IgnoreResourceCalendar>0</IgnoreResourceCalendar></Task>`;
const xml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Project xmlns="http://schemas.microsoft.com/project"><SaveVersion>14</SaveVersion><Name>centrale-hydroelectrique.xml</Name><Title>Centrale hydroélectrique — contrôle-commande</Title><ScheduleFromStart>1</ScheduleFromStart><StartDate>${day(0)}T08:00:00</StartDate><FinishDate>${day(end - 1)}T16:00:00</FinishDate><CurrencyCode>EUR</CurrencyCode><CalendarUID>1</CalendarUID><DefaultStartTime>08:00:00</DefaultStartTime><DefaultFinishTime>16:00:00</DefaultFinishTime><MinutesPerDay>420</MinutesPerDay><MinutesPerWeek>2100</MinutesPerWeek><DaysPerMonth>20</DaysPerMonth><DurationFormat>7</DurationFormat><HonorConstraints>0</HonorConstraints><MultipleCriticalPaths>0</MultipleCriticalPaths><NewTasksEstimated>0</NewTasksEstimated><NewTasksAreManual>0</NewTasksAreManual>
<Calendars><Calendar><UID>1</UID><Name>Standard</Name><IsBaseCalendar>1</IsBaseCalendar><IsBaselineCalendar>0</IsBaselineCalendar><BaseCalendarUID>-1</BaseCalendarUID><WeekDays>${[1, 2, 3, 4, 5, 6, 7].map(weekday).join("")}</WeekDays></Calendar></Calendars>
<Tasks>${root}
${T.map(task).join("\n")}
</Tasks></Project>
`;
fs.writeFileSync(new URL("./centrale-hydroelectrique.xml", import.meta.url), xml);
console.log(T.length, "tasks, ending", day(end - 1));
