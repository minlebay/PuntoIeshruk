# Addendum: PuntoIeshruk

Technical-how, rejected-alternative rationale, and research depth that informs downstream architecture but doesn't belong in the PRD itself.

## Default Hotkey Selection (FR-11)

Checked the user's live `~/.config/kglobalshortcutsrc` on 2026-08-04 for collisions before proposing candidates. Notably occupied: `Meta+Alt+K/S/P`, the full `Meta+1..0` task-switcher block, `Meta+Q/W/E/D/L/S/T/V`, `Ctrl+Alt+T` (Konsole launch), `Alt+Space`/`Alt+F2` (KRunner), `Meta+Ctrl+X` (Plasma clipboard actions), plus standard WM shortcuts (`Alt+Tab`, `Alt+F3/F4`, etc.).

Three conflict-free candidates were proposed:
- **Pause/Break** (bare key) — zero collisions, matches classic Punto Switcher convention; risk: many laptops lack a physical Pause key.
- **Scroll Lock** (bare key) — zero collisions, same convention used by the real-world Linux clone `punto-fix`; same laptop-key-availability risk.
- **Meta+Alt+C** — zero collisions, three-key combo works on any keyboard.

**Decision: `Meta+Alt+C`**, chosen for universal keyboard availability over the nostalgia value of Pause/Scroll Lock. Ships as the FR-11 default; user can still change it via Settings.

## Mechanism Decisions (for Architecture)

- **Reading the selection (X11):** Read via the PRIMARY X11 selection (the standard `xclip -selection primary` / `xsel -p` mechanism) — not an accessibility API. Chosen specifically because it works uniformly across GUI apps and terminal emulators alike, without per-application integration, which is the reason terminal support (a stated priority) is achievable at all in v1.
- **Writing text back (X11):** Candidate: XTest-based injection (`xdotool key`/`xdotool type`) — mature, reliable on X11, the default assumption for v1's implementation.
- **CLIPBOARD non-interference (FR-4):** Rules out any injection approach that stages the converted text via CLIPBOARD-and-paste. Must use direct key/text injection instead.
- **Wayland readiness (future, post-v1):** No single reliable text-injection method exists on Wayland today:
  - `wtype` (virtual-keyboard-unstable-v1 protocol) works on wlroots/Sway but is **not implemented by GNOME** — irrelevant for KDE either way, needs a KDE-specific check.
  - `ydotool` (kernel `/dev/uinput`) is the most cross-compositor-reliable option but requires a root-ish daemon (`ydotoold`) and has permission/environment friction.
  - `xdotool` under Wayland only reaches XWayland windows — native Wayland apps silently ignore it (a dangerous silent-failure mode to avoid).
  - KDE Plasma's `xdg-desktop-portal-kde` implements the **GlobalShortcuts** portal for hotkey *registration* under Wayland — but this only solves hotkey binding; no portal covers text injection.
  - When Wayland support is revisited, `ydotool`/uinput is the strongest starting candidate for injection; selection-reading under Wayland still has no PRIMARY-equivalent and needs its own research pass at that time.

## Rejected Alternatives

- **Continuous keystroke tracking / "remember last typed word" (à la classic Punto Switcher's Pause-key fix):** Rejected outright and not deferred — the rejection is independent of technical feasibility; the user is specifically uncomfortable with an app continuously observing keystrokes. The deferred (not rejected) "fix last word without selection" feature, if built later, will need a different, non-continuous mechanism to respect this constraint (e.g. only capturing a short buffer on-demand rather than always-on logging) — worth flagging to whoever designs that feature.
- **Linguistic/dictionary-based direction detection ("is this a real word in language X"):** Rejected in favor of pure script-based (Cyrillic vs Latin charset) detection. Rationale: speed and reliability were prioritized explicitly over precision; dictionary lookups add latency, false-negative risk for names/slang/abbreviations, and implementation complexity disproportionate to a hobby-scope tool.
- **Whitelisting Latin fragments during mixed-script conversion (to protect file paths/commands/code from mangling):** Considered and explicitly rejected — accepted as a known trade-off rather than solved, again favoring mechanism simplicity over precision.

## Competitive / Technical Landscape (Research Digest)

Full research run logged in `.memlog.md`; key points retained here for architecture context:

| Tool | Notes | Wayland |
|---|---|---|
| xneur / gXNeur | The original Linux Punto clone. Dead since ~2016. | X11-only |
| lay-public | Only actively-maintained Wayland-aware entrant. Last-N-keystrokes buffer model, not true arbitrary-selection conversion. KDE support via `qdbus6`, explicitly "younger"/less-tested than its GNOME path. | GNOME-first; KDE via DBus workaround |
| kbdf | Hotkey + selection-based (closest UX match to PuntoIeshruk), uses `pyautogui`/`pyperclip`/`xclip`. | Explicitly does not work on Wayland; fails in most terminals |
| punto-fix | `xbindkeys` + `xclip` (PRIMARY read) + `xdotool` (retype) + `setxkbmap`. | X11-only |
| xswitcher | Reads `/dev/input/` directly. | X11-oriented, no strong Wayland story |

**Identified whitespace:** no existing tool combines solid KDE/Plasma integration with reliable Wayland support *and* true arbitrary-selection conversion — the basis for `prd.md` §1 Vision's differentiation claim. Useful reference if distribution scope ever expands beyond the current self-built-`.deb`-only plan.

Sources: gXNeur Ubuntu manpage/HandWiki, Linux Mint community reviews, `alexantoshuk/kbdf`, `consulfedor/punto-fix`, `radislabus-star/lay-public` (GitHub), XDG Desktop Portal GlobalShortcuts docs, `invent.kde.org/plasma/xdg-desktop-portal-kde`, `areweglobalshortcutsyet.github.io`, `ReimuNotMoe/ydotool`, wtype background write-ups, OpenWhispr issue #240 (Wayland auto-paste), Chrome Web Store / AMO extension listings.
