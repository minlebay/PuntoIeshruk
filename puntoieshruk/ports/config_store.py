"""ConfigStore port (Architecture AD-2, AD-6)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from puntoieshruk.core.conversion import SubstitutionTable


class ConfigStore(ABC):
    """Loads local on-disk configuration.

    This story only needs Substitution Table loading. `load_settings`/
    `save_settings` (hotkey + autostart, per Architecture AD-6) are added
    in Story 2.5/2.6 — do not add them here ahead of need.
    """

    @abstractmethod
    def load_substitution_table(self, pair: str) -> SubstitutionTable:
        raise NotImplementedError
