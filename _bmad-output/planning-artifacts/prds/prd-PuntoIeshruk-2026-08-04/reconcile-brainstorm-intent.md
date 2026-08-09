---
title: Reconciliation — brainstorm-intent.md vs. PRD + addendum
subject: prd-PuntoIeshruk-2026-08-04
created: 2026-08-04
---

# Reconciliation: Intent Doc vs. PRD/Addendum

**Inputs compared:**
1. `_bmad-output/brainstorming/brainstorm-layout-transliterator-tray-2026-08-04/brainstorm-intent.md` (source, earlier)
2. `_bmad-output/planning-artifacts/prds/prd-PuntoIeshruk-2026-08-04/prd.md` (downstream)
3. `_bmad-output/planning-artifacts/prds/prd-PuntoIeshruk-2026-08-04/addendum.md` (downstream)

## Method

Every MUST, WON'T, Key Decision, and the Biggest Risk item from the intent doc was traced to its corresponding PRD/addendum location. Items that were *knowingly revised* between the two documents (Wayland MUST→SHOULD; addition of a minimal Settings GUI) were treated as expected, deliberate changes and are **not** listed as gaps below — they're explicitly called out and reasoned about in PRD §4.2 and §4.5 respectively, which is exactly what a non-gap revision should look like.

## Traceability Summary (no gap — for context)

| Intent item | PRD/addendum location | Status |
|---|---|---|
| Hotkey-triggered conversion of selection | FR-1 | Preserved |
| Terminal support | FR-1 consequence; addendum "Reading the selection (X11)" | Preserved, rationale even strengthened |
| X11 + Wayland MUST | PRD §4.2: Wayland downgraded to SHOULD | Deliberate, reasoned revision — not a gap |
| Script-based (non-linguistic) direction detection | FR-2; addendum "Rejected Alternatives" | Preserved |
| Mixed-script per-segment conversion + accepted mangling trade-off | FR-3, §5 Non-Goals | Preserved |
| Config-driven substitution tables | FR-7 | Preserved |
| .deb packaging | FR-9 | Preserved |
| Tray icon presence | FR-8 | Preserved |
| WON'T: last-word-fix hotkey (deferred) | §5 Non-Goals | Preserved verbatim in spirit |
| WON'T: continuous keystroke tracking (rejected, privacy) | §5 Non-Goals; addendum "Rejected Alternatives" | Preserved, and addendum adds forward guidance for future last-word feature |
| WON'T: additional language pairs | §5 Non-Goals | Preserved |
| WON'T: failure/error notifications | §5 Non-Goals; FR-6 consequence | Preserved |
| WON'T: in-app hotkey conflict resolution | §5 Non-Goals; addendum conflict-check was a one-time manual pre-check, not an in-app feature | Preserved |
| Key Decision: speed/reliability > UX polish | PRD Vision ("fast, reliably... without side effects"); SM-C1 counter-metric | Preserved |
| Key Decision: mixed-script mangling accepted | FR-3 "Out of Scope"; §5 Non-Goals | Preserved |
| Key Decision: no failure feedback, consistent with UX-not-priority | FR-6 consequence | Preserved |
| Biggest Risk: Wayland selection-read + synthetic-paste | PRD §4.2 (scope changed instead of solved); addendum "Wayland readiness" section keeps the technical risk analysis alive for later | Consistent with the deliberate MUST→SHOULD revision |
| New in PRD: minimal Settings GUI (FR-10, FR-11) | — | Deliberate addition, explicitly scoped as minimal, not flagged as a gap per task instructions |

## Gaps Found

### Gap 1 — "Only the live-typing scenario matters" scoping note is dropped without a trace

The intent doc's Problem/Job section states explicitly: *"Only the live-typing scenario matters — not converting pasted/copied text from elsewhere."* This is a deliberate scope boundary: the tool exists to fix the user's own live-typed layout mistakes, not to serve as a general-purpose text transliterator for arbitrary pasted/foreign content.

This framing does not appear anywhere in the PRD — not in §1 Vision, §2.1 JTBD, §2.2 Non-Users, or §5 Non-Goals. The PRD's mechanism (read whatever is in PRIMARY selection, FR-1) is source-agnostic and will convert pasted text exactly the same as live-typed text, which is fine mechanically — but the *conceptual* boundary from the intent doc ("we don't need to care about/optimize for the pasted-content case") isn't restated or acknowledged as out of frame. A reader of the PRD alone would not know this distinction was ever considered, and nothing in §2.2 Non-Users lists "users wanting to convert pasted/foreign text" as excluded, even though the intent doc treats this as a real, named exclusion parallel to the other Non-Users items.

This isn't a functional contradiction (nothing in the PRD does the opposite), but it is a genuine silent drop of a scoping rationale the intent doc treated as worth stating explicitly.

### Gap 2 (minor) — Terminal support's "possibly more important than desktop apps" emphasis is softened, not clearly carried forward

The intent doc lists terminal support as a MUST with an explicit qualitative ranking: *"treated as critical, possibly more important than desktop apps."* This is a stronger claim than "equal priority" — it flags terminal support as potentially the single most important surface for the tool to get right.

The PRD does preserve terminal support as a MUST-equivalent (FR-1 applies uniformly to terminals and GUI apps) and even strengthens the *why* (addendum: PRIMARY-selection reading was chosen specifically because it's "the reason terminal support (a stated priority) is achievable at all in v1"), and UJ-1 — the PRD's *only* documented user journey — is itself a terminal scenario, which does keep terminal support visibly central.

However, in §7 Success Metrics, terminal parity is demoted to **SM-2, Secondary**, while the **Primary** metric (SM-1) is framed as general "day-to-day X11 use." The intent doc's framing suggests terminal support arguably deserves *primary*, not secondary, billing given its "possibly more important than desktop apps" language. This is a soft, arguably cosmetic gap — the underlying requirement is intact and even well-reasoned in the addendum — but the explicit priority ranking from the intent doc isn't clearly reflected in how the PRD weights its own success metrics, and nothing calls out that this was a deliberate re-ranking.

## Non-Gaps Worth Noting (checked and found fine)

- **Wayland MUST→SHOULD**: explicitly reasoned in PRD §4.2 and given full technical justification in the addendum's "Wayland readiness (future, post-v1)" section. This matches the task's example of an expected, non-gap revision.
- **Settings GUI addition (FR-10/FR-11)**: explicitly scoped as "deliberately minimal," framed as *not* growing into a general preferences panel, and reconciled against the intent doc's "UX polish is not a priority" stance by keeping it to hotkey-only configuration. Not a gap.
- **"UX polish not a priority" tone**: not restated as a literal principle in the PRD, but its spirit survives via the Vision section's "fast, reliably... without side effects" framing and the SM-C1 counter-metric ("do not chase breadth... at the expense of... speed and reliability"). No drop.
- **Emotional job (losing a full sentence, not just annoyance)**: carried forward near-verbatim into PRD §1 Vision and §2.1 JTBD Emotional job.
- **Rejected alternatives (continuous keystroke tracking, dictionary-based detection, Latin-fragment whitelisting)**: all three are preserved in §5 Non-Goals and given deeper rationale in the addendum's "Rejected Alternatives" section — the addendum even adds forward guidance for the deferred last-word-fix feature that the intent doc didn't have, which is a genuine (positive) addition rather than a gap.
