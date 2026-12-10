# PersianCut AI — Team Development Workflow

This document defines how the six-person team works in parallel during the 20-day implementation cycle.

## Team ownership

| Role | Primary ownership | Main paths |
|---|---|---|
| Project Manager / Technical Lead | Architecture, contracts, prioritization, PR review, integration decisions, final acceptance | Shared contracts and repository governance |
| UI Developer | PySide6 application shell, media bin, preview UI, inspector, timeline presentation, RTL/theme | `app/ui/` |
| Media Engine Developer | FFmpeg/FFprobe adapters, probing, media operations, compositing, rendering, progress/cancel | `app/engine/` |
| Timeline & Project Developer | Track/clip/project models, editing operations, persistence, undo/redo | `app/timeline/` |
| AI Developer | Optional local analysis, subtitles, silence/scene analysis, suggestion schemas | `app/ai/` |
| QA / Integration / Release Engineer | Tests, CI, integration verification, performance checks, packaging and installer | `tests/`, `scripts/release/`, CI |

Ownership is a default boundary, not permission to change another module. Cross-boundary changes require a short coordination note in the relevant issue or PR.

## Parallel-development rules

1. All five developers work concurrently from Day 1.
2. Work is split into small vertical or module-level tasks; target one working day per task.
3. No developer waits for another module to be complete. Use agreed interfaces and test doubles/mocks.
4. Shared interfaces are agreed before implementation. Breaking an interface requires Technical Lead approval and an update to `docs/api-contracts.md`.
5. Each developer owns tests and documentation for their behavior.
6. QA participates from Day 1 and does not wait until the release phase.
7. Incomplete work stays on its feature branch. Only coherent, tested increments are merged.
8. The default branch must remain runnable. Do not push directly to `master`.

## Branch naming

Use one branch per focused task or closely related task group:

- `feature/ui-<short-name>`
- `feature/engine-<short-name>`
- `feature/timeline-<short-name>`
- `feature/ai-<short-name>`
- `test/<short-name>`
- `build/<short-name>`
- `docs/<short-name>`

Branch from the latest `master`. Rebase or merge the latest `master` into the feature branch regularly. Never force-push shared branches without explicit coordination.

## Daily operating cadence

- **Daily kickoff (10–15 min):** yesterday's result, today's deliverable, blockers, cross-module contract changes.
- **Independent implementation:** developers work in their owned paths using mocks where integrations are not ready.
- **Daily handoff:** update the GitHub issue, push a meaningful commit, and open/update a PR when the increment is reviewable.
- **Integration window:** QA checks CI and integration; Technical Lead reviews architecture/API impact.
- **Daily close:** update status, test evidence, remaining work, and blockers.

Every issue must have one accountable owner, a target day, acceptance criteria, dependencies, and a test plan. Avoid assigning multiple people as equally accountable owners.

## Pull request policy

- PR target: `master`.
- Keep PRs focused and reasonably small.
- Link the relevant issue using `Closes #<issue-number>` only when the PR fully completes it.
- Describe behavior, design decisions, affected paths, test commands/results, screenshots or sample outputs where useful, risks, and known limitations.
- Add or update tests for behavior changes.
- Do not merge with failing required checks, unresolved critical review comments, or undocumented breaking API changes.
- The Project Manager / Technical Lead approves architecture and shared-contract changes. QA verifies tests and integration. The final merge authority remains the Project Manager.
- Do not claim a feature is complete unless it is implemented and tested.

## Definition of Done

A task is done only when:
- Acceptance criteria are met.
- Tests are added/updated and pass.
- The code is formatted and understandable.
- Errors and edge cases are handled.
- Documentation or usage notes are updated where needed.
- The PR is reviewed and merged.
- The integrated application still launches and the relevant regression checks pass.

## Integration strategy

Use stable interfaces and dependency injection. UI must not invoke FFmpeg commands directly. Timeline models must not depend on Qt widgets. AI returns structured suggestions and must not mutate source media or apply destructive edits automatically. The renderer consumes a validated project/timeline representation.

When a dependency is not ready, use a small mock/fake implementing the same interface. Replace the fake with the real implementation during integration; do not duplicate business logic in the UI.

## Performance and reliability baseline

- Keep long-running work off the Qt UI thread.
- AI is optional and can be disabled without disabling manual editing/export.
- Avoid loading full-resolution media into memory unnecessarily.
- Use temporary/proxy assets only when needed and keep source files untouched.
- Handle missing FFmpeg, invalid media, unavailable models, cancellation, and disk errors gracefully.
- Validate output files after rendering.

## Communication and blockers

Raise a blocker in the related issue as soon as it prevents progress. Include what is blocked, what was attempted, and what decision/help is needed. Do not silently wait until the daily meeting.

## Release gates

- Day 10: manual-editing vertical slice demonstrated.
- Day 15: AI integration demonstrated without blocking manual workflow.
- Day 18: feature freeze; only fixes and release hardening.
- Day 19: clean Windows installation test.
- Day 20: final acceptance and release decision.
