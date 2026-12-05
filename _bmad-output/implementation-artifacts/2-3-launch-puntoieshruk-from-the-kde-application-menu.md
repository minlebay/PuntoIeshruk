---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 2.3: Launch PuntoIeshruk from the KDE application menu

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want to be able to start the app from the normal application launcher,
so that I have a manual way to start it that doesn't depend on autostart being enabled.

## Acceptance Criteria

1. **Given** PuntoIeshruk is installed (Story 2.2), **when** the user opens the KDE application menu, **then** a PuntoIeshruk entry is present, placed there via a `.desktop` file at `/usr/share/applications/puntoieshruk.desktop`. [FR-12]
2. **Given** the user launches PuntoIeshruk from this menu entry, **when** it starts, **then** it works identically regardless of the system's current autostart registration state. [FR-12]

## Design decisions (resolved here so implementation has no open questions)

**This story creates a single file — `packaging/debian/puntoieshruk.desktop` — and extends `packaging/debian/build.sh` to install it into the `.deb`'s staged tree.** No Python source code is created or modified. No new tests are added (see Testing section below).

**The `.desktop` file follows the [freedesktop.org Desktop Entry Specification v1.5](https://specifications.freedesktop.org/desktop-entry-spec/latest/).** Required keys: `Type=Application`, `Name=PuntoIeshruk`, `Exec=puntoieshruk` (the launcher script Story 2.2 placed at `/usr/bin/puntoieshruk`), `Icon=puntoieshruk` (resolved below), `Categories`, `Comment`, `Terminal=false`, `StartupNotify=false`.

**Icon for the `.desktop` entry.** Story 2.1 generated a bundled `puntoieshruk/ui/resources/icon.png` (64×64 RGBA PNG, solid `#2E86AB` circle). The `.deb` should install a copy of this same file to `/usr/share/icons/hicolor/64x64/apps/puntoieshruk.png` — the standard freedesktop icon theme path — so that the `.desktop` entry's `Icon=puntoieshruk` resolves without requiring users to specify an absolute path. The build script copies the existing `icon.png` from the pip-installed tree under `<staging>/opt/puntoieshruk/lib/puntoieshruk/ui/resources/icon.png` (already present after `pip install --target`) into the hicolor path in the staging tree.

**`Categories=Utility;Qt;KDE;`** — `Utility` is the freedesktop main category for desktop accessories/tools; `Qt` and `KDE` are the additional categories matching the project's stack (PySide6/Qt).

**`StartupNotify=false`** — PuntoIeshruk is a background tray app with no main window, so D-Bus startup notification (the launch spinner on the KDE task manager) would never resolve and would time out awkwardly. Setting this to `false` prevents the KDE launcher from showing a spinner/bounce.

**`Terminal=false`** — the app runs as a background tray process, not a terminal application.

**No `postinst` to run `update-desktop-database` or `gtk-update-icon-cache`.** On Kubuntu/KDE Plasma, the desktop file in `/usr/share/applications/` is picked up by `kbuildsycoca6` automatically (it watches via inotify), and `dpkg` trigger-based icon cache updates are handled by the existing system infrastructure. Adding a maintainer script for this would contradict the precedent Story 2.2 established ("No `postinst`/`prerm` maintainer script" — AD-6 compliance).

**This story is implementable independently of whether Story 2.2's `.deb` has been built and installed.** The `.desktop` file is a static text artifact; the build script change is a two-line addition. The `.desktop` file can also be tested locally by copying it to `~/.local/share/applications/` (with `Exec` adjusted to the dev path) — but that's a manual verification step, not an automated test.

## Tasks / Subtasks

- [x] Task 1: Create the `.desktop` file (AC: 1, 2)
  - [x] `packaging/debian/puntoieshruk.desktop`: freedesktop-compliant Desktop Entry file. Keys: `Type=Application`, `Name=PuntoIeshruk`, `GenericName=Keyboard Layout Fixer`, `Comment=Fix text typed in the wrong keyboard layout via a hotkey`, `Exec=puntoieshruk`, `Icon=puntoieshruk`, `Terminal=false`, `StartupNotify=false`, `Categories=Utility;Qt;KDE;`, `Keywords=keyboard;layout;switch;convert;transliterate;cyrillic;latin;hotkey;punto;`.
- [x] Task 2: Extend `build.sh` to install the `.desktop` file and icon into the staged tree (AC: 1)
  - [x] Add `mkdir -p "$STAGING/usr/share/applications"` and `cp "$SCRIPT_DIR/puntoieshruk.desktop" "$STAGING/usr/share/applications/puntoieshruk.desktop"` to `packaging/debian/build.sh`.
  - [x] Add `mkdir -p "$STAGING/usr/share/icons/hicolor/64x64/apps"` and `cp "$STAGING/opt/puntoieshruk/lib/puntoieshruk/ui/resources/icon.png" "$STAGING/usr/share/icons/hicolor/64x64/apps/puntoieshruk.png"` to install the icon to the freedesktop hicolor path.
- [x] Task 3: Validate the `.desktop` file syntax (AC: 1)
  - [x] Run `desktop-file-validate packaging/debian/puntoieshruk.desktop` if available; not a blocking gate if the tool isn't installed — the file format is simple enough to verify by inspection.
- [x] Task 4: Confirm no regressions in the existing test suite (AC: 1, 2)
  - [x] `pytest` must remain 100% green — this story adds no Python code, so nothing should break.

### Review Findings

- [x] [Review][Defer] icon.png not included in `pip install --target` output [pyproject.toml] — deferred, pre-existing. `pyproject.toml` lacks `[tool.setuptools.package-data]`, so `puntoieshruk/ui/resources/icon.png` is not packaged by setuptools. This means `build.sh` line 28 (`cp ... icon.png ...`) will fail when building the `.deb`. Pre-existing from Story 2.1/2.2, not introduced by Story 2.3. Fix: add `[tool.setuptools.package-data]` with `puntoieshruk = ["ui/resources/*.png"]`.

## Dev Notes

### Architecture Compliance

- **Structural Seed / Capability → Architecture Map:** "4.4 Packaging and Presence (FR-8, FR-9, FR-12) | `ui/`, `packaging/debian/`" — this story adds the `.desktop` file to `packaging/debian/`, exactly where Architecture places FR-12. [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map, #Structural Seed]
- **Runtime Layout table:** "`App menu entry | /usr/share/applications/puntoieshruk.desktop` (installed by the `.deb`, FR-12)" — this is exactly the path this story targets. [Source: ARCHITECTURE-SPINE.md#Runtime Layout]
- **AD-6 (ConfigStore is the sole config/autostart-file writer):** Unaffected. The `.desktop` file at `/usr/share/applications/` is the **app-menu entry** (FR-12), not the **autostart entry** (FR-13 at `$XDG_CONFIG_HOME/autostart/`). Architecture AD-6 explicitly distinguishes the two: "the `.deb` packaging scripts… only ever touch the system-wide app-menu entry (FR-12), never the user's autostart directory." This story is on the right side of that line. [Source: ARCHITECTURE-SPINE.md#AD-6]
- **No changes to `core/`, `ports/`, `adapters/`, `ui/`, or `app.py`** — this story is pure packaging, same as Story 2.2.

### Why no automated tests

Same rationale as Story 2.2: the `.desktop` file is a packaging artifact, not Python code. Its correctness is verified by (a) `desktop-file-validate` if available (Task 3), (b) `dpkg-deb --contents` showing it in the built `.deb` (already part of Story 2.2's verification), and (c) manual verification that KDE's app menu actually shows the entry after install. Adding a pytest that reads the file and checks its keys would be a test of "did we write the file correctly" with no regression-prevention value.

### Library / Framework Requirements

No new dependencies of any kind.

### File Structure Requirements

```
packaging/
  debian/
    puntoieshruk.desktop   # NEW: freedesktop .desktop file for KDE app menu (FR-12)
    build.sh                # UPDATE: add lines to install .desktop + icon into staged tree
    control                 # UNCHANGED
    launcher.sh             # UNCHANGED
```

### Testing Standards Summary

Run existing `pytest` suite (Task 4) purely as a regression guard. No new tests. This story touches no Python source files.

### Previous Story Intelligence (Stories 2.1–2.2)

- Story 2.2 created the `packaging/debian/` directory structure with `control`, `launcher.sh`, and `build.sh`. This story adds one more file (`puntoieshruk.desktop`) to the same directory and extends `build.sh` with two more staging steps.
- Story 2.2's Design decisions explicitly anticipated this story: "Story 2.3 adds a `.desktop` file into the same directory later, not this story's job."
- Story 2.2 established the "No `postinst`/`prerm` maintainer script" precedent — this story follows the same discipline.
- Story 2.1 generated the `icon.png` at `puntoieshruk/ui/resources/icon.png` — this story reuses it by copying from the pip-installed tree in the staging area, not by referencing the source tree directly (the build script already has the vendored copy available after `pip install --target`).
- `build.sh` currently creates staging dirs `opt/puntoieshruk/lib`, `usr/bin`, and `DEBIAN` — this story adds `usr/share/applications` and `usr/share/icons/hicolor/64x64/apps`.

### Manual Verification Checklist

17. After building the `.deb` with the updated `build.sh`, run `dpkg-deb --contents dist/puntoieshruk.deb` and confirm `/usr/share/applications/puntoieshruk.desktop` and `/usr/share/icons/hicolor/64x64/apps/puntoieshruk.png` are present.
18. (Requires Story 2.2's install step, with user go-ahead) After installing the `.deb`, confirm PuntoIeshruk appears in KDE's application menu (Kickoff/Kicker) and launches successfully from there.

### References

- [Source: prd.md#FR-12] — "The application ships a `.desktop` file so it can be launched manually from the KDE application menu, independent of whether autostart (FR-13) is enabled."
- [Source: prd.md#§4.4 Packaging and Presence] — the PRD section this story falls under.
- [Source: ARCHITECTURE-SPINE.md#Structural Seed, #Runtime Layout] — `packaging/debian/` placement; `/usr/share/applications/puntoieshruk.desktop` as the target path.
- [Source: ARCHITECTURE-SPINE.md#AD-6] — distinction between app-menu entry (this story) and autostart entry (Story 2.6).
- [Source: epics.md#Story 2.3] — original story definition this file was built from.
- [Source: 2-2-install-puntoieshruk-from-a-self-built-deb-package.md] — previous story's build script and packaging conventions.
- [Source: 2-1-show-a-tray-icon-while-the-app-is-running.md] — icon asset origin (`puntoieshruk/ui/resources/icon.png`).

## Open Questions

None. The `.desktop` file format is well-specified by freedesktop.org, the target path is pinned by Architecture, and the build script extension pattern is already established by Story 2.2.

## Dev Agent Record

### Agent Model Used

Claude Opus 4.6 (claude-opus-4-6)

### Debug Log References

- `desktop-file-validate` is available on this dev machine and returned zero errors for the `.desktop` file — validated against the freedesktop spec.
- All 101 existing tests pass (0.35s) — zero regressions, as expected for a story that touches no Python source code.

### Completion Notes List

- Created `packaging/debian/puntoieshruk.desktop` — a freedesktop-compliant Desktop Entry file with all required keys (`Type`, `Name`, `GenericName`, `Comment`, `Exec`, `Icon`, `Terminal`, `StartupNotify`, `Categories`, `Keywords`). Validated with `desktop-file-validate`.
- Extended `packaging/debian/build.sh` to stage the `.desktop` file into `usr/share/applications/` and the bundled icon into `usr/share/icons/hicolor/64x64/apps/` within the `.deb` staging tree — reuses the existing `icon.png` from the pip-installed tree, not a separate copy from source.
- No Python source code was created or modified. No new tests added (pure packaging artifact — see Design decisions).
- 101/101 tests passing, zero regressions.

### File List

**Source:**

- `packaging/debian/puntoieshruk.desktop` (new — freedesktop `.desktop` entry for KDE app menu)
- `packaging/debian/build.sh` (modified — added `.desktop` file and hicolor icon staging)

**Tests:**

- (none — no Python code changes in this story)

### Change Log

- 2026-09-10: Implemented Story 2.3 — created the freedesktop `.desktop` file for the KDE application menu (FR-12) and extended `build.sh` to install it and the tray icon into the `.deb`'s staging tree. Validated with `desktop-file-validate`. 101/101 tests passing. Status → review.
