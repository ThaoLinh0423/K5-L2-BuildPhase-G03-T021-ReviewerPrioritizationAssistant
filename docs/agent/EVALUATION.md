# T021 Quality Agent Evaluation Protocol & Script

## Separation of Metrics and Evidence

This repository strictly separates three categories of evidence:

1. **Deterministic Tool & Security Evaluation (`src/agent/evaluate.py`)**:
   - Runs 30 explicit cases across three labeled suites:
     - `real_queue_smoke` (18 cases on real `data/queue.json`, 6655 images, 172971 boxes, without inventing review durations or human-confirmed errors against real frames).
     - `security_and_validation` (9 cases: path traversal, prompt-injection strings, unknown box IDs, invalid budget bounds, non-finite numbers, unauthorized write tool attempt, arbitrary file path argument, malformed session ID, malformed capability token).
     - `synthetic_fixture_only` (3 cases strictly isolated to `src/agent/tests/fixtures/queue_test.json`: positive-duration median ignoring zero, synthetic review report density, optional metric calculation when truth evidence is supplied).
   - Every case enforces exact `expected_outcome` (`ok`, `insufficient_evidence`, or `rejected`), exact `expected_code` when applicable, and explicit output assertions. Unexpected `ToolInputError` fails the case.

2. **Offline Ranking Metrics (`src/agent/metrics.py` vs `results/ranking/`)**:
   - `src/agent/metrics.py` provides `recall_at_k`, `lift_at_k`, `severity_weighted_recall`, `cohens_kappa`, and `explanation_precision`.
   - Every function returns `status: "unavailable"` whenever required ground-truth or paired-rater evidence is absent.
   - Runtime agent tools NEVER read held-out injected error truth (`data/injected/*_error_truth.json`) and NEVER infer real-world Recall@k or Lift@k from injected-test outputs.

3. **Pilot and Audit**:
   - Audit uses “hai phiếu TV5 và TV1 nhóm đã chốt”, without claiming who scored or how. Pilot completion is read from the current logs.
   - **No fabricated pilot or accuracy numbers** are reported anywhere in code or docs.
   - Evaluation design:
     - Use the deterministic stratified 250-image sample in `results/audit/audit_sample_250.json`.
     - Two sheets identify errors (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`) on original labels; their adjudicated results are in the complete shared consensus sheet.
     - Three-reviewer crossover pilot comparing sequential (blind) vs prioritized overlay + shortcuts, with Luna OFF on median seconds/image, confirmed error capture, and `explanation_precision`.
     - Log helpfulness feedback from `agent_feedback` and audit trails from `agent_audit`.

## Running the Automated Evaluation Suite

```powershell
.\.venv\Scripts\python.exe src/agent/evaluate.py
```

Exit code `0` requires `status == "ok"`, `cases_failed == 0`, and `cases_executed >= 20`.

## TV5 read-only tools and evidence

The evaluation page exposes the existing TV5 summary, not injected truth. Test event Recall@20%=60.02%, Lift=3.00, Recall@30%=72.07%; at 20% the report assumptions yield 70.76% saved time and 39.98% missed events. These are lỗi cài, a performance upper bound. Event recall differs from image recall. The whole test queue has 6655 images; economics must not be presented as one reviewer's assigned range.

Audit uses hai phiếu TV5 và TV1 nhóm đã chốt on ORIGINAL BDD100K labels. Before both complete valid 250-row sheets exist, Kappa/agreement/disagreements and per-reviewer error summaries remain hidden. After that gate, each sheet exposes error images, total errors, critical images and primary-type counts; complete consensus exposes the same summaries. The current consensus has 53/250 error images and 78 errors. Real-error image Recall@20%=30.66%, image Lift=1.53, event Recall@20%=41.44%. The TV5 KPI is on images (Recall >=40%, Lift >=2) and is not met: use `kpi_real_recall20_ge_40pct` and `kpi_real_lift20_ge_2x`, never event recall. Percentages use two decimals. Queue ranks were computed on labels containing planted errors, so rank-based HT real-error recall is biased. The page, report and replies show the bias warning and compare image with image and event with event. Complete consensus is not described as missing; report pending sections then contain only pilot if its logs remain incomplete. Missing-consensus behavior remains for genuinely incomplete inputs, without estimating missing metrics. Audit status exposes issue codes without echoing judged values, and never per-image model evidence or planted-error hints.

Pilot: use `results/pilot_logs/pilot_protocol.md` and the six-session crossover assignment. Luna must stay off. Logs must belong to the assigned batches and distinct session IDs, with positive saved durations. Readable partial logs may yield provisional statistics with an explicit incomplete flag; outside-batch logs block results. Medians, p25/p75, IQR, min/max and n reuse TV5 functions. Results are initial observations with no significance claim. Economic defaults remain 10s/30s/15% until the caller explicitly supplies measured inputs.

`src/agent/tests/test_evaluation_tools.py` uses test-only synthetic audit IDs and pilot logs solely in tmp_path. It compares TV5 functions, checks independence/consensus gating, BOM/delimiter/invalid rows, absent/partial/full/zero-duration/outside-batch/traversal pilot logs, interpolation and hours, scope rejection and strict JSON. Real result files are hashed before and after all five tools. Java tests cover both roles, sentinel grants, history/feedback ownership, partial overview failure and durations; Vitest covers page/panel/store/chart/download and existing Workspace behavior.
