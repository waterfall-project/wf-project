-- SPDX-FileCopyrightText: 2026 waterfall-project
-- SPDX-License-Identifier: AGPL-3.0-only

-- The role of the exporter of PostgreSQL (US-4410): postgres_exporter reads the statistics of the
-- server as it — connections, transactions, locks, sizes of the databases — and nothing else. A
-- member of pg_monitor alone, it reads the views and the functions of the statistics and the
-- settings, and no table of a database: it is granted nothing on those of Waterfall or of Keycloak,
-- and owns nothing. What pg_monitor gives beyond what the exporter exports: pg_read_all_stats, the
-- text of the queries the other sessions are running (pg_stat_activity), values written in a query
-- included; and CONNECT, which PostgreSQL grants PUBLIC on every database, lets it sign in to
-- Waterfall's and Keycloak's, whose catalogs it reads, not their tables. Created when missing, at
-- each start of the Compose and after each installation and upgrade of the chart, so that a
-- platform installed before has it too; its password follows the environment, read by psql from
-- MONITOR_DATABASE_PASSWORD, never from a command line. Not by a migration: on a PostgreSQL the
-- operator provides, no exporter is deployed, and the platform makes no such role there.
\getenv monitor_password MONITOR_DATABASE_PASSWORD
SELECT 'CREATE ROLE waterfall_monitor LOGIN NOSUPERUSER NOBYPASSRLS'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'waterfall_monitor') \gexec
ALTER ROLE waterfall_monitor LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION
    PASSWORD :'monitor_password';
GRANT pg_monitor TO waterfall_monitor;
