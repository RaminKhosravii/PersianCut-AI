# PersianCut AI — 20-Day Parallel Development Plan

## Planning assumptions

- Six people total: one Project Manager / Technical Lead and five developers.
- All five developers work in parallel from Day 1.
- Day numbers are relative to the kickoff date. Calendar due dates and GitHub assignees will be added once the kickoff date and team GitHub usernames are confirmed.
- Target: a usable Windows desktop MVP and Windows installer, not a Premiere Pro replacement.
- AI is optional; manual editing and export must remain usable without AI models.
- Hardware baseline: Windows 11, 8 GB RAM, integrated graphics; prioritize CPU-first processing and responsive UI.

## Workstream owners

1. Project Manager / Technical Lead — architecture, contracts, issue planning, review, integration and final acceptance.
2. UI Developer — PySide6 interface, media bin, preview, inspector, timeline UI, RTL/theme.
3. Media Engine Developer — FFmpeg/FFprobe, media probing, clip processing, overlays, audio mix, rendering.
4. Timeline & Project Developer — models, editing operations, persistence, undo/redo.
5. AI Developer — local optional analysis, Persian subtitles, silence/scene detection, suggestions.
6. QA / Integration / Release Engineer — tests, CI, integration, performance, packaging and installer.

## Daily parallel schedule

| Day | UI Developer | Media Engine Developer | Timeline Developer | AI Developer | QA / Release |
|---|---|---|---|---|---|
| 1 | UI module boundaries and screen map | Engine interface and FFmpeg capability audit | Project/track/clip schema proposal | AI scope, resource budget and output schema | Test strategy, CI audit and packaging spike |
| 2 | Main window shell, RTL and theme tokens | FFprobe adapter and metadata model | Project, Track and Clip dataclasses/models | Whisper feasibility spike and subtitle schema | pytest setup, fixtures and CI expansion plan |
| 3 | Media bin and import interaction using fake service | Probe real media; validate codecs/metadata | Track/clip validation and serialization | Subtitle timestamp normalization and sample fixture | Unit tests for metadata, models and schemas |
| 4 | Preview panel UI using playback adapter contract | Qt/FFmpeg playback integration spike and error mapping | Add/remove/move/trim/split operations | Silence detection spike with CPU/RAM measurements | First cross-module contract/integration tests |
| 5 | Connect media bin to real import service | Thumbnail/proxy or lightweight decode strategy | Timeline command model and undo/redo foundation | Local subtitle prototype on short Persian sample | First integrated developer build and smoke report |
| 6 | Timeline visual presentation and selection | Accurate trim/transcode operation | Timeline editing behavior and edge cases | Subtitle generation with timestamps | Import/preview/timeline regression tests |
| 7 | Inspector controls and clip properties | Audio extraction/normalization primitives | Save/load .pcut with schema version | Subtitle correction/edit round-trip contract | Project persistence and malformed-input tests |
| 8 | Connect UI to timeline model | Multi-clip render graph design | Project validation and media relinking behavior | Silence suggestions as non-destructive operations | First end-to-end manual editing test |
| 9 | Overlay and audio controls UI | Text/image overlay and audio mix prototype | Timeline serialization for overlays/audio | Scene-change detection feasibility and limits | Renderer integration tests and output inspection |
| 10 | Manual editing UX polish | First full-sequence render candidate | Stable project round-trip and regression fixes | AI disabled-mode and resource safeguards | **Milestone: manual editing vertical slice acceptance** |
| 11 | AI Assistant panel and suggestion review UI | Render progress, structured logs and cancellation | AI suggestion-to-timeline adapter | Persian subtitle integration and confidence metadata | AI integration tests using deterministic fixtures |
| 12 | Subtitle editor and style controls | Renderer support for subtitle/overlay composition | Undo/redo for accepted AI suggestions | Silence detection with configurable thresholds | Subtitle and suggestion workflow tests |
| 13 | Meme browser/category UI | Multi-track audio/video composition improvements | Meme/overlay clip model and persistence | Meme asset tagging and rule-based matching | Mixed-media integration and invalid asset tests |
| 14 | Responsive states, errors and empty states | Output validation, codec/container checks | Project migration/versioning and recovery tests | Scene/meme suggestions exposed as optional proposals | Performance/memory profiling on target hardware |
| 15 | Integrated UI refinement | Renderer correctness and failure-path fixes | Timeline edge-case fixes | AI integration demo; document model/resource requirements | **Milestone: AI-assisted workflow acceptance** |
| 16 | Accessibility, RTL and usability fixes | Render reliability and cancellation fixes | Project integrity and autosave/recovery checks | AI fallback/disable behavior and model download UX | Full regression suite and critical/high bug triage |
| 17 | UI freeze candidate and release settings | Stable release render profile | Final project schema compatibility check | AI optional dependency isolation and license inventory | Installer candidate and clean-machine packaging test |
| 18 | Feature freeze; only fixes | Feature freeze; only fixes | Feature freeze; only fixes | Feature freeze; only fixes | Release regression, dependency/license audit |
| 19 | Final UI smoke fixes | Final output validation | Final save/load smoke test | AI optional install/disable test | Clean Windows install, uninstall and upgrade test |
| 20 | Final acceptance support | Final acceptance support | Final acceptance support | Final acceptance support | Final report, checksums and release artifacts |

## Milestones and exit criteria

### Day 4 — Architecture and contracts approved
- Module ownership and public interfaces documented.
- Test strategy and CI baseline ready.
- Developers can work independently with mocks.

### Day 10 — Manual editing vertical slice
- Import media and read metadata.
- Preview playback works for supported formats.
- Basic timeline operations work.
- Project save/load works.
- Basic multi-clip render path is demonstrated.
- AI can be disabled without affecting manual workflow.

### Day 15 — AI-assisted workflow
- At least one real AI capability works end-to-end (preferred: Persian subtitles).
- Suggestions are reviewable and editable.
- AI does not modify source media or destructively edit the timeline.

### Day 18 — Feature freeze
- No new features.
- Critical/high defects prioritized.
- Release candidate scope fixed.

### Day 19 — Installer candidate
- Install and launch on a clean Windows environment without requiring system Python.
- Dependencies and FFmpeg distribution are documented and legally reviewed.
- Manual workflow and output validation pass.

### Day 20 — Final release decision
- All release-blocking acceptance tests pass.
- Known limitations are documented.
- Source, installer, checksums, release notes and test report are ready.

## MVP acceptance checklist

- [ ] Windows installer works on a clean Windows 10/11 64-bit machine.
- [ ] User can import supported video/audio/image assets.
- [ ] Metadata is displayed accurately.
- [ ] Preview playback works.
- [ ] Timeline supports multiple tracks and basic move/trim/split/delete operations.
- [ ] Project can be saved, closed and reopened with state intact.
- [ ] Text/image overlays and basic audio mixing render correctly.
- [ ] MP4 H.264/AAC export works and output is validated.
- [ ] Progress, logs, errors and cancellation behave correctly.
- [ ] At least one useful AI feature is available optionally.
- [ ] AI suggestions remain editable and require user approval where destructive.
- [ ] App remains usable when AI is disabled or unavailable.
- [ ] Automated tests and manual Windows smoke tests pass.
- [ ] Third-party notices and known limitations are included.

## Scope control

If schedule pressure occurs, defer advanced semantic gameplay understanding, fully automatic meme timing, complex transitions, heavy AI models and advanced color grading. Do not sacrifice stable import, preview, timeline, save/load, export, or installer quality to add speculative AI features.
