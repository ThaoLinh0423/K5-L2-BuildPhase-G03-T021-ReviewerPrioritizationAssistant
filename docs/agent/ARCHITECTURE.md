# T021 Quality Agent Architecture

## Overview

The T021 Quality Agent integrates into the root Java 21 / Spring Boot 3.5.16 backend (`com.reviewer.agent`) and Vue 3 / Vite 6.4.6 frontend (`frontend/src`). Offline ML code (`src/ranking`, `src/matching`, `src/injection`), `models/`, `data/`, `results/`, and the separate `app/` stack are untouched.

## Trust and Authorization Boundaries

```text
Browser (Vue 3 + Konva + Pinia, 210s chat timeout)
   │  JWT Bearer (existing reviewlab HS256 auth; no Hermes/internal keys in browser)
   ▼
Java Spring Boot Backend (Authorization, Redaction & Write Boundary)
   ├─ Validates JWT role=USER, session ownership, active task scope, non-blind, queue_version
   ├─ Atomically captures pre-execution annotation snapshot SHA-256 + labels in a single read
   ├─ Issues short-lived random capability token (AgentCapabilityStore; TTL >= Hermes timeout + 30s, revoked in finally)
   ├─ Enforces bounded concurrency (Semaphore) across chat and plan preview
   │
   ├─ [Hermes Live Mode — Scoped HTTP + Native Plugin Facade + MCP Callbacks]
   │     └─ Official Hermes v1.0.2 HTTP API (127.0.0.1:8642, gateway.standalone=true, API_SERVER_ENABLED / API_SERVER_KEY)
   │           ├─ Native Hermes plugin (src/agent/hermes/plugins/t021_quality) registers toolset t021_quality
   │           │  with exact 10 facade tools (discoverable in GET /v1/toolsets data list, api_server only)
   │           ├─ Mandatory pre-request GET /v1/toolsets check: platform=api_server, exact 10 T021 tools, zero built-ins
   │           ├─ Server-created system message with opaque context_token + selected image/box only (no keys, no full queue)
   │           ├─ Unique server-controlled X-Hermes-Session-Id: t021-u<user>-s<session>-r<req>
   │           ├─ Plugin dispatches real agent.mcp_server over bounded stdio MCP JSON-RPC transport (or ctx.dispatch_tool)
   │           ├─ MCP fetches ONLY Java GET /internal/agent/snapshot and posts to POST /internal/agent/trace (X-Agent-Service-Key)
   │           ├─ Java collects verified results/proposals in bounded AgentCallbackStore, redacts secrets/tokens,
   │           │  rejects raw model action JSON without callback proposals, blocks ungrounded answers without tool evidence,
   │           │  and clears trace/callback stores + revokes capability in finally
   │
   └─ [Fallback Mode — Deterministic HTTP Adapter]
         └─ Authenticated loopback HTTP (X-Adapter-Key) -> Python HTTP Adapter (127.0.0.1:8765)
               ├─ Loads data/queue.json once in memory
               ├─ Executes deterministic validated business tools strictly within session snapshot
               └─ Permits bool reviewed on audit_dataset while rejecting untrusted scope/review arguments
```

## Write Safety, Redaction & Stale Protection

- MCP and the Python HTTP adapter have **no database write tools**.
- Only Java writes annotations via `ReviewService.save(...)` after explicit reviewer confirmation (`POST /api/v1/agent/proposals/{id}/accept`) or queue reordering (`POST /api/v1/agent/plans/{id}/apply`).
- Pre-execution snapshot SHA-256 and labels are captured atomically before tool execution and carried in `Grant`. Non-focused grants without pre-execution snapshots are rejected (zero receipt-time fallback).
- `suggest_correction` derives `CHANGE_CLASS` coordinates and `EDIT_BOX` category from trusted `current_annotations`; Java independently validates target ID, permitted action/evidence, and rejects unrelated payload fields.
- Under `ReviewService.lockActiveSession(sessionId)`, `acceptProposal` re-verifies ownership, non-blind status, `PENDING` status, queue version, snapshot hash equality, and target existence (`409 Conflict` on stale/repeat/no-op).
- Applying a newer plan supersedes previously applied plans and binds `ReviewSession.activePlanId`; cancelling an older/inactive plan returns `409 plan_not_active` without clearing the active plan.
- Capability tokens, configured secrets (`HERMES_API_KEY`, `AGENT_INTERNAL_KEY`, `AGENT_ADAPTER_KEY`), and Bearer patterns are redacted from public replies, errors, warnings, and `agent_audit` rows.
- The backend datasource uses MySQL (`application.yml`).

## TV5 evaluation workspace

`/evaluation` is authenticated for USER and ADMIN. It reuses AgentPanel in evaluation mode with store key `evaluation`, no image context, plans or proposals, and feedback session `0`. Workspace mode is unchanged except optional elapsed time on proposal acceptance. Page/chart and per-message report buttons share `downloadEvaluationReport`.

Evaluation chat uses the existing chat executor and authenticated capability callbacks. Session `0` is an audit/history namespace, not a ReviewSession row. Empty-scope evaluation grants can call only `EVALUATION_TOOLS`, while normal session grants retain their full tool access and blind-session rejection. Deterministic overview/report endpoints use the adapter and the existing semaphore without Hermes.

`src/agent/evaluation_tools.py` reads only fixed result artifacts under operator-selected `T021_RESULTS_DIR` (default repo/results). It lazily imports TV5's evaluation functions; all generated pilot analysis output lives in TemporaryDirectory under a module lock for pyplot. Audit agreement and sheet error summaries require both independent sheets to be complete and valid; real-error metrics and consensus summaries also require complete consensus. Use the neutral wording hai phiếu TV5 và TV1 nhóm đã chốt, without claiming who scored or how. No original-label truth is fetched by Luna. Aggregate audit design is visible, individual model evidence and planted-error hints remain hidden. The page, report, prompts and fallback distinguish image recall/lift from event recall and judge the image KPI from the two image-level flags only. Complete consensus clears audit pending sections. Because queue ranks were computed on planted-error labels, rank-based real-error recall is biased; all outputs preserve this caveat and never estimate missing metrics.
