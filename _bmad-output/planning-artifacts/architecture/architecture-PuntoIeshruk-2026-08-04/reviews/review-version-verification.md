# Review: Version/Tech Verification — ARCHITECTURE-SPINE.md

**Subject:** `_bmad-output/planning-artifacts/architecture/architecture-PuntoIeshruk-2026-08-04/ARCHITECTURE-SPINE.md`
**Cross-checked against:** `.memlog.md` in the same directory, plus live web research performed for this review (searches run 2026-08-04).
**Verdict: MOSTLY VERIFIED, with two silent gaps and one under-stated risk.**

The memlog shows genuine research activity (not just training-data recall) for three of the five Stack rows, and it correctly preserves an open uncertainty in the Deferred section rather than asserting a confident answer. But two Stack rows are presented with the same confidence as the researched ones while having no corresponding memlog entry at all, and the one flagged uncertainty now has enough evidence to lean a direction the spine doesn't reflect.

## Findings

### 1. [MEDIUM] Python 3.12 / "Ubuntu 24.04 default" — asserted with no memlog trace
- **Spine:** Stack table, `Python | 3.12 (Ubuntu 24.04 default)`
- **Memlog:** no `(version)` entry mentions Python at all — only PySide6, xdotool, and pynput have explicit verification notes.
- **My research:** confirms the claim is *correct* — Ubuntu 24.04 LTS ships Python 3.12 (3.12.3 base, patched via `python3.12` ubuntu security updates) as the default `python3`.
- **Issue:** the claim happens to be true, but it's stated in the Stack table with the same declarative confidence as rows the memlog shows were actually checked. Nothing in the memlog indicates this was reality-checked during the session rather than recalled from training data. Low-risk fact, but it breaks the pattern the rest of the table follows and sets a bad precedent (an equally confident but wrong claim would look identical).

### 2. [MEDIUM] xclip "system package (Ubuntu noble universe)" — asserted with no memlog trace
- **Spine:** Stack table, `xclip | system package (Ubuntu noble universe)`
- **Memlog:** the noble/universe verification note names only `xdotool` ("xdotool present in Ubuntu 24.04 (noble) universe repo"). xclip is never mentioned in any memlog entry.
- **My research:** confirms the claim is correct — `xclip` 0.13-3 is in Ubuntu noble's universe component (packages.ubuntu.com / Launchpad).
- **Issue:** same pattern as #1 — a specific packaging claim (repo component, release) stated as fact with no visible research step. It's right, but the memlog gives no reason to trust it was checked rather than assumed by analogy to xdotool.

### 3. [MEDIUM] "Genuine uncertainty" on `python3-pyside6.qtwidgets`/24.04 is understated — current evidence leans "not available"
- **Spine:** Deferred section — "genuine uncertainty on whether `python3-pyside6.qtwidgets` is available on Ubuntu 24.04 noble or only 24.10+; resolve at build time, not here."
- **Memlog:** "python3-pyside6 apt package build activity confirmed into 2026 on noble, but one source claims python3-pyside6.qtwidgets only ships from Ubuntu 24.10+/Debian 13+ — genuine uncertainty on user's live 24.04, flagged not resolved." This is the one place in the whole spine where uncertainty is honestly preserved instead of resolved by assertion — good practice, correctly not overstated in the AD/Stack sections.
- **My research:** Launchpad has no `python3-pyside6.qtwidgets` package for noble (24.04) at all — it only appears starting with oracular (24.10). Ubuntu 24.04 does carry `python3-pyside2.qtwidgets` (PySide2, not 6) and `python3-pyqt6` (a different binding), but not PySide6 Qt-widgets bindings via apt.
- **Issue:** this isn't a contradiction of the spine (which correctly defers rather than asserts), but the framing as an open 50/50 "genuine uncertainty" undersells where the evidence currently points: apt-installable PySide6 widgets bindings on the user's actual 24.04 system look unlikely to exist. Since the Structural Seed / Deferred section ties this directly to the `.deb` packaging path (FR-9, FR-12) and to whether PySide6 needs to be vendored/pip-installed instead of an apt dependency, this deserves a stronger flag now (e.g. "leans toward not available — plan for pip-vendored PySide6 unless build-time check proves otherwise") rather than being left as neutral, unresolved uncertainty.

### 4. [LOW] PySide6 packaging split not reflected
- **Spine:** Stack table lists `PySide6 (Qt for Python) | 6.11.x`.
- **My research:** current PySide6 releases (6.10.x/6.11.x line) ship the meta-package `PySide6` as an alias over `PySide6-Essentials` + `PySide6-Addons`; `python3-pyside6.qtwidgets` specifically (finding #3) is one Debian sub-package split out of that. Version 6.11.x itself is real and current (6.11.1 confirmed on Arch/Fedora rawhide as of this research), so the number is fine.
- **Issue:** minor — no functional problem for v1, but worth knowing the packaging story is more fragmented than "one version number" suggests, feeding back into finding #3's packaging-mechanism decision.

### 5. [LOW] pynput's Xlib/X11-only behavior — verified, no issue found
- **Spine:** implicit in AD-3/Stack (pynput used in X11 adapter set).
- **Memlog:** explicitly verified — pynput uses an Xlib backend on X11, doesn't work natively under Wayland without XWayland/uinput, `GlobalHotKeys` convenience class exists. My research corroborates version 1.8.2 as current (released May 12, 2026) and actively maintained.
- No discrepancy; listed here only to confirm this row of the Stack table passed verification cleanly, unlike findings #1–2.

## Items independently re-confirmed as accurate (no discrepancy found)
- **PySide6 6.11.x** — real, current branch (6.11.1 latest observed), matches memlog's verified note and QSystemTrayIcon/StatusNotifierItem tray-support claim is consistent with known Qt-on-Linux behavior.
- **pynput 1.8.2** — real, current, matches memlog.
- **xdotool system package (Ubuntu noble universe)** — confirmed (`1:3.20160805.1-5build1`, universe, noble), matches memlog's explicit verification and AD-3's "XTest via xdotool" claim (xdotool does use the XTEST extension).

## Summary
No named technology is fabricated, discontinued, or role-mismatched, and no verified version number was found to be wrong. The process gap is narrower than a full audit might fear: two Stack-table rows (Python/Ubuntu-default, xclip/universe) are stated with researched-looking confidence but have no memlog trace, and the one place genuine uncertainty was correctly preserved (PySide6 apt packaging on 24.04) now has enough evidence available to sharpen — current data leans toward the apt package not existing on the user's actual 24.04 system, which has direct consequences for the FR-9/FR-12 `.deb` packaging design still marked "resolve at build time."
