---
title: Rubric Review — PuntoIeshruk Architecture Spine
reviewed: ARCHITECTURE-SPINE.md (architecture-PuntoIeshruk-2026-08-04)
against: prd.md + addendum.md (prd-PuntoIeshruk-2026-08-04)
date: 2026-08-04
---

# Rubric Review — PuntoIeshruk Architecture Spine

## Overall Verdict

**Solid, close to ship-ready, with three real gaps.** The spine correctly identifies and fixes the divergence points that matter most for this hobby-scope tool (core purity, the port seam for the Wayland swap, the clipboard invariant, session-gated wiring, config propagation and storage). All eight ADs are individually enforceable by code inspection and each maps to a genuine "two implementers could diverge here" risk. The Stack table checks out as current for August 2026. The gaps are: (1) AD-7's silent-failure guarantee is scoped to adapters only, leaving `core/` exceptions with no stated containment, which risks violating the PRD's explicit no-error-UI stance; (2) mixed-script segmentation for non-alphabetic characters (digits, punctuation, whitespace) is unaddressed by AD-8, despite being directly testable under FR-3; (3) no guard against two running instances (autostart + manual launch per FR-12) double-registering the same global hotkey. None of these invalidate the spine's overall shape, but each is a genuine silent structural dimension that this altitude should own.

---

## 1. Does it fix the real divergence points for the level below?

**Mostly yes — one clear miss.**

- AD-1 (core purity), AD-2 (fixed port set), AD-3 (no CLIPBOARD), AD-4 (session-gated no-op wiring), AD-5 (direct config propagation), AD-6 (config storage split) each target a genuine fork-in-the-road a future implementer would otherwise resolve inconsistently. These are well-chosen and specific (e.g. AD-3 doesn't just say "don't use clipboard," it names the exact mechanism — PRIMARY read via `xclip -selection primary`, XTest injection via `xdotool` — closing the loophole the addendum itself flags as the common real-world Wayland anti-pattern).
- **Gap — core exception containment.** AD-7 ("Adapter failures are silent to the user, logged locally") is explicitly scoped: "**Binds:** all adapters, `app.py`." It does not bind `core/`. But `core/`'s conversion logic (segment splitting, table lookup, Unicode script classification) is exactly the kind of code most likely to throw on an edge case (empty string, unmapped character, encoding surprise) — and the PRD is explicit that failure/error UI is a rejected Non-Goal (`prd.md` §5: "Failure/error notifications or any conversion feedback UI... the user relies on visual inspection of the result"). As written, nothing in the spine says what happens when `core/`'s conversion function itself raises — whether `app.py`'s hotkey callback wraps that call in the same catch-and-log pattern AD-7 mandates for adapters, or whether an unhandled exception is allowed to propagate into the Qt event loop (potentially crashing the tray, or worse, surfacing a traceback dialog — the exact outcome AD-7 exists to prevent). Two implementers could reasonably diverge here: one wraps the whole `app.py` orchestration call (core + adapters) in one try/except; another only wraps adapter calls per AD-7's literal wording and lets core exceptions crash the app. This should either be folded into AD-7's binds list (widen it to cover `core/` invocations too) or get its own AD.
- **Gap — mixed-script segmentation boundary rule.** AD-8 fixes *that* direction detection is script-based only (no dictionary/whitelist), which correctly prevents the two rejected-alternatives from creeping back in. But it doesn't fix *how* Segments are delimited when a selection contains characters that are neither Cyrillic nor Latin — digits, punctuation, whitespace, emoji. FR-3's own consequence is testable ("Latin Segments become Cyrillic and Cyrillic Segments become Latin, simultaneously") but depends entirely on where a Segment boundary falls: does `"привет2026mir"` split into `[привет][2026mir]` (digits fused with the following Latin run) or `[привет][2026][mir]` (digits as their own neutral Segment, unconverted) or `[привет2026][mir]` (digits fused with the preceding Cyrillic run)? All three are defensible mechanical rules and produce different output for the same input — exactly the kind of thing this checklist calls a "real divergence point." This is currently undecided, not even flagged in Deferred or PRD §8 Open Questions.
- Everything else in FR-1 through FR-13 traces cleanly to an AD or a structural-seed line item (see §5 below).

## 2. Is every AD's Rule enforceable and does it actually prevent its stated divergence?

**Yes for all eight**, with the one scoping caveat above (AD-7).

| AD | Enforceable? | Notes |
| --- | --- | --- |
| AD-1 | Yes | Grep/lint-checkable: `core/` has no `import adapters` / `import ui`. |
| AD-2 | Yes | Reviewable against the fixed five-name list; any 6th port or direct adapter call from `app.py`/`ui/` is a visible violation. |
| AD-3 | Yes | Reviewable: adapter code must reference `primary`, never `clipboard`, in selection args; injection must not go through a paste step. |
| AD-4 | Yes | Reviewable: single `SessionDetector` call site in `app.py`; no other `if session ==` anywhere. |
| AD-5 | Yes | Reviewable: Settings "Apply" handler must call both `ConfigStore.save` and `HotkeyListener.rebind` directly, no watcher/poller present. |
| AD-6 | Yes | Reviewable: exactly one `settings.json` writer path plus one `tables/*.json` writer path, both inside `ConfigStore`. |
| AD-7 | Partially — see gap above | Enforceable as written, but the rule's own binds list under-covers the risk it names in "Prevents" (which talks about "any adapter surfacing an error" but the underlying goal — no error UI, ever — is broader than adapters). |
| AD-8 | Yes, but incomplete — see gap above | Enforceable as written ("branches only on Unicode script"), but doesn't specify the full partition of possible input, leaving neutral characters unaddressed. |

## 3. Is anything under Deferred actually load-bearing enough that it should have been fixed now?

**No — the Deferred list itself is fine.** Checked each entry:

- **Wayland adapter set** — correctly deferred; PRD FR-6 explicitly scopes v1 to X11-only no-op, and AD-2's port seam already makes the swap point structural. Not load-bearing now.
- **Packaging mechanism (apt `python3-pyside6` vs. vendored PySide6)** — verified this is a genuine open question, not a stale assumption: Ubuntu 24.04 (noble)'s apt archive carries `pyside6` as a source package with per-module sub-packages (`python3-pyside6.qtxml`, etc.) and `shiboken6`, but no single clean `python3-pyside6` metapackage guaranteeing `QtWidgets` — pip-in-venv is the commonly recommended route instead. Since this is a single-developer, single-machine build (not a contract between two independently-built units), deferring to build time doesn't risk divergence. Correctly deferred.
- **Substitution Table JSON schema fields** — fine to defer; the file-per-pair *boundary* is fixed by AD-6, and there's no second consumer (no table-editing UI in v1, per PRD §5 Non-Goals) that could disagree with `core/`'s own loader about the internal shape.
- **Testing framework choice** — fine to defer; doesn't affect any cross-boundary contract.
- **Additional language pairs** — fine to defer; AD-6's one-file-per-pair convention already accommodates it structurally.

The real problem isn't anything wrongly placed *in* Deferred — it's the two items from §1 above (core exception handling, segmentation boundary rule) that are **silent** rather than either fixed or explicitly deferred. Silence is worse than an explicit deferral because a future implementer has no signal that a decision is even pending.

## 4. Is named tech verified-current?

**Verified — no stale or fabricated versions found.**

- **Python 3.12** — correct as Ubuntu 24.04 LTS's default Python.
- **PySide6 6.11.x** — verified current: PySide6 6.11.1 is a real, released version (Qt for Python 6.11 series, following the 6.10 series which shipped Oct 2025–Feb 2026); package is live on PyPI with Linux manylinux wheels. Not stale, not invented.
- **pynput 1.8.2** — verified current: this is genuinely the latest pynput release on PyPI (dated May 2026 per package metadata), consistent with an August 2026 spine.
- **xclip / xdotool as system packages (Ubuntu noble universe)** — both are long-stable, unversioned system utilities; treating them as "system package" rather than pinning a version is appropriate and matches how the addendum's own research characterizes them.

No action needed here — this section of the checklist passes cleanly.

## 5. Does it cover the PRD's FR-1 through FR-13?

**Yes, all thirteen trace to the spine — one traceability wiring gap in the map table.**

| FR | Traces via | Notes |
| --- | --- | --- |
| FR-1 (hotkey-triggered conversion) | Capability Map row 4.1 → AD-1, AD-3; `ports/hotkey_listener.py` implied by AD-2 | OK |
| FR-2 (script-based direction detection) | AD-8 (Invariants section) | **Not listed in the Capability Map's row-4.1 "Governed by" column** — the map cites only AD-1, AD-3 for FR-1–FR-4, but AD-8 (which exists and is well-written) is the AD that actually governs FR-2/FR-3. A reader scanning the map alone would miss it. |
| FR-3 (mixed-script segment conversion) | AD-8 | Same gap as FR-2 — plus the segmentation-boundary content gap noted in §1. |
| FR-4 (clipboard non-interference) | AD-3 | OK, directly and explicitly. |
| FR-5 (session type detection) | Capability Map row 4.2 → AD-4 | OK. |
| FR-6 (graceful no-op on Wayland) | AD-4 | OK — no-op stub wiring rule directly satisfies this. |
| FR-7 (configurable substitution tables) | Capability Map row 4.3 → AD-6 | OK. |
| FR-8 (tray presence) | Capability Map row 4.4 → `ui/`, Structural Seed | OK — no AD needed; this is a straightforward UI-only requirement with no cross-unit divergence risk. |
| FR-9 (debian packaging) | Capability Map row 4.4 → `packaging/debian/`, Structural Seed | OK, plus correctly-scoped Deferred note on the apt-vs-vendor question. |
| FR-10 (tray context menu) | Capability Map row 4.5 → AD-5, AD-6 | OK for the settings/persist parts. **Version-string sourcing is unaddressed** — see §6 below. |
| FR-11 (hotkey config via Settings) | AD-5, AD-6 | OK — AD-6's "Supersedes" note explicitly closes the loop with `prd.md` §4.5's now-updated text, a good example of correct spine/PRD reconciliation. |
| FR-12 (application menu entry) | Capability Map row 4.4 → Structural Seed (`.desktop` install paths) | OK for the file-placement part. **Interacts with FR-13's autostart to create a dual-launch risk** — see §6 below. |
| FR-13 (autostart toggle) | Capability Map row 4.5 → AD-5, AD-6; Structural Seed autostart path | OK. |

## 6. Is every structural dimension this altitude owns decided, deferred, or an open question?

Deployment/runtime layout is well covered (config path, log path, autostart `.desktop` path, installed `.desktop` path — all under "Runtime layout (deployment)"). Two dimensions are silent rather than decided/deferred/flagged:

- **Version-string single source of truth (FR-10).** FR-10's consequence is explicit and testable: "The version shown matches the installed package version (FR-9)." The spine never says where the tray's version-menu-item reads that value from — hardcoded string in `ui/`, `importlib.metadata.version()` against the installed package, or a value threaded through from `packaging/debian/control`. These are genuinely different implementations that can silently drift apart (ship a new `.deb` with a bumped control-file version but forget to bump the hardcoded UI string). One line in AD-6 or a new minimal AD ("version is read at runtime from installed package metadata, never hardcoded in `ui/`") would close this for a single sentence of cost.
- **Single-instance / duplicate-launch guard.** FR-12 explicitly requires "Launching PuntoIeshruk from the menu works identically whether or not autostart is currently enabled" — meaning a user with autostart enabled (FR-13's default-on state) who also launches from the app menu will end up with two running processes. Both would call `HotkeyListener` to bind the same global hotkey combo; behavior in that case (silent conflict, both firing, one overwriting the other's registration, a crash) is unspecified anywhere in the spine, the PRD, or the addendum. Given AD-4's "no other code branches on session type" and AD-7's silent-failure stance, a future implementer has no guidance on whether this scenario needs a lock file, a "already running" check at `app.py` startup, or is accepted as a known edge case. This is a real operational-envelope gap for a tray app whose whole design assumes exactly one live instance.

Everything else this altitude should own — package boundaries, cross-cutting error/logging convention, naming conventions, on-disk data shapes, the OS-swap seam — is explicitly decided or explicitly and appropriately deferred.

---

## Summary of Findings (ranked by severity)

1. **(Moderate) AD-7's silent-failure/logging guarantee doesn't bind `core/`, only adapters + `app.py`.** A `core/` exception (malformed input, unmapped character, encoding edge case) has no specified containment, risking a visible crash/traceback that violates the PRD's explicit no-error-UI Non-Goal (`prd.md` §5). *Location: AD-7 "Binds" line, `ARCHITECTURE-SPINE.md`.*
2. **(Moderate) Mixed-script Segment boundary rule for non-alphabetic characters is undecided and unflagged.** AD-8 fixes script-only detection but not how digits/punctuation/whitespace partition into Segments — a directly testable behavior under FR-3 that two implementations could resolve differently. Not present in Deferred or Open Questions. *Location: AD-8, `ARCHITECTURE-SPINE.md`.*
3. **(Moderate) No single-instance guard against autostart + manual-launch double-running, which double-registers the global hotkey.** FR-12 explicitly permits the scenario that creates this risk; nothing in the spine's process/wiring model (AD-4, Structural Seed) addresses it. *Location: Structural Seed "Runtime layout" table and AD-4, `ARCHITECTURE-SPINE.md`; FR-12/FR-13, `prd.md`.*
4. **(Minor) Capability → Architecture Map row for 4.1 (FR-1–FR-4) omits AD-8**, even though AD-8 is the AD that actually governs FR-2/FR-3's direction-detection behavior. Pure traceability/documentation gap — AD-8 itself is fine. *Location: "Capability → Architecture Map" table, row "4.1", `ARCHITECTURE-SPINE.md`.*
5. **(Minor) FR-10's version-string source of truth is unspecified**, creating a drift risk between the `.deb`'s actual installed version and what the tray menu displays. *Location: Capability Map row 4.5 and Structural Seed, `ARCHITECTURE-SPINE.md`; FR-10, `prd.md`.*

**Not findings (verified clean):** Stack table versions (Python 3.12, PySide6 6.11.x, pynput 1.8.2) are all current and real as of August 2026; the packaging-mechanism Deferred item is a genuine open question, correctly deferred rather than stale; AD-6's "Supersedes" reconciliation with PRD §4.5/§9 is a clean example of spine-PRD consistency; all eight ADs are individually well-scoped and enforceable.
