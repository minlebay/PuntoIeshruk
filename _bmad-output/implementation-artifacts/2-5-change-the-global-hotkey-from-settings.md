---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 2.5: Change the global hotkey from Settings

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want to change the hotkey combination without editing any files,
So that I can resolve a conflict with another shortcut or just prefer a different key.

## Acceptance Criteria

1. **Given** the user selects **Settings** from the tray context menu (Story 2.4), **when** the Settings window opens, **then** it shows the currently configured hotkey, defaulting to `Meta+Alt+C` on first install. [FR-11]
2. **Given** the Settings window is open, **when** the user enters a new hotkey and presses Apply, **then** the new combination is persisted to the settings file and takes effect for the running app immediately — the live hotkey listener is rebound in place, without requiring an app restart or any manual config file edit. [FR-11]

## Design decisions (resolved here so implementation has no open questions)

**This story creates two new files and modifies three existing ones.** New: `puntoieshruk/ui/settings_dialog.py` (the Settings QDialog) and `tests/ui/test_settings_dialog.py`. Modified: `puntoieshruk/ports/config_store.py` (add settings methods to the port), `puntoieshruk/adapters/local/config_store.py` (implement settings persistence), and `puntoieshruk/app.py` (wire the dialog and load saved hotkey at startup). Tests are also added/updated in `tests/adapters/local/test_config_store.py`.

### Settings dialog UI

**A `QDialog` with a `QKeySequenceEdit` widget and Apply/Cancel buttons.** `QKeySequenceEdit` is Qt's built-in widget for capturing keyboard shortcuts — it records the exact key combination the user presses, producing a `QKeySequence` that can be converted to the string format `_to_pynput_combo()` already expects (e.g. `"Meta+Alt+C"`). No custom key-capture logic is needed.

**Dialog layout:**
```
+------------------------------+
| Settings                 [X] |
+------------------------------+
|                              |
| Hotkey:                      |
| [ Meta+Alt+C          ]     |
|                              |
|          [Cancel] [Apply]    |
+------------------------------+
```

**The dialog is created fresh each time Settings is clicked** — not persistent. On creation, it reads the current hotkey from `config_store.load_settings()` and displays it in the `QKeySequenceEdit`. This guarantees it always shows the latest saved value.

**`QKeySequence.toString(QKeySequence.PortableText)`** is used to convert the captured sequence to a string. The portable format produces names like `Meta+Alt+C` — exactly the format `_to_pynput_combo()` in `adapters/x11/hotkey_listener.py` already parses (it maps `meta`/`super` → `<cmd>`, `ctrl` → `<ctrl>`, etc.). No new format conversion is needed.

**Empty hotkey validation.** If the user clears the `QKeySequenceEdit` and presses Apply, the dialog does nothing (does not save, does not rebind, does not close). This prevents accidentally removing the hotkey entirely. No other validation (e.g. requiring modifiers) is added — hobby scope, the user knows what they're doing.

### Apply flow (Architecture AD-5)

When the user clicks Apply, the dialog executes this exact sequence (AD-5: "the Settings Apply action calls `ConfigStore.save(...)` and then directly calls `HotkeyListener.rebind(new_combo)` on the live instance"):

1. Read the current settings from `config_store.load_settings()` (to preserve other fields like the future autostart flag from Story 2.6).
2. Update `settings["hotkey"]` with the new combo string.
3. Call `config_store.save_settings(settings)`.
4. Call `hotkey_listener.rebind(new_combo)`.
5. Close the dialog with `self.accept()`.

**Error handling (AD-7):** If step 3 or step 4 raises, the exception is caught, logged via `log_failure("ui", error)`, and the dialog remains open (the user can retry or cancel). The save and rebind are NOT atomic — if save succeeds but rebind fails, the saved value may differ from the live hotkey until the app restarts (a narrow edge case, acceptable for hobby scope).

### ConfigStore extension

**Two new abstract methods** added to the `ConfigStore` port (`ports/config_store.py`):
- `load_settings() -> dict` — returns a dict of settings. If the file doesn't exist, returns an empty dict `{}`. The caller uses `.get("hotkey", default)` to handle missing keys.
- `save_settings(settings: dict) -> None` — writes the complete dict to the settings file. The caller is responsible for loading first, modifying, then saving back (so other fields are preserved).

**`LocalConfigStore` implementation** (`adapters/local/config_store.py`):
- `__init__` gains a second parameter: `config_dir: Path` — the XDG config directory (resolved by `app.py`).
- `load_settings()`: reads `self._config_dir / "settings.json"`. If the file doesn't exist, returns `{}`. If the file is corrupt (invalid JSON), raises (caught by caller per AD-7).
- `save_settings(settings)`: creates `self._config_dir` with `mkdir(parents=True, exist_ok=True)`, then writes `settings.json` with `json.dump(settings, indent=2)`.

**Settings file location:** `$XDG_CONFIG_HOME/puntoieshruk/settings.json` (or `~/.config/puntoieshruk/settings.json` as fallback). This is exactly the path specified in the Architecture Spine's Runtime Layout table: "User settings + tables | `$XDG_CONFIG_HOME/puntoieshruk/` (`settings.json`, `tables/*.json`)".

**Settings JSON format:** `{"hotkey": "Meta+Alt+C"}`. Story 2.6 will add `"autostart": true` to the same file. No schema versioning — the file is small and forward-compatible (unknown keys are ignored by `.get()`).

### app.py wiring changes

**New `_resolve_config_dir()` function** in `app.py` — follows the same XDG resolution pattern as `failure_log.py`'s `_resolve_log_path()`:
```python
def _resolve_config_dir() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home) if config_home else Path.home() / ".config"
    return base / "puntoieshruk"
```

**`main()` changes:**
1. Resolve `config_dir` and pass it to `LocalConfigStore(_TABLES_DIR, config_dir)`.
2. Load saved settings: `settings = config_store.load_settings()` wrapped in try/except (AD-7 — corrupt settings.json must not crash the app; fall back to empty dict).
3. Use `settings.get("hotkey", _DEFAULT_HOTKEY)` instead of `_DEFAULT_HOTKEY` directly for `hotkey_listener.start()`.
4. After creating `TrayIcon`, define an `open_settings()` closure that creates and `exec()`s a `SettingsDialog(config_store, hotkey_listener)`, then connect `tray_icon.settings_action.triggered` to it.

### Why this story does NOT add the autostart checkbox

The PRD says "Settings also exposes the autostart toggle (FR-13)" — but that's Story 2.6's scope. This story implements only the hotkey configuration. The dialog is designed knowing Story 2.6 will add a checkbox, but does not add it.

## Tasks / Subtasks

- [x] Task 1: Extend the ConfigStore port with settings methods (AC: 2)
  - [x] Add `load_settings(self) -> dict` abstract method to `puntoieshruk/ports/config_store.py`.
  - [x] Add `save_settings(self, settings: dict) -> None` abstract method to `puntoieshruk/ports/config_store.py`.
  - [x] Update the port's docstring to remove the "added in Story 2.5/2.6" deferral note.
- [x] Task 2: Implement settings persistence in LocalConfigStore (AC: 2)
  - [x] Add `config_dir: Path` parameter to `LocalConfigStore.__init__()`, store as `self._config_dir`.
  - [x] Implement `load_settings()`: read `self._config_dir / "settings.json"`, return `{}` if file doesn't exist.
  - [x] Implement `save_settings(settings)`: create dirs with `mkdir(parents=True, exist_ok=True)`, write JSON.
  - [x] Add `_resolve_config_dir()` to `app.py` and update `LocalConfigStore(...)` construction to pass `config_dir`.
  - [x] Write tests in `tests/adapters/local/test_config_store.py`: load returns empty dict when no file, load reads existing file, save creates file and dirs, round-trip save+load.
- [x] Task 3: Create the SettingsDialog (AC: 1, 2)
  - [x] Create `puntoieshruk/ui/settings_dialog.py` with `SettingsDialog(QDialog)`.
  - [x] Constructor takes `config_store: ConfigStore` and `hotkey_listener: HotkeyListener`, reads current hotkey from `config_store.load_settings()`.
  - [x] Layout: `QLabel("Hotkey:")` + `QKeySequenceEdit` (initialized with current hotkey as `QKeySequence`), plus Cancel and Apply `QPushButton`s.
  - [x] Cancel connected to `self.reject()`.
  - [x] Apply: validate non-empty sequence, load existing settings, update `"hotkey"`, call `save_settings`, call `rebind`, catch and log failures per AD-7, close with `self.accept()` on success.
  - [x] Write tests in `tests/ui/test_settings_dialog.py`: construction shows current hotkey, apply saves and rebinds, cancel does not save, empty hotkey rejected, save failure logged, rebind failure logged.
- [x] Task 4: Wire settings into app.py startup and tray menu (AC: 1, 2)
  - [x] Import `SettingsDialog` in `app.py`.
  - [x] In `main()`, resolve `config_dir`, pass to `LocalConfigStore`.
  - [x] Load saved hotkey from `config_store.load_settings()` with try/except fallback (AD-7).
  - [x] Use loaded hotkey for `hotkey_listener.start()` instead of `_DEFAULT_HOTKEY`.
  - [x] Connect `tray_icon.settings_action.triggered` to an `open_settings()` closure that creates and exec()s a `SettingsDialog`.
- [x] Task 5: Confirm no regressions in the existing test suite (AC: 1, 2)
  - [x] `pytest` must remain green — verify all existing 110 tests still pass alongside the new ones.

### Review Findings

- [x] [Review][Patch] Save-then-rebind order: disk diverges from runtime on rebind failure [puntoieshruk/ui/settings_dialog.py:64-76] — fixed: rebind first, save after
- [x] [Review][Patch] SettingsDialog constructor calls load_settings() without exception handling [puntoieshruk/ui/settings_dialog.py:34] — fixed: wrapped in try/except with fallback
- [x] [Review][Patch] QKeySequenceEdit allows multi-chord sequences; add setMaximumSequenceLength(1) [puntoieshruk/ui/settings_dialog.py:40] — fixed
- [x] [Review][Patch] Duplicate _DEFAULT_HOTKEY constant in app.py and settings_dialog.py [puntoieshruk/ui/settings_dialog.py:19, puntoieshruk/app.py:41] — fixed: single definition in settings_dialog.py, imported by app.py
- [x] [Review][Defer] Non-atomic file write in save_settings risks truncation on power loss [puntoieshruk/adapters/local/config_store.py:42] — deferred, general pattern concern not specific to this diff
- [x] [Review][Defer] TOCTOU in load_settings between exists() and read_text() [puntoieshruk/adapters/local/config_store.py:34-37] — deferred, single-user desktop app
- [x] [Review][Defer] rebind() gap where no listener is active if _start_listener fails [puntoieshruk/adapters/x11/hotkey_listener.py:38-43] — deferred, pre-existing, already tracked
- [x] [Review][Defer] assert in _start_listener stripped by python -O [puntoieshruk/adapters/x11/hotkey_listener.py:47] — deferred, pre-existing
- [x] [Review][Defer] Concurrent rapid Apply clicks could fire rebind multiple times [puntoieshruk/ui/settings_dialog.py:51] — deferred, narrow UI timing
- [x] [Review][Defer] load_settings return type unvalidated dict (hand-edited file with wrong types) [puntoieshruk/adapters/local/config_store.py:37] — deferred, schema validation is a general concern

## Dev Notes

### Architecture Compliance

- **AD-5 (Config change propagation is direct, not polled):** "The Settings Apply action calls `ConfigStore.save(...)` and then directly calls `HotkeyListener.rebind(new_combo)` on the live instance." This story implements exactly this flow. [Source: ARCHITECTURE-SPINE.md#AD-5]
- **AD-6 (Config storage split, single writer):** "`ConfigStore` owns three on-disk artifacts: `settings.json` (hotkey + autostart flag), a directory of one-file-per-pair Substitution Tables, and the autostart `.desktop` file." This story adds `settings.json` (the first of the three). ConfigStore remains the sole writer. The settings file is separate from the Substitution Tables. [Source: ARCHITECTURE-SPINE.md#AD-6]
- **AD-7 (All failures silent to user, logged locally):** Save/rebind failures in the Apply flow are caught and logged via `log_failure`, never surfaced to the user. Corrupt settings.json at startup is caught in main(), logged, and the app falls back to the default hotkey. [Source: ARCHITECTURE-SPINE.md#AD-7]
- **AD-2 (Fixed port set):** ConfigStore is one of the five fixed ports. This story adds methods to it, not a new port. `ui/` is not a port — the SettingsDialog is orchestrated by `app.py`. [Source: ARCHITECTURE-SPINE.md#AD-2]
- **Consistency Conventions — Naming:** The port method names follow the existing `load_substitution_table` pattern: `load_settings`, `save_settings`. The adapter file stays at `adapters/local/config_store.py`. [Source: ARCHITECTURE-SPINE.md#Consistency Conventions]
- **Capability → Architecture Map:** "4.5 Minimal Settings and Versioning (FR-10, FR-11, FR-13) | `ui/`, `ConfigStore`, `ports/hotkey_listener.py` | AD-5, AD-6" — this story touches exactly these three areas. [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map]

### Current state of files being modified

**`puntoieshruk/ports/config_store.py`** (20 lines):
- `ConfigStore(ABC)` with one abstract method: `load_substitution_table(pair: str) -> SubstitutionTable`.
- Docstring says `load_settings`/`save_settings` are deferred to Story 2.5/2.6.
- **What this story changes:** adds two abstract methods, updates docstring.
- **What must be preserved:** `load_substitution_table` signature and behavior.

**`puntoieshruk/adapters/local/config_store.py`** (28 lines):
- `LocalConfigStore(ConfigStore)` with `__init__(tables_dir: Path)` and `load_substitution_table(pair)`.
- **What this story changes:** adds `config_dir` parameter to `__init__`, implements `load_settings()` and `save_settings()`.
- **What must be preserved:** `load_substitution_table` behavior, `self._tables_dir` usage.

**`puntoieshruk/app.py`** (148 lines):
- `_DEFAULT_HOTKEY = "Meta+Alt+C"` (line 42) — comment says "Story 2.5's scope".
- `main()` creates `LocalConfigStore(_TABLES_DIR)` and calls `hotkey_listener.start(_DEFAULT_HOTKEY, on_trigger)`.
- `TrayIcon()` is created, `tray_icon.settings_action` exists but is not connected.
- **What this story changes:** adds `_resolve_config_dir()`, changes `LocalConfigStore` construction, loads saved hotkey, connects settings_action to SettingsDialog.
- **What must be preserved:** session detection, adapter selection, trigger wiring, tray icon show, Qt event loop. The comment on `_DEFAULT_HOTKEY` should be updated to note it's now a fallback default.

**`tests/adapters/local/test_config_store.py`** (44 lines):
- 2 existing tests for `load_substitution_table` using `tmp_path`.
- **What this story changes:** adds tests for `load_settings`/`save_settings`. Existing test construction `LocalConfigStore(tmp_path)` needs updating to `LocalConfigStore(tmp_path, tmp_path)` (second arg is config_dir).
- **What must be preserved:** existing test assertions.

### Known deferred issues relevant to this story

- **`HotkeyListener.rebind()` race condition** — stops the old listener without waiting for release before starting the new one. Tracked in deferred-work.md. Not this story's job to fix — `rebind()` already exists and is called as-is.
- **Malformed hotkey combo strings produce cryptic pynput errors** — tracked in deferred-work.md. `QKeySequenceEdit` largely prevents malformed input since it only captures valid key combinations, but edge cases may exist.
- **Noop `rebind()` silently succeeds even before `start()`** — behavioral divergence with X11 adapter. Not impactful since Wayland sessions don't have Settings-relevant behavior anyway.

### Library / Framework Requirements

No new dependencies. `QKeySequenceEdit`, `QDialog`, `QVBoxLayout`, `QHBoxLayout`, `QLabel`, `QPushButton` are all part of PySide6 (already a dependency since Story 2.1). `json` is stdlib.

### File Structure Requirements

```
puntoieshruk/
  ports/
    config_store.py         # UPDATE: add load_settings, save_settings abstract methods
  adapters/
    local/
      config_store.py       # UPDATE: add config_dir param, implement settings persistence
  ui/
    settings_dialog.py      # NEW: QDialog with QKeySequenceEdit + Apply/Cancel
  app.py                    # UPDATE: resolve config dir, load saved hotkey, wire settings dialog
tests/
  adapters/
    local/
      test_config_store.py  # UPDATE: add settings tests, update existing constructor calls
  ui/
    test_settings_dialog.py # NEW: settings dialog tests
```

### Testing Standards Summary

Same as prior stories: pytest via `.venv/bin/python -m pytest tests/ -q`. New test file `tests/ui/test_settings_dialog.py` must set `QT_QPA_PLATFORM=offscreen` at module level BEFORE Qt imports (same pattern as `test_tray_icon.py`). Module-scoped `qapp` fixture. Use mocks for `ConfigStore` and `HotkeyListener` in dialog tests — the dialog should be testable without real file I/O or X11 access. `LocalConfigStore` settings tests use `tmp_path` for isolated file I/O. `main()` remains untested by design (precedent from all prior stories).

### Previous Story Intelligence (Stories 2.1–2.4)

- Story 2.4 created `self.settings_action` on TrayIcon as the explicit extension point for this story. It's a `QAction` returned by `menu.addAction("Settings")`, enabled but with no connected slot.
- Story 2.4's code review confirmed PySide6 correctly handles QMenu ownership via `setContextMenu` — actions created by `menu.addAction()` are owned by the menu. Use the same `menu.addAction()` pattern for any new menu items.
- Story 2.1 established the `QT_QPA_PLATFORM=offscreen` testing pattern and module-scoped `qapp` fixture.
- Story 2.1's Dev Agent Record noted: PySide6 6.11.1 is the resolved version, manylinux_2_34_x86_64 wheels.
- `failure_log.py` established the XDG resolution pattern: `os.environ.get("XDG_STATE_HOME")` with `Path.home() / ".local" / "state"` fallback. This story uses the same pattern for `XDG_CONFIG_HOME` with `Path.home() / ".config"` fallback.
- `tests/test_app.py` uses an `autouse` fixture that mocks `log_failure` to prevent real file writes during tests.

### Manual Verification Checklist

20. After implementing, launch the app on the real KDE Plasma X11 session, right-click the tray icon, click Settings. Confirm: (a) dialog opens, (b) shows `Meta+Alt+C` as the default hotkey, (c) entering a new combo (e.g. `Ctrl+Alt+K`) and clicking Apply changes the live hotkey — verify by selecting text and pressing the new combo, (d) reopening Settings shows the updated combo, (e) restarting the app preserves the new combo.

### References

- [Source: prd.md#FR-11] — "Selecting Settings from the tray context menu opens a minimal settings surface where the user can change the global hotkey."
- [Source: prd.md#§4.5 Minimal Settings and Versioning] — the PRD section this story falls under.
- [Source: ARCHITECTURE-SPINE.md#AD-5] — Config change propagation is direct (save then rebind).
- [Source: ARCHITECTURE-SPINE.md#AD-6] — Config storage split; `settings.json` as a separate file from Substitution Tables.
- [Source: ARCHITECTURE-SPINE.md#AD-7] — Silent failures, logged locally.
- [Source: ARCHITECTURE-SPINE.md#Consistency Conventions] — Naming patterns for ports and adapters.
- [Source: ARCHITECTURE-SPINE.md#Runtime Layout] — `$XDG_CONFIG_HOME/puntoieshruk/settings.json` path.
- [Source: epics.md#Story 2.5] — original story definition this file was built from.
- [Source: 2-4-open-settings-see-the-version-and-quit-from-the-tray-icon.md] — previous story's settings_action extension point.
- [Source: puntoieshruk/ports/hotkey_listener.py] — `rebind(combo)` method already exists in the port contract.

## Open Questions

None. The Settings UI is simple (one input + two buttons), the save/rebind flow is pinned by AD-5, the file location is pinned by the Runtime Layout table, and the `QKeySequenceEdit` widget handles key capture natively. Story 2.6 will add the autostart checkbox to this same dialog.

## Dev Agent Record

### Agent Model Used

Claude Opus 4.6 (claude-opus-4-6)

### Debug Log References

- Adding abstract methods `load_settings`/`save_settings` to `ConfigStore` caused existing tests to fail with `TypeError` (can't instantiate abstract class) — expected red-phase behavior, confirmed before implementing `LocalConfigStore` methods.
- All existing `LocalConfigStore(tables_dir)` calls needed updating to `LocalConfigStore(tables_dir, config_dir)` — found in `test_config_store.py` (2 sites) and `test_ru_en_table.py` (1 site).

### Completion Notes List

- Extended `ConfigStore` port with `load_settings() -> dict` and `save_settings(settings: dict) -> None` abstract methods. Updated docstring to reflect current state.
- Implemented `LocalConfigStore` settings persistence: `config_dir` parameter, `settings.json` read/write with XDG config path. Returns `{}` when no file exists; raises on corrupt JSON (caught by caller per AD-7).
- Created `SettingsDialog(QDialog)` with `QKeySequenceEdit` for hotkey capture. Apply flow follows AD-5: load settings → update hotkey → save → rebind → close. Empty hotkey rejected. Save/rebind failures caught and logged per AD-7.
- Wired `app.py`: `_resolve_config_dir()` for XDG resolution, loads saved hotkey at startup with try/except fallback, connects `settings_action.triggered` to `open_settings()` closure.
- 125/125 tests passing (110 existing + 6 config store settings tests + 9 settings dialog tests), zero regressions.

### File List

**Source:**

- `puntoieshruk/ports/config_store.py` (modified — added `load_settings`, `save_settings` abstract methods)
- `puntoieshruk/adapters/local/config_store.py` (modified — added `config_dir` param, `load_settings`, `save_settings`)
- `puntoieshruk/ui/settings_dialog.py` (new — QDialog with QKeySequenceEdit + Apply/Cancel)
- `puntoieshruk/app.py` (modified — `_resolve_config_dir()`, saved hotkey loading, SettingsDialog wiring)

**Tests:**

- `tests/adapters/local/test_config_store.py` (modified — added settings tests, updated constructor calls)
- `tests/ui/test_settings_dialog.py` (new — 9 tests for dialog construction, apply, cancel, error handling)
- `tests/tables/test_ru_en_table.py` (modified — updated `LocalConfigStore` constructor call)

### Change Log

- 2026-09-10: Implemented Story 2.5 — Settings dialog for hotkey configuration with persistence to `$XDG_CONFIG_HOME/puntoieshruk/settings.json` and live rebind (FR-11, AD-5, AD-6, AD-7). 125/125 tests passing. Status → review.
