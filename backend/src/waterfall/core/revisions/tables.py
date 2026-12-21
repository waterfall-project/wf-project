# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tables of the revisions, private to the module (§4.4.1, regimes "project" and "revised").

A revision of a project — at most one current (``draft``) per project, marked for good afterwards
(WF-REV-0020) — and the first table of the revised, its cost structures. A revised table is
partitioned by list on ``project_id``, one partition per project, created with it by the function
``create_project_partitions`` of the owner of the tables (migration ``0020``, WF-DAT-0050): its
key holds the key of the partition, and its row names its revision with its project, so that it
lives in the partition of its revision's project. The function reads the revised tables in the
catalogue since ``0026``: a table that an epic adds, partitioned by list on ``project_id``, has its
partitions created without replacing it, given its trigger ``<table>_refuse_truncate``.

What the database itself refuses of a marked revision — going back to ``draft``, any change but
its designation as reference, its counter and its audit — and of a row of a marked revision —
any write — is said by the triggers of the migration, owner included.
"""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from waterfall.core.projects.interface import ratio_bound
from waterfall.platform.database import (
    CODE_POINTS,
    DESCRIPTION_LENGTH,
    Base,
    UtcDateTime,
    at_most,
    bounded,
    counted,
)

# The statuses of a revision and the kinds of a structure (``RevisionStatus``, ``StructureKind``):
# the main one, an amendment (a differential), the own estimate of a risk (EP-08), and the base of a
# differential, which no operation serves (US-3050, migration ``0038``).
STATUSES = ("draft", "marked")
# The status of the current revision of a project: at most one a project (WF-REV-0010).
DRAFT = "draft"
STRUCTURE_KINDS = ("main", "amendment", "risk", "base")
# The bounds the contract puts on a name of version and on a label of structure, and on a year.
VERSION_NAME_LENGTH = 100
LABEL_LENGTH = 300
YEARS = (2000, 2100)
# The clause of the partitioning of every revised table.
BY_PROJECT = "LIST (project_id)"
# Who names a base (EP-45): a differential, the own estimate of a risk; no other kind.
BASE_OF_ITS_KIND = "base_id IS NULL OR kind IN ('amendment', 'risk')"
# A differential not merged always names its base (EP-45, migration ``0078``).
AMENDMENT_BASED = "kind <> 'amendment' OR is_merged OR base_id IS NOT NULL"
# The index of a base by the counter of the state it is (EP-45), and the counter no state bears.
BASE_BY_COUNTER = "uq_cost_structure_base_counter"
NEVER_BORNE = 0
# An own estimate pruned names what its differences are exact against: the marked revision or its
# base, one of the two and never both; a marked revision is named by an own estimate pruned alone
# (EP-30, EP-45).
PRUNED_OF_ITS_KIND = (
    "(pruned_revision_id IS NULL OR pruned)"
    " AND (NOT pruned OR (kind = 'risk' AND (pruned_revision_id IS NULL) <> (base_id IS NULL)))"
)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class Audited(Base):
    """The columns of audit and the counter of the writes of a row that changes (WF-DAT-0070).

    An author is an account, or the platform when null: the loader of the witness, the worker.
    Abstract: each table that has them declares them as its own.
    """

    __abstract__ = True

    # A resource is born at ``FIRST_VERSION`` (1): the database default of the column is 1 too
    # (migration 0069), and the code of the module writes it on insert all the same.
    lock_version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )


class Revision(Audited):
    """A revision of a project: current while ``draft``, immutable once ``marked``.

    Its name of version is entered at the marking, unique among the marked revisions of its
    project; the moment of the marking is there if and only if it is marked. At most one revision
    of a project is its reference (WF-REV-0040). ``lineage_id`` is the identifier of its lineage
    (WF-DAT-0030).
    """

    __tablename__ = "revision"
    __table_args__ = (
        CheckConstraint(_in("status", STATUSES), name="status_known"),
        *bounded("version_name", VERSION_NAME_LENGTH),
        CheckConstraint(
            "status <> 'marked' OR version_name IS NOT NULL", name="version_name_when_marked"
        ),
        CheckConstraint(
            "(marked_at IS NOT NULL) = (status = 'marked')", name="marked_at_when_marked"
        ),
        CheckConstraint(
            f"reference_year BETWEEN {YEARS[0]} AND {YEARS[1]}", name="reference_year_bound"
        ),
        # What a row of a revised table names: the revision with its project (its partition).
        UniqueConstraint("project_id", "id"),
        # The source is a revision of the same project, and never the revision itself.
        ForeignKeyConstraint(
            ["project_id", "source_revision_id"],
            ["revision.project_id", "revision.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("source_revision_id <> id", name="source_not_self"),
        # Only a marked revision is the reference (WF-REV-0040); the two ratios it keeps of its
        # project are bounded as the project bounds them (US-4570).
        CheckConstraint("NOT is_reference OR status = 'marked'", name="reference_when_marked"),
        ratio_bound("inflation_rate"),
        ratio_bound("win_probability"),
        at_most("description", DESCRIPTION_LENGTH),
        Index(
            "uq_revision_draft",
            "project_id",
            unique=True,
            postgresql_where=text("status = 'draft'"),
        ),
        Index(
            "uq_revision_version_name",
            "project_id",
            "version_name",
            unique=True,
            postgresql_where=text("status = 'marked'"),
        ),
        Index(
            "uq_revision_reference",
            "project_id",
            unique=True,
            postgresql_where=text("is_reference"),
        ),
        # The activity a revision keeps is named whole or not at all: its key, its code, its label.
        CheckConstraint(
            "(activity_id IS NULL) = (activity_code IS NULL)"
            " AND (activity_id IS NULL) = (activity_label IS NULL)",
            name="activity_whole",
        ),
        counted(),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("project.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(Text)
    # Null until the marking (``Revision.version_name`` of the contract).
    version_name: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))
    description: Mapped[str | None] = mapped_column(Text)
    marked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    reference_year: Mapped[int] = mapped_column(SmallInteger)
    is_reference: Mapped[bool] = mapped_column(Boolean)
    lineage_id: Mapped[UUID]
    # The marked revision this one is the copy of; null for the first revision of a project, kept
    # after the marking (``Revision.source_revision_id`` of the contract).
    source_revision_id: Mapped[UUID | None]
    # The rate of inflation and the probability of winning of the project, kept at the marking
    # (EP-07); null on a current revision, which follows its project, and on one marked before.
    inflation_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    win_probability: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    # The activity of the project kept at the marking, its code and its label of that day
    # (WF-REV-0030, EP-43); on a current revision, the activity whose rates it keeps from before a
    # change of the activity of its project, which its proposal names (#6028) — never its pricing.
    # Null without one; a key that refuses the deletion of the activity, which is never deleted.
    activity_id: Mapped[UUID | None] = mapped_column(ForeignKey("activity.id", ondelete="RESTRICT"))
    activity_code: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))
    activity_label: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))


class CostStructure(Audited):
    """A cost structure of a revision: its main one, its amendments, its risks' own (WF-REV-0100).

    The first revised table, partitioned by project. A revision has one main structure; the own
    estimate of a risk names its risk (``risk_id``, there for that kind alone), one at most by risk
    and by revision (EP-08, migration ``0035``). A differential and the own estimate of a risk name
    their base (``base_id``, of the same revision), which several may name (EP-45, migration
    ``0077``); a differential keeps the counter the main structure bore when its base was taken
    (``main_lock_version``, there for that kind, the own estimate of a risk and the base alone): it
    is up to date while the main structure bears it (US-3050, migration ``0038``), and a base bears
    the counter of the state of the main structure it is. An own estimate pruned says so
    (``pruned``) and names what its differences are exact against: the marked revision
    (``pruned_revision_id``, EP-30, migration ``0062``) or its base, never both; what it abandons
    is kept apart (``OwnEstimateAbandonment``).
    ``lineage_id`` is kept by the copy of the revision, its own identifier at the creation of the
    structure (WF-DAT-0030). The date its
    planning starts on and the instant its dates were computed (EP-06, #2170) are null for a row
    the migration ``0023`` did not fill, which the code reads as their derived values: the day of
    the creation of the origin of its lineage, the instant of its own creation.
    """

    __tablename__ = "cost_structure"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "revision_id"],
            ["revision.project_id", "revision.id"],
            ondelete="RESTRICT",
        ),
        # The risk of an own estimate, with its project; it refuses (EP-08).
        ForeignKeyConstraint(
            ["project_id", "risk_id"], ["risk.project_id", "risk.id"], ondelete="RESTRICT"
        ),
        CheckConstraint(_in("kind", STRUCTURE_KINDS), name="kind_known"),
        CheckConstraint("(risk_id IS NOT NULL) = (kind = 'risk')", name="risk_of_its_kind"),
        # The base of a branch, with its revision; it refuses (EP-45).
        ForeignKeyConstraint(
            ["project_id", "base_id", "revision_id"],
            ["cost_structure.project_id", "cost_structure.id", "cost_structure.revision_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(BASE_OF_ITS_KIND, name="base_of_its_kind"),
        CheckConstraint(AMENDMENT_BASED, name="amendment_names_its_base"),
        # A differential, the own estimate of a risk and a base keep it alike (US-3050, EP-30,
        # EP-45).
        CheckConstraint(
            "(main_lock_version IS NOT NULL) = (kind IN ('amendment', 'risk', 'base'))",
            name="main_counter_of_its_kind",
        ),
        # A differential copied out of date keeps 0, which the main structure never bears.
        CheckConstraint("main_lock_version >= 0", name="main_counter_not_negative"),
        # The marked revision an own estimate pruned is exact against, with its project (EP-30);
        # the revision first, which names the key apart from the one of the revision of the row.
        ForeignKeyConstraint(
            ["pruned_revision_id", "project_id"],
            ["revision.id", "revision.project_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(PRUNED_OF_ITS_KIND, name="pruned_of_its_kind"),
        # Only a differential or an own estimate goes out of date, and says since when (EP-42).
        CheckConstraint(
            "out_of_date_since IS NULL OR kind IN ('amendment', 'risk')",
            name="out_of_date_of_its_kind",
        ),
        *bounded("label", LABEL_LENGTH),
        # What a revised row of the planning names: the structure with its revision (EP-06).
        UniqueConstraint("project_id", "id", "revision_id"),
        # What the evaluation of a risk names: its own estimate, with its revision and its risk.
        UniqueConstraint("risk_id", "id", "revision_id", "project_id"),
        Index(None, "project_id", "revision_id"),
        Index(
            "uq_cost_structure_main",
            "project_id",
            "revision_id",
            unique=True,
            postgresql_where=text("kind = 'main'"),
        ),
        # One base by state of the main structure of a revision, which its branches share; a base
        # of no counter the main structure bears (0) is never shared (EP-45, migration ``0078``).
        Index(
            BASE_BY_COUNTER,
            "project_id",
            "revision_id",
            "main_lock_version",
            unique=True,
            postgresql_where=text(f"kind = 'base' AND main_lock_version <> {NEVER_BORNE}"),
        ),
        Index(
            "uq_cost_structure_risk",
            "project_id",
            "revision_id",
            "risk_id",
            unique=True,
            postgresql_where=text("kind = 'risk'"),
        ),
        counted(),
        {"postgresql_partition_by": BY_PROJECT},
    )

    project_id: Mapped[UUID] = mapped_column(primary_key=True)
    id: Mapped[UUID] = mapped_column(primary_key=True)
    revision_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text(collation=CODE_POINTS))
    is_merged: Mapped[bool] = mapped_column(Boolean)
    lineage_id: Mapped[UUID]
    planning_start_on: Mapped[date | None] = mapped_column(Date)
    scheduled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The risk whose own estimate the structure is; null for any other kind.
    risk_id: Mapped[UUID | None]
    # The base of a differential, or of an own estimate whole or pruned against it; null for any
    # other (EP-45).
    base_id: Mapped[UUID | None]
    # The counter the main structure bore when the base of the differential, or of the own estimate
    # of a risk, was taken or last carried over, 0 when it bore none in this revision (one taken up
    # out of date); for a base, the counter of the state of the main structure it is; null for the
    # main structure.
    main_lock_version: Mapped[int | None] = mapped_column(Integer)
    # Whether an own estimate is pruned: it holds what it designates alone (EP-30, EP-45).
    pruned: Mapped[bool] = mapped_column(Boolean, server_default=false())
    # The marked revision against whose main structure the differences of an own estimate pruned
    # are exact; null for an own estimate whole, or pruned against its base, and for any other kind
    # (EP-30).
    pruned_revision_id: Mapped[UUID | None]
    # The instant of the first write of the main structure of its revision that a differential, or
    # an own estimate, did not receive: written by that write (``structures._counted``), cleared by
    # its update (``rebased_structure``), taken up by the copy of its revision; null while it is up
    # to date, and for one out of date since before the column (US-4230, migration ``0068``).
    out_of_date_since: Mapped[datetime | None] = mapped_column(UtcDateTime)


class OwnEstimateAbandonment(Base):
    """What the own estimate of a risk, pruned, abandons of the main structure (EP-30).

    A node, by its lineage, or a link, by the lineages of its two tasks (WF-DAT-0030): what the
    pruning keeps of a removal, the nodes it removes being deleted with the rest. Revised, of the
    revision of its structure; written once, by the pruning, taken up by the copy of a revision,
    and deleted with its structure, by the abandonment of a revision or the deletion of its risk.
    """

    __tablename__ = "own_estimate_abandonment"
    __table_args__ = (
        # The own estimate, with its revision: a structure of the revision of the row.
        ForeignKeyConstraint(
            ["project_id", "structure_id", "revision_id"],
            ["cost_structure.project_id", "cost_structure.id", "cost_structure.revision_id"],
            ondelete="RESTRICT",
        ),
        # A node or a link, never both, a link by its two tasks.
        CheckConstraint(
            "(node_lineage_id IS NULL) = (predecessor_lineage_id IS NOT NULL) "
            "AND (predecessor_lineage_id IS NULL) = (successor_lineage_id IS NULL)",
            name="node_or_link",
        ),
        # A node or a link abandoned once by an own estimate; each led by its own column, which
        # names the constraint apart, the key of the partition held.
        UniqueConstraint("node_lineage_id", "structure_id", "project_id"),
        UniqueConstraint(
            "predecessor_lineage_id", "successor_lineage_id", "structure_id", "project_id"
        ),
        # The abandonments of a revision: its abandonment deletes them, its copy reads them.
        Index(None, "revision_id"),
        {"postgresql_partition_by": BY_PROJECT},
    )

    project_id: Mapped[UUID] = mapped_column(primary_key=True)
    id: Mapped[UUID] = mapped_column(primary_key=True)
    revision_id: Mapped[UUID]
    structure_id: Mapped[UUID]
    node_lineage_id: Mapped[UUID | None]
    predecessor_lineage_id: Mapped[UUID | None]
    successor_lineage_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )
