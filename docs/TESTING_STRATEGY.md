# PersianCut AI — Testing Strategy

**Status:** Contributor guidance for the current development stage  
**Scope:** Automated tests, integration checks, and manual Windows validation  
**Audience:** Project maintainers and contributors

This document defines how changes should be validated before they are proposed for integration. It distinguishes checks that exist in the current repository snapshot from validation that is required as the application grows.

## 1. Testing principles

1. Test observable behavior, not private implementation details.
2. Keep domain and application tests independent of Qt, FFmpeg, and the network whenever practical.
3. Make tests deterministic: use fixed inputs, controlled clocks, temporary directories, and fakes for external processes.
4. Test failure paths as deliberately as success paths.
5. Do not claim a feature is validated by syntax checks alone.
6. Keep the normal test suite suitable for contributor machines with Windows and modest hardware (the current target baseline is 8 GB RAM and integrated graphics).
7. Never use a user's personal media, credentials, or private project files as committed test fixtures.

## 2. Validation layers

| Layer | Purpose | External dependencies | Expected use |
|---|---|---|---|
| Static / syntax | Catch syntax and import-time problems | Python | Every change |
| Unit | Verify one class, function, or domain rule | None where practical | Every behavior change |
| Contract | Verify interchangeable adapters and DTO boundaries | Fakes; no real media process | Changes to module boundaries |
| Integration | Verify collaboration between persistence, application services, and media adapters | Temporary files; optional FFmpeg | Changes crossing module boundaries |
| GUI smoke | Verify critical user workflows and visible error states | Windows, Qt, test assets | UI changes and release candidates |
| Release validation | Verify packaging, installation, upgrade, and uninstall | Clean Windows environment | Before publishing an installer |

A passing lower layer does not replace a higher layer when the change affects that higher layer.

## 3. Current repository baseline

The current README describes a small automated test suite and a syntax-validation workflow. The following commands are the documented baseline; they do not prove that the full GUI or media pipeline works:

**PowerShell — run the current test suite**

```powershell
python -m unittest discover -s tests -v
```

**PowerShell — compile Python modules**

```powershell
python -m compileall -q .
```

Run both from the repository root with the intended virtual environment activated. Record the Python version and command output when reporting validation.

As new test layers are implemented, update this section and the CI workflow so the documented commands match the repository's actual test layout. Do not add a command here before its runner, dependencies, and expected behavior exist.

## 4. Unit-test expectations

Prioritize deterministic tests for:

- Domain validation, identifiers, timestamps, and media/track compatibility.
- Frame and timebase conversion, including fractional frame rates.
- Timeline operations and boundary conditions (zero, minimum, maximum, and invalid ranges).
- Project serialization, schema-version handling, and migration behavior.
- Atomic persistence behavior, including failed writes and preservation of the previous valid file.
- Render-plan construction and validation, without invoking FFmpeg.
- Process-state transitions, progress reporting, cancellation, and error mapping.

Tests should assert meaningful outcomes and error types/messages where those are part of the public contract. Avoid brittle assertions against incidental formatting or internal call order.

## 5. Fakes, fixtures, and external processes

- Use small synthetic fixtures instead of large gameplay recordings.
- Keep fixture licensing and provenance clear; do not commit copyrighted or personal media without permission.
- Use temporary directories for files created during tests and clean them up reliably.
- Fake FFprobe/FFmpeg adapters for unit and contract tests. A unit test should not depend on FFmpeg being installed on the machine.
- For subprocess tests, use a controlled test executable or a narrowly scoped fake runner; never rely on a user's global PATH or network state.
- When testing real FFmpeg behavior, mark it as an integration test and skip with a clear reason if the executable or required codec is unavailable.
- Include paths containing spaces and non-ASCII characters in filesystem-related tests.

## 6. Windows and GUI smoke checklist

Run the relevant subset after changes to the desktop application:

- [ ] Application starts from a clean virtual environment.
- [ ] Missing optional dependencies produce a clear, actionable message.
- [ ] A supported media file can be imported; invalid and missing paths fail safely.
- [ ] Long-running work does not freeze the Qt interface.
- [ ] Progress, logs, completion, failure, and cancellation states are distinguishable.
- [ ] Saving and reopening a project preserves the documented project state.
- [ ] A failed or cancelled operation does not leave an apparently successful output.
- [ ] Existing destination files are not overwritten without explicit user consent.
- [ ] The application remains usable when optional AI components are unavailable.
- [ ] The application does not upload source media unless a separately documented, user-approved feature explicitly requires it.

Not every item is implemented in the current development snapshot. Mark an item **Not applicable** only when the changed feature does not touch that workflow; mark unimplemented product capabilities as **Not yet implemented**, not as passed.

## 7. Media and render validation

When a change affects media processing or rendering, validate the output independently of the process exit code:

1. Confirm the output exists and is non-empty.
2. Probe the output and verify expected streams, codecs, dimensions, frame rate, and duration within the feature's documented tolerance.
3. Check that the output can be decoded or played by an independent tool.
4. Confirm cancellation and failure paths do not publish a partial file as a successful final output.
5. Verify source files remain unchanged.

Use tiny, deterministic test assets for routine integration checks. Reserve long or high-resolution gameplay media for manual performance testing.

## 8. CI and pull-request evidence

Every pull request should state:

- What behavior or documentation changed.
- Which commands were run and whether they passed.
- Which tests were added or updated.
- Which manual checks were performed, if applicable.
- Known limitations, skipped checks, and the reason they were skipped.
- Risks to compatibility, project files, or user data.

CI should run the repository's supported automated checks on pull requests. A green CI result is evidence only for the checks actually configured; it is not a substitute for Windows GUI, real-media, or installer testing.

## 9. Test-data and security rules

- Never commit API keys, access tokens, personal paths, private recordings, or real user project files.
- Treat media metadata, filenames, subtitle text, and project files as untrusted input.
- Tests must not invoke shell commands with interpolated user-controlled strings.
- Use temporary output locations and ensure cleanup occurs even when assertions fail.
- Do not disable security checks or weaken branch protections to make a test pass.

## 10. Updating this strategy

When a new subsystem or test runner is introduced, update this document in the same pull request. Include the exact command, required dependencies, expected runtime, and whether it is suitable for CI. Keep the "Current repository baseline" section factual: move a check from planned to current only after it is implemented and verified.
