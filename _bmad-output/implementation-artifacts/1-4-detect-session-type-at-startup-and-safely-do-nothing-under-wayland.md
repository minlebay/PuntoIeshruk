---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 1.4: Detect session type at startup and safely do nothing under Wayland

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want the app to not crash or misbehave if I'm ever on a Wayland session,
so that it's safe to have installed regardless of which session type I'm using today.

## Acceptance Criteria

1. **Given** the app is starting up, **when** it initializes, **then** it detects whether the active session is X11 or Wayland exactly once. [FR-5]
2. **Given** the detected session is Wayland, **when** the user selects text and presses the hotkey, **then** no action is taken — no crash, no error dialog, no partial conversion attempt — and no notification or feedback of any kind is shown about the no-op. [FR-6]
3. **Given** the detected session is X11, **when** the app runs, **then** all behavior from Stories 1.1–1.3 applies normally. [FR-5, FR-6]

## Design decisions (resolved here so implementation has no open questions)

**Detection mechanism: `XDG_SESSION_TYPE` environment variable.** This is the standard, portable Linux desktop-session indicator — set by `systemd-logind`/`pam_systemd` and read identically by every major desktop environment's own session-aware tooling (KDE's SDDM sets it the same way GNOME's GDM does). No new dependency, no subprocess spawn needed (unlike every other adapter this project has built so far) — just `os.environ.get("XDG_SESSION_TYPE")`. This is stable, non-version-dependent OS behavior, not a library API that could have "latest version" drift to research.

**`SessionType` is a strict binary (`X11` / `WAYLAND`), matching the PRD Glossary's own definition** ("Session Type — Whether the active desktop session is X11 or Wayland") and both ACs 2/3's wording. **Any `XDG_SESSION_TYPE` value other than exactly `"x11"` (case-insensitive) — including `"wayland"`, `"tty"`, `"mir"`, `"unspecified"`, or the variable being entirely unset — maps to `SessionType.WAYLAND`.** This is a deliberate fail-safe default, not an oversight: the real question this port answers is "is it safe to wire the real X11 adapters," and only a positive, unambiguous `"x11"` match justifies that. Do not add a third enum value or attempt to distinguish "unknown" from "confirmed Wayland" — NFR5 only requires the app not crash or misbehave when it *isn't* X11, and treating anything unconfirmed as the safe (no-op) branch satisfies that without adding a distinction nothing in the PRD or ACs asks for.

**`os.environ.get(...)` cannot raise** — there is nothing here for AD-7's catch-and-log discipline to apply to. Do not wrap the environment read in a try/except; that would be defending against a failure mode that doesn't exist.

**Architecture AD-4's "one wiring decision" is `app.py` calling `SessionDetector.detect()` exactly once and using the result to pick one of two adapter sets — nothing else branches on session type.** Concretely: extract a pure `select_io_adapters(session_type: SessionType) -> tuple[SelectionReader, TextInjector, HotkeyListener]` function in `app.py` (same pattern as Story 1.1's `make_guarded_trigger` extraction — keeps the wiring decision unit-testable without a live X11/Wayland session or running `main()`'s infinite loop). `main()` then does `session_type = X11SessionDetector().detect()` once, stores it in a local variable, and passes that single value into `select_io_adapters()`. No other function calls `.detect()` again.

**`ConfigStore` is NOT session-gated.** AD-4's rule names exactly three ports to gate — `HotkeyListener`, `SelectionReader`, `TextInjector` — `ConfigStore` is deliberately absent from that list ("tray + Settings UI still run normally" on Wayland). `LocalConfigStore` stays wired unconditionally in both branches of `main()`; only `select_io_adapters()`'s three return values change based on session type.

**`NoopHotkeyListener.start()`/`.rebind()` must do nothing at all — no `pynput` call, no subprocess.** pynput's global-hotkey backend is X11-specific and not reliably usable under Wayland; the no-op adapter's entire purpose is to avoid ever touching it, not to attempt registration and swallow a failure. `NoopSelectionReader.read()` always returns `None` (consistent with Architecture AD-10's "no active selection" contract) and `NoopTextInjector.inject(text)` does nothing and never raises — both exist only to satisfy the port interface; in practice neither is ever called, since `NoopHotkeyListener` never fires a callback.

## Tasks / Subtasks

- [x] Task 1: Add the `SessionDetector` port (AC: 1)
  - [x] Create `ports/session_detector.py`: a `SessionType` enum (`X11`, `WAYLAND` — see Design decisions above) and a `SessionDetector` ABC with one abstract method, `detect(self) -> SessionType`. This is the fifth and final port completing Architecture AD-2's fixed set (`SelectionReader`, `TextInjector`, `HotkeyListener`, `SessionDetector`, `ConfigStore`).
- [x] Task 2: Implement the `X11SessionDetector` adapter (AC: 1, 3)
  - [x] `adapters/x11/session_detector.py`: `detect()` reads `XDG_SESSION_TYPE` via `os.environ.get(...)`, lowercases/strips it, returns `SessionType.X11` only on an exact `"x11"` match, `SessionType.WAYLAND` for everything else (see Design decisions above — do not special-case unset/unrecognized values differently).
- [x] Task 3: Implement the no-op adapter set (AC: 2)
  - [x] `adapters/noop/__init__.py` — empty, matching the existing `adapters/x11/__init__.py`/`adapters/local/__init__.py` convention.
  - [x] `adapters/noop/selection_reader.py`: `NoopSelectionReader(SelectionReader)` — `read()` always returns `None`, no subprocess, no state.
  - [x] `adapters/noop/text_injector.py`: `NoopTextInjector(TextInjector)` — `inject(text)` does nothing and never raises, no subprocess.
  - [x] `adapters/noop/hotkey_listener.py`: `NoopHotkeyListener(HotkeyListener)` — `start(combo, on_trigger)` and `rebind(combo)` both do nothing; **must not call `pynput` or spawn any subprocess** (see Design decisions above).
- [x] Task 4: Wire session-gated adapter selection into `app.py` (AC: 1, 2, 3)
  - [x] Add `select_io_adapters(session_type: SessionType) -> tuple[SelectionReader, TextInjector, HotkeyListener]`: returns the three `X11*` instances for `SessionType.X11`, the three `Noop*` instances otherwise. Pure function, no I/O of its own.
  - [x] Update `main()`: call `X11SessionDetector().detect()` exactly once into a local variable, pass it to `select_io_adapters()` to obtain `selection_reader`/`text_injector`/`hotkey_listener`, then continue exactly as before (load the Substitution Table via `LocalConfigStore`, unconditionally; build the guarded trigger; call `hotkey_listener.start(...)`; block in the same `while True: time.sleep(3600)` loop — unchanged in both branches, since `NoopHotkeyListener.start()` safely does nothing rather than needing a different blocking strategy).
  - [x] Remove the module docstring's Story 1.1-era note that session detection doesn't exist yet — replace with a short note that `SessionType.WAYLAND` wiring is a safe no-op, and real Wayland *support* (vs. safe inaction) remains out of scope (PRD §5 Non-Goals).
- [x] Task 5: Tests (AC: 1, 2, 3)
  - [x] `tests/adapters/x11/test_session_detector.py`: `monkeypatch` `os.environ` — `"x11"` and `"X11"` (case-insensitivity) → `SessionType.X11`; `"wayland"` → `SessionType.WAYLAND`; the variable unset entirely → `SessionType.WAYLAND`; an unrecognized value (e.g. `"tty"`) → `SessionType.WAYLAND`.
  - [x] `tests/adapters/noop/__init__.py` (empty) + `test_selection_reader.py`, `test_text_injector.py`, `test_hotkey_listener.py`: `NoopSelectionReader().read() is None`; `NoopTextInjector().inject(text)` doesn't raise for representative inputs (empty string, Cyrillic, mixed); `NoopHotkeyListener().start(combo, callback)` and `.rebind(combo)` don't raise and never invoke `callback`.
  - [x] `tests/test_app.py`: unit tests for `select_io_adapters()` — `SessionType.X11` → returns instances of `X11SelectionReader`/`X11TextInjector`/`X11HotkeyListener`; `SessionType.WAYLAND` → returns instances of the three `Noop*` classes.
- [x] Task 6: Extend the Manual Verification Checklist (AC: 1, 3)
  - [x] Add a step: on this dev machine's real X11 session, confirm `X11SessionDetector().detect()` returns `SessionType.X11` (e.g. via a quick REPL check or temporary print) and that Stories 1.1–1.3's hotkey behavior is otherwise unaffected by this story's changes.
  - [x] Note explicitly: live Wayland verification is not possible on this X11-only dev machine — covered by Task 5's mocked-environment unit tests instead. This is a known, accepted gap (matches PRD NFR5's "should," not "must," priority for Wayland), not something this story needs to solve.
- [x] Task 7: Run the full test suite and confirm no regressions (AC: 1, 2, 3)
  - [x] `pytest` must be 100% green, including every existing Story 1.1–1.3 test unmodified.

## Dev Notes

### Architecture Compliance

- **AD-2 (fixed port set):** `SessionDetector` is the fifth and final port defined by this story, completing the set `SelectionReader`, `TextInjector`, `HotkeyListener`, `SessionDetector`, `ConfigStore`. No sixth port, no direct adapter call from `app.py` bypassing it. [Source: ARCHITECTURE-SPINE.md#AD-2]
- **AD-4 (session-gated wiring via no-op adapters, not branching):** This story's entire purpose. `app.py` calls `SessionDetector` exactly once at startup; on non-X11, it wires no-op stubs for `HotkeyListener`, `SelectionReader`, `TextInjector` only — `ConfigStore` is unaffected. No other code anywhere branches on session type. No-op stubs live in `adapters/noop/`, implementing the same ports as `adapters/x11/` — never inlined ad hoc in `app.py`. [Source: ARCHITECTURE-SPINE.md#AD-4]
- **AD-1 (core has zero OS/Qt dependency):** Unaffected — this story touches no files under `core/`. [Source: ARCHITECTURE-SPINE.md#AD-1]
- **AD-7 (silent failures, logged locally):** Nothing in this story's new code can fail in a way this applies to — see "Design decisions" above on why the environment read needs no try/except. Story 1.5 (not this one) builds the actual logging path for adapter/core failures elsewhere in the app. [Source: ARCHITECTURE-SPINE.md#AD-7]
- **AD-10 (port absence/failure contract):** `NoopSelectionReader.read()` returning `None` is consistent with "no active selection," even though the underlying reason (no real reader wired) differs from Story 1.1's "nothing highlighted" case — callers can't tell the difference and don't need to. [Source: ARCHITECTURE-SPINE.md#AD-10]

### Why session detection wasn't built in Story 1.1

`app.py`'s current module docstring says exactly this: "Story 1.1 scope: X11-only, no session detection yet — Story 1.4 adds the `SessionDetector` gate around this same wiring; building it now would be work Story 1.4 has to touch again as forward-guessing." This story is that promised follow-up — confirmed independently in Story 1.1's own Dev Notes ("`SessionDetector` is Story 1.4's to add") and Architecture Compliance section (AD-2: "Only the four ports this story needs are created now... `SessionDetector` is Story 1.4's to add").

### Library / Framework Requirements

None beyond what Stories 1.1–1.3 already established. No new dependency — `os.environ` is stdlib.

### File Structure Requirements

New files only; no existing adapter files change (only `app.py`'s wiring):

```
puntoieshruk/
  ports/
    session_detector.py        # NEW: SessionType enum + SessionDetector ABC
  adapters/
    x11/
      session_detector.py      # NEW: XDG_SESSION_TYPE-based real detector
    noop/                      # NEW package
      __init__.py
      selection_reader.py      # NEW: NoopSelectionReader
      text_injector.py         # NEW: NoopTextInjector
      hotkey_listener.py       # NEW: NoopHotkeyListener
  app.py                       # UPDATE: session-gated wiring (AD-4) via select_io_adapters()
tests/
  adapters/
    x11/
      test_session_detector.py # NEW
    noop/                      # NEW package
      __init__.py
      test_selection_reader.py # NEW
      test_text_injector.py    # NEW
      test_hotkey_listener.py  # NEW
  test_app.py                  # UPDATE: select_io_adapters() tests added
```

### Testing Standards Summary

Same as Stories 1.1–1.3: pytest via `.venv/bin/python -m pytest tests/ -q`. 66/66 tests passing before this story starts. Everything in this story is unit-testable without a display server — `os.environ` is trivially monkeypatchable, and the no-op adapters and `select_io_adapters()` require no subprocess or X11 session at all. The one thing genuinely untestable in automation is confirming detection against a *real* Wayland session (this dev machine only has X11) — covered by Task 6's Manual Verification Checklist note, not a gap this story's automated suite needs to paper over.

### Manual Verification Checklist (extends Stories 1.1–1.3's)

13. On this dev machine's real X11 session, run `X11SessionDetector().detect()` directly. **Expected:** returns `SessionType.X11`. **Result:** executed during this story's implementation — `XDG_SESSION_TYPE=x11` in the environment, `detect()` returned `SessionType.X11` as expected. This check involves no keystroke injection (unlike Stories 1.1–1.3's checklist items), so it was safe to run directly rather than deferred pending user go-ahead.
14. Live Wayland verification (`XDG_SESSION_TYPE=wayland` on a real Wayland session) is not possible on this X11-only dev machine — covered by Task 5's mocked-environment unit tests instead. Known, accepted gap; not blocking (PRD NFR5 treats Wayland as a "should," not a "must," for v1).

### Previous Story Intelligence (Stories 1.1–1.3)

- Story 1.1's `app.py` was deliberately left without session detection specifically so this story wouldn't have to un-do forward-guessed code — its module docstring and Dev Notes both point directly at this story. Read `app.py` in full before editing; the wiring this story changes is exactly `main()`'s adapter construction block, nothing else.
- Story 1.1 established the pattern this story reuses for `select_io_adapters()`: extracting a small pure function out of `main()` (there, `make_guarded_trigger`) so wiring logic is unit-testable without running the real infinite event loop. `main()` itself has never been unit-tested in this project and this story should not attempt to start (existing precedent, not a gap to fix here).
- Story 1.1's deferred finding "no preflight check for missing xclip/xdotool/setxkbmap binaries" is sidestepped entirely on the Wayland branch by this story — the no-op adapters never call any of those binaries, so their absence can never matter when `SessionType.WAYLAND` is wired. Worth noting in Completion Notes if it comes up; not a code change.
- Story 1.1's deferred finding "`HotkeyListener.start()` called twice would leak the prior listener" remains true and still unreached: exactly one of `X11HotkeyListener` or `NoopHotkeyListener` is constructed and started per run, never both.
- Dev environment: git repository now exists (Story 1.3 was committed as `339a0a5`); `.venv` holds `pytest`/`pynput`. This is an X11 session — real Wayland testing isn't available here (see Task 6).

### References

- [Source: prd.md#FR-5, FR-6] — the PRD requirements this story satisfies.
- [Source: prd.md#Glossary "Session Type"] — binary X11/Wayland definition this story's `SessionType` enum mirrors exactly.
- [Source: prd.md#§5 Non-Goals] — "Full Wayland functionality — v1 only detects Wayland and no-ops (FR-6); real Wayland support is future work" — scope boundary for this story.
- [Source: ARCHITECTURE-SPINE.md#AD-2, AD-4, AD-7, AD-10] — binding invariants.
- [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map] — "4.2 Session-Aware Operation (FR-5–FR-6) | `app.py`, `ports/session_detector.py`, `adapters/noop/` | AD-4, AD-9".
- [Source: epics.md#Story 1.4] — original story definition this file was built from.
- [Source: puntoieshruk/app.py] — read completely before starting; this story rewrites its adapter-construction wiring and module docstring.
- [Source: puntoieshruk/ports/selection_reader.py, text_injector.py, hotkey_listener.py] — existing port ABC style `SessionDetector` must match.
- [Source: puntoieshruk/adapters/x11/hotkey_listener.py, selection_reader.py] — existing X11 adapter conventions (naming, docstring style, no CLIPBOARD).

## Open Questions

None. The one genuinely ambiguous design point — how to classify an unset or unrecognized `XDG_SESSION_TYPE` value — is resolved above (fail-safe default to `SessionType.WAYLAND`; no third enum value).

## Dev Agent Record

### Agent Model Used

Claude Sonnet 5 (claude-sonnet-5)

### Debug Log References

None — no failures encountered. Every red-phase test failed with the expected `ModuleNotFoundError`/`ImportError` (module didn't exist yet) before implementation, and every green-phase run passed on first try after implementation.

### Completion Notes List

- Added `SessionDetector` as the fifth and final port (`ports/session_detector.py`), completing Architecture AD-2's fixed set. `SessionType` is a strict X11/WAYLAND binary per the PRD Glossary.
- `X11SessionDetector` reads `XDG_SESSION_TYPE` via `os.environ.get(...)` — no subprocess, unlike every other adapter in this project. Only an exact (case-insensitive) `"x11"` match returns `SessionType.X11`; anything else (unset, `"wayland"`, `"tty"`, `"mir"`, ...) is the fail-safe `SessionType.WAYLAND` default, exactly as decided in the story's Design decisions.
- Implemented the full no-op adapter set (`adapters/noop/`): `NoopSelectionReader.read()` always returns `None`; `NoopTextInjector.inject()` does nothing and never raises; `NoopHotkeyListener.start()`/`.rebind()` do nothing and never touch `pynput` — under Wayland, nothing is ever listening, so the hotkey genuinely does nothing rather than a swallowed registration failure.
- Rewired `app.py`: extracted a pure `select_io_adapters(session_type) -> tuple[SelectionReader, TextInjector, HotkeyListener]` (same extraction pattern as Story 1.1's `make_guarded_trigger`, keeping the wiring decision unit-testable without running `main()`'s infinite loop). `main()` now calls `X11SessionDetector().detect()` exactly once and passes the result straight through. `ConfigStore`/table loading stays unconditional, matching AD-4's exact three-port gating list. Updated the module docstring to drop the Story 1.1-era "session detection doesn't exist yet" note.
- Manually verified against this dev machine's real X11 session (not just mocked): `X11SessionDetector().detect()` returns `SessionType.X11` as expected, confirming the detection mechanism works end-to-end, not just against a monkeypatched environment. Live Wayland verification remains out of reach on this X11-only machine — accepted gap per Task 6, covered by mocked-environment unit tests instead.
- 80/80 tests passing (66 from Stories 1.1–1.3 + 14 new: 5 session detector, 7 no-op adapter, 2 `select_io_adapters`), zero regressions.

### File List

**Source:**

- `puntoieshruk/ports/session_detector.py` (new — `SessionType` enum + `SessionDetector` ABC)
- `puntoieshruk/adapters/x11/session_detector.py` (new — `X11SessionDetector`)
- `puntoieshruk/adapters/noop/__init__.py` (new, empty)
- `puntoieshruk/adapters/noop/selection_reader.py` (new — `NoopSelectionReader`)
- `puntoieshruk/adapters/noop/text_injector.py` (new — `NoopTextInjector`)
- `puntoieshruk/adapters/noop/hotkey_listener.py` (new — `NoopHotkeyListener`)
- `puntoieshruk/app.py` (modified — added `select_io_adapters()`; `main()` now session-gates wiring; module docstring updated)

**Tests:**

- `tests/adapters/x11/test_session_detector.py` (new)
- `tests/adapters/noop/__init__.py` (new, empty)
- `tests/adapters/noop/test_selection_reader.py` (new)
- `tests/adapters/noop/test_text_injector.py` (new)
- `tests/adapters/noop/test_hotkey_listener.py` (new)
- `tests/test_app.py` (modified — added `TestSelectIoAdapters` with 2 tests, plus the corresponding imports)

Code review additionally touched:

- `puntoieshruk/adapters/x11/session_detector.py` (modified — added a comment flagging the unset-`XDG_SESSION_TYPE`-on-real-X11 false-negative as a known debugging gotcha)
- `tests/adapters/x11/test_session_detector.py` (modified — added a combined whitespace+case test)
- `tests/adapters/noop/test_hotkey_listener.py` (modified — extended the rebind test to also assert the callback is never invoked)

### Change Log

- 2026-08-10: Implemented Story 1.4 — added the `SessionDetector` port (5th and final port, Architecture AD-2), the `X11SessionDetector` adapter (`XDG_SESSION_TYPE`-based, fail-safe default to Wayland), the full no-op adapter set, and session-gated wiring in `app.py` via `select_io_adapters()` (Architecture AD-4). Verified detection against this machine's real X11 session, not just mocked. 80/80 tests passing. Status → review.
- 2026-08-10: Code review (Blind Hunter + Edge Case Hunter + Acceptance Auditor). Acceptance Auditor found zero AC violations — diff faithfully matches spec intent, including every Design decision (fail-safe default, `ConfigStore` not gated, no third `SessionType` value). 0 decision-needed, 3 patch, 3 defer, 7 dismissed (mostly gaps already covered by existing tests transitively, or already-approved scope boundaries stated in the story's own Dev Notes). Patches applied: a combined whitespace+case test for `X11SessionDetector`; a comment flagging the unset-env-var-on-real-X11 false-negative as a known debugging gotcha; extended `NoopHotkeyListener`'s rebind test to also assert the callback is never invoked. 81/81 tests passing. Status → done.

### Review Findings

- [x] [Review][Patch] `X11SessionDetector.detect()` has no test combining whitespace and case together (e.g. `"  X11\n"`), despite the docstring claiming both normalizations [tests/adapters/x11/test_session_detector.py]
- [x] [Review][Patch] Fail-safe default (unset `XDG_SESSION_TYPE` → `WAYLAND`) has a real false-negative surface for legitimate non-systemd/minimal-WM X11 sessions, with no in-code comment flagging it as a known debugging gotcha [puntoieshruk/adapters/x11/session_detector.py]
- [x] [Review][Patch] `NoopHotkeyListener`'s "never invokes callback" guarantee isn't verified after `rebind()` is called, only after `start()` [tests/adapters/noop/test_hotkey_listener.py]
- [x] [Review][Defer] `rebind()` contract diverges between `X11HotkeyListener` (raises if called before `start()`) and `NoopHotkeyListener` (silently succeeds) [puntoieshruk/adapters/noop/hotkey_listener.py, puntoieshruk/adapters/x11/hotkey_listener.py] — deferred, `NoopHotkeyListener`'s "do nothing at all" behavior is this story's own deliberate Design decision; only relevant once Story 2.5 wires up live `rebind()` from Settings
- [x] [Review][Defer] `SessionType.X11` detected but real adapter startup fails (no display, headless/SSH) → uncaught exception crashes the process instead of degrading gracefully [puntoieshruk/app.py] — deferred, pre-existing gap in `main()`'s lack of top-level exception handling present since Story 1.1, not introduced by this diff; better scoped to Story 1.5
- [x] [Review][Defer] XWayland sessions self-report `XDG_SESSION_TYPE=wayland` and are routed to no-op adapters even though XWayland compat could leave X11 tooling functional [puntoieshruk/adapters/x11/session_detector.py] — deferred, this is exactly the deliberate fail-safe trade-off the story's own Design decisions section already resolves and justifies
