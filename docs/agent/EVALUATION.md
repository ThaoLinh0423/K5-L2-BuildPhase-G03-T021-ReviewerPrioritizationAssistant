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

3. **Human Pilot & Audit Evaluation Protocol (`PENDING`)**:
   - **Status**: `pending` (`pilot_completed: false`, `human_audit_ground_truth: false`).
   - **No fabricated pilot or accuracy numbers** are reported anywhere in code or docs.
   - Planned protocol when real images (`data/images/`, currently `6655/6655` present locally, not tracked in git) and reviewers are available:
     - Sample 200–300 frames from `test` split.
     - Two independent reviewers audit ground-truth errors (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`), resolve disagreements, and compute paired `cohens_kappa`.
     - Cross-over pilot comparing sequential (blind) vs prioritized + Agent assistance on median seconds/image, confirmed error capture, and `explanation_precision`.
     - Log helpfulness feedback from `agent_feedback` and audit trails from `agent_audit`.

## Running the Automated Evaluation Suite

```powershell
.\.venv\Scripts\python.exe src/agent/evaluate.py
```

Exit code `0` requires `status == "ok"`, `cases_failed == 0`, and `cases_executed >= 20`.
