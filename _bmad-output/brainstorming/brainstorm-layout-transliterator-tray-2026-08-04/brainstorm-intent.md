---
topic: Tray app for Kubuntu — hotkey-triggered transliteration of selected text between RU/EN keyboard layouts, packaged as .deb
source: brainstorm-layout-transliterator-tray-2026-08-04
---

## Problem / Job

User doesn't touch-type and only notices they typed in the wrong keyboard layout after glancing back at the screen mid-sentence. The cost is losing track of an entire typed sentence, not mere annoyance. Only the live-typing scenario matters — not converting pasted/copied text from elsewhere. Punto-Switcher-like tool for Kubuntu, used as a testbed for the BMAD method.

## MVP Scope (MoSCoW)

**MUST:**
- Hotkey-triggered conversion of the currently selected text (core mechanism: select text, press hotkey, convert)
- Terminal support — terminals often don't expose text selection via accessibility APIs; treated as critical, possibly more important than desktop apps
- Works on both X11 and Wayland (not X11-only)
- Direction detection is script-based and mechanical (Cyrillic vs Latin charset of the selection) — no linguistic/dictionary "is this a real word" analysis
- Mixed-script selections: convert per-segment by its own script (Latin segments → Cyrillic, Cyrillic segments → Latin), simultaneously within the same selection
- Config-driven substitution tables (keymap/alphabet pairs) instead of hardcoded RU/EN, so other Cyrillic/Latin pairs can be added later
- .deb packaging
- Tray icon presence

**WON'T (this time) — explicitly out of scope:**
- Hotkey to fix the last-typed word without an active selection (deferred to a later feature, not ruled out)
- Continuous keystroke tracking / auto-remembering last typed text (rejected outright for privacy reasons)
- Additional language pairs beyond RU/EN (architecture leaves room, but not built now)
- Failure/error notifications — no feedback on conversion failure; user relies on visual inspection of the result text
- In-app hotkey conflict resolution

## Key Decisions & Trade-offs

- Speed and reliability are the two things that matter for the core feature; UX polish is explicitly not a priority.
- Accepted trade-off: mixed-script per-segment conversion will mangle correctly-typed Latin fragments (file paths, commands) embedded in Cyrillic text — no whitelist/safeguard in MVP; simplicity wins over precision.
- No feedback/notification on failure, consistent with the "UX not a priority" stance.

## Biggest Risk

MVP algorithm is effectively: X11 PRIMARY-selection read → pure charset-based transform → config-driven substitution table. This works cleanly for cross-app/terminal reliability without per-app integration, but X11's primary-selection-read + synthetic-paste mechanism does not map cleanly onto Wayland's security model. Since "must work on both X11 and Wayland" is a MUST requirement, Wayland compatibility for selection-read + synthetic-paste is the single highest-risk item in an otherwise clean design.
