---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 2.1: Show a tray icon while the app is running

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want to see PuntoIeshruk represented in my system tray,
so that I know it's running in the background and have a place to interact with it.

## Acceptance Criteria

1. **Given** the app has started successfully, **when** it is running, **then** a tray icon is visible in the KDE Plasma system tray for as long as the process runs. [FR-8]

## Design decisions (resolved here so implementation has no open questions)

**This is Epic 2's first story — the first time this project touches Qt/PySide6 or the `ui/` layer at all.** `app.py`'s own module docstring and `main()`'s own inline comment ("No tray/Qt event loop yet (Epic 2's scope) — block the main thread so the pynput listener thread keeps running") have anticipated exactly this story since Story 1.1. Read `puntoieshruk/app.py` in full before starting — this story changes `main()`'s shape more than any story since 1.4.

**New dependency: `PySide6~=6.11`, added to `pyproject.toml`'s `[project.dependencies]`.** This is not a dev-agent judgment call — Architecture's Stack table already pins `PySide6 (Qt for Python) | 6.11.x` for this entire project; this story is simply the first to actually need it installed. Install it into `.venv` (`.venv/bin/pip install -e .`) before attempting Task 5's tests — they cannot even collect without it. Architecture's Deferred note about vendoring PySide6 (`PySide6-Essentials`/`PySide6-Addons` split) into the `.deb` is **Story 2.2's concern, not this one** — for local dev/test, the plain `PySide6` package (which pulls in everything) is the correct, simpler choice.

**`ui/` is not a sixth port.** Architecture AD-2 fixes the port set at exactly five (`SelectionReader`, `TextInjector`, `HotkeyListener`, `SessionDetector`, `ConfigStore`) — the tray icon is not one of them, and doesn't become one. The Architecture Spine's own Mermaid diagram shows `ui/` calling directly into `app.py` (`UI --> APP`), not implementing a port interface. `TrayIcon` is a plain class in `ui/tray_icon.py`, constructed and driven directly by `main()` — no ABC, no `ports/` entry.

**Icon asset: a bundled PNG file, not a system theme-icon lookup.** `QIcon.fromTheme(...)` depends on the user's installed icon theme having a matching icon name — a real risk of AC 1 silently failing ("no icon visible") on a system whose theme doesn't happen to have the guessed name, in an environment-dependent way that would be hard to debug. A bundled file guarantees the icon is found every time, on every system, regardless of theme. Store it at `puntoieshruk/ui/resources/icon.png`, loaded via `Path(__file__).resolve().parent / "resources" / "icon.png"` (same package-relative-path convention `app.py` already uses for `_TABLES_DIR`). **PNG, not SVG** — SVG rendering needs Qt's separate `QtSvg`/icon-engine plugin, an extra moving part to keep bundled correctly through Story 2.2's `.deb` packaging; PNG decoding is core Qt functionality with no extra plugin dependency, minimizing that later packaging risk now. No UX design contract exists for this project (PRD §4, explicitly out of scope) — the icon's exact visual design (color/shape) is unconstrained by any AC; generate it programmatically with Qt's own `QPainter`/`QPixmap` (draw a simple filled shape, `.save(path, "PNG")`) rather than pulling in a new dependency (e.g. Pillow) or requiring external image-editing tools neither this project nor its solo author has in this workflow.

**`main()`'s blocking `while True: time.sleep(3600)` loop is replaced by `QApplication.exec()`.** A `QSystemTrayIcon` requires a running `QApplication` to function at all — Qt needs to own the main thread's event loop now. Construct `QApplication(sys.argv)` in `main()`, keep all the existing session-detection/adapter-wiring/hotkey-listener-start code exactly as-is (order doesn't matter relative to `QApplication` construction — pynput's `GlobalHotKeys` runs on its own thread, entirely independent of Qt), construct and `.show()` the `TrayIcon` near the end, then replace the sleep loop with `sys.exit(qt_app.exec())`. Use `.exec()`, **not** the deprecated `.exec_()` alias (the trailing underscore existed only for Python 2's `exec` keyword clash; PySide6/Python 3 code should use `.exec()`). Update the module docstring's "No tray/Qt event loop yet" note — it's no longer true after this story.

**Testing must force `QT_QPA_PLATFORM=offscreen`, and only one `QApplication` may exist per process.** Set `QT_QPA_PLATFORM=offscreen` (e.g. `monkeypatch.setenv` in a fixture, or set before Qt is imported at module level) so tests never require a real display connection — this makes the test suite runnable in a hypothetical future headless CI, not just on this dev machine's live X11 session. Qt raises/misbehaves if more than one `QApplication` is constructed in the same process, so tests need one shared instance (`QApplication.instance() or QApplication([])`) via a module- or session-scoped fixture, not one per test.

**What automated tests can and cannot verify.** `QSystemTrayIcon`'s real on-screen behavior depends on the OS's live tray protocol (D-Bus `StatusNotifierItem` on KDE Plasma) — `offscreen` doesn't simulate a real tray, so "is the icon actually visible in the real Plasma tray" is fundamentally not automatable here, the same class of gap Stories 1.1–1.4 already accepted for X11-specific behavior. Automated tests confirm construction-level correctness (the icon file exists and loads into a non-null `QIcon`, `TrayIcon()` doesn't raise, `.show()` doesn't raise, the underlying `QSystemTrayIcon` has a non-null icon set) — the actual "is it visible" claim is the Manual Verification Checklist's job (Task 6).

## Tasks / Subtasks

- [x] Task 1: Add the PySide6 dependency and the `ui/` package skeleton (AC: 1)
  - [x] `pyproject.toml`: add `"PySide6~=6.11"` to `[project] dependencies`.
  - [x] `.venv/bin/pip install -e .` to actually install it — required before Task 5's tests can even collect.
  - [x] `puntoieshruk/ui/__init__.py` — empty, matching the existing `adapters/x11/__init__.py`/`adapters/noop/__init__.py` convention.
- [x] Task 2: Generate a bundled placeholder tray icon (AC: 1)
  - [x] `puntoieshruk/ui/resources/icon.png` — a simple placeholder generated programmatically via `QPainter`/`QPixmap`, saved as PNG (see Design decisions — no new dependency, no external tool, no SVG).
- [x] Task 3: Implement `TrayIcon` (AC: 1)
  - [x] `puntoieshruk/ui/tray_icon.py`: a `TrayIcon` class wrapping `QSystemTrayIcon`, constructed with the bundled icon (loaded via a package-relative path, matching `app.py`'s `_TABLES_DIR` convention), exposing a `show()` method. Not a port, no ABC (see Design decisions).
- [x] Task 4: Wire the Qt event loop and tray icon into `main()` (AC: 1)
  - [x] Construct `QApplication(sys.argv)`; keep the existing session-detection/adapter-wiring/hotkey-listener-start code unchanged; construct and `.show()` the `TrayIcon`; replace `while True: time.sleep(3600)` with `sys.exit(qt_app.exec())` (not `.exec_()`).
  - [x] Update the module docstring — remove the "No tray/Qt event loop yet (Epic 2's scope)" note, it's no longer accurate.
- [x] Task 5: Tests (AC: 1)
  - [x] `tests/ui/test_tray_icon.py`: force `QT_QPA_PLATFORM=offscreen`; a shared `QApplication` fixture (module- or session-scoped, `QApplication.instance() or QApplication([])`); assert the bundled icon file exists and loads into a non-null `QIcon`; assert `TrayIcon()` construction and `.show()` don't raise; assert the underlying `QSystemTrayIcon`'s icon is set (non-null) after construction.
- [x] Task 6: Extend the Manual Verification Checklist (AC: 1)
  - [x] Add a step: run `puntoieshruk/app.py`'s `main()` on this dev machine's real KDE Plasma X11 session (background the process — it now blocks in `qt_app.exec()` — and terminate it afterward rather than leaving it running); confirm a tray icon appears and stays visible for as long as the process runs.
- [x] Task 7: Run the full test suite and confirm no regressions (AC: 1)
  - [x] `pytest` must be 100% green, including every existing Story 1.1–1.5 test unmodified.

## Dev Notes

### Architecture Compliance

- **AD-2 (fixed port set):** Unaffected — `ui/` is deliberately not a sixth port; still exactly five (`SelectionReader`, `TextInjector`, `HotkeyListener`, `SessionDetector`, `ConfigStore`). [Source: ARCHITECTURE-SPINE.md#AD-2]
- **AD-1 (core has zero OS/Qt dependency):** Unaffected — this story touches no files under `core/`. [Source: ARCHITECTURE-SPINE.md#AD-1]
- **Structural Seed / Capability → Architecture Map:** "4.4 Packaging and Presence (FR-8, FR-9, FR-12) | `ui/`, `packaging/debian/` | Structural Seed (runtime layout)" and the Mermaid diagram's `UI["ui/ (PySide6 tray + Settings)"] --> APP["app.py (orchestrator)"]` edge — `ui/` is orchestrated directly by `app.py`, never through a port. [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map, #Design Paradigm]
- **Stack table:** `PySide6 (Qt for Python) | 6.11.x` — this story's dependency addition matches the already-pinned version exactly, nothing new decided here. [Source: ARCHITECTURE-SPINE.md#Stack]

### Why session-detection/hotkey wiring in `main()` doesn't change

Stories 1.4/1.5 already finalized `select_io_adapters()`, `make_guarded_trigger()`, and `on_hotkey_triggered()` — none of that logic changes in this story. The only change to `main()` is: (a) construct `QApplication` and a `TrayIcon`, (b) swap the blocking sleep loop for `qt_app.exec()`. Do not touch the adapter-wiring or hotkey-callback code paths.

### Library / Framework Requirements

`PySide6~=6.11` (new — see Design decisions for exact scope: plain `PySide6` package for dev/test, not the `Essentials`/`Addons` split used for `.deb` vendoring, which is Story 2.2's job). No other new dependency.

### File Structure Requirements

```
puntoieshruk/
  ui/
    __init__.py           # NEW: empty
    tray_icon.py           # NEW: TrayIcon wrapping QSystemTrayIcon
    resources/
      icon.png             # NEW: bundled placeholder icon (generated via QPainter/QPixmap)
  app.py                    # UPDATE: main() constructs QApplication + TrayIcon; sleep loop replaced by qt_app.exec()
pyproject.toml               # UPDATE: PySide6~=6.11 added to dependencies
tests/
  ui/
    __init__.py             # NEW: empty
    test_tray_icon.py       # NEW
```

### Testing Standards Summary

Same as Stories 1.1–1.5: pytest via `.venv/bin/python -m pytest tests/ -q`. 92/92 tests passing before this story starts. `PySide6` must actually be installed into `.venv` first (Task 1) — the test suite cannot even collect `tests/ui/test_tray_icon.py` without it. Force `QT_QPA_PLATFORM=offscreen` so the suite never depends on a real display connection (see Design decisions). `main()` itself remains untested by design, consistent with Stories 1.1–1.5's established precedent — `TrayIcon` is the testable unit; the "actually visible in a real Plasma tray" claim is Task 6's manual step, not an automated one.

### Manual Verification Checklist (extends Stories 1.1–1.5's)

16. Launch `puntoieshruk/app.py`'s `main()` in the background on this dev machine's real KDE Plasma X11 session; confirm a tray icon appears; terminate the process afterward. **Expected:** the bundled placeholder icon (solid circle, `#2E86AB`) is visible among the system tray icons. **Result:** executed during this story's implementation — confirmed visible via a cropped screenshot of just the tray strip. **Caution for future stories using screenshots:** the first verification attempt took a full-desktop screenshot, which is too broad — it captured unrelated personal browser/editor content. Prefer a targeted region grab (e.g. `QScreen.grabWindow(0, x, y, w, h)` for just the tray strip, as done here) or otherwise the narrowest capture that answers the question, and delete any screenshot file immediately after use.

### Previous Story Intelligence (Stories 1.1–1.5)

- `app.py`'s module docstring and `main()`'s own comment have pointed directly at this story since Story 1.1: "No tray/Qt event loop yet (Epic 2's scope) — block the main thread so the pynput listener thread keeps running." This story is that promised follow-up.
- Stories 1.1–1.5 established the pattern of extracting small, pure, testable functions out of `main()` (`select_io_adapters`, `make_guarded_trigger`) so wiring logic is unit-testable without running `main()` itself, which has never been unit-tested in this project. This story continues that: `TrayIcon` is the testable unit; `main()`'s own new `QApplication`/`exec()` wiring is not unit-tested, matching precedent.
- Story 1.5's `failure_log.py` established the `Path(__file__).resolve().parent / "..."` package-relative-path convention for locating bundled files (mirrored from `app.py`'s own `_TABLES_DIR`) — reuse the identical pattern for `icon.png`'s path in `tray_icon.py`.
- Dev environment: this is a real X11/KDE Plasma session (confirmed via Story 1.4's `XDG_SESSION_TYPE=x11`), so Task 6's manual verification is actually possible to attempt directly on this machine, unlike some of Epic 1's checklist items which needed the user's own go-ahead before injecting real keystrokes — showing a tray icon injects nothing into any other application's focused window, so it's lower-risk to attempt directly, but the process must be explicitly backgrounded and killed afterward since `main()` now blocks in `qt_app.exec()` rather than returning.

### References

- [Source: prd.md#FR-8] — the PRD requirement this story satisfies.
- [Source: prd.md#§4.4 Packaging and Presence] — "The tray icon is visible whenever the application is running."
- [Source: ARCHITECTURE-SPINE.md#AD-2] — fixed port set; `ui/` is not part of it.
- [Source: ARCHITECTURE-SPINE.md#Design Paradigm, #Structural Seed, #Capability → Architecture Map, #Stack, #Deferred] — `ui/` layer placement, PySide6 version pin, and the PySide6-vendoring note that's explicitly Story 2.2's concern, not this one.
- [Source: epics.md#Story 2.1] — original story definition this file was built from.
- [Source: puntoieshruk/app.py] — read completely before starting; this story restructures `main()`'s event-loop shape more than any story since 1.4.

## Open Questions

None. The two points that could otherwise have been ambiguous — icon asset strategy (bundled PNG, not theme lookup) and how to keep the test suite display-independent (`QT_QPA_PLATFORM=offscreen`) — are both resolved above.

## Dev Agent Record

### Agent Model Used

Claude Sonnet 5 (claude-sonnet-5)

### Debug Log References

- Manual verification (Task 6) initially took a full-desktop screenshot to confirm tray icon visibility, which captured unrelated personal browser/editor content — too broad. Corrected by deleting that file immediately and re-verifying with a targeted `QScreen.grabWindow(0, x, y, w, h)` crop of just the top-panel tray strip; that cropped file was also deleted after use. No file was ever uploaded or shared outside the local verification step. Documented as a caution in the Manual Verification Checklist for future stories.
- All other red-phase tests failed with the expected `ModuleNotFoundError` before implementation; all green-phase runs passed on first try afterward.

### Completion Notes List

- Added `PySide6~=6.11` to `pyproject.toml` (matches Architecture's Stack table exactly) and installed it into `.venv` — resolved to PySide6 6.11.1.
- Generated `puntoieshruk/ui/resources/icon.png` programmatically via `QPainter`/`QPixmap` (a simple filled circle, `#2E86AB`) — no new dependency, no external image tool, no SVG (avoids needing Qt's separate SVG plugin bundled correctly for Story 2.2's later packaging work).
- Implemented `TrayIcon` (`puntoieshruk/ui/tray_icon.py`) wrapping `QSystemTrayIcon`, loading the bundled icon via the same package-relative-path convention `app.py` already uses for `_TABLES_DIR`/`failure_log.py`. Not a port — `ui/` is orchestrated directly by `app.py`, matching Architecture's own `UI --> APP` diagram edge; Architecture AD-2's fixed five-port set is unaffected.
- Rewired `main()`: constructs `QApplication(sys.argv)`, keeps all existing session-detection/adapter-wiring/hotkey-listener-start code unchanged, constructs and shows `TrayIcon`, replaces the `while True: time.sleep(3600)` polling loop with `sys.exit(qt_app.exec())`. Updated the module docstring to drop the now-inaccurate "No tray/Qt event loop yet" note.
- Manually verified against the real KDE Plasma X11 tray, not just the offscreen-platform unit tests: launched `main()` in the background, confirmed the placeholder icon's exact color appeared in the real system tray via a targeted screenshot crop, then terminated the process cleanly (see Debug Log References for a privacy-hygiene correction made during this step).
- 97/97 tests passing (92 from Stories 1.1–1.5 + 5 new `TrayIcon` tests), zero regressions.

### File List

**Source:**

- `pyproject.toml` (modified — added `PySide6~=6.11` dependency)
- `puntoieshruk/ui/__init__.py` (new, empty)
- `puntoieshruk/ui/resources/icon.png` (new — generated placeholder tray icon)
- `puntoieshruk/ui/tray_icon.py` (new — `TrayIcon`)
- `puntoieshruk/app.py` (modified — `main()` constructs `QApplication`/`TrayIcon`; blocking sleep loop replaced by `qt_app.exec()`; module docstring updated)

**Tests:**

- `tests/ui/__init__.py` (new, empty)
- `tests/ui/test_tray_icon.py` (new)

Code review additionally touched:

- `puntoieshruk/ui/tray_icon.py` (modified — `_tray` renamed to public `tray`; guards for a missing/invalid icon and an unavailable system tray, both logged via `failure_log.log_failure("ui", ...)`)
- `puntoieshruk/app.py` (modified — `QApplication(sys.argv)` → `QApplication.instance() or QApplication(sys.argv)`)
- `tests/ui/test_tray_icon.py` (modified — updated to use the public `tray` attribute; added icon-dimension, post-`.show()` visibility, and the two new failure-guard tests)

### Change Log

- 2026-08-11: Implemented Story 2.1 — added the `PySide6` dependency and the `ui/` layer for the first time (`TrayIcon`, a bundled programmatically-generated placeholder icon), rewired `main()` to run under a real `QApplication` event loop instead of a blocking sleep loop. Manually verified against the real KDE Plasma tray. 97/97 tests passing. Status → review.
- 2026-08-11: Code review (Blind Hunter + Edge Case Hunter + Acceptance Auditor). Acceptance Auditor found zero AC violations and independently verified the bundled icon asset on disk (64×64 RGBA PNG, correct color). 0 decision-needed, 4 patch, 4 defer, 7 dismissed — most dismissed findings were explicitly Story 2.4's scope (quit path, context menu, tooltip) or explicit PRD non-goals (HiDPI, theme contrast). Patches applied: `TrayIcon` now guards against a missing/invalid icon and an unavailable system tray, logging via `failure_log.log_failure("ui", ...)`; `main()`'s `QApplication` construction is now singleton-safe; `TrayIcon`'s private `_tray` renamed to public `tray`; test coverage strengthened (icon dimensions, post-show visibility, both new failure-guard paths). 101/101 tests passing. Status → done.

### Review Findings

- [x] [Review][Patch] `TrayIcon` has no guard against a missing/invalid icon file or an unavailable system tray — either failure is currently untraceable (no crash, no log), unlike every other failure path in this codebase since Story 1.5 [puntoieshruk/ui/tray_icon.py]
- [x] [Review][Patch] `main()`'s `QApplication(sys.argv)` should be `QApplication.instance() or QApplication(sys.argv)` — matches the singleton-safety pattern the test suite's own fixture already uses for the same Qt constraint [puntoieshruk/app.py]
- [x] [Review][Patch] Tests reach into `TrayIcon`'s private `_tray` attribute to assert internal state [puntoieshruk/ui/tray_icon.py, tests/ui/test_tray_icon.py]
- [x] [Review][Patch] Test coverage only asserts "didn't raise" — no assertion on post-`.show()` state or icon dimensions, so a corrupted/wrong-size icon file wouldn't be caught [tests/ui/test_tray_icon.py]
- [x] [Review][Defer] No SIGINT/Ctrl+C handling for `qt_app.exec()` — Qt's C++ event loop can swallow `KeyboardInterrupt`, a real behavioral change from the previous interruptible `time.sleep()` loop [puntoieshruk/app.py] — deferred, no AC requires it; matters mainly for manual terminal-launched debugging
- [x] [Review][Defer] `main()`'s whole startup sequence (now including `QApplication`/`TrayIcon` construction) has no top-level exception handling [puntoieshruk/app.py] — deferred, pre-existing gap already tracked from Stories 1.4/1.5's reviews, not meaningfully worsened by this diff
- [x] [Review][Defer] Whether the pynput listener thread is a daemon thread is unverified — could block process exit once something can actually call `qt_app.quit()` [puntoieshruk/adapters/x11/hotkey_listener.py] — deferred, unreachable today (no code path returns from `qt_app.exec()` yet); revisit once Story 2.4 adds a Quit action
- [x] [Review][Defer] `QT_QPA_PLATFORM=offscreen` is set at the `tests/ui/test_tray_icon.py` module level, not in a shared `conftest.py` [tests/ui/test_tray_icon.py] — deferred, unreachable today (no other test file imports PySide6 yet); revisit once a second Qt-touching test file exists (e.g. Story 2.4's Settings dialog)
