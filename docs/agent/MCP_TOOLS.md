# T021 MCP Tools Reference

Implemented in `src/agent/mcp_server.py` (FastMCP stdio transport) backed by deterministic business logic in `src/agent/tools.py` and scoped context resolution in `src/agent/context.py`.

## Security Contract

- **Web mode (default, `T021_STANDALONE_DEMO=0`)**: Every MCP tool requires an opaque Java-issued `context_token` (`[A-Za-z0-9_-]{24,128}`). Allowed image IDs, current annotations, review statuses, positive review durations, and queue metadata are fetched exclusively from fixed loopback `T021_INTERNAL_URL/internal/agent/snapshot` using `T021_INTERNAL_KEY`.
- **Untrusted arguments blocked**: MCP tools do NOT accept `session_id`, `user_id`, `total_images`, `reviewed`, `reviewed_image_ids`, `reviewed_durations_ms`, URLs, or file paths.
- **Standalone local demo scope**: Only enabled when `T021_STANDALONE_DEMO=1` AND `T021_INTERNAL_URL` is empty AND `context_token="demo-local-scope"`. Capped to 20 frames (`scope="demo"`, `review_status_available=false`).
- **Provenance**: The 5 session tools include a `provenance` object documenting `dataset`, `split`, `schema_version`, `queue_digest`, `scope`, `scope_size`, `data_source`, `context_source`, `truth_source: "none"`, and `human_audit_ground_truth: false`.

## Approved Tools (Exact 10-Tool Allowlist)

### 1. `explain_risk(context_token, image_id, box_id=None)`
- Validates `image_id` and optional `box_id` within session scope.
- Returns existing `risk_score`, `safety_score`, `calibrated_probability` (`null` in current queue), candidate/original/suspected box counts, computed IoU and aspect ratio from normalized coordinates, source distinction (`original` / `predicted` / `both`), and explicit limitations (no SHAP or causal claims).
- Adds whole-image `open_suspected_box_count`, `addressed_box_count`, `open_status_counts`, `open_class_counts` and `open_priority_counts`, even for a single-box request. Priorities use `priority_thresholds` (`high >= 0.5`, `medium >= 0.1`, otherwise low); `suspected_box_count` still includes all queue mismatches.
- Each box includes `review_state` (`open`, `addressed`, `ok`), `priority` and `current_label`. Saved labels detect additions (including overlapping manual labels), removals, category changes and geometry edits. `annotations_source` identifies saved session labels or queue originals; `image_review_status` reports saved review state when available. Unsaved edits are invisible.
- Shows at most five boxes, with open suspects first, then addressed and OK boxes, ordered by probability within each group. `shown_box_count` and `boxes_truncated` expose omitted open suspects. Image requests also include up to 40 compact `other_open_boxes` and `other_open_boxes_truncated`.

### 2. `audit_dataset(context_token, class_name=None, statuses=None, reviewed=None, sort_by="risk", limit=20)`
- Filters within session scope by class (`original` or `predicted` category), status (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`, `OK`), and trusted reviewed status (`true`/`false`).
- Returns `insufficient_evidence` (`review_status_unavailable`) if `reviewed` filter is requested without trusted review status.
- Distinguishes `candidate_box_count`, `original_annotation_count`, `suspected_box_count`, `confirmed_error_count` (`null` unless trusted session reviews exist), and `truth_status: "unavailable"`.
- Class/status filters rank images by the strongest matching box (probability for risk, probability times impact for safety), with session order breaking ties. Unfiltered calls retain image-score order. `ordered_by` identifies the ordering; `priority_counts` and `priority_thresholds` summarize matching non-OK boxes. Rows include `max_error_probability`, `top_box_id`, `high_priority_boxes` and trusted `reviewed` state (otherwise null).

### 3. `optimize_budget(context_token, percent=None, budget_minutes=None, max_images=None, seconds_per_image=None, class_name=None, statuses=None, exclude_reviewed=False, sort_by="risk")`
- Supports `percent` (5–50), `budget_minutes` (0.5–1440), `max_images` (>=1), class/status filters, `exclude_reviewed`, and `risk`/`safety` sorting.
- Reviewer-supplied `seconds_per_image` takes precedence (`reviewer_seconds_per_image`); otherwise uses the median of strictly positive trusted session review durations (`median_reviewed_duration`). Always reports `median_reviewed_ms` and `observed_duration_count` separately. Never invents default review time; returns `insufficient_evidence` (`missing_time_assumption`) when `budget_minutes` lacks timing input.
- Returns the **full non-truncated** `selected_image_ids` list (`len(selected_image_ids) == selected_count`, `truncated: false`).

### 4. `suggest_correction(context_token, image_id, box_id)`
- Advisory only; never writes annotations.
- Maps `MISSING -> ADD_BOX`, `EXTRA -> REMOVE_BOX`, `CLASS -> CHANGE_CLASS`, `LOOSE -> EDIT_BOX`, `OK -> NONE`.
- Emits deterministic `base_hash`, model evidence, proposed normalized label, and provenance. Java independently validates candidate identity, action match, bounds, and pre-execution snapshot hash before storing a `PENDING` proposal.
- Returns `proposal_already_present` when a saved addition already exists or the current category/geometry already matches the proposal. Other CLASS/LOOSE edits preserve current geometry/category respectively.
- Correction cards may target any box of the focused image, without requiring a selected box. Other images must be opened first. Acceptance checks an image-wide snapshot covering queue version, image ID, review status, labels and confirmed errors, then advances pending cards for different boxes of the same image, session, reviewer and queue version only from the verified snapshot; same-box cards, older snapshots and outside edits still return `proposal_stale`. Repeated callback proposal IDs appear only once.

### 5. `generate_report(context_token, budget_percent=None)`
- Reads session identity, scope size, and review records solely from Java snapshot.
- Returns `insufficient_evidence` (`review_status_unavailable`) when review status is unknown rather than fabricating `0` progress.
- Excludes zero durations (`0 ms`) from `median_duration_ms`.
- Marks `ranking_metrics` as `unavailable` (`no_human_audited_ground_truth`).

### 6. `evaluation_results(context_token, topic="overview")`
Read-only summary of `results/evaluation/test_evaluation_summary.json`. Topics: overview, recall, error_types, safety, explanation, leakage. Five methods at 10/20/30/50%, separate event/image recall, percentages rounded to two decimals and lifts to two decimals. No per-image test examples or truth files are returned. Evidence scope is `injected_errors_upper_bound` (lỗi cài, giới hạn trên).

### 7. `economic_tradeoff(context_token, budget_percent=None, budget_hours=None, ranking="risk", image_count=None, error_rate_percent=None, seconds_clean=None, seconds_error=None)`
Use for caught/missed errors, hours and savings over the whole 6655-image test queue, never a reviewer's task range. Reuses TV5 `compute_economic_table` with event recall. Defaults: N=6655, p=15%, clean=10s, error=30s; each assumption has its source. Pilot values are never selected automatically. At most one budget: percent 1–100, hours >0–10000. Image count is an integer 1–1000000, error rate .1–100%, seconds >0–3600. Hours use bisection; unmeasured budgets use linear interpolation through 0/10/20/30/50/100 and set `recall_interpolated`. No budget returns only the 10/20/30/50/100 table.

### 8. `audit_progress(context_token, disagreement_limit=20)`
Reads stratified sample metadata and the TV5/TV1/consensus CSVs. UTF-8 BOM is accepted; semicolon delimiters return `unsupported_format`. Returns completed/remaining out of 250, and at most 30 invalid-row entries with blind order and issue code only. Kappa, agreement and disagreements stay hidden until both independent reviewer files have all 250 valid rows. Real-error metrics require the complete consensus too. Never exposes a sampled image's model score, rank, tier or reason. Audit on ORIGINAL BDD100K labels, never this web queue. Evidence scope: `real_errors_audit`.

Only after both reviewer sheets are complete and valid, each complete sheet (including consensus) returns `error_images`, `error_total`, `critical_images` and `primary_type_counts`. Refer neutrally to hai phiếu TV5 và TV1 nhóm đã chốt, without claiming who scored or how. Complete consensus returns real-error image recall@20%, image lift and event recall@20%; report the consensus error images/total too. Judge the image KPI (Recall >=40%, Lift >=2) only from `kpi_real_recall20_ge_40pct` and `kpi_real_lift20_ge_2x`, never event recall. Percentages have two decimals. Without complete consensus, retain the missing-data gate and never estimate that rate. Ranks were computed on planted-error labels, which biases rank-based real-error recall; the warning accompanies the evidence and report.

### 9. `pilot_progress(context_token)`
Reads the 3-reviewer, 2×30-image crossover design and six log files (manifest or assignment defaults). Paths must resolve within `results/pilot_logs`. Reports missing images, saved zero durations, outside-batch images and duplicate session IDs without revealing per-image injected-error flags. Once six files are readable, reuses TV5 parsing/statistics in a locked temporary output directory. Partial images are explicitly warned; outside-batch logs or duplicated sessions block results. Evidence scope: `pilot_observation`. Luna stays OFF during pilot; no statistical significance claims.

### 10. `evaluation_report(context_token)`
Deterministic Vietnamese Markdown for eight TV5 sections. Numbers come from the preceding tools; missing evidence has a concrete next step in `pending_sections`. Lỗi cài (upper bound) and lỗi thật appear in separate columns. Returns `report_markdown` and `file_name=bao-cao-tv5-nhap.md`; does not save it. Summarize briefly in chat and use the download button. Slides and demos are excluded.

### Evaluation capability
Java snapshot `{"scope":"evaluation"}` creates an empty image scope and permits ONLY the five evaluation tools (`session_required` otherwise). Normal sessions may call all ten. Every evaluation result includes status, tool, evidence_scope and limitations; missing/corrupt files return `insufficient_evidence` with a code; dependency import failure returns `unavailable/evaluation_dependencies_missing`. Strict JSON contains no NaN/Infinity. `T021_RESULTS_DIR` is operator configuration, never a model argument. The module never writes under results or reads injected truth.
