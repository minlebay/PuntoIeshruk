---
title: PuntoIeshruk — Tray Layout-Transliteration Tool for Kubuntu
status: final
created: 2026-08-04
updated: 2026-08-04
---

# PRD: PuntoIeshruk
*Working title — confirmed as final by the user; the name is an intentional wordplay reference.*

## 0. Document Purpose

This PRD defines a hobby-scoped, single-user desktop tool for Kubuntu. It builds directly on the prior brainstorming session's intent document (`brainstorm-intent.md`, session `brainstorm-layout-transliterator-tray-2026-08-04`) and a landscape research digest logged in this run's `.memlog.md` — both are the source of most decisions below, not restated in full here. Features are grouped with FRs nested and globally numbered; inline `[ASSUMPTION]` tags mark points inferred without explicit confirmation and are indexed in §9.

## 1. Vision

PuntoIeshruk fixes a specific, recurring annoyance: typing with the wrong keyboard layout active because the user isn't a touch-typist and only notices after glancing back at the screen mid-sentence — by which point a whole sentence is garbled, not just a word. Rather than retype it by hand, the user selects the mangled text and presses a hotkey; PuntoIeshruk rewrites it in the correct alphabet in place.

This isn't a new idea — Windows has had Punto Switcher for years — but the Linux/KDE space has no good equivalent. The classic Linux clone (xneur) has been dead since ~2016; the modern alternatives are either X11-only and Wayland-abandoned (kbdf, punto-fix), or Wayland-aware but treat KDE as a second-class citizen behind GNOME (lay-public). Nothing combines solid KDE/Kubuntu integration, true arbitrary-selection conversion (not a "last N keystrokes" heuristic), and reliable terminal support.

For v1, PuntoIeshruk is scoped tightly: it does exactly one thing — convert the selected text on a hotkey — and does it fast, reliably, and without side effects (no clipboard mutation, no background keystroke logging), on X11. It also doubles as a testbed for the BMad method on a real, if small, project.

## 2. Target User

### 2.1 Jobs To Be Done

- **Functional:** Fix text that was typed in the wrong keyboard layout without retyping it by hand.
- **Contextual:** Triggered specifically by not touch-typing — the error is discovered late, after a full sentence (not just a word) has already been typed.
- **Emotional:** Avoid the friction of losing a fully-formed thought/sentence to a layout mistake.
- **Builder's job:** This is for the author as the primary (and, for v1, only) user — also serves as a live exercise in applying the BMad method end to end.

### 2.2 Non-Users (v1)

- Anyone needing language pairs other than Russian↔English.
- Anyone whose primary session is Wayland and who expects full functionality there (v1 detects Wayland and does nothing — see §4.2).
- Anyone wanting passive/automatic correction while typing rather than an explicit select-and-hotkey action.

### 2.3 Key User Journeys

*Lighter scope dial (hobby/solo, single-user) — a single sentence per the JTBD restated in scene form.*

- **UJ-1. Minlebay fixes a mistyped terminal command without retyping it.** Mid-command in a terminal, Minlebay glances up, sees the line came out in the wrong alphabet, selects it, presses the hotkey, and the corrected text appears in place — instantly, with no visible lag and no change to whatever was previously on the clipboard.

## 3. Glossary

- **Selection Conversion** — The core action: taking the current PRIMARY-selected text and rewriting it in the other alphabet/layout, in place.
- **PRIMARY selection** — The X11 mechanism holding whatever text is currently highlighted (mouse or keyboard selection); distinct from the **CLIPBOARD** selection (Ctrl+C/Ctrl+V).
- **CLIPBOARD** — The X11 selection buffer used by explicit copy/paste. Must remain unaffected by Selection Conversion (FR-4).
- **Session Type** — Whether the active desktop session is X11 or Wayland, detected at startup.
- **Substitution Table** — A configurable, keymap-based character mapping between two alphabet/layout pairs (e.g. English-Latin ↔ Russian-Cyrillic).
- **Segment** — A contiguous run of characters within a selection that share one script (Latin or Cyrillic); the unit of conversion for mixed-script selections (FR-3).

## 4. Features

### 4.1 Selection-Based Layout Conversion

**Description:** The single core capability of PuntoIeshruk. The user selects text anywhere — desktop application or terminal emulator — and presses a global hotkey to convert it in place. Realizes UJ-1. Direction and behavior are entirely mechanical: no linguistic judgment is applied anywhere in this feature.

#### FR-1: Hotkey-Triggered Conversion

The user can press a configured global hotkey while text is selected in any X11 application, including terminal emulators, to convert the current PRIMARY selection in place.

**Consequences (testable):**
- Pressing the hotkey with an active PRIMARY selection replaces that selection with its converted counterpart in the focused application.
- Behavior is uniform across terminal emulators and GUI desktop applications, with no per-application configuration required.
- `[ASSUMPTION]` If there is no active PRIMARY selection when the hotkey is pressed, no action is taken.

#### FR-2: Script-Based Direction Detection

Conversion direction is determined mechanically from the script of the selected characters (Cyrillic vs Latin) — never by linguistic or dictionary analysis.

**Consequences (testable):**
- Latin-script input converts through the active Substitution Table to Cyrillic, and Cyrillic-script input converts to Latin.
- The system never evaluates whether the resulting output is a valid word in either language.

#### FR-3: Mixed-Script Segment Conversion

When a selection contains both Latin and Cyrillic Segments, each Segment is converted according to its own script, within the same operation.

**Consequences (testable):**
- Latin Segments become Cyrillic and Cyrillic Segments become Latin, simultaneously, in one conversion.

**Out of Scope:**
- Preserving correctly-typed Latin fragments (file paths, commands, code identifiers) unconverted when they appear alongside Cyrillic text — mangling in this case is an accepted trade-off (§5 Non-Goals), chosen for mechanism simplicity and speed over precision.

#### FR-4: Clipboard Non-Interference

Selection Conversion must never read from or write to CLIPBOARD.

**Consequences (testable):**
- CLIPBOARD contents are bit-for-bit identical before and after any conversion operation.
- The implementation may not use a copy-then-paste-style injection path that routes through CLIPBOARD.

### 4.2 Session-Aware Operation

**Description:** Wayland is explicitly a Should, not a Must, for v1 — the user is satisfied if the tool works well on X11 alone. But the tool must still behave safely when launched under Wayland rather than failing unpredictably.

#### FR-5: Session Type Detection

On startup, the system detects whether the active session is X11 or Wayland.

**Consequences (testable):**
- `[ASSUMPTION]` Detection happens once at startup; re-detection on session change (e.g. switching sessions without reboot) is not required for v1.

#### FR-6: Graceful No-Op on Wayland

When running under a Wayland session, the hotkey and conversion logic take no action.

**Consequences (testable):**
- No crash, error dialog, or partial conversion attempt occurs under Wayland.
- No user-facing notification is produced for the no-op state, consistent with the no-feedback stance in §5 Non-Goals.

**Feature-specific NFRs:**
- Expected to be revisited when the user's primary desktop session moves to Wayland (e.g. on a future Kubuntu upgrade) — see §5 Non-Goals for the current-scope exclusion.

### 4.3 Extensible Substitution Table Configuration

**Description:** Character mappings live in configuration, not code — chosen because it costs nothing extra now and buys future extensibility to other alphabet/layout pairs without a redesign.

#### FR-7: Configurable Substitution Tables

Alphabet/layout character mappings are defined in a configuration file rather than hardcoded.

**Consequences (testable):**
- The Russian-Cyrillic ↔ English-Latin Substitution Table ships as the default configuration.
- `[ASSUMPTION]` Adding a new alphabet/layout pair (e.g. Serbian-Cyrillic ↔ English-Latin) requires only a new config entry, no code change; exact config file format is deferred to the architecture phase.

### 4.4 Packaging and Presence

#### FR-8: Tray Presence

The application runs as a background process represented by a system tray icon on Kubuntu/KDE Plasma.

**Consequences (testable):**
- The tray icon is visible whenever the application is running.

#### FR-9: Debian Packaging

The application is distributed as a self-built `.deb` package installable on Kubuntu.

**Consequences (testable):**
- Installing the built package (e.g. via `dpkg -i`) installs the application along with its tray and hotkey integration.
- No public package repository is required or provided in this scope.

#### FR-12: Application Menu Entry

The application ships a `.desktop` file so it can be launched manually from the KDE application menu, independent of whether autostart (FR-13) is enabled.

**Consequences (testable):**
- The installed `.deb` package (FR-9) places a `.desktop` entry that appears in KDE's application launcher/menu.
- Launching PuntoIeshruk from the menu works identically whether or not autostart is currently enabled.

### 4.5 Minimal Settings and Versioning

**Description:** A deliberately minimal GUI surface — just enough to change the hotkey without hand-editing a config file, and to see what version is installed. This is the one piece of "settings UI" the product carries; it does not grow into a general preferences panel.

#### FR-10: Tray Context Menu

Right-clicking the tray icon (FR-8) opens a context menu containing a **Settings** item, a non-interactive item displaying the installed version number, and a **Quit** item to exit the application.

**Consequences (testable):**
- The version item is visible but not clickable/actionable.
- The version shown matches the installed package version (FR-9).
- Selecting Quit terminates the running application (and, if autostart (FR-13) is enabled, it still launches again at the next login).

#### FR-11: Hotkey Configuration via Settings

Selecting **Settings** from the tray context menu (FR-10) opens a minimal settings surface where the user can change the global hotkey used for FR-1.

**Consequences (testable):**
- Changing the hotkey in Settings takes effect for subsequent FR-1 invocations without requiring a manual config file edit.
- Ships with `Meta+Alt+C` as the default hotkey — checked against the user's existing KDE Plasma global shortcuts (`kglobalshortcutsrc`) and confirmed conflict-free (see `addendum.md`).
- Settings persists the change to a dedicated settings file, separate from the Substitution Tables (FR-7) — resolved during architecture (`ARCHITECTURE-SPINE.md` AD-6) so that adding a language pair later is a new file, not an edit to a shared one.
- Settings also exposes the autostart toggle (FR-13) — v1's GUI surface is hotkey + autostart only, no Substitution Table editing or other preferences.

#### FR-13: Autostart Toggle via Settings

Settings (FR-10) includes a checkbox to enable or disable automatic launch of PuntoIeshruk at KDE login.

**Consequences (testable):**
- Enabling the checkbox registers the application for autostart at the next login (e.g. via a `.desktop` file placed in KDE's autostart directory); disabling it removes that registration.
- The checkbox reflects the current autostart registration state whenever Settings is reopened.
- Default state at first install is autostart **enabled** — consistent with SM-1's "daily use" success bar assuming the tool is already running; the user can uncheck it to switch to manual start.

## 5. Non-Goals (Explicit)

- Continuous keystroke tracking or auto-correct-while-typing — rejected outright for privacy reasons, not deferred.
- A separate hotkey that fixes the last-typed word without an active selection — deferred to a possible future version, not ruled out. `[NOTE FOR PM]` If built later, this feature needs a non-continuous capture mechanism (e.g. a short on-demand buffer, not always-on logging) to respect the privacy rejection above — see `addendum.md` → Rejected Alternatives.
- Additional alphabet/layout pairs beyond Russian↔English (e.g. Serbian) — the architecture (FR-7) allows it; none are built in v1.
- Failure/error notifications or any conversion feedback UI — the user relies on visual inspection of the result.
- In-app hotkey conflict detection or resolution — conflicts are resolved manually via KDE's own shortcut settings.
- Full Wayland functionality — v1 only detects Wayland and no-ops (FR-6); real Wayland support is future work.
- A public package repository or any distribution channel beyond a self-built `.deb`.
- Preserving correctly-typed Latin fragments inside mixed-script conversions — mangling is accepted (FR-3).
- A general preferences/settings panel — the tray Settings surface (FR-11) exposes hotkey configuration only; no Substitution Table editing, no other preferences in v1.
- Optimizing for or guaranteeing correct behavior on pasted/copied text — the design target is live-typed text (the source of the JTBD in §2.1). The mechanism doesn't technically detect or exclude pasted content, but pasted-text scenarios are not part of what v1 is built or tested for.

## 6. MVP Scope

### 6.1 In Scope
- FR-1 through FR-13, fully functional on X11 sessions.

### 6.2 Out of Scope for MVP
- Everything listed in §5 Non-Goals.

## 7. Success Metrics

**Primary**
- **SM-1**: Daily personal use — the user actually reaches for PuntoIeshruk instead of manually retyping misfired sentences, in ordinary day-to-day X11 use across both terminal emulators and GUI desktop applications, with no perceptible lag. Terminal reliability is weighted equally with (not secondary to) GUI apps, per §2.1's JTBD. "No perceptible lag" is self-judged by the single user — no numeric latency threshold is specified at this hobby scope. Validates FR-1, FR-2, FR-3, FR-4.

**Counter-metrics (do not optimize)**
- **SM-C1**: Do not chase breadth (extra alphabet pairs, full Wayland support) at the expense of the core X11 selection-conversion action's speed and reliability. Counterbalances SM-1.

## 8. Open Questions

1. Exact text-injection backend (candidates and trade-offs — e.g. XTest-based vs `uinput`-based — captured in `addendum.md`) — affects both the CLIPBOARD non-interference guarantee (FR-4) and future Wayland readiness; deferred to the architecture phase.
2. Target Kubuntu/KDE Plasma version. `[ASSUMPTION]` Assumed to be whatever version the user currently runs, X11 session.

## 9. Assumptions Index

- §4.1 FR-1 — No action is taken if there is no active PRIMARY selection when the hotkey is pressed.
- §4.2 FR-5 — Session Type detection happens once at startup; no re-detection on session change.
- §4.3 FR-7 — Exact configuration file format for Substitution Tables is deferred to the architecture phase.
- §8 OQ-2 — Target Kubuntu/Plasma version assumed to be the user's current install, X11 session.
