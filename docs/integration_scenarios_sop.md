# Continuous Integration Scenarios SOP - client_engine

## 1. Document Control

| Field | Value |
|---|---|
| SOP title | client_engine Live Integration SOP (PostgreSQL Dual-Backend) |
| Version | 1.0.0 |
| Owner / contact | assumed: project owner |
| Last updated | 2026-07-06 |
| Business domain | client registry / platform integration |
| Target environment | local PostgreSQL (`client_engine/tests/.env`) |
| Approval status | approved for live integration testing |
| Companion SOP | none |
| Test script | `client_engine/tests/run_live_integration.py` |
| Pytest suite | `client_engine/tests/test_postgresql_integration.py` |

## 2. Purpose and Scope

This SOP defines the ordered live integration scenarios used to validate `client_engine` against a live PostgreSQL database using the dual-backend repository dispatch boundary.

The `client_engine` exposes a single persisted entity ("client") through a GraphQL schema (`Query.client`, `Query.clientList`, `Mutations.insertUpdateClient`, `Mutations.deleteClient`). The active persistence backend is selected by `db_backend` in the setting dict — `postgresql` uses SQLAlchemy/Alembic-backed PostgreSQL repositories; `dynamodb` (default) uses PynamoDB. All query/mutation resolvers route through `get_repo("client")` rather than touching backend-specific models directly.

- **In scope:** PostgreSQL connection, `ce_clients` table (with `ce_` prefix), client CRUD via the repository boundary, GraphQL dispatch through `ClientEngine.execute`, RLS tenant-isolation context, ping, client list pagination, full insert→read→update→read→delete→read lifecycle.
- **Out of scope:** DynamoDB backend live tests, `silvaengine_gateway` HTTP integration, production testing, destructive cleanup of migrated data, cloud provisioning, UI testing, load testing, nested resolver (agent/coordination) live fetch — those are guarded by the adoption guard but not exercised live here.
- **System(s) under test:** `client_engine` (in-process), PostgreSQL 17.x (`localhost:5432`, db `silvaengine`).

## 2.1 Controlling End-to-End Testing Procedure

1. Confirm PostgreSQL is running and reachable before any test execution (environment validation gate).
2. Confirm the schema is at the latest Alembic revision (`alembic -c migration/alembic.ini upgrade head` applied) before any GraphQL execution (migration readiness gate — dependency state `initialized`).
3. Confirm the 2 migrated clients exist in `ce_clients` for `partition_key = gpt#nestaging` (data initialization gate — dependency state `initialized`).
4. Execute the live integration testing with `client_engine/tests/run_live_integration.py`, which drives the GraphQL schema in-process against the live PostgreSQL backend.
5. Use variables from `client_engine/tests/.env` to target the local instance. Do not hard-code credentials, endpoint IDs, partition IDs, or `DATABASE_URL` values in generated reports.
6. Before any GraphQL execution, set the RLS tenant context (`SET app.tenant_id = :tenant`) on the scoped session; clear the session after execution.
7. Run the pytest suites (`test_backend_agnostic_dispatch.py`, `test_repository_adoption_guard.py`, `test_postgresql_integration.py`) to validate the dispatch boundary, static adoption guard, and live CRUD lifecycle.
8. Address any implementation, repository, or scenario-ordering issues found during live execution.
9. Retest affected scenarios, then rerun the full suite until all required calls pass with zero unexpected error responses.
10. Export the final per-call arguments and outputs into `docs/test_results/live_call_log.json` and generate the certification report at `docs/test_results/integration_certification_report.md`.

## 3. Environment and Access

| Item | Value / source |
|---|---|
| Environment target | local PostgreSQL instance |
| Base URLs / endpoints | N/A — in-process Python dispatch via `ClientEngine.execute` |
| Credential source | `.env` variable names only; do not write secret values into reports |
| Auth flow | N/A — no auth gateway; RLS tenant context set directly on the DB session |
| Required env vars (runner) | `region_name`, `aws_access_key_id`, `aws_secret_access_key`, `endpoint_id`, `part_id`, `db_backend=postgresql`, `PG_HOST`, `PG_PORT`, `PG_USER`, `PG_PASSWORD`, `PG_DB`, `PG_TABLE_PREFIX`, `initialize_tables`, `cache_enabled` |
| Required env vars (PG backend) | `PG_HOST=localhost`, `PG_PORT=5432`, `PG_USER=silvaengine`, `PG_PASSWORD=***| Data stores | PostgreSQL 17.x (`localhost:5432`, db `silvaengine`), table `ce_clients` |
| Messaging / events | none verified |
| Access constraints | local process access to PostgreSQL and package paths |
| Provisioning policy | manual approval required for new services, destructive cleanup, or any destructive schema change; `alembic upgrade head` is the only approved schema mutation and must be applied before testing |
| Migration tool | Alembic via `client_engine/migration/alembic.ini` (PostgreSQL backend only) |
| Table prefix | `ce_` (all client_engine PostgreSQL tables prefixed) |
| RLS | enabled + forced on `ce_clients`; policy `tenant_isolation` using `app.tenant_id` |

> List **names and sources only** — never paste `DATABASE_URL` values, passwords, tokens, or connection strings into the SOP or generated reports.

## 4. Dependency Readiness Requirements

> Each dependency must reach all four readiness states before testing begins:
> `available -> configured -> initialized -> operational`.

| Dependency | Type | Health check | Required readiness | Owner |
|---|---|---|---|---|
| Python environment | infrastructure | import `ClientEngine` and `run_live_integration` module; pytest collection | operational | project owner |
| PostgreSQL instance | infrastructure | `PG_HOST` reachable; connection test succeeds | available + configured | project owner |
| PostgreSQL schema (Alembic) | infrastructure | `alembic -c migration/alembic.ini current` returns head revision; `upgrade head` is idempotent | initialized | project owner |
| migrated client data | test data | 2 clients exist in `ce_clients` for `partition_key = gpt#nestaging` | initialized | project owner |
| RLS policies | infrastructure | `ce_clients` has `relrowsecurity = true` and `relforcerowsecurity = true` | operational | project owner |
| Config singleton | internal | `Config.initialize()` with PG settings succeeds | operational | project owner |
| Repository dispatch | internal | `get_repo("client")` resolves on both `dynamodb` and `postgresql` backends | operational | project owner |

**Mandatory gate:** no test execution (Phase 8 onward) may begin until PostgreSQL is `operational`, the Alembic schema is `initialized` (at head), RLS policies are `operational`, and 2 migrated clients are `initialized` in `ce_clients`.

## 5. Test Data Requirements

| Asset type | Count | Notes / constraints |
|---|---|---|
| migrated clients | 2 | pre-existing in `ce_clients` for `partition_key = gpt#nestaging`; read-only — not modified or deleted by the test suite |
| test client | 1 generated per run | created during INT-003, updated in INT-005, deleted in INT-007; fully cleaned up |

- **Load order:** provision backend schema (Alembic) → apply RLS policies → migrate DynamoDB data (2 clients) → run live integration scenarios.
- **Data source:** 2 pre-existing migrated clients plus 1 generated live client created and deleted during the run.
- **Cleanup guarantee:** the test client created in INT-003 is deleted in INT-007; INT-009 verifies the client count returns to 2.

## 6. Execution Order

```text
ping → query existing client → client list → insert → query new → update → query updated → delete → query deleted → client list after delete
```

**Reason for ordering:** the insert→read→update→read→delete→read lifecycle must run in sequence because each step depends on the `client_uuid` produced by the prior step. Ping and read-only queries (INT-010, INT-001, INT-002) can run independently but are placed first as smoke checks. The sequence does not change with backend selection — it only changes where data is persisted.

**Sequence construction rule:** the execution order must be rebuilt or revalidated before each certification run from the actual function dependencies. Static file order is not sufficient.

## 7. Integration Scenarios

> Priority drives execution when time is limited (P1 = must pass to certify).

### Scenario INT-001 — Query existing migrated client

| Field | Value |
|---|---|
| **ID** | INT-001 |
| **Name** | Query existing migrated client |
| **Priority** | P1 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | PostgreSQL running; 2 migrated clients exist |
| **Dependencies** | PostgreSQL, migrated data |
| **Test data** | existing `client_uuid` fetched from `ce_clients` |
| **Steps** | fetch one existing `client_uuid` from DB; query `client(clientUuid: $cu)` |
| **Expected behavior** | GraphQL returns the client with matching `clientUuid`, `platform`, `title` |
| **Validation points** | `clientUuid` matches, `client` is non-null |
| **Cross-system checks** | returned row exists in `ce_clients` for `partition_key = gpt#nestaging` |

### Scenario INT-002 — Query client list

| Field | Value |
|---|---|
| **ID** | INT-002 |
| **Name** | Query client list |
| **Priority** | P1 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | PostgreSQL running; 2 migrated clients exist |
| **Dependencies** | PostgreSQL, migrated data |
| **Test data** | none |
| **Steps** | query `clientList { total clientList { clientUuid title } }` |
| **Expected behavior** | `total >= 2`; `clientList` contains the migrated clients |
| **Validation points** | `total >= 2`, list is non-empty |
| **Cross-system checks** | list count matches `SELECT count(*) FROM ce_clients WHERE partition_key = 'gpt#nestaging'` |

### Scenario INT-003 — Insert new client

| Field | Value |
|---|---|
| **ID** | INT-003 |
| **Name** | Insert new client |
| **Priority** | P1 |
| **Type** | mutation |
| **CI trigger** | manual / pre-release |
| **Preconditions** | PostgreSQL running; RLS context set |
| **Dependencies** | PostgreSQL, `insertUpdateClient` mutation |
| **Test data** | `platform=shopify`, `title=Test Client PG Integration` |
| **Steps** | mutation `insertUpdateClient(platform: $platform, title: $title, description: $desc)` |
| **Expected behavior** | returns a new `client` with generated `clientUuid`, `platform=shopify`, matching title |
| **Validation points** | `clientUuid` is non-null, `platform=shopify`, title matches |
| **Cross-system checks** | new row is retrievable via subsequent read (INT-004) |

### Scenario INT-004 — Query the new client

| Field | Value |
|---|---|
| **ID** | INT-004 |
| **Name** | Query the new client |
| **Priority** | P1 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-003 completed; `test_client_uuid` captured |
| **Dependencies** | INT-003 |
| **Test data** | `test_client_uuid` from INT-003 |
| **Steps** | query `client(clientUuid: $cu)` |
| **Expected behavior** | returns the client with matching `clientUuid` and title |
| **Validation points** | `clientUuid` matches, title = "Test Client PG Integration" |
| **Cross-system checks** | persisted row exists in `ce_clients` |

### Scenario INT-005 — Update the client

| Field | Value |
|---|---|
| **ID** | INT-005 |
| **Name** | Update the client (change title) |
| **Priority** | P1 |
| **Type** | mutation |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-003 completed; `test_client_uuid` captured |
| **Dependencies** | INT-003, `insertUpdateClient` mutation |
| **Test data** | `test_client_uuid`, new title "Updated Title PG" |
| **Steps** | mutation `insertUpdateClient(clientUuid: $cu, platform: "shopify", title: $title)` |
| **Expected behavior** | returns the client with updated title |
| **Validation points** | title = "Updated Title PG" |
| **Cross-system checks** | updated title is retrievable via subsequent read (INT-006) |

### Scenario INT-006 — Query updated client

| Field | Value |
|---|---|
| **ID** | INT-006 |
| **Name** | Query updated client — verify title changed |
| **Priority** | P1 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-005 completed |
| **Dependencies** | INT-005 |
| **Test data** | `test_client_uuid` |
| **Steps** | query `client(clientUuid: $cu) { clientUuid title }` |
| **Expected behavior** | returns the client with title = "Updated Title PG" |
| **Validation points** | title matches the update |
| **Cross-system checks** | persisted row reflects the update |

### Scenario INT-007 — Delete the test client

| Field | Value |
|---|---|
| **ID** | INT-007 |
| **Name** | Delete the test client |
| **Priority** | P1 |
| **Type** | mutation |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-003 completed; `test_client_uuid` captured |
| **Dependencies** | INT-003, `deleteClient` mutation |
| **Test data** | `test_client_uuid` |
| **Steps** | mutation `deleteClient(clientUuid: $cu)` |
| **Expected behavior** | returns `ok = true` |
| **Validation points** | `ok` is true |
| **Cross-system checks** | row is no longer retrievable (INT-008) |

### Scenario INT-008 — Query deleted client

| Field | Value |
|---|---|
| **ID** | INT-008 |
| **Name** | Query deleted client — should return None |
| **Priority** | P1 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-007 completed |
| **Dependencies** | INT-007 |
| **Test data** | `test_client_uuid` |
| **Steps** | query `client(clientUuid: $cu) { clientUuid }` |
| **Expected behavior** | `client` is null |
| **Validation points** | `client` is None |
| **Cross-system checks** | row absent from `ce_clients` |

### Scenario INT-009 — Client list count after delete

| Field | Value |
|---|---|
| **ID** | INT-009 |
| **Name** | Client list count after delete |
| **Priority** | P1 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-007 completed |
| **Dependencies** | INT-007 |
| **Test data** | none |
| **Steps** | query `clientList { total }` |
| **Expected behavior** | `total = 2` (back to original migrated count) |
| **Validation points** | `total == 2` |
| **Cross-system checks** | count matches `SELECT count(*) FROM ce_clients WHERE partition_key = 'gpt#nestaging'` |

### Scenario INT-010 — Ping

| Field | Value |
|---|---|
| **ID** | INT-010 |
| **Name** | Ping query |
| **Priority** | P2 |
| **Type** | API / GraphQL |
| **CI trigger** | manual / pre-release |
| **Preconditions** | engine initialized |
| **Dependencies** | none |
| **Test data** | none |
| **Steps** | query `{ ping }` |
| **Expected behavior** | returns a greeting string containing "Hello at" |
| **Validation points** | response contains "Hello at" |
| **Cross-system checks** | none |

## 8. Failure and Resilience Scenarios

| Scenario | Injected fault | Expected behavior |
|---|---|---|
| PostgreSQL unreachable | stop the local Postgres instance | `Config.initialize` fails; no tests execute |
| schema not at head | skip `alembic upgrade head` | `ce_clients` table missing; GraphQL errors on all queries |
| RLS not enabled | drop RLS policy | cross-tenant reads would succeed (guard test catches this) |
| stale `client_uuid` | pass a non-existent UUID | `client` query returns null (not an error) |
| missing `partition_key` | unset RLS context | RLS blocks all rows; queries return null/empty |

## 9. Data Reconciliation Checks

> API-level (GraphQL response) reconciliation. The runner has no direct DB access during scenario execution (RLS context only).

| Check | Rule | Tolerance |
|---|---|---|
| Existing client readback | INT-001 returns the migrated client matching the DB row | 0 mismatches |
| Client list count | INT-002 `total >= 2` | 0 mismatches |
| Insert persistence | INT-004 retrieves the client created in INT-003 | 0 missing |
| Update persistence | INT-006 retrieves the updated title from INT-005 | 0 mismatches |
| Delete persistence | INT-008 returns null for the deleted client | 0 missing |
| Count restoration | INT-009 `total == 2` after delete | 0 mismatches |
| Error envelope check | no unexpected top-level `errors` on any call | 0 unexpected |

## 10. Entry and Exit Criteria

**Entry criteria (testing may begin when):**
- This SOP is approved by the user.
- Local PostgreSQL instance is running and reachable.
- Alembic schema is at the head revision (`alembic -c migration/alembic.ini current` == head).
- 2 migrated clients exist in `ce_clients` for `partition_key = gpt#nestaging`.
- RLS policies are enabled and forced on `ce_clients`.
- `.env` names are configured.

**Exit criteria (certification may be issued when):**
- All P1 scenarios (INT-001 through INT-009) pass.
- INT-010 passes or is documented as skipped with rationale.
- No unexpected error responses remain.
- Any implementation, repository, or scenario issues found during execution have been fixed and retested.
- The final full live suite has passed after the last fix, against PostgreSQL.
- Per-call function results are exported to `docs/test_results/live_call_log.json`.
- The certification report is generated at `docs/test_results/integration_certification_report.md`.

## 11. CI Trigger and Cadence

| Trigger | Scope run | Required to pass |
|---|---|---|
| Manual local validation | full live suite via `run_live_integration.py` | yes for certification |
| Pre-release | full live suite plus report export | yes |
| Backend switch | whenever `db_backend` changes to/from `postgresql`, rerun the full suite | yes |
| Pull request | unit tests + dispatch/guard tests | assumed |

## 12. Reporting and Certification Expectations

- **Report format:** Markdown.
- **Required certification decision:** `Integration Certified`, `Ready for UAT`, `Ready for Production`, `Ready with Conditions`, or `Not Ready`.
- **Distribution:** assumed: project owner / release owner.
- **Required artifact:** `docs/test_results/live_call_log.json` (per-call arguments and output) and `docs/test_results/integration_certification_report.md` (certification report).
- **Backend labeling:** every report must state which backend was used (`postgresql`) and must not be conflated with a different backend certification. The Alembic head revision observed should be noted.

## 13. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Test owner | project owner | 2026-07-06 | approved for live integration testing |
| Release manager | pending | pending | pending |