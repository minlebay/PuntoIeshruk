# Deferred Work

## Deferred from: code review of story-1-1-convert-a-latin-typed-selection-to-cyrillic-via-hotkey (2026-08-08)

- ~~**Single stray Cyrillic character flips whole-selection conversion direction**, mangling correctly-typed text — `puntoieshruk/core/conversion.py`. This is Story 1.3's explicit scope (mixed-script segmentation), not a new gap introduced by Story 1.1.~~ Resolved by Story 1.3 (see below).
- **`xdotool type` behavior with embedded newlines is unverified** — `puntoieshruk/adapters/x11/text_injector.py`. Needs live X11 testing; added to Story 1.1's Manual Verification Checklist.
- **Whether ASCII digits/punctuation type correctly under the non-native XKB layout during injection is unverified** — `puntoieshruk/adapters/x11/text_injector.py`. Needs live X11 testing; added to Story 1.1's Manual Verification Checklist.
- **No preflight check for missing xclip/xdotool/setxkbmap binaries** — `puntoieshruk/app.py`. Mitigated by Epic 2 Story 2.2's `.deb` `Depends:` list once packaged; low risk once shipped.
- **No SIGINT/SIGTERM handling or explicit daemon-thread flag for graceful shutdown** — `puntoieshruk/app.py`. Low priority for a hobby single-user background daemon.
- **`SubstitutionTable` frozen dataclass doesn't prevent in-place dict mutation**; test name oversells the guarantee — `puntoieshruk/core/conversion.py`. Cosmetic; no current code path mutates the dicts.
- **`HotkeyListener.rebind()` stops the old listener without waiting for release before starting the new one** — `puntoieshruk/adapters/x11/hotkey_listener.py`. Race condition; unreachable until Story 2.5 wires up live rebinding (already flagged as an Open Question in the story file).
- **`_switch_layout` failure inside the `finally` block can mask the original injection exception** — `puntoieshruk/adapters/x11/text_injector.py`. Narrow double-failure scenario.
- **`ConfigStore.load_substitution_table` gives a bare `KeyError` instead of a clear message on missing JSON keys** — `puntoieshruk/adapters/local/config_store.py`. Low priority for hobby scope.
- **No validation that Substitution Table JSON values are single characters** — `puntoieshruk/adapters/local/config_store.py`. Table already tested correct; would only matter if hand-edited incorrectly later.
- **No path-traversal guard on the `pair` parameter** — `puntoieshruk/adapters/local/config_store.py`. Unreachable — `pair` is hardcoded internally, no external input in this story.
- **Malformed hotkey combo strings (e.g. `"Meta++C"`) produce cryptic pynput errors instead of clear validation** — `puntoieshruk/adapters/x11/hotkey_listener.py`. Unreachable until Story 2.5 exposes user-entered combos.
- **`HotkeyListener.start()` called twice would leak the prior listener** — no guard — `puntoieshruk/adapters/x11/hotkey_listener.py`. Unreachable — `app.py` calls `start()` exactly once.

## Deferred from: code review of story-1-2-convert-a-cyrillic-typed-selection-to-latin-via-hotkey (2026-08-08)

- **Neither the Story 1.2 test nor its Story 1.1 sibling asserts `reader.read()` was actually called** (only `injector.inject` is checked) — `tests/test_app.py`. Pre-existing gap affecting both directions symmetrically, not introduced by Story 1.2; low priority.

## Deferred from: code review of story-1-3-correctly-convert-selections-with-mixed-latin-cyrillic-segments (2026-08-10)

- ~~**Partial injection on mid-segment `xdotool`/`setxkbmap` failure is now reachable per-segment and untested, with no user feedback** per AD-7's silent-failure design — `puntoieshruk/adapters/x11/text_injector.py`. Best paired with Story 1.5 (failure logging design), not this story.~~ Partially resolved by Story 1.5 (see below): the "no user feedback" half is fixed — a trace now exists in the log — the underlying possibility of partial injection itself is unchanged (never something Story 1.5 was asked to fix).
- **`_classify_for_injection`'s `.isalpha()`/Unicode-block heuristic misroutes non-Cyrillic alphabetic characters** (CJK, Greek, Hebrew, accented Latin) to the "us" layout — `puntoieshruk/adapters/x11/text_injector.py`. Unreachable until a future non-Latin/Cyrillic Substitution Table exists.
- **Cyrillic Unicode-block check (0x0400–0x04FF) excludes the Cyrillic Supplement block (U+0500–052F)** — `puntoieshruk/adapters/x11/text_injector.py`. Same future-table caveat as above; current `ru-en.json` never emits these characters.
- **`segment_for_conversion`'s classifier has undefined precedence if a character were ever a key in both `latin_to_cyrillic` and `cyrillic_to_latin`** — `puntoieshruk/core/conversion.py`. A table-loading validation concern, not this story's segmentation logic.
- **`switched` flag is "sticky"** — triggers a final restore even when the net layout change returns to the original (e.g. ru → us → ru) — `puntoieshruk/adapters/x11/text_injector.py`. Narrow case, not worth the added bookkeeping.
- **`_restore_state` raising inside `finally` can mask the original exception** — `puntoieshruk/adapters/x11/text_injector.py`. Already logged from Story 1.1's review; unchanged by this diff, though more subprocess calls per injection now widen the window slightly.

### Resolved by this story

- ~~**Single stray Cyrillic character flips whole-selection conversion direction**, mangling correctly-typed text~~ — resolved. Story 1.3 replaced whole-string `detect_direction()` with per-segment, table-aware segmentation (`segment_by_script`/`segment_for_conversion`), so this class of bug no longer exists.

## Deferred from: code review of story-1-4-detect-session-type-at-startup-and-safely-do-nothing-under-wayland (2026-08-10)

- **`rebind()` contract diverges between `X11HotkeyListener` (raises if called before `start()`) and `NoopHotkeyListener` (silently succeeds)** — `puntoieshruk/adapters/noop/hotkey_listener.py`, `puntoieshruk/adapters/x11/hotkey_listener.py`. `NoopHotkeyListener`'s "do nothing at all" behavior is Story 1.4's own deliberate design decision; only relevant once Story 2.5 wires up live `rebind()` from Settings — related to, but distinct from, the existing `HotkeyListener.rebind()` race-condition item above.
- **`SessionType.X11` detected but real adapter startup fails (no display, headless/SSH) → uncaught exception crashes the process instead of degrading gracefully** — `puntoieshruk/app.py`. Pre-existing gap in `main()`'s lack of top-level exception handling, present since Story 1.1, not introduced by Story 1.4; better scoped to Story 1.5 (failure logging design).
- **XWayland sessions self-report `XDG_SESSION_TYPE=wayland` and are routed to no-op adapters even though XWayland compat could leave X11 tooling functional** — `puntoieshruk/adapters/x11/session_detector.py`. This is exactly the deliberate fail-safe trade-off Story 1.4's own Design decisions section already resolves and justifies; noted for completeness only.

## Deferred from: code review of story-1-5-silently-log-adapter-and-core-failures-instead-of-showing-errors-to-the-user (2026-08-11)

- **`SessionType.X11` detected but real adapter startup fails (no display, headless/SSH) → uncaught exception crashes the process instead of degrading gracefully** — `puntoieshruk/app.py`. Explicitly **not** resolved by Story 1.5 — its own Design decisions section scopes this out (`main()`'s startup wiring is a separate concern from the hotkey-trigger-time failures AC 1/AC 2 describe). Still open; carried forward from Story 1.4's review.

## Deferred from: code review of story-1-5-silently-log-adapter-and-core-failures-instead-of-showing-errors-to-the-user, patch round (2026-08-11)

- **Unguarded race on `failure_log.py`'s `_loggers` cache dict** — concurrent calls to `log_failure()` resolving to the same not-yet-cached path could each attach a duplicate `RotatingFileHandler`, doubling every subsequent log line. Unreachable today — only one re-entrancy-locked thread (the hotkey listener's guarded trigger) ever calls `log_failure`; revisit once Epic 2 introduces real multi-threading (tray/Qt event loop).
- **`_resolve_log_path()`'s XDG-fallback logic is private and unreused** — `puntoieshruk/failure_log.py`. Story 2.7's single-instance lock file will need the identical `$XDG_STATE_HOME`-with-`~/.local/state`-fallback resolution; extracting a shared helper now would be premature abstraction for a single current caller.

## Deferred from: code review of story-2-4-open-settings-see-the-version-and-quit-from-the-tray-icon (2026-09-10)

- **`TrayIcon.show()` logs unavailable tray but calls `self.tray.show()` anyway** — `puntoieshruk/ui/tray_icon.py`. When `QSystemTrayIcon.isSystemTrayAvailable()` returns `False`, the code logs the failure but still proceeds to `show()`. An early `return` after the log would be safer. Pre-existing from Story 2.1, not introduced by Story 2.4.

## Deferred from: code review of story-2-3-launch-puntoieshruk-from-the-kde-application-menu (2026-09-10)

- **`icon.png` not included in `pip install --target` output** — `pyproject.toml` lacks `[tool.setuptools.package-data]`, so `puntoieshruk/ui/resources/icon.png` is not packaged by setuptools. `build.sh` line 28 copies from the pip-installed tree (`$STAGING/opt/puntoieshruk/lib/puntoieshruk/ui/resources/icon.png`), but that file won't exist after `pip install --target`. Pre-existing gap from Story 2.1/2.2 — fix by adding `[tool.setuptools.package-data]` with `puntoieshruk = ["ui/resources/*.png"]` to `pyproject.toml`.

## Deferred from: code review of story-2-1-show-a-tray-icon-while-the-app-is-running (2026-08-11)

- **No SIGINT/Ctrl+C handling for `qt_app.exec()`** — `puntoieshruk/app.py`. Qt's C++ event loop can swallow `KeyboardInterrupt`, a real behavioral change from the previous interruptible `time.sleep()` loop. No AC requires it; matters mainly for manual terminal-launched debugging sessions.
- **`main()`'s whole startup sequence (now including `QApplication`/`TrayIcon` construction) has no top-level exception handling** — `puntoieshruk/app.py`. Pre-existing gap already tracked from Stories 1.4/1.5's reviews (see above); not meaningfully worsened by this diff, just two more unguarded calls added to an already-unguarded sequence.
- **Whether the pynput listener thread is a daemon thread is unverified** — `puntoieshruk/adapters/x11/hotkey_listener.py`. Could block process exit once something can actually call `qt_app.quit()`. Unreachable today — no code path returns from `qt_app.exec()` yet; revisit once Story 2.4 adds a Quit action.
- **`QT_QPA_PLATFORM=offscreen` is set at the `tests/ui/test_tray_icon.py` module level, not in a shared `conftest.py`** — a future second Qt-touching test module could theoretically construct a real `QApplication` first. Unreachable today — no other test file imports PySide6 yet; revisit once a second Qt-touching test file exists (e.g. Story 2.4's Settings dialog).

## Deferred from: code review of story-2-5-change-the-global-hotkey-from-settings (2026-09-10)

- **Non-atomic file write in `save_settings` risks truncation on power loss** — `puntoieshruk/adapters/local/config_store.py`. `path.write_text()` is not atomic; process kill mid-write leaves truncated JSON. Standard fix is write-to-tempfile then `os.replace()`. General pattern concern, not specific to this diff.
- **TOCTOU in `load_settings` between `exists()` and `read_text()`** — `puntoieshruk/adapters/local/config_store.py`. File could be deleted between check and read. Single-user desktop app makes this unrealistic.
- **`rebind()` gap where no listener is active if `_start_listener` fails** — `puntoieshruk/adapters/x11/hotkey_listener.py`. Pre-existing; already tracked from Story 1.1 review. `stop()` is called before `_start_listener()`, so a failure leaves no active listener.
- **`assert` in `_start_listener` stripped by `python -O`** — `puntoieshruk/adapters/x11/hotkey_listener.py`. Pre-existing; should be a regular `if ... raise RuntimeError` check.
- **Concurrent rapid Apply clicks could fire `rebind` multiple times** — `puntoieshruk/ui/settings_dialog.py`. Apply button should be disabled during the apply operation to prevent interleaving.
- **`load_settings` return type is unvalidated `dict`** — `puntoieshruk/adapters/local/config_store.py`. No schema validation; hand-edited file with `"hotkey": 42` would produce downstream errors. General schema-validation concern.
