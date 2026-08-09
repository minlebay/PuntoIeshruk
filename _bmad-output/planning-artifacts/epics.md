---
stepsCompleted: [1, 2, 3, 4]
inputDocuments: ['_bmad-output/planning-artifacts/prds/prd-PuntoIeshruk-2026-08-04/prd.md', '_bmad-output/planning-artifacts/architecture/architecture-PuntoIeshruk-2026-08-04/ARCHITECTURE-SPINE.md']
---

# PuntoIeshruk - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for PuntoIeshruk, decomposing the requirements from the PRD and Architecture Spine into implementable stories.

## Requirements Inventory

### Functional Requirements

FR1: User can press a configured global hotkey while text is selected in any X11 application, including terminal emulators, to convert the current PRIMARY selection in place.
FR2: Conversion direction is determined mechanically from the script of the selected characters (Cyrillic vs Latin) — never by linguistic or dictionary analysis.
FR3: When a selection contains both Latin and Cyrillic segments, each segment is converted according to its own script, within the same operation.
FR4: Selection Conversion must never read from or write to CLIPBOARD, in either direction.
FR5: On startup, the system detects whether the active session is X11 or Wayland.
FR6: When running under a Wayland session, the hotkey and conversion logic take no action.
FR7: Alphabet/layout character mappings are defined in a configuration file rather than hardcoded.
FR8: The application runs as a background process represented by a system tray icon on Kubuntu/KDE Plasma.
FR9: The application is distributed as a self-built .deb package installable on Kubuntu.
FR10: Right-clicking the tray icon opens a context menu containing a Settings item, a non-interactive item displaying the installed version number, and a Quit item to exit the application.
FR11: Selecting Settings from the tray context menu opens a minimal settings surface where the user can change the global hotkey used for FR1.
FR12: The application ships a .desktop file so it can be launched manually from the KDE application menu, independent of whether autostart (FR13) is enabled.
FR13: Settings includes a checkbox to enable or disable automatic launch of PuntoIeshruk at KDE login.

### NonFunctional Requirements

NFR1: Conversion completes with no perceptible lag from the user's perspective (self-judged, hobby scope — no numeric SLA).
NFR2: Speed and reliability take priority over UX polish for the core conversion action.
NFR3: No continuous keystroke tracking or background input monitoring — rejected for privacy, not deferred.
NFR4: Only one instance of the application may run at a time (single-instance enforcement via lock file, Architecture AD-9).
NFR5: v1 is functionally X11-only; under Wayland the app must not crash or behave unpredictably (graceful no-op, FR6) — full Wayland support is out of scope.
NFR6: Adapter/core failures are never surfaced to the user (no error dialogs/notifications) but are logged locally for developer debugging, in JSON Lines format.

### Additional Requirements

- No starter template — greenfield Python project structured per the Architecture Spine's Hexagonal / Ports & Adapters paradigm: `core/`, `ports/`, `adapters/x11/`, `adapters/noop/`, `ui/`, `app.py`, `tables/`, `packaging/debian/`.
- Stack: Python 3.12, PySide6 6.11.x (vendored into the `.deb` — Launchpad confirms `python3-pyside6.qtwidgets` is NOT available on the user's Ubuntu 24.04 noble, only from 24.10+), pynput 1.8.2, `xclip` + `xdotool` as system package dependencies (both present in Ubuntu noble universe).
- Config/data locations (XDG-compliant): `settings.json` + `tables/*.json` under `$XDG_CONFIG_HOME/puntoieshruk/`; log file under `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log`; single-instance lock at `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.lock`; autostart entry under `$XDG_CONFIG_HOME/autostart/puntoieshruk.desktop`; app menu entry at `/usr/share/applications/puntoieshruk.desktop` (installed by the `.deb`).
- Selection read via `xclip -selection primary` (PRIMARY only, never CLIPBOARD); text injection via `xdotool` (XTest), never clipboard-staged (AD-3).
- `HotkeyListener` port must support `rebind(new_combo)` for live hotkey changes from Settings; combo format is a Qt `QKeySequence`-style string (e.g. `"Meta+Alt+C"`), the default value (AD-5).
- Default hotkey: `Meta+Alt+C` — checked conflict-free against the user's live KDE global shortcuts (`kglobalshortcutsrc`).
- Substitution Table files: one per language pair, JSON with explicit `latin_to_cyrillic` and `cyrillic_to_latin` maps (AD-6); loaded once at `app.py` startup, no hot-reload; default ships `ru-en.json`.
- Tray version label reads from installed package metadata (e.g. `importlib.metadata.version("puntoieshruk")`) at runtime, never a separately hardcoded string (Consistency Conventions).
- Session-gated wiring: on Wayland, `app.py` wires no-op stub adapters from `adapters/noop/` rather than branching logic scattered through core/UI (AD-4).
- `SelectionReader.read()` returns `None` for "no active selection" (not an empty string); adapter failures raise, caught and logged per AD-7/AD-10.

### UX Design Requirements

None — no UX design contract exists for this project (explicitly out of scope; PRD states UX polish is not a v1 priority).

### FR Coverage Map

FR1: Epic 1 - Hotkey-triggered conversion of the current selection
FR2: Epic 1 - Script-based direction detection
FR3: Epic 1 - Mixed-script segment conversion
FR4: Epic 1 - Clipboard non-interference
FR5: Epic 1 - Session type detection at startup
FR6: Epic 1 - Graceful no-op on Wayland
FR7: Epic 1 - Configurable Substitution Tables
FR8: Epic 2 - Tray presence
FR9: Epic 2 - Debian packaging
FR10: Epic 2 - Tray context menu
FR11: Epic 2 - Hotkey configuration via Settings
FR12: Epic 2 - Application menu entry
FR13: Epic 2 - Autostart toggle via Settings

## Epic List

### Epic 1: Fix Mistyped Text via Hotkey

Users can select garbled text — typed in the wrong keyboard layout, in any X11 application or terminal — and press a hotkey to instantly fix it: correctly for Russian/English in both directions, including mixed-script selections, without touching the clipboard, and safely doing nothing under Wayland.
**FRs covered:** FR1, FR2, FR3, FR4, FR5, FR6, FR7
**NFRs covered:** NFR1, NFR2, NFR3, NFR5, NFR6

### Epic 2: Runs as a Real Background App, Configurable Without Editing Files

Users install PuntoIeshruk as a `.deb`; it runs quietly in the tray, autostarting at login by default, and they can change the hotkey or toggle autostart entirely through a minimal Settings window — no hand-editing config files, no duplicate instances running at once.
**FRs covered:** FR8, FR9, FR10, FR11, FR12, FR13
**NFRs covered:** NFR4 (NFR6 continues to apply)

## Epic 1: Fix Mistyped Text via Hotkey

Users can select garbled text — typed in the wrong keyboard layout, in any X11 application or terminal — and press a hotkey to instantly fix it: correctly for Russian/English in both directions, including mixed-script selections, without touching the clipboard, and safely doing nothing under Wayland.

### Story 1.1: Convert a Latin-typed selection to Cyrillic via hotkey

As a user,
I want to select text I typed in English layout by mistake and press a hotkey to fix it,
So that I don't have to retype the whole sentence by hand.

**Acceptance Criteria:**

**Given** the app is running on an X11 session and text typed entirely in Latin script is selected (PRIMARY selection) in a GUI application
**When** the user presses the configured hotkey
**Then** the selected text is replaced in place with its Cyrillic conversion, produced by applying the default `ru-en.json` Substitution Table's `latin_to_cyrillic` map (FR1, FR2, FR7)

**Given** the same scenario
**When** the conversion happens
**Then** the terminal-emulator case works identically to the GUI case, with no per-application configuration (FR1)

**Given** an active PRIMARY selection
**When** the hotkey is pressed
**Then** the system CLIPBOARD's contents are bit-for-bit identical before and after the operation — the conversion never reads from or writes to CLIPBOARD (FR4)
**And** no dictionary or word-validity check is performed on the output — direction and result are purely mechanical (NFR2)

**Given** no active PRIMARY selection exists
**When** the hotkey is pressed
**Then** no action is taken

**Given** the app is running normally
**When** the user types text without ever pressing the hotkey
**Then** no keystrokes are logged, buffered, or persisted anywhere (NFR3)

**Given** a selection is converted
**When** the operation completes
**Then** it completes with no perceptible delay from the user's perspective (NFR1)

### Story 1.2: Convert a Cyrillic-typed selection to Latin via hotkey

As a user,
I want the same fix to work in the opposite direction,
So that I'm covered no matter which way I got the layout wrong.

**Acceptance Criteria:**

**Given** text typed entirely in Cyrillic script is selected
**When** the user presses the hotkey
**Then** the selection is replaced with its Latin conversion via the Substitution Table's `cyrillic_to_latin` map (FR2)

**Given** a selection whose script is ambiguous or contains no Cyrillic/Latin letters at all
**When** the hotkey is pressed
**Then** the existing script-detection behavior from Story 1.1 governs it consistently — no separate code path exists for direction (FR2)

### Story 1.3: Correctly convert selections with mixed Latin/Cyrillic segments

As a user,
I want a selection that mixes both alphabets (e.g. a sentence with an English word in it) to still convert sensibly,
So that I don't have to manually split my selection by language.

**Acceptance Criteria:**

**Given** a selection containing both Latin and Cyrillic segments
**When** the user presses the hotkey
**Then** each segment is converted independently according to its own script — Latin segments become Cyrillic and Cyrillic segments become Latin, in one operation (FR3)

**Given** a selection with a correctly-typed Latin fragment (e.g. a file path or command) adjacent to Cyrillic text
**When** the hotkey is pressed
**Then** that fragment is still converted along with the rest — no whitelist or preservation logic exists, mangling is the accepted, by-design behavior (FR3)

**Given** non-alphabetic characters (digits, punctuation, whitespace) within a mixed selection
**When** segments are determined
**Then** these characters are script-neutral: they never start a new segment on their own and join whichever script-bearing segment they're adjacent to (Architecture AD-8)

### Story 1.4: Detect session type at startup and safely do nothing under Wayland

As a user,
I want the app to not crash or misbehave if I'm ever on a Wayland session,
So that it's safe to have installed regardless of which session type I'm using today.

**Acceptance Criteria:**

**Given** the app is starting up
**When** it initializes
**Then** it detects whether the active session is X11 or Wayland exactly once (FR5)

**Given** the detected session is Wayland
**When** the user selects text and presses the hotkey
**Then** no action is taken — no crash, no error dialog, no partial conversion attempt (FR6)
**And** no notification or feedback of any kind is shown to the user about the no-op (FR6)

**Given** the detected session is X11
**When** the app runs
**Then** all behavior from Stories 1.1–1.3 applies normally

### Story 1.5: Silently log adapter and core failures instead of showing errors to the user

As a user,
I want the app to never interrupt me with error popups,
So that a failed conversion attempt (e.g. a missing system tool) doesn't get in my way — while still leaving a trace I can check later if something seems off.

**Acceptance Criteria:**

**Given** an adapter failure occurs (e.g. `xclip` or `xdotool` is missing, times out, or the selection is non-text)
**When** the failure happens
**Then** it is caught at the adapter boundary and written as a JSON Lines entry to the local log file, and nothing is shown to the user (NFR6)

**Given** an unexpected error occurs inside the core conversion logic
**When** it happens
**Then** it is caught by the orchestrator and logged the same way, never crashing the app or surfacing to the UI (NFR6)

## Epic 2: Runs as a Real Background App, Configurable Without Editing Files

Users install PuntoIeshruk as a `.deb`; it runs quietly in the tray, autostarting at login by default, and they can change the hotkey or toggle autostart entirely through a minimal Settings window — no hand-editing config files, no duplicate instances running at once.

### Story 2.1: Show a tray icon while the app is running

As a user,
I want to see PuntoIeshruk represented in my system tray,
So that I know it's running in the background and have a place to interact with it.

**Acceptance Criteria:**

**Given** the app has started successfully
**When** it is running
**Then** a tray icon is visible in the KDE Plasma system tray for as long as the process runs (FR8)

### Story 2.2: Install PuntoIeshruk from a self-built `.deb` package

As a user,
I want to install the app with a single `.deb` file,
So that I don't have to manually assemble a Python environment myself.

**Acceptance Criteria:**

**Given** a built `puntoieshruk.deb` package
**When** the user installs it (e.g. `dpkg -i puntoieshruk.deb`)
**Then** the application, its tray integration (Story 2.1), and its hotkey integration (Epic 1) all work immediately without further manual setup (FR9)
**And** no public package repository is required — the package is self-contained (FR9)

**Given** PySide6's `python3-pyside6.qtwidgets` apt package is not available on the user's Ubuntu 24.04 (noble)
**When** the package is built
**Then** PySide6 is vendored/bundled into the `.deb` rather than declared as an apt dependency (Architecture Deferred note)

### Story 2.3: Launch PuntoIeshruk from the KDE application menu

As a user,
I want to be able to start the app from the normal application launcher,
So that I have a manual way to start it that doesn't depend on autostart being enabled.

**Acceptance Criteria:**

**Given** PuntoIeshruk is installed (Story 2.2)
**When** the user opens the KDE application menu
**Then** a PuntoIeshruk entry is present, placed there via a `.desktop` file at `/usr/share/applications/puntoieshruk.desktop` (FR12)

**Given** the user launches PuntoIeshruk from this menu entry
**When** it starts
**Then** it works identically regardless of the system's current autostart registration state (FR12)

### Story 2.4: Open Settings, see the version, and quit from the tray icon

As a user,
I want a right-click menu on the tray icon,
So that I have a minimal, discoverable way to configure or exit the app.

**Acceptance Criteria:**

**Given** the tray icon (Story 2.1) is visible
**When** the user right-clicks it
**Then** a context menu appears containing a **Settings** item, a non-interactive version label, and a **Quit** item (FR10)

**Given** the context menu is open
**When** the user looks at the version label
**Then** it is not clickable, and it matches the installed package's version by reading it from package metadata (e.g. `importlib.metadata.version`) — never a separately hardcoded string (FR10, FR9)

**Given** the context menu is open
**When** the user selects Quit
**Then** the running application terminates; if the app's autostart registration is present at that time, it will still launch again at the next login (FR10)

### Story 2.5: Change the global hotkey from Settings

As a user,
I want to change the hotkey combination without editing any files,
So that I can resolve a conflict with another shortcut or just prefer a different key.

**Acceptance Criteria:**

**Given** the user selects **Settings** from the tray context menu (Story 2.4)
**When** the Settings window opens
**Then** it shows the currently configured hotkey, defaulting to `Meta+Alt+C` on first install (FR11)

**Given** the Settings window is open
**When** the user enters a new hotkey and presses Apply
**Then** the new combination is persisted to the settings file and takes effect for the running app immediately — the live hotkey listener is rebound in place, without requiring an app restart or any manual config file edit (FR11)

### Story 2.6: Toggle autostart-at-login from Settings

As a user,
I want to turn automatic startup on or off,
So that I control whether PuntoIeshruk launches itself every time I log in.

**Acceptance Criteria:**

**Given** the user opens Settings (Story 2.4)
**When** they view the autostart checkbox
**Then** it reflects the current registration state, and is checked by default on a first install (FR13)

**Given** the Settings window is open
**When** the user checks or unchecks the autostart box and presses Apply
**Then** the app's autostart `.desktop` entry is written to or removed from `$XDG_CONFIG_HOME/autostart/puntoieshruk.desktop` accordingly (FR13)

### Story 2.7: Prevent two instances from running at once

As a user,
I want the app to not double-launch when I both have autostart enabled and start it manually,
So that I never end up with two hotkey listeners fighting over the same shortcut.

**Acceptance Criteria:**

**Given** an instance of PuntoIeshruk is already running (started via autostart or the application menu)
**When** a second instance is launched by any means
**Then** the new process detects the existing lock (`$XDG_STATE_HOME/puntoieshruk/puntoieshruk.lock`) and exits immediately without opening a second tray icon or registering a second hotkey listener (NFR4, Architecture AD-9)
