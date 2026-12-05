---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 1.5: Silently log adapter and core failures instead of showing errors to the user

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want the app to never interrupt me with error popups,
so that a failed conversion attempt (e.g. a missing system tool) doesn't get in my way — while still leaving a trace I can check later if something seems off.

## Acceptance Criteria

1. **Given** an adapter failure occurs (e.g. `xclip` or `xdotool` is missing, times out, or the selection is non-text), **when** the failure happens, **then** it is caught at the adapter boundary and written as a JSON Lines entry to the local log file, and nothing is shown to the user. [NFR6]
2. **Given** an unexpected error occurs inside the core conversion logic, **when** it happens, **then** it is caught by the orchestrator and logged the same way, never crashing the app or surfacing to the UI. [NFR6]

## Design decisions (resolved here so implementation has no open questions)

**Scope is exactly the hotkey-trigger flow (`on_hotkey_triggered`/`make_guarded_trigger`), not `main()`'s startup wiring.** AC 1's examples (`xclip`/`xdotool` missing, timeout, non-text selection) and AC 2 ("core conversion logic") are both about failures during an actual conversion attempt, matching Architecture AD-7's own phrasing ("adapter exceptions... caught at the adapter boundary; core/ exceptions... caught by app.py around the conversion call"). `main()`'s own startup sequence (`X11SessionDetector().detect()`, `LocalConfigStore.load_substitution_table(...)`, `hotkey_listener.start(...)`) is a separate, still-open gap (see `deferred-work.md`'s Story 1.4 review item) — do not wrap `main()` in this story; there's no clear graceful-degradation story for "the app can't even start" that the PRD or Architecture defines, and folding it in here would be scope creep beyond both ACs' literal wording.

**Three separate catch boundaries inside `on_hotkey_triggered`, not one broad catch.** AD-7 describes two distinct catch sites (adapter boundary, conversion call) precisely so a log entry can attribute *which* component failed. Rewrite `on_hotkey_triggered` with three sequential `try`/`except Exception`/`log_failure(...)`/`return` blocks — around `selection_reader.read()` (component `"selection_reader"`), around `convert_text(...)` (component `"core"`), and around `text_injector.inject(...)` (component `"text_injector"`). Each catch returns immediately — no further steps are attempted after a failure (e.g. a failed read never reaches conversion or injection).

**`make_guarded_trigger`'s existing outer `except Exception: pass` becomes a last-resort backstop that also logs.** After the change above, `on_hotkey_triggered` itself should never let an exception escape under any of the three known failure modes — the outer catch (added during Story 1.1's review specifically to satisfy AD-7 ahead of this story) now exists only for genuinely unforeseen failures (e.g. a bug in `on_hotkey_triggered`'s own control flow). Keep the lock-release/`finally` behavior exactly as-is; just add `log_failure("app", error)` inside the `except` block before falling through.

**New shared module: `puntoieshruk/failure_log.py`, exposing `log_failure(component: str, error: Exception) -> None`.** Not under `core/` (writing to a file is an OS operation, forbidden there by AD-1) and not a new port (Architecture AD-2 fixes the port set at five, and JSON-Lines-to-a-local-file behaves identically regardless of session type, so it isn't a session-swappable capability like the five OS-facing ports — it's cross-cutting infrastructure `app.py` calls directly, same shape as how `core/conversion.py` is called directly rather than through a port). Top-level module, sibling to `app.py`, matching the "single shared logger" language in Architecture's Consistency Conventions table.

**Log entry schema is exactly the three fields Architecture pins**: `{"timestamp": ..., "adapter": ..., "error": ...}` — one JSON object per line (JSON Lines). `timestamp` is `datetime.now(timezone.utc).isoformat()`. `adapter` is the `component` string passed in (`"selection_reader"`, `"text_injector"`, `"core"`, or `"app"` for the backstop) — using the literal key name `adapter` even for the `"core"`/`"app"` cases keeps the on-disk schema exactly what Architecture specifies, rather than inventing a fourth field or a different key name. `error` is `f"{type(error).__name__}: {error}"` — preserves the exception type without adding a field the schema doesn't define.

**Log path**: `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log`, with the standard XDG fallback (`$HOME/.local/state`) when the env var is unset — matches the Architecture's own Runtime Layout table exactly. No existing code in this project resolves `$XDG_STATE_HOME` yet (`LocalConfigStore` currently takes a `tables_dir: Path` passed in directly, not an XDG-resolved one) — this story is the first to add XDG resolution, so there's no existing helper to reuse; write it fresh in `failure_log.py`.

**Rotation via stdlib `logging.handlers.RotatingFileHandler`** (`maxBytes=1_000_000`, `backupCount=3` — Architecture requires "rotating," not specific thresholds; these are reasonable hobby-scope defaults, not something to treat as an open question). No new dependency — `logging` is stdlib.

**Testability requires per-path logger caching, not a single module-level singleton created once.** A naive "configure one logger at import time" design would permanently bind the `RotatingFileHandler` to whichever path was resolved on the *first* call in the test process — later tests that `monkeypatch` `XDG_STATE_HOME` to a different `tmp_path` would silently write to the wrong (first-resolved) location, or not be isolated from each other. Instead, cache loggers in a module-level `dict[str, logging.Logger]` keyed by the *resolved path string*: the first call for a given path creates and caches a logger with one attached handler (`logger.propagate = False`, formatter `"%(message)s"` so only the raw JSON line is written, no logging-module prefix); every later call for that same path reuses the cached logger (no duplicate handlers, no duplicate lines); a call with a *different* resolved path (as happens across tests using different `tmp_path`s) gets its own independent logger. Production always resolves to the same real path, so this collapses to "configured exactly once" there — the caching-by-path is purely what makes the test suite isolated without needing shared test fixtures or reset plumbing.

**Log directory creation**: `log_path.parent.mkdir(parents=True, exist_ok=True)` before attaching the handler — otherwise `RotatingFileHandler` raises `FileNotFoundError` on first use under a fresh `$XDG_STATE_HOME`, which would defeat the entire "never crash" purpose of this story. Do not add a nested try/except around `log_failure()` itself to guard against *this* failing — if creating a directory under the user's own XDG state home fails, there's nothing sensible left to do, and if `log_failure()` did somehow raise, it would still propagate into `make_guarded_trigger`'s outer `except Exception: pass`, which already swallows it. Adding a second layer of defense here is speculative complexity for a failure mode with no realistic trigger in this project's hobby scope — don't build it.

## Tasks / Subtasks

- [x] Task 1: Create the shared failure-logging module (AC: 1, 2)
  - [x] `puntoieshruk/failure_log.py`: `_resolve_log_path() -> Path` (XDG_STATE_HOME with fallback, per Design decisions); a module-level `dict[str, logging.Logger]` cache and a `_get_logger(log_path: Path) -> logging.Logger` helper that creates-and-caches a logger with one `RotatingFileHandler` (`maxBytes=1_000_000`, `backupCount=3`, formatter `"%(message)s"`, `propagate = False`) on first use per resolved path, creating the parent directory first; `log_failure(component: str, error: Exception) -> None` that builds the three-field JSON Lines entry and writes it via `_get_logger(_resolve_log_path()).error(...)`.
- [x] Task 2: Rewrite `on_hotkey_triggered` with three attributed catch boundaries (AC: 1, 2)
  - [x] Wrap `selection_reader.read()` in `try`/`except Exception as error: log_failure("selection_reader", error); return`.
  - [x] Wrap `convert_text(...)` in `try`/`except Exception as error: log_failure("core", error); return`.
  - [x] Wrap `text_injector.inject(...)` in `try`/`except Exception as error: log_failure("text_injector", error); return`.
  - [x] Preserve the existing `if selected_text is None: return` no-op path (AC 4 from Story 1.1) exactly as-is — it is not a failure and must not be logged.
- [x] Task 3: Make `make_guarded_trigger`'s outer catch also log (AC: 1, 2)
  - [x] Add `log_failure("app", error)` inside the existing `except Exception:` block in `_on_trigger`, before the `finally: lock.release()`. Keep every other line of `make_guarded_trigger` unchanged (re-entrancy guard, lock release timing).
- [x] Task 4: Tests for `failure_log.py` (AC: 1, 2)
  - [x] Using `monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))` for full isolation from the real user's log file: `log_failure(...)` writes exactly one JSON Lines entry with exactly the three keys `timestamp`, `adapter`, `error`; the `adapter` value matches the `component` argument; the `error` value contains the exception's type name and message; the log directory and file are created if they don't exist; two calls to `log_failure(...)` append two lines, not overwrite; two calls resolving to the *same* path do not attach duplicate handlers (no duplicated lines per call).
- [x] Task 5: Tests for the three `on_hotkey_triggered` catch boundaries and the `make_guarded_trigger` backstop (AC: 1, 2)
  - [x] In `tests/test_app.py`, `monkeypatch.setattr(puntoieshruk.app, "log_failure", MagicMock())` (or equivalent) to assert call arguments without touching the real filesystem, consistent with this test file's existing SelectionReader/TextInjector-mocked style.
  - [x] `selection_reader.read()` raising → `log_failure` called with `("selection_reader", <the exception>)`; `text_injector.inject` never called; no exception propagates out of `on_hotkey_triggered`.
  - [x] `convert_text(...)` raising (monkeypatch `puntoieshruk.app.convert_text` to raise) → `log_failure` called with `("core", <the exception>)`; `text_injector.inject` never called.
  - [x] `text_injector.inject(...)` raising → `log_failure` called with `("text_injector", <the exception>)`; no exception propagates.
  - [x] A genuinely unexpected exception inside `on_hotkey_triggered` itself (e.g. monkeypatch `puntoieshruk.app.on_hotkey_triggered` to raise directly) reaching `make_guarded_trigger`'s outer catch → `log_failure` called with `("app", <the exception>)`; the lock is still released afterward (existing Story 1.1 test already covers lock release — extend it to also assert the logging call, or add a sibling test).
- [x] Task 6: Extend the Manual Verification Checklist (AC: 1, 2)
  - [x] Add a step confirming a real log write against the actual `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log` path (not a mocked/tmp_path one) — this needs no live X11 interaction or keystroke injection (unlike Stories 1.1–1.4's checklist items), so it can be executed directly as part of this story's own implementation, not deferred pending user go-ahead: call `on_hotkey_triggered` with a reader mock that raises, inspect the real log file, confirm one well-formed JSON Lines entry appears.
- [x] Task 7: Run the full test suite and confirm no regressions (AC: 1, 2)
  - [x] `pytest` must be 100% green, including every existing Story 1.1–1.4 test unmodified.

## Dev Notes

### Architecture Compliance

- **AD-7 (silent failures, logged locally):** This story's entire purpose. Adapter exceptions caught at the adapter boundary (Task 2's three wraps), core exceptions caught by `app.py` around the conversion call (Task 2's middle wrap), both writing to the same local rotating log file, nothing ever raised to the UI. [Source: ARCHITECTURE-SPINE.md#AD-7]
- **Consistency Conventions (log format):** JSON Lines, one `{timestamp, adapter, error}` object per line, written via a single shared logger — no adapter prints or writes output directly. This story's adapters (`X11SelectionReader`, `X11TextInjector`, etc.) are unchanged — they still just `raise` on failure (Architecture AD-10); only `app.py` calls `failure_log.log_failure`, never the adapters themselves. [Source: ARCHITECTURE-SPINE.md#Consistency Conventions]
- **AD-1 (core has zero OS/Qt dependency):** `failure_log.py` lives outside `core/` — it does filesystem I/O, which `core/` may never do. `core/conversion.py` itself is unmodified by this story. [Source: ARCHITECTURE-SPINE.md#AD-1]
- **AD-2 (fixed port set):** `failure_log.py` is deliberately *not* a sixth port — see Design decisions above for why logging isn't a session-swappable capability. [Source: ARCHITECTURE-SPINE.md#AD-2]
- **AD-10 (port absence/failure contract):** Unchanged by this story — adapters still raise on failure; this story only adds what `app.py` does with that raised exception once it reaches the orchestrator. [Source: ARCHITECTURE-SPINE.md#AD-10]

### What this story resolves from `deferred-work.md`

- Story 1.3's deferred item "Partial injection on mid-segment `xdotool`/`setxkbmap` failure is now reachable per-segment and untested, with no user feedback per AD-7's silent-failure design" — the "no user feedback" half is resolved by this story: once `text_injector.inject()` raises after a partial per-segment injection, `on_hotkey_triggered`'s new `text_injector` catch logs it, giving the user-story's own promised "trace I can check later." The underlying fact that partial injection is *possible* is unchanged (inherent to per-segment injection, not something this story fixes or was asked to fix) — only the "untested, no feedback" complaint is addressed. Mark this resolved in `deferred-work.md` once Task 2/3 land.
- Story 1.4's deferred item "`SessionType.X11` detected but real adapter startup fails... uncaught exception crashes the process" is explicitly **not** resolved by this story — see Design decisions above on why `main()`'s startup sequence is out of scope here. Leave it as-is in `deferred-work.md`, still open.

### Library / Framework Requirements

None beyond stdlib. `logging` (including `logging.handlers.RotatingFileHandler`) and `json` are both stdlib — no new dependency, no `pyproject.toml` change.

### File Structure Requirements

New file plus one existing-file update:

```
puntoieshruk/
  failure_log.py          # NEW: log_failure(component, error) + XDG-path resolution + per-path logger cache
  app.py                  # UPDATE: on_hotkey_triggered gets 3 attributed catch boundaries; make_guarded_trigger's
                           # outer catch also logs
tests/
  test_failure_log.py     # NEW
  test_app.py             # UPDATE: new failure-boundary tests added
```

### Testing Standards Summary

Same as Stories 1.1–1.4: pytest via `.venv/bin/python -m pytest tests/ -q`. 81/81 tests passing before this story starts. Everything is unit-testable without a display server: `failure_log.py`'s tests use `tmp_path` + `monkeypatch.setenv("XDG_STATE_HOME", ...)` for real-file isolation (same pattern Story 1.4 used for `XDG_SESSION_TYPE`); `app.py`'s tests mock `log_failure` itself, consistent with `tests/test_app.py`'s existing SelectionReader/TextInjector-mocked philosophy.

### Manual Verification Checklist (extends Stories 1.1–1.4's)

15. Call `on_hotkey_triggered` with a `SelectionReader` mock whose `.read()` raises, against the real (unmocked) `$XDG_STATE_HOME`. **Expected:** returns normally (no exception propagates), and exactly one well-formed JSON Lines entry — `{"timestamp": ..., "adapter": "selection_reader", "error": "RuntimeError: ..."}` — appears in `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log`. **Result:** executed during this story's implementation; confirmed. Also surfaced and fixed a real test-isolation bug in the process — two pre-existing `tests/test_app.py` tests (`test_exception_in_conversion_is_swallowed_not_propagated`, `test_lock_is_released_even_after_an_exception`) didn't mock `log_failure` and were silently writing to the developer's real log file on every test run; fixed with an autouse `_no_real_log_writes` fixture in that file.

### Previous Story Intelligence (Stories 1.1–1.4)

- Story 1.1's code review added `make_guarded_trigger`'s outer `except Exception: pass` specifically as a stand-in for this story: "Story 1.5 adds structured logging for the caught-exception path — this catch exists now to satisfy Architecture AD-7... which the Dev Notes already committed to." This story is that promised follow-up.
- `LocalConfigStore` (Story 1.1) does **not** currently resolve any XDG path — it takes `tables_dir: Path` passed in directly from `app.py`'s `_TABLES_DIR = Path(__file__).resolve().parent / "tables"` (the package-shipped default, not a user config directory). There is no existing XDG-resolution helper anywhere in this codebase to reuse; `failure_log.py`'s `_resolve_log_path()` is the first.
- Story 1.4 established the `monkeypatch.setenv(...)`/`monkeypatch.delenv(...)` pattern for environment-variable-dependent adapters (`X11SessionDetector`) — reuse the same pattern for `XDG_STATE_HOME` here.
- Dev environment: git repository exists; Stories 1.1–1.4 all committed. `.venv` holds `pytest`/`pynput`. This is a real X11 session (irrelevant to this story — nothing here needs a display).

### References

- [Source: prd.md#NFR6] — "Adapter/core failures are never surfaced to the user (no error dialogs/notifications) but are logged locally for developer debugging, in JSON Lines format." The PRD requirement this story satisfies.
- [Source: ARCHITECTURE-SPINE.md#AD-7] — binding invariant this story implements.
- [Source: ARCHITECTURE-SPINE.md#Consistency Conventions] — pinned log format (`{timestamp, adapter, error}` JSON Lines, single shared logger) and runtime layout (`$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log`).
- [Source: ARCHITECTURE-SPINE.md#AD-1, AD-2, AD-10] — why `failure_log.py` isn't in `core/` and isn't a sixth port; adapter raise-on-failure contract is unchanged.
- [Source: epics.md#Story 1.5] — original story definition this file was built from.
- [Source: _bmad-output/implementation-artifacts/deferred-work.md] — the two Story 1.5-relevant deferred items addressed in "What this story resolves" above.
- [Source: puntoieshruk/app.py] — read completely before starting; this story rewrites `on_hotkey_triggered` and touches `make_guarded_trigger`.
- [Source: puntoieshruk/adapters/local/config_store.py] — confirms no existing XDG-path-resolution helper to reuse.

## Open Questions

None. Rotation thresholds (`maxBytes`/`backupCount`) are resolved as reasonable hobby-scope defaults above, not left for the dev agent to guess; the `main()`-startup-failure scope boundary is explicitly resolved (out of scope) rather than left ambiguous.

## Dev Agent Record

### Agent Model Used

Claude Sonnet 5 (claude-sonnet-5)

### Debug Log References

- Task 6's manual verification surfaced a real test-isolation bug: two pre-existing `tests/test_app.py` tests (`test_exception_in_conversion_is_swallowed_not_propagated`, `test_lock_is_released_even_after_an_exception`) never mocked `log_failure` and, after Tasks 2/3 wired the real `failure_log.log_failure` into `on_hotkey_triggered`/`make_guarded_trigger`, were silently writing to the developer's real `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log` on every test run. Fixed by adding an autouse `_no_real_log_writes` fixture to `tests/test_app.py` that mocks `log_failure` by default for every test in the file; the 4 tests that specifically assert `log_failure`'s call arguments re-patch it locally, which takes precedence within that test. Cleaned up the accidentally-created real log directory (confirmed via file birth-time that it did not exist before this story's work) before finishing.
- All other red-phase tests failed with the expected `ModuleNotFoundError`/`AttributeError` before each corresponding implementation step; all green-phase runs passed on first try afterward.

### Completion Notes List

- Added `puntoieshruk/failure_log.py`: `log_failure(component, error)` writes one JSON Lines entry (`{timestamp, adapter, error}`, matching Architecture's Consistency Conventions exactly) to `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log` (XDG fallback: `~/.local/state`) via a `RotatingFileHandler` (1MB, 3 backups). Loggers are cached per resolved path (not a single global singleton) specifically so tests using different `tmp_path`s stay isolated from each other and from production.
- Rewrote `on_hotkey_triggered` with three sequential, independently-attributed catch boundaries — `selection_reader.read()` → `"selection_reader"`, `convert_text(...)` → `"core"`, `text_injector.inject(...)` → `"text_injector"` — each returning immediately on failure, satisfying AC 1 and AC 2 exactly as Architecture AD-7 describes (two distinct catch sites: adapter boundary, conversion call).
- `make_guarded_trigger`'s existing outer `except Exception: pass` (added during Story 1.1's review as an explicit stand-in for this story) now also logs, under component `"app"`, as a last-resort backstop for failures `on_hotkey_triggered`'s own three catches don't anticipate.
- Scope was deliberately kept to the hotkey-trigger flow only — `main()`'s startup wiring (`SessionDetector.detect()`, `ConfigStore.load_substitution_table(...)`, `hotkey_listener.start(...)`) is unmodified and remains a separate, still-open gap (Story 1.4's deferred item), per this story's own Design decisions.
- Resolves the "no user feedback" half of Story 1.3's deferred item on partial mid-segment injection failures — a trace now exists in the log once `text_injector.inject()` raises, even though the underlying partial-injection possibility itself is unchanged (never something this story was asked to fix).
- Manually verified against the real (unmocked) `$XDG_STATE_HOME` path, not just `tmp_path` — confirmed a well-formed single JSON Lines entry, correctly attributed. This check also caught and fixed the test-isolation bug described above.
- 91/91 tests passing (81 from Stories 1.1–1.4 + 6 `failure_log.py` tests + 4 new `app.py` failure-boundary tests), zero regressions.

### File List

**Source:**

- `puntoieshruk/failure_log.py` (new — `log_failure`, XDG-path resolution, per-path logger cache)
- `puntoieshruk/app.py` (modified — `on_hotkey_triggered` rewritten with 3 attributed catch boundaries; `make_guarded_trigger`'s backstop now logs)

**Tests:**

- `tests/test_failure_log.py` (new)
- `tests/test_app.py` (modified — added `_no_real_log_writes` autouse fixture; 3 new `TestOnHotkeyTriggered` failure-boundary tests; 1 new `TestMakeGuardedTrigger` backstop-logging test)

Code review additionally touched:

- `puntoieshruk/failure_log.py` (modified — `log_failure()`'s body wrapped in `try/except Exception: pass` so a secondary logging failure can never escape)
- `puntoieshruk/app.py` (modified — removed a dead trailing `return` in `on_hotkey_triggered`)
- `tests/test_failure_log.py` (modified — tightened one weak substring assertion to an exact match; added `TestLogFailureXdgFallback` covering the unset-`XDG_STATE_HOME` fallback path)

### Change Log

- 2026-08-11: Implemented Story 1.5 — added `failure_log.py` (JSON Lines, rotating file handler, per-path logger caching for test isolation) and rewired `on_hotkey_triggered`/`make_guarded_trigger` with four attributed catch points (`selection_reader`, `core`, `text_injector`, `app` backstop). Found and fixed a real test-isolation bug during manual verification (two pre-existing tests were silently writing to the developer's real log file). 91/91 tests passing. Status → review.
- 2026-08-11: Code review (Blind Hunter + Edge Case Hunter + Acceptance Auditor). All three layers independently converged on the same core finding: `log_failure()` could itself raise, and — because Task 3 changed the backstop from a bare `pass` to also calling `log_failure` — a secondary logging failure was no longer safely swallowed, directly risking this story's "never crash the app" purpose. Acceptance Auditor found this as the diff's only spec-consistency issue (the Design decisions' stated rationale for skipping a guard was stale relative to Task 3's own change); found zero AC violations otherwise. 0 decision-needed, 4 patch, 2 defer, 7 dismissed. Patches applied: wrapped `log_failure()` in `try/except Exception: pass`; added a test for the unset-`XDG_STATE_HOME` fallback path; tightened a weak substring assertion to an exact match; removed a dead trailing `return`. 92/92 tests passing. Status → done.

### Review Findings

- [x] [Review][Patch] `log_failure()` can itself raise (directory creation, handler construction, or a broken exception `__str__`), contradicting its "never raises" docstring — and the backstop in `make_guarded_trigger` no longer safely swallows a secondary failure there since Task 3 made it also call `log_failure`, risking exactly the "never crash the app" guarantee this story exists to provide [puntoieshruk/failure_log.py]
- [x] [Review][Patch] `_resolve_log_path()`'s `$HOME/.local/state` fallback branch (when `XDG_STATE_HOME` is unset) is never exercised by any test [tests/test_failure_log.py]
- [x] [Review][Patch] `test_error_field_contains_exception_type_and_message` uses weak substring assertions that wouldn't catch a format regression [tests/test_failure_log.py]
- [x] [Review][Patch] Dead trailing `return` at the end of `on_hotkey_triggered`'s third `except` block [puntoieshruk/app.py]
- [x] [Review][Defer] Unguarded race on the `_loggers` cache dict — concurrent calls resolving to the same not-yet-cached path could each attach a duplicate handler [puntoieshruk/failure_log.py] — deferred, unreachable today (only one re-entrancy-locked thread ever calls `log_failure`); revisit once Epic 2 adds real multi-threading
- [x] [Review][Defer] `_resolve_log_path()`'s XDG-fallback logic is private and will need to be duplicated by Story 2.7's single-instance lock file (same `$XDG_STATE_HOME` resolution) [puntoieshruk/failure_log.py] — deferred, premature to extract a shared helper for one current caller
