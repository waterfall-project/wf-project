// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the screens of a project say of it, as the API reads it (WF-PRJ-0080): on its page, its
 * code, its state by its badge — its word, its icon and its colour —, the date its order was
 * received and its description; on its settings, what its form modifies (EP-02/L44a): its label,
 * its code, its client, the date its order was received, its description, its activity — only when
 * the reference data holds one or the project carries one (WF-REF-0200) —, its inflation rate and
 * its probability of winning, formatted from the exact decimal of the contract. A value the project
 * does not have yet is said to be missing, never invented. An icon before each fact, which a screen
 * reader leaves out.
 */
import {
  Building2,
  CalendarCheck,
  FileText,
  FolderOpen,
  Hash,
  Layers,
  type LucideIcon,
  Percent,
  Target,
  Workflow,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { ReactNode } from "react";

import type { Project } from "@/components/context/reading";
import { formatPercent, formatPlanningDate } from "@/i18n/format";

import { ProjectStateBadge } from "./project-state-badge";

/** A fact of a project: its name, and what the project has of it. */
function Fact({
  icon: Icon,
  term,
  children,
}: {
  readonly icon: LucideIcon;
  readonly term: string;
  readonly children: ReactNode;
}) {
  return (
    <>
      <dt className="flex items-center gap-1.5 text-muted-foreground">
        <Icon aria-hidden="true" className="size-4 shrink-0" />
        {term}
      </dt>
      <dd>{children}</dd>
    </>
  );
}

/** A list of the facts of a project. */
function Facts({ label, children }: { readonly label: string; readonly children: ReactNode }) {
  return (
    <dl aria-label={label} className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
      {children}
    </dl>
  );
}

/**
 * The date the order of a project was received, and its description, or that it has none. On the
 * header of a project, a fact the service does not serve — absent, as for a session that does not
 * read the settings of the project (`project_settings.read`, US-3520) — is not said at all, neither
 * missing nor invented; on the settings, which that session never opens, an absent fact is said
 * missing, as the others.
 */
function OrderAndDescription({
  project,
  omitAbsent,
}: {
  readonly project: Project;
  readonly omitAbsent: boolean;
}) {
  const t = useTranslations("projectFacts");
  const locale = useLocale();
  return (
    <>
      {omitAbsent && project.order_received_on === undefined ? null : (
        <Fact icon={CalendarCheck} term={t("orderReceivedOn")}>
          {project.order_received_on == null
            ? t("missing")
            : formatPlanningDate(project.order_received_on, locale)}
        </Fact>
      )}
      {omitAbsent && project.description === undefined ? null : (
        <Fact icon={FileText} term={t("description")}>
          {project.description ?? t("missing")}
        </Fact>
      )}
    </>
  );
}

/**
 * The code, the state, the order and the description of a project — the identity alone, for a
 * project served without its settings.
 */
export function ProjectFacts({ project }: { readonly project: Project }) {
  const t = useTranslations("projectFacts");
  return (
    <Facts label={t("label")}>
      <Fact icon={Hash} term={t("code")}>
        {project.code ?? t("missing")}
      </Fact>
      <Fact icon={Workflow} term={t("state")}>
        <ProjectStateBadge state={project.state} />
      </Fact>
      <OrderAndDescription project={project} omitAbsent />
    </Facts>
  );
}

/**
 * The settings of a project its form modifies: its identity, its order, and the values of its own —
 * its inflation, its chance of winning.
 */
export function SettingsFacts({
  project,
  hasActivities,
}: {
  readonly project: Project;
  /**
   * Whether the reference data holds an active activity. The fact is said while it does, or while
   * the project carries one — a deactivated one included, which it keeps (WF-REF-0200); an
   * installation that declares none sees no activity anywhere.
   */
  readonly hasActivities: boolean;
}) {
  const t = useTranslations("projectFacts");
  const locale = useLocale();
  return (
    <Facts label={t("settings")}>
      <Fact icon={FolderOpen} term={t("projectLabel")}>
        {project.label}
      </Fact>
      <Fact icon={Hash} term={t("code")}>
        {project.code ?? t("missing")}
      </Fact>
      <Fact icon={Building2} term={t("client")}>
        {project.client ?? t("missing")}
      </Fact>
      <OrderAndDescription project={project} omitAbsent={false} />
      {project.activity === undefined && !hasActivities ? null : (
        <Fact icon={Layers} term={t("activity")}>
          {project.activity === undefined
            ? t("missing")
            : t(project.activity.is_active ? "activityValue" : "activityInactiveValue", {
                code: project.activity.code,
                label: project.activity.label,
              })}
        </Fact>
      )}
      <Fact icon={Percent} term={t("inflationRate")}>
        {project.inflation_rate === undefined
          ? t("missing")
          : formatPercent(project.inflation_rate, locale)}
      </Fact>
      <Fact icon={Target} term={t("winProbability")}>
        {project.win_probability === undefined
          ? t("missing")
          : formatPercent(project.win_probability, locale)}
      </Fact>
    </Facts>
  );
}
