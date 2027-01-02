# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The table of the accounts, private to the module (§4.4.1, regime "platform").

An account is never deleted: its state says whether it may sign in, and an anonymised one keeps its
row, without its names, its address nor its avatar (WF-ADM-0060). Its address does not
identify it for the rest of the database, its identifier does: every row that refers to an
account holds the identifier, so changing the address changes nothing else (WF-DAT-0060). A
technical account, a program that acts by itself, is a row of this table like another: it designates
nobody, and has a label where a person has her names and her address (WF-ADM-0210). The clients of
the contract a person withdrew her agreement from are kept beside it, one row each (US-5280). The
table of the accounts sorts on the name, the first name and the address, in the order of the code
points: their collation is ``C``. The reports of the readings of the accounts, and their schedule,
one row (EP-13), are the module's too.
"""

from datetime import datetime, time
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from waterfall.platform.database import (
    CODE_POINTS,
    EVERY_LETTER,
    SHIPPED_ROW,
    Base,
    UtcDateTime,
    bounded,
)
from waterfall.platform.installation import AVATAR_MAX_BYTES
from waterfall.platform.tasks import BackgroundTask
from waterfall.platform.uploads import FileUpload

# The origin of an account that designates nobody, attached and never created (WF-ADM-0210).
TECHNICAL = "technical"
ORIGINS = ("local", "directory", "identity_provider", TECHNICAL)
STATES = ("active", "deactivated")
AVATAR_MEDIA_TYPES = ("image/png", "image/jpeg")
# The unique index of the addresses, whatever their case: what refuses an address taken.
ADDRESS_INDEX = "uq_user_account_email_lower"
# The unique constraint of the subjects of the identity provider, named by the convention.
SUBJECT_KEY = "uq_user_account_idp_subject"
# The unique index of the labels, whatever their case: what refuses a label taken.
LABEL_INDEX = "uq_user_account_label_lower"
LABEL_MAX_LENGTH = 100
# The longest identifier of a client of the contract (`ClientIdentifier`).
CLIENT_ID_MAX_LENGTH = 255
IDENTITY = ("last_name", "first_name", "email")
# The frequencies of the reading of the accounts (`IdentitySyncSchedule.frequency`), and the key of
# its single row.
FREQUENCIES = ("daily", "weekly")
SINGLE_ROW = 1


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class UserAccount(Base):
    """A person who may sign in to the platform, or a program that acts by itself."""

    __tablename__ = "user_account"
    __table_args__ = (
        CheckConstraint("char_length(last_name) BETWEEN 1 AND 100", name="last_name_length"),
        CheckConstraint("char_length(first_name) BETWEEN 1 AND 100", name="first_name_length"),
        CheckConstraint("char_length(email) >= 1", name="email_not_empty"),
        CheckConstraint("char_length(idp_subject) >= 1", name="idp_subject_not_empty"),
        CheckConstraint(_in("origin", ORIGINS), name="origin_known"),
        CheckConstraint(_in("state", STATES), name="state_known"),
        CheckConstraint(
            _in("avatar_media_type", AVATAR_MEDIA_TYPES), name="avatar_media_type_known"
        ),
        CheckConstraint(
            f"octet_length(avatar) BETWEEN 1 AND {AVATAR_MAX_BYTES}", name="avatar_size"
        ),
        CheckConstraint(
            "(avatar IS NULL) = (avatar_media_type IS NULL)", name="avatar_with_its_media_type"
        ),
        CheckConstraint("lock_version >= 0", name="lock_version_not_negative"),
        CheckConstraint("avatar_version >= 0", name="avatar_version_not_negative"),
        # The names and the address are null for an anonymised account and for a technical one, and
        # for them alone; an anonymised one stays deactivated, without its avatar (WF-ADM-0060).
        CheckConstraint(
            " AND ".join(
                f"(anonymized_at IS NULL AND origin <> '{TECHNICAL}') = ({name} IS NOT NULL)"
                for name in IDENTITY
            ),
            name="identity_unless_anonymized",
        ),
        CheckConstraint(
            "anonymized_at IS NULL OR (state = 'deactivated' AND avatar IS NULL)",
            name="anonymized_deactivated",
        ),
        # A label names a technical account, and it alone; it is never anonymised, designating
        # nobody, and has neither avatar nor node of the organisation (WF-ADM-0210).
        *bounded("label", LABEL_MAX_LENGTH),
        CheckConstraint(
            f"(origin = '{TECHNICAL}') = (label IS NOT NULL)", name="label_of_a_technical"
        ),
        CheckConstraint(
            f"origin <> '{TECHNICAL}' OR anonymized_at IS NULL", name="technical_not_anonymized"
        ),
        CheckConstraint(
            f"origin <> '{TECHNICAL}' OR avatar IS NULL", name="technical_without_avatar"
        ),
        CheckConstraint(
            f"origin <> '{TECHNICAL}' OR org_node_id IS NULL", name="technical_without_org_node"
        ),
        # One address per person, whatever its case (WF-ADM-0050), declared here and not
        # left to a rule of the services; lowered in every letter, which ``C`` does not.
        Index(
            ADDRESS_INDEX,
            func.lower(text(f'email COLLATE "{EVERY_LETTER}"')),
            unique=True,
        ),
        # One label per technical account, whatever its case, as an address (WF-ADM-0210).
        Index(
            LABEL_INDEX,
            func.lower(text(f'label COLLATE "{EVERY_LETTER}"')),
            unique=True,
            postgresql_where=text("label IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    # Null for an anonymised account and a technical one alone, as the address: its index admits
    # several null ones.
    last_name: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))
    first_name: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))
    email: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))
    # What names a technical account, null for any other (WF-ADM-0210).
    label: Mapped[str | None] = mapped_column(Text(collation=CODE_POINTS))
    # When the account was anonymised; null while it is not (WF-ADM-0060).
    anonymized_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    idp_subject: Mapped[str] = mapped_column(Text, unique=True)
    origin: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    display_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    # Read only when asked for: up to 8 MiB that reading an account does not need.
    avatar: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    avatar_media_type: Mapped[str | None] = mapped_column(Text)
    # Advanced by each write and withdrawal of the avatar — ``put_avatar``, ``withdraw_avatar`` and
    # the anonymisations, which withdraw it — and by nothing else: the validator the image is
    # served with, so that a replaced image is read again (US-4600, #4322).
    avatar_version: Mapped[int] = mapped_column(Integer, server_default="0")
    lock_version: Mapped[int] = mapped_column(Integer, server_default="1")
    # When its sessions were last closed — signed out or deactivated —, null until they first are:
    # a token of a sign-in before is refused (WF-SEC-0020, #668, #835). Not a change of the
    # account: neither its version nor its audit columns move.
    sessions_closed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # When the account first signed in, null until its first authenticated request: an
    # administrator is counted once signed in (WF-ADM-0120, US-3550). Null for good for a technical
    # account, which never signs in. Not a change of the account either: neither its version nor its
    # audit columns move.
    first_signed_in_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The node of the organisation the account is attached to, null without one (WF-DAT-0090):
    # a node of the resource settings, named by its table, whose key is the database's (0019).
    # A node names its authors, accounts: the key is added once both tables are, as 0019 does.
    org_node_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("org_node.id", ondelete="RESTRICT", use_alter=True), index=True
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )


class UserClientClosure(Base):
    """When an account last withdrew its agreement from a client of the contract (WF-SEC-0020).

    One row by account and by client, written again at each withdrawal, never deleted: a token the
    client was lent before that moment is refused. The client is named by the identifier the
    identity provider gives it, which Waterfall holds in no table.
    """

    __tablename__ = "user_client_closure"
    __table_args__ = (
        CheckConstraint(
            f"char_length(client_id) BETWEEN 1 AND {CLIENT_ID_MAX_LENGTH}", name="client_id_length"
        ),
    )

    user_account_id: Mapped[UUID] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT"), primary_key=True
    )
    client_id: Mapped[str] = mapped_column(Text, primary_key=True)
    closed_at: Mapped[datetime] = mapped_column(UtcDateTime)


class IdentitySyncReport(Base):
    """What a reading of the accounts of the provider did, by the task that read (WF-ADM-0070).

    The accounts it created, changed and deactivated, the local ones whose identity it gives the
    provider back (#919), what it left as it was with the code of why — an account of Waterfall by
    its identifier alone, a person of the provider as it holds her (#918, #920) —, and the addresses
    of the local accounts it removes from the provider (#811). What is given back or removed is, or
    is to be — it follows the commit of the reading; one that fails is logged, and the next reading
    tells it again.
    """

    __tablename__ = "identity_sync_report"
    __table_args__ = (
        CheckConstraint(
            "created >= 0 AND updated >= 0 AND deactivated >= 0", name="counts_not_negative"
        ),
        CheckConstraint("restored >= 0", name="restored_not_negative"),
        CheckConstraint("jsonb_typeof(skipped) = 'array'", name="skipped_array"),
        CheckConstraint("jsonb_typeof(removed) = 'array'", name="removed_array"),
    )

    # One report per task, however many attempts it took; purged with its task (EP-13, #921).
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey(BackgroundTask.id, ondelete="CASCADE"), primary_key=True
    )
    # The latest is read first.
    finished_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)
    created: Mapped[int] = mapped_column(Integer)
    updated: Mapped[int] = mapped_column(Integer)
    deactivated: Mapped[int] = mapped_column(Integer)
    # Added after the others (0015): a report kept before says none.
    restored: Mapped[int] = mapped_column(Integer, server_default="0")
    skipped: Mapped[list[dict[str, str | None]]] = mapped_column(JSONB)
    removed: Mapped[list[str]] = mapped_column(JSONB)


# The periodicity as the platform ships it: daily at 01:30 UTC, half an hour after the shipped
# backup (`IdentitySyncSchedule`), its counter at 1, as a created object's, and by the platform.
# Migration 0051 writes it.
SHIPPED_SCHEDULE: dict[str, object] = {
    "id": SINGLE_ROW,
    "is_enabled": True,
    "frequency": "daily",
    "at_time": time(1, 30),
    "weekday": None,
    "lock_version": 1,
    "created_at": func.now(),
    "updated_at": func.now(),
    "timing_changed_at": func.now(),
}


class IdentitySyncSchedule(Base):
    """When the platform reads the accounts of the identity provider (WF-ADM-0070, EP-13).

    One row, written by the migrations at its shipped values. A restoration keeps it, as it keeps
    the schedule of the backups: the periodicity of the reading of the accounts stays the one set
    before the restoration (WF-ADM-0160, specification 1.0.8, #6747).
    """

    __tablename__ = "identity_sync_schedule"
    __table_args__ = (
        CheckConstraint(f"id = {SINGLE_ROW}", name="single_row"),
        CheckConstraint(_in("frequency", FREQUENCIES), name="frequency_known"),
        CheckConstraint("date_part('second', at_time) = 0", name="at_time_in_minutes"),
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday_range"),
        CheckConstraint(
            "(frequency = 'weekly') = (weekday IS NOT NULL)", name="weekday_of_a_weekly"
        ),
        CheckConstraint("lock_version >= 0", name="lock_version_not_negative"),
        {"info": {SHIPPED_ROW: SHIPPED_SCHEDULE}},
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    is_enabled: Mapped[bool]
    frequency: Mapped[str] = mapped_column(Text)
    # In universal time, to the minute.
    at_time: Mapped[time] = mapped_column(Time)
    # The day of a weekly reading, 1 Monday to 7 Sunday (ISO 8601); null for a daily one.
    weekday: Mapped[int | None] = mapped_column(SmallInteger)
    lock_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="RESTRICT")
    )
    # When the timing (enabled, frequency, time, weekday) last changed: the base of what is owed.
    timing_changed_at: Mapped[datetime] = mapped_column(UtcDateTime)


# The requester of a background task, like the one who opened a deposit, is an account
# (WF-DAT-0090): the platform knows no table of the core, and the reference is declared with the
# accounts, in each process that has them.
Base.metadata.tables[BackgroundTask.__tablename__].append_constraint(
    ForeignKeyConstraint(["requested_by"], [UserAccount.id], ondelete="RESTRICT")
)
Base.metadata.tables[FileUpload.__tablename__].append_constraint(
    ForeignKeyConstraint(["uploaded_by"], [UserAccount.id], ondelete="RESTRICT")
)
