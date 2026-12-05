---
baseline_commit: 339a0a52bf99035b5ef9de822b943084c53fcfd9
---

# Story 2.2: Install PuntoIeshruk from a self-built `.deb` package

Status: in-progress

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a user,
I want to install the app with a single `.deb` file,
so that I don't have to manually assemble a Python environment myself.

## Acceptance Criteria

1. **Given** a built `puntoieshruk.deb` package, **when** the user installs it (e.g. `dpkg -i puntoieshruk.deb`), **then** the application, its tray integration (Story 2.1), and its hotkey integration (Epic 1) all work immediately without further manual setup — and no public package repository is required, the package is self-contained. [FR-9]
2. **Given** PySide6's `python3-pyside6.qtwidgets` apt package is not available on the user's Ubuntu 24.04 (noble), **when** the package is built, **then** PySide6 is vendored/bundled into the `.deb` rather than declared as an apt dependency. [Architecture Deferred note]

## ⚠️ Read this before writing any code — this story is the riskiest one so far, in a different way than Epic 1's

Every prior story's riskiest action was a live keystroke injection (typed into whatever window has focus) or a background process that gets killed afterward — both fully local and reversible within seconds. **This story's riskiest action is `sudo dpkg -i puntoieshruk.deb`: a system-wide package install requiring root, writing ~250–400MB under `/opt/puntoieshruk`, modifying the system's dpkg database.** That is a categorically bigger, harder-to-reverse action than anything Epic 1 or Story 2.1 did.

**Building the `.deb` locally is safe and fully automatable — installing it system-wide is not.** `dpkg-deb --build` only writes files under this repo's own `dist/` directory (already gitignored); nothing about building touches system state. Actually running `sudo dpkg -i` — or its uninstall counterpart `sudo dpkg -r puntoieshruk` — is **out of scope for automatic execution during this story's implementation**. Do every other task, including producing and inspecting the `.deb` file, without asking. Do **not** run `dpkg -i`/`apt install ./puntoieshruk.deb` without the user's explicit go-ahead first — this is a Manual Verification Checklist step requiring confirmation, the same discipline Stories 1.1–1.4 applied to live keystroke injection, just for a categorically more consequential action.

## Design decisions (resolved here so implementation has no open questions)

**Vendoring strategy: `pip install --target`, not a vendored venv.** A `venv` bakes its creation-time absolute path into every shebang and into `pyvenv.cfg`; moving/installing it to a different final path (`/opt/puntoieshruk`) than where it was built is a well-known source of broken installs unless the venv is built at exactly the final absolute path (which would require building directly under a real `/opt/puntoieshruk` on the build machine, itself requiring root). Avoid all of that: use `pip install --target=<staging>/opt/puntoieshruk/lib .` to copy the project and its dependencies (PySide6, pynput) as plain files — no interpreter vendored, no baked-in absolute paths to break. This relies on the **system's own `python3`** at runtime (Ubuntu 24.04 ships 3.12 by default, matching `pyproject.toml`'s `requires-python = ">=3.12"` — declared as a `Depends:` below), not a vendored one.

**Launcher: a hand-written shell script, not pip's auto-generated console-script.** `/usr/bin/puntoieshruk` is a small script (source at `packaging/debian/launcher.sh`, copied into the staged tree by the build script) that sets `PYTHONPATH=/opt/puntoieshruk/lib` and execs the system `python3 -m puntoieshruk.app`. This sidesteps the shebang-path problem entirely — no `[project.scripts]` entry point is needed in `pyproject.toml`, since `python -m puntoieshruk.app` already works via the existing `if __name__ == "__main__": main()` block (unchanged since Story 1.1).

**Binary compatibility is already confirmed, not a guess.** Story 2.1's own `pip install` output (this session) showed the resolved PySide6 wheels are `manylinux_2_34_x86_64` — meaning they need glibc ≥ 2.34 to run. This dev machine's glibc is 2.39 (`ldd --version`), and Ubuntu 24.04 noble ships glibc 2.39 as standard — compatible. `Architecture: amd64` in `DEBIAN/control` is hardcoded, not auto-detected — this project targets exactly one platform (the user's own Kubuntu machine), and multi-arch support is not asked for anywhere in the PRD.

**`DEBIAN/control`'s `Version:` field is generated at build time from `pyproject.toml`, never hand-duplicated.** Same "single source of truth" philosophy FR-10 already established for the tray's version label (`importlib.metadata.version`, Story 2.4's job) — the control file template checked into git has a `Version: @VERSION@` placeholder; `build.sh` substitutes the real value read from `pyproject.toml` (via stdlib `tomllib`, no new dependency) at build time, so the version can never drift between the two files.

**System `Depends:`**: `python3 (>= 3.12)`, `xclip`, `xdotool`, `x11-xkb-utils` (the package providing `setxkbmap`) — the three system binaries every X11 adapter since Story 1.1 has shelled out to, plus the interpreter version this vendoring strategy relies on. **No `python3-pyside6*` dependency** — that's the entire point of AC 2; PySide6 is vendored inside `/opt/puntoieshruk/lib`, not installed via apt.

**No `postinst`/`prerm` maintainer script.** Nothing in this story's scope needs one: no systemd service, no compiled-extension `ldconfig` step, and autostart registration is deliberately **not** a dpkg hook — Architecture AD-6 makes `ConfigStore` the sole writer of the autostart `.desktop` file, triggered by application-level logic (Story 2.6's Settings checkbox), not package installation. Adding a postinst here would contradict that invariant.

**No new automated tests in `tests/`.** Every prior story's tests are fast (<1s total) and fully hermetic (no network, no multi-hundred-MB downloads). Building a real `.deb` needs network access (`pip install` fetching PySide6) and takes real wall-clock time — adding that to the default `pytest tests/ -q` run would break the fast, hermetic testing discipline established since Story 1.1. Verification here is: (a) build the `.deb` directly (Task 5, safe/automatic) and inspect it with `dpkg-deb --info`/`--contents` (also safe, read-only), and (b) the Manual Verification Checklist's actual-install step, which needs the user's go-ahead per the safety note above.

## Tasks / Subtasks

- [x] Task 1: Write the `DEBIAN/control` template (AC: 1, 2)
  - [x] `packaging/debian/control`: `Package: puntoieshruk`, `Version: @VERSION@` (placeholder, substituted at build time), `Section: utils`, `Priority: optional`, `Architecture: amd64`, `Depends: python3 (>= 3.12), xclip, xdotool, x11-xkb-utils`, `Maintainer: Ilshat Minnibaev <ilshatminnibaev@gmail.com>`, and a short + long `Description:` (Debian control format — long-description continuation lines indented by exactly one space) describing PuntoIeshruk's core function.
- [x] Task 2: Write the launcher script (AC: 1)
  - [x] `packaging/debian/launcher.sh`: `#!/bin/sh` script that sets `PYTHONPATH=/opt/puntoieshruk/lib` (prepended, preserving any existing `PYTHONPATH`) and `exec`s `/usr/bin/python3 -m puntoieshruk.app "$@"`.
- [x] Task 3: Write the build script (AC: 1, 2)
  - [x] `packaging/debian/build.sh`: cleans/creates a staging directory under this repo's own `dist/` (e.g. `dist/deb-staging/`, already gitignored); runs `pip install --target=<staging>/opt/puntoieshruk/lib .` from the repo root (installs the project plus its `pynput`/`PySide6` dependencies as plain files); copies `launcher.sh` to `<staging>/usr/bin/puntoieshruk` and `chmod +x` it; reads `version` from `pyproject.toml` via stdlib `tomllib` and substitutes it into `control`'s `@VERSION@` placeholder, writing the result to `<staging>/DEBIAN/control`; runs `dpkg-deb --build --root-owner-group <staging> dist/puntoieshruk.deb`.
- [x] Task 4: Make the build script executable and run it once to confirm it produces a `.deb` (AC: 1, 2)
  - [x] `chmod +x packaging/debian/build.sh`; run it; confirm `dist/puntoieshruk.deb` exists.
- [x] Task 5: Inspect the built package without installing it (AC: 1, 2)
  - [x] `dpkg-deb --info dist/puntoieshruk.deb`: confirm `Package: puntoieshruk`, `Version:` shows the real `pyproject.toml` version (not literally `@VERSION@`), `Architecture: amd64`, and the `Depends:` line matches Task 1 exactly.
  - [x] `dpkg-deb --contents dist/puntoieshruk.deb`: confirm `/usr/bin/puntoieshruk` is present and executable, and `/opt/puntoieshruk/lib/` contains `puntoieshruk/app.py` and PySide6's installed files.
  - [x] If `lintian` happens to be available, run it for advisory warnings only — not a blocking gate for this story (not installed in this dev environment as of this story's authoring).
- [ ] Task 6: Extend the Manual Verification Checklist (AC: 1, 2) — **requires explicit user go-ahead before executing, per the safety note above**
  - [ ] Add steps: `sudo dpkg -i dist/puntoieshruk.deb`; confirm no errors; confirm `puntoieshruk` is on `PATH` and launches (tray icon appears per Story 2.1, hotkey conversion works per Epic 1) with no manual setup beyond the install itself; confirm `sudo dpkg -r puntoieshruk` cleanly removes it (keeps the system reversible after verification).
- [x] Task 7: Confirm no regressions in the existing (unrelated) test suite (AC: 1, 2)
  - [x] `pytest` must be 100% green — this story adds no new Python application code, only packaging tooling, so nothing here should be able to break the existing 101 tests; run them anyway to be certain.

## Dev Notes

### Architecture Compliance

- **Structural Seed / Capability → Architecture Map:** "4.4 Packaging and Presence (FR-8, FR-9, FR-12) | `ui/`, `packaging/debian/`" — this story is the first to populate `packaging/debian/`; Story 2.3 adds a `.desktop` file into the same directory later, not this story's job. [Source: ARCHITECTURE-SPINE.md#Capability → Architecture Map, #Structural Seed]
- **Deferred note (PySide6 vendoring):** "Launchpad shows `python3-pyside6.qtwidgets` ships only from Ubuntu 24.10 (oracular) onward, not on the user's live 24.04 (noble)... Vendoring a bundled PySide6... is the working default to build against; confirm at build time, not here." This story *is* that confirmation — the Deferred note explicitly expected this exact question to be resolved here, not earlier. [Source: ARCHITECTURE-SPINE.md#Deferred]
- **AD-6 (ConfigStore is the sole config/autostart-file writer):** Unaffected, and the reason this story adds no `postinst` script — see Design decisions above. [Source: ARCHITECTURE-SPINE.md#AD-6]
- **No changes to `core/`, `ports/`, `adapters/`, or `ui/`** — this story is pure packaging tooling; every Python module from Stories 1.1–2.1 is installed as-is via `pip install --target`, not modified.

### Why this story doesn't add a `[project.scripts]` entry point

`python -m puntoieshruk.app` already works today (the `if __name__ == "__main__": main()` block has been in `app.py` since Story 1.1) — a hand-written launcher script that invokes it directly is simpler and avoids the venv/console-script shebang-relocation problem entirely (see Design decisions). Do not add an entry point to `pyproject.toml` for this story; there is no need for one.

### Library / Framework Requirements

No new Python dependency. `tomllib` (used only inside `build.sh`, a shell script that shells out to `python3 -c "..."` for the version read) is stdlib since Python 3.11.

### File Structure Requirements

New files only; no existing Python module changes:

```
packaging/
  debian/
    control              # NEW: DEBIAN/control template, Version: @VERSION@ placeholder
    launcher.sh           # NEW: /usr/bin/puntoieshruk launcher (PYTHONPATH + exec system python3 -m puntoieshruk.app)
    build.sh              # NEW: stages the tree, pip install --target, substitutes version, runs dpkg-deb --build
dist/                      # Build output — already gitignored, not committed
  deb-staging/              # Intermediate staging tree (pip install --target destination, control, launcher)
  puntoieshruk.deb          # Final build artifact
```

### Testing Standards Summary

Unlike every prior story, this one adds **no new automated pytest tests** — see Design decisions above for why (network-dependent, multi-hundred-MB build, breaks the fast/hermetic testing discipline). Verification is: Task 5's `dpkg-deb --info`/`--contents` inspection (safe, automatic, part of this story's own implementation) plus Task 6's actual-install check (needs explicit user go-ahead — do not run `dpkg -i`/`dpkg -r` without it). Run the existing 101-test suite (Task 7) purely as a regression guard; this story touches no code any of those tests exercise.

### Previous Story Intelligence (Stories 1.1–2.1)

- Story 2.1 already resolved PySide6's exact wheel resolution on this dev machine: `PySide6==6.11.1`, pulling in `PySide6_Essentials`, `PySide6_Addons`, and `shiboken6`, all `manylinux_2_34_x86_64` wheels (confirmed via that story's own `pip install -e .` output). This story's vendoring step (`pip install --target`) will pull the identical set of packages, just into a target directory instead of the dev `.venv`.
- `pyproject.toml`'s `dependencies` list (`pynput==1.8.2`, `PySide6~=6.11`) is exactly what gets vendored — nothing in this story changes `pyproject.toml` itself.
- Dev environment: `dpkg-deb`, `dpkg` are both available on this machine (confirmed); `lintian` is not (Task 5 treats it as optional/advisory only, not a blocker). `dpkg --print-architecture` confirms `amd64`.
- `.gitignore` already excludes `dist/` and `build/` — no `.gitignore` change needed for this story's build artifacts.

### References

- [Source: prd.md#FR-9] — the PRD requirement this story satisfies.
- [Source: prd.md#§4.4 Packaging and Presence] — "Installing the built package (e.g. via `dpkg -i`) installs the application along with its tray and hotkey integration. No public package repository is required or provided in this scope."
- [Source: ARCHITECTURE-SPINE.md#Deferred] — the PySide6-vendoring note this story resolves; the Launchpad/Ubuntu-version compatibility research behind it.
- [Source: ARCHITECTURE-SPINE.md#Structural Seed, #Runtime Layout, #AD-6] — `packaging/debian/` placement; why no `postinst` script.
- [Source: epics.md#Story 2.2] — original story definition this file was built from.
- [Source: pyproject.toml] — the exact dependency set (`pynput==1.8.2`, `PySide6~=6.11`) this story vendors; `requires-python = ">=3.12"`, matching the `Depends:` field's Python version constraint.

## Open Questions

None. The two points that most needed resolving up front — how to avoid the venv-relocation trap (answer: `pip install --target` + a hand-written launcher, not a vendored venv) and where the line is between "safe to automate" and "needs explicit go-ahead" (answer: building/inspecting the `.deb` is automatic, `dpkg -i`/`dpkg -r` is not) — are both resolved above.

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

### File List
