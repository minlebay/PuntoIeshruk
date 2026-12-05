---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 2.4: Open Settings, see the version, and quit from the tray icon

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want a right-click menu on the tray icon,
So that I have a minimal, discoverable way to configure or exit the app.

## Acceptance Criteria

1. **Given** the tray icon (Story 2.1) is visible, **when** the user right-clicks it, **then** a context menu appears containing a **Settings** item, a non-interactive version label, and a **Quit** item. [FR-10]
2. **Given** the context menu is open, **when** the user looks at the version label, **then** it is not clickable, and it matches the installed package's version by reading it from package metadata (e.g. `importlib.metadata.version`) — never a separately hardcoded string. [FR-10, FR-9]
3. **Given** the context menu is open, **when** the user selects Quit, **then** the running application terminates; if the app's autostart registration is present at that time, it will still launch again at the next login. [FR-10]

## Design decisions (resolved here so implementation has no open questions)

**This story modifies two files — `puntoieshruk/ui/tray_icon.py` and `tests/ui/test_tray_icon.py`.** No new files are created. No changes to `app.py` — the context menu is wired entirely inside `TrayIcon.__init__()`, and Qt's `QSystemTrayIcon.setContextMenu()` handles display automatically when the user right-clicks. No changes to any adapter, port, or core module.

**The context menu is a `QMenu` with three items in this order:** (1) **Settings** — a `QAction` labeled `"Settings"`, enabled but with no connected slot. Story 2.5 will connect its `triggered` signal to open a settings dialog. Having it enabled-but-no-op is deliberate: the AC says the menu "contains a Settings item" — it exists and is clickable, but its behavior is Story 2.5's scope, not this one. (2) **Version label** — a `QAction` with text like `"v0.1.0"`, made non-interactive via `setEnabled(False)`. The version string is read from `importlib.metadata.version("puntoieshruk")` at `TrayIcon` construction time, with a fallback to `"dev"` if `PackageNotFoundError` is raised (running from source without `pip install -e .`). (3) **Quit** — a `QAction` labeled `"Quit"` whose `triggered` signal is connected to `QApplication.quit()`.

**Why `QApplication.quit()` for the Quit action.** `QApplication.quit()` posts a quit event to the Qt event loop, causing `qt_app.exec()` to return in `main()`. `main()` already wraps `qt_app.exec()` in `sys.exit()`, so the process terminates cleanly. This does not touch the autostart `.desktop` file (Story 2.6's scope) — autostart is purely a login-time mechanism managed by `$XDG_CONFIG_HOME/autostart/`, unaffected by how the running process exits.

**No separator between items.** Three items is compact enough that separators add visual noise. The disabled version label itself serves as a natural visual break between Settings (above) and Quit (below).

**Version string format: `"v{version}"`** (e.g. `"v0.1.0"`). The `v` prefix is a common convention for version display in tray menus. The version is read once at construction time (not refreshed dynamically — the version can't change while the process is running).

**`importlib.metadata` is stdlib** (since Python 3.8). No new dependency.

**The `settings_action` attribute is public** on `TrayIcon` so Story 2.5 can connect its `triggered` signal to a settings dialog opener from `app.py` or from a method on `TrayIcon` itself. This is the intended extension point.

## Tasks / Subtasks

- [x] Task 1: Add the context menu to `TrayIcon` (AC: 1, 2, 3)
  - [x] Import `importlib.metadata` and `QMenu` from PySide6.
  - [x] In `TrayIcon.__init__()`, after the existing `QSystemTrayIcon` construction:
    - [x] Read the version string: `importlib.metadata.version("puntoieshruk")` wrapped in try/except `PackageNotFoundError` with fallback `"dev"`.
    - [x] Create a `QMenu`.
    - [x] Add `self.settings_action = menu.addAction("Settings")` (enabled, no slot connected).
    - [x] Add `version_action = menu.addAction(f"v{version}")`, then `version_action.setEnabled(False)`.
    - [x] Add `quit_action = menu.addAction("Quit")`, connect `quit_action.triggered` to `QApplication.quit`.
    - [x] Call `self.tray.setContextMenu(menu)`.
- [x] Task 2: Write tests for the context menu (AC: 1, 2, 3)
  - [x] Test that `TrayIcon` has a non-null context menu after construction.
  - [x] Test that the context menu has exactly 3 actions.
  - [x] Test that the first action is labeled "Settings" and is enabled.
  - [x] Test that the second action contains the version string and is disabled (non-interactive).
  - [x] Test that the third action is labeled "Quit" and is enabled.
  - [x] Test that triggering the Quit action calls `QApplication.quit()` (mock `QApplication.quit` and trigger the action).
  - [x] Test version fallback: monkeypatch `_get_version` to return `"dev"`, construct `TrayIcon`, confirm version action text is `"vdev"`.
- [x] Task 3: Confirm no regressions in the existing test suite (AC: 1, 2, 3)
  - [x] `pytest` must remain green — 110/110 tests passing, zero regressions.

### Review Findings

- [x] [Review][Defer] show() logs unavailable tray but calls show() anyway [puntoieshruk/ui/tray_icon.py:48] — deferred, pre-existing from Story 2.1
- [x] [Review][Defer] QApplication.quit() does not stop pynput listener thread cleanly — deferred, pre-existing, already tracked in deferred-work.md from Story 2.1 review

## Dev Notes

### Architecture Compliance

- **Capability → Architecture Map:** "4.5 Minimal Settings and Versioning (FR-10, FR-11, FR-13) | `ui/`, `ConfigStore`, `ports/hotkey_listener.py` | AD-5, AD-6" — this story touches only `ui/`, which is exactly where Architecture places FR-10. ConfigStore and ports are Story 2.5/2.6's scope. [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map]
- **Consistency Conventions — Version display (FR-10):** "The tray's version label reads from the installed package's metadata (e.g. `importlib.metadata.version("puntoieshruk")`) at runtime — never a separately hardcoded string, so it can't drift from the `.deb`'s actual version (FR-9)." This story follows this exactly. [Source: ARCHITECTURE-SPINE.md#Consistency Conventions]
- **AD-2 (Fixed port set):** Unaffected. `ui/` is not a port — it's orchestrated directly by `app.py` (Architecture's `UI --> APP` diagram edge). No new port is created. [Source: ARCHITECTURE-SPINE.md#AD-2]
- **AD-7 (All failures silent to user):** The `PackageNotFoundError` catch for version metadata follows this principle — the fallback to `"dev"` is a silent degradation, not an error dialog. [Source: ARCHITECTURE-SPINE.md#AD-7]
- **No changes to `core/`, `ports/`, `adapters/`, or `app.py`** — this story only modifies `ui/tray_icon.py`.

### Current state of files being modified

**`puntoieshruk/ui/tray_icon.py`** (32 lines):
- `ICON_PATH` module constant pointing to `resources/icon.png` via `Path(__file__).resolve().parent`.
- `TrayIcon.__init__()`: loads icon via `QIcon(str(ICON_PATH))`, logs failure if null, creates `self.tray = QSystemTrayIcon(icon)`.
- `TrayIcon.show()`: checks `isSystemTrayAvailable()` and logs if not, then calls `self.tray.show()`.
- **What this story changes:** adds `QMenu` construction in `__init__()` with three `QAction` items and `self.tray.setContextMenu(menu)`. Adds `self.settings_action` as a public attribute.
- **What must be preserved:** existing icon loading, `log_failure` calls for missing icon and unavailable tray, `self.tray` as the public `QSystemTrayIcon` attribute, `show()` behavior.

**`tests/ui/test_tray_icon.py`** (81 lines):
- Sets `QT_QPA_PLATFORM=offscreen` at module level (line 15) BEFORE any Qt imports.
- Module-scoped `qapp` fixture: `QApplication.instance() or QApplication([])`.
- `TestIconAsset` class (3 tests): file existence, QIcon loading, dimensions.
- `TestTrayIcon` class (6 tests): construction, show, icon set, visibility, missing icon logged, unavailable tray logged.
- **What this story changes:** adds new test class(es) for context menu functionality.
- **What must be preserved:** existing test structure, `QT_QPA_PLATFORM=offscreen` pattern, module-scoped `qapp` fixture, all existing test assertions.

### Why Settings is enabled but no-op

The alternative — disabling Settings (grayed out) — would signal "not yet available," which is a developer-facing concern, not a user-facing one. From the user's perspective after Story 2.4 ships, clicking Settings simply does nothing yet. Story 2.5 adds the settings dialog and connects it. Keeping it enabled avoids needing Story 2.5 to also flip an `enabled` flag.

### Library / Framework Requirements

No new dependencies. `importlib.metadata` is stdlib since Python 3.8. `QMenu` and `QAction` are already available from `PySide6.QtWidgets` and `PySide6.QtGui` respectively (PySide6 was added in Story 2.1).

### File Structure Requirements

```
puntoieshruk/
  ui/
    tray_icon.py       # UPDATE: add QMenu with Settings, version label, Quit
tests/
  ui/
    test_tray_icon.py  # UPDATE: add context menu tests
```

### Testing Standards Summary

Same as Stories 2.1: pytest via `.venv/bin/python -m pytest tests/ -q`. `QT_QPA_PLATFORM=offscreen` is set at module level in `test_tray_icon.py` (same file, same pattern). New tests go in the same file alongside existing `TestTrayIcon` tests — a new `TestContextMenu` class to group context menu assertions. `main()` remains untested by design (precedent from all prior stories). The "right-click actually shows a menu in real KDE Plasma" claim is a manual verification step, same as Story 2.1's "icon is actually visible in a real Plasma tray" was.

### Previous Story Intelligence (Stories 2.1–2.3)

- Story 2.1 created `TrayIcon` in `puntoieshruk/ui/tray_icon.py` with just a `QSystemTrayIcon` and no menu — this story is the planned follow-up to add interactivity.
- Story 2.1 established the `QT_QPA_PLATFORM=offscreen` testing pattern and the module-scoped `qapp` fixture pattern in `tests/ui/test_tray_icon.py` — reuse both for the new tests.
- Story 2.1's Dev Agent Record noted: "whether the pynput listener thread is a daemon thread is unverified — could block process exit once something can actually call `qt_app.quit()`." This is the first story that adds a code path reaching `QApplication.quit()` (via the Quit action). If the pynput thread is not a daemon thread, `sys.exit()` in `main()` should still terminate the process (Python's `sys.exit` raises `SystemExit`, which doesn't wait for non-daemon threads in practice when the process exits). This is a known deferred concern — not this story's job to fix.
- Story 2.1's deferred-work.md entry: "`QT_QPA_PLATFORM=offscreen` is set at the `tests/ui/test_tray_icon.py` module level, not in a shared `conftest.py`." Still true — this story adds tests to the same file, so no second Qt-touching test module exists. The deferred item remains deferred.
- Story 2.3 added `.desktop` file and icon staging to the `.deb` build — no overlap with this story's scope.

### Manual Verification Checklist

19. After implementing, launch the app on the real KDE Plasma X11 session, right-click the tray icon, and confirm: (a) context menu appears with three items, (b) Settings is clickable but does nothing, (c) version shows the correct version string, (d) Quit terminates the app cleanly.

### References

- [Source: prd.md#FR-10] — "Right-clicking the tray icon opens a context menu containing a Settings item, a non-interactive item displaying the installed version number, and a Quit item to exit the application."
- [Source: prd.md#§4.5 Minimal Settings and Versioning] — the PRD section this story falls under.
- [Source: ARCHITECTURE-SPINE.md#Consistency Conventions] — version display reads from `importlib.metadata.version`, never hardcoded.
- [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map] — `ui/` placement for FR-10.
- [Source: ARCHITECTURE-SPINE.md#AD-2] — fixed port set; `ui/` is not part of it.
- [Source: epics.md#Story 2.4] — original story definition this file was built from.
- [Source: 2-1-show-a-tray-icon-while-the-app-is-running.md] — previous story's TrayIcon implementation and testing patterns.

## Open Questions

None. The three menu items are well-specified by FR-10, the version-reading mechanism is pinned by the Architecture's Consistency Conventions, and the Quit behavior (terminate the process via `QApplication.quit()`) is the standard Qt pattern already set up by Story 2.1's `sys.exit(qt_app.exec())` wiring.

## Dev Agent Record

### Agent Model Used

Claude Opus 4.6 (claude-opus-4-6)

### Debug Log References

- Initial implementation used standalone `QAction("Settings")` objects added via `menu.addAction(action)` — PySide6 garbage-collected the Python-side references before Qt could use them, leaving only 1 of 3 actions in the menu. Fixed by using `menu.addAction("text")` which returns a QAction owned by the menu, preventing GC.
- All 9 new tests failed in red phase as expected (context menu didn't exist yet). All 9 passed after implementation fix.

### Completion Notes List

- Added context menu to `TrayIcon` in `puntoieshruk/ui/tray_icon.py` with three items: Settings (enabled, no slot — Story 2.5's extension point), version label (disabled/non-interactive, reads from `importlib.metadata.version`), and Quit (connected to `QApplication.quit`).
- Extracted `_get_version()` helper for testable version reading with `PackageNotFoundError` fallback to `"dev"`.
- `self.settings_action` exposed as public attribute for Story 2.5 to connect.
- Added 9 new tests in `TestContextMenu` class covering: menu existence, action count, Settings label/enabled state, version label content/disabled state, version metadata reading, version fallback, Quit label, and Quit-triggers-quit behavior.
- 110/110 tests passing (101 from Stories 1.1–2.3 + 9 new context menu tests), zero regressions.

### File List

**Source:**

- `puntoieshruk/ui/tray_icon.py` (modified — added QMenu with Settings, version label, Quit actions)

**Tests:**

- `tests/ui/test_tray_icon.py` (modified — added TestContextMenu class with 9 tests)

### Change Log

- 2026-09-10: Implemented Story 2.4 — added tray icon context menu with Settings, version label (from `importlib.metadata`), and Quit action (FR-10). 110/110 tests passing. Status → review.
