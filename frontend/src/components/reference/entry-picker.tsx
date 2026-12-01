// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a line of the estimate or of the remaining to commit is made of, picked from the reference
 * data (US-3650): its nature first, then a role or a category found by a few letters typed. The
 * dialog « Insérer une ligne » and the cells Rôle and Catégorie (US-3660) share it.
 *
 * The natures are the active cost types but the provision, which the risks alone create
 * (WF-RIS-0010): up to six, buttons, all of them seen; beyond, a short list the keyboard runs
 * through, both by code. A nature of labour offers the roles whose category is of that nature,
 * grouped under their node in the order of the tree, each saying its node, with a filter of node
 * that takes its sub-nodes by default; another nature, its active categories. What the revision
 * already employs comes first, under its own heading: the roles or the categories of the nature
 * that the lines the grid has read carry, whatever the filter of node — the search alone narrows
 * them —, sorted ahead of the rest, no calculation of the business (WF-ARC-0020). The lists are
 * those the screen reads for its cells: nothing is read here. What is proposed — the nature, the
 * node — is the caller's rule.
 *
 * The picker is not controlled: it takes the nature and the node proposed as it is shown, then
 * holds them; a caller that starts it over — another line, another cell — changes its `key`. When
 * the nature proposed is not offered, it falls back on the first offered and tells it by `onNature`
 * as it is shown; the node proposed is kept as it is.
 *
 * As the editor of a cell (US-3660): `natureFixed` to the line's nature, `compact` to hide the
 * visible labels — the fields keep their names —, `autoFocus` to put the focus in the search, and
 * `onCancel`, which Escape calls once wherever the focus is in the picker — the search, the filter
 * of node, the box of the sub-nodes. A cell keeps the height of its row: the filter of node is in a
 * popover beside the search, behind a button, not in the cell. In the popover, Escape closes it
 * alone, Enter stays in it, and Tab from its last field, or Shift+Tab from its first, closes it,
 * the focus back on its button. Enter in the search picks the active option (`onPick`, `via`
 * "enter"); Enter in a search that found nothing is held; elsewhere, Enter goes on to the cell,
 * which validates the value it holds.
 */
"use client";

import { useTranslations } from "next-intl";
import { type KeyboardEvent, type Ref, useEffect, useId, useRef, useState } from "react";

import type { components } from "@/api/generated/schema";
import { type LineEntry, makesLines } from "@/components/grid/structure-rules";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Combobox,
  type ComboboxGroup,
  type ComboboxOption,
  type ComboboxVia,
} from "@/components/ui/combobox";
import { Label } from "@/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { NativeSelect } from "@/components/ui/native-select";
import { cn } from "@/components/ui/utils";

import { treeLabel } from "./org-tree";

type CostType = components["schemas"]["CostType"];
type CostCategory = components["schemas"]["CostCategory"];
type ResourceRole = components["schemas"]["ResourceRole"];
type OrgNode = components["schemas"]["OrgNode"];

/** How many natures are buttons, all of them seen; beyond, a list. */
const NATURE_BUTTONS = 6;

/** An option of the picker: a role or a category, and the node a role says. */
interface EntryOption extends ComboboxOption {
  readonly node?: string;
}

/** What the picker is given. */
export interface EntryPickerProps {
  /** The cost types of the reference data; the active ones but the provision are the natures. */
  readonly costTypes: readonly CostType[];
  readonly categories: readonly CostCategory[];
  readonly roles: readonly ResourceRole[];
  /** The tree of the organisation, in its order (`listOrgNodes`). */
  readonly nodes: readonly OrgNode[];
  /** The roles and the categories the lines of the revision carry, which come first. */
  readonly employed: readonly string[];
  /** The nature proposed, a cost type; the first offered when none is, or it is not offered. */
  readonly nature?: string | undefined;
  /** Whether the nature is the line's and is not chosen: a cell offers what its line may take. */
  readonly natureFixed?: boolean | undefined;
  /** The node the roles are filtered on at first; none, every node. */
  readonly node?: string | undefined;
  readonly value: LineEntry | undefined;
  /** A role or a category picked — or none, when the nature chosen leaves out the one picked. */
  readonly onPick: (entry: LineEntry | undefined, via?: ComboboxVia) => void;
  readonly onNature?: ((costType: string) => void) | undefined;
  readonly onNode?: ((node: string | undefined) => void) | undefined;
  /** Hand Escape to the caller, once, wherever the focus is in the picker. */
  readonly onCancel?: (() => void) | undefined;
  readonly defaultOpen?: boolean | undefined;
  readonly defaultQuery?: string | undefined;
  readonly searchRef?: Ref<HTMLInputElement> | undefined;
  /** Whether the search takes the focus as the picker is shown. */
  readonly autoFocus?: boolean | undefined;
  /** Whether the visible labels are hidden, the fields keeping their names: a cell. */
  readonly compact?: boolean | undefined;
}

/** By code: the order the natures are offered in. */
function byCode(left: CostType, right: CostType): number {
  return left.code < right.code ? -1 : left.code > right.code ? 1 : 0;
}

/** The natures a line is made of: the active cost types but the provision, by code. */
export function offeredNatures(costTypes: readonly CostType[]): readonly CostType[] {
  return costTypes.filter((type) => type.is_active && makesLines(type.kind)).toSorted(byCode);
}

/**
 * The nodes a filter keeps: the node chosen, and its sub-nodes when they are asked — those that
 * follow it in the order of the tree, deeper than it, up to the first that is not.
 */
export function filteredNodes(
  nodes: readonly OrgNode[],
  chosen: string,
  subnodes: boolean,
): ReadonlySet<string> {
  const at = nodes.findIndex((node) => node.org_node_id === chosen);
  const kept = new Set([chosen]);
  const root = nodes[at];
  if (root === undefined || !subnodes) {
    return kept;
  }
  for (const node of nodes.slice(at + 1)) {
    if (node.level <= root.level) {
      break;
    }
    kept.add(node.org_node_id);
  }
  return kept;
}

/** The roles of a nature of labour: active, their category of that nature. */
function natureRoles(
  roles: readonly ResourceRole[],
  categories: readonly CostCategory[],
  nature: string,
): readonly ResourceRole[] {
  const ofNature = new Set(
    categories
      .filter((category) => category.cost_type_id === nature)
      .map((category) => category.cost_category_id),
  );
  return roles.filter((role) => role.is_active && ofNature.has(role.cost_category_id));
}

/** The groups of the roles: under their node, in the order of the tree, then the nodes it lacks. */
function roleGroups(
  roles: readonly ResourceRole[],
  nodes: readonly OrgNode[],
  option: (role: ResourceRole) => EntryOption,
  nodeName: (node: OrgNode) => string,
): ComboboxGroup<EntryOption>[] {
  const placed = new Map(nodes.map((node, at) => [node.org_node_id, at]));
  const groups = new Map<string, { at: number; label: string; options: EntryOption[] }>();
  for (const role of roles) {
    const key = role.org_node_id;
    const known = placed.get(key);
    const node = known === undefined ? undefined : nodes[known];
    const group = groups.get(key) ?? {
      at: known ?? nodes.length + groups.size,
      label: node === undefined ? role.org_node_label : nodeName(node),
      options: [],
    };
    group.options.push(option(role));
    groups.set(key, group);
  }
  return [...groups.entries()]
    .toSorted(([, left], [, right]) => left.at - right.at)
    .map(([key, group]) => ({ key, label: group.label, options: group.options }));
}

/**
 * The groups split: what the revision employs of all the nature offers, ahead, then each group the
 * filter of node leaves without it.
 */
function employedFirst(
  all: readonly ComboboxGroup<EntryOption>[],
  groups: readonly ComboboxGroup<EntryOption>[],
  employed: ReadonlySet<string>,
  heading: string,
): readonly ComboboxGroup<EntryOption>[] {
  const ahead = all.flatMap((group) =>
    group.options.filter((option) => employed.has(option.value)),
  );
  const rest = groups
    .map((group) => ({
      ...group,
      options: group.options.filter((option) => !employed.has(option.value)),
    }))
    .filter((group) => group.options.length > 0);
  return ahead.length === 0 ? rest : [{ key: "employed", label: heading, options: ahead }, ...rest];
}

/** The nature chosen first: buttons up to six, a list beyond. */
function NatureChoice({
  natures,
  nature,
  onChoose,
  labelClass,
}: {
  readonly natures: readonly CostType[];
  readonly nature: string | undefined;
  readonly onChoose: (costType: string) => void;
  readonly labelClass: string | undefined;
}) {
  const t = useTranslations("entryPicker");
  const reference = useTranslations("reference");
  const id = useId();
  if (natures.length > NATURE_BUTTONS) {
    return (
      <div className="grid gap-1">
        <Label htmlFor={id} className={labelClass}>
          {t("nature")}
        </Label>
        <NativeSelect
          id={id}
          value={nature ?? ""}
          onChange={(event) => {
            onChoose(event.target.value);
          }}
        >
          {natures.map((type) => (
            <option key={type.cost_type_id} value={type.cost_type_id}>
              {reference("codedChoice", { code: type.code, label: type.label })}
            </option>
          ))}
        </NativeSelect>
      </div>
    );
  }
  return (
    <div className="grid gap-1">
      <span id={id} className={cn("text-sm font-medium", labelClass)}>
        {t("nature")}
      </span>
      <div role="group" aria-labelledby={id} className="flex flex-wrap gap-2">
        {natures.map((type) => (
          <Button
            key={type.cost_type_id}
            type="button"
            size="sm"
            variant={type.cost_type_id === nature ? "default" : "outline"}
            aria-pressed={type.cost_type_id === nature}
            onClick={() => {
              onChoose(type.cost_type_id);
            }}
          >
            {type.label}
          </Button>
        ))}
      </div>
    </div>
  );
}

/** The filter of the roles by node: the tree, and whether its sub-nodes are kept. */
function NodeFilter({
  nodes,
  node,
  subnodes,
  onNode,
  onSubnodes,
  labelClass,
}: {
  readonly nodes: readonly OrgNode[];
  readonly node: string | undefined;
  readonly subnodes: boolean;
  readonly onNode: (node: string | undefined) => void;
  readonly onSubnodes: (subnodes: boolean) => void;
  readonly labelClass: string | undefined;
}) {
  const t = useTranslations("entryPicker");
  const reference = useTranslations("reference");
  const id = useId();
  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="grid min-w-0 flex-1 gap-1">
        <Label htmlFor={`${id}-node`} className={labelClass}>
          {t("node")}
        </Label>
        <NativeSelect
          id={`${id}-node`}
          value={node ?? ""}
          onChange={(event) => {
            onNode(event.target.value === "" ? undefined : event.target.value);
          }}
        >
          <option value="">{t("everyNode")}</option>
          {nodes
            .filter((each) => each.is_active || each.org_node_id === node)
            .map((each) => (
              <option key={each.org_node_id} value={each.org_node_id}>
                {treeLabel(
                  each.level,
                  reference("orgNodes.choice", { code: each.code, label: each.label }),
                )}
              </option>
            ))}
        </NativeSelect>
      </div>
      <div className="flex h-8 items-center gap-2">
        <Checkbox
          id={`${id}-subnodes`}
          checked={subnodes}
          onCheckedChange={(checked) => {
            onSubnodes(checked === true);
          }}
        />
        <Label htmlFor={`${id}-subnodes`}>{t("subnodes")}</Label>
      </div>
    </div>
  );
}

/** The filter of node of a cell: a button the height of the row, the filter itself in a popover. */
function NodeFilterPopover(props: Parameters<typeof NodeFilter>[0]) {
  const t = useTranslations("entryPicker");
  const [open, setOpen] = useState(false);
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-6 shrink-0 rounded-sm px-1 text-xs"
          aria-label={t("node")}
        >
          {t("nodeShort")}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="start"
        className="w-80"
        // The popover is in a portal, but its keys travel the tree of React to the cell: Escape
        // closes it alone, the entry is not abandoned with it; Enter stays in it, the cell is not
        // validated under it; Tab from its last field, or Shift+Tab from its first, closes it, the
        // focus back on its button in the cell — not at the end of the document, where the blur
        // would validate the cell.
        onKeyDown={(event) => {
          if (event.key === "Escape" || event.key === "Enter") {
            event.stopPropagation();
          } else if (event.key === "Tab") {
            const fields = event.currentTarget.querySelectorAll("select, button, input");
            const edge = event.shiftKey ? fields[0] : fields[fields.length - 1];
            if (event.target === edge) {
              event.preventDefault();
              event.stopPropagation();
              setOpen(false);
            }
          }
        }}
      >
        <NodeFilter {...props} labelClass={undefined} />
      </PopoverContent>
    </Popover>
  );
}

/** A role in the list: its code and label, and the node it belongs to. */
function RoleOption({ option }: { readonly option: EntryOption }) {
  return (
    <span className="flex min-w-0 flex-1 items-baseline justify-between gap-2">
      <span className="truncate">{option.label}</span>
      <span className="shrink-0 text-xs text-muted-foreground">{option.node}</span>
    </span>
  );
}

/** The active categories of a nature. */
function natureCategories(
  categories: readonly CostCategory[],
  nature: string | undefined,
): readonly CostCategory[] {
  return categories.filter((each) => each.is_active && each.cost_type_id === nature);
}

/** Whether a nature offers what was picked: a role of its own, or one of its categories. */
function offers(
  entry: LineEntry,
  nature: string,
  roles: readonly ResourceRole[],
  categories: readonly CostCategory[],
): boolean {
  return entry.kind === "role"
    ? natureRoles(roles, categories, nature).some((role) => role.resource_role_id === entry.id)
    : natureCategories(categories, nature).some((each) => each.cost_category_id === entry.id);
}

/** The nature chosen at first: the one proposed, if offered or fixed; else the first offered. */
function firstNature(
  natures: readonly CostType[],
  proposed: string | undefined,
  fixed: boolean,
): string | undefined {
  return fixed || natures.some((type) => type.cost_type_id === proposed)
    ? proposed
    : natures[0]?.cost_type_id;
}

/** How the picker names what it lists, from the catalogues. */
interface Names {
  readonly coded: (entry: { readonly code: string; readonly label: string }) => string;
  readonly node: (node: OrgNode) => string;
  readonly categories: string;
}

/** What a nature offers, in groups: the roles under their node, or the categories. */
function offeredGroups(
  props: Pick<EntryPickerProps, "roles" | "categories" | "nodes">,
  nature: string | undefined,
  labour: boolean,
  kept: ReadonlySet<string> | undefined,
  names: Names,
): ComboboxGroup<EntryOption>[] {
  if (!labour) {
    const options = natureCategories(props.categories, nature).map((each) => ({
      value: each.cost_category_id,
      label: names.coded(each),
    }));
    return [{ key: "categories", label: names.categories, options }];
  }
  const roles = natureRoles(props.roles, props.categories, nature ?? "").filter(
    (role) => kept === undefined || kept.has(role.org_node_id),
  );
  const option = (role: ResourceRole): EntryOption => ({
    value: role.resource_role_id,
    label: names.coded(role),
    keywords: [role.org_node_label],
    node: role.org_node_label,
  });
  return roleGroups(roles, props.nodes, option, names.node);
}

/**
 * How the picker is laid out: its visible labels, hidden in a cell, and the space between fields.
 */
function layoutOf(compact: boolean | undefined): {
  readonly labelClass: string | undefined;
  readonly layout: string;
  readonly searchBox: string;
  readonly searchField: string | undefined;
} {
  return compact === true
    ? {
        labelClass: "sr-only",
        layout: "flex items-center gap-1",
        searchBox: "min-w-0 flex-1",
        // A row of the grid is shorter than a field of a form.
        searchField: "h-6 rounded-sm px-1 text-xs",
      }
    : {
        labelClass: undefined,
        layout: "grid gap-3",
        searchBox: "grid gap-1",
        searchField: undefined,
      };
}

/** The filter of node, in the picker, or in a popover when it is a cell's. */
function NodeFilterBox({
  compact,
  ...props
}: Parameters<typeof NodeFilter>[0] & { readonly compact: boolean }) {
  return compact ? <NodeFilterPopover {...props} /> : <NodeFilter {...props} />;
}

/** Render the picker of what a line is made of. */
export function EntryPicker(props: EntryPickerProps) {
  const { costTypes, categories, roles, nodes, value, onPick } = props;
  const t = useTranslations("entryPicker");
  const reference = useTranslations("reference");
  const id = useId();
  const fixed = props.natureFixed ?? false;
  const natures = offeredNatures(costTypes);
  const [nature, setNature] = useState(firstNature(natures, props.nature, fixed));
  const [node, setNode] = useState(props.node);
  const [subnodes, setSubnodes] = useState(true);
  const { onNature, onCancel } = props;
  // The nature fallen back on, told once, as the picker is shown: the caller proposes the next.
  const told = useRef(false);
  const proposed = props.nature;
  useEffect(() => {
    if (!told.current) {
      told.current = true;
      if (nature !== undefined && nature !== proposed) {
        onNature?.(nature);
      }
    }
  }, [nature, proposed, onNature]);
  const { labelClass, layout, searchBox, searchField } = layoutOf(props.compact);
  const labour = costTypes.find((type) => type.cost_type_id === nature)?.kind === "labor";
  const names: Names = {
    coded: (entry) => reference("codedChoice", { code: entry.code, label: entry.label }),
    node: (each) => reference("orgNodes.choice", { code: each.code, label: each.label }),
    categories: t("categories"),
  };
  const kept = node === undefined ? undefined : filteredNodes(nodes, node, subnodes);
  const groups = employedFirst(
    offeredGroups(props, nature, labour, undefined, names),
    offeredGroups(props, nature, labour, kept, names),
    new Set(props.employed),
    t("employed"),
  );
  const picked =
    value?.kind === "role"
      ? roles.find((role) => role.resource_role_id === value.id)
      : categories.find((each) => each.cost_category_id === value?.id);
  const choose = (costType: string) => {
    setNature(costType);
    onNature?.(costType);
    if (value !== undefined && !offers(value, costType, roles, categories)) {
      onPick(undefined);
    }
  };
  const searched = labour ? "role" : "category";
  // Escape anywhere in the picker abandons it; the search hands it itself, and stops it there.
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape" && onCancel !== undefined && !event.defaultPrevented) {
      event.preventDefault();
      event.stopPropagation();
      onCancel();
    }
  };
  return (
    <div className={layout} onKeyDown={onKeyDown}>
      {fixed ? null : (
        <NatureChoice natures={natures} nature={nature} onChoose={choose} labelClass={labelClass} />
      )}
      {labour ? (
        <NodeFilterBox
          compact={props.compact === true}
          nodes={nodes}
          node={node}
          subnodes={subnodes}
          onNode={(chosen) => {
            setNode(chosen);
            props.onNode?.(chosen);
          }}
          onSubnodes={setSubnodes}
          labelClass={labelClass}
        />
      ) : null}
      <div className={searchBox}>
        <Label htmlFor={`${id}-search`} className={labelClass}>
          {t(searched)}
        </Label>
        <Combobox
          id={`${id}-search`}
          label={t(searched)}
          placeholder={t(labour ? "roleSearch" : "categorySearch")}
          groups={groups}
          value={value?.id}
          valueText={picked === undefined ? undefined : names.coded(picked)}
          renderOption={labour ? (option) => <RoleOption option={option} /> : undefined}
          onPick={(chosen, via) => {
            onPick({ kind: searched, id: chosen }, via);
          }}
          onCancel={onCancel}
          defaultOpen={props.defaultOpen}
          defaultQuery={props.defaultQuery}
          inputRef={props.searchRef}
          autoFocus={props.autoFocus}
          inputClassName={searchField}
        />
      </div>
    </div>
  );
}
