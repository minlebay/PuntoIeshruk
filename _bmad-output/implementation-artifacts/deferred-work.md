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

- **Partial injection on mid-segment `xdotool`/`setxkbmap` failure is now reachable per-segment and untested, with no user feedback** per AD-7's silent-failure design — `puntoieshruk/adapters/x11/text_injector.py`. Best paired with Story 1.5 (failure logging design), not this story.
- **`_classify_for_injection`'s `.isalpha()`/Unicode-block heuristic misroutes non-Cyrillic alphabetic characters** (CJK, Greek, Hebrew, accented Latin) to the "us" layout — `puntoieshruk/adapters/x11/text_injector.py`. Unreachable until a future non-Latin/Cyrillic Substitution Table exists.
- **Cyrillic Unicode-block check (0x0400–0x04FF) excludes the Cyrillic Supplement block (U+0500–052F)** — `puntoieshruk/adapters/x11/text_injector.py`. Same future-table caveat as above; current `ru-en.json` never emits these characters.
- **`segment_for_conversion`'s classifier has undefined precedence if a character were ever a key in both `latin_to_cyrillic` and `cyrillic_to_latin`** — `puntoieshruk/core/conversion.py`. A table-loading validation concern, not this story's segmentation logic.
- **`switched` flag is "sticky"** — triggers a final restore even when the net layout change returns to the original (e.g. ru → us → ru) — `puntoieshruk/adapters/x11/text_injector.py`. Narrow case, not worth the added bookkeeping.
- **`_restore_state` raising inside `finally` can mask the original exception** — `puntoieshruk/adapters/x11/text_injector.py`. Already logged from Story 1.1's review; unchanged by this diff, though more subprocess calls per injection now widen the window slightly.

### Resolved by this story

- ~~**Single stray Cyrillic character flips whole-selection conversion direction**, mangling correctly-typed text~~ — resolved. Story 1.3 replaced whole-string `detect_direction()` with per-segment, table-aware segmentation (`segment_by_script`/`segment_for_conversion`), so this class of bug no longer exists.
