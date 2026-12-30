// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The task tree of a revision (FBS-4.3.5, WF-PLA-0110, US-0220), a leaf of the planning with a
 * screen of its own, whose head leads here in the same context: the banner of its reading context
 * (WF-IHM-0020), the depth to show, chosen by links that write the address (`depth`), and the tree
 * of the summaries of the main structure under the root of the project, read and never entered
 * (`TaskTree`). The tasks are read as the grid of the planning reads them — the tasks alone,
 * restricted to the filtered sub-project (`grid-screen.ts`) —, the server selecting the summaries
 * down to the depth asked (`summaries_only`, `max_level`, #463) and the screen applying no
 * criterion to its answer (#496); of each the fields the tree reads. The levels to choose are those
 * the structure has, as the server says them (`meta.summary_depth`, #494). The image of the tree
 * is asked from the head, at the level shown (`TaskTreeExport`, WF-PLA-0120). The colours the
 * account keeps for the tree of the project are read with the session (`task_trees`, US-4630), by
 * the lineage of each task, which the tree reads too.
 */
import type { Metadata } from "next";
import { useTranslations } from "next-intl";

import { ContextBanner } from "@/components/context/context-banner";
import { LEAF_DENSITY, LEAF_ICONS } from "@/components/shell/function-display";
import { exportOffers } from "@/components/exchanges/offers";
import { PageHeader, Screen } from "@/components/shell/page-header";
import {
  depthHref,
  depthShown,
  readDepth,
  hangTree,
  type TreeNode,
} from "@/components/tree/summaries";
import { TaskTree } from "@/components/tree/task-tree";
import { TaskTreeExport, type TaskTreeExportProps } from "@/components/tree/task-tree-export";
import { AppLink } from "@/components/ui/app-link";
import { buttonVariants } from "@/components/ui/button";
import { type PageSearchParams, searchQuery } from "@/navigation/context";
import { readAtOf, requestSession } from "@/session/request";

import { screenMetadata } from "../../../../../title";
import { gridAddress, readGridScreen } from "../grid-screen";
import type { RevisionParams } from "../page";
import { GridCard } from "@/components/shell/grid-card";

/** Title the tab with the leaf, and with the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<RevisionParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.taskTree", projectId);
}

/**
 * What the tree reads of a node, beyond what every reading of the structure reads: its parent, and
 * its lineage, which keys its colour.
 */
const TREE_FIELDS = { node: ["parent_id", "lineage_id"], task: [], line: [] } as const;

/** The depths the tree may show, each a link to it, the one shown marked as the current one. */
function Depths({
  levels,
  depth,
  href,
}: {
  readonly levels: number;
  readonly depth: number;
  readonly href: (depth: number) => string;
}) {
  const t = useTranslations("taskTree");
  if (levels === 0) {
    return null;
  }
  return (
    <nav aria-label={t("depths")} className="flex flex-wrap items-center gap-1 text-sm">
      {Array.from({ length: levels }, (_, at) => at + 1).map((level) => (
        <AppLink
          key={level}
          href={href(level)}
          aria-current={level === depth ? "true" : undefined}
          className={buttonVariants({
            variant: level === depth ? "default" : "outline",
            size: "sm",
          })}
        >
          {t("depth", { level })}
        </AppLink>
      ))}
    </nav>
  );
}

/** The head of the screen, and the tree under the depths it may show. */
function TaskTreeScreen({
  project,
  colors,
  readAt,
  nodes,
  levels,
  depth,
  href,
  exporting,
}: {
  readonly project: string;
  /** The colours the account keeps for the tree of the project. */
  readonly colors: Readonly<Record<string, string>> | undefined;
  /** When they were read. */
  readonly readAt: number | undefined;
  readonly nodes: readonly TreeNode[];
  readonly levels: number;
  readonly depth: number;
  readonly href: (depth: number) => string;
  readonly exporting: TaskTreeExportProps;
}) {
  const t = useTranslations();
  return (
    <Screen density={LEAF_DENSITY["FBS-4.3.5"]} fill>
      <PageHeader
        title={t("functions.taskTree")}
        icon={LEAF_ICONS["FBS-4.3.5"]}
        subtitle={t("taskTree.summary")}
        actions={<TaskTreeExport {...exporting} />}
      />
      <GridCard fill>
        {/* The depth shown chooses what the tree shows: above it, never among the commands of
            the header, which links to other views alone (US-4320). */}
        <Depths levels={levels} depth={depth} href={href} />
        <TaskTree
          name={t("taskTree.name")}
          project={project}
          projectId={exporting.projectId}
          nodes={nodes}
          colors={colors}
          readAt={readAt}
        />
      </GridCard>
      {levels === 0 ? (
        <p className="text-sm text-muted-foreground">{t("taskTree.noSummary")}</p>
      ) : null}
    </Screen>
  );
}

/** Render the task tree of the main structure of a revision. */
export default async function TaskTreePage({
  params,
  searchParams,
}: {
  params: Promise<RevisionParams>;
  searchParams: Promise<PageSearchParams>;
}) {
  const [revision, search] = await Promise.all([params, searchParams]);
  const at = gridAddress(revision, search, "task-tree");
  const asked = readDepth(at.address);
  const [screen, session] = await Promise.all([
    readGridScreen(at, {
      key: "task_tree",
      sortable: [],
      kinds: ["task"],
      narrowed: { summaries_only: true, max_level: asked },
      fields: TREE_FIELDS,
    }),
    requestSession(),
  ]);
  const levels = screen.summaryDepth;
  const depth = depthShown(levels, asked);
  const query = searchQuery(search);
  return (
    <>
      <ContextBanner reading={screen.reading} />
      <TaskTreeScreen
        project={screen.reading.project.label}
        colors={session?.display_preferences?.task_trees?.[revision.projectId]?.colors}
        readAt={readAtOf(session)}
        nodes={hangTree(screen.nodes.items)}
        levels={levels}
        depth={depth}
        href={(level) => depthHref(at.pathname, query, level)}
        exporting={{
          projectId: revision.projectId,
          revisionId: revision.revisionId,
          depth,
          offer: exportOffers(screen.reading.revision).task_tree_image,
        }}
      />
    </>
  );
}
