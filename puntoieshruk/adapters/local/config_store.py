"""Local filesystem adapter for ConfigStore.

Not session-dependent (X11 vs Wayland) — reading local JSON files behaves
identically regardless of session type, so this lives outside
`adapters/x11/` (see Story 1.1's "ConfigStore File Placement" Dev Note).
"""

from __future__ import annotations

import json
from pathlib import Path

from puntoieshruk.core.conversion import SubstitutionTable
from puntoieshruk.ports.config_store import ConfigStore

_SETTINGS_FILENAME = "settings.json"


class LocalConfigStore(ConfigStore):
    def __init__(self, tables_dir: Path, config_dir: Path) -> None:
        self._tables_dir = tables_dir
        self._config_dir = config_dir

    def load_substitution_table(self, pair: str) -> SubstitutionTable:
        path = self._tables_dir / f"{pair}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        return SubstitutionTable(
            name=data["name"],
            latin_to_cyrillic=data["latin_to_cyrillic"],
            cyrillic_to_latin=data["cyrillic_to_latin"],
        )

    def load_settings(self) -> dict:
        path = self._config_dir / _SETTINGS_FILENAME
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def save_settings(self, settings: dict) -> None:
        self._config_dir.mkdir(parents=True, exist_ok=True)
        path = self._config_dir / _SETTINGS_FILENAME
        path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
