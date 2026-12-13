# T021 Quality Agent API Contract

All public endpoints require existing `Authorization: Bearer <JWT>` (`role=USER` for reviewer mutations/chat; `ADMIN` rejected with `403`; blind sessions rejected with `403`). JSON uses `snake_case`.

## Public Endpoints

### `GET /api/v1/agent/health`
Returns actual readiness without exposing secrets (`hermes_api_key`, `internal_key`, `adapter_key` are never returned).

Response fields:
- `status`: `"ok"` | `"unavailable"` | `"disabled"`
- `enabled`: boolean
- `mode`: `"fallback"` | `"hermes"`
- `adapter_configured`, `adapter_healthy`: actual loopback `GET /health` check
- `hermes_configured`, `hermes_toolset_verified`, `hermes_healthy`: actual loopback verification against Hermes `GET /v1/toolsets` (requires exact 10 approved T021 tools, zero built-ins, and configured `AGENT_INTERNAL_KEY`)
- `tools`: `["explain_risk", "audit_dataset", "optimize_budget", "suggest_correction", "generate_report"]`
- `limitations`: list of strings

### `POST /api/v1/agent/chat`
Request:
```json
{
  "session_id": 5,
  "message": "Lập kế hoạch 30 phút cho person MISSING, 15 giây/ảnh",
  "image_id": "06e4a00e-9ed56776",
  "box_id": "0"
}
```
Optional `history_request_ids`: at most 6 nonblank request ID strings (max 64 characters each). Live Hermes uses only eligible audit turns owned by the current user in this session as context; unmatched IDs are silently ignored.

Response:
- `status`: `"ok"` | `"insufficient_evidence"` | `"rejected"` | `"unavailable"`
- `mode`: `"fallback"` | `"hermes"`
- `request_id`, `latency_ms`
- `tool`, `result`, `reply`, `warnings`, `traces`, `proposals`
- Live Hermes guards: returns `insufficient_evidence` (`hermes_no_tool_evidence`) if provider answers a data question without a verified MCP callback; returns `rejected` (`untrusted_model_action_json`) if provider emits fake action JSON without a Java-persisted callback proposal; redacts capability tokens and secrets from public responses and audit rows.
- Errors: `400` invalid message/box_id, `403` admin/blind/out-of-scope, `409` inactive/queue changed, `429` concurrency busy (`hermes_busy`/`agent_busy`), `503` disabled/timeout (`180s` live Hermes, `20s` fallback)/toolset unverified (`hermes_toolset_unverified`).

### `POST /api/v1/agent/feedback`
Request: `{ "session_id": 5, "request_id": "...", "helpful": true, "comment": "..." }`

### `GET /api/v1/agent/sessions/{sessionId}/proposals`
Returns top 20 proposals owned by the authenticated reviewer for `sessionId`.

### `POST /api/v1/agent/proposals/{id}/accept`
Request: `{ "session_id": 5 }`
- Locks active session, validates ownership, `PENDING` status, queue version, pre-execution snapshot hash, and target box existence.
- Preserves existing manual labels and confirmed errors; writes through `ReviewService.save(...)`.
- Returns `409` on `proposal_stale`, `proposal_already_decided`, `proposal_target_missing`, or `proposal_already_applied`.

### `POST /api/v1/agent/proposals/{id}/reject`
Request: `{ "session_id": 5 }`
- Marks `REJECTED` without writing `ReviewResult`.

### `POST /api/v1/agent/sessions/{sessionId}/plan/preview`
Request:
```json
{
  "session_id": 5,
  "percent": 20,
  "budget_minutes": 30,
  "max_images": 100,
  "seconds_per_image": 15.0,
  "class_name": "person",
  "statuses": ["MISSING"],
  "exclude_reviewed": true,
  "sort_by": "safety"
}
```
- Uses the same concurrency semaphore as `chat`.
- Stores the full non-truncated `selected_image_ids` list validated against active session scope.
- Returns `status: "insufficient_evidence"`, `plan: null` when minute planning lacks positive observed durations and `seconds_per_image`.

### `POST /api/v1/agent/plans/{id}/apply` and `/cancel`
Request: `{ "session_id": 5 }`
- `apply` supersedes previously applied plans, binds `ReviewSession.activePlanId`, re-validates full image list against current active session scope under session lock, and reorders only that session's queue (`ReviewService.applyAgentPlan`).
- `cancel` cancels a `PENDING` plan, or clears an `APPLIED` plan ONLY when it matches `ReviewSession.activePlanId` (rejecting older/inactive plans with `409 plan_not_active`).

## Internal Loopback Endpoints (Service-Authenticated Only)

Permitted in Spring Security for internal loopback routing, separately authenticated via constant-time `X-Agent-Service-Key` (`403` when missing/invalid) and expiring `X-Agent-Context-Token` (`401` when missing/malformed/expired). Never called from the browser and never dependent on `SecurityContextHolder` JWT principal.

- `GET /internal/agent/snapshot`: returns session-scoped allowed image IDs, current annotations, reviewed items (`duration_ms: null` if `<= 0`), `positive_durations_ms`, and pre-execution `snapshot_hash`.
- `POST /internal/agent/trace`: validates callback scope (`image_id` in grant scope, `session_id` matches grant), records real tool traces in `AgentTraceStore`, stores trusted tool results/proposals in bounded `AgentCallbackStore`, and persists validated `suggest_correction` proposals bound to the focused pre-execution capability grant.

## Python Loopback Adapter HTTP Endpoints (`127.0.0.1:8765`)

Authenticated via constant-time `X-Adapter-Key` (`503` if unconfigured, `403` if invalid). Refuses non-loopback bind.

- `GET /health`: returns queue readiness (`queue_loaded`, `schema_version`, `total_queue_images`, `tools`).
- `POST /execute`: enforces payload limit (1 MB), concurrency semaphore (`429 adapter_busy`), valid `context_token`, permits boolean `reviewed` filter only on `audit_dataset` while rejecting model-supplied review records and untrusted scope arguments, and executes deterministic tools.

## Evaluation (USER or ADMIN, no review session)

- `POST /api/v1/agent/evaluation/chat`: `{ "message": "Duyệt 20% bắt được bao nhiêu lỗi?", "history_request_ids": [] }`. Same response and shared execution path as session chat: message/history limits, semaphore, redaction, tool evidence, auditing and error mapping. History is limited to the authenticated user and sentinel session `0`.
- `GET /api/v1/agent/evaluation/overview`: deterministic adapter calls, no Hermes. Separate keys `overview`, `recall`, `error_types`, `economics`, `audit`, `pilot`; each contains the corresponding tool result. A failed part has its own unavailable/insufficient status and does not discard other parts. Bounded by the same semaphore.
- `GET /api/v1/agent/evaluation/report`: deterministic `evaluation_report` result with `report_markdown`, `pending_sections`, `file_name` for a browser UTF-8 Markdown download. Does not write a server report file.
- `POST /api/v1/agent/feedback` also accepts `session_id: 0` for USER/ADMIN only when `request_id` belongs to that user in `agent_audit` with session `0`; otherwise 404. Existing session feedback and session chat remain reviewer-only.
- Evaluation grants use `session_id=0`, no images and snapshot `{"scope":"evaluation"}`. Internal trace accepts only `evaluation_results`, `economic_tradeoff`, `audit_progress`, `pilot_progress`, `evaluation_report`; it never persists proposals. No database schema changes.

The `audit` overview part includes `error_images`, `error_total`, `critical_images` and `primary_type_counts` for each complete sheet only after both reviewer sheets have 250 valid rows, including consensus when complete. Use the neutral wording “hai phiếu TV5 và TV1 nhóm đã chốt”, without claiming who scored or how. Complete consensus provides real-error image recall@20%, image lift, event recall@20% and the image-level KPI flags `kpi_real_recall20_ge_40pct` and `kpi_real_lift20_ge_2x`; event recall must never determine the image KPI. The page, report and fallback show consensus error images/total and format percentages to two decimals, comparing image with image and event with event. They retain the bias warning from ranking labels containing planted errors. Report next steps follow `next_step`; complete consensus is never called missing, while truly missing consensus still blocks real-error metrics without estimation.

Accept proposal only: `POST /api/v1/agent/proposals/{id}/accept` accepts `{ "session_id": 5, "duration_ms": 12000 }`. Duration is optional, 0–86400000 ms, and the saved duration is `max(existing, supplied)`. Workspace supplies its rounded elapsed duration only for the currently open proposal image. Reject, apply and cancel bodies are unchanged.
