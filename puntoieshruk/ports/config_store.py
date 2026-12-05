"""ConfigStore port (Architecture AD-2, AD-6).

Single writer for all on-disk configuration: settings.json (hotkey +
autostart flag), the tables/ directory of substitution-table JSON files,
and the autostart .desktop file.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from puntoieshruk.core.conversion import SubstitutionTable


class ConfigStore(ABC):

    @abstractmethod
    def load_substitution_table(self, pair: str) -> SubstitutionTable:
        raise NotImplementedError

    @abstractmethod
    def load_settings(self) -> dict:
        raise NotImplementedError

    @abstractmethod
    def save_settings(self, settings: dict) -> None:
        raise NotImplementedError
