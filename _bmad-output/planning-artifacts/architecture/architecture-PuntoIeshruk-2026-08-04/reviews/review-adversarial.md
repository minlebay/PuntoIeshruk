---
name: 'PuntoIeshruk'
type: architecture-review
review-kind: adversarial-two-implementer
target: ARCHITECTURE-SPINE.md
created: '2026-08-04'
---

# Adversarial Review — ARCHITECTURE-SPINE.md

## Method

For each finding below, two hypothetical implementers each read the spine, follow every AD to the letter,
and build something that is individually compliant — yet the two outputs clash: incompatible data shapes,
dual ownership of one file/entity, undefined mutation semantics, or a port contract loose enough that two
correct implementations don't interoperate. Severity reflects blast radius if both halves were built by
different people (or the same person, months apart, having forgotten their own prior choice — e.g. the
future Wayland-adapter author).

## Verdict

**Not ready to implement against as-is.** The spine correctly fixes the *shape of the system*
(hexagonal boundary, five ports, one config writer, silent-but-logged failures) but consistently stops one
level short of fixing the *shape of the data and calls crossing those boundaries*. Every AD is a structural
rule about "who may touch what"; none of them pin down "what exactly gets passed / stored / returned."
That's exactly the level where two compliant builders diverge. Eight concrete collision scenarios found,
two of them (F1, F2) sufficient on their own to make v1 unshippable without a rework once both halves meet.

---

## F1 — `SelectionReader`/`TextInjector` return/error contract is undefined (Critical)

**Binds hit:** AD-2 (fixed port set), AD-3 (PRIMARY-only), AD-7 (silent-but-logged failures)

**Scenario.** Developer A builds the v1 X11 adapter set. Reading `xclip -selection primary` on an empty
selection: A decides "no selection" is a normal, expected outcome (not a failure) and has
`X11SelectionReader.read()` return `""`. Developer B, months later, builds the Wayland adapter set (the
spine's own stated future target). B reads AD-7 — "adapter exceptions ... are caught at the adapter
boundary" — and decides the *idiomatic* way to signal "nothing to convert" from a port method is `None`,
reserving `""` for "selection was empty string content" (a real, if rare, case). Both are fully compliant:
neither raises past the adapter boundary (AD-7), neither touches CLIPBOARD (AD-3), neither adds a sixth
port (AD-2).

**Break.** `app.py`'s orchestrator was written once, against whichever adapter existed first. If it was
written against A's contract (`if not text: return` treats `None` and `""` identically — fine), then B's
adapter still works by accident. But if `app.py` was written against B's contract (`if text is None: return`
then passes `text` straight to `core.convert(text)`), A's `""` sails past the `is None` check and hits
`core.convert("")` — which the spine never says is required to be a safe no-op input either (AD-1 says core
"depends on plain data types," not which ones, not their valid domain). Nothing in the spine tells either
adapter author, or the `app.py` author, which of these was ever "the contract." The Wayland swap the spine
is explicitly designed to protect (AD-1, AD-2, Deferred §1) is the exact scenario where this bites, since by
construction no one will re-read A's adapter source when B's ships — the port interface was supposed to be
the source of truth and currently isn't one.

**Fix direction.** Add an AD that pins port methods to concrete, typed signatures (e.g. `SelectionReader.
read() -> str`, empty string is the *only* representation of "nothing selected or read failed," never
`None`, never an exception past the boundary) and states this contract lives in `ports/` as executable
code (ABC/Protocol with docstrings), not left to prose interpretation per adapter.

---

## F2 — Substitution Table schema has two uncoordinated owners (Critical)

**Binds hit:** AD-6 (ConfigStore owns the on-disk shape), AD-1 (core depends on "plain data types"),
Deferred §3 ("Exact Substitution Table JSON schema fields — implementation detail; code owns it once
written")

**Scenario.** Developer A implements `ConfigStore`, whose job per AD-6 is literally to own
`tables/<pair>.json`. Since nothing in the spine specifies the schema, A — thinking purely about disk
layout for a keyboard-position substitution table — picks the natural flat shape:
```json
{"a": "ф", "b": "и", "c": "с", ...}
```
Developer B implements `core/`'s Substitution Table application logic (AD-1, AD-8) at the same time,
working from the PRD's FR-2/FR-3 script-detection requirement. B needs per-entry direction metadata to
avoid re-deriving Cyrillic-vs-Latin per character at conversion time, so B designs the shape they need:
```json
{"pairs": [{"cyr": "ф", "lat": "a", "bidirectional": true}], "pair_id": "ru-en"}
```
Both are "compliant": AD-6 only constrains *who writes the file and how many files*, not its internal
shape; AD-1 only constrains that core avoids OS/Qt imports, not the data model it consumes; the Deferred
section explicitly punts schema definition to "code," without saying whose code. **Two owners, one file,
two incompatible schemas** — the exact failure mode the task brief calls out by name. Whichever one is
"wrong" only becomes visible at integration, and because `ConfigStore` is specified as "a passive read/write
store" (AD-5) with no validation role, nothing catches the mismatch — it will fail silently per AD-7's own
logging rule, meaning the resulting bug (Substitution Table doesn't apply, or applies wrong) is *specified
to produce zero user-visible error*, by design, for a data-shape bug the spine itself made likely.

**Fix direction.** Add an AD assigning schema ownership to exactly one side (idiomatically: `core/` defines
the Substitution Table as a plain data class/TypedDict; `ConfigStore` is required to marshal/unmarshal
*that exact shape*, not invent its own) and put the schema itself (even a stub) in the spine or a companion
doc, not in "Deferred."

---

## F3 — `HotkeyListener.rebind(new_combo)` payload type is unspecified (High)

**Binds hit:** AD-5 (direct call: `ConfigStore.save(...)` then `HotkeyListener.rebind(new_combo)`)

**Scenario.** The Settings UI developer captures the new hotkey using Qt's native `QKeySequenceEdit`
widget and, following AD-5 literally ("Settings 'Apply' ... calls `HotkeyListener.rebind(new_combo)`
directly on the live instance"), passes the `QKeySequence` object straight through — it's the value they
have in hand, and AD-1's Qt-exclusion only binds `core/`, not `ui/` → adapter calls. The X11 adapter
developer, building `HotkeyListener` against `pynput` (per Stack table), designed `rebind()` to accept the
combo in the form pynput needs: a frozenset of `pynput.keyboard.Key`/`KeyCode`, or a normalized string like
`"<ctrl>+<alt>+z"`. Both developers followed AD-5's rule text — the call site and call order are correct —
but the payload crossing the port is a `QKeySequence` on one side and a pynput-shaped value on the other.
The two modules don't interoperate: either a runtime `TypeError`/silent misparse in the adapter (caught and
logged per AD-7, so — per AD-6/AD-7's own combination — the hotkey rebind then *silently no-ops*, which for
a global-hotkey tool means the user's Apply click appears to succeed but the old hotkey (or no hotkey)
keeps firing).

**Fix direction.** Pin the wire format for hotkey combos at the port boundary (e.g. a plain string in a
documented normalized form, converted from `QKeySequence` on the UI side before crossing into
`ports/hotkey_listener.py`), stated as part of the port's typed signature, same fix family as F1.

---

## F4 — No-op stub adapters have no defined home (High)

**Binds hit:** AD-4 (wires no-op stubs for `HotkeyListener`/`SelectionReader`/`TextInjector` on Wayland),
AD-2 (fixed port set, adapters live under `adapters/<tech>/`), Structural Seed (only `adapters/x11/` exists)

**Scenario.** Developer A, implementing AD-4's Wayland-gating branch first (before any real Wayland adapter
exists), reasons "a no-op implementation of a port is still an *implementation of a port*, and per the
Structural Seed convention every implementation lives under `adapters/<tech>/`" — and creates
`adapters/noop/{NoOpSelectionReader,NoOpTextInjector,NoOpHotkeyListener}.py`. Developer B, working on
`app.py`'s wiring function independently (or later, having forgotten A's choice), reasons instead from
AD-4's literal wording — "`app.py` ... wires no-op stub implementations" — and defines three trivial inline
classes directly inside `app.py`, since nothing says they need their own package and `app.py` is explicitly
the thing doing the wiring. Both are letter-compliant with AD-4. The collision: the Structural Seed and
Deferred section both frame "v1 ships **one** adapter set (X11)" and "the Wayland adapter set" as the
*only* two adapter sets that will ever exist / be added — a reader extending the codebase later (the actual
future Wayland author the spine is written for) now finds an ambiguous precedent: is `adapters/noop/` a
third "adapter set" they must keep in sync with, or dead code to delete once real Wayland adapters land? If
A's convention shipped, B's later refactor moving stubs into `app.py` "to match the AD-4 text" silently
deletes a directory something else may have started depending on (e.g. tests importing
`adapters.noop.NoOpTextInjector` directly).

**Fix direction.** Tighten AD-4 to state exactly where stub implementations live (e.g. "NoOp implementations
of each port live in `ports/` next to the interface they stub, not under `adapters/`, since they are not
OS/tech-specific and must never be mistaken for a second adapter set").

---

## F5 — Substitution Table mutation/reload path is entirely undefined (High)

**Binds hit:** AD-5 (config propagation is direct, not polled), AD-6 (ConfigStore owns `tables/`),
FR-7 (Substitution Table Configuration)

**Scenario.** AD-5 only defines a propagation path for *hotkey* changes: Settings "Apply" → `ConfigStore.
save()` → `HotkeyListener.rebind()`. It says nothing about what happens when a Substitution Table changes —
and FR-7 (bound by this spine) is explicitly about Substitution Table configuration. Developer A, building
`app.py`'s orchestrator, assumes tables are loaded once at startup into an in-memory structure handed to
`core/` (matches "orchestrator... Qt event loop start" framing in the Structural Seed) — cheap, and
consistent with AD-5's anti-polling stance generalized to "nothing watches files." Developer B, building the
same orchestrator a different way, assumes — also consistent with AD-5's anti-polling stance, read as
"config is source-of-truth, always read fresh, just don't *watch* it" — that `core/` (or the adapter
invoking it) re-reads the relevant `tables/<pair>.json` via `ConfigStore` on **every** conversion event
(FR-1's "Selection-Based Layout Conversion" fires per-hotkey-press, so this is cheap enough to be
plausible). Both are defensible readings of "not polled." The observable difference: if a user (or a future
Settings UI panel that edits tables, which FR-7 leaves open and the Structural Seed doesn't rule out) edits
a table file while the app is running, A's build requires an app restart to see the change and B's doesn't
— same spine, two different, silently-diverging runtime behaviors, with no AD to say which is "correct" and
no test that would catch it (the Deferred section explicitly leaves testing-framework choice, but even with
one, there's no *behavior spec* here to test against).

**Fix direction.** Extend AD-5 (or add a sibling AD) to explicitly state Substitution Table load/reload
cadence — e.g. "Tables are loaded once at startup by `app.py` via `ConfigStore`; manual edits to
`tables/*.json` require an app restart, consistent with there being no file watcher," or the opposite,
explicitly, not left implicit.

---

## F6 — Autostart `.desktop` file: AD-6's "single writer" rule doesn't actually cover it (Medium-High)

**Binds hit:** AD-6 ("`ConfigStore` is the only writer of either [settings.json or tables/]; nothing else
opens these files for writing"), Runtime Layout table (autostart entry at
`$XDG_CONFIG_HOME/autostart/puntoieshruk.desktop`, FR-13)

**Scenario.** AD-6's rule text enumerates exactly two owned shapes: `settings.json` (hotkey + autostart
*flag*) and the `tables/` directory. The autostart **file itself** — a `.desktop` entry that must be
created/deleted based on that flag — is a third on-disk artifact the Runtime Layout table acknowledges but
AD-6 never assigns. Developer A (Settings UI) reasons: "the autostart flag lives in ConfigStore's
settings.json per AD-6, so toggling autostart is a config write — `ConfigStore.save()` should also
materialize/remove the `.desktop` symlink as a side effect of persisting that flag, otherwise ConfigStore's
'settings' would be out of sync with the OS-level effect they describe." Developer B (packaging-focused,
reading AD-6's rule text literally — "settings.json (hotkey + autostart *flag*)," i.e. only the boolean, not
the file) instead wires the Settings UI's autostart checkbox to directly write/`os.remove()` the `.desktop`
file from `ui/`'s event handler, treating it as a packaging-layer concern parallel to the `.deb`'s
`/usr/share/applications/` entry, outside ConfigStore's declared two shapes. Result: **two components each
believe they are the sole writer of `puntoieshruk.desktop`** — exactly the failure AD-6 exists to prevent —
yet neither violates AD-6's actual rule text, because that text never mentions the file.

**Fix direction.** Either fold the autostart `.desktop` file explicitly into AD-6's owned-shapes list (a
third bullet: "ConfigStore also owns creating/removing the autostart `.desktop` file as a side effect of
the autostart flag"), or explicitly carve it out to `ui/`/packaging and say so — either is fine, but AD-6
must say which.

---

## F7 — AD-8's "branches only on Unicode script" underspecifies mixed/neutral input (Medium)

**Binds hit:** AD-8 (direction detection stays purely script-based), FR-2/FR-3

**Scenario.** AD-8 forbids dictionary lookups and Latin-fragment whitelisting, but never states the
decision procedure for characters that carry no script signal (digits, punctuation, whitespace) or for
strings with a genuine mix of Cyrillic and Latin letters. Developer A (writing `core/` v1) implements
"first alphabetic character decides direction, neutral characters pass through unchanged." Developer B
(rewriting `core/`, e.g. for a performance pass — nothing in the spine prevents a second person from later
reimplementing `core/` from the AD text, since AD-1 is exactly what makes it "easy" to swap/rewrite in
isolation) implements "majority-vote across alphabetic characters decides direction." Both branch **only**
on Unicode script, per AD-8's letter — neither adds dictionaries or whitelisting. For an input like
`test123` (no Cyrillic at all — direction should be unambiguous, both agree) versus `тест123test` (mixed),
A and B produce different conversions for the *same selected text*, meaning FR-2/FR-3's user-visible
behavior is not actually pinned by this spine — it's an accident of whichever heuristic got implemented
first, and a second, equally-compliant implementer has no way to know they diverged.

**Fix direction.** Either pin the exact decision procedure in AD-8 itself (majority vote / first-char /
last-non-neutral-char, and how neutral runs are handled), or explicitly defer it with a note that this is
intentionally implementation-defined and out of scope for compatibility (current spine does neither — it
reads as pinned but isn't).

---

## F8 — AD-2's extension escape hatch ("a new port or an extension... never...") is a false binary with no decision rule (Medium)

**Binds hit:** AD-2 (fixed port set)

**Scenario.** AD-2 prevents *ad hoc* adapter calls from `app.py`/`ui/`, which is good, but for legitimate
new OS-facing capability it offers two paths — "a new port, or an extension to one of these five" — with no
criterion for choosing between them. Take the concrete future case the spine itself flags in Deferred: a
Wayland `SessionDetector`-adjacent need to request portal permission (screen-copy / remote-desktop portal
access is a known real Wayland requirement for selection/injection equivalents). Developer A (extending
`SessionDetector` first, during the Wayland-adapter build) adds a `request_permission()` method to the
existing `SessionDetector` interface, reasoning it's session-related. Developer B, working the
`SelectionReader`/`TextInjector` side of the same Wayland adapter set independently, needs the same portal
handle and — reasoning permission-granting isn't really "detecting a session," it's its own concern — adds
a sixth port, `PermissionGate`. Both cite AD-2's own text as justification ("a new port **or** an extension
... never a direct adapter call" — both avoided the forbidden thing). The result is two different, live
solutions to the same capability gap landing in the same adapter set, directly undermining AD-2's stated
purpose ("exactly five ports... make the Wayland swap partial instead of clean").

**Fix direction.** Tighten AD-2 to give a decision rule (e.g. "extend an existing port only if the new
capability is a refinement of that port's existing verb; anything else requires a new AD explicitly amending
this one's port count — no implementer may add a port unilaterally") rather than leaving both options open
with no arbiter.

---

## F9 — Log line shape is described, not specified (Low)

**Binds hit:** Consistency Conventions table ("Log entries: one line per event, `{timestamp, adapter,
error}` shape")

**Scenario.** The `{timestamp, adapter, error}` notation reads like a JSON object but is never stated to
*be* JSON (unlike config, which AD-6/Consistency Conventions explicitly pins to JSON). "Single shared
logger" mitigates most of the risk since only one module actually writes it — but the spine gives no
grounds to reject a plain-text implementation (`2026-08-04T10:00:00Z X11SelectionReader: timeout`) as
non-compliant, since it is in fact "one line per event" containing a timestamp, an adapter name, and an
error. Low severity today (nothing reads the log per FR/AD), but the moment anything is added that parses
it (e.g. a future "recent errors" debug panel, explicitly not ruled out anywhere), whichever format wasn't
chosen breaks that consumer with no spine text to point to as having been violated.

**Fix direction.** State the log format is JSON Lines explicitly, matching the rest of the spine's
"everything on disk is JSON" stance (already implied, just not said).

---

## Root cause across F1, F2, F3, F7, F9

The spine consistently specifies **who owns a boundary** (which module, which AD) but not **what crosses
it** (types, schemas, sentinel values, decision procedures). That's a good instinct for an initiative-level
architecture doc, but for a hexagonal design whose entire stated purpose is "two independent adapter sets
must be swappable without touching core/UI" (AD-1's own justification), the port *contracts* are the load-
bearing artifact — and this spine treats them as names only (`ports/selection_reader.py` — file exists,
signature doesn't). Recommend one added AD requiring every port to be defined as a typed interface
(ABC/Protocol) with a stated error/sentinel contract per method, checked in alongside `ports/` itself, and
treat that as the actual point of "fixed port set" (AD-2) rather than the five names alone.
