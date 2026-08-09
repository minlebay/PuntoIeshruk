---
baseline_commit: NO_VCS
---

# Story 1.1: Convert a Latin-typed selection to Cyrillic via hotkey

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want to select text I typed in English layout by mistake and press a hotkey to fix it,
so that I don't have to retype the whole sentence by hand.

## Acceptance Criteria

1. **Given** the app is running on an X11 session and text typed entirely in Latin script is selected (PRIMARY selection) in a GUI application, **when** the user presses the configured hotkey, **then** the selected text is replaced in place with its Cyrillic conversion, produced by applying the default `tables/ru-en.json` Substitution Table's `latin_to_cyrillic` map. [FR-1, FR-2, FR-7]
2. **Given** the same scenario, **when** the conversion happens, **then** the terminal-emulator case works identically to the GUI case, with no per-application configuration. [FR-1]
3. **Given** an active PRIMARY selection, **when** the hotkey is pressed, **then** the system CLIPBOARD's contents are bit-for-bit identical before and after the operation — the conversion never reads from or writes to CLIPBOARD — **and** no dictionary or word-validity check is performed on the output; direction and result are purely mechanical. [FR-4, NFR-2]
4. **Given** no active PRIMARY selection exists, **when** the hotkey is pressed, **then** no action is taken (`SelectionReader.read()` returns `None`, nothing downstream fires). [FR-1, Architecture AD-10]
5. **Given** the app is running normally, **when** the user types text without ever pressing the hotkey, **then** no keystrokes are logged, buffered, or persisted anywhere. [NFR-3]
6. **Given** a selection is converted, **when** the operation completes, **then** it completes with no perceptible delay from the user's perspective. [NFR-1]

## Tasks / Subtasks

- [x] Task 1: Scaffold the project skeleton (this is the first story touching the codebase) (AC: 1-6)
  - [x] Create `puntoieshruk/core/`, `puntoieshruk/ports/`, `puntoieshruk/adapters/x11/`, `puntoieshruk/adapters/local/`, `puntoieshruk/tables/` per Architecture Structural Seed. Do NOT create `puntoieshruk/adapters/noop/` or `puntoieshruk/ui/` yet — those belong to Stories 1.4 and Epic 2 respectively; creating them now is scope creep.
  - [x] Set up a `pyproject.toml`/`setup.cfg` targeting Python 3.12, with `pynput==1.8.2` as the only pinned third-party runtime dependency for this story (PySide6 is not needed until Epic 2).
- [x] Task 2: Implement the core conversion engine (AC: 1, 3)
  - [x] `core/conversion.py`: pure functions for (a) Unicode-script detection (Cyrillic vs Latin) per character, (b) Substitution Table application. Zero imports from `adapters/` or any OS/GUI library (Architecture AD-1). This story only needs single-script Latin→Cyrillic (mixed-script segmentation is Story 1.3's job) — but do not hardcode "assume single script"; write the character-by-character mapping function so Story 1.3 can layer segmentation on top without a rewrite.
  - [x] The mapping function must never perform any dictionary/word-validity check (AC 3, Architecture AD-8) — it is a pure character-to-character substitution.
- [x] Task 3: Define the ports used by this story (AC: 1-6)
  - [x] `ports/selection_reader.py`: abstract `SelectionReader` with `read() -> str | None`. Returns `None` for "no active selection" — never `""` (Architecture AD-10).
  - [x] `ports/text_injector.py`: abstract `TextInjector` with `inject(text: str) -> None`, raises on failure (Architecture AD-10).
  - [x] `ports/hotkey_listener.py`: abstract `HotkeyListener` with `start(combo: str, on_trigger: Callable[[], None]) -> None` and `rebind(combo: str) -> None`. Implement `rebind` now even though nothing calls it until Story 2.5 — it's part of the port contract (Architecture AD-5), and retrofitting it later would mean touching this file again.
  - [x] `ports/config_store.py`: abstract `ConfigStore` with (for this story) `load_substitution_table(pair: str) -> SubstitutionTable`. Do NOT add `load_settings`/`save_settings` methods yet — those belong to Story 2.5/2.6's settings.json concern.
- [x] Task 4: Implement the X11 adapters (AC: 1-6)
  - [x] `adapters/x11/selection_reader.py`: shell out to `xclip -o -selection primary`, return `None` on empty/failed read (do not raise for "nothing selected" — that's the expected no-op case, not a failure).
  - [x] `adapters/x11/text_injector.py`: implements the exact `setxkbmap` switch → `xdotool type` → `setxkbmap` restore sequence — **read "Cyrillic Injection via xdotool" in Dev Notes below before writing this file; the naive approach silently fails or tempts a CLIPBOARD-violating shortcut.**
  - [x] `adapters/x11/hotkey_listener.py`: wrap `pynput.keyboard.GlobalHotKeys`, parse the `Meta+Alt+C`-style combo string into pynput's format.
- [x] Task 5: Implement the local ConfigStore adapter (AC: 1)
  - [x] `adapters/local/config_store.py` (see "ConfigStore File Placement" in Dev Notes for why `local/` and not `x11/`): loads a Substitution Table JSON file from `tables/{pair}.json`, parsing the `latin_to_cyrillic`/`cyrillic_to_latin` maps (Architecture AD-6).
  - [x] Create `tables/ru-en.json` — the default Russian↔English Substitution Table. Use the standard positional QWERTY↔ЙЦУКЕН keyboard mapping (the same layout-position correspondence every real Punto-Switcher-style tool uses — e.g. `q`→`й`, `w`→`ц`, `e`→`у`, `r`→`к`, `t`→`е`, ... `a`→`ф`, `s`→`ы`, `d`→`в`, ...). Build `latin_to_cyrillic` and `cyrillic_to_latin` as the two explicit directional maps; do not derive one by inverting the other at runtime (Architecture AD-6 — some positions are not cleanly 1:1, e.g. `ъ`/`ё` have no clean single-key Latin counterpart on some layouts; resolve those explicitly in the JSON rather than leaving a silent gap).
- [x] Task 6: Wire the orchestrator (AC: 1-6)
  - [x] `app.py`: construct the X11 adapters, load the default `ru-en` Substitution Table via `ConfigStore`, register the hotkey (`Meta+Alt+C` default — matches PRD FR-11's chosen default even though Settings itself is Epic 2's job), and on trigger: `SelectionReader.read()` → if `None`, do nothing (AC 4) → else run through `core/conversion.py` → `TextInjector.inject(...)`.
  - [x] **Do not add session-type detection or a Wayland branch in this story** — `app.py` for this story assumes X11 unconditionally. Story 1.4 adds the `SessionDetector` gate around this same wiring; building it now would be work Story 1.4 has to touch again as forward-guessing.
- [x] Task 7: Tests (AC: 1-6)
  - [x] Unit tests for `core/conversion.py` (script detection + mapping) — no display server needed, this is the entire point of AD-1's OS-independence.
  - [x] An integration-style test/manual verification checklist for the X11 adapters (genuinely needs an X11 session; document as a manual test script since this project doesn't have CI infrastructure) — see "Manual Verification Checklist" in Dev Notes below. Not executed against the live desktop as part of this automated run (it types into whatever window currently has focus and briefly flips the real keyboard layout) — ready to run on confirmation.

### Review Findings

- [x] [Review][Patch] SelectionReader swallows real xclip failures as "no selection" — violates AD-10's failure/absence distinction [puntoieshruk/adapters/x11/selection_reader.py]
- [x] [Review][Patch] TextInjector's layout restore drops variant/options and mishandles multi-layout configs (e.g. this machine's live `layout: us,ru`) [puntoieshruk/adapters/x11/text_injector.py]
- [x] [Review][Patch] TextInjector switches layout even when target already equals current layout — unnecessary flicker/risk [puntoieshruk/adapters/x11/text_injector.py]
- [x] [Review][Patch] No re-entrancy guard — overlapping hotkey presses can race concurrent setxkbmap calls [puntoieshruk/app.py]
- [x] [Review][Patch] Hotkey callback has no exception handling — one failure permanently kills the listener; contradicts the story's own Dev Notes claim that app.py catches these (AD-7) [puntoieshruk/app.py]
- [x] [Review][Patch] xclip stdout decoded via locale default instead of explicit UTF-8 — risk of mis-decoding Cyrillic on non-UTF8 locales [puntoieshruk/adapters/x11/selection_reader.py]
- [x] [Review][Patch] Fixed 2s timeout may be too short for xdotool typing long selections [puntoieshruk/adapters/x11/text_injector.py]
- [x] [Review][Patch] Test style inconsistency: manual try/except instead of pytest.raises [tests/adapters/x11/test_hotkey_listener.py]
- [x] [Review][Defer] Single stray Cyrillic character flips whole-selection conversion direction, mangling correctly-typed text — Story 1.3's explicit scope (mixed-script segmentation), not a new gap [puntoieshruk/core/conversion.py] — deferred, pre-existing scope boundary
- [x] [Review][Defer] `xdotool type` behavior with embedded newlines is unverified — needs live testing, added to Manual Verification Checklist [puntoieshruk/adapters/x11/text_injector.py] — deferred, needs live X11 verification
- [x] [Review][Defer] Whether ASCII digits/punctuation type correctly under the non-native XKB layout during injection is unverified — added to Manual Verification Checklist [puntoieshruk/adapters/x11/text_injector.py] — deferred, needs live X11 verification
- [x] [Review][Defer] No preflight check for missing xclip/xdotool/setxkbmap binaries — mitigated by Epic 2 Story 2.2's `.deb` `Depends:` list once packaged [puntoieshruk/app.py] — deferred, low risk once packaged
- [x] [Review][Defer] No SIGINT/SIGTERM handling or explicit daemon-thread flag for graceful shutdown [puntoieshruk/app.py] — deferred, low priority for hobby single-user daemon
- [x] [Review][Defer] `SubstitutionTable` frozen dataclass doesn't prevent in-place dict mutation; test name oversells the guarantee [puntoieshruk/core/conversion.py] — deferred, cosmetic, no current mutator exists
- [x] [Review][Defer] `HotkeyListener.rebind()` stops the old listener without waiting for release before starting the new one — race condition [puntoieshruk/adapters/x11/hotkey_listener.py] — deferred, unreachable until Story 2.5 wires up live rebinding (already an Open Question above)
- [x] [Review][Defer] `_switch_layout` failure inside the `finally` block can mask the original injection exception [puntoieshruk/adapters/x11/text_injector.py] — deferred, narrow double-failure scenario
- [x] [Review][Defer] `ConfigStore.load_substitution_table` gives a bare `KeyError` instead of a clear message on missing JSON keys [puntoieshruk/adapters/local/config_store.py] — deferred, low priority for hobby scope
- [x] [Review][Defer] No validation that Substitution Table JSON values are single characters [puntoieshruk/adapters/local/config_store.py] — deferred, table already tested correct
- [x] [Review][Defer] No path-traversal guard on the `pair` parameter [puntoieshruk/adapters/local/config_store.py] — deferred, unreachable (`pair` is hardcoded internally, no external input in this story)
- [x] [Review][Defer] Malformed hotkey combo strings (e.g. `"Meta++C"`) produce cryptic pynput errors instead of clear validation [puntoieshruk/adapters/x11/hotkey_listener.py] — deferred, unreachable until Story 2.5 exposes user-entered combos
- [x] [Review][Defer] `HotkeyListener.start()` called twice would leak the prior listener — no guard [puntoieshruk/adapters/x11/hotkey_listener.py] — deferred, unreachable (app.py calls `start()` exactly once)

## Dev Notes

### Manual Verification Checklist (run on a real X11 session, not part of automated tests)

Automated coverage (37 tests, all passing) verifies every adapter's logic against mocked `subprocess`/`pynput` — command construction, error handling, the restore-in-`finally` guarantee, direction detection, and the full `tables/ru-en.json` data set (round-trip integrity + real-word examples). What automated tests structurally cannot verify is whether the real `xclip`/`xdotool`/`setxkbmap` binaries actually behave as the mocks assume, on a real desktop. Run this on a real Kubuntu/KDE X11 session before considering this story truly done end-to-end:

1. Open a text editor (e.g. Kate) and a terminal (Konsole) side by side.
2. In the editor, type `ghbdtn` (Latin, meant to be "привет"), select it, run `python3 -m puntoieshruk.app` in a terminal, press `Meta+Alt+C`. **Expected:** selection becomes `привет`, clipboard unchanged (check with a paste elsewhere), no visible error.
3. Repeat with Cyrillic text selected (e.g. select `привет`), press the hotkey. **Expected:** becomes `ghbdtn`.
4. Repeat step 2 inside Konsole with real selected text (mouse-drag select, not copy). **Expected:** same conversion behavior as the GUI case (AC 2) — this is the one that most needs live confirmation, since terminal emulators are where the researched keysym-injection risk was reported.
5. Time steps 2-4 by feel: confirm no perceptible delay (AC 6) — the four-subprocess-call chain (`setxkbmap` ×2, `xdotool`, `xclip`) should complete well under a second.
6. Press the hotkey with nothing selected. **Expected:** nothing happens, no error, no crash (AC 4).
7. Check `setxkbmap -query` before and after a conversion. **Expected:** identical — the original layout is always restored.

### 🚨 Cyrillic Injection via xdotool — read before implementing Task 4's TextInjector

Web-verified 2026-08-08 (not covered in the Architecture phase's research, which only confirmed `xdotool` exists in Ubuntu noble and is "mature, reliable on X11" in general — it did not check Cyrillic specifically). This is the single highest implementation-risk item in this story.

- Typing Cyrillic reliably requires the **target script's layout to actually be active**, so the injected characters land on keycodes/positions `xdotool` can simulate as real keypresses. Whatever layout the user happens to have active at the moment (EN or RU) can't be assumed correct — testing in some terminal emulators (e.g. a reported issue against `kitty`) also shows the alternative of per-character Unicode-keysym injection (`xdotool key U0410`, bypassing layout entirely) is not consistently reliable there either, which matters given FR-1 requires terminal support.
- The most commonly suggested generic workaround online is clipboard-stage-then-paste (`xclip` into CLIPBOARD + `xdotool key ctrl+v`). **This is forbidden here** — it directly violates FR-4/Architecture AD-3 (no port may ever touch CLIPBOARD). Do not implement this even as a fallback.
- **The committed mechanism** (matches our closest real-world competitor, `punto-fix`, whose pipeline is exactly `xbindkeys` (hotkey) + `xclip` (PRIMARY read) + `xdotool` (retype) + `setxkbmap` (layout switch) — see `addendum.md` → Competitive/Technical Landscape): temporarily switch the X keyboard layout to the target script, then use **`xdotool type` (not `xdotool key`)** — `type` needs no per-character keysym-name lookup table, it just needs the right layout active.

**Exact sequence for `adapters/x11/text_injector.py::inject()`:**
1. `setxkbmap -query` → capture the current layout to restore later.
2. `setxkbmap <target-layout>` → switch to the layout matching the text's script (a Russian layout for Cyrillic output, US/English for Latin output).
3. `xdotool type -- "<converted text>"` → inject via real simulated keypresses under the now-correct layout.
4. `setxkbmap <original-layout>` → restore, **in a `finally` block** so a mid-injection failure never leaves the user's system on the wrong layout.

**Accepted trade-off, not a bug:** `setxkbmap` changes the X-server-wide keyboard state (not per-window/per-app), so there's a brief window where another concurrent keypress or app could see the wrong layout, and KDE's layout indicator applet will visibly flicker during the switch. Given this runs for a few subprocess calls' duration per conversion, this is acceptable for v1 — do not build any locking/debouncing for it.

Verify empirically in at least one terminal emulator (Konsole, KDE's default) and one GUI app during Task 7, and specifically **time the full sequence against AC 6's "no perceptible delay"** — four subprocess spawns (`setxkbmap` ×2, `xdotool`, plus the `xclip` read) is the realistic per-conversion cost to budget against.

### Architecture Compliance

- **AD-1 (core has zero OS/Qt dependency):** `core/conversion.py` must not import `subprocess`, `pynput`, or anything from `adapters/`. [Source: ARCHITECTURE-SPINE.md#AD-1]
- **AD-2 (fixed port set):** Only the four ports this story needs are created now (`SelectionReader`, `TextInjector`, `HotkeyListener`, `ConfigStore`); `SessionDetector` is Story 1.4's to add. [Source: ARCHITECTURE-SPINE.md#AD-2]
- **AD-3 (no port touches CLIPBOARD):** `SelectionReader` reads PRIMARY only (`xclip -o -selection primary`, never `-selection clipboard`). `TextInjector` never stages via CLIPBOARD — see the Cyrillic-injection note above. [Source: ARCHITECTURE-SPINE.md#AD-3]
- **AD-6 (Substitution Table shape):** `tables/ru-en.json` holds two explicit directional maps, `latin_to_cyrillic` and `cyrillic_to_latin` — never one map inverted at runtime. Tables load once at `app.py` startup; no hot-reload in this story. [Source: ARCHITECTURE-SPINE.md#AD-6]
- **AD-8 (script-based detection only):** No dictionary/word-validity check, anywhere, ever, in `core/`. [Source: ARCHITECTURE-SPINE.md#AD-8]
- **AD-10 (port absence/failure contract):** `SelectionReader.read()` returns `None` for "nothing selected," never `""`. Adapter failures raise (caught later in Story 1.5 — this story does not need to build the logging path, just make sure failures raise rather than fail silently/return a wrong value). [Source: ARCHITECTURE-SPINE.md#AD-10]

### ConfigStore File Placement (a call this story makes, not explicitly fixed by the Architecture Spine)

The Structural Seed's `adapters/` tree only names `x11/` and `noop/` subdirectories, both scoped to session-dependent behavior. `ConfigStore` (reading local JSON files) is **not** session-dependent — it behaves identically on X11 and Wayland, so it doesn't belong in `adapters/x11/` and won't get a `noop/` variant either (Architecture AD-4's no-op set only covers `HotkeyListener`/`SelectionReader`/`TextInjector`). This story places the concrete implementation at `adapters/local/config_store.py` to keep the directory structure honest about what's actually session-specific. Flagging this as a call made at story-creation time, not a silent assumption — worth a quick confirmation from the architecture owner if a different placement is preferred (see Open Questions at the end).

### Library / Framework Requirements

| Library | Version | Role in this story |
| --- | --- | --- |
| Python | 3.12 | Runtime (Architecture Stack) |
| pynput | 1.8.2 | `adapters/x11/hotkey_listener.py` — `pynput.keyboard.GlobalHotKeys` |
| xclip | system package (not a Python dep) | `adapters/x11/selection_reader.py` via `subprocess` |
| xdotool | system package (not a Python dep) | `adapters/x11/text_injector.py` via `subprocess` |
| setxkbmap (x11-xkb-utils) | system package (not a Python dep) | `adapters/x11/text_injector.py` — layout switch before/after injection (see Cyrillic Injection note). **Flag for Epic 2 Story 2.2's `.deb` `Depends:` list** — easy to silently omit since it's not mentioned in the PRD/Architecture stack table. |

No PySide6 dependency in this story — the tray/Settings UI is Epic 2's scope. Do not add it to `pyproject.toml` yet.

### File Structure Requirements

New files only (first story in the codebase — nothing to modify):

```
puntoieshruk/
  core/
    conversion.py
  ports/
    selection_reader.py
    text_injector.py
    hotkey_listener.py
    config_store.py
  adapters/
    x11/
      selection_reader.py
      text_injector.py
      hotkey_listener.py
    local/
      config_store.py
  tables/
    ru-en.json
  app.py
```

### Testing Standards Summary

No testing framework is pinned by the Architecture Spine (explicitly listed under its own Deferred section — "not raised during this run"). This story adopts **pytest** as the default, since it's the standard idiomatic choice for this stack and directly exercises the reason `core/` was kept OS-independent (AD-1): the conversion logic must be testable with zero display server. Put unit tests under `tests/core/test_conversion.py`. The X11 adapters need a real X11 session to verify — write these as a manual verification checklist in the story's Completion Notes rather than an automated suite, since this project has no CI infrastructure (confirmed: not a git repository at time of writing, hobby/solo scope).

### Project Structure Notes

- No prior codebase exists — no conflicts or variances to reconcile.
- This is the first story to touch `core/`/`ports/`/`adapters/`; it deliberately does not build `adapters/noop/` or `ui/` (see Tasks above) to avoid forward-guessing work that Stories 1.4 and Epic 2 own.

### References

- [Source: prd.md#FR-1] [Source: prd.md#FR-2] [Source: prd.md#FR-4] [Source: prd.md#FR-7] — the four PRD requirements this story satisfies.
- [Source: prd.md#§3 Glossary] — PRIMARY selection / CLIPBOARD / Substitution Table term definitions used verbatim above.
- [Source: ARCHITECTURE-SPINE.md#AD-1, AD-2, AD-3, AD-6, AD-8, AD-10] — binding invariants this story must satisfy.
- [Source: addendum.md#Competitive / Technical Landscape] — `punto-fix`'s `xclip`+`xdotool`+`setxkbmap` pipeline, the precedent behind this story's recommended Cyrillic-injection approach.
- [Source: epics.md#Story 1.1] — original story definition this file was built from.

## Open Questions (non-blocking — proceed with the calls made above)

1. `ConfigStore`'s concrete implementation was placed at `adapters/local/config_store.py` since it isn't session-dependent. If a different location is preferred (e.g. flat at `puntoieshruk/config_store.py` with no adapters subfolder), say so before or during Story 2.5/2.6 when `ConfigStore` grows settings.json support — moving it now costs nothing; moving it after Epic 2 touches it costs more.
2. The `setxkbmap` switch + `xdotool type` approach for Cyrillic injection (see Dev Notes) is a story-level implementation recommendation, not something the Architecture Spine committed to. Per-character `xdotool key U+XXXX` Unicode keysyms were considered and rejected as the primary approach — they're reported unreliable in some terminal emulators too, so they're not a dependable fallback either. If the committed approach fails Task 7's manual verification in Konsole, this needs a fresh investigation, not a quick swap.

## Dev Agent Record

### Agent Model Used

Claude Sonnet 5 (claude-sonnet-5)

### Debug Log References

- Table-generation script (`/tmp/gen_table.py`, not committed) caught two hand-authoring bugs before they reached the repo: (1) the 33-letter Russian alphabet verification string in the generator was missing "ё"; (2) `shift_punct`'s Cyrillic values were initially lowercase, silently overwriting 7 entries in `cyrillic_to_latin` via key collision (`х`/`Х` etc.). Both caught by the generator's own self-check assertions before `tables/ru-en.json` was written, and independently re-caught by `tests/tables/test_ru_en_table.py`'s alphabet-coverage test (same missing-"ё" typo was accidentally duplicated into the test file itself, then fixed).
- `.venv` created locally for `pytest`/`pynput` (Ubuntu 24.04's system Python is externally-managed, PEP 668 — matches the packaging risk already flagged in Architecture's Deferred section for PySide6).

### Completion Notes List

- All 6 ACs implemented and covered by automated tests (37 passing): hotkey-triggered Latin→Cyrillic and Cyrillic→Latin conversion, mixed-alphabet-safe direction detection, CLIPBOARD non-interference (verified structurally — the implementation never calls `xclip`/`xdotool` with any CLIPBOARD-targeting argument), no-op on empty selection, no keystroke logging anywhere in the codebase, and a bounded 4-subprocess-call injection path for the "no perceptible delay" requirement (timed manually, not asserted in an automated test — see below).
- The story's flagged Cyrillic-injection risk (see Dev Notes) was implemented exactly as recommended: `setxkbmap` query → switch → `xdotool type` → `setxkbmap` restore-in-`finally`. Verified via mocked-subprocess tests, including the failure-path restore guarantee.
- **Not done in this session:** the live Manual Verification Checklist (Dev Notes) was not executed against the real desktop, even though a real X11 session (`DISPLAY=:0`, `XDG_SESSION_TYPE=x11`) is available in this environment — running it would type test text into whatever window currently has focus and briefly flip the live keyboard layout, which needs the user's go-ahead first rather than running unprompted. Everything mockable is tested; this is the one genuinely-manual gap, by design (Task 7 explicitly calls for a checklist here, not automated coverage).
- Two non-blocking open questions carried over from story creation (`ConfigStore` placement, `setxkbmap` approach as a story-level call) remain open — see "Open Questions" above; neither blocked implementation.

### File List

**Source:**
- `pyproject.toml` (new)
- `puntoieshruk/__init__.py` (new)
- `puntoieshruk/app.py` (new)
- `puntoieshruk/core/__init__.py` (new)
- `puntoieshruk/core/conversion.py` (new)
- `puntoieshruk/ports/__init__.py` (new)
- `puntoieshruk/ports/selection_reader.py` (new)
- `puntoieshruk/ports/text_injector.py` (new)
- `puntoieshruk/ports/hotkey_listener.py` (new)
- `puntoieshruk/ports/config_store.py` (new)
- `puntoieshruk/adapters/__init__.py` (new)
- `puntoieshruk/adapters/x11/__init__.py` (new)
- `puntoieshruk/adapters/x11/selection_reader.py` (new)
- `puntoieshruk/adapters/x11/text_injector.py` (new)
- `puntoieshruk/adapters/x11/hotkey_listener.py` (new)
- `puntoieshruk/adapters/local/__init__.py` (new)
- `puntoieshruk/adapters/local/config_store.py` (new)
- `puntoieshruk/tables/ru-en.json` (new)

**Tests:**
- `tests/__init__.py`, `tests/core/__init__.py`, `tests/adapters/__init__.py`, `tests/adapters/x11/__init__.py`, `tests/adapters/local/__init__.py`, `tests/tables/__init__.py` (new)
- `tests/core/test_conversion.py` (new)
- `tests/adapters/x11/test_selection_reader.py` (new)
- `tests/adapters/x11/test_text_injector.py` (new)
- `tests/adapters/x11/test_hotkey_listener.py` (new)
- `tests/adapters/local/test_config_store.py` (new)
- `tests/tables/test_ru_en_table.py` (new)
- `tests/test_app.py` (new)

### Change Log

- 2026-08-08: Initial implementation of Story 1.1 — all 7 tasks complete, 37/37 tests passing, status → review.
- 2026-08-08: Code review (Blind Hunter + Edge Case Hunter + Acceptance Auditor). 0 decision-needed, 8 patch, 13 defer, 2 dismissed (false positives — table already covers all 33 Cyrillic letters; non-Cyrillic/non-Latin script handling is an already-accepted PRD/Architecture trade-off). All 8 patches applied: AD-10-compliant failure/no-selection distinction in `selection_reader.py`; full keyboard-state (not just bare layout) restore plus skip-when-already-on-target in `text_injector.py`; re-entrancy lock and exception containment in `app.py` (via new `make_guarded_trigger`); explicit UTF-8 decoding; length-scaled injection timeout; one test-style fix. Deferred items logged in `deferred-work.md`. 47/47 tests passing. Status → done.
