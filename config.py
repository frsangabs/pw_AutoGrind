"""
config.py - Gerenciamento de configuração persistente via JSON.
Responsável por carregar e salvar todas as configurações do bot.
"""

import json
import os
from typing import Any

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

# Valores padrão de configuração
DEFAULT_CONFIG: dict[str, Any] = {
    "monsters": [],
    "attack_key": "F1",
    "loot_key": "F",
    "start_key": "F8",
    "stop_key": "F9",
    "collect_loot": True,
    "loot_attempts": 5,
    "tab_interval": 0.3,
    "combat_wait": 1.0,
    "hp_check_interval": 0.2,
    "hp_timeout": 60,
    "hp_dead_cycles": 5,
    "ocr_region": None,   # {"x": 0, "y": 0, "width": 0, "height": 0}
    "hp_region": None,    # {"x": 0, "y": 0, "width": 0, "height": 0}
    "hp_color_lower": [0, 100, 0],    # HSV lower bound para barra de HP (verde padrão PW)
    "hp_color_upper": [80, 255, 255], # HSV upper bound para barra de HP
}


class Config:
    """Gerencia carregamento e salvamento da configuração em JSON."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Carrega config.json; usa padrões se o arquivo não existir."""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # Mescla padrões com valores salvos (novos campos não quebram)
                self._data = {**DEFAULT_CONFIG, **loaded}
            except (json.JSONDecodeError, OSError):
                self._data = dict(DEFAULT_CONFIG)
        else:
            self._data = dict(DEFAULT_CONFIG)

    def save(self) -> None:
        """Persiste a configuração atual em config.json."""
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except OSError as e:
            print(f"[Config] Erro ao salvar configuração: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    def set_many(self, updates: dict[str, Any]) -> None:
        """Atualiza múltiplos campos de uma vez e salva."""
        self._data.update(updates)
        self.save()

    # Atalhos para campos mais usados
    @property
    def monsters(self) -> list[str]:
        return self._data.get("monsters", [])

    @monsters.setter
    def monsters(self, value: list[str]) -> None:
        self._data["monsters"] = value
        self.save()

    @property
    def ocr_region(self) -> dict | None:
        return self._data.get("ocr_region")

    @property
    def hp_region(self) -> dict | None:
        return self._data.get("hp_region")
