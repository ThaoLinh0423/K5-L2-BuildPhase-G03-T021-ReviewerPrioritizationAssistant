# T021 MCP Tools Reference

Implemented in `src/agent/mcp_server.py` (FastMCP stdio transport) backed by deterministic business logic in `src/agent/tools.py` and scoped context resolution in `src/agent/context.py`.

## Security Contract

- **Web mode (default, `T021_STANDALONE_DEMO=0`)**: Every MCP tool requires an opaque Java-issued `context_token` (`[A-Za-z0-9_-]{24,128}`). Allowed image IDs, current annotations, review statuses, positive review durations, and queue metadata are fetched exclusively from fixed loopback `T021_INTERNAL_URL/internal/agent/snapshot` using `T021_INTERNAL_KEY`.
- **Untrusted arguments blocked**: MCP tools do NOT accept `session_id`, `user_id`, `total_images`, `reviewed`, `reviewed_image_ids`, `reviewed_durations_ms`, URLs, or file paths.
- **Standalone local demo scope**: Only enabled when `T021_STANDALONE_DEMO=1` AND `T021_INTERNAL_URL` is empty AND `context_token="demo-local-scope"`. Capped to 20 frames (`scope="demo"`, `review_status_available=false`).
- **Provenance**: All 5 tools include a `provenance` object documenting `dataset`, `split`, `schema_version`, `queue_digest`, `scope`, `scope_size`, `data_source`, `context_source`, `truth_source: "none"`, and `human_audit_ground_truth: false`.

## Approved Tools (Exact 5-Tool Allowlist)

### 1. `explain_risk(context_token, image_id, box_id=None)`
- Validates `image_id` and optional `box_id` within session scope.
- Returns existing `risk_score`, `safety_score`, `calibrated_probability` (`null` in current queue), candidate/original/suspected box counts, computed IoU and aspect ratio from normalized coordinates, source distinction (`original` / `predicted` / `both`), and explicit limitations (no SHAP or causal claims).

### 2. `audit_dataset(context_token, class_name=None, statuses=None, reviewed=None, sort_by="risk", limit=20)`
- Filters within session scope by class (`original` or `predicted` category), status (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`, `OK`), and trusted reviewed status (`true`/`false`).
- Returns `insufficient_evidence` (`review_status_unavailable`) if `reviewed` filter is requested without trusted review status.
- Distinguishes `candidate_box_count`, `original_annotation_count`, `suspected_box_count`, `confirmed_error_count` (`null` unless trusted session reviews exist), and `truth_status: "unavailable"`.

### 3. `optimize_budget(context_token, percent=None, budget_minutes=None, max_images=None, seconds_per_image=None, class_name=None, statuses=None, exclude_reviewed=False, sort_by="risk")`
- Supports `percent` (5–50), `budget_minutes` (0.5–1440), `max_images` (>=1), class/status filters, `exclude_reviewed`, and `risk`/`safety` sorting.
- Computes effective seconds/image from strictly positive trusted session review durations (`median_reviewed_duration`), otherwise reviewer-supplied `seconds_per_image`. Never invents default review time; returns `insufficient_evidence` (`missing_time_assumption`) when `budget_minutes` lacks timing input.
- Returns the **full non-truncated** `selected_image_ids` list (`len(selected_image_ids) == selected_count`, `truncated: false`).

### 4. `suggest_correction(context_token, image_id, box_id)`
- Advisory only; never writes annotations.
- Maps `MISSING -> ADD_BOX`, `EXTRA -> REMOVE_BOX`, `CLASS -> CHANGE_CLASS`, `LOOSE -> EDIT_BOX`, `OK -> NONE`.
- Emits deterministic `base_hash`, model evidence, proposed normalized label, and provenance. Java independently validates candidate identity, action match, bounds, and pre-execution snapshot hash before storing a `PENDING` proposal.

### 5. `generate_report(context_token, budget_percent=None)`
- Reads session identity, scope size, and review records solely from Java snapshot.
- Returns `insufficient_evidence` (`review_status_unavailable`) when review status is unknown rather than fabricating `0` progress.
- Excludes zero durations (`0 ms`) from `median_duration_ms`.
- Marks `ranking_metrics` as `unavailable` (`no_human_audited_ground_truth`).
