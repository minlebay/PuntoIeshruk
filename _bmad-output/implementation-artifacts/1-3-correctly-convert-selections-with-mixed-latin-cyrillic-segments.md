---
baseline_commit: NO_VCS
---

# Story 1.3: Correctly convert selections with mixed Latin/Cyrillic segments

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want a selection that mixes both alphabets (e.g. a sentence with an English word in it) to still convert sensibly,
so that I don't have to manually split my selection by language.

## Acceptance Criteria

1. **Given** a selection containing both Latin and Cyrillic segments, **when** the user presses the hotkey, **then** each segment is converted independently according to its own script — Latin segments become Cyrillic and Cyrillic segments become Latin, in one operation. [FR-3]
2. **Given** a selection with a correctly-typed Latin fragment (e.g. a file path or command) adjacent to Cyrillic text, **when** the hotkey is pressed, **then** that fragment is still converted along with the rest — no whitelist or preservation logic exists, mangling is the accepted, by-design behavior. [FR-3]
3. **Given** non-alphabetic characters (digits, punctuation, whitespace) within a mixed selection, **when** segments are determined, **then** these characters are script-neutral: they never start a new segment on their own and join whichever script-bearing segment they're adjacent to. [Architecture AD-8]

## ⚠️ Read this before writing any code — this story is genuinely architectural, not a small extension

Stories 1.1/1.2 built `core/conversion.py::convert_text()` to pick **one** direction for the **whole** selection (`detect_direction()` returns LATIN or CYRILLIC based on whether any Cyrillic character is present, then the whole string is run through one mapping). That was correct for single-script input, but it is fundamentally the wrong shape for this story: mixed input needs **per-segment** direction, not one whole-string direction. This story replaces the whole-string mechanism with real segmentation — it is not an incremental tweak, `detect_direction()` and its dedicated test class are being **removed and superseded**, not extended (see Task 2).

### The design (work it out on paper before coding — this is the crux of the story)

**Segmentation must be Substitution-Table-aware, not a pure Unicode-block check.** The table (`tables/ru-en.json`) has punctuation-position keys — `[`, `]`, `;`, `'`, `,`, `.`, `` ` `` (and their shifted forms) — that map to real Cyrillic letters (х, ъ, ж, э, б, ю, ё) despite not being alphabetic. If segmentation classified script by `.isalpha()` / Unicode range alone, these keys would be misclassified as "neutral" and never converted, breaking the exact table Story 1.1 built. **Classify a character's script by which Substitution Table map it's a key in** — `latin_to_cyrillic` → LATIN, `cyrillic_to_latin` → CYRILLIC, neither → NEUTRAL.

**Neutral-character attachment rule (AC 3):** a neutral run between two *differing*-script segments attaches **forward**, to the segment that follows it (simplest deterministic rule — and since neutral characters are never table keys, they pass through unchanged regardless of which segment "claims" them, so this choice never affects the converted *output*, only internal bookkeeping). A **trailing** neutral run (nothing follows) attaches to the last segment. An **all-neutral** string (no script-bearing character anywhere, e.g. `"12345"`) produces a single NEUTRAL segment that passes through unchanged — this must keep working exactly as Story 1.2 left it.

**🚨 Same-script segments separated by a neutral run must COALESCE into one segment, not stay split.** `"hello world"` (space is neutral, both `"hello"` and `"world"` are LATIN) must produce **one** LATIN segment `"hello world"`, not two LATIN segments with the space orphaned. The rule: when a script-bearing character arrives and its script **matches the currently-open segment's script**, append the pending neutral run *and* the character to that same open segment — do **not** flush/start a new segment. Only flush and start a new segment when the incoming script **differs** from the currently-open one. Same logic applies to table keys: with the real table, `"docs[1]"` (`[` is a LATIN table key, `1` is neutral) is **one** LATIN segment `"docs[1]"`, not two. Get this wrong and per-segment injection (Task 3) will do redundant, pointless layout-switch round-trips for every neutral gap inside a single-script run — correct, but wasteful and harder to test cleanly.

**🚨 The injection-side consequence — do not skip this, it's the part most likely to be missed:** once conversion is genuinely per-segment, the *converted output* can itself be genuinely mixed-script for the first time (a selection with both scripts converts to a result with both scripts too, just swapped). `adapters/x11/text_injector.py::X11TextInjector.inject()` currently does **one** `setxkbmap` switch for the **whole** string (`_LAYOUT_FOR_SCRIPT[detect_direction(text)]`). That is now wrong: typing a Cyrillic run under a `ru` layout works, but the same call cannot also correctly type an adjacent Latin run without switching back. **`inject()` must segment its input and switch layout once per segment**, typing each run in turn, or the feature will produce a *correct in-memory conversion that types wrong on the real desktop* — silently defeating the entire point of this story. This was flagged as a deferred, "not reachable yet" risk during Story 1.1's code review (mixed output was impossible before this story); it becomes real and in-scope here.

**🚨🚨 The "skip switch if already on target" optimization from Story 1.1 does NOT port over unchanged — reusing it naively is a real bug, not a style choice.** Story 1.1's comparison was `needs_switch = original_state.layout != target_layout`, correct for exactly one switch against a frozen "original" snapshot. Per-segment, that same comparison is wrong: walk `привет config.yaml` starting from `layout: us` → segment 1 (CYRILLIC `привет`) switches to `ru` (differs from original `us`) → segment 2 (LATIN ` config.yaml`) compares its target `us` against the *frozen original* `us` → sees no difference → **skips the switch** → but the keyboard is still actually on `ru` from segment 1 → `config.yaml` types as garbage under the Russian layout. Track a **running "current layout" variable**, initialized to `original_state.layout` and updated to the target layout every time an actual switch happens; compare each segment's target against *that*, not against the frozen original. Restore (`finally`) still uses `original_state` (the true starting point) — only the per-segment skip-decision needs the running tracker, not the restore.

For injection-side segmentation, table-membership isn't needed — post-conversion, a Cyrillic segment is literally made of Cyrillic Unicode codepoints and a Latin segment is literally plain ASCII letters, never an ambiguous placeholder like `[`. Use a **simple** classifier here (Cyrillic Unicode block → CYRILLIC; alphabetic and not Cyrillic → LATIN; anything else → NEUTRAL) — different from, and simpler than, the core conversion-side classifier. Reuse the same generic run-length segmentation *algorithm* for both (see Task 1's `segment_by_script` helper), parameterized by a different classifier function each time — don't write the merge/attach logic twice.

## Tasks / Subtasks

- [x] Task 1: Rewrite `core/conversion.py` for per-segment, table-aware conversion (AC: 1, 2, 3)
  - [x] Add `Script.NEUTRAL` to the existing `Script` enum (alongside `LATIN`, `CYRILLIC`).
  - [x] Add a generic `segment_by_script(text: str, classify: Callable[[str], Script]) -> list[tuple[Script, str]]` — the run-length segmentation + neutral-attachment algorithm described above, parameterized by a classifier callable so both this story's two use sites (conversion-side, injection-side) share one implementation.
  - [x] Add a table-aware classifier (`char in table.latin_to_cyrillic` → LATIN, `char in table.cyrillic_to_latin` → CYRILLIC, else NEUTRAL) and a `segment_for_conversion(text, table)` wrapper that calls `segment_by_script` with it.
  - [x] Rewrite `convert_text(text, table)` to segment via `segment_for_conversion`, then convert each segment through its own mapping (NEUTRAL segments pass through unchanged), concatenating the results. Single-script input must produce byte-identical output to the old implementation (this is what keeps Stories 1.1/1.2's existing behavior intact — verify with their existing tests, which must all still pass unmodified).
- [x] Task 2: Remove the now-superseded `detect_direction()` (AC: 1, 2, 3)
  - [x] Delete `detect_direction()` from `core/conversion.py` — it has no remaining caller after Task 1 and Task 3 (whole-string direction is not a meaningful concept once conversion and injection are both per-segment). This is a deliberate API removal, not an oversight — do not leave it in "just in case."
  - [x] Remove `tests/core/test_conversion.py::TestDetectDirection` (5 tests) — its behavior is superseded by Task 4's new segmentation tests, not left uncovered.
- [x] Task 3: Make `X11TextInjector.inject()` segment its input for layout switching (AC: 1)
  - [x] Add the simple Unicode-block-based classifier described above (local to `text_injector.py` — it's a different, simpler rule than core's table-aware one, don't try to unify them into one classifier).
  - [x] Rewrite `inject()` to call `segment_by_script(text, <simple classifier>)`, then for each non-NEUTRAL segment: switch to that segment's layout **only if it differs from a running "current layout" tracker** (initialized to `original_state.layout`, updated after every actual switch — see the 🚨🚨 note above; do **not** compare against the frozen `original_state` per segment, that reintroduces the bug), then `xdotool type` just that segment's text, before moving to the next. NEUTRAL-only input (or a lone NEUTRAL segment) needs no layout switch at all — type it under whatever layout is already active.
  - [x] Preserve every existing guarantee: never touch CLIPBOARD, always restore the original full keyboard state (layout+variant+options) via `original_state` in a `finally` block — **conditional on whether any switch happened across the whole loop** (generalizing Story 1.1's single `needs_switch` bool to "did at least one segment trigger a switch"), regardless of how many segments were processed or where a failure occurred. Compute the length-scaled timeout **once**, from the full original text, and reuse that same value verbatim for every per-segment `xdotool type` call (not a smaller value per segment, not an aggregate/prorated scheme).
- [x] Task 4: Core-level tests for segmentation and mixed conversion (AC: 1, 2, 3)
  - [x] Replace `TestDetectDirection` with tests for `segment_by_script`/`segment_for_conversion`: alternating Latin/Cyrillic segments, a neutral run between two differing segments (attaches forward), a trailing neutral run (attaches to the last segment), a leading neutral run before the first segment, an all-neutral string (single NEUTRAL segment), a punctuation-position key (e.g. `[`) correctly classified as LATIN (script-bearing), not neutral, and — the coalescing case — a neutral run between two **same**-script segments (e.g. `"hello world"`) producing **one** segment, not two.
  - [x] `convert_text` tests: a genuinely mixed selection (each part converted independently, not the whole string flipped one way); AC 2's case — a Latin fragment resembling correctly-typed English adjacent to Cyrillic text gets mangled along with the rest, no preservation; re-run Story 1.1/1.2's existing single-script examples (`"ghbdtn"` → `"привет"` and reverse) to confirm byte-identical output after the rewrite.
- [x] Task 5: Injection-level tests for per-segment layout switching (AC: 1)
  - [x] Mocked-subprocess tests in `tests/adapters/x11/test_text_injector.py`: a two-segment mixed string (differing scripts) produces exactly one `setxkbmap` switch + `xdotool type` pair per segment, in order, with exactly one final restore covering the full original state; a **three-segment** case where segment 1 and segment 3 share the same script but segment 2 differs (e.g. Cyrillic → Latin → Cyrillic) — this is the exact scenario the layout-tracker bug above would silently mis-handle, so assert the full switch sequence explicitly, not just the final state; an all-neutral string does zero `setxkbmap` switches; the "already on target layout" skip-optimization still applies per-segment against the *running* tracker, not just for single-segment input.
- [x] Task 6: Extend the Manual Verification Checklist with a mixed-script case (AC: 1, 2)
  - [x] Add a step: select a mixed string containing both a Cyrillic word and a Latin file-path-like fragment (e.g. `привет config.yaml`), press the hotkey, confirm both parts convert and the Latin fragment is mangled as expected (not preserved) — both in a GUI editor and Konsole.
- [x] Task 7: Run the full test suite and confirm no regressions (AC: 1, 2, 3)
  - [x] `pytest` must be 100% green, including every existing Story 1.1/1.2 test (none should need behavior changes — `TestDetectDirection`'s removal in Task 2 is the only expected test-file structural change beyond additions).

## Dev Notes

### Architecture Compliance

- **AD-8 (mechanical, script-based only):** Segmentation and conversion remain purely mechanical — no dictionary/word-validity checks anywhere, consistent with Stories 1.1/1.2. The neutral-attachment rule is itself an AD-8 requirement (PRD FR-3 restated architecturally). [Source: ARCHITECTURE-SPINE.md#AD-8]
- **AD-3 (no port touches CLIPBOARD):** Unaffected by this story's changes — `X11TextInjector` still never stages via CLIPBOARD; per-segment injection uses the same direct `xdotool type` mechanism as before, just called once per segment instead of once per whole string. [Source: ARCHITECTURE-SPINE.md#AD-3]
- **AD-1 (core has zero OS/Qt dependency):** `segment_by_script` and `segment_for_conversion` stay in `core/conversion.py` with zero `subprocess`/adapter imports, same as the rest of the module. `text_injector.py` importing `Script` and `segment_by_script` *from* core is fine (adapters depending on core is the expected direction); core must never import from `adapters/`. [Source: ARCHITECTURE-SPINE.md#AD-1]
- **AD-6 (Substitution Table shape):** No change — still two explicit directional maps, loaded once at startup. This story only changes how `convert_text` walks the table's keys, not the table's own shape or loading. [Source: ARCHITECTURE-SPINE.md#AD-6]

### Why `detect_direction()` is being removed, not deprecated-in-place

Leaving an unused public function "just in case" is exactly the kind of speculative surface this codebase avoids elsewhere (see Story 1.1/1.2's own restraint about not building ahead of need). `detect_direction()`'s only two call sites — `convert_text()` and `X11TextInjector.inject()` — are both being rewritten in this story to operate per-segment; a whole-string "direction" is not a concept the post-1.3 codebase has a use for. If a future story needs a whole-string preview or classification, it can be built then, from the segmentation primitives this story adds, which are strictly more general.

### Library / Framework Requirements

None beyond what Stories 1.1/1.2 already established. No new dependency.

### File Structure Requirements

Only existing files change — no new files:

```
puntoieshruk/
  core/
    conversion.py         # Script gains NEUTRAL; detect_direction removed;
                           # segment_by_script + segment_for_conversion added;
                           # convert_text rewritten to segment-and-convert
  adapters/x11/
    text_injector.py       # inject() rewritten to segment + switch per run
tests/
  core/test_conversion.py           # TestDetectDirection removed, segmentation tests added
  adapters/x11/test_text_injector.py # per-segment injection tests added
```

### Testing Standards Summary

Same as Stories 1.1/1.2: pytest via `.venv/bin/python -m pytest tests/ -q`. This story is almost entirely covered by core-level unit tests (segmentation is pure logic, zero display server needed) plus mocked-subprocess injection tests — no new manual-only surface beyond one added checklist step (Task 6).

### Manual Verification Checklist (extends Stories 1.1/1.2's)

Add to the existing checklist (steps 1-10 already cover single-script Latin and Cyrillic cases):

11. Select a mixed selection like `привет config.yaml` in Kate, press the hotkey. **Expected:** `привет` converts to `ghbdtn`-equivalent Latin, `config.yaml` converts (mangled) to Cyrillic, both parts visibly changed, no crash, no partial/garbled typing from a wrong-layout segment.
12. Repeat in Konsole. **Expected:** same result — this is the one that most needs live confirmation, since it's the first time injection ever needs more than one layout switch per hotkey press.

Not executed against the live desktop as part of this automated run, same reason as Stories 1.1/1.2 (needs the user's go-ahead before injecting real keystrokes into the focused window).

### Previous Story Intelligence (Stories 1.1 & 1.2)

- Story 1.1's code review flagged "mixed-script text passed to text_injector — layout switch only handles single dominant script" as a **deferred** finding, explicitly because it was unreachable before per-segment conversion existed. This story is exactly where that deferred item becomes real — Task 3 resolves it. Don't be surprised to find it referenced in `deferred-work.md`; it can be marked resolved once Task 3 lands.
- Story 1.1 also deferred "whether ASCII digits/punctuation type correctly under the non-native XKB layout" — still open, still relevant, now more likely to actually occur (a neutral run inside a Cyrillic segment types under `ru` layout). Covered by this story's Manual Verification Checklist addition, not by new code — no automated fix attempted, consistent with how Story 1.1 left it.
- Story 1.1's `X11TextInjector` already has the "skip switch if already on target layout" and "always restore in `finally`" guarantees (added during Story 1.1's code review) — Task 3 must preserve both while adding per-segment iteration, not regress them.
- Dev environment: still no git repository (`baseline_commit: NO_VCS`); `.venv` holds `pytest`/`pynput`.

### References

- [Source: prd.md#FR-3] — the PRD requirement this story satisfies.
- [Source: ARCHITECTURE-SPINE.md#AD-1, AD-3, AD-6, AD-8] — binding invariants.
- [Source: epics.md#Story 1.3] — original story definition this file was built from.
- [Source: 1-1-convert-a-latin-typed-selection-to-cyrillic-via-hotkey.md] — `X11TextInjector`'s existing layout-switch/restore mechanics, and the deferred mixed-script injection finding this story resolves.
- [Source: puntoieshruk/core/conversion.py, puntoieshruk/adapters/x11/text_injector.py] — read both completely before starting; this story rewrites significant parts of both.

## Open Questions

None. (The "`[` inside a run of digits" ambiguity flagged in an earlier draft of this story is resolved above by the explicit same-script-coalescing rule: `[` is a LATIN table key, so `[1]`-style content coalesces into one LATIN segment with the digits attached, not a fresh segment per neutral gap.)

## Dev Agent Record

### Agent Model Used

Claude Sonnet 5 (claude-sonnet-5)

### Debug Log References

- During story-spec review (before any code was written), identified a critical bug in the naively-ported "skip switch if already on target" optimization: comparing each segment's target layout against the frozen `original_state.layout` (Story 1.1's approach) instead of a running "current layout" tracker would silently skip a needed switch-back for a later segment sharing the original layout (e.g. `привет config.yaml` starting from `us`: segment 2's target `us` would wrongly look like a no-op against the frozen original, even though segment 1 already switched away to `ru`). Fixed in the design before implementation — `text_injector.py::inject()` uses a running `current_layout` variable, updated on every actual switch, compared per-segment; `finally` restore still uses the true frozen `original_state`.
- While writing the three-segment injector test (`test_three_segments_where_first_and_third_share_script_switch_correctly`), an initial filter `[c for c in calls if len(c) == 2 and c[0] == "setxkbmap"]` incorrectly matched the `["setxkbmap", "-query"]` call (also length 2). Fixed by adding `and c[1] != "-query"` to the filter.

### Completion Notes List

- Replaced Story 1.1/1.2's whole-string `detect_direction()` mechanism with genuine per-segment segmentation: `Script.NEUTRAL` added to the enum; a generic `segment_by_script(text, classify)` run-length segmenter (neutral runs attach forward to a following differing-script segment, coalesce into a same-script segment, or attach trailing/stand alone if all-neutral); a table-membership-aware `segment_for_conversion(text, table)` wrapper for conversion (so punctuation-position keys like `[` are correctly treated as script-bearing); `convert_text()` rewritten to segment-then-convert-each-part independently.
- `detect_direction()` deleted outright (Task 2) — confirmed via grep it had no callers left after Tasks 1 and 3 rewrote both call sites; its dedicated test class was removed, not left uncovered, since its behavior is superseded by the new segmentation tests.
- `X11TextInjector.inject()` rewritten to segment its input with a simple Unicode-block classifier (different, simpler rule than the table-aware core classifier — deliberately not unified) and switch layout per segment against a running tracker, fixing the frozen-original bug described in Debug Log References. Full keyboard state restore in `finally` and the length-scaled timeout (computed once from the full original text, reused per segment) are both preserved unchanged from Story 1.1.
- Single-script behavior is byte-identical to the pre-rewrite implementation — verified by re-running Story 1.1/1.2's existing conversion and injection tests unmodified alongside the new ones.
- Manual Verification Checklist extended with steps 11-12 for a mixed `привет config.yaml` selection (Kate and Konsole); not executed against the live desktop for the same reason as Stories 1.1/1.2 (requires user go-ahead before injecting real keystrokes into the focused window).
- 65/65 tests passing (51 from Stories 1.1/1.2, minus 5 removed `TestDetectDirection` tests, plus 19 new segmentation/conversion/injection tests), zero regressions.

### File List

**Source:**

- `puntoieshruk/core/conversion.py` (modified — added `Script.NEUTRAL`, `segment_by_script`, `segment_for_conversion`; rewrote `convert_text`; removed `detect_direction`)
- `puntoieshruk/adapters/x11/text_injector.py` (modified — `inject()` rewritten to segment input and switch layout per segment against a running tracker instead of one whole-string switch)

**Tests:**

- `tests/core/test_conversion.py` (modified — removed `TestDetectDirection`; added `TestSegmentByScript`, `TestSegmentForConversion`, and three new `TestConvertText` mixed-segment cases)
- `tests/adapters/x11/test_text_injector.py` (modified — added `TestX11TextInjectorMixedScriptSegments` with 4 new tests; code review added `TestConvertTextThenInjectPipeline` with 1 pipeline-level test)

### Change Log

- 2026-08-10: Implemented Story 1.3 — replaced whole-string `detect_direction()` with per-segment, table-aware segmentation shared by conversion and injection; fixed a critical layout-tracking bug (frozen-original vs. running-current comparison) identified during story-spec review before coding began. 65/65 tests passing. Status → review.
- 2026-08-10: Code review (Blind Hunter + Edge Case Hunter + Acceptance Auditor). Acceptance Auditor found zero AC violations — diff faithfully matches spec intent, including the two trickiest constraints (neutral-attachment coalescing, running-vs-frozen layout tracking). 0 decision-needed, 3 patch, 6 defer, 6 dismissed. Patches applied: fixed a real restore-on-failure regression (`switched` was set only after a successful layout switch, skipping restore if the switch itself failed); replaced a `# type: ignore[arg-type]` with an explicit `assert`; added a pipeline-level test driving real `convert_text()` output through `X11TextInjector.inject()`'s re-segmentation. One pre-existing Story 1.1 deferred item (whole-selection direction-flip on a stray character) marked resolved by this story's segmentation. 66/66 tests passing. Status → done.

### Review Findings

- [x] [Review][Patch] Restore-on-failure regression: `switched` is set only after `_switch_to_layout()` returns successfully — if that call itself raises, `finally` skips `_restore_state`, contradicting this story's own "always restore, even on failure" requirement [puntoieshruk/adapters/x11/text_injector.py:141-143]
- [x] [Review][Patch] `# type: ignore[arg-type]` papers over an unproven invariant instead of asserting it [puntoieshruk/core/conversion.py:84]
- [x] [Review][Patch] No test drives real `convert_text()` output through `X11TextInjector.inject()`'s re-segmentation — the exact chain that was this story's central risk [tests/adapters/x11/test_text_injector.py]
- [x] [Review][Defer] Partial injection on mid-segment `xdotool`/`setxkbmap` failure is now reachable per-segment and untested, with no user feedback per AD-7's silent-failure design [puntoieshruk/adapters/x11/text_injector.py] — deferred, best paired with Story 1.5 (failure logging design)
- [x] [Review][Defer] `_classify_for_injection`'s `.isalpha()`/Unicode-block heuristic misroutes non-Cyrillic alphabetic characters (CJK, Greek, Hebrew, accented Latin) to the "us" layout [puntoieshruk/adapters/x11/text_injector.py] — deferred, unreachable until a future non-Latin/Cyrillic Substitution Table exists
- [x] [Review][Defer] Cyrillic Unicode-block check (0x0400–0x04FF) excludes the Cyrillic Supplement block (U+0500–052F) [puntoieshruk/adapters/x11/text_injector.py] — deferred, same future-table caveat as above
- [x] [Review][Defer] `segment_for_conversion`'s classifier has undefined precedence if a character were ever a key in both `latin_to_cyrillic` and `cyrillic_to_latin` [puntoieshruk/core/conversion.py] — deferred, table-loading validation concern, not this story's logic
- [x] [Review][Defer] `switched` flag is "sticky" — triggers a final restore even when the net layout change returns to the original (e.g. ru → us → ru) [puntoieshruk/adapters/x11/text_injector.py] — deferred, narrow case, not worth the added bookkeeping
- [x] [Review][Defer] `_restore_state` raising inside `finally` can mask the original exception [puntoieshruk/adapters/x11/text_injector.py] — deferred, already logged from Story 1.1's review, unchanged by this diff
