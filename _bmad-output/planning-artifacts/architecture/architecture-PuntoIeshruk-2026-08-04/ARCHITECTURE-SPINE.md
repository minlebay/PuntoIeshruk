---
name: 'PuntoIeshruk'
type: architecture-spine
purpose: build-substrate
altitude: initiative
paradigm: 'Hexagonal / Ports & Adapters'
scope: 'Whole PuntoIeshruk v1 product — Kubuntu tray layout-transliteration tool, per prd.md'
status: final
created: '2026-08-04'
updated: '2026-08-04'
binds: ['FR-1', 'FR-2', 'FR-3', 'FR-4', 'FR-5', 'FR-6', 'FR-7', 'FR-8', 'FR-9', 'FR-10', 'FR-11', 'FR-12', 'FR-13']
sources: ['prd.md', 'addendum.md']
companions: []
---

# Architecture Spine — PuntoIeshruk

## Design Paradigm

Hexagonal / Ports & Adapters. The core (script detection + Substitution Table application) has zero OS or Qt dependency — it imports nothing from `adapters/` or `ui/`. Every OS-specific concern (reading a selection, injecting text, listening for a hotkey, detecting the session type) sits behind a port; v1 ships one adapter set (X11) per port, leaving the exact swap point for a future Wayland adapter set without touching core or UI code.

```mermaid
graph LR
  UI["ui/ (PySide6 tray + Settings)"] --> APP["app.py (orchestrator)"]
  APP --> CORE["core/ (conversion engine)"]
  APP --> PORTS["ports/ (interfaces)"]
  ADAPT["adapters/x11/ (xclip, xdotool, pynput)"] -.implements.-> PORTS
  APP --> ADAPT
  CORE -.never imports.-> ADAPT
  CORE -.never imports.-> UI
```

## Invariants & Rules

### AD-1 — Core has zero OS/Qt dependency

- **Binds:** `core/`
- **Prevents:** conversion logic (script detection, Substitution Table application) becoming entangled with X11 or Qt calls, which would block a future Wayland swap and make core untestable without a display server.
- **Rule:** `core/` never imports from `adapters/` or `ui/`. It only depends on plain data types and, where needed, port interfaces (never a concrete adapter).

### AD-2 — Fixed port set

- **Binds:** `ports/`, all adapters
- **Prevents:** independent builders inventing different seams (e.g. one hardcoding session-detection as a global instead of a port), which would make the Wayland swap partial instead of clean.
- **Rule:** exactly five ports: `SelectionReader`, `TextInjector`, `HotkeyListener`, `SessionDetector`, `ConfigStore`. New OS-facing capability = a new port or an extension to one of these five, never a direct adapter call from `app.py` or `ui/`.

### AD-3 — No port touches CLIPBOARD, in either direction

- **Binds:** `SelectionReader` port, `TextInjector` port, all adapters (X11 today, Wayland later)
- **Prevents:** a future adapter — X11 or Wayland — reaching for the common clipboard-stage-then-paste injection pattern (the addendum's own research shows this is the typical real-world Wayland approach), or a `SelectionReader` adapter mistakenly targeting CLIPBOARD instead of PRIMARY. Either would silently violate FR-4's two-directional guarantee.
- **Rule:** `SelectionReader` implementations read PRIMARY only (`xclip -selection primary` for the v1 X11 adapter). `TextInjector` implementations use direct key/text injection only (XTest via `xdotool` for v1). No implementation of either port may read from or write to CLIPBOARD, ever.

### AD-4 — Session-gated wiring via no-op adapters, not branching

- **Binds:** `app.py` orchestrator, `SessionDetector`
- **Prevents:** Wayland behavior becoming inconsistent because some adapters started and others silently failed (e.g. hotkey fires but injection is a no-op) — scattered `if session == wayland` checks through core/UI instead of one wiring decision.
- **Rule:** `app.py` calls `SessionDetector` exactly once at startup. On Wayland, it wires no-op stub implementations for `HotkeyListener`, `SelectionReader`, and `TextInjector` (tray + Settings UI still run normally). No other code branches on session type. No-op stubs live in `adapters/noop/`, implementing the same five ports as `adapters/x11/` — never inlined ad hoc in `app.py`.

### AD-5 — Config change propagation is direct, not polled

- **Binds:** `ConfigStore`, `HotkeyListener` port, Settings UI
- **Prevents:** a listener polling/watching the config file for changes (added latency, race conditions with the writer) — and a future Wayland `HotkeyListener` adapter inventing its own hot-reload mechanism.
- **Rule:** the Settings "Apply" action calls `ConfigStore.save(...)` and then directly calls `HotkeyListener.rebind(new_combo)` on the live instance. `ConfigStore` is a passive read/write store; no adapter watches it for changes. `new_combo` is a Qt `QKeySequence`-style string (e.g. `"Meta+Alt+C"`) — the one shared representation Settings UI, `settings.json`, and every `HotkeyListener` adapter parse and produce; no adapter invents its own combo encoding.

### AD-6 — Config storage split, single writer

- **Binds:** `ConfigStore`
- **Prevents:** hotkey/autostart settings and Substitution Tables being tangled in one blob (adding a language pair would mean editing a shared file instead of dropping a new one) — and more than one component writing config files directly.
- **Rule:** `ConfigStore` owns three on-disk artifacts: `settings.json` (hotkey + autostart flag), a directory of one-file-per-pair Substitution Tables (e.g. `tables/ru-en.json`), and the autostart `.desktop` file (written/removed when the FR-13 toggle changes). `ConfigStore` is the only writer of any of the three; nothing else — including the `.deb` packaging scripts, which only ever touch the system-wide app-menu entry (FR-12), never the user's autostart directory — opens them for writing. Each Substitution Table file holds two explicit directional maps, `latin_to_cyrillic` and `cyrillic_to_latin` (never a single map inverted at runtime — not every mapping is cleanly 1:1). Tables are loaded once at `app.py` startup; adding or editing a table file takes effect on the next restart, not live — no file-watching for tables (unlike the hotkey, which has an explicit live-rebind path via AD-5).
- **Supersedes:** `prd.md` §4.5 FR-11 and §9 Assumptions Index assumed a single shared file; this run resolved it to the split above (the PRD is updated to match — see below).

### AD-7 — All failures are silent to the user, logged locally

- **Binds:** all adapters, `core/`, `app.py`
- **Prevents:** any adapter *or* core conversion error surfacing an error dialog, notification, or other UI feedback (violates the PRD's explicit no-feedback stance) — and, equally, failures vanishing with no trace at all, making the tool unfixable when something breaks.
- **Rule:** adapter exceptions (missing binary, timeout, non-text selection, etc.) are caught at the adapter boundary; `core/` exceptions (unexpected input during conversion) are caught by `app.py` around the conversion call. Both paths write to the same local rotating log file (format pinned in Consistency Conventions). Nothing is ever raised to the UI layer or surfaced to the user.

### AD-8 — Direction detection stays purely script-based

- **Binds:** `core/`
- **Prevents:** a future `core/` implementer adding linguistic/dictionary lookup ("is this a real word") or Latin-fragment whitelisting (protecting paths/commands from mangling) — both explicitly rejected in `addendum.md` → Rejected Alternatives for speed/simplicity over precision (PRD FR-2, FR-3).
- **Rule:** `core/`'s direction-detection and mixed-script handling logic branches only on Unicode script (Cyrillic vs Latin). No dictionary/word-validity checks, no fragment whitelisting — not without a new AD explicitly superseding this one. Non-alphabetic characters (digits, punctuation, whitespace) are script-neutral: they never start a new Segment on their own and join whichever script-bearing Segment they're adjacent to.

### AD-9 — Single instance, enforced by lock file

- **Binds:** `app.py`
- **Prevents:** the manual app-menu launch path (FR-12) and the autostart path (FR-13, default-on) both being live at once, which would register two `HotkeyListener` instances for the same combo with undefined behavior on trigger.
- **Rule:** `app.py` acquires a lock file (`$XDG_STATE_HOME/puntoieshruk/puntoieshruk.lock`) at startup. If already held, the new process exits immediately without wiring any adapter or opening a second tray icon.

### AD-10 — Port absence/failure contract

- **Binds:** `SelectionReader`, `TextInjector` ports, all adapters
- **Prevents:** two independently-built adapters disagreeing on how "nothing to do" vs. "something broke" is signaled (`None` vs `""` vs a raised exception), which the caller in `app.py` can't handle consistently.
- **Rule:** `SelectionReader.read()` returns `None` when there is no active PRIMARY selection (FR-1's no-op case) and returns the selected text otherwise; it never returns an empty string to mean "nothing." Any adapter failure (missing binary, timeout, non-text content) raises an exception, caught per AD-7. `TextInjector.inject(text)` returns nothing on success and raises on failure — same catch path.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Naming (entities, files, interfaces) | Ports are `<Noun>` interfaces in `ports/` (e.g. `SelectionReader`); adapters are `<Tech><Noun>` in `adapters/<tech>/` (e.g. `X11SelectionReader`); filenames snake_case matching the class. |
| Data & formats (config, logs) | All on-disk config is JSON (AD-6). Logs are JSON Lines — one `{timestamp, adapter, error}` JSON object per line, written via a single shared logger — no adapter prints or writes output directly. |
| State & cross-cutting (mutation, errors, logging) | `ConfigStore` is the only file writer (AD-6). Errors are caught at the adapter/`core/` boundary, never propagated into `ui/` (AD-7). |
| Version display (FR-10) | The tray's version label reads from the installed package's metadata (e.g. `importlib.metadata.version("puntoieshruk")`) at runtime — never a separately hardcoded string, so it can't drift from the `.deb`'s actual version (FR-9). |

## Stack

| Name | Version |
| --- | --- |
| Python | 3.12 (Ubuntu 24.04 default) |
| PySide6 (Qt for Python) | 6.11.x |
| pynput | 1.8.2 |
| xclip | system package (Ubuntu noble universe) |
| xdotool | system package (Ubuntu noble universe) |

## Structural Seed

```text
puntoieshruk/
  core/              # conversion engine — script detection, Substitution Table application (AD-1)
  ports/             # SelectionReader, TextInjector, HotkeyListener, SessionDetector, ConfigStore (AD-2)
  adapters/
    x11/             # xclip-, xdotool-, pynput-backed implementations of the five ports
    noop/            # Wayland-session stand-ins for HotkeyListener/SelectionReader/TextInjector (AD-4)
  ui/                # PySide6 tray icon + Settings dialog (FR-8, FR-10, FR-11, FR-13)
  app.py             # orchestrator: SessionDetector gate, wiring, Qt event loop start (AD-4)
  tables/            # default Substitution Tables shipped with the package (ru-en.json)
packaging/
  debian/            # .deb control files, .desktop entries (FR-9, FR-12)
```

**Runtime layout (deployment):**

| What | Where |
| --- | --- |
| User settings + tables | `$XDG_CONFIG_HOME/puntoieshruk/` (`settings.json`, `tables/*.json`) |
| Local debug log | `$XDG_STATE_HOME/puntoieshruk/puntoieshruk.log` |
| Autostart entry | `$XDG_CONFIG_HOME/autostart/puntoieshruk.desktop` (FR-13) |
| App menu entry | `/usr/share/applications/puntoieshruk.desktop` (installed by the `.deb`, FR-12) |

## Capability → Architecture Map

| Feature (PRD §4) | Lives in | Governed by |
| --- | --- | --- |
| 4.1 Selection-Based Layout Conversion (FR-1–FR-4) | `core/`, `ports/selection_reader.py`, `ports/text_injector.py`, `adapters/x11/` | AD-1, AD-3, AD-8, AD-10 |
| 4.2 Session-Aware Operation (FR-5–FR-6) | `app.py`, `ports/session_detector.py`, `adapters/noop/` | AD-4, AD-9 |
| 4.3 Substitution Table Configuration (FR-7) | `ConfigStore`, `tables/` | AD-6 |
| 4.4 Packaging and Presence (FR-8, FR-9, FR-12) | `ui/`, `packaging/debian/` | Structural Seed (runtime layout) |
| 4.5 Minimal Settings and Versioning (FR-10, FR-11, FR-13) | `ui/`, `ConfigStore`, `ports/hotkey_listener.py` | AD-5, AD-6 |

## Deferred

- **Wayland adapter set** (`SelectionReader`, `TextInjector`, `HotkeyListener` implementations) — ports already fix the seam (AD-2); no Wayland adapter code exists yet. Revisit when the user's primary session moves to Wayland.
- **Packaging mechanism** (system `python3-pyside6` apt dependency vs. a vendored/bundled PySide6) — Launchpad shows `python3-pyside6.qtwidgets` ships only from Ubuntu 24.10 (oracular) onward, **not** on the user's live 24.04 (noble); the apt-dependency route is therefore unlikely to work as-is. Vendoring a bundled PySide6 (the PyPI wheels ship their own Qt, split across `PySide6-Essentials`/`PySide6-Addons`) is the working default to build against; confirm at build time, not here.
- **Substitution Table fields beyond the two directional maps** (AD-6 pins `latin_to_cyrillic`/`cyrillic_to_latin`; anything else, e.g. metadata like a display name) — implementation detail; code owns it once written.
- **Testing framework choice** — not raised during this run; `core/`'s zero-OS-dependency design (AD-1) is what makes it unit-testable, whichever framework is picked.
- **Additional language pairs beyond Russian↔English** — the one-file-per-pair convention (AD-6) supports it; no specific pairs are designed now.
- **"New port vs. extend an existing one" judgment call** (AD-2's escape hatch for a future OS-facing capability) — deliberately left to whoever adds it; a hobby-scope project doesn't need a decision procedure for a capability that doesn't exist yet.
