# URGENT STABILIZATION PLAN (Frontend + Backend + CI/CD)

Date: 2026-04-09
Scope: PremiumTTS production stability, regression prevention, CI reliability
Target: Stop user-visible regressions first, then lock quality gates in CI

## 0. Rules Of Execution

1. No broad refactors during stabilization.
2. Each fix must include a test (or explicit reason why test is impossible).
3. Fix in small batches: one symptom group per commit.
4. Keep `./scripts/safe_check.sh` green after each batch.
5. If a fix touches `app/language_detector.py`, `app/synthesis.py`, or `app/tts_service.py`, add/adjust tests first.

## 1. Priority Matrix (Do First)

P0 (Today)
- Frontend voice selector regression ("Нет голосов")
- Synthesis 500 diagnosis path (UI + backend logs + route mapping)
- Cache invalidation correctness (service worker + app bundle versioning)
- CI dependency consistency (single source for install in workflows)

P1 (Next 24h)
- Frontend interactive smoke checks (upload/counter/gear/synthesize/history)
- Backend route hardening and error mapping verification
- Coverage floor by critical modules

P2 (Next 2-3 days)
- Normalize docs and remove outdated audit claims
- Add release checklist and rollback checklist

## 2. Frontend Stabilization Plan

## 2.1 Fix and lock voice-loading path

Tasks
- Keep shared `voices` object reference stable (no reassign, mutate keys only).
- Validate `/voices` mapping contract (`voices["ru-RU"].voices`, `voices["en-US"].voices`).
- Add runtime diagnostic log at app boot:
  - app bundle version
  - loaded voices count RU/EN
  - fallback active flag

Done when
- Main selector always receives non-empty options when `/voices` is healthy.
- No "Нет голосов" under healthy API in fresh and cached sessions.

## 2.2 Service worker / cache control

Tasks
- Bump SW cache keys on each frontend hotfix.
- Keep app bundle version in `premium_index.html` synchronized with SW app shell URL.
- Add short manual recovery instructions in UI/docs:
  - hard refresh
  - unregister SW
  - clear site data

Done when
- New frontend code is loaded without manual dev intervention after deployment.

## 2.3 Interactive controls smoke suite

Mandatory controls
- upload button
- char counter
- quick settings gear/popover
- speed/emotion pills
- synth submit/cancel
- history play/download/delete

Tasks
- Add/maintain JS tests (jsdom or e2e smoke) for each control above.
- Fail CI if any smoke test fails.

Done when
- One command validates core interactivity with deterministic pass/fail.

## 3. Backend Stabilization Plan

## 3.1 Synthesis 500 triage protocol

Tasks
- Capture structured details for each 500:
  - request id / route / voice / language / output type
  - mapped error class and message
- Verify route-level exception mapping in synthesis endpoints.
- Add dedicated tests for route error branches (timeout/fs/auth/validation).

Done when
- Every observed 500 is reproducible or clearly classified.
- No unexplained generic 500 for known error classes.

## 3.2 Health and voice contract checks

Tasks
- Keep `/health` and `/voices` as contract endpoints.
- Add one contract test that validates response shape for frontend expectations.

Done when
- Contract mismatch between backend and frontend is caught by tests before merge.

## 4. CI/CD Stabilization Plan

## 4.1 Dependency install unification

Current risk
- Workflow jobs install from different requirement files and can drift.

Tasks
- Use one install command for all CI jobs:
  - `pip install -r requirements.txt -r requirements-dev.txt`
- Keep `config/requirements.txt` only if truly needed, otherwise avoid split install logic.

Done when
- All jobs run with identical dependency set.

## 4.2 Pipeline structure and gates

Recommended stages
1. Lint/format gate
2. Fast critical tests gate
3. Full regression + coverage gate

Required thresholds
- Global coverage fail-under: 75 (immediate), then raise to 80 after stability sprint.
- Critical modules target (non-blocking report first, then blocking):
  - `app/routes_synth.py` >= 90
  - `app/tts_service.py` >= 85
  - `app/config.py` >= 90
  - `app/utils.py` >= 90

Done when
- PR cannot merge with broken lint/tests.
- Coverage trend is visible and enforced progressively.

## 4.3 Suggested pytest/CI commands

Fast local gate
- `./scripts/safe_check.sh`

Full verification
- `pytest --cov=app --cov-report=term-missing`

Critical web/API subset
- `pytest -q tests/test_routes_synth.py tests/test_api.py tests/test_tts_service_unit.py`

## 5. Daily Execution Checklist (Stabilization Week)

Morning (30-45 min)
1. Run `./scripts/safe_check.sh`
2. Reproduce top user-facing bug from backlog
3. Pick one P0/P1 fix batch

During day
1. Implement minimal diff
2. Add/adjust tests
3. Re-run safety checks
4. Commit with clear scope

Evening
1. Update this plan status block
2. Note regressions caught/prevented

## 6. Status Block (Update Daily)

2026-04-09
- [x] routes_synth integration coverage raised and stabilized
- [x] voice-loading reference bug fixed in frontend state handling
- [x] SW/app bundle cache-bust applied
- [ ] synthesis 500 root-cause matrix completed
- [x] CI install commands unified across jobs
- [ ] frontend smoke suite made blocking in CI

## 7. First Three Commits To Do Next

1. `ci: unify dependency install across all workflow jobs`
2. `frontend: add runtime self-check log + cache version sync guard`
3. `tests: add blocking frontend smoke checks for critical controls`

## 8. Definition Of Stabilized State

Project is considered stabilized when all conditions are true:
- No critical UI controls regress in smoke tests.
- No unexplained 500 in synthesis flow for known scenarios.
- CI is green on lint + critical + full regression.
- Coverage threshold is enforced and trending upward.
