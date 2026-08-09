---
id: SPEC-puntoieshruk
companions: ['../../planning-artifacts/architecture/architecture-PuntoIeshruk-2026-08-04/ARCHITECTURE-SPINE.md']
sources: ['../../planning-artifacts/prds/prd-PuntoIeshruk-2026-08-04/prd.md', '../../planning-artifacts/prds/prd-PuntoIeshruk-2026-08-04/addendum.md']
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability only — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# PuntoIeshruk

## Why

A user who isn't a touch-typist repeatedly loses a fully-typed sentence to typing with the wrong keyboard layout active — the mistake is only noticed after glancing back at the screen, by which point retyping the whole thing is the only fix. Windows has solved this for years with Punto Switcher; Linux/KDE has no good equivalent — the classic clone (xneur) has been dead since ~2016, and modern alternatives are either X11-only and Wayland-abandoned or Wayland-aware but treat KDE as second-class behind GNOME. PuntoIeshruk is a personal daily-use tool to close that gap on Kubuntu, and doubles as a testbed for applying the BMad method end to end.

## Capabilities

- **CAP-1**
  - **intent:** User presses a global hotkey while text is selected in any X11 application, including terminal emulators, to convert that selection in place.
  - **success:** Pressing the hotkey with an active PRIMARY selection replaces it with the converted text in the focused application, uniformly across terminals and GUI apps; no action is taken when nothing is selected.

- **CAP-2**
  - **intent:** Conversion direction is chosen mechanically from the selection's script (Cyrillic vs Latin), never by linguistic or dictionary analysis.
  - **success:** Latin input converts to Cyrillic and Cyrillic input converts to Latin via the active Substitution Table; the system never checks whether the output is a valid word.

- **CAP-3**
  - **intent:** A selection containing both scripts converts each segment independently by its own script, within one operation.
  - **success:** Latin segments become Cyrillic and Cyrillic segments become Latin simultaneously; correctly-typed Latin fragments (file paths, commands) may be mangled when adjacent to Cyrillic text — an accepted trade-off, not a defect.

- **CAP-4**
  - **intent:** Conversion never reads from or writes to the system CLIPBOARD, in either direction.
  - **success:** CLIPBOARD contents are bit-for-bit identical before and after any conversion operation.

- **CAP-5**
  - **intent:** The system detects the session type (X11 or Wayland) once at startup, and on Wayland takes no action rather than failing unpredictably.
  - **success:** No crash, error, or partial conversion occurs under Wayland; no user-facing notification is produced in either case.

- **CAP-6**
  - **intent:** Alphabet/layout character mappings live in configuration, not code.
  - **success:** Russian↔English ships as the default Substitution Table; adding a new language pair only requires a new config entry, no code change.

- **CAP-7**
  - **intent:** The app runs as a background process represented by a system tray icon, and is also launchable from the KDE application menu independent of autostart.
  - **success:** The tray icon is visible whenever the app is running; launching from the application menu works whether or not autostart is currently enabled.

- **CAP-8**
  - **intent:** The app is distributed as a self-built `.deb` package installable on Kubuntu.
  - **success:** Installing the package installs the app along with its tray and hotkey integration; no public package repository is required.

- **CAP-9**
  - **intent:** Right-clicking the tray icon opens a context menu with Settings, a version display, and Quit.
  - **success:** The version item matches the installed package version and is non-interactive; selecting Quit terminates the running app.

- **CAP-10**
  - **intent:** The user can change the global hotkey from the Settings surface.
  - **success:** The change takes effect immediately, without a manual config file edit; ships with `Meta+Alt+C` as the default, checked conflict-free against the user's live KDE global shortcuts.

- **CAP-11**
  - **intent:** The user can enable or disable automatic launch at KDE login from Settings.
  - **success:** Toggling the checkbox registers or deregisters autostart; autostart is enabled by default at first install.

## Constraints

- Speed and reliability are prioritized over UX polish for the core conversion action — bends every mechanism choice toward mechanical simplicity (script-only detection, no fragment whitelisting, no notifications).
- No continuous keystroke tracking, ever — rejected outright for privacy, not deferred; bends any future "fix last word without selection" feature toward on-demand capture, never always-on logging.
- v1 is X11-only for functional purposes; Wayland is a Should (a graceful no-op is required, full support is deferred) — bends release readiness away from requiring Wayland parity.
- Single-user, single-instance, hobby-scope tool on Kubuntu/KDE Plasma (X11 session) — bends packaging/distribution decisions away from multi-tenant or public-repository concerns.

## Non-goals

- A hotkey that fixes the last-typed word without an active selection (deferred to a possible future version, not ruled out).
- Additional alphabet/layout pairs beyond Russian↔English (the architecture supports it; none are built now).
- Failure/error notifications or any conversion feedback UI.
- In-app hotkey conflict detection or resolution — the user resolves conflicts manually via KDE's own shortcut settings.
- Full Wayland functionality beyond the required no-op.
- A public package repository or any distribution channel beyond a self-built `.deb`.
- A general preferences panel beyond hotkey configuration and the autostart toggle.
- Optimizing for or guaranteeing correct behavior on pasted/copied text — the design target is live-typed text only.

## Success signal

Daily personal use: the user reaches for PuntoIeshruk instead of manually retyping misfired sentences, in ordinary day-to-day X11 use across both terminal emulators and GUI applications, with no perceptible lag (self-judged, no numeric threshold at this hobby scope). Counter-signal: do not chase breadth — extra language pairs, full Wayland support — at the expense of the core action's speed and reliability.
