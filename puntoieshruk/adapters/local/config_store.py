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


class LocalConfigStore(ConfigStore):
    def __init__(self, tables_dir: Path) -> None:
        self._tables_dir = tables_dir

    def load_substitution_table(self, pair: str) -> SubstitutionTable:
        path = self._tables_dir / f"{pair}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        return SubstitutionTable(
            name=data["name"],
            latin_to_cyrillic=data["latin_to_cyrillic"],
            cyrillic_to_latin=data["cyrillic_to_latin"],
        )
