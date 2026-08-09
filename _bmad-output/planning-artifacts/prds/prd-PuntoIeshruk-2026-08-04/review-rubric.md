# PRD Quality Review — PuntoIeshruk

## Overall verdict
This is a tight, honest, well-earned PRD for its stated scope: a single-user hobby tool with one core capability, explicit trade-offs, and a Non-Goals section that does real work instead of decorating the document. The main risks are small omissions rather than structural problems — a couple of "obviously needed for daily use" behaviors (autostart, an exit path) aren't stated anywhere, and the speed claims that recur throughout (Vision, UJ-1, SM-1) never resolve into a testable bound. Nothing here rises above medium severity; the PRD is fit to build from.

## Decision-readiness — strong
Decisions are stated as decisions, not softened into "considerations." FR-4's Clipboard Non-Interference is an unambiguous constraint ("must never read from or write to CLIPBOARD"), and the addendum shows the trade-off it forces — ruling out copy-then-paste injection entirely. §4.1 FR-3's Out of Scope note is a genuine trade-off, named plainly: "mangling in this case is an accepted trade-off... chosen for mechanism simplicity and speed over precision," not smoothed into a non-decision. The Open Questions in §8 are real — the text-injection backend choice is explicitly deferred to architecture with candidates named in `addendum.md`, not a rhetorical question answered in the next sentence.

### Findings
- **low** No `[NOTE FOR PM]` callouts anywhere in the PRD (§5 Non-Goals, bullet 2) — `addendum.md`'s Rejected Alternatives section flags a real forward-looking tension ("the deferred... 'fix last word' feature... will need a different, non-continuous mechanism to respect this constraint... worth flagging to whoever designs that feature") but this tension isn't carried into the PRD itself; §5's corresponding bullet just says "deferred to a possible future version, not ruled out" with no pointer to the constraint. *Fix:* add a `[NOTE FOR PM]` to that Non-Goals bullet referencing the addendum's constraint so a future designer doesn't rediscover it from scratch.

## Substance over theater — strong
No persona theater: §2 has exactly one user (the author) and one UJ with a named protagonist ("Minlebay"), explicitly framed as lighter-weight ("*Lighter scope dial (hobby/solo, single-user)*"). No innovation theater: the Vision (§1) names specific competing tools (Punto Switcher, xneur, kbdf, punto-fix, lay-public) and grounds the differentiation claim in the addendum's research digest rather than asserting novelty. No NFR boilerplate — there's no generic "must be scalable/secure/reliable" section; the one feature-specific NFR (§4.2, Wayland scope) is concrete and bounded. The Vision statement is specific to this exact annoyance (non-touch-typist, discovers the error mid-sentence) and could not swap into another PRD unchanged.

## Strategic coherence — strong
The thesis is explicit and consistent: do exactly one thing (selection conversion), fast and side-effect-free, better than the fragmented Linux alternatives. Feature prioritization follows from it — FR-1 through FR-4 (core conversion + clipboard safety) are the spine; FR-5/FR-6 (Wayland no-op) exist only to keep the tool safe outside its target environment, not to chase Wayland support. SM-1 ("daily personal use... with no perceptible lag") measures the thesis directly rather than a proxy like DAU/MAU, which would be meaningless for a single-user tool anyway. SM-C1 is a genuine counter-metric ("do not chase breadth... at the expense of the core action's speed and reliability"), not a restatement of SM-1.

## Done-ness clarity — adequate
Most FRs carry testable consequences: FR-4's "CLIPBOARD contents are bit-for-bit identical before and after any conversion operation" is exactly the kind of bound this dimension wants, and FR-6 turns "graceful" into concrete checks (no crash, no error dialog, no notification) rather than leaving it as an adjective. Two gaps keep this from "strong."

### Findings
- **medium** Autostart-on-login is never specified. SM-1's success condition is "daily personal use... in ordinary day-to-day X11 use," and UJ-1 assumes the tool is already running when the mistyped command happens — but no FR (§4.4 FR-8 Tray Presence, FR-9 Debian Packaging) or Non-Goal states whether the app launches automatically at login/session start or must be manually started each session. FR-9's consequence only covers what installation does, not what happens on subsequent boots. *Fix:* add a consequence to FR-8 (or a new Non-Goal if autostart is deliberately deferred) stating the startup behavior.
- **low** Speed is asserted repeatedly but never bounded. §1 Vision promises "fast, reliably"; UJ-1 says "instantly, with no visible lag"; SM-1 says "no perceptible lag" — but no FR consequence anywhere (FR-1 through FR-4) states a testable latency threshold. Given the single-user scope this may be intentionally left to the user's own subjective judgment, but as written an engineer has no bound to build or test against. *Fix:* either add an explicit bound (e.g., "conversion completes within Nms of hotkey press for typical selection lengths") or note explicitly that the perceptual bar is self-judged by the single user, not measured.
- **low** No exit/quit path for the tray app is specified. FR-10 says the context menu contains "at least a Settings item and a non-interactive item displaying the version" — "at least" implies other items exist but never names them, so whether/how the user quits the app is left unstated. Trivially inferable for anyone who's used a tray app, but technically unaddressed.

## Scope honesty — strong
§5 Non-Goals is doing real work, not listing the obvious: each bullet states not just what's excluded but why ("rejected outright for privacy reasons, not deferred" vs. "deferred to a possible future version, not ruled out" — a distinction the PRD is careful to keep visible). The Assumptions Index (§9) round-trips cleanly with all five inline `[ASSUMPTION]` tags (checked: FR-1, FR-5, FR-7, FR-11 ×2 combined into one index entry, OQ-2 — all present both inline and indexed, no orphans either direction). Open-items density (2 Open Questions, 5 assumption points) is appropriately low for a green-light hobby PRD — not padded, not silent.

## Downstream usability — adequate
This PRD feeds the architecture phase (§8 OQ-1 explicitly defers the injection-backend decision there), so some traceability matters. Glossary (§3) is present and terms are used consistently in the main — "Segment," "Substitution Table," "Session Type" all track cleanly into their FRs. FR IDs are contiguous and unique (FR-1 through FR-11, no gaps or dupes); the single UJ has a named protagonist, no floating UJs.

### Findings
- **low** Glossary case drift on "PRIMARY Selection." §3 defines the term capitalized as "PRIMARY Selection," but FR-1's statement and consequences use lowercase "PRIMARY selection" throughout (§4.1). Cosmetic, but worth a pass before this feeds architecture.

## Shape fit — strong
Correctly shaped as a capability spec for a single-operator tool: one UJ (present but appropriately light, explicitly dialed down in §2.3), no stakeholder/ROI/compliance apparatus, SM-1 is a self-judged operational bar rather than a funnel metric. Not over-formalized (no persona inflation, no multi-UJ theater) and not under-formalized (Vision, Non-Goals, Assumptions Index, and testable FR consequences are all present and doing work). This is the right rigor level for the stated stakes.

## Mechanical notes
- Glossary drift: "PRIMARY Selection" (§3) vs. "PRIMARY selection" (§4.1 FR-1) — case only, meaning unaffected.
- ID continuity: FR-1–FR-11 contiguous, no gaps/duplicates. UJ-1, SM-1/SM-C1 all single and unambiguous. All cross-references checked (e.g., "FR-4," "§5 Non-Goals," "§9") resolve to real sections.
- Assumptions Index roundtrip: all 5 inline `[ASSUMPTION]` tags (FR-1, FR-5, FR-7, FR-11 ×2, OQ-2) appear in §9; no index entries lack an inline source.
- UJ protagonist naming: UJ-1 names "Minlebay" and carries scene context inline — meets the bar.
- Required sections for stated stakes (hobby/solo, single-user): Vision, Target User, Glossary, Features/FRs, Non-Goals, MVP Scope, Success Metrics, Open Questions, Assumptions Index all present. No enterprise-scale sections (stakeholders, ROI, compliance) attempted or missing — correctly out of scope for this PRD's shape.
