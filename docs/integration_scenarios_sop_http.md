# Continuous Integration Scenarios SOP — Client Engine (HTTP Gateway Transport)

## 1. Document Control

| Field | Value |
|---|---|
| SOP title | Client Engine Live Integration SOP — HTTP Gateway Transport (GraphQL over REST) |
| Version | 0.1.0 |
| Owner / contact | `bibow` |
| Last updated | 2026-07-07 |
| Business domain | `client` (client registry / platform integration) |
| Target environment | local dev gateway instance using `client_engine/tests/.env.http` |
| Approval status | `<pending confirmation>` |
| Companion SOP | `docs/integration_scenarios_sop.md` (direct in-process GraphQL engine invocation) |
| Test script | `client_engine/tests/run_http_integration.py` |

## 2. Purpose and Scope

This SOP defines the ordered live integration scenarios used to validate
`client_engine` through the **HTTP gateway transport layer** — the same
GraphQL-over-REST path (`POST /{endpoint_id}/client_graphql`) that a real
client (AI agent, frontend, or external service) uses to invoke queries and
mutations via the `silvaengine_gateway`. Unlike the companion SOP (which
calls `ClientEngine.client_graphql()` directly in-process with `DB_BACKEND`
set per invocation), this SOP exercises only the `HTTP client → gateway /
client_graphql → dispatch_graphql → ClientEngine.client_graphql` path. The
gateway handles Config initialization, JWT Bearer auth, tenant routing via
`Part-Id` header, and request/response serialization internally.

- **In scope:**
  - The single persisted entity ("client") through the gateway GraphQL
    endpoint.
  - All GraphQL queries and mutations exposed by the `client_engine` schema
    (Section 7): `ping`, `client`, `clientList`, `insertUpdateClient`,
    `deleteClient`.
  - Gateway JWT Bearer auth flow (`POST /auth/token` → JWT → `Authorization`
    header on all GraphQL requests).
  - Tenant routing via `Part-Id` request header (gateway builds
    `partition_key = {endpoint_id}#{part_id}`).
  - `DB_BACKEND` configured at gateway startup via `Config.initialize`; both
    `dynamodb` and `postgresql` backends exercisable by restarting the gateway
    with different `.env` settings.
  - RLS (Row-Level Security) enforcement on PostgreSQL backend (gateway sets
    `app.tenant_id` from `partition_key` context).
  - Gateway error handling: HTTP status codes, GraphQL error envelopes,
    connection failures, auth failures.
- **Out of scope:**
  - Direct in-process method calls on `ClientEngine` (covered by companion SOP
    `docs/integration_scenarios_sop.md`).
  - Production testing, destructive cleanup of generated live test records,
    cloud provisioning, third-party production side effects, UI testing, load
    testing.
  - DynamoDB-to-PostgreSQL data migration (no production data exists; both
    backends start empty).
  - Performance benchmarking beyond smoke-level timing.
- **System(s) under test:** `silvaengine_gateway` REST GraphQL route
  (`/{endpoint_id}/client_graphql` with `Part-Id` request header),
  `client_engine.main:dispatch_graphql`, `ClientEngine` GraphQL engine and its
  persistence layer (`models/dynamodb`, `models/postgresql`,
  `models/repositories`).
- **Transport validation:** this SOP validates that the gateway correctly
  dispatches GraphQL POST requests to `dispatch_graphql`, which instantiates
  `ClientEngine`, executes the GraphQL schema, and returns the response as
  HTTP JSON `{data, errors}`. The test script never accesses the engine or
  database directly.

## 2.1 Controlling End-to-End Testing Procedure

The following procedure is authoritative for this HTTP gateway transport SOP:

1. Execute the end-to-end live integration testing with the script
   `client_engine/tests/run_http_integration.py`, which uses an HTTP client to
   drive all GraphQL queries and mutations through the gateway REST endpoint
   `POST /{endpoint_id}/client_graphql`.
2. Use variables from `client_engine/tests/.env.http` to target the local
   gateway instance. Do not hard-code credentials, endpoint IDs, partition
   IDs, or gateway URLs in generated reports.
3. Read and use the prepared test data as the reference dataset and dependency
   source for function inputs, expected relationships, and scenario ordering.
4. Before any scenario group is executed, verify that the HTTP client can
   successfully complete the gateway auth flow (`POST /auth/token` → JWT) and
   that a `ping` query returns a valid response. This confirms the transport
   layer is operational.
5. Optionally run schema introspection to verify that the GraphQL schema
   returns the expected queries and mutations before proceeding to scenario
   execution.
6. Build the entity dependency map before execution, then derive the test
   sequence priority from that dependency map rather than file-discovery order.
7. Perform end-to-end live integration testing in dependency order via GraphQL
   POST invocations.
8. Address any implementation, runner, data-contract, HTTP transport, or
   scenario-ordering issues found during live execution.
9. Retest affected scenarios, then rerun the full dependency-ordered suite
   until all required calls pass with zero unexpected error responses.
10. Export the final per-function arguments and outputs into the project
    `docs/` directory.

## 3. Environment and Access

> **Env var split.** There are two distinct `.env` scopes: **test-script env
> vars** (read by `run_http_integration.py` for HTTP connection) and
> **gateway-startup env vars** (read by the gateway process at boot for
> backend configuration). The test script does NOT read or set `DB_BACKEND`,
> `DATABASE_URL`, `PG_*`, or backend credentials — those are gateway-startup
> settings. To switch backends, restart the gateway with different startup env
> vars.

### 3.1 Test-Script Env Vars (read by `run_http_integration.py`)

| Item | Value / source |
|---|---|
| Environment target | local dev gateway instance |
| GraphQL REST endpoint | `GRAPHQL_URL` from `.env.http`, default `{GATEWAY_BASE_URL}/{endpoint_id}/client_graphql` |
| Credential source | `.env.http` variable names only; do not write secret values into reports |
| Auth flow | HTTP client obtains JWT Bearer token from `{GATEWAY_BASE_URL}/auth/token` using `TOKEN_USERNAME` / `TOKEN_PASSWORD`; token is sent as `Authorization: Bearer ***` header on all GraphQL POST requests |
| Required env vars | `GATEWAY_BASE_URL`, `TOKEN_USERNAME`, `TOKEN_PASSWORD`, `endpoint_id`, `part_id` |
| HTTP client config | `base_url` = `GATEWAY_BASE_URL`, `graphql_endpoint` = `{base_url}/{endpoint_id}/client_graphql`, `bearer_token` = gateway JWT, `headers` = `{"Part-Id": PART_ID}` |

### 3.2 Gateway-Startup Env Vars (read by the gateway process at boot)

| Item | Value / source |
|---|---|
| Data stores | DynamoDB (`ce-*` tables); PostgreSQL (`ce_clients` table, SQLAlchemy + Alembic) — configured at gateway startup, not per-request |
| Backend selection | `DB_BACKEND=dynamodb` (default) or `DB_BACKEND=postgresql`; set at gateway startup; restart gateway to switch |
| DynamoDB credentials | `region_name`, `aws_access_key_id`, `aws_secret_access_key` (DynamoDB mode) |
| PostgreSQL credentials | `DATABASE_URL` or `PG_HOST` / `PG_PORT` / `PG_USER` / `PG_PASSWORD` / `PG_DB` (PostgreSQL mode) |
| Access constraints | local process access to gateway; `client_engine` module must be loaded into gateway via `routes.yaml` |
| Provisioning policy | auto-provision PG schema (`alembic upgrade head` or `Base.metadata.create_all`) at gateway startup; manual approval required for any cloud credential scope change or production access |

### 3.3 Gateway Route Configuration

| Item | Value |
|---|---|
| Route path | `/{endpoint_id}/client_graphql` |
| Handler type | `graphql` |
| Dispatch function | `client_engine.main:dispatch_graphql` |
| Auth | `true` (JWT Bearer required) |
| Config class | `client_engine.handlers.config:Config` |
| Config init style | `kwargs` — gateway calls `Config.initialize(logger, **setting)` |
| `Part-Id` header | not part of the URL; sent in `Part-Id` request header; gateway builds `partition_key = {endpoint_id}#{Part-Id}` |
| Session lifecycle | `dispatch_graphql` wraps each request with RLS context set / session cleanup — automatic scoped-session cleanup on PostgreSQL; no stale session state across HTTP requests |

> **Names and sources only — never paste secrets, tokens, or connection strings.**

## 4. Dependency Readiness Requirements

| Dependency | Type | Health check | Required readiness | Owner |
|---|---|---|---|---|
| Python environment | infrastructure | import HTTP client and `run_http_integration` module | operational | `bibow` |
| `requests` | library | importable (required for HTTP) | installed | `bibow` |
| `silvaengine_gateway` local instance | internal | `POST /auth/token` returns JWT; `POST /{endpoint_id}/client_graphql` with `ping` query returns `"Hello at ..."` | operational | `bibow` |
| `client_engine` module loaded | internal | GraphQL `ping` query returns valid response via gateway | loaded and operational | `bibow` |
| DynamoDB (`ce-*` tables) | infrastructure | `initialize_tables(logger)` succeeds at gateway startup | operational (if `DB_BACKEND=dynamodb`) | `bibow` |
| PostgreSQL (disposable schema) | infrastructure | `DATABASE_URL` reachable; `SELECT 1`; `alembic upgrade head` or `Base.metadata.create_all` at gateway startup | initialized (if `DB_BACKEND=postgresql`) | `bibow` |
| Alembic migration set `0001`-`0002` | internal (module) | `alembic upgrade head` applies cleanly to empty schema (PostgreSQL only) | initialized | client_engine team |
| `silvaengine_dynamodb_base` | internal (library) | import + `BaseModel` meta initialized | operational | SilvaEngine team |
| `silvaengine_utility` | internal (library) | import + utility functions | operational | SilvaEngine team |
| `graphene` | internal (library) | import + schema builds | operational | open-source |

## 5. Test Data Requirements

| Asset type | Count | Notes / constraints |
|---|---|---|
| migrated clients | 2 | Pre-existing in `ce_clients` for `partition_key = gpt#nestaging`: Bigcommerce (uuid=20490309745394784600), MK1 Integration (uuid=49439066549910397427); read-only — not modified or deleted by the test suite |
| test clients | generated per run | Created and deleted during each scenario; fully cleaned up |

- **Load order:** master data (migrated clients) is pre-existing; test clients are created and deleted within each scenario.
- **Data source:** generated by the test script driving data through the gateway GraphQL endpoint via HTTP POST — the same mutations production traffic uses. Scripts are backend-agnostic: the active backend is determined by gateway startup `DB_BACKEND` config.

**Prerequisites:**
- Gateway `.env` configured with `endpoint_id`, `part_id`, and backend-specific credentials
- For PostgreSQL: `alembic -c migration/alembic.ini upgrade head` applied before gateway startup
- Gateway running and reachable at `GATEWAY_BASE_URL`
- `client_engine` loaded into gateway via `routes.yaml`

## 6. Execution Order

```text
[auth handshake + ping (INT-HTTP-000)] → [auth failure (INT-HTTP-001)] → [tenant isolation (INT-HTTP-002)] → [client CRUD (INT-HTTP-003)] → [client list filters (INT-HTTP-004)]
```

**Reason for ordering:** the client entity has no parent-child dependencies. The gateway auth handshake and `ping` query are implicit first steps — the HTTP client obtains a JWT and verifies connectivity before any scenario executes. Auth failure is tested second to confirm the gateway rejects unauthenticated requests. Tenant isolation is tested before CRUD to confirm the `Part-Id` routing is correct. CRUD exercises the full insert→read→update→list→delete→post-delete-read lifecycle. List filters exercise the `clientList` query with platform and title filters.

**Sequence construction rule:** the execution order must be rebuilt or revalidated before each certification run from the actual function dependencies in the schema and codebase. Static file order is not sufficient.

### 6.1 Model Dependency Matrix

| # | Child entity | Parent entity | FK field on child | Notes |
|---|---|---|---|---|
| 1 | Client | — (root) | — | Tenant-partitioned (hash=partition_key); contains `pages` JSONB list |

### 6.2 Execution Sequence

The certification run proceeds in a single phase: **transaction testing**.

```text
1. Schema provisioning
   -> alembic upgrade head (PostgreSQL) or initialize_tables (DynamoDB)
   -> gateway started with correct DB_BACKEND

2. Transaction testing:
   INT-HTTP-000 (transport smoke)
   INT-HTTP-001 (auth failure)
   INT-HTTP-002 (tenant isolation)
   INT-HTTP-003 (client CRUD)
   INT-HTTP-004 (client list filters)
```

### 6.3 Transaction Scenario Dependency Graph

```text
INT-HTTP-000 (transport smoke) --> all scenarios
INT-HTTP-001 (auth failure) -----> INT-HTTP-002+ (requires valid auth first)
INT-HTTP-002 (tenant isolation)
INT-HTTP-003 (client CRUD)
INT-HTTP-004 (client list filters)
```

## 7. Integration Scenarios

### INT-HTTP-000 — Gateway transport initialization and smoke test

| Field | Value |
|---|---|
| **ID** | INT-HTTP-000 |
| **Name** | Gateway auth handshake, ping query, and schema introspection |
| **Priority** | P0 |
| **Type** | transport / smoke |
| **CI trigger** | manual / pre-release |
| **Preconditions** | Gateway is running; `client_engine` is loaded via `routes.yaml` |
| **Dependencies** | gateway, `dispatch_graphql`, `Config.initialize` |
| **Test data** | none (transport handshake only) |
| **Steps** | 1. `POST /auth/token` with `TOKEN_USERNAME` / `TOKEN_PASSWORD` → verify JWT returned. 2. `POST /{endpoint_id}/client_graphql` with `Authorization: Bearer ***` `Part-Id: nestaging`, body `{"query": "{ ping }"}` → verify response `{"data": {"ping": "Hello at ..."}}`. 3. Introspect schema: `{"query": "{ __schema { queryType { fields { name } } mutationType { fields { name } } } }"}` → verify expected query/mutation names. |
| **Expected behavior** | JWT obtained; `ping` returns greeting string; schema introspection returns all expected queries (`ping`, `client`, `clientList`) and mutations (`insertUpdateClient`, `deleteClient`) |
| **Validation points** | jwt_obtained, ping_returns_greeting, schema_introspection_complete |
| **Cross-system checks** | gateway correctly resolves `client_engine.main:dispatch_graphql` and `Config.initialize` succeeds with `config_init_style: kwargs` |

### INT-HTTP-001 — Auth failure (missing/invalid Bearer token)

| Field | Value |
|---|---|
| **ID** | INT-HTTP-001 |
| **Name** | Missing or invalid JWT Bearer token returns 401 |
| **Priority** | P0 |
| **Type** | transport / security |
| **CI trigger** | manual / pre-release |
| **Preconditions** | Gateway is running; `client_engine` is loaded |
| **Dependencies** | gateway auth middleware |
| **Test data** | none |
| **Steps** | 1. `POST /{endpoint_id}/client_graphql` with no `Authorization` header → verify HTTP 401. 2. `POST /{endpoint_id}/client_graphql` with `Authorization: Bearer invalid-token` → verify HTTP 401. |
| **Expected behavior** | Gateway rejects unauthenticated requests with 401; invalid tokens rejected |
| **Validation points** | missing_token_rejected, invalid_token_rejected |
| **Cross-system checks** | Gateway auth middleware active on `client_graphql` route; no GraphQL execution occurs without valid auth |

### INT-HTTP-002 — Tenant isolation via Part-Id header

| Field | Value |
|---|---|
| **ID** | INT-HTTP-002 |
| **Name** | Same query with different `Part-Id` headers returns different tenant's data |
| **Priority** | P1 |
| **Type** | transport / tenant isolation |
| **CI trigger** | nightly |
| **Preconditions** | INT-HTTP-000 passed |
| **Dependencies** | gateway `Part-Id` header routing; `partition_key` context |
| **Test data** | 1 client created under tenant A (`Part-Id: nestaging`) |
| **Steps** | 1. `POST` mutation `insertUpdateClient` with `Part-Id: nestaging` → create client. 2. `POST` query `client(clientUuid: ...)` with `Part-Id: nestaging` → verify client is returned. 3. `POST` query `client(clientUuid: ...)` with `Part-Id: neprodai` → verify returns `null` (wrong tenant). 4. Cleanup: delete the test client. |
| **Expected behavior** | Gateway builds `partition_key` from `Part-Id` header; each tenant sees only its own data; cross-tenant queries return `null` |
| **Validation points** | tenant_a_returns_data, cross_tenant_query_null |
| **Cross-system checks** | `partition_key` in response context matches `{endpoint_id}#{Part-Id}`; no tenant data leakage |

### INT-HTTP-003 — Client CRUD via HTTP

| Field | Value |
|---|---|
| **ID** | INT-HTTP-003 |
| **Name** | Create, read, update, list, delete a client through gateway GraphQL |
| **Priority** | P1 |
| **Type** | end-to-end (HTTP) |
| **CI trigger** | manual / pre-release |
| **Preconditions** | INT-HTTP-000 passed; gateway running with active backend |
| **Dependencies** | `client` repository; gateway GraphQL dispatch |
| **Test data** | 1 client with `platform`, `title`, `description`, `pages` (list of page maps with `name`, `path`, `agentUuid`, `coordinationUuid`) |
| **Steps** | 1. `POST` mutation `insertUpdateClient` with `clientUuid`, `platform`, `title`, `description`, `pages`. 2. `POST` query `client(clientUuid: ...)` verify all fields including `pages`. 3. `POST` mutation `insertUpdateClient` update `title`. 4. `POST` query `clientList(title: ...)` verify `total >= 1` and the client is in the list. 5. `POST` mutation `deleteClient` verify `ok == true`. 6. `POST` query `client` verify `null`. |
| **Expected behavior** | Insert returns client type; get returns all fields; update changes title; list returns correct total; delete returns true; post-delete get returns null |
| **Validation points** | insert_returns_type, get_returns_fields, update_changes_title, list_returns_total, delete_returns_true, post_delete_null |
| **Cross-system checks** | `pages` list length == 2; HTTP response is valid JSON `{data, errors}` with `errors: null` |

### INT-HTTP-004 — Client list with filters via HTTP

| Field | Value |
|---|---|
| **ID** | INT-HTTP-004 |
| **Name** | `clientList` filtering by `platform` and `title` through gateway GraphQL |
| **Priority** | P1 |
| **Type** | end-to-end (filter / HTTP) |
| **CI trigger** | nightly |
| **Preconditions** | INT-HTTP-000 passed |
| **Dependencies** | `client` repository; gateway GraphQL dispatch |
| **Test data** | 2 clients with different platforms (`bigcommerce`, `shopify`) and distinct titles |
| **Steps** | 1. `POST` mutation `insertUpdateClient` create bigcommerce client. 2. `POST` mutation `insertUpdateClient` create shopify client. 3. `POST` query `clientList(platform: "bigcommerce")` → verify only bigcommerce clients returned. 4. `POST` query `clientList(platform: "shopify")` → verify only shopify clients returned. 5. `POST` query `clientList(title: "FilterTestBigcommerce")` → verify only matching title returned. 6. Cleanup: delete both test clients. |
| **Expected behavior** | Platform filter returns only clients with that platform; title filter returns only clients with matching title; no cross-filter leakage |
| **Validation points** | platform_filter_bigcommerce, platform_filter_shopify, title_filter |
| **Cross-system checks** | All returned clients in platform filter have matching platform; all returned clients in title filter have matching title |

## 8. Failure and Resilience Scenarios

| Scenario | Injected fault | Expected behavior |
|---|---|---|
| missing gateway | stop gateway before live execution | HTTP client connection fails; script exits with FATAL connection error message |
| invalid credentials | bad `TOKEN_USERNAME` / `TOKEN_PASSWORD` | `/auth/token` returns 401; token request fails; no tests execute |
| expired JWT | use expired token | Gateway returns 401 on GraphQL POST |
| missing_data | `POST` query unknown `client_uuid` | Resolver returns `null`; HTTP 200 with `{"data": {"client": null}}`; no exception surfaces |
| database_failures | PostgreSQL connection drop mid-query | `pool_pre_ping=True` detects; retry or graceful error; HTTP 500 with error message |
| gateway_graphql_error | GraphQL query syntax error | Gateway returns HTTP 200 with `{"errors": [...]}` array; no HTTP 500 |
| wrong_part_id | `Part-Id` header missing or malformed | Gateway raises `ValueError` / HTTP 400 with error message |

## 9. Data Reconciliation Checks

| Check | Rule | Tolerance |
|---|---|---|
| Existing client readback | migrated clients are retrievable via `client` query | 0 mismatches |
| Client list count | `clientList { total }` matches persisted count | 0 mismatches |
| Insert persistence | post-insert `client` query retrieves the created client | 0 missing |
| Update persistence | post-update `client` query retrieves the updated title | 0 mismatches |
| Delete persistence | post-delete `client` query returns `null` | 0 missing |
| Tenant isolation | cross-tenant `client` query returns `null` | 0 cross-tenant reads |
| HTTP response structure | every gateway GraphQL response has valid JSON `{data, errors}` envelope | 0 malformed |
| Auth token validity | all GraphQL POST requests carry valid `Authorization: Bearer` header | 0 missing |

## 10. Entry and Exit Criteria

**Entry criteria (testing may begin when):**
- SOP is approved.
- Local gateway is running and reachable.
- `client_engine` is loaded into gateway (verified via `ping` query).
- `.env.http` names are configured (`GATEWAY_BASE_URL`, `TOKEN_USERNAME`, `TOKEN_PASSWORD`, `endpoint_id`, `part_id`).
- Backend schema provisioned: `alembic upgrade head` (PostgreSQL) or `initialize_tables` (DynamoDB) at gateway startup.
- Authentication succeeds (`/auth/token` returns JWT).
- `ping` query returns valid greeting via gateway HTTP.

**Exit criteria (certification may be issued when):**
- All P0 and P1 scenarios pass (INT-HTTP-000, INT-HTTP-001, INT-HTTP-002, INT-HTTP-003, INT-HTTP-004).
- No unexpected error responses remain (HTTP 4xx/5xx or GraphQL `errors` arrays).
- Any defects or data-contract issues found during execution have been fixed and retested.
- The final full live suite has passed after the last fix.
- Per-call function results are exported to `docs/`.

## 11. CI Trigger and Cadence

| Trigger | Scope run | Required to pass |
|---|---|---|
| Manual local validation | full live suite via `run_http_integration.py` | yes for certification |
| Pre-release | full live suite plus report export (`--export`) | yes |
| Pull request | INT-HTTP-000, INT-HTTP-001, INT-HTTP-003 (smoke subset) | yes — blocks merge |
| Nightly | full suite against isolated test tenant | report only (non-blocking) |
| Gateway transport change | full live suite | yes |
| Backend switch | full live suite under both `DB_BACKEND` values (restart gateway between runs) | yes |

## 12. Reporting and Certification Expectations

### 12.1 Report Format and Location

- **Report format:** Markdown.
- **Report artifact:** `docs/test_results/http_integration_certification_report.md` (generated certification report); `docs/test_results/live_call_log_http.json` (per-call log).
- **Required certification decision:** `Integration Certified`, `Ready for UAT`, `Ready for Production`, `Ready with Conditions`, or `Not Ready`.
- **Distribution:** `bibow` (test owner + release manager).

### 12.2 Required Report Sections

1. **Header metadata** — generated-at, project, domain, environment, endpoint, partition, SOP reference, pass/fail/skipped counts, certification status.
2. **Executive Summary** — what was certified, against which environment, headline result, certification decision.
3. **Scope** — in scope, out of scope, phases executed.
4. **Dependency Readiness** — table per dependency.
5. **Function Results** — one block per call (full GraphQL document and response).
6. **End-to-End Workflow Validation** — table: workflow, steps executed, validation points, result.
7. **Coverage Analysis** — table: area, covered, total, %.
8. **Certification Decision** — status, rationale, evidence sources.
9. **Sign-off** — role, name, date, decision.

## 13. Comparison with Companion SOP (Direct In-Process Transport)

| Aspect | Companion SOP (`integration_scenarios_sop.md`) | This SOP (`integration_scenarios_sop_http.md`) |
|---|---|---|
| Test script | `run_live_integration.py` (in-process) | `run_http_integration.py` (HTTP) |
| Transport | direct in-process `ClientEngine.execute` | HTTP POST to gateway `/{endpoint_id}/client_graphql` |
| Gateway involved | no | yes (`silvaengine_gateway` dispatch) |
| Auth | none (in-process) | JWT Bearer token from `POST /auth/token` |
| Tenant routing | `partition_key` in params context | `Part-Id` request header → gateway builds `partition_key` |
| Backend selection | `DB_BACKEND` per `Config.initialize` call | `DB_BACKEND` at gateway startup; restart to switch |
| Report artifact | `docs/test_results/integration_certification_report.md` | `docs/test_results/http_integration_certification_report.md` |
| Additional validation | repository dispatch, adoption guard | HTTP transport layer, gateway dispatch, JWT auth, `Part-Id` routing, HTTP status codes |

## 14. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Test owner | `bibow` | `<pending>` | `<pending>` |
| Release manager | `<pending>` | `<pending>` | `<pending>` |

---

## Pending Confirmation Items

1. **SOP owner / contact** (Section 1): confirm `bibow` as owner.
2. **Credential source confirmation** (Section 3): confirm `.env.http` + `GATEWAY_BASE_URL` / `TOKEN_*` as the approved secret sources.
3. **CI cadence** (Section 11): confirm the PR-block / nightly-report / pre-release-block split.
4. **Sign-off roles** (Section 14): names for test owner and release manager.