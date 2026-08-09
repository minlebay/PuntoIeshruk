# Deferred Work

## Deferred from: code review of story-1-1-convert-a-latin-typed-selection-to-cyrillic-via-hotkey (2026-08-08)

- **Single stray Cyrillic character flips whole-selection conversion direction**, mangling correctly-typed text — `puntoieshruk/core/conversion.py`. This is Story 1.3's explicit scope (mixed-script segmentation), not a new gap introduced by Story 1.1.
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
