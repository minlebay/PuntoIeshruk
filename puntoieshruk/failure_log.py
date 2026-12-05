"""Shared failure logger for the hotkey-trigger flow (Architecture AD-7).

Adapters never call this themselves — they only raise on failure
(Architecture AD-10). `app.py` is the sole caller, at the adapter/core call
boundaries inside `on_hotkey_triggered` and the backstop catch in
`make_guarded_trigger`.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 3

# Keyed by resolved log path (as a string) rather than configured once at
# import time — lets tests that monkeypatch XDG_STATE_HOME to different
# tmp_path values each get their own isolated logger/handler, while
# production (always the same real path) collapses to "configured exactly
# once", with no duplicate handlers on repeat calls either way.
_loggers: dict[str, logging.Logger] = {}


def _resolve_log_path() -> Path:
    state_home = os.environ.get("XDG_STATE_HOME")
    base = Path(state_home) if state_home else Path.home() / ".local" / "state"
    return base / "puntoieshruk" / "puntoieshruk.log"


def _get_logger(log_path: Path) -> logging.Logger:
    key = str(log_path)
    logger = _loggers.get(key)
    if logger is not None:
        return logger

    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"puntoieshruk.failures.{key}")
    logger.setLevel(logging.ERROR)
    logger.propagate = False
    handler = RotatingFileHandler(log_path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    _loggers[key] = logger
    return logger


def log_failure(component: str, error: Exception) -> None:
    """Write one JSON Lines entry — `{timestamp, adapter, error}`, per
    Architecture's Consistency Conventions. Never raises to the caller:
    the backstop in `make_guarded_trigger` now calls this too (no longer a
    bare `pass`), so a failure here (directory creation, handler
    construction, or even a broken `error.__str__`) must not escape —
    there is nothing better to do than drop it silently, consistent with
    this story's whole purpose."""
    try:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "adapter": component,
            "error": f"{type(error).__name__}: {error}",
        }
        _get_logger(_resolve_log_path()).error(json.dumps(entry))
    except Exception:
        pass
